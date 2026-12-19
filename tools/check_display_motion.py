"""Compare the displayed light during the native 1920 x 1080 takeover.

At a fixed screen pixel subtract the pooled reference change from the captured
8-bit luminance change. The reference is pooled in linear RGB, then exposed and
tone mapped without rounding. The thresholds count unusually large changes in display
levels. Human review and linear radiance measurements remain separate tests.
"""
from argparse import ArgumentParser
from hashlib import file_digest
import json
import math
from pathlib import Path

import numpy as np

from check_rounded import counts as room_counts
from check_motion import Film, Y, require
from check_takeover import CHECK, REST, route, verify

SCENE = Path("out/seated/grain.json")
MOVING = tuple((i, i+1) for i in CHECK if i+1 in CHECK)
HELD = ((REST, REST+11), (REST+11, REST+12))
PAIRS = MOVING + HELD
PANEL, BARK, LEAF = 19, 20, 21
LEVELS = (20, 40, 80)
BRIGHT, DIM, QUIET = 200, 150, 3
WORST = ("x", "y", "part_a", "part_b", "live_a", "live_b", "reference_a", "reference_b", "residual")
SAMPLES = (4096, 8192)


def indices(pairs):
    return sorted({i for pair in pairs for i in pair})


def ref_index(i):
    return CHECK.index(min(i, REST))


def retained(film, requested):
    """Missing files or a partial keyframe list must never narrow a comparison."""
    keys = film.report.get("keyframes", list(range(len(film.frames))))
    require(isinstance(keys, list) and all(type(k) is int and 0 <= k < len(film.frames) for k in keys)
            and keys == sorted(set(keys)), f"invalid keyframes at {film.path}")
    missing = sorted(set(requested) - set(keys))
    require(not missing, f"missing requested keyframes {missing} at {film.path}")


def intervals(live, refs):
    ranges = [(live.report["seed"], len(live.frames))]
    ranges.extend((f.report["seed"], f.report["samples"]) for f in refs)
    ordered = sorted(ranges)
    require(all(type(s) is int and type(n) is int and 0 <= s < s+n <= 2**32 for s, n in ranges)
            and all(a+n <= b for (a, n), (b, _) in zip(ordered, ordered[1:])),
            "invalid or overlapping path seeds")
    return ranges


def validate(live, refs, pairs=PAIRS, scene=SCENE):
    vertices, triangles = room_counts(scene, True)
    r = live.report
    require((live.w, live.h) == (1920, 1080) and len(live.frames) == REST+13
            and r["parts"][PANEL-1:] == ["Emitter", "bark", "leaf"], "expected native V01 walk")
    require((r["primary_nee"], r["bounce_nee"], r["coverage"]) == (16, 8, 4)
            and r["depth"] == 12 and r["leaf_normals"] == "surface" and r["portal"]
            and r["power"] == 1 and r["reinhard"] and r["exposure"] == float(np.float32(1.65)),
            "wrong live profile")
    require(tuple(f.report["samples"] for f in refs) == SAMPLES, "wrong reference sample counts")
    intervals(live, refs)
    wanted = indices(pairs)
    retained(live, wanted)
    for f in (live, *refs):
        p = f.report
        require(p["validation"] and not p["filter"] and p["warmup"] == p["display"] == 0,
                f"expected validated raw capture at {f.path}")
        require((p["as"]["triangles"], p["as"]["vertices"], p["as"]["blas_count"],
                 p["as"]["opacity_level"]) == (triangles, vertices, 21, 5), "wrong geometry")
        for field in ("device", "driver_raw", "lens"):
            require(p.get(field) == r.get(field), f"mismatched {field} at {f.path}")
    for i, frame in enumerate(live.frames):
        for field in ("axes", "light"):
            a = np.asarray(frame[field], dtype=float)
            require(a.shape == (4, 4) and np.isfinite(a).all(), f"bad {field} at frame {i}")
    steps = route(scene)
    for f in refs:
        retained(f, map(ref_index, wanted))
        p = f.report
        require((p["primary_nee"], p["bounce_nee"], p["coverage"]) == (1, 1, 0),
                f"wrong raw reference profile at {f.path}")
        # Check every step, the full hold, leaf response, geometry and the exact
        # axes and light at each reference pose, including unused controls.
        verify(live, f, steps, scene)


def display_rgb(rgb, ev):
    """Same exposure, Reinhard shoulder and sRGB transfer as resolve.comp."""
    c = rgb * 2.**ev
    c = c / (1.+c)
    return 255*np.where(c <= .0031308, c*12.92, 1.055*c**(1/2.4)-.055)


def check_display(rgba, rgb, ev, i):
    require(np.all(rgba[..., 3] == 255), f"wrong alpha at frame {i}")
    # A half-level for rounding and 0.005 for shader pow implementation.
    # Check every channel separately so color errors cannot cancel in luma.
    for y in range(0, len(rgb), 128):
        rows = slice(y, y+128)
        delta = rgba[rows, :, :3] - display_rgb(rgb[rows], ev)
        require(np.max(np.abs(delta)) < .505, f"wrong display bytes at frame {i}")
    return rgba[..., :3] @ Y


def target(a, b, ev):
    # Sample counts are fixed above. Preserve the float32 comparison order.
    return display_rgb((a+2*b)/3, ev) @ Y


