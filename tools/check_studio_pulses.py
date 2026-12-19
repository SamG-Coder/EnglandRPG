"""Prepare or verify matched single-emitter movies. Only capture runs the GPU."""
import argparse
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image

from check_motion import require
from check_takeover import ELDER, route


SCENE = Path("out/seated/grain.json")
CUT = 24
LEVELS = {"unit": 1., "dim": 1./32., "bright": 4.}
# Five direct returns to unit power. The hard cut also changes power 128x.
PULSE = ([1.]*7 + [0., 1., 0., 0., 1.] + [0.]*4 +
         [1., 1., 1./32., 4., 1./32., 1., 4., 1./32.] +
         [4., 1./32., 4., 1., 1.] + [0.]*8 + [1., 1., 0., 1., 1./32., 4., 1., 1., 1.])
MARKS = sorted({6, CUT, len(PULSE)-1} |
               {i for i, g in enumerate(PULSE) if i and (g == 0. or g != PULSE[i-1])})


def routes():
    with redirect_stdout(StringIO()):  # The full takeover route has different lengths and marks.
        poses = route(SCENE)
    # A-key strafe, then a direct cut to the grounded D-key return.
    walk = poses[25:49]+poses[125:147]
    require(len(walk) == len(PULSE) and PULSE[CUT]/PULSE[CUT-1] == 128., "pulse schedule")
    require(all(a["eye"] != b["eye"] for a, b in zip(walk, walk[1:])), "stopped strafe")
    # The shutter briefly comes to rest where its motion reverses.
    for segment in (walk[:CUT], walk[CUT:]):
        for key in ("light", "rigid", "wind"):
            require(np.ptp([s["time"][key] for s in segment]) > 0., f"stationary {key}")
    for label, gain in [("pulse", None), *LEVELS.items()]:
        data = [dict(pose, cut=i == CUT, gain=g if gain is None else gain)
                for i, (pose, g) in enumerate(zip(walk, PULSE))]
        keep = [i for i in MARKS if gain is None or PULSE[i] == gain or i == CUT]
        yield label, data, keep


def command(exe, root, label, keep):
    return [str(exe.resolve()), str(SCENE), "--elder", str(ELDER), "--leaf-normals", "surface",
            "--micromap", "5", "--validate", "--temporal", "--dlss", "quality", "--record", "movie",
            "--width", "1600", "--height", "900", "--seed", "1", "--depth", "12",
            "--nee", "16", "--bounce-nee", "8", "--exposure", "1.65", "--reinhard",
            "--route", str(root/(label+".json")), "--sequence", str(root/label),
            "--keyframes", ",".join(map(str, keep))]


def check_record(path, data, keep, unit):
    report = json.loads((path/"report.json").read_bytes())
    expected = dict(width=1600, height=900, mode="Movie", seed=1, depth=12, temporal=True,
                    reconstruction="DLSS 4.5 Quality", render_size=[1067, 600], keyframes=keep,
                    display=0, primary_nee=16, bounce_nee=8, power=1., reinhard=True,
                    samples=1, portal=True, leaf_normals="surface", warmup=0, validation=True,
                    exposure=float(np.float32(1.65)))
    for key, value in expected.items():
        require(report[key] == value, f"{path} {key} = {report[key]!r}, expected {value!r}")
    require(Path(report["scene"]).resolve() == SCENE.resolve() and
            Path(report["elder"]).resolve() == ELDER.resolve(), f"{path} wrong scene or tree")
    require(len(report["frames"]) == len(data), f"{path} incomplete replay")
    if unit is not None:
        for key in ("device", "driver_raw", "parts"):
            require(report[key] == unit[key], f"{path} changed {key}")
        for key in ("vertices", "triangles", "opacity_level"):
            require(report["as"][key] == unit["as"][key], f"{path} changed {key}")
    for i, (frame, step) in enumerate(zip(report["frames"], data)):
        record = frame["step"]
        tag = f"{path} frame {i}"
        for key in ("eye", "aim", "fov", "gain", "cut"):
            np.testing.assert_array_equal(np.float32(record[key]), np.float32(step[key]),
                                          err_msg=f"{tag} {key}")
        for key, t in {"camera": 0., **step["time"]}.items():
            require(np.float32(record["time"][key]) == np.float32(t), f"{tag} changed {key}")
        if unit is not None:
            other = unit["frames"][i]
            require(frame["axes"] == other["axes"] and frame["light"][:3] == other["light"][:3],
                    f"{tag} pose differs from unit control")
            np.testing.assert_array_equal(np.float32(frame["light"][3]),
                                          np.float32(other["light"][3])*step["gain"],
                                          err_msg=f"{tag} wrong emitted power")
    return report


