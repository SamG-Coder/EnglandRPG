"""Compare ordinary subpixel probe patterns on two frozen V01 poses.

All pixels get the same number of rays. This isolates nearest-hit area
estimation from eligibility, shared shading, fallback, and temporal reuse.
"""

import argparse
import json
from pathlib import Path

import numpy as np

from check_foliage_rays import Picker, probes
from check_motion import Film, require


def pattern(rows):
    n = len(rows)
    require(np.array_equal(sorted(rows), np.arange(n)), "invalid row permutation")
    return (np.column_stack((np.arange(n), rows))+.5)/n


def trace(picker, points):
    n = len(points)
    index = np.arange(picker.w*picker.h)
    hit = np.empty((len(index), n), dtype=np.uint8)
    for block in np.array_split(index, max(1, n*len(index)//16000)):
        ids, _ = picker.trace(np.repeat(block, n), np.tile(points, (len(block), 1)))
        hit[block] = ids.reshape(-1, n)
    return hit


def compare(test, reference, tag):
    p = (test == tag).mean(1)
    g = (reference == tag).mean(1)
    return dict(mae=float(abs(p-g).mean()), rms=float(np.sqrt(((p-g)**2).mean())),
                lost={str(t): int(((p == 0) & (g > t) | (p == 1) & (g < 1-t)).sum())
                      for t in (.1, .2, .3, .4)})


def measure(folder):
    film = Film(folder, "Analysis")
    require((film.w, film.h) == (192, 108), "expected the low-resolution controls")
    picker = Picker(film)
    reference = trace(picker, pattern([int(f"{k:08b}"[::-1], 2) for k in range(256)]))
    candidates = {f"original_{n}": probes(n) for n in (2, 4, 8, 16)}
    candidates.update(rotated_4=pattern([1, 3, 0, 2]),
                      permuted_8=pattern([0, 4, 6, 3, 1, 7, 2, 5]),
                      permuted_16=pattern([12, 5, 2, 8, 14, 0, 10, 6, 3, 11, 15, 7, 1, 13, 4, 9]))
    result = {}
    for name, points in candidates.items():
        hits = trace(picker, points)
        result[name] = {k: compare(hits, reference, tag)
                        for k, tag in (("bark", 1), ("leaf", 2), ("open", 4))}
        print(folder, name, result[name]["leaf"])
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("front", type=Path, help="front-lit walk analysis folder")
    p.add_argument("authored", type=Path, help="authored eye analysis folder")
    p.add_argument("--out", type=Path, default=Path("out/foliage/layout.json"))
    args = p.parse_args()
    summary = dict(front=measure(args.front), authored=measure(args.authored))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, indent=2, allow_nan=False)+"\n", encoding="utf8")
