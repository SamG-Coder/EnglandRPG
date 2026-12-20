"""CPU checks for the ground mesh, earthworks, entrances and native material.

From the project root run python tools/check_holding_ground.py. Optionally pass
--export out/holding/ground to inspect the ground-only .bin and .maps.
No GPU, Blender process or scene output is required for the numerical checks.
"""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent/"blender"))
from holding_ground import BARN, GARTH, HOUSES, Ground
from holding_ground_detail import SIZE, _target


def require(ok, message):
    if not ok:
        raise ValueError(message)


def topology(g, limit=500_000):
    points, triangles = g.xyz, g.triangles
    require(len(triangles) <= limit and np.isfinite(points).all(), "unexpected terrain payload")
    F = triangles.astype(np.int64)
    require(F.min() == 0 and F.max() == len(points)-1, "invalid terrain indices")
    p = points[F].astype(float)
    normals = np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0])
    require(np.all(normals[:, 2] > 0.), "degenerate or overturned terrain")
    require(normals[:, 2].sum() == 2*699*799, "wrong EA crop footprint")

    # Check for T-junctions at every resolution boundary. Every interior edge
    # needs two opposing traversals. Only crop boundaries may have one.
    a, b = F.ravel(), F[:, (1, 2, 0)].ravel()
    keys = (np.minimum(a, b) << 32) | np.maximum(a, b)
    edges, idx, count = np.unique(keys, return_index=True, return_counts=True)
    require(count.max() == 2 and len(points)-len(edges)+len(F) == 1,
            "nonmanifold terrain or additional holes")
    single = idx[count == 1]
    l, r = points[a[single], :2], points[b[single], :2]
    on_rim = (l == r) & ((l == (-376., -534.)) | (l == (323., 265.)))
    require(np.all(np.any(on_rim, axis=1)), "open interior edge")
    require(len(np.unique((a << 32) | b)) == len(a), "inconsistent winding")

    # One interior point per face, with unequal weights to catch a wrong
    # diagonal and reversed interpolation on only one of the stitched sides.
    q = np.einsum("ijk,j->ik", p, [.21, .32, .47])
    dz = abs(g.height(q[:, 0], q[:, 1])-q[:, 2])
    require(dz.max() < 2.e-6, "placement differs from a terrain triangle")
    print(f"{len(points):,} vertices, {len(F):,} triangles, {len(single)} outer edges, "
          f"maximum interpolation error {dz.max()*1000:.6f} mm")


def datum(g):
    require(g.dtm.shape == (800, 700) and
            np.isclose(g.dtm[250, 364]+g.datum, 153.20), "incorrect EA reference")
    require((g.easting, g.northing, g.datum) == (485876.5, 464434.5, 153.10), "site moved")
    # A plane across the 41 by 21 measured toft samples, with north up.
    x, y = np.meshgrid(np.arange(-40, 1), np.arange(0, 21))
    old = g.dtm[265-y, 376+x]
    slope = np.linalg.lstsq(np.stack([x, y, np.ones_like(x)], -1).reshape(-1, 3),
                            old.ravel(), rcond=None)[0]
    require(-.078 < slope[0] < -.076 and .035 < slope[1] < .037, "slope reversed or rescaled")
    print(f"Unmodified toft gradient {100*slope[0]:+.3f}% east, {100*slope[1]:+.3f}% north")
    for label, bounds in zip(("house", "barn", "south", "north", "toft"),
                             (HOUSES[0], BARN, HOUSES[1], HOUSES[2], (-40., 0., 0., 20.))):
        x0, x1, y0, y1 = bounds[:4]
        pitch = .0625
        x, y = np.meshgrid(np.arange(x0+pitch/2, x1, pitch), np.arange(y0+pitch/2, y1, pitch))
        z = g.height(x, y)
        if len(bounds) > 4:
            require(np.max(abs(z-bounds[4])) < 1.e-6, "unlevel "+label)
            require(np.all(g.cover(x, y) == 0.), "vegetation on floor "+label)
        i, j = np.floor(x).astype(int), np.floor(y).astype(int)
        u, v = x-i, y-j
        # Interpolate the original atlas independently of the earthwork code.
        before = sum(g.dtm[265-j-b, 376+i+a]*(u if a else 1.-u)*(v if b else 1.-v)
                     for a in (0, 1) for b in (0, 1))
        change = z-before
        cut = np.maximum(0., -change).sum()*pitch*pitch
        fill = np.maximum(0., change).sum()*pitch*pitch
        print(f"{label} modern mean {g.datum+before.mean():.3f} m, "
              f"cut {cut:.2f} m³, fill {fill:.2f} m³, change {change.min():+.3f}..{change.max():+.3f} m")
        if label in ("house", "barn"):
            require(max(abs(change.ravel())) < .59, "check excessive foundation fill")
    require(np.allclose(g.height(0., [-10.3, 9.7, 29.7]), [-1.40, -.80, -.15]), "gate datum")
    require(isinstance(g.height(-12., 3.), float) and np.isclose(g.height(-12., 3.), g.barn_z),
            "scalar height interface")


