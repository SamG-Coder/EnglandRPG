"""Compare shake, moving-object and lamp replays with matched linear films.

The scene is linear until the display curve. Convert the full-resolution
multi-sample reference through that same curve before measuring displayed
errors. All reported colour errors are in 8-bit code values.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image

from dynamics import HEIGHT, KEYS, MARKS, WIDTH, routes


def require(test, message):
    if not test:
        raise ValueError(message)


def report(folder):
    return json.loads((folder/"report.json").read_bytes())


def verify(live, ref, planned, slots):
    for r in (live, ref):
        require((r["width"], r["height"]) == (WIDTH, HEIGHT), "wrong film dimensions")
        require(r["curve"] == "filmic" and r["display"] == 0 and
                abs(r["exposure"]-2.3) < 1e-5 and r["power"] == 1., "display settings")
    require(live["mode"] == "Movie" and live["samples"] == 1 and live["temporal"] and
            live["reconstruction"] == "DLSS 4.5 Quality", "wrong presentation path")
    require(ref["mode"] == "Reference" and not ref["temporal"] and ref["samples"] >= 256,
            "expected independent linear reference")
    require(ref["seed"] >= live["seed"] + len(planned) or
            live["seed"] >= ref["seed"] + ref["samples"], "overlapping sample sequences")
    require(Path(ref["scene"]).resolve() == Path(live["scene"]).resolve(), "different scenes")
    require(len(live["frames"]) == len(planned) and len(ref["frames"]) == 1+max(slots.values()),
            "invalid replay lengths")
    require(live.get("keyframes") in (KEYS, None), "unexpected retained frames")
    for i, (f, want) in enumerate(zip(live["frames"], planned)):
        s = f["step"]
        for key in ("eye", "aim", "lamps", "fov", "prop", "fire_power", "cut"):
            require(np.allclose(s[key], want[key], atol=2e-6, rtol=0.), f"wrong {key} at {i}")
        require(s["gain"] is None and s["time"]["camera"] == 0 and
                all(abs(s["time"][k]-v) < 2e-6 for k, v in want["time"].items()), f"time {i}")
        if i in slots:
            other = ref["frames"][slots[i]]
            require(all(f[k] == other[k] for k in ("axes", "fill", "light")) and
                    dict(s, cut=True) == other["step"], f"unmatched reference {i}")


def target(root, index, ev):
    values = np.fromfile(root/f"{index:05d}.bin", "<f4").reshape(HEIGHT, WIDTH, 4)
    require(np.isfinite(values).all() and values.min() >= 0, "invalid reference radiance")
    v = values[:, :, :3] * (2.**ev)
    c = .919*v*(v+.216)/(v*(v+.815)+.333)+.081*v/(v+8.)
    return 255.*np.where(c <= .0031308, 12.92*c, 1.055*c**(1./2.4)-.055)


def movie(root, index):
    path = root/"preview.rgba"
    if path.exists():
        rgba = np.memmap(path, "u1", mode="r").reshape(600, HEIGHT, WIDTH, 4)
        return rgba[index, :, :, :3].astype("f4")
    with Image.open(root/f"{index:05d}.png") as f:
        return np.asarray(f, dtype="f4")[:, :, :3]


def pool(rgb):
    return rgb[:HEIGHT//8*8].reshape(HEIGHT//8, 8, WIDTH//8, 8, 3).mean(axis=(1, 3))


def measure(actual, goal, first):
    require(actual.shape == goal.shape, "different image sizes")
    diff = actual-goal
    out = dict(rgb=float(np.abs(diff).mean()), coarse=float(np.abs(pool(diff)).mean()),
               bias=float(diff.mean()))
    # A large departure from the original pose marks pixels exposed or
    # covered by the jug. Report errors there separately from the room.
    changed = np.max(np.abs(first-goal), axis=-1) > 35.
    if changed.any():
        out["changed"] = float(np.abs(diff[changed]).mean())
    return out


def summarize(rows):
    for segment, frames in MARKS.items():
        mean = {key: np.mean([rows[i][key] for i in frames]) for key in ("rgb", "coarse", "bias")}
        print(f"  {segment:10s} " + " ".join(f"{v:6.3f}" for v in mean.values()))
    print("  object changed pixels", round(float(np.mean(
        [rows[i]["changed"] for i in MARKS["object"] if "changed" in rows[i]])), 3))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("replay", type=Path, nargs="+")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    ref = report(args.reference)
    scene = json.loads(Path(ref["scene"]).read_bytes())
    planned, _, slots = routes(scene)
    films = {folder: report(folder) for folder in args.replay}
    for film in films.values():
        verify(film, ref, planned, slots)
    results = {folder: {} for folder in films}
    base = target(args.reference, 0, ref["exposure"])
    for i in KEYS:
        goal = base if slots[i] == 0 else target(args.reference, slots[i], ref["exposure"])
        for folder, data in results.items():
            data[i] = measure(movie(folder, i), goal, base)
    for folder, rows in results.items():
        times = np.asarray([f["ms"] for f in films[folder]["frames"]])
        print(folder, "GPU ms p50/p95", np.percentile(times[:, 4], [50, 95]).round(3),
              "RGB MAE, 8x8 MAE, bias")
        summarize(rows)
    if args.out:
        with args.out.open("x", encoding="utf8") as out:
            json.dump({str(f): rows for f, rows in results.items()}, out, indent=2, allow_nan=False)


if __name__ == "__main__":
    main()
