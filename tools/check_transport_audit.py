"""Audit paired shading normals against the first frame of a native V01 walk.

CPU only. Re-intersect the packed bind-pose leaves, then evaluate the material
twice with opposite viewing directions at the exact same barycentric points.
"""

import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from check_foliage import TREE
from check_foliage_rays import Picker, covered, dot
from check_motion import Film, matched, require

MODELS = ("initial", "paired", "smooth", "lifted", "surface-lifted")


def unit(a):
    norm = np.linalg.norm(a, axis=-1)
    require((norm > 1.e-15).all(), "degenerate direction")
    return a/norm[..., None]


def source():
    """Read channels omitted by the independent cutout picker."""
    recipe = json.loads(TREE.with_name("recipe.json").read_text(encoding="utf8"))
    require(sha256(TREE.read_bytes()).hexdigest() == recipe["sha256"], "changed V01")
    with TREE.open("rb") as f:
        f.seek(4)
        hdr = json.loads(f.read(int.from_bytes(f.read(4), "little")))
        for m in hdr["materials"]:
            size = m["maps"][0]
            w, h = size["width"], size["height"]
            maps = np.fromfile(f, "u1", w*h*12).reshape(3, h, w, 4)
            if m["name"] == "leaf":
                tangent = maps[1, ..., :3].astype(float)/127.5-1.
        points, normals = [], []
        for part in hdr["levels"][0]["parts"]:
            n = part["n"]
            pos = np.fromfile(f, "<f4", 3*n).reshape(-1, 3)
            points.append(pos[:, (0, 2, 1)]*[1., -1., 1.])
            a = np.fromfile(f, "<f4", 3*n).reshape(-1, 3)
            normals.append(a[:, (0, 2, 1)]*[1., -1., 1.])
            f.seek(n*24+4*part["i"], 1)
        require(not f.read(1), "extra TGE1 data")
    return np.concatenate(points), np.concatenate(normals), tangent


def bilinear(data, st):
    h, w = data.shape[:2]
    p = st.clip(0, 1)*[w, h]-.5
    x, y = np.floor(p).astype(int).T
    u, v = (p-np.floor(p)).T[..., None]
    a, b = x.clip(0, w-1), (x+1).clip(0, w-1)
    c, d = y.clip(0, h-1), (y+1).clip(0, h-1)
    return (1-v)*((1-u)*data[c, a]+u*data[c, b])+v*((1-u)*data[d, a]+u*data[d, b])


def sample(film, picker):
    """Closest CPU leaf at each recorded primary leaf pixel, ignoring bark."""
    guide = film.load(0)
    pixels = np.flatnonzero((guide[2, ..., 2].view("u4") & 65535) == 2)
    y, x = np.unravel_index(pixels, (film.h, film.w))
    # Radical inverses of 2 in bases 2 and 3 for an unwarmed seed-1 walk.
    rays = unit(picker.rays[0]+np.column_stack([x+.25, y+np.float32(2/3)]) @ picker.rays[1:])
    counts = np.diff(picker.offsets)
    local = np.full(len(counts), -1)
    local[pixels] = np.arange(len(pixels))
    q = np.repeat(local, counts)
    keep = (q >= 0) & (picker.tag[picker.triangle] == 2)
    face, q = picker.triangle[keep], q[keep]
    b = np.einsum("ijk,ik->ij", picker.cross[face], rays[q])
    s = b.sum(1)
    keep = ((b >= 0).all(1) | (b <= 0).all(1)) & (s*picker.det[face] > 0)
    face, q, b = face[keep], q[keep], b[keep]/s[keep, None]
    t = picker.det[face]/s[keep]
    st = np.einsum("ij,ijk->ik", b, picker.uv[picker.faces[face]])
    keep = covered(picker.alpha, st)
    z = np.full(len(pixels), np.inf)
    np.minimum.at(z, q[keep], t[keep])
    best = keep & (t == z[q])
    require(np.unique(q[best]).size == best.sum(), "ambiguous first hits")
    ids = q[best]
    recorded = guide[3, y[ids], x[ids]].astype(float)
    valid = abs(recorded[:, 3]-z[ids]) < .0001
    require(valid.sum() > .999*len(pixels), "primary ranges disagree")
    ids = ids[valid]
    return (len(pixels), picker.faces[face[best][valid]], b[best][valid], st[best][valid],
            rays[ids], z[ids], recorded[valid, :3])


