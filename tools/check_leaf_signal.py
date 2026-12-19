"""Separate repeatable and path-dependent errors by primary neighbourhood.

Read-only companion to check_foliage_front.py. A same-part neighbour may be a
different leaf. Even a fully coherent neighbourhood can miss a subpixel gap.
The optional donor experiment replays the original 8/16-probe lookup on the
first pose. Its mask requires a leaf at the jittered hit and every probe. It
tests a spatial radiance filter at fixed visibility, without changing paths.
"""

import argparse
from pathlib import Path

import numpy as np

from check_foliage_front import total
from check_foliage_rays import Picker, probes
from check_motion import Film, Y, matched, require


def neighbours(a):
    return np.lib.stride_tricks.sliding_window_view(np.pad(a, 1, mode="edge"), (3, 3))


def masks(buf):
    tag = buf[2, ..., 2].view("<u4") & 65535
    z = buf[3, ..., 3]
    n = buf[3, ..., :3]
    leaf = tag == 2
    sweep = (neighbours(tag) == 3).any((2, 3))
    bark = (neighbours(tag) == 1).any((2, 3))
    layers = (abs(neighbours(z)-z[..., None, None]) > .035*z[..., None, None]).any((2, 3))
    agree = sum(neighbours(c)*c[..., None, None] for c in np.moveaxis(n, 2, 0))
    coherent = (agree > .85).all((2, 3))
    inside = leaf & ~sweep & ~bark
    return dict(leaf=leaf, sweep_near=leaf & sweep, bark_near=leaf & ~sweep & bark,
                layers=inside & layers, fold=inside & ~layers & ~coherent,
                coherent=inside & ~layers & coherent)


def compare(films, refs, pair):
    base = films[0]
    for f in [*films, *refs]+([pair] if pair else []):
        matched(base, f)
    require(base.report["parts"] == ["bark", "leaf", "Sweep", "Emitter"], "use the V01 studio")
    require(refs[0].report["samples"] == refs[1].report["samples"], "unequal references")
    spans = sorted((f.report["seed"], f.report["samples"]) for f in refs)
    require(spans[0][0]+spans[0][1] <= spans[1][0], "references share random paths")
    for f in films+([pair] if pair else []):
        start = f.report["seed"]
        require(all(start+len(f.frames) <= a or start >= a+n for a, n in spans),
                "live and reference seeds overlap")
    if pair:
        require(pair.report["seed"] != base.report["seed"] and
                (pair.report["seed"]-base.report["seed"]) % 65536 == 0 and
                all(pair.report[k] == base.report[k] for k in
                    ("coverage", "primary_nee", "bounce_nee", "display")), "invalid repeat")
    sums = {}
    for i in range(len(base.frames)):
        obs = [f.load(i) for f in films]
        rep = pair.load(i) if pair else obs[0]
        require(all(np.array_equal(x[2:].view("<u4"), obs[0][2:].view("<u4"))
                    for x in [rep, *obs[1:]]), f"primary guides differ at {i}")
        a, b = [f.load(i)[0, ..., :3]@Y for f in refs]
        truth = .5*(a+b)
        err = np.stack([x[1, ..., :3]@Y-truth for x in obs])
        other = rep[1, ..., :3]@Y-truth
        sq = .5*(err[0]**2+other**2)
        paths = .5*(err[0]-other)**2
        for key, mask in masks(obs[0]).items():
            values = [mask.sum(), total(np.maximum(.01, truth[mask])), total(sq[mask]),
                      total(paths[mask]), total((.5*(a[mask]-b[mask]))**2)]
            sums[key] = sums.get(key, 0)+np.array(values+[total(abs(e[mask])) for e in err])
    widths = [max(8, len(f.path.name)) for f in films]
    print("                    n  SSE share   path var  ref var   MAE by recording")
    print(" "*53+" ".join(f"{f.path.name:>{w}}" for f, w in zip(films, widths)))
    for name, (n, den, sq, paths, noise, *errors) in sums.items():
        if not n or not sq:
            continue
        path = f"{paths/sq:9.2%}" if pair else "      n/a"
        print(f"{name:12s} {int(n):8d} {sq/sums['leaf'][2]:9.2%} {path} {noise/sq:8.2%}",
              " ".join(f"{e/den:{w}.2%}" for e, w in zip(errors, widths)))


