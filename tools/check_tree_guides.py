"""Verify tree shading guides and a one-degree turn on the bind pose of V01.

This audit re-intersects the recorded camera at every bark and leaf primary.
Only the first frame requires zero wind. An optional control compares
primary geometry and unrelated normals across matching retained frames.
It deliberately allows radiance changes from secondary tree intersections.
"""

import argparse
import json
from pathlib import Path

import numpy as np

from check_foliage import TREE
from check_foliage_rays import Picker, dot
from check_motion import Film, require
from check_transport_audit import alternative, bilinear, sample, shading, source


def unit(x):
    length = np.linalg.norm(x, axis=-1, keepdims=True)
    return x / np.maximum(length, 1.e-20)


def smooth(lo, hi, value):
    t = np.clip((value-lo)/(hi-lo), 0., 1.)
    return t*t*(3.-2.*t)


def blend(a, b, amount):
    return unit(a+(b-a)*amount[:, None])


def texture():
    """Read the bark normal plane, in linear signed tangent coordinates."""
    with TREE.open("rb") as f:
        require(f.read(4) == b"TGE1", "TGE1 required")
        header = json.loads(f.read(int.from_bytes(f.read(4), "little")))
        for material in header["materials"]:
            plane = material["maps"][0]
            h, w = plane["height"], plane["width"]
            if material["name"] == "bark":
                f.seek(4*h*w, 1)
                data = np.fromfile(f, "u1", 4*h*w).reshape(h, w, 4)
                return data[..., :3]/127.5-1.
            f.seek(12*h*w, 1)
    raise ValueError("no bark normal plane")


def repeat(data, st):
    """Repeat both axes before bilinear interpolation, including across seams."""
    h, w = data.shape[:2]
    p = (st-np.floor(st))*[w, h]-.5
    x, y = np.floor(p).astype(int).T
    u, v = (p-np.floor(p)).T[..., None]
    a, b = x % w, (x+1) % w
    c, d = y % h, (y+1) % h
    return (1-v)*((1-u)*data[c, a]+u*data[c, b])+v*((1-u)*data[d, a]+u*data[d, b])


def primary(film, picker):
    """Find the nearest opaque bark triangle at each known bark primary."""
    guide = film.load(0)
    pixels = np.flatnonzero((guide[2, ..., 2].view("<u4") & 65535) == 1)
    require(len(pixels) > 0, "no bark hits")
    y, x = np.unravel_index(pixels, (film.h, film.w))
    # The first un-warmed seed-1 sample uses radical inverses of two.
    xy = np.column_stack([x+.25, y+np.float32(2/3)])
    rays = unit(picker.rays[0]+xy @ picker.rays[1:])
    counts = np.diff(picker.offsets)[pixels]
    q = np.repeat(np.arange(len(pixels)), counts)
    offset = picker.offsets[pixels]-np.cumsum(counts)+counts
    face = picker.triangle[offset[q]+np.arange(len(q))]
    bark = picker.tag[face] == 1
    face, q = face[bark], q[bark]
    b = np.einsum("ijk,ik->ij", picker.cross[face], rays[q])
    s = b.sum(1)
    keep = ((b >= 0).all(1) | (b <= 0).all(1)) & (s*picker.det[face] > 0)
    face, q, b = face[keep], q[keep], b[keep]/s[keep, None]
    t = picker.det[face]/s[keep]
    z = np.full(len(pixels), np.inf)
    np.minimum.at(z, q, t)
    best = t == z[q]
    require(np.unique(q[best]).size == best.sum(), "ambiguous bark hits")
    ids = q[best]
    recorded = guide[3, y[ids], x[ids]].astype(float)
    valid = abs(recorded[:, 3]-z[ids]) < .0001
    require(valid.sum() >= .999*len(pixels), "primary ranges disagree")
    return len(pixels), picker.faces[face[best][valid]], b[best][valid], -rays[ids[valid]], recorded[valid, :3]


def normal(g, n, du, dv, valid, tex, eye, model):
    if model == "hard_cutoff":
        base = np.where((dot(n, eye) < .0001)[:, None], g, n)
    else:
        base = blend(g, n, smooth(.15, .35, dot(g, n)))
    tangent = du-base*dot(base, du)[:, None]
    use = valid & (dot(tangent, tangent) > 1.e-20)
    t = unit(tangent)
    b = np.cross(base, t)
    b *= np.sign(dot(b, dv))[:, None]
    mapped = unit(tex[:, :1]*t+tex[:, 1:2]*b+tex[:, 2:]*base)
    if model == "hard_cutoff":
        keep = use & (dot(mapped, g) > .15) & (dot(mapped, eye) > .01)
        return np.where(keep[:, None], mapped, base)
    require(model == "groove_v1", "unknown guide")
    return blend(base, mapped, use*smooth(.15, .35, dot(mapped, g)))