def shading(ng, n, du, dv, tex, eye, model):
    """Match either the original map or paired tangents using the authored face."""
    lifted = model.endswith("lifted")
    side = np.where(dot(ng, eye) > 0, 1., -1.)[:, None]
    g = ng*side
    flip = np.where(dot(n, g) < 0, -1., 1.)[:, None]
    base = n*flip
    fallback = dot(base, eye) < .0001
    if not lifted:
        base = np.where(fallback[:, None], g, base)
    t = unit(du-base*dot(du, base)[:, None])
    b = np.cross(base, t)
    b *= np.sign(dot(b, dv))[:, None]
    slope = tex[:, :1]*t+tex[:, 1:2]*b
    bumped = unit(tex[:, 2:]*base+slope*(flip if model != "initial" else 1.))
    use = dot(bumped, g) > .15
    if lifted:
        # Correct once after mapping, with no view-dependent slope rejection.
        n = np.where(use[:, None], bumped, base)
        height = np.maximum(dot(g, eye), 1.e-8)
        lift = np.maximum(0., (np.minimum(.01, .95*height)-dot(n, eye))/height)
        out = unit(n+g*lift[:, None])
        require((dot(out, eye) > 0).all(), "lift left an inverted shading normal")
        return out, g, use, lift > 0
    use &= dot(bumped, eye) > .01
    return np.where(use[:, None], bumped, base), g, use, fallback


def sweep(a, b, geom, wi):
    """Tissue response divided by its own reflect or transmit lobe weight."""
    angle = np.degrees(np.arccos((-dot(a, b)).clip(-1, 1)))
    near = (dot(geom, wi) > 0)[:, None]
    reflection = dot(np.where(near, a, b), wi).clip(0)
    transmission = (-dot(np.where(near, b, a), wi)).clip(0)
    # For a tilted cosine lobe, integrating only directions in the geometric
    # hemisphere leaves a visible projected fraction (1 + cos tilt) / 2.
    furnace = (1+dot(a, geom))*.5
    require((furnace <= 1.+1.e-12).all(), "uniform white diffuse gain")
    return dict(angle_deg_p50_p90_max=np.percentile(angle, [50, 90, 100]).tolist(),
                one_side_zero=int(((reflection > 0) != (transmission > 0)).sum()),
                weighted_gap=float(abs(transmission-reflection).sum()/reflection.sum()),
                clipped_cosine_mean=float(1.-furnace.mean()),
                clipped_cosine_over_tenth=int((furnace < .9).sum()))


def turn(ng, n, du, dv, tex, ray, wi, model):
    """Keep the hit and light fixed. Turn the eye about that hit by one degree."""
    stable = abs(dot(ng, ray)) > .02
    values = []
    for angle in np.radians([-.5, .5]):
        x, y, z = ray.T
        c, s = np.cos(angle), np.sin(angle)
        d = np.column_stack([x*c-y*s, x*s+y*c, z])
        a, g, _, _ = shading(ng, n, du, dv, tex, -d, model)
        values.append((dot(a, wi)*np.sign(dot(g, wi))).clip(0))
    change = abs(values[1]-values[0])[stable]
    return dict(stable=len(change), jumps_10=int((change > .1).sum()),
                jumps_30=int((change > .3).sum()), peak=float(change.max()))


def alternative(vertices, normals, faces, idx, bary):
    """Area-weighted normals at indexed corners. Keep split vertices separate."""
    a, b, c = vertices[faces].transpose(1, 0, 2)
    area = np.cross(b-a, c-a)
    smooth = np.zeros_like(vertices)
    for corners in faces.T:
        np.add.at(smooth, corners, area)
    signed = dot(normals[faces].mean(1), area)
    return (unit(np.einsum("ij,ijk->ik", bary, unit(smooth[idx]))),
            dict(triangles=len(faces), opposed=int((signed < 0).sum())))