def donor_test(film, source, refs):
    """Replicate v32 at the first pose, varying only the donors' radiance."""
    matched(film, source)
    n = film.report["coverage"]
    require(n in (8, 16) and source.report["coverage"] == 0 and film.report["seed"] == 1,
            "use original c8 or c16 with matching seed-1 no-coverage source")
    buf, raw = film.load(0), source.load(0)
    require(all(np.array_equal(buf[k].view("<u4"), raw[k].view("<u4")) for k in (0, 2, 3)),
            "different raw or guide data")
    groups = masks(buf)
    pixel = np.flatnonzero(groups["sweep_near"] | groups["bark_near"] | groups["layers"])
    picker = Picker(film)
    samples = probes(n)
    blocks = []
    for k in range(0, len(pixel), 512):
        part = pixel[k:k+512]
        ids, z = picker.trace(np.repeat(part, n), np.tile(samples, (len(part), 1)))
        blocks.append(np.column_stack([ids, z]))
    hits = np.vstack(blocks).reshape(-1, n, 2)
    ok = (hits[..., 0] == 2).all(1)
    pixel, z = pixel[ok], hits[ok, :, 1]
    y, x = np.divmod(pixel, film.w)
    offsets = np.indices((3, 3)).reshape(2, -1).T[:, ::-1]-1
    p = np.column_stack([x, y])[:, None, :]+offsets
    valid = ((p >= 0) & (p < [film.w, film.h])).all(2)
    j = np.clip(p[..., 0]+p[..., 1]*film.w, 0, film.w*film.h-1)
    valid &= groups["leaf"].ravel()[j]
    depth = buf[3, ..., 3]
    dz = depth.ravel()[j][:, None, :]/z[:, :, None]-1
    distance = ((offsets[None]+[.25, 2/3]-samples[:, None])**2).sum(-1)
    score = np.where(valid[:, None, :], distance+2.e4*dz**2, np.inf)
    choice = np.where(abs(dz[..., 4]) < .012, 4, score.argmin(2))
    donor = np.take_along_axis(j, choice, axis=1)
    light = raw[1, ..., :3]@Y
    original = light.ravel()[donor].mean(1)
    exact = abs(original-(buf[1, y, x, :3]@Y)) < 1.e-5
    require(exact.mean() > .99, "lookup differs from original layout or shader")
    normal = buf[3, ..., :3]
    nd = sum(neighbours(c)*c[..., None, None] for c in np.moveaxis(normal, 2, 0))
    cost = ((neighbours(depth)/depth[..., None, None]-1)/.025)**2+4*(1-nd)
    weights = np.exp(-cost)*neighbours(groups["leaf"])
    filtered = (weights*neighbours(light)).sum((2, 3))/weights.sum((2, 3)).clip(1.e-8)
    candidate = filtered.ravel()[donor].mean(1)
    truth = np.mean([f.load(0)[0, y, x, :3]@Y for f in refs], axis=0)[exact]
    print(f"First pose, {exact.sum()}/{len(exact)} all-leaf pixels reproduced within 1e-5")
    for name, values in (("original", original), ("3x3 filter", candidate)):
        e = values[exact]-truth
        print(f"{name:12s} MAE {total(abs(e))/total(np.maximum(.01, truth)):.2%}  "
              f"bias {total(e)/total(truth):+.2%}  RMS {np.sqrt(np.mean(e**2)):.5f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("labels", nargs="+", help="front-lit analysis recordings to compare")
    parser.add_argument("--out", type=Path, default=Path("out/foliage/front"))
    parser.add_argument("--refs", nargs=2, type=Path, metavar=("REF_A", "REF_B"),
                        help="explicit reference directories, default --out/refA and --out/refB")
    parser.add_argument("--pair", help="independent repeat of the first label, identical jitter")
    parser.add_argument("--donors", help="no-coverage control for an original c8/c16 first label")
    args = parser.parse_args()
    films = [Film(args.out/name, "Analysis") for name in args.labels]
    ref_paths = args.refs or [args.out/name for name in ("refA", "refB")]
    refs = [Film(path, "Reference") for path in ref_paths]
    compare(films, refs, Film(args.out/args.pair, "Analysis") if args.pair else None)
    if args.donors:
        donor_test(films[0], Film(args.out/args.donors, "Analysis"), refs)
