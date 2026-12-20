"""Paired, full-frame and regional error. No image registration or fitted gain."""
import argparse
import json
from pathlib import Path
import numpy as np

from films import (METHODS, OUT, Y, MARKS, MOVING, display, ground_truth, png,
                   read_method, require, validate_live, verify_control, read, DYN)


def mae(a):
    return float(np.abs(a).mean())


def coarse(a):
    h, w = [n//8 for n in a.shape[:2]]
    return mae(a[:8*h, :8*w].reshape(h, 8, w, 8, 3).mean(axis=(1, 3)))


def mean_rows(rows):
    return {key: float(np.mean([r[key] for r in rows if key in r]))
            for key in sorted({k for row in rows for k in row})}


def masks_for_room(r, library):
    from check_jug_motion import silhouettes
    crop, counts = silhouettes(Path(r["scene"]), r["frames"][179]["axes"],
                               read(DYN/"motion.json"), library)
    return {k: (crop, (counts[k-1] >= 15) & (counts[k] <= 1),
                (counts[k-1] <= 1) & (counts[k] >= 15)) for k in MOVING}


def areas(case, k, goal):
    if case == "thorn":
        return {"wind_crop": np.s_[180:229, 94:159]}
    if case == "oak":
        return {"wind_crop": np.s_[56:116, 1314:1378]}
    if case == "glass":
        # Slab silhouette and its double refraction, excluding the panel rim.
        return {"slab": np.s_[140:292, 315:396]}
    if case == "embers" or (case in ("room","response") and 450 <= k < 540):
        return {"hearth": np.s_[490:790, 1100:1500]}
    if case in ("quick", "room") and k in [0, 4, 16, 40, 58, 59, 150, 151, 154, 158, 179]:
        return {"spheres": np.s_[260:365, 210:503]}
    return {}


def metrics(delta, linear, target, rgb, goal, last, regions, mask, adjacent):
    y = delta @ Y
    out = dict(mae=mae(delta), linear_mae=mae(linear-target), coarse=coarse(delta),
               bias=float(delta.mean()), p95=float(np.percentile(np.abs(y), 95)),
               gradient=.5*(mae(np.diff(y, axis=1))+mae(np.diff(y, axis=0))),
               over20=float((np.abs(y)>20).mean()), max_code=float(rgb.max()))
    for name, region in regions.items():
        out[name] = mae(delta[region])
    if adjacent:
        prior, prev_goal = last
        out["temporal"] = mae(delta-prior)
        for name, region in regions.items():
            out[name+"_temporal"] = mae(delta[region]-prior[region])
        if mask is not None:
            crop, reveal, cover = mask
            change = (prev_goal[crop]-goal[crop]) @ Y
            for name, geom in [("reveal", reveal), ("cover", cover)]:
                out[name] = mae(y[crop][geom])
                strong = geom & (np.abs(change)>30.)
                d, e = change[strong], y[crop][strong]
                require(len(d)>0, "no high contrast edge")
                out[name+"_prior"] = float((e @ d)/(d @ d))
                out[name+"_temporal"] = mae((delta[crop]-prior[crop])[geom])
    if target.max() > 0:
        out["energy_ratio"] = float(linear.sum(dtype="f8")/target.sum(dtype="f8"))
    return out


def groups(case, keys):
    result = {"all": keys}
    if case == "room":
        result.update(MARKS)
        result["moving_edges"] = MOVING
    if case == "response":
        result.update({name: MARKS[name] for name in ("combined","shutter","fire")})
    if case == "panels":
        result.update(rapid=list(range(90,108)), off=[108,110,112], relit=[109,111,113])
    if case == "embers":
        result.update(off=[150,152,168], relit=[153,169], second=[154,170], held=[149,167,198])
    if case == "glass":
        result["motion"] = keys[1:]
    return result


def score(series, case, refs, library):
    d = OUT/f"{series}-{case}"
    r = validate_live(d)
    frames = r["frames"]
    warm = min(24, len(frames)//3)
    timings = np.array([f["lab_ms"] for f in frames[warm:]])
    require(timings.min()>0, "invalid GPU timestamps")
    gpu = {m: dict(zip(("median", "p95"), np.percentile(timings[:, i], [50, 95]).tolist()))
           for i, m in enumerate(r["lab_stage_order"])}
    rows, last, previous = {}, {}, -2
    masks = masks_for_room(r, library) if case == "room" else {}
    keys = r["keyframes"]
    if case == "quick":
        verify_control(d, OUT/"frozen-quick")
    for k in keys:
        target, links = ground_truth(r, case, k, refs)
        goal = display(target, frames[k]["multiplier"])
        regions = areas(case, k, goal)
        row = dict(links=links, history=frames[k]["history_valid"])
        rows[k] = row
        for method in METHODS:
            linear, rgb = read_method(d, r, k, method)
            if method == "dlss":
                actual = png(d/f"{k:05}.png")
                require(np.max(np.abs(rgb.round()-actual)) <= 1., "native display mismatch")
                row["native_roundtrip"] = mae(rgb.round()-actual)
            delta = rgb-goal
            row[method] = metrics(delta, linear, target, rgb, goal, last.get(method),
                                  regions, masks.get(k), previous == k-1)
            last[method] = delta, goal
        previous = k
    subset = groups(case, keys)
    summary = {group: {m: mean_rows([rows[k][m] for k in numbers]) for m in METHODS}
               for group, numbers in subset.items()}
    result = dict(case=case, provenance=read(d/"provenance.json"), gpu_ms=gpu, device=r["device"],
                  driver=r["driver_raw"], discard=warm, groups=subset, summary=summary, frames=rows)
    (d/"scores.json").write_text(json.dumps(result, allow_nan=False, indent=2)+"\n")
    print(d, "GPU median", {m: round(t["median"], 4) for m, t in gpu.items()})
    for group, s in summary.items():
        for metric in ["mae", "temporal", "slab", "reveal", "cover", "hearth", "wind_crop"]:
            if metric in s["dlss"]:
                print(f"{group:14s} {metric:12s}", *[f"{s[m][metric]:7.4f}" for m in METHODS])
    print(flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("series")
    p.add_argument("cases", nargs="+")
    p.add_argument("--refs", default="first")
    p.add_argument("--embree", type=Path, default=Path("D:/BlenderCLR/install/blender.shared"))
    a = p.parse_args()
    for case in a.cases:
        score(a.series, case, a.refs, a.embree)
