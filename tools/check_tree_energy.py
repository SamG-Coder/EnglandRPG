r"""Compare raw energy at identical primary hits across paired analysis replays.

For four synchronized sample sequences run
    python -B tools/check_tree_energy.py 'out/takeover/base{suffix}/live' \
      'out/takeover/trial{suffix}/live' --seeds 1 65537 131073 196609

A sparse film selects the intersection of retained frames. All pose metadata
and every common current primary guide must match across pairs AND seeds.
Differences in previous-pose packed flow are reported separately.
"""
import argparse
import json
from pathlib import Path
import numpy as np

from check_motion import Film, matched, require

Y = np.array([.2126, .7152, .0722])
KEYS = ("scene", "elder", "width", "height", "depth", "primary_nee", "bounce_nee",
        "portal", "display", "warmup", "filter", "rebuild", "power", "ray_order")


def spread(pairs):
    """Relative change of paired sums, with whole-cluster standard errors in %."""
    pairs = np.asarray(pairs, dtype=np.float64).reshape(-1, 2)
    base, trial = pairs.sum(0)
    n = len(pairs)
    if base <= 0:
        return dict(groups=n)
    ratio = trial / base
    out = dict(groups=n, delta_pct=100*(ratio - 1))
    if n > 1:
        residual = pairs[:, 1] - ratio*pairs[:, 0]
        se = 100*np.sqrt(n/(n-1)*np.dot(residual, residual))/base
        out["se_pct"] = se
        valid = pairs[:, 0] < base
        jack = 100*((trial - pairs[valid, 1])/(base - pairs[valid, 0]) - 1)
        if len(jack):
            out["omit_one_range_pct"] = [jack.min(), jack.max()]
        if n == 4:
            out["approx_t95_pct"] = [out["delta_pct"] + sign*3.182446305*se for sign in (-1, 1)]
    return out


def summary(total, frames, seeds, changed, samples, squares, variance, maxima, spatial):
    rgb = total.sum(axis=(0, 1))
    pairs = total @ Y
    luminance = rgb @ Y
    result = dict(
        sample_hits=int(samples), changed_raw_rgba=int(changed),
        mean_y=(luminance/samples).tolist(),
        channel_delta_pct=[100*(b/a-1) if a else None for a, b in rgb.T],
        pooled_delta_pct=100*(luminance[1]/luminance[0]-1) if luminance[0] else None,
        per_seed_pct={str(s): spread(p).get("delta_pct") for s, p in zip(seeds, pairs)},
        se_by_seed=spread(pairs.sum(axis=1)),
        se_by_frame=spread(pairs.sum(axis=0)),
        maximum_y=maxima.tolist(),
        pooled_second_moment_y=(squares/samples).tolist(),
    )
    if len(seeds) > 1:
        result["within_hit_variance_y"] = (variance/(samples/len(seeds))).tolist()
        result["within_hit_variance_ratio"] = float(variance[1]/variance[0]) if variance[0] else None
    for size in (8, 24):
        block = np.array(frames)//size
        result[f"se_by_{size}_frame_block"] = spread(
            [pairs[:, block == i].sum(axis=(0, 1)) for i in np.unique(block)])
    result["se_by_spatial_32x32"] = spread(spatial[np.any(spatial, axis=1)])
    return result


