"""Measure three-second holds in the lane, with and without animation.

The comparison is made on native uncompressed display frames. Changes on
moving leaves include real wind motion. The frozen take and spatial detail
are controls against mistaking a still or blurred image for a better one.
"""
import argparse
import json
from pathlib import Path

import numpy as np

POSE = (2.59085, 10.28782, .62872, -5.4201, 4.31565, 1.0261, 78)
WIDTH, HEIGHT = 1600, 900
# Display coordinates, independent of DLSS render resolution.
REGIONS = {
    "crown": (141, 260, 539, 506),
    "tips": (71, 188, 249, 348),
    "plaster": (966, 343, 1048, 513),
    "weave": (1052, 430, 1099, 520),
    "jamb": (1108, 384, 1163, 516),
    "door": (1171, 389, 1231, 533),
    "straw": (1281, 490, 1347, 529),
    "lane": (1033, 564, 1395, 602),
    "sun": (761, 405, 926, 498),
    "thatch": (686, 188, 904, 267),
}


def route():
    return [dict(time=dict(wind=15 + (k / 60 if moving else 0)),
                 eye=POSE[:3], aim=POSE[3:6], fov=POSE[6], cut=k == 0)
            for moving in (True, False) for k in range(240)]


def open_take(folder):
    report = json.loads((folder / "report.json").read_text(encoding="utf8"))
    if (report["width"], report["height"], len(report["frames"])) != (WIDTH, HEIGHT, 480):
        raise ValueError(f"unexpected film dimensions in {folder}")
    for index, (sample, step) in enumerate(zip(report["frames"], route())):
        recorded = sample["step"]
        if (not np.allclose([*recorded["eye"], *recorded["aim"], recorded["fov"]], POSE)
                or recorded["cut"] != step["cut"]
                or abs(recorded["time"]["wind"] - step["time"]["wind"]) > 2e-6
                or any(recorded["time"][k] for k in ("camera", "light", "rigid"))):
            raise ValueError(f"unexpected camera or time in {folder} at {index}")
    rgba = np.memmap(folder / "preview.rgba", dtype="u1", mode="r")
    return report, rgba.reshape(480, HEIGHT, WIDTH, 4)


def rms(values):
    return np.sqrt(np.mean(np.square(values), dtype=np.float64))


def measure(movie, rect):
    x, y, right, bottom = rect
    rgb = movie[:, y:bottom, x:right, :3].astype("f4")
    gray = rgb @ np.array([.2126, .7152, .0722], "f4")
    n, h, w = gray.shape
    mean = gray.mean(axis=0)
    flat = gray[:, :h // 8 * 8, :w // 8 * 8].reshape(n, h // 8, 8, w // 8, 8)
    coarse = flat.mean(axis=(2, 4))
    return [mean.mean(), rms(gray - mean), np.percentile(gray.std(axis=0), 95),
            rms(coarse - coarse.mean(axis=0)), rms(gray[1:] - gray[:-1]),
            rms(gray[4:] - gray[:-4]), rms(np.diff(mean, axis=0)),
            rms(np.diff(mean, axis=1))]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("takes", nargs="*", type=Path)
    parser.add_argument("--route", type=Path)
    args = parser.parse_args()
    if args.route:
        with args.route.open("x", encoding="utf8") as out:
            json.dump(route(), out, separators=(",", ":"))
    expected = None
    for folder in args.takes:
        report, rgba = open_take(folder)
        contract = {k: report[k] for k in ("seed", "curve", "power", "exposure", "render_size",
                                           "depth", "primary_nee", "bounce_nee", "leaf_normals",
                                           "temporal", "warmup", "samples", "display")}
        if expected is not None and contract != expected:
            raise ValueError(f"capture settings differ for {folder}")
        expected = contract
        print(folder.name, "mean   std   p95std   8x8   d1    d4    dy    dx")
        for mode, first in (("wind", 60), ("held", 300)):
            for name, rect in REGIONS.items():
                result = measure(rgba[first:first+180], rect)
                print(f"{mode:4} {name:7}", " ".join(f"{x:5.2f}" for x in result))


if __name__ == "__main__":
    main()