def access(g):
    for x0, x1, y0, y1 in [GARTH, (-2., .98, 7.85, 11.55), (-22.3, -19.2, 12.5, 15.2),
                           (-18.6, -15.2, 6.6, 7.7), (-15.1, -11.7, 30.9, 32.75),
                           (-7.2, -4.8, -8.4, -7.43)]:
        cover = g.cover(np.linspace(x0, x1, 89), np.linspace(y0, y1, 37)[:, None])
        require(cover.shape == (37, 89) and np.max(cover) < 1.e-6,
                f"wild vegetation in work area at {x0}, {y0}")
    require(0. <= g._cover.min() and g._cover.max() == 1., "invalid cover interval")
    require(g.sward.shape == (len(g.xyz),) and (g.sward >= 0.).all() and
            (g.sward <= 1.).all(), "invalid root mat weights")
    require(g.lane_x(np.linspace(-19.6, -12.15, 100)).min() > 2., "lane runs into the south wall")
    for x, y0, y1 in [(-7.35, 13., 9.7), (-12., 6.5, 9.7), (-12., 2., 0.),
                      (-11.10, -7., -10.3), (-7.75, 33., 29.7)]:
        y = np.linspace(y0, y1, 151)
        require(np.max(g.cover(x, y)) < 1.e-6 and
                np.max(abs(np.diff(g.height(x, y))/np.diff(y))) < .27, "obstructed approach")
    # Locate the two actual depressions in sections through the mesh, after
    # removing a chord between the shoulders. Do not just read the generator.
    y = np.linspace(.5, 19.5, 301)
    across = np.linspace(-1.05, 1.05, 211)
    profile = g.height(g.lane_x(y)[:, None]+across, y[:, None])
    slope = (profile[:, -1]-profile[:, 0])/2.10
    depth = profile[:, 0, None]+slope[:, None]*(across+1.05)-profile
    west = depth[:, :75].argmax(1)
    east = depth[:, 136:].argmax(1)+136
    spacing = np.median(across[east]-across[west])
    depth = np.median(np.take_along_axis(depth, np.column_stack((west, east)), 1))
    require(1.46 < spacing < 1.54 and .023 < depth < .06, "wheel beds lost")
    mask = g._lookup(g.lane_x(y)[:, None]+across, y[:, None], g.sward)
    require(np.quantile(mask, .99) < .01, "root mat over wheel beds")
    print(f"Median wheel bed spacing {spacing:.3f} m, median depth below chord {depth*1000:.1f} mm")


def walking(g):
    # Mirror the native 12.5 cm export and nine samples in src/footing.rs.
    lower = (-49., -28.)
    pitch = .125
    x, y = np.arange(-49., 25.01, pitch), np.arange(-28., 49.01, pitch)
    grid = np.rint(g.height(x, y[:, None])*1000.)*.001

    def step(x, y):
        i, j = (x-lower[0])/pitch, (y-lower[1])/pitch
        a, b = i.astype(int), j.astype(int)
        u, v = i-a, j-b
        return (grid[b, a]*(1.-np.maximum(u, v))+grid[b+1, a+1]*np.minimum(u, v)
                +grid[b, a+1]*np.maximum(0., u-v)+grid[b+1, a]*np.maximum(0., v-u))

    samples = np.random.default_rng(1368).uniform([-48.7, -27.7], [24.7, 48.7], (100_000, 2))
    x, y = samples.T
    z = g.height(x, y)
    dz = abs(step(x, y)-z)
    stance = sum(step(x+i, y+j) for i in (-.08, 0., .08) for j in (-.08, 0., .08))/9.
    diff = abs(stance-z)
    print("Walking grid error at p99 and maximum in mm", np.round(np.quantile(dz, [.99, 1])*1000, 3),
          "nine-point support", np.round(np.quantile(diff, [.99, 1])*1000, 3))
    require(np.quantile(dz, .99) < .005 and np.max(diff) < .05, "walking grid misses ground")


