"""Compare instantaneous light changes against same-index forced restarts.

Prepare prints the two replay commands without launching the renderer.
Verify decodes sRGB after DLSS and uses late frames from the same movie as
the receiver target. This measures response, not absolute transport accuracy.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image

from check_lightchange import SCENE, SCENE_DATA, STEPS, axes, panel, shape_check
from check_motion import Y, require


# The shutter and emitter never enter either view. Jump the shutter from
# 0 to 84 degrees, then move the panel by half its stroke behind the shutter.
# The existing route compensates for the panel track's power change.
STATES = dict(zip("ABCD", (STEPS[i] for i in (0, 16, 120, 135))))
ORDER = "A"*56 + "B"*56 + "A"*8 + "BA"*2 + "C"*56 + "D"*56 + "C"*8 + "DC"*2
CAMERA = ORDER.index("C")
EVENTS = [i for i in range(1, len(ORDER)) if ORDER[i] != ORDER[i-1] and i != CAMERA]
LATE = {key: [ORDER.index(key)+i for i in (31, 39, 47, 55)] for key in STATES}
MARKS = sorted({i+d for i in EVENTS for d in (0, 1, 4)
                if ORDER[i:i+d+1] == ORDER[i]*(d+1)})
SRGB = np.arange(256, dtype="f")/255.
LINEAR = np.where(SRGB <= .04045, SRGB/12.92, ((SRGB+.055)/1.055)**2.4)


def plan(label):
    steps = [dict(STATES[k], cut=i == CAMERA or (label == "cut" and i in EVENTS))
             for i, k in enumerate(ORDER)]
    keep = MARKS if label == "cut" else sorted(MARKS+sum(LATE.values(), []))
    return steps, keep


def prepare(root, exe, width):
    root.mkdir(parents=True, exist_ok=True)
    for label in ("live", "cut"):
        steps, keep = plan(label)
        route = root/(label+".json")
        with route.open("x", encoding="utf8") as f:
            json.dump(steps, f, allow_nan=False)
        cmd = [exe, "fixtures/slit/slit.json", "--temporal", "--dlss", "quality",
               "--width", width, "--height", width*9//16, "--linear", "--seed", 1,
               "--record", "movie", "--depth", 12, "--nee", 4, "--bounce-nee", 1,
               "--route", route, "--sequence", root/label, "--keyframes", ",".join(map(str, keep))]
        print("& "+" ".join("'"+str(a).replace("'", "''")+"'" for a in cmd))


def check_report(root, label, size):
    steps, keep = plan(label)
    r = json.loads((root/label/"report.json").read_bytes())
    expected = dict(width=size[0], height=size[1], reconstruction="DLSS 4.5 Quality",
                    temporal=True, mode="Movie", keyframes=keep, samples=1, seed=1,
                    depth=12, primary_nee=4, bounce_nee=1, power=1., exposure=0.,
                    curve="linear", display=0)
    for key, value in expected.items():
        require(r[key] == value, f"{label} {key} differs, got {r[key]!r}")
    require(Path(r["scene"]).resolve() == SCENE and len(r["frames"]) == len(steps),
            f"{label} wrong fixture or length")
    for i, (frame, step) in enumerate(zip(r["frames"], steps)):
        # The 16:9 receiver is a strict subset of the 3:2 bounds in shape_check.
        camera = axes(step)
        camera[3] *= (9/16)/(2/3)
        recorded = frame["step"]
        require(recorded["cut"] == step["cut"]
                and recorded["time"]["rigid"] == step["time"]["rigid"]
                and np.allclose(np.asarray(frame["axes"])[:, :3], camera, atol=1e-6)
                and np.allclose(np.asarray(frame["light"])[:, :3], panel(step, SCENE_DATA), atol=1e-6),
                f"{label} {i} camera, light, shutter or reset mismatch")
    return r


def rgb(path, i, size):
    with Image.open(path/f"{i:05d}.png") as image:
        require(image.size == size and image.mode == "RGBA", f"wrong movie format at {path} {i}")
        a = np.asarray(image)
    require((a[..., 3] == 255).all(), f"bad alpha at {path} {i}")
    return a[..., :3]


def verify(root, exact):
    width = json.loads((root/"live"/"report.json").read_bytes())["width"]
    require(width in (640, 1600), "unexpected resolution")
    size = width, width*9//16
    a, b = [check_report(root, label, size) for label in ("live", "cut")]
    for key in ("device", "driver_raw", "render_size", "warmup", "validation", "opaque_response"):
        require(a[key] == b[key], f"unmatched {key}")
    targets = {}
    for key, ids in LATE.items():
        y = np.stack([LINEAR[rgb(root/"live", i, size)] @ Y for i in ids])
        avg = targets[key] = y.mean(0)
        require(avg.mean() > 0., f"dark receiver {key}")
        print(f"{key} late mean {avg.mean():.5f}, temporal RMS {np.sqrt(y.var(0).mean())/avg.mean():.2%}")
    require(targets["B"].mean() > 4*targets["A"].mean()
            and targets["D"].mean() > 1.4*targets["C"].mean(), "missing illumination response")
    print("frame step   old image   bias      MAE   4x4 MAE   cut bias  cut MAE    pixels unlike cut   peak byte")
    changed = 0
    for i in MARKS:
        event = max(n for n in EVENTS if n <= i)
        old, new = ORDER[event-1], ORDER[i]
        actual = rgb(root/"live", i, size)
        reference = rgb(root/"cut", i, size)
        count = (actual != reference).any(-1).sum()
        changed += count
        peak = np.abs(actual.astype(np.int16)-reference).max()
        # 100% is an exact repeat of the previous illumination, 0% the
        # settled new state. MAE includes uncorrelated spatial noise as well.
        error = (LINEAR[actual] @ Y) - targets[new]
        cut_error = (LINEAR[reference] @ Y) - targets[new]
        prior = targets[old] - targets[new]
        lag = (error*prior).sum()/(prior*prior).sum()
        level = targets[new].mean()
        block = error.reshape(size[1]//4, 4, width//4, 4).mean((1, 3))
        print(f"{i:5} {old}>{new}+{i-event} {lag:8.2%} {error.mean()/level:8.2%} "
              f"{abs(error).mean()/level:8.2%} {abs(block).mean()/level:8.2%} "
              f"{cut_error.mean()/level:9.2%} {abs(cut_error).mean()/level:8.2%} "
              f"{count:17,} {peak:10}")
    if exact:
        require(changed == 0, f"{changed} pixels differ from explicit restarts")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("prepare", "verify"))
    p.add_argument("root", type=Path)
    p.add_argument("--exe", type=Path, default=Path("out/EnglandRPG.exe"))
    p.add_argument("--width", type=int, choices=(640, 1600), default=1600)
    p.add_argument("--exact", action="store_true", help="require RGB byte equality with the cut control")
    args = p.parse_args()
    margins, _ = shape_check(SCENE_DATA)
    print("Minimum off-camera margins (m)", {k: round(float(v), 3) for k, v in margins.items()})
    if args.action == "prepare":
        prepare(args.root, args.exe, args.width)
    else:
        verify(args.root, args.exact)


if __name__ == "__main__":
    main()
