"""Exercise both forest draws. Optional --scene checks actual packed terrain.

python tools/check_holding_forest.py out/holding_world --scene out/holding_world/village30.json
"""
from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path

import numpy as np

import holding_forest as forest
from holding_litter import _bark


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def _terrain(h, scene):
    """Check every triangle position, not just the regular survey grid."""
    data = json.loads(scene.read_bytes())
    n, m = data["vertices"], data["triangles"]
    mesh = scene.with_suffix(".bin")
    require(mesh.stat().st_size == 64*n+12*m, "incomplete village binary")
    vertices = np.memmap(mesh, "<f4", "r", 0, shape=(n, 16))
    faces = np.memmap(mesh, "<u4", "r", n*64, shape=(m, 3))
    start = 0
    for part in data["parts"]:
        start += part["triangles"]
        if part["name"] == h.mesh_name:
            break
    else:
        raise AssertionError("missing terrain")
    # All and only outer triangles have at least one vertex beyond the rim.
    xy = h.xyz[:, :2]
    outside = np.any((xy < xy[h.seam].min(axis=0)) | (xy > xy[h.seam].max(axis=0)), axis=1)
    take = np.any(outside[h.triangles], axis=1)
    outer = h.triangles[take]
    # Each inserted interior vertex adds two faces. Check the actual
    # adaptive mesh against the export, including every seam triangle.
    added = len(h.xyz)-int(h.index.max())-1
    require(len(outer) == 397710+2*added and np.all(take[-len(outer):]),
            "unexpected outer topology")
    real = faces[start-len(outer):start]
    require(np.array_equal(vertices[real, :3], h.xyz[outer]), "outer positions differ from export")
    site = data["site"]
    require(set(forest.STOCK) <= {p["species"] for p in site["plants"]}, "new wind prototype")
    print(f"{len(real):,} matching outer triangles, existing prototypes for all stock")
    return site


def _distribution(rows):
    counts = Counter(p["species"] for p in rows)
    require(set(counts) == set(forest.STOCK), "lost mixed cohorts")
    require(.005 < counts["oak"]/len(rows) < .035, "oak standards absent or dominant")
    require(counts["hazel"] > .26*len(rows), "lost hazel stands")
    require(all(set(row) == {"root", "species", "angle", "scale"} for row in rows),
            "native Plant record includes extra fields")
    require(all(len(r["root"]) == 3 and -np.pi <= r["angle"] <= np.pi
                and forest.STOCK[r["species"]][1] <= r["scale"] <= forest.STOCK[r["species"]][2]
                for r in rows), "invalid transform")
    for key in forest.STOCK:
        same = [p for p in rows if p["species"] == key]
        require(np.ptp([p["scale"] for p in same]) > .21, "missing size mix " + key)
        require(np.ptp([p["angle"] for p in same]) > 5., "missing turns " + key)
    points = np.asarray([p["root"] for p in rows], dtype="f")
    require(np.isfinite(points).all(), "invalid position")
    d = np.hypot(*points[:, :2].T)
    require(d.max() < 2641. and (d > 1500.).mean() > .60, "insufficient fade or far reach")
    require((d < 810.).sum() >= 20, "missing nearer slope")
    bins = np.histogram2d(*points[:, :2].T, bins=54, range=[(-2700., 2700.)]*2)[0]
    require((bins == 0).mean() > .74 and bins.max() > len(rows)/220,
            "lost openings or local density")
    print(f"{len(rows):,} stems, {counts['oak']} oak, {(d > 1500.).sum():,} past 1.5 km, "
          f"{np.count_nonzero(bins)} occupied 100 m squares, maximum {int(bins.max())} stems")


def _reserve(h, rows, site):
    p = np.asarray([q["root"] for q in rows], dtype="f")[:, :2]
    rim = h.xyz[h.seam, :2]
    gap = np.maximum(rim.min(axis=0)-p, p-rim.max(axis=0))
    distance = np.hypot(*np.maximum(gap, 0.).T)
    require(distance.min() > 24., "entered protected study")
    # Independent check of the nine surrounding cells and their fine faces.
    i, j = np.searchsorted(h.x, p[:, 0])-1, np.searchsorted(h.y, p[:, 1])-1
    used = np.zeros((len(h.y)-1, len(h.x)-1), bool)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            used[j+dy, i+dx] = True
    j, i = np.nonzero(used)
    for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
        vertex = h.index[j+dy, i+dx]
        require(vertex.min() >= 0 and h.surface[vertex, 3].max() <= .008006, "worked shoulder")
    start, count, tri = h.refined
    for j, i in zip(*np.nonzero(used & (count > 0))):
        a = start[j, i]
        require(h.surface[tri[a:a+count[j, i]], 3].max() <= .008006, "worked strip")
    prior = np.array([(x, y) for _, x, y, _, _ in forest.FAR])
    require(np.hypot(*(p[:, None]-prior).transpose(2, 0, 1)).min() > 4., "existing dale tree")
    if site is not None:
        boxes = np.array(site["barriers"])
        # Only distant boxes can overlap a candidate crown.
        keep = np.any((boxes[:, :2] < rim.min(axis=0)) |
                      (boxes[:, 2:] > rim.max(axis=0)), axis=1)
        for x0, y0, x1, y1 in boxes[keep]:
            dx = np.maximum(x0-p[:, 0], p[:, 0]-x1)
            dy = np.maximum(y0-p[:, 1], p[:, 1]-y1)
            require(np.hypot(np.maximum(0., dx), np.maximum(0., dy)).min() > 2.,
                    "existing barrier")
    print(f"Minimum clearance beyond inner survey {distance.min():.2f} m, "
          f"{used.sum():,} checked cells including field margins")