def exported(g, path):
    data = json.loads(path.with_suffix(".json").read_text(encoding="utf8"))
    require(data.get("maps"), "missing native ground map flag")
    n, m = data["vertices"], data["triangles"]
    mesh = path.with_suffix(".bin")
    v = np.memmap(mesh, "<f4", "r", shape=(n, 16))
    t = np.memmap(mesh, "<u4", "r", offset=64*n, shape=(m, 3))
    sl = _target(data, t)
    a = v[sl]
    first = next(i for i, p in enumerate(data["parts"]) if p["name"] == g.mesh_name)
    start = sum(p["triangles"] for p in data["parts"][:first])
    tri = t[start:start+data["parts"][first]["triangles"]]-sl.start
    require(np.array_equal(a[:, :3], g.xyz) and np.array_equal(tri, g.triangles),
            "ground geometry differs from generator")
    dual = data.get("sward", False)
    # A full village export moves the tile index out of the runtime
    # manifest. Retain the earlier standalone packer's header path too.
    registry = path.with_suffix(".surfaces.json")
    if registry.is_file():
        maps = json.loads(registry.read_text(encoding="utf8"))["maps"]
        dual = 'sward' in maps
        if dual:
            require(maps['sward']['address']==2+3*SIZE**2, 'misplaced sward')
    require(np.all(a[:, [11, 14]] == 0.) and
            np.array_equal(a[:, 15], -1.-g.sward if dual else np.zeros(len(a))),
            "invalid ground material flags")
    uv = a[tri, 12:14]
    p, q = uv[:, 1]-uv[:, 0], uv[:, 2]-uv[:, 0]
    require(np.all(p[:, 0]*q[:, 1] > p[:, 1]*q[:, 0]), "folded terrain UVs")
    record = 8+12*SIZE*SIZE
    path = path.with_suffix(".maps")
    digest = sha256()
    means, roughness, ranked = [], [], []
    for i in range(2 if dual else 1):
        with path.open("rb") as f:
            f.seek(record*i)
            payload = f.read(record)
        require(len(payload) == record and payload[:8] == struct.pack("<II", SIZE, SIZE),
                "wrong ground map header")
        digest.update(payload)
        print("Sward" if i else "Soil", "record SHA-256", sha256(payload).hexdigest())
        maps = np.frombuffer(payload, "u1", offset=8).reshape(3, SIZE, SIZE, 4)
        require(np.all(maps[0, :, :, 3] == 255) and np.all(maps[2, :, :, 3] == 255),
                "unintended cutout or transmission on ground")
        alpha = maps[1, :, :, 3]
        ranked.append(bool(alpha.max() < 255))
        require((ranked[-1] and alpha.min() >= 1) or alpha.min() == 255,
                "ground height ranks must use only 1..254 or be entirely unassigned")
        slope = maps[1, :, :, :3].astype("f")*(2./255.)-1.
        require(np.min(slope[:, :, 2]) > .77 and np.max(abs(np.linalg.norm(slope, axis=2)-1)) < .007,
                "invalid tangent normal")
        colour = maps[0, :, :, :3].astype("f")/255.
        colour = np.where(colour <= .04045, colour/12.92, ((colour+.055)/1.055)**2.4)
        means.append(np.mean(colour, axis=(0, 1), dtype=float))
        roughness.append(float(np.mean(maps[2, :, :, 1]))/255.)
    mean, rough = means[0], roughness[0]
    target = g.surface[:, :3]
    if dual:
        require(np.linalg.norm(means[0]-means[1]) > .01, "indistinguishable soil and turf")
        w = -1.-a[:, 15]
        mean = mean+(means[1]-mean)*w[:, None]
        rough = rough+(roughness[1]-rough)*w
        if ranked[1]:
            from holding_sward import pigment
            target = target*pigment(w)
    require(np.max(abs(a[:, 8:11]*mean-target)) < 1.e-5, "altered linear diffuse mean")
    require(np.max(abs(a[:, 3]-np.minimum(1., g.surface[:, 4]/rough))) < 2.e-6,
            "altered roughness")
    print(f"Ground map SHA-256 {digest.hexdigest()}, following word {len(means)*record//4:,}")


def wear(g):
    from holding_loam import finish
    from holding_ground import _box
    xyz = g.xyz.copy()
    old = g.surface.copy()
    roots = g.sward.copy()
    ids, pressure, damp, dz = finish(g)
    require(np.isfinite(g.surface).all() and g.surface.min() > 0. and g.surface.max() <= 1.,
            'invalid soil parameters')
    x,y,z = xyz.T
    fixed = np.minimum.reduce([_box(x,y,s) for s in (*HOUSES,BARN)]) <= .05
    fixed |= (abs(x)<.11) | (y<3.) | (y>17.) | (x<-16.4) | (x>5.8)
    require(np.array_equal(g.xyz[fixed],xyz[fixed]), 'changed support levels or cart seats')
    require(np.array_equal(g.sward,roots), 'changed plant coverage')
    require(dz.min()>=-.011001 and dz.max()<=.007001 and (abs(dz)>.001).sum()>1000,
            'unexpected relief')
    # A darker, smoother material is revealed by compression. Check the
    # generated material in actual worn depressions rather than preset values.
    beds = ids[(pressure>.58)&(damp>.5)]
    delta = np.median(g.surface[beds]-old[beds],axis=0)
    require(len(beds)>500 and (delta[:3]<0.).all() and delta[4]<-.06,
            'compacted earth missing from ruts')
    print('Compacted samples',len(beds),'median material change',delta.round(4))


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("--export", type=Path)
    p.add_argument("--wear", action="store_true")
    args = p.parse_args()
    g = Ground()
    if args.wear:
        wear(g)
    topology(g)
    datum(g)
    access(g)
    walking(g)
    if args.export:
        exported(g, args.export)


if __name__ == "__main__":
    main()
