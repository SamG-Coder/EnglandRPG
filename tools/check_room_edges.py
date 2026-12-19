"""Compare primary surface interiors, including errors along rounded faces.

This complements check_occlusion. A jittered primary and its four nearest
neighbours must see the same part, regardless of history or brightness.
All reported errors use unfiltered pooled reference paths. The display
measurement converts each RGB value before computing the weighted sum.
"""
import argparse
from collections import defaultdict
import json
from pathlib import Path

import numpy as np

from check_dark import tone
from check_motion import Film, Y, neighborhood, ratio, require
from check_occlusion import PANEL, validate
from check_takeover import CHECK, REST


def counts(output, target, gain):
    """Partial sums by observation. Floating-point sRGB, no 8-bit rounding."""
    y = target @ Y
    error = (output - target) @ Y
    pred, ref = tone(output, gain), tone(target, gain)
    diff = pred-ref
    sums = np.array([len(y), np.maximum(y, .01).sum(), np.abs(error).sum(), error.sum(),
                     np.abs(diff).sum(), (diff*diff).sum(), (diff > 10.).sum(),
                     (diff < -10.).sum(), (diff > 40.).sum(), (diff < -40.).sum()])
    return sums, pred, ref


def metrics(s):
    n, weight, absolute, bias, mae, square, pos, neg, bright, dark = s
    return dict(pixels=int(n), absolute=ratio(absolute, weight), bias=ratio(bias, weight),
                display_mae=ratio(mae, n), display_rms=float(np.sqrt(square/n)) if n else None,
                over10=int(pos), below_minus10=int(neg), over40=int(bright), below_minus40=int(dark))


def compare(live, refs, scene):
    validate(live, refs, scene)
    settings = live.report
    require(settings["reinhard"] and np.isclose(settings["exposure"], 1.65)
            and settings["validation"] and not settings["filter"], "wrong reconstruction profile")
    # validate() checks the 15 moving frames and two stationary controls.
    # Include the first frame at rest once in the 16-pose comparison.
    require(REST in settings.get("keyframes", CHECK), "need the first frame at rest")
    weights = np.array([f.report["samples"] for f in refs], dtype=float)
    require(len(refs) == 2 and weights.min() >= 1024, "two reference films of at least 1024 spp")
    gain = settings["exposure"]
    names = [k.split(" |")[0] for k in settings["parts"][:PANEL-1]]
    require(len(set(names)) == PANEL-1, "ambiguous room labels")
    aggregate = defaultdict(lambda: np.zeros(10))
    frames, failures = {}, defaultdict(list)
    for i in (*CHECK, REST+11, REST+12):
        j = CHECK.index(min(i, REST))
        a = live.load(i)
        tag = a[2, ..., 2].view("u4") & 65535
        inside = neighborhood(tag) & (tag != 0) & (tag < PANEL)
        frame = {}
        side = "selected" if i <= REST else "held"
        src = [r.load(j)[0, ..., :3] for r in refs]
        # Read and convert one part at a time to bound temporary memory.
        indices = np.flatnonzero(inside)
        groups = tag.ravel()[indices]
        for part, name in enumerate(names, 1):
            selected = indices[groups == part]
            if not selected.size:
                continue
            xy = np.unravel_index(selected, tag.shape)
            expected = sum(v[xy].astype(float) * w for v, w in zip(src, weights)) / weights.sum()
            image = a[1, ..., :3][xy].astype(float)
            row, pred, ref = counts(image, expected, gain)
            aggregate[side, name] += row
            aggregate[side, "room"] += row
            frame[name] = metrics(row)
            # Keep one positive and one negative witness per part and pose.
            # The rank is based on display brightness, not transport energy.
            diff = pred-ref
            for peak, k in (("high", diff.argmax()), ("low", diff.argmin())):
                failures[name, peak].append(dict(frame=i, x=int(xy[1][k]), y=int(xy[0][k]),
                                                predicted=float(pred[k]), target=float(ref[k]),
                                                error=float(diff[k])))
        frames[i] = frame
    info = {k: settings[k] for k in ("width", "height", "seed", "depth", "coverage",
                                     "primary_nee", "bounce_nee", "device", "driver_raw")}
    info.update(live=str(live.path), references=[str(f.path) for f in refs],
                samples=weights.astype(int).tolist(), frames=frames)
    for side in ("selected", "held"):
        info[side] = {k: metrics(s) for (group, k), s in aggregate.items() if group == side}
    info["examples"] = {k+"/"+p: sorted(rows, key=lambda q: q["error"], reverse=p == "high")[:3]
                        for (k, p), rows in failures.items()}
    return info


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("live", type=Path)
    p.add_argument("reference", type=Path, nargs=2)
    p.add_argument("--scene", type=Path, default=Path("out/seated/grain.json"))
    p.add_argument("--output", type=Path, help="new file for the complete report")
    args = p.parse_args()
    result = compare(Film(args.live, "Analysis"), [Film(d, "Reference") for d in args.reference],
                     args.scene)
    if args.output:
        with args.output.open("x", encoding="utf8") as f:
            json.dump(result, f, indent=2, allow_nan=False)
            f.write("\n")
    print("16 selected poses   pixels    abs Y     bias    MAE    RMS    >40    <-40")
    for key, r in result["selected"].items():
        print(f"{key:16} {r['pixels']:9d} {r['absolute']:8.2%} {r['bias']:+8.2%}"
              f" {r['display_mae']:6.3f} {r['display_rms']:6.3f} {r['over40']:6d} {r['below_minus40']:6d}")


if __name__ == "__main__":
    main()