def _bearing(h, directory, rows, site):
    """Quantise template and matrix separately, as in Site::place."""
    initial = {}
    for p in rows if site is None else site["plants"]:
        initial.setdefault(p["species"], np.float32(p["scale"]))
    exposure = []
    radii = {}
    samples = 0
    for name in forest.STOCK:
        bark = _bark(directory/"trees"/(name+".treegen")).astype("f")
        rim = np.unique(bark[bark[:, 2] <= 1.e-5], axis=0)
        radii[name] = np.hypot(*rim[:, :2].T).max()
        u, v, w = rim.T * initial[name]
        stock = [p for p in rows if p["species"] == name]
        for k in range(0, len(stock), 25):
            transform = [(*r["root"], r["angle"], r["scale"]) for r in stock[k:k+25]]
            x, y, z, a, scale = np.asarray(transform, dtype="f").T[:, :, None]
            ratio = scale/initial[name]
            cs, sn = np.cos(a)*ratio, np.sin(a)*ratio
            ground = h.height((x+cs*u-sn*v).astype(float), (y+sn*u+cs*v).astype(float))
            exposure.extend(np.max((z+w*ratio)-ground, axis=1))
            samples += ground.size
    require(np.max(np.abs(np.asarray(exposure)+.012)) < .0005, "floating or buried basal rim")
    roots = np.asarray([p["root"] for p in rows], dtype="f")
    depths = h.height(*roots[:, :2].astype(float).T)-roots[:, 2]
    require(depths.min() > .008 and depths.max() < .38, "implausible trunk burial")
    # Exhaust all possible near neighbours independently via an X sweep.
    order = np.argsort(roots[:, 0])
    x, y = roots[order, :2].T
    r = np.array([radii[rows[i]["species"]]*rows[i]["scale"] for i in order])
    closest = float("inf")
    for k, stop in enumerate(np.searchsorted(x, x+8.)):
        if stop > k+1:
            q = slice(k+1, stop)
            gap = np.hypot(x[q]-x[k], y[q]-y[k])-r[k]-r[q]
            closest = min(closest, gap.min())
    require(closest > .45 and r.max() < 2., "overlapping bark")
    print(f"{samples:,} transformed basal vertices, exposure {1000*min(exposure):.3f}.."
          f"{1000*max(exposure):.3f} mm, {closest:.2f} m minimum bark separation")


def check(directory, scene=None, draws=None):
    for count, seed in ((-1, 0), (15001, 1), (1, -1), (2, 2**32), (1.5, 0)):
        try:
            forest.generate(None, directory, count, seed)
        except ValueError:
            continue
        raise AssertionError("accepted out-of-range draw")
    require(forest.generate(None, directory, 0) == [], "zero trial must be empty")
    h = forest.reference_hills()
    site = _terrain(h, scene) if scene else None
    old = [a.copy() for a in (h.xyz, h.triangles, h.surface, h.sward)]
    large = forest.generate(h, directory, 15000)
    small = forest.generate(h, directory, 1500)
    require(len(large) == 15000 and len(small) == 1500 and small == large[:1500],
            "unstable paired draws")
    require(small[:20] != forest.generate(h, directory, 20, forest.SEED+1), "ignored seed")
    for before, after in zip(old, (h.xyz, h.triangles, h.surface, h.sward)):
        require(np.array_equal(before, after), "modified terrain")
    for draw in (small, large):
        _distribution(draw)
        if draws is not None:
            path = draws/f"forest{len(draw)}.json"
            require(json.loads(path.read_bytes()) == draw, "different sample " + str(path))
    _reserve(h, large, site)
    _bearing(h, directory, large, site)
    print("FOREST PASS")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--scene", type=Path)
    parser.add_argument("--draws", type=Path)
    args = parser.parse_args()
    check(args.directory, args.scene, args.draws)
