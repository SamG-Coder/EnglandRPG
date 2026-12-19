"""Check curved elder grids against the surface-only packs using BlenderCLI."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import struct

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import intersect_ray_tri


def require(condition, why):
    if not condition:
        raise ValueError(why)


def norm(v):
    return np.linalg.norm(v, axis=-1)


def unit(v):
    return v / np.maximum(norm(v)[..., None], 1.e-30)


def dot(a, b):
    return np.sum(a * b, axis=-1)


def angle(a, b):
    return np.degrees(np.arccos(np.clip(dot(unit(a), unit(b)), -1., 1.)))


def faces(p, f):
    a, b, c = (p[:, f[:, j]] for j in range(3))
    return np.cross(b-a, c-a)


def pack(path, entry):
    data = (path/"trees"/(entry["id"]+".treegen")).read_bytes()
    require(sha256(data).hexdigest() == entry["sha256"] and data[:4] == b"TGE1", "pack digest")
    start = 8 + struct.unpack_from("<I", data, 4)[0]
    meta = json.loads(data[8:start])
    at = start + 24*512*512
    atlas = np.frombuffer(data, np.uint8, 12*512*512, start+12*512*512).reshape(3, 512, 512, 4)
    components = []
    for part in meta["levels"][0]["parts"]:
        n, count = part["n"], part["i"]
        p = np.frombuffer(data, "<f4", n*3, at).reshape(-1, 3)
        normal = np.frombuffer(data, "<f4", n*3, at+12*n).reshape(-1, 3)
        uv = np.frombuffer(data, "<f4", n*2, at+36*n).reshape(-1, 2)
        wind = np.frombuffer(data, "<u4", n, at+44*n)
        f = np.frombuffer(data, "<u4", count, at+48*n).reshape(-1, 3)
        require(np.max(f) < n and np.all(abs(norm(normal)-1.) < .001), "mesh index or normal")
        pos = p[:, [0, 2, 1]].astype(float)*[1., -1., 1.]
        components.append((pos, f, uv, wind, data[at+12*n:at+36*n]))
        at += 48*n+4*count
        if part["name"] == "bark":
            stable = data[start:at]
    require(len(data) == at, "unexpected trailing bytes")
    wood, leaves = components
    xyz = np.vstack((wood[0], leaves[0]))[:, [0, 2, 1]] * [1., 1., -1.]
    for key, values in (("min", xyz.min(0)), ("max", xyz.max(0))):
        require(np.array_equal(values, entry["bounds"][key]), "inaccurate bounds")
    require(len(wood[1])+len(leaves[1]) == entry["stats"]["triangles"], "triangle count")
    return wood[:2], leaves, atlas, stable


def groups(stream):
    wind = stream[3] >> 8
    return np.r_[0, np.flatnonzero(wind[:-1] != wind[1:])+1, len(wind)]


def grid(stream, ids, count, number):
    p, f, uv, wind = stream[:4]
    ids = ids[:, None] + np.arange(count)
    sizes = np.bincount(f[:, 0], minlength=len(p))
    starts = np.r_[0, np.cumsum(sizes)[:-1]][ids[:, 0]]
    local = f[starts[:, None]+np.arange(number)] - ids[:, 0, None, None]
    require((local == local[0]).all() and len(np.unique(local[0])) == count, "grid topology")
    q, chart, codes = p[ids], uv[ids], wind[ids]
    require(((codes >> 8) == codes[:, :1] >> 8).all(), "split wind phase")
    require(np.unique(chart, axis=0).shape[0] == 2, "unexpected atlas variants")
    return q, local[0], chart, codes


def endpoint(q, uv, wind, value):
    take = (wind[0] & 255) == value
    x = uv[0, take, 0]
    central = abs(x-.5*(x.min()+x.max())) < 1.e-6
    require(central.sum() == 1, "missing pivot centre")
    return q[:, take][:, central][:, 0]


def taps(image, uv):
    sample = uv * 512. - .5
    i, j = np.floor(sample).astype(int).T
    a, b = (sample - np.floor(sample)).T
    return ((1-a)*((1-b)*image[j, i] + b*image[j+1, i])
            + a*((1-b)*image[j, i+1] + b*image[j+1, i+1]))


def transitions(data, atlas, reference=False):
    q, f, uv, _ = data
    own = {}
    for j, (a, b, c) in enumerate(f):
        for u, v in [(a, b), (a, c), (b, c)]:
            own.setdefault(tuple(sorted((u, v))), []).append(j)
    edges = np.array([(a, b, r, s) for (a, b), ids in own.items() if len(ids) == 2
                      for r, s in [ids]])
    a, b, r, s = edges.T
    N = faces(q, f)
    mean = N.sum(1)
    require(norm(N).min() > 1.e-10 and dot(N, mean[:, None]).min() > 0., "folded grid")
    UV = np.pad(uv, ((0, 0), (0, 0), (0, 1)))
    require(norm(faces(UV, f)).min() > 1.e-12, "collapsed grid chart")
    degrees = angle(N[:, r], N[:, s])
    cuts, changes = [], []
    # Compare at the same tangent asperity width. Half-vector aligned
    # with the first facet, at the measured angle to the adjacent facet.
    for tile in (0, 1):
        select = (uv[:, 0, 0] >= .5) == bool(tile)
        chart = uv[np.flatnonzero(select)[0]]
        use = np.zeros(len(edges))
        rough = np.zeros(len(edges))
        for t in np.linspace(.03, .97, 17):
            line = (1-t)*chart[a]+t*chart[b]
            covered = taps(atlas[0, :, :, 3], line) >= .43*255
            use += covered
            rough += taps(atlas[2, :, :, 1], line)/255*covered
        edge = use >= 2
        a2 = (rough[edge]/use[edge])**4
        tilt = degrees[select][:, edge]
        cuts.extend(tilt.ravel())
        change = 1. - (a2/(a2 + (1-a2)*np.sin(np.radians(tilt))**2))**2
        changes.extend(change.ravel())
    values = np.percentile(cuts, [50, 90, 99, 100])
    print("Baseline" if reference else "Curved", "angular changes in degrees",
          np.round(values, 2), "mean GGX peak loss", round(np.mean(changes), 4))
    return np.r_[values, np.mean(changes)], mean


def move(x, h, time):
    # Wind in local engine axes. Evaluate the same centreline integrals
    # as shaders/deform.comp, returning the section turn for rigid blades.
    breeze = np.array([.96, -.28, .0])
    a, b = np.array([.35, -.22, .06]), np.array([-.15, .17, .91])
    u = np.clip(min(time, 86400.-time)/.28, 0., 1.)
    ramp = u*u*(3.-2.*u)
    amp = min(.14, .024*h)*ramp
    ht = np.clip(x[:, 2]/h, 0., 1.)
    phase = 1.72*time + x@a
    other = 2.45*time + x@b
    sway = .29+.68*np.sin(phase)+.31*np.sin(other)
    g = ht[:, None]**2*(np.outer(.68*np.cos(phase), a) + np.outer(.31*np.cos(other), b))
    g[:, 2] += np.where((x[:, 2] > 0.) & (x[:, 2] <= h), 2.*ht*sway/h, 0.)
    g *= .2*amp
    p = x + np.outer(.2*amp*ht**2*sway, breeze)
    wave = .29+.68*np.sin(1.72*time+.06*h)+.31*np.sin(2.45*time+.91*h)
    rate = .8*amp*wave/(h*11./12.)
    L = h/6.
    t = np.clip(p[:, 2]/L, 0., 1.)
    upper = np.maximum(0., p[:, 2]-L)
    along = L*t**3*(1.-.5*t)+upper
    lift = L*t**5*(1.8-2.*t+4./7.*t*t)+upper
    sine = rate*t*t*(3.-2.*t)
    cosine = 1.-.5*sine*sine
    length = np.hypot(sine, cosine)
    sine, cosine = sine/length, cosine/length
    off = p@breeze
    p += np.outer(rate*along+off*(cosine-1.), breeze)
    p[:, 2] -= .5*rate**2*lift+off*sine
    return p, (g, ramp, sine, cosine, breeze)


def origins(wood, fi, height):
    """Match WoodOrigins in src/accel/deform.rs for short cap seams."""
    tolerance = min(1.e-4, 64.*np.finfo("f").eps*height)
    vertices = (wood.astype("f")+np.float32(0.)).copy()
    bits = vertices.view("u4")
    a, b = fi.ravel(), np.roll(fi, -1, axis=1).ravel()
    distance = norm(vertices[a]-vertices[b])
    use = ((distance < tolerance) & (distance > 0.)
           & (vertices[a, 2] > 0.) & (vertices[b, 2] > 0.))
    links = {}

    def root(key):
        while key in links:
            key = links[key]
        return key

    for i, j in zip(a[use], b[use]):
        left, right = root(tuple(bits[i])), root(tuple(bits[j]))
        if left != right:
            links[max(left, right)] = min(left, right)
    result = vertices.copy()
    for i, row in enumerate(bits):
        key = tuple(row)
        if key in links:
            target = np.array(root(key), "u4").view("f")
            if norm(target-vertices[i]) <= 2.*tolerance:
                result[i] = target
    return result.astype(float)


def rotate(v, axis, a, b):
    return v+np.cross(axis[:, None], a[:, None, None]*v
                      + b[:, None, None]*np.cross(axis[:, None], v))


def pose(q, base, axis, word, height, time):
    pt, (grad, ramp, sn, cs, breeze) = move(base, height, time)
    flex = ((word >> 16) & 255)/255.
    phase = ((word >> 8) & 255)*(2.*np.pi/255.)
    f = (8.+7.*flex)*time
    theta = (.042+.065*flex)*ramp*(np.sin(f+phase)+.31*np.sin(1.71*f+2.71*phase))
    d = rotate(q-base[:, None], axis, np.sin(theta), 1.-np.cos(theta))
    w = np.cross(grad, breeze)
    k = 2.+grad@breeze
    r = np.sqrt(k*k+dot(w, w))
    d = rotate(d, w, 1./r, 1./(r*(r+k)))
    x = d@breeze
    d += ((cs[:, None]-1.)*x+sn[:, None]*d[:, :, 2])[..., None]*breeze
    d[:, :, 2] = cs[:, None]*d[:, :, 2]-sn[:, None]*x
    p = np.float32(d+pt[:, None])
    require(np.array_equal(p[:, 1], pt.astype("f")), "wind separated the pivot")
    return p


def intersects(x, uv, branch, alpha):
    """Confirm contact at an opaque point shared by the two faces."""
    for side, plane in ((x, branch), (branch, x)):
        for p, end in zip(side, np.roll(side, -1, axis=0)):
            d = end-p
            hit = intersect_ray_tri(*map(Vector, plane), Vector(d), Vector(p), True)
            if hit is None or (hit-Vector(p)).length > norm(d):
                continue
            weights = np.linalg.lstsq((x[1:]-x[0]).T, np.asarray(hit)-x[0], rcond=None)[0]
            coord = uv[0]+weights@(uv[1:]-uv[0])
            if taps(alpha, coord[None])[0] >= .43*255:
                return True
    return False


def contacts(wood, faces, q, f, chart, alpha):
    """Require an actual visible stalk to cross a wood triangle."""
    tree = BVHTree.FromPolygons(wood.tolist(), faces.tolist(), all_triangles=True, epsilon=1.e-7)
    # Follow the first two centre spans, then test the surrounding stem
    # where a thick branch surrounds both centres or is locally tangent.
    finite = np.zeros(len(q), bool)
    for i, j in ((1, 3), (3, 13), (1, 0), (1, 4), (1, 2), (3, 4), (3, 2), (3, 5),
                 (3, 12), (5, 13), (13, 12), (13, 14)):
        need = np.flatnonzero(~finite)
        if not len(need):
            break
        p, d = q[need, i], q[need, j]-q[need, i]
        distance = norm(d)
        hits = [tree.ray_cast(Vector(a), Vector(b), l)[3] for a, b, l in zip(p, d, distance)]
        frac = np.array(hits, float)/distance
        ok = np.isfinite(frac)
        ids, t = need[ok], frac[ok, None]
        uv = (1.-t)*chart[ids, i]+t*chart[ids, j]
        finite[ids] = taps(alpha, uv) >= .43*255
    # A tiny intersection at a branch fork can slip between the short
    # rays. Intersect the two basal quads with nearby bark in both
    # directions and verify coverage at each crossing.
    for k in np.flatnonzero(~finite):
        base = f[:4]
        stalk = BVHTree.FromPolygons(q[k].tolist(), base.tolist(), all_triangles=True)
        finite[k] = any(intersects(q[k, base[i]], chart[k, base[i]], wood[faces[j]], alpha)
                        for i, j in stalk.overlap(tree))
    return np.flatnonzero(~finite)


def check(path, other, item, new, scale, height):
    _, original, _, before = pack(path, item)
    (wood, fi), after, atlas, visible = pack(other, new)
    require(visible == before, "changed material, cutout or wood")
    require(new["sprays"]["upstream"] == item["sha256"], "inconsistent source")
    a, b = groups(original), groups(after)
    require(len(a) == len(b), "rearranged wind groups")
    take = np.diff(b) == 47
    sizes = np.diff(a)
    require(np.array_equal(np.diff(b), np.where(take, 47, sizes)), "wind group size")
    require(np.array_equal(original[3][a[:-1]], after[3][b[:-1]]), "changed wind phase")
    expected = np.minimum.reduceat(original[0][:, 2], a[:-1]) < 2.
    require(np.array_equal(take, (sizes == 9) & expected), "wrong refinement height")
    unchanged = np.repeat(~take, sizes)
    retained = np.repeat(~take, np.diff(b))
    for k in (0, 2, 3):
        require(np.array_equal(original[k][unchanged], after[k][retained]), "modified unselected vertices")
    def stable(stream, mask):
        attrs = np.frombuffer(stream[4], "u4").reshape(2, len(mask), 3)
        keep = mask[stream[1]]
        require((keep == keep[:, :1]).all(), "triangle across motion groups")
        return attrs[:, mask], np.cumsum(mask)[stream[1][keep[:, 0]]]
    for expected, current in zip(stable(original, unchanged), stable(after, retained)):
        require(np.array_equal(expected, current), "changed retained tint, normals or topology")
    first = grid(original, a[:-1][take], 9, 8)
    last = grid(after, b[:-1][take], 47, 64)
    q, f, uv, wind = last
    pivot = endpoint(q, uv, wind, 0)
    head = endpoint(q, uv, wind, 255)
    require(np.array_equal(pivot, endpoint(first[0], first[2], first[3], 0)), "moved root")
    require(np.array_equal(head, endpoint(first[0], first[2], first[3], 255)), "moved tip")
    require((taps(atlas[0, :, :, 3], uv[:, 1]) == 255).all(), "transparent root")
    baseline, normal = transitions(first, atlas, True)
    curved, bent = transitions(last, atlas)
    require(curved[1] < 10. and curved[2] < 14. and curved[3] < 32.
            and curved[4] < .5*baseline[4], "poor crease or highlight continuity")
    hinges = unit(np.cross(head-pivot, bent))
    drift = angle(hinges, np.cross(head-pivot, normal)).max()
    require(drift < 1., "wind axis moved too far")
    print(len(q), "low grids, largest change in hinge angle", round(drift, 4))
    q, pivot, wood = q*scale, pivot*scale, wood*scale
    wood = wood.astype("f").astype(float)
    bases = origins(wood, fi, height)
    ends = (f.ravel(), np.roll(f, -1, axis=1).ravel())
    rest = norm(q[:, ends[0]]-q[:, ends[1]])
    area = faces(q, f)
    stretch, displacement = 0., 0.
    samples = [0., .10, .28, .72, 1.46, 2.17, 3.36, 8.37, 86399.9, 86400.]
    for time in samples:
        live = pose(q, pivot, hinges, wind[:, 0], height, time)
        branches = (move(bases, height, time)[0]+(wood-bases)).astype("f")
        missing = contacts(branches, fi, live, f, uv, atlas[0, :, :, 3])
        require(not len(missing), f"unconfirmed opaque contacts {missing[:15]} at {time}")
        length = norm(live[:, ends[0]]-live[:, ends[1]])
        stretch = max(stretch, np.max(abs(length-rest)))
        displacement = max(displacement, norm(live-q).max())
        require(dot(faces(live, f), area).min() > 0., "wind inversion")
    require(stretch < 1.e-6 and displacement > .005, "invalid motion")
    print(f"{len(samples)*len(q):,} visible contacts, peak edge change {stretch*1e6:.3f} µm, "
          f"peak wind displacement {displacement*1000:.2f} mm")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--site", type=Path)
    args = parser.parse_args()

    def records(folder):
        data = json.loads((folder/"trees"/"species.json").read_bytes())
        return {p["id"]: p for p in data["plants"]}

    old, current = records(args.baseline), records(args.candidate)
    require(old.keys() == current.keys(), "changed recipe set")
    scales = {}
    if args.site:
        for tree in json.loads(args.site.read_bytes())["site"]["plants"]:
            scales.setdefault(tree["species"], tree["scale"])
    else:
        scales.update(elder=.94, **{"elder-old": .99})
    height = max(current[key]["bounds"]["max"][1]*scale for key, scale in scales.items())
    for key in old:
        if key in ("elder", "elder-old"):
            print(key, "scale", scales[key], "scene wind height", height, flush=True)
            check(args.baseline, args.candidate, old[key], current[key], scales[key], height)
        else:
            require(old[key] == current[key], "changed unrelated species")
    print("ELDER GRIDS PASS")


if __name__ == "__main__":
    main()