def audit(film):
    r = film.report
    require(r["validation"] and r["warmup"] == 0 and r["seed"] == 1
            and r["parts"][:2] == ["bark", "leaf"] and Path(r["scene"]).name == TREE.name,
            "need bare V01, validation, seed 1 and no warmup")
    p = Picker(film)
    vertices, normals, texture = source()
    total, idx, bary, st, ray, z, recorded = sample(film, p)
    a, b, c = vertices[idx].transpose(1, 0, 2)
    x, y, w = p.uv[idx].astype(float).transpose(1, 0, 2)
    u, v = y-x, w-x
    sign = np.sign(u[:, 0]*v[:, 1]-u[:, 1]*v[:, 0])[:, None]
    du = ((b-a)*v[:, 1:]-(c-a)*u[:, 1:])*sign
    dv = ((c-a)*u[:, :1]-(b-a)*v[:, :1])*sign
    ng = unit(np.cross(b-a, c-a))
    authored = unit(np.einsum("ij,ijk->ik", bary, normals[idx]))
    smooth, counts = alternative(vertices, normals, p.faces[p.tag == 2], idx, bary)
    tex = bilinear(texture, st)
    eye = np.array(film.frames[0]["axes"][0][:3])
    lamp = np.array(film.frames[0]["light"][0][:3])
    wi = unit(lamp-(eye+ray*z[:, None]))
    require(np.isfinite(recorded).all() and np.max(abs(dot(recorded, recorded)-1.)) < 1.e-4,
            "invalid native shading normal")
    result = dict(primary_leaf=total, matched=len(idx), **counts,
                  guide_sha256=sha256(film.load(0)[3]).hexdigest())
    for name in MODELS:
        n = smooth if name in ("smooth", "surface-lifted") else authored
        a, g, ok, fallback = shading(ng, n, du, dv, tex, -ray, name)
        b, _, back, _ = shading(ng, n, du, dv, tex, ray, name)
        error = np.linalg.norm(recorded-a, axis=1)
        stats = sweep(a, b, g, wi)
        stats.update(mean_abs_alignment=float(abs(dot(ng, n)).mean()),
                     opposite_winding=int((dot(ng, n) < 0).sum()),
                     base_fallback=int(fallback.sum()), bump_accepted=int(ok.sum()),
                     acceptance_diff=int((ok != back).sum()),
                     turn=turn(ng, n, du, dv, tex, ray, wi, name),
                     guide_error_p50_p99_max=np.percentile(error, [50, 99, 100]).tolist(),
                     guide_error_over_001=int((error > .001).sum()))
        if name.endswith("lifted"):
            stats["view_lift"] = stats.pop("base_fallback")
        if name != "initial":
            require(stats["weighted_gap"] < 1.e-12 and not stats["acceptance_diff"]
                    and not stats["one_side_zero"], "paired sides disagree")
        result[name] = stats
    return result


def compare_guides(film, control):
    """Changing leaf normals should preserve hit metadata, range and other normals."""
    matched(film, control)
    for k in ("seed", "scene", "validation", "warmup"):
        require(film.report[k] == control.report[k], f"control differs at {k}")
    leaf_hits = 0
    ids, depth, other = sha256(), sha256(), sha256()
    for i in range(len(film.frames)):
        a, b = film.load(i), control.load(i)
        leaf = (a[2, ..., 2].view("<u4") & 65535) == 2
        leaf_hits += int(leaf.sum())
        for x, y, digest in [(a[2], b[2], ids), (a[3, ..., 3], b[3, ..., 3], depth),
                             (a[3][~leaf], b[3][~leaf], other)]:
            raw = x.tobytes()
            require(raw == y.tobytes(), f"unexpected guide change in frame {i}")
            digest.update(raw)
    return dict(frames=len(film.frames), leaves=leaf_hits, hit_sha256=ids.hexdigest(),
                depth_sha256=depth.hexdigest(), other_sha256=other.hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("film", type=Path)
    parser.add_argument("--expect", required=True, choices=MODELS,
                        help="normal convention used by the native renderer")
    parser.add_argument("--control", type=Path, help="check invariant guides on every frame")
    args = parser.parse_args()
    movie = Film(args.film, "Analysis")
    source_mode = "surface" if args.expect in ("smooth", "surface-lifted") else "authored"
    require(movie.report.get("leaf_normals", "authored") == source_mode,
            f"expected {source_mode} leaf normals")
    results = audit(movie)
    if args.control:
        results["control"] = compare_guides(movie, Film(args.control, "Analysis"))
    print(json.dumps(results, indent=2, allow_nan=False))
    guide = results[args.expect]
    require(guide["guide_error_over_001"] <= .001*results["matched"],
            f"native guide does not match {args.expect} normals")