def study(base, candidate, seeds):
    def film(path, seed):
        suffix = "" if seed == 1 else f"-s{seed}"
        f = Film(path.format(suffix=suffix, seed=seed), "Analysis")
        require(f.report["seed"] == seed, f"expected seed {seed} in {f.path}")
        return f

    require(len(seeds) > 0 and len(set(seeds)) == len(seeds), "seed list empty or contains duplicates")
    require(len({s & 65535 for s in seeds}) == 1, "seeds must share the same camera jitter")
    films = [[film(template, seed) for template in (base, candidate)] for seed in seeds]
    first = films[0][0]
    require(first.report["display"] == 0, "combined radiance required")
    require(first.report["ray_order"][:2] == ["path", "shadow"], "unexpected ray order")
    frames = set(range(len(first.frames)))
    for pair in films:
        for f in pair:
            matched(first, f)
            for k in KEYS:
                require(first.report[k] == f.report[k], f"mismatched {k}")
            kept = f.report.get("keyframes", list(range(len(first.frames))))
            require(isinstance(kept, list)
                    and all(type(i) is int and 0 <= i < len(first.frames) for i in kept)
                    and kept == sorted(set(kept)), "invalid keyframes")
            frames.intersection_update(kept)
    require(frames, "no retained frames in common")
    poses = sorted(frames)
    ns = len(seeds)
    shape = (2, ns, len(poses), 2, 3)
    rgb = np.zeros(shape)
    samples = np.zeros(2, dtype=np.int64)
    changed = samples.copy()
    squares = np.zeros((2, 2))
    variance = np.zeros_like(squares)
    maximum = np.zeros_like(squares)
    total_rays = np.zeros_like(squares)
    nt = ((first.h+31)//32)*((first.w+31)//32)
    tiles = np.zeros((2, nt, 2))
    controls = control_changes = flow_count = 0
    flow_max = flow_ss = 0.
    species = ("bark", "leaf")
    require(all(first.report["parts"].count(x) == 1 for x in species), "expected one tree")
    ids = [1+first.report["parts"].index(x) for x in species]
    for k, i in enumerate(poses):
        baseline = films[0][0].load(i)
        tag = baseline[2, ..., 2].view("<u4") & 65535
        targets = [np.nonzero(tag == j) for j in ids]
        control = (tag != ids[0]) & (tag != ids[1])
        controls += ns*int(np.count_nonzero(control))
        values = [np.zeros((ns, 2, len(y))) for y, _ in targets]
        tile = [(y//32)*((first.w+31)//32)+x//32 for y, x in targets]
        for si, pair in enumerate(films):
            for j, f in enumerate(pair):
                a = baseline if si == 0 and j == 0 else f.load(i)
                if a is not baseline:
                    require(np.array_equal(a[3].view("<u4"), baseline[3].view("<u4")) and
                            np.array_equal(a[2, ..., 1:].view("<u4"), baseline[2, ..., 1:].view("<u4")),
                            f"primary hit or guide mismatch in {f.path} at pose {i}")
                    flow = a[2, ..., 0].view("<u4") != baseline[2, ..., 0].view("<u4")
                    if np.any(flow):
                        delta = (a[2, ..., 0][flow].view("<f2").astype("f8")
                                 - baseline[2, ..., 0][flow].view("<f2").astype("f8"))
                        require(np.isfinite(delta).all(), "invalid previous flow")
                        flow_count += int(flow.sum())
                        flow_max = max(flow_max, float(abs(delta).max()))
                        flow_ss += np.sum(delta*delta)
                raw = a[0].view("<u4")
                if j == 0:
                    original = raw
                else:
                    diff = np.any(raw != original, axis=2)
                    control_changes += int(np.count_nonzero(diff & control))
                # Per-pixel paths and shadow counters are not stored in a film.
                total_rays[j] += np.array(f.frames[i]["rays"][:2])
                for ti, where in enumerate(targets):
                    p = a[0][where][:, :3].astype("f8")
                    v = np.einsum("ij,j->i", p, Y)
                    values[ti][si, j] = v
                    rgb[ti, si, k, j] = p.sum(axis=0)
                    squares[ti, j] += np.sum(v*v)
                    maximum[ti, j] = max(maximum[ti, j], v.max(initial=0.))
                    tiles[ti, :, j] += np.bincount(tile[ti], v, minlength=nt)
                    if j:
                        changed[ti] += np.count_nonzero(diff[where])
                        samples[ti] += len(v)
        if ns > 1:
            for ti, v in enumerate(values):
                variance[ti] += v.var(axis=0, ddof=1).sum(axis=1)
    results = {}
    for ti, material in enumerate(species):
        if samples[ti]:
            results[material] = summary(rgb[ti], poses, seeds, changed[ti], samples[ti],
                                        squares[ti], variance[ti], maximum[ti], tiles[ti])
    require(results, "no primary tree hits in retained frames")
    pixels = ns*len(poses)*first.w*first.h
    require(controls + int(samples.sum()) == pixels, "inconsistent pixel counts")
    return dict(
        base=base, candidate=candidate, seeds=seeds, poses=poses, settings={k:first.report[k] for k in KEYS},
        total_pixels=pixels, matched_hit_and_guide=pixels, control_hits=controls,
        packed_flow_differences=flow_count, max_motion_component_delta_px=flow_max,
        rms_motion_vector_delta_px=np.sqrt(flow_ss / ((2*ns-1)*len(poses)*first.w*first.h)),
        control_changed_raw_rgba=control_changes, path_shadow_per_pixel=(total_rays/pixels).tolist(),
        **results)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("base")
    ap.add_argument("candidate")
    ap.add_argument("--seeds", type=int, nargs="+", default=[1])
    ap.add_argument("--output", type=Path)
    args = ap.parse_args()
    result = study(args.base, args.candidate, args.seeds)
    data = json.dumps(result, allow_nan=False, indent=2)
    if args.output:
        with args.output.open("x", encoding="utf-8") as f:
            f.write(data+"\n")
        print(args.output, result["control_changed_raw_rgba"], "changed controls of", result["control_hits"])
        for material in ("bark", "leaf"):
            if material in result:
                t = result[material]
                delta = t["pooled_delta_pct"]
                print(material, t["sample_hits"], "change %", None if delta is None else round(delta, 5),
                      "seed SE", t["se_by_seed"].get("se_pct"),
                      "frame SE", t["se_by_frame"].get("se_pct"),
                      "var ratio", t.get("within_hit_variance_ratio"))
    else:
        print(data)
    if result["control_changed_raw_rgba"]:
        raise SystemExit("non-tree control changes require investigation")


if __name__ == "__main__":
    main()