def pixels(root, label, i):
    path = root/label/f"{i:05d}.png"
    with Image.open(path) as im:
        require(im.size == (1600, 900) and im.mode == "RGBA", f"{path} wrong size or format")
        rgb = np.asarray(im)
    require(np.all(rgb[..., 3] == 255), f"{path} non-opaque alpha")
    return rgb[..., :3]


def scale_errors(unit, other, gain):
    # Map each unit byte's entire rounding interval to the other exposure.
    # For Reinhard y=x/(1+x), scaling x by g gives g*y/(1+(g-1)*y).
    edges = np.clip(np.arange(257)-.5, 0, 255)/255.
    y = np.where(edges <= .04045, edges/12.92, ((edges+.055)/1.055)**2.4)
    z = gain*y/(1.+(gain-1.)*y)
    scaled = 255.*np.where(z <= .0031308, 12.92*z, 1.055*z**(1./2.4)-.055)
    low, high = np.ceil(scaled[:-1]-.5).astype(np.uint8), np.floor(scaled[1:]+.5).astype(np.uint8)
    return np.count_nonzero((other < low[unit]) | (other > high[unit]))


def verify(root):
    plan = {label: (data, keep) for label, data, keep in routes()}
    unit = check_record(root/"unit", *plan.pop("unit"), None)
    for label, (data, keep) in plan.items():
        check_record(root/label, data, keep, unit)
    controls = {gain: label for label, gain in LEVELS.items()}
    cut = {g: pixels(root, controls[g], CUT) for g in sorted(controls)}
    means = [image.mean() for image in cut.values()]
    require(0. < means[0] < means[1] < means[2], f"invalid control response at cut {means}")
    failed, dark, restores = [], [], []
    for gain, image in cut.items():
        if gain != 1. and (errors := scale_errors(cut[1.], image, gain)):
            failed.append(f"{CUT} {controls[gain]} control, {errors:,} channels outside "
                          "the analytic Reinhard/sRGB interval")
    for i in MARKS:
        rgb = pixels(root, "pulse", i)
        g = PULSE[i]
        if g == 0.:
            dark.append(i)
            diff = rgb
            label = "black"
        else:
            if PULSE[i-1] == 0.:
                restores.append(i)
            label = controls[g]
            ref = pixels(root, label, i)
            require(ref.any(), f"frame {i} empty {label} control")
            diff = abs(rgb.astype(np.int16)-ref)
        if diff.any():
            changed = np.count_nonzero(diff.any(2))
            y, x, channel = np.unravel_index(diff.argmax(), diff.shape)
            failed.append(f"{i:02d} vs {label}, {changed:,} pixels differ, mean {diff.mean():.6g}, "
                          f"peak {diff.max()} at ({x},{y}) channel {'RGB'[channel]}")
    print(f"{len(dark)} dark, first restored {restores}, cut {CUT}, "
          f"mean control bytes {np.round(means, 2)}, {len(MARKS)} comparisons")
    require(not failed, "pulse mismatch\n"+"\n".join(failed))
    print("PULSES PASS, all dark RGB bytes are zero and all retained lit frames match exactly")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "capture", "verify"))
    parser.add_argument("root", type=Path)
    parser.add_argument("--exe", type=Path, default=Path("out/EnglandRPG.exe"))
    args = parser.parse_args()
    if args.action == "verify":
        verify(args.root)
        return
    if args.action == "prepare":
        args.root.mkdir(parents=True, exist_ok=True)
    for label, data, keep in routes():
        path = args.root/(label+".json")
        if args.action == "prepare":
            with path.open("x", encoding="utf8") as output:
                json.dump(data, output, allow_nan=False)
        else:
            require(json.loads(path.read_bytes()) == data, f"route changed {path}")
        cmd = command(args.exe, args.root, label, keep)
        print("& "+" ".join("'"+arg.replace("'", "''")+"'" for arg in cmd), flush=True)
        if args.action == "capture":
            subprocess.run(cmd, check=True)


if __name__ == "__main__":
    main()