def rotate(eye, degrees):
    c, s = np.cos(np.radians(degrees)), np.sin(np.radians(degrees))
    return eye @ np.array([[c, s, 0.], [-s, c, 0.], [0., 0., 1.]])


def guides(film, picker, vertices, normals, data, leaf):
    r = film.report
    if leaf:
        total, idx, bary, st, ray, _, recorded = sample(film, picker)
        wo = -ray
        tex = bilinear(data, st)
        legacy = "paired_lift"
        version = r["leaf_response"]
    else:
        total, idx, bary, wo, recorded = primary(film, picker)
        legacy = "hard_cutoff"
        version = r.get("bark_response", legacy)
    require(version in (legacy, "groove_v1"), "unknown leaf or bark response")
    require(np.isfinite(recorded).all() and np.max(abs(dot(recorded, recorded)-1.)) < 1.e-4,
            "invalid native shading normal")
    a, b, c = vertices[idx].transpose(1, 0, 2)
    uv = picker.uv[idx].astype(float)
    x, y, z = uv.transpose(1, 0, 2)
    u, v = y-x, z-x
    det = u[:, 0]*v[:, 1]-u[:, 1]*v[:, 0]
    sign = np.sign(det)[:, None]
    du = ((b-a)*v[:, 1:]-(c-a)*u[:, 1:])*sign
    dv = ((c-a)*u[:, :1]-(b-a)*v[:, :1])*sign
    face = unit(np.cross(b-a, c-a))
    g = face*np.where(dot(face, wo) <= 0., -1., 1.)[:, None]
    base = unit(np.einsum("ij,ijk->ik", bary, normals[idx]))
    if leaf:
        if r["leaf_normals"] == "surface":
            base, _ = alternative(vertices, normals, picker.faces[picker.tag == 2], idx, bary)
        flipped = np.where(dot(base, g) < 0., -1., 1.)[:, None]
        original = tex
        tex = tex.copy()
        tex[:, :2] *= flipped
    else:
        tex = repeat(texture(), np.einsum("ij,ijk->ik", bary, uv))
    n = base*np.where(dot(base, g) < 0., -1., 1.)[:, None]
    args = (g, n, du, dv, abs(det) > 1.e-12, tex)
    stable = dot(g, wo) > .02
    require(stable.any(), "no fixed side probes")
    stats = dict(expected=version, primaries=total, matched=len(idx), fixed_side=int(stable.sum()),
                 native_min_eye=float(dot(recorded, wo).min()),
                 native_min_face=float(dot(recorded, g).min()))
    prediction = {}

    def guide(direction, name):
        if leaf and name == legacy:
            return shading(face, base, du, dv, original, direction, "lifted")[0]
        return normal(*args, direction, name)

    for name in (legacy, "groove_v1"):
        out = guide(wo, name)
        prediction[name] = out
        error = np.linalg.norm(out-recorded, axis=1)
        p = guide(rotate(wo, -.5), name)
        q = guide(rotate(wo, .5), name)
        turn = np.linalg.norm(p-q, axis=1)[stable]
        if name == "groove_v1":
            require((dot(out, g) >= .15).all() and (turn == 0.).all(),
                    "unstable facet guide")
        stats[name] = dict(guide_p50_p99_max=np.percentile(error, [50, 99, 100]).tolist(),
                           guide_over_001=int((error > .001).sum()),
                           guide_over_05=int((error > .05).sum()),
                           jumps_10=int((turn > .10).sum()), peak=float(turn.max()),
                           min_face_dot=float(dot(out, g).min()))
    # High-frequency repeated bark maps amplify tiny CPU/GPU differences
    # in the original barycentrics. Test the convention where the expected
    # normals differ by much more than that local variation.
    a, b = prediction[legacy], prediction["groove_v1"]
    distinct = np.linalg.norm(a-b, axis=1) > .10
    ea = np.linalg.norm(recorded-a, axis=1)
    eb = np.linalg.norm(recorded-b, axis=1)
    votes = (eb < ea) if version == "groove_v1" else (ea < eb)
    stats["distinguishable"] = int(distinct.sum())
    stats["agree"] = int((distinct & votes).sum())
    return stats