def data(live, refs, i):
    buf = live.load(i)
    ids = buf[2, ..., 2].view("<u4") & 65535
    require(ids.max() <= LEAF, f"bad object ID at frame {i}")
    rgba = np.memmap(live.path/f"{i:05d}.bin", "u1", "r", offset=live.h*live.w*64,
                     shape=(live.h, live.w, 4))
    ev = live.report["exposure"]
    got = check_display(rgba, buf[1, ..., :3], ev, i)
    a, b = (f.load(ref_index(i))[0, ..., :3] for f in refs)
    return ids.astype("u1"), got, target(a, b, ev)


def metrics(d, new, subset):
    e = d[subset].astype(float)
    q = np.abs(e)
    counts = {f"above{k}": int((q > k).sum()) for k in LEVELS}
    return dict(n=len(q), abs_sum=float(q.sum()), sq_sum=float((e*e).sum()), **counts,
                new_abs_sum=float(np.abs(new[subset]).sum(dtype=float)))


def statement(m):
    n = m["n"]
    if not n:
        return [0]
    return [n, round(m["abs_sum"]/n, 3), round(math.sqrt(m["sq_sum"]/n), 3),
            *(m[f"above{k}"] for k in LEVELS), round(m["new_abs_sum"]/n, 3)]


def compare(i, j, first, second):
    t0, v0, r0 = first
    t1, v1, r1 = second
    dt = (v1-v0)-(r1-r0)
    require(np.isfinite(dt).all(), "nonfinite display residual")
    canopy = (t0 >= PANEL) | (t1 >= PANEL)
    border = np.zeros_like(canopy)
    border[::8, :] = border[7::8, :] = True
    border[:, ::8] = border[:, 7::8] = True
    groups = dict(all=np.ones_like(canopy), canopy=canopy, tile=canopy & border,
                  inside=canopy & ~border, leaf_both=(t0 == LEAF) & (t1 == LEAF),
                  bark_both=(t0 == BARK) & (t1 == BARK), room=~canopy,
                  bright=canopy & ((r0 > BRIGHT) | (r1 > BRIGHT)),
                  quiet=canopy & (abs(r0-r1) < QUIET),
                  dim=canopy & (r0 < DIM) & (r1 < DIM))
    new = v1-r1
    summary = {name: metrics(dt, new, mask) for name, mask in groups.items()}
    idx = np.flatnonzero(canopy)
    require(len(idx) > 0, f"missing canopy at {i}, {j}")
    top = idx[np.argsort(-abs(dt.ravel()[idx]), kind="stable")[:12]]
    spots = [[int(x), int(y), int(t0[y, x]), int(t1[y, x]),
              *[round(float(p[y, x]), 3) for p in (v0, v1, r0, r1, dt)]]
             for y, x in zip(*np.divmod(top, canopy.shape[1]))]
    kind = "moving" if (i, j) in MOVING else ("held_adjacent" if j == i+1 else "held_span")
    return dict(first=i, second=j, kind=kind, scores=summary, worst=spots)


def pair(live, refs, i, j):
    return compare(i, j, data(live, refs, i), data(live, refs, j))


def moving_totals(rows):
    scores = [row["scores"] for row in rows if row["kind"] == "moving"]
    if not scores:
        return {}
    return {group: {key: sum(s[group][key] for s in scores) for key in sample}
            for group, sample in scores[0].items()}


def provenance(film, frames):
    def digest(name):
        with (film.path/name).open("rb") as f:
            return file_digest(f, "sha256").hexdigest()
    names = ["report.json"] + [f"{i:05d}.bin" for i in sorted(set(frames))]
    return dict(path=str(film.path), seed=film.report["seed"], samples=film.report["samples"],
                sha256={name: digest(name) for name in names})


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("label", nargs="?", default="live", help="analysis folder below --root")
    p.add_argument("--root", type=Path, default=Path("out/hd"))
    p.add_argument("--reference", nargs=2, default=["refA", "refB"],
                   metavar=("REF4096", "REF8192"))
    p.add_argument("--held", action="store_true", help="only the held span and last adjacent pair")
    p.add_argument("--out", type=Path, help="new JSON with additive scores and input digests")
    p.add_argument("--scene", type=Path, default=SCENE)
    a = p.parse_args()
    if a.out:
        require(not a.out.exists(), "report already present")
    live = Film(a.root/a.label, "Analysis")
    refs = [Film(a.root/n, "Reference") for n in a.reference]
    pairs = HELD if a.held else PAIRS
    validate(live, refs, pairs, a.scene)
    print("Canopy display levels. Absolute residual counts use strict thresholds.")
    print("kind from to pixels abs RMS", *(f">{k}" for k in LEVELS), "new-frame MAE")
    rows = []
    for i, j in pairs:
        row = pair(live, refs, i, j)
        rows.append(row)
        print(row["kind"], i, j, *statement(row["scores"]["canopy"]), flush=True)
    moving = moving_totals(rows)
    for name, m in moving.items():
        print("moving", name, *statement(m))
    if a.out:
        wanted = indices(pairs)
        sources = [provenance(live, wanted)] + [provenance(r, map(ref_index, wanted)) for r in refs]
        result = dict(version=1, label=a.label, reference=a.reference, inputs=sources,
                      residual="(live_b-live_a)-(reference_b-reference_a) at fixed pixel in display levels",
                      thresholds=dict(absolute_gt=LEVELS, bright_either_gt=BRIGHT, dim_both_lt=DIM,
                                      quiet_reference_change_lt=QUIET),
                      canopy="either primary is emitter, bark or leaf",
                      tile="canopy with x or y modulo 8 equal to 0 or 7",
                      worst_columns=WORST, moving=moving, rows=rows)
        with a.out.open("x", encoding="utf8") as f:
            json.dump(result, f, indent=2, allow_nan=False, sort_keys=True)
            f.write("\n")


if __name__ == "__main__":
    main()