def audit(film):
    r = film.report
    require(r["validation"] and r["warmup"] == 0 and r["seed"] == 1
            and r["leaf_normals"] in ("surface", "authored")
            and r["parts"][:2] == ["bark", "leaf"] and Path(r["scene"]).resolve() == TREE.resolve(),
            "need bare V01, validation, seed 1 and no warmup")
    picker = Picker(film)
    data = source()
    return {part: guides(film, picker, *data, part == "leaf") for part in ("leaf", "bark")}


def verify(result):
    for part in ("leaf", "bark"):
        stats = result[part]
        probes = stats["distinguishable"]
        require(probes > 0 and stats["agree"] >= .95*probes, f"native {part} model mismatch")
        field, limit = ("guide_over_001", .001) if part == "leaf" else ("guide_over_05", .01)
        require(stats[stats["expected"]][field] <= limit*stats["matched"],
                f"excessive primary {part} discrepancies")


def compare(new, control):
    """Tree scattering may differ. Compare hits, ranges and all unrelated normals."""
    for key in ("scene", "elder"):
        for film in (new, control):
            require(not film.report.get(key) or Path(film.report[key]).is_file(),
                    f"missing {key} path")
        require(Path(new.report.get(key) or ".").resolve() == Path(control.report.get(key) or ".").resolve(),
                f"different {key}")
    for key in ("parts", "width", "height", "depth", "seed", "validation", "warmup",
                "power", "exposure", "reinhard", "display", "leaf_normals",
                "primary_nee", "bounce_nee", "coverage", "keyframes", "device", "driver_raw",
                "opaque_response", "portal", "samples", "rebuild"):
        require(new.report.get(key) == control.report.get(key), f"different {key}")
    require(new.report["validation"] and new.report["parts"].count("bark") == 1, "expected validated tree films")
    parts = new.report["parts"]
    leaf_id, bark_id = parts.index("leaf")+1, parts.index("bark")+1
    require(len(new.frames) == len(control.frames), "different frame count")
    for i, (a, b) in enumerate(zip(new.frames, control.frames)):
        for key in ("step", "axes", "light"):
            require(a[key] == b[key], f"changed {key} at {i}")
    frames = new.report.get("keyframes", range(len(new.frames)))
    flow = 0
    totals = {"bark": 0, "leaf": 0}
    changes = totals.copy()
    for i in frames:
        a = new.load(i)
        b = control.load(i)
        akeys, bkeys = a[2].view("<u4"), b[2].view("<u4")
        tag = akeys[..., 2] & 65535
        require(np.array_equal(akeys[..., 1:], bkeys[..., 1:]), f"changed hit metadata at {i}")
        require(np.array_equal(a[3, ..., 3], b[3, ..., 3]), f"changed primary range at {i}")
        changed = np.any(a[3, ..., :3] != b[3, ..., :3], axis=2)
        require(not np.any(changed & (tag != bark_id) & (tag != leaf_id)),
                f"changed non-tree normals at {i}")
        flow += int(np.count_nonzero(akeys[..., 0] != bkeys[..., 0]))
        for name, part in (("bark", bark_id), ("leaf", leaf_id)):
            totals[name] += int((tag == part).sum())
            changes[name] += int((changed & (tag == part)).sum())
    require(flow == 0, "changed primary motion vectors")
    for name in totals:
        key = name+"_response"
        default = "hard_cutoff" if name == "bark" else "legacy"
        different = new.report.get(key, default) != control.report.get(key, default)
        require(totals[name] and (changes[name] > 0) == different, f"unexpected {name} guide changes")
    return dict(frames=len(frames), total=totals, changed=changes, changed_flow=flow)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("film", type=Path)
    parser.add_argument("--control", type=Path)
    parser.add_argument("--guides-only", action="store_true", help="paired guides on a placed or standalone V01")
    args = parser.parse_args()
    if args.guides_only and not args.control:
        parser.error("--guides-only requires --control")
    primary_film = Film(args.film, "Analysis")
    results = {} if args.guides_only else audit(primary_film)
    if args.control:
        results["control"] = compare(primary_film, Film(args.control, "Analysis"))
    print(json.dumps(results, indent=2, allow_nan=False))
    if not args.guides_only:
        verify(results)
