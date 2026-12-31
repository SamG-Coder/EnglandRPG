"""Bake the tissue field that an opened wound samples.

Usage: python tools/combat/flesh.py BAKED_FOLDER RESIDENT_JSON [RESIDENT_JSON...]

Reads every full-detail bone, muscle, vessel, nerve and organ of the fitted
HumanGenProc bake, moves it into each man's own bind pose and stores signed
distances on a 1 mm grid beside resident.json as flesh.hgf. The engine reads
only the 16 mm bricks around a wound, and only once somebody is cut. The file
is generated private anatomy: keep it out of Git, like the fitted meshes.

Two things are filled in, because the reference body lacks them. Its muscles
are slimmer than these men, so they swell towards the skin. Its arteries stop
at the elbow and the knee, so the main vessels continue along the bones.
Appearance only. Nothing here is a clinical model.
"""

import argparse
import json
import math
import struct
import sys
import tempfile
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from anatomy import MANIFESTS, Stance, fitted, verified  # noqa: E402

BRICK = 16
LOW = np.array([-448, -240, -16])  # mm, x right, y back, z up
BRICKS = np.array([56, 30, 122])
SLAB = 4  # bricks of height for one worker
PAD = 8
COARSE = 4
MUSCLE, CORD, INSERTION = 17, 18, 19
TUBES = {20: 1, 21: 2}  # artery, vein. A nerve is 3
ORGANS = {32: 1, 28: 2, 31: 3, 30: 4, 27: 5, 29: 6, 18: 6, 24: 7, 26: 7}
BONES = (0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 23, 24)
JOINTS, DISCS = 13, range(784, 807)
GROUPS = {
    "bone": {layer: None for layer in BONES},
    "muscle": {14: None},
    "blood": {15: tuple(TUBES)},
    "nerve": {17: (23,)},
    "organ": {11: None, JOINTS: None, 15: (30,), 17: (28,), 18: None},
}
FIELDS = ("bone", "flesh", "tube", "organ", "depth", "tendon", "name", "kind")
PAGE = np.dtype([("p", "<f4", 3), ("n", "i1", 4), ("c", "u1", 4), ("s", "u1", 4)])


def load(folder, group, work, decoder):
    """Weld one tissue group. Keep its positions, faces, kind and mesh name."""
    import hashlib

    raw = (folder / "full.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() not in MANIFESTS:
        raise ValueError("Expected a verified fitted Full HumanGenProc manifest")
    wanted = GROUPS[group]
    points, faces, codes, base = [], [], [], 0
    for i, chunk in enumerate(json.loads(raw)["chunks"]):
        if not any(p["layer"] in wanted for p in chunk["pages"]):
            continue
        data = verified(folder / f"full-{i:03}.bin", chunk["bytes"], chunk["sha256"], decoder)
        at = 0
        for page in chunk["pages"]:
            v = np.frombuffer(data, PAGE, page["vertices"], at)
            at += 24 * page["vertices"]
            t = np.frombuffer(data, "<u2", 3 * page["triangles"], at).reshape(-1, 3)
            at += (6 * page["triangles"] + 3) & ~3
            if page["layer"] not in wanted:
                continue
            only = wanted[page["layer"]]
            if only is not None:
                t = t[np.isin(v["c"][:, 3], only)[t].all(1)]
            if page["layer"] == JOINTS:
                mesh = v["c"][:, 0].astype(int) + 256 * v["c"][:, 1].astype(int)
                t = t[np.isin(mesh, DISCS)[t].all(1)]
            if not len(t):
                continue
            # Vertices of other tissues on the same page must not attract
            # a distance query.
            ids, local = np.unique(t, return_inverse=True)
            points.append(v["p"][ids])
            codes.append(v["c"][ids])
            faces.append(local.reshape(-1, 3).astype(np.int64) + base)
            base += len(ids)
    points, codes, faces = np.concatenate(points), np.concatenate(codes), np.concatenate(faces)
    key = np.ascontiguousarray(points).view("V12").ravel()
    _, first, inverse = np.unique(key, return_index=True, return_inverse=True)
    codes = codes[first]
    faces = inverse[faces].astype(np.int32)
    names = codes[:, 0].astype(np.uint16) + 256 * codes[:, 1].astype(np.uint16)
    if group == "bone":
        links = np.concatenate([faces[:, :2], faces[:, 1:]])
        graph = coo_matrix((np.ones(len(links), np.int8), links.T), shape=(len(first),) * 2)
        names = connected_components(graph, directed=False)[1].astype(np.uint16)
    np.save(work / f"{group}.t.npy", faces)
    np.save(work / f"{group}.p.npy", points[first])
    np.save(work / f"{group}.k.npy", codes[:, 3])
    np.save(work / f"{group}.m.npy", names)
    return group, len(first), len(faces)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def smooth_normals(p, t):
    a, b, c = p[t[:, 0]], p[t[:, 1]], p[t[:, 2]]
    face = np.cross(b - a, c - a)
    total = np.stack(
        [sum(np.bincount(t[:, k], face[:, i], len(p)) for k in range(3)) for i in range(3)], 1
    )
    return unit(total).astype(np.float32)


def fibres(p, n, mesh):
    """A muscle's surface runs along its fibres. In each 10 mm cell take the
    axis that is most square to the local normals, steadied by the long axis
    of the whole muscle where a flat sheet leaves two choices."""
    cell = np.floor(p / 10.0).astype(np.int64) + 256
    key = ((mesh.astype(np.int64) * 512 + cell[:, 0]) * 512 + cell[:, 1]) * 512 + cell[:, 2]
    keys, inverse = np.unique(key, return_inverse=True)
    pairs = [(0, 0), (1, 1), (2, 2), (0, 1), (0, 2), (1, 2)]
    tensor = np.stack([np.bincount(inverse, n[:, i] * n[:, j], len(keys)) for i, j in pairs], 1)
    spread = tensor.copy()
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                if dx or dy or dz:
                    want = keys + (dx * 512 + dy) * 512 + dz
                    at = np.minimum(np.searchsorted(keys, want), len(keys) - 1)
                    spread += 0.5 * np.where((keys[at] == want)[:, None], tensor[at], 0)
    names = keys // 512**3
    count = np.bincount(mesh, minlength=names.max() + 1).astype(float)
    mean = np.stack([np.bincount(mesh, p[:, i], len(count)) for i in range(3)], 1)
    mean /= np.maximum(count, 1)[:, None]
    q = p - mean[mesh]
    shape = np.zeros((len(count), 3, 3))
    for i, j in pairs:
        shape[:, i, j] = shape[:, j, i] = np.bincount(mesh, q[:, i] * q[:, j], len(count))
    axis = np.linalg.eigh(shape)[1][:, :, 2][names]
    local = np.zeros((len(keys), 3, 3))
    trace = np.maximum(spread[:, :3].sum(1), 1e-9)
    for k, (i, j) in enumerate(pairs):
        local[:, i, j] = local[:, j, i] = spread[:, k] / trace
    local -= 0.35 * axis[:, :, None] * axis[:, None, :]
    direction = np.linalg.eigh(local)[1][:, :, 0]
    return octahedral(direction)[inverse]


def octahedral(d):
    d = np.where(d[:, 2:] < 0, -d, d)  # an axis has no sign
    d = d / np.maximum(np.abs(d).sum(1, keepdims=True), 1e-9)
    return np.clip(np.round((d[:, :2] * 0.5 + 0.5) * 255), 0, 255).astype(np.uint8)


def fit(group, work, man, height, splay):
    """Everything in millimetres from here on."""
    pose = Stance(height * 1000, splay=splay)
    p = fitted(np.load(work / f"{group}.p.npy"), pose).astype(np.float64) * 1000
    np.save(work / man / f"{group}.p.npy", p.astype(np.float32))


def coarse_cells(p):
    return tuple(np.clip(np.floor((p - LOW) / COARSE).astype(int), 0, BRICKS * BRICK // COARSE - 1).T)


def envelope(shape, *points):
    """Signed millimetres above the surface that wraps all these points,
    bridging the grooves between muscles."""
    filled = np.zeros(shape, bool)
    for p in points:
        filled[coarse_cells(p)] = True
    grown = ndimage.distance_transform_edt(~filled) * COARSE < 14
    grown = ndimage.distance_transform_edt(grown) * COARSE > 14
    above = ndimage.distance_transform_edt(~grown) - ndimage.distance_transform_edt(grown)
    return ndimage.gaussian_filter((above * COARSE).astype(np.float32), 1.0)


def places(x, z):
    """How much muscle may fill out in each place: 1 in the long limbs, less in
    the trunk, little where tendons, glands and thin muscles belong."""

    def ramp(v, a, b):
        t = np.clip((v - a) / (b - a), 0, 1)
        return t * t * (3 - 2 * t)

    x = np.abs(x)
    trunk = (1 - ramp(x, 150, 185)) * ramp(z, 860, 930)
    arm = ramp(x, 150, 185) * ramp(z, 850, 900)
    hand = ramp(x, 150, 185) * (1 - ramp(z, 850, 900))
    leg = (1 - ramp(x, 150, 185)) * (1 - ramp(z, 860, 930)) * ramp(z, 90, 170)
    knee = np.exp(-(((z - 482) / 45) ** 2)) + np.exp(-(((z - 1115) / 40) ** 2)) * (x > 150)
    high = ramp(z, 1440, 1500)
    much = arm + 0.35 * hand + leg + 0.7 * trunk
    return much * (1 - 0.6 * knee) * (1 - 0.8 * high)


def swell(work):
    """The reference muscles are slimmer than these men's skins, which would
    leave three centimetres of fat on a forearm. Let muscle fill most of that
    gap: move it outwards by what the fat layer gives up, less and less with
    depth and not at all beside a bone. One smooth step never folds."""
    depth = np.load(work / "depth.npy")
    p, spine = np.load(work / "muscle.p.npy", "r"), np.load(work / "bone.p.npy", "r")
    bone = np.zeros(depth.shape, bool)
    bone[coarse_cells(spine)] = True
    x = (LOW[0] + (np.arange(depth.shape[0]) + 0.5) * COARSE)[:, None, None]
    z = (LOW[2] + (np.arange(depth.shape[2]) + 0.5) * COARSE)[None, None, :]
    room = np.clip((ndimage.distance_transform_edt(~bone) * COARSE - 1) / 10, 0, 1)
    above = envelope(depth.shape, p, spine)
    spare = np.maximum(depth + above - 4.0, 0) * 0.95 * places(x, z) * np.clip(1 + above / 42, 0, 1)
    amount = ndimage.gaussian_filter((spare * room).astype(np.float32), 2.0)
    outward = -np.stack(np.gradient(ndimage.gaussian_filter(depth, 3.0)), 0)
    outward /= np.maximum(np.linalg.norm(outward, axis=0), 1.0)
    np.save(work / "swell.npy", (outward * amount).astype(np.float32))


def vessels(work, bones):
    """The source has no arteries below the elbow or the knee. Run the main
    ones, their paired veins and the veins under the skin along the two bones
    of each forearm and lower leg, where anatomy puts them."""
    p = np.load(work / "bone.p.npy", "r")
    depth = np.load(work / "depth.npy", "r")
    order = np.argsort(bones, kind="stable")
    edges = np.flatnonzero(np.diff(bones[order], prepend=-1, append=1 << 20))
    pieces = [np.array(p[order[i:j]]) for i, j in zip(edges, edges[1:])]
    box = np.array([(*q.min(0), *q.max(0)) for q in pieces])
    middle, tall = (box[:, :3] + box[:, 3:]) / 2, box[:, 5] - box[:, 2]

    def under(start, direction, wanted):
        """Walk outwards until only `wanted` millimetres of skin and fat remain."""
        q = start[None] + direction[None] * np.arange(0, 90, 0.5)[:, None]
        d = ndimage.map_coordinates(depth, ((q - LOW) / COARSE - 0.5).T, order=1, mode="nearest")
        shallow = np.flatnonzero(d < wanted)
        return q[shallow[0]] if len(shallow) else q[-1]

    out = []

    def run(points, radius, sort):
        out.extend([a.tolist(), b.tolist(), radius, sort] for a, b in zip(points, points[1:]))

    def bundle(points, radius, vein, across):
        run(points, radius, 1)
        for side in (-1, 1):
            run(points + across * side * (radius + vein + 0.2), vein, 2)

    up = np.array([0, 0, 1.0])
    for side in (-1, 1):
        for arm in (True, False):
            wide = np.abs(middle[:, 0]) > 170
            low, high, least = (800, 1190, 180) if arm else (30, 540, 250)
            two = np.flatnonzero((middle[:, 0] * side > 0) & (wide == arm) & (tall > least)
                                 & (box[:, 2] > low) & (box[:, 5] < high))
            if len(two) != 2:
                raise ValueError("Expected two bones in each forearm and lower leg")
            foot, head = box[two, 2].max() + 4, box[two, 5].min() - 14
            levels = np.arange(foot, head, 10.0)
            rows = []
            for z in levels:
                rows.append([])
                for k in two:
                    q = pieces[k][np.abs(pieces[k][:, 2] - z) < 2.5]
                    c = q.mean(0)
                    rows[-1].append((c, np.linalg.norm((q - c)[:, :2], axis=1).mean()))
            # The radius is the wide one at the wrist, the tibia everywhere.
            sample = rows[1] if arm else rows[len(rows) // 2]
            if sample[0][1] < sample[1][1]:
                rows = [r[::-1] for r in rows]
            main, other = (np.array([r[i][0] for r in rows]) for i in (0, 1))
            wide_main, wide_other = (np.array([r[i][1] for r in rows])[:, None] for i in (0, 1))
            across = unit((main - other) * (1, 1, 0))
            front = np.cross(across, up)
            if arm:
                # The palm faces the thigh. Follow that side up the forearm.
                flip = np.sign(front[0, 0] * -side)
                front *= np.cumprod(np.r_[flip, np.sign((front[1:] * front[:-1]).sum(1))])[:, None]
            else:
                front *= -np.sign(front[:, 1:2])
            t = np.linspace(0, 1, len(levels))[:, None]
            if arm:
                fork = np.clip((t - 0.72) / 0.28, 0, 1)
                join = (main + other) / 2 + front * 15
                a = main + front * (wide_main + 4.5) + across * wide_main * 0.3
                b = other + front * (wide_other + 6.5) + across * 2.5
                bundle(a + (join - a) * fork, 1.45, 0.85, across)
                bundle(b + (join - b) * fork, 1.4, 0.8, across)
                run(np.array([under(c, unit(x + 0.35 * f), 3.4) for c, x, f in zip(main, across, front)]), 1.5, 2)
                run(np.array([under(c, unit(-x + 0.3 * f), 3.4) for c, x, f in zip(other, across, front)]), 1.4, 2)
            else:
                low_ = np.clip(1 - t / 0.3, 0, 1)
                a = main - across * np.linalg.norm(main - other, axis=1)[:, None] * 0.55 + front * 4
                a += (main + front * (wide_main + 6) - across * 3 - a) * low_
                b = main - front * (wide_main + 9) + across * (low_ * 5 - 3)
                c = other - front * (wide_other + 5) + across * 3
                bundle(a, 1.6, 0.95, across)
                bundle(b, 1.8, 1.05, across)
                bundle(c, 1.3, 0.85, across)
                run(np.array([under(c, unit(x + 0.3 * f), 3.8) for c, x, f in zip(main, across, front)]), 1.7, 2)
                back = (main + other) / 2
                run(np.array([under(c, -f, 4.2) for c, f in zip(back, front)]), 1.35, 2)
    (work / "vessels.json").write_text(json.dumps(out), encoding="utf8")


def finish(group, work, man):
    out = work / man
    p, t = np.load(out / f"{group}.p.npy").astype(np.float64), np.load(work / f"{group}.t.npy")
    if group in ("muscle", "blood", "nerve"):
        shift = np.load(out / "swell.npy", "r")
        at = ((p - LOW) / COARSE - 0.5).T
        p += np.stack([ndimage.map_coordinates(shift[k], at, order=1, mode="nearest") for k in range(3)], 1)
        np.save(out / f"{group}.p.npy", p.astype(np.float32))
    n = smooth_normals(p, t)
    np.save(out / f"{group}.n.npy", n)
    z = p[:, 2].astype(np.float32)[t]
    np.save(out / f"{group}.z.npy", np.stack([z.min(1), z.max(1)], 1))
    if group == "muscle":
        kind, mesh = np.load(work / "muscle.k.npy"), np.load(work / "muscle.m.npy").copy()
        # Insertion vertices store a weight where the others name a mesh.
        odd = kind == INSERTION
        named = np.flatnonzero(~odd)
        near = cKDTree(p[named]).query(p[odd])[1]
        weight = mesh[odd] / 65535.0
        mesh[odd] = mesh[named[near]]
        tendon = np.where(kind == CORD, 1.0, 0.0)
        tendon[odd] = weight
        np.save(out / "muscle.f.npy", fibres(p, n, mesh))
        np.save(out / "muscle.m.npy", mesh)
        np.save(out / "muscle.w.npy", np.round(tendon * 255).astype(np.uint8))


def exterior(path, item, work):
    """Skin and the permanent cover as points, and the depth below them on a
    coarse grid. Close to the skin the slabs measure it again in detail."""
    nv, nt = item["vertices"], item["triangles"]
    v = np.memmap(path.parent / (item["asset"] + ".bin"), "<f4", "r", shape=(nv, 16))
    t = np.memmap(path.parent / (item["asset"] + ".bin"), "<u4", "r", offset=64 * nv, shape=(nt, 3))
    first, use = 0, []
    for section in item["sections"]:
        if section["layer"] in ("skin", "cloth"):
            use.append(np.array(t[first : first + section["triangles"]]).astype(np.int64))
        first += section["triangles"]
    tri = np.array(v[:, :3])[np.concatenate(use)].astype(np.float64) * 1000
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    normal = np.cross(b - a, c - a)
    longest = np.sqrt(np.max([((m - n) ** 2).sum(1) for m, n in ((a, b), (b, c), (c, a))], 0))
    keep = np.linalg.norm(normal, axis=1) > 1e-9
    tri, normal, longest = tri[keep], unit(normal[keep]), longest[keep]
    points, normals = [], []
    steps = np.clip(np.ceil(longest / 1.4).astype(int), 1, 40)
    for s in np.unique(steps):
        i, j = np.meshgrid(np.arange(s), np.arange(s), indexing="ij")
        ok = i + j < s
        u, w = (i[ok] + 1 / 3) / s, (j[ok] + 1 / 3) / s
        some = tri[steps == s]
        q = some[:, None, 0] * (1 - u - w)[None, :, None] + some[:, None, 1] * u[None, :, None]
        q = q + some[:, None, 2] * w[None, :, None]
        points.append(q.reshape(-1, 3))
        normals.append(np.repeat(normal[steps == s], len(u), 0))
    points, normals = np.concatenate(points), np.concatenate(normals)
    cells = tuple(np.floor((points - LOW) / COARSE).astype(int).T)
    shell = np.zeros(BRICKS * BRICK // COARSE, bool)
    shell[cells] = True
    # Eyes and nostrils leave gaps in some directions, never in all three.
    votes = np.zeros(shell.shape, np.uint8)
    for axis in range(3):
        for k in range(shell.shape[axis]):
            at = [slice(None)] * 3
            at[axis] = k
            votes[tuple(at)] += ndimage.binary_fill_holes(shell[tuple(at)])
    inside = (votes >= 2) | shell
    # Measured from the air, because the cover is closed by caps that lie
    # inside the thighs and the waist.
    depth = ndimage.distance_transform_edt(inside) - 1
    depth = np.where(inside, depth, -ndimage.distance_transform_edt(~inside)) * COARSE
    np.save(work / "depth.npy", depth.astype(np.float32))
    outer = depth[cells] < 2.5 * COARSE
    np.save(work / "skin.p.npy", points[outer].astype(np.float32))
    np.save(work / "skin.n.npy", normals[outer].astype(np.float32))


def crossings(p, t, axis, low, shape):
    """Winding of every cell centre, by rays along `axis`. Orientation makes
    overlapping closed muscles add up, so any positive count is inside."""
    u, v = [k for k in range(3) if k != axis]
    q = p - low + np.array([1.7e-4, 2.9e-4, 2.3e-4])
    a, b, c = q[t[:, 0]], q[t[:, 1]], q[t[:, 2]]
    lo = np.ceil(np.minimum(np.minimum(a, b), c)).astype(np.int64)
    hi = np.floor(np.maximum(np.maximum(a, b), c)).astype(np.int64)
    lo[:, u], hi[:, u] = np.maximum(lo[:, u], 0), np.minimum(hi[:, u], shape[u] - 1)
    lo[:, v], hi[:, v] = np.maximum(lo[:, v], 0), np.minimum(hi[:, v], shape[v] - 1)
    nu, nv = hi[:, u] - lo[:, u] + 1, hi[:, v] - lo[:, v] + 1
    use = np.flatnonzero((nu > 0) & (nv > 0))
    a, b, c, lo, nu, nv = a[use], b[use], c[use], lo[use], nu[use], nv[use]
    many = nu * nv
    row = np.repeat(np.arange(len(use)), many)
    k = np.arange(len(row)) - np.repeat(np.cumsum(many) - many, many)
    iu, iv = lo[row, u] + k // nv[row], lo[row, v] + k % nv[row]
    a, b, c = a[row], b[row], c[row]

    def edge(m, n):
        return (n[:, u] - m[:, u]) * (iv - m[:, v]) - (n[:, v] - m[:, v]) * (iu - m[:, u])

    wa, wb, wc = edge(b, c), edge(c, a), edge(a, b)
    area = wa + wb + wc
    hit = ((wa >= 0) & (wb >= 0) & (wc >= 0) | (wa <= 0) & (wb <= 0) & (wc <= 0)) & (area != 0)
    wa, wb, wc, area = wa[hit], wb[hit], wc[hit], area[hit]
    where = (wa * a[hit, axis] + wb * b[hit, axis] + wc * c[hit, axis]) / area
    # The projected area is the normal's component along x and z, minus y.
    turn = np.where((area > 0) ^ (axis == 1), -1, 1)
    at = np.clip(np.ceil(where), 0, shape[axis]).astype(np.int64)
    cells = [None] * 3
    cells[u], cells[v], cells[axis] = iu[hit], iv[hit], at
    extent = list(shape)
    extent[axis] += 1
    count = np.zeros(extent, np.int16)
    np.add.at(count.reshape(-1), np.ravel_multi_index(cells, extent), turn.astype(np.int16))
    np.cumsum(count, axis=axis, out=count)
    end = np.take(count, -1, axis=axis)
    inside = count[tuple(slice(n) for n in shape)] > 0
    return inside, np.expand_dims(end != 0, axis)


def solid(p, t, low, shape):
    """Ask twice, with rays along x and along y. A few source surfaces have
    open seams, so let the neighbourhood settle any cell they disagree on."""
    if not len(t):
        return np.zeros(shape, bool)
    a, bad_a = crossings(p, t, 0, low, shape)
    b, bad_b = crossings(p, t, 1, low, shape)
    good_a, good_b = np.broadcast_to(~bad_a, shape), np.broadcast_to(~bad_b, shape)
    inside = np.where(good_a, a, np.where(good_b, b, a & b))
    sure = (a == b) & good_a & good_b
    odd = np.argwhere(~sure & (a | b))
    if len(odd):
        votes, count = np.zeros(len(odd)), np.zeros(len(odd))
        top = np.array(shape) - 1
        for d in np.ndindex(5, 5, 5):
            at = tuple(np.clip(odd + np.array(d) - 2, 0, top).T)
            count += sure[at]
            votes += sure[at] & a[at]
        settled = count >= 25
        inside[tuple(odd[settled].T)] = votes[settled] > 0.5 * count[settled]
    return inside


def nearest(p, n, low, shape, cells):
    """Distance to the surface itself, and its closest vertex. A transform of
    the occupied cells finds the vertex, its tangent plane gives the rest."""
    at = np.floor(p - low + 0.5).astype(np.int64)
    ok = ((at >= 0) & (at < shape)).all(1)
    if not ok.any():
        return np.full(len(cells), 99.0), np.full(len(cells), -1, np.int64)
    ids = np.flatnonzero(ok)
    # Where a cell holds several, keep the vertex nearest to its centre.
    off = ((p[ids] - low - at[ids]) ** 2).sum(1)
    ids = ids[np.argsort(-off, kind="stable")]
    owner = np.full(shape, -1, np.int32)
    owner[tuple(at[ids].T)] = ids
    near = ndimage.distance_transform_edt(owner < 0, return_distances=False, return_indices=True)
    j = owner[tuple(near[k][tuple(cells.T)] for k in range(3))].astype(np.int64)
    offset = cells + low - p[j]
    height = np.abs((offset * n[j]).sum(1))
    side = np.sqrt(np.maximum((offset**2).sum(1) - height**2, 0))
    return np.hypot(height, np.maximum(side - 1.1, 0)), j


def tint(mesh):
    """One stable byte per muscle, never 0."""
    return (np.asarray(mesh, np.int64) * 157 + 91) % 255 + 1


def settle(label):
    """Where two source muscles overlap, the nearest surface flickers between
    them. Give each cell the muscle that fills most of its surroundings."""
    some = np.unique(label[label > 0])
    if len(some) < 2:
        return label
    code = np.random.default_rng(7).normal(size=(len(some) + 1, 6)).astype(np.float32)
    code /= np.linalg.norm(code, axis=1, keepdims=True)
    code[0] = 0
    compact = np.zeros(int(some[-1]) + 1, np.int32)
    compact[some] = np.arange(1, len(some) + 1)
    small = compact[label]
    around = np.stack([ndimage.gaussian_filter(code[small, k], 2.2, truncate=2.5) for k in range(6)], -1)
    best, score = small.copy(), (around * code[small]).sum(-1)
    steps = [(3, 0, 0), (0, 3, 0), (0, 0, 3), (2, 2, 0), (2, -2, 0)]
    for shift in steps + [tuple(-v for v in s) for s in steps]:
        other = np.roll(small, shift, (0, 1, 2))
        value = np.where(other > 0, (around * code[other]).sum(-1), -9)
        better = (value > score) & (small > 0)
        best[better], score[better] = other[better], value[better]
    return np.r_[0, some][best]


def slab(args):
    """One layer of the body. Arms and legs are separate blocks, so that the
    air between them costs nothing."""
    work, first = args
    coarse = np.load(work / "depth.npy", "r")
    step = BRICK // COARSE
    part = np.array(coarse[:, :, max(first * step - 2, 0) : (first + SLAB) * step + 2]) > -6
    wide = part.any((1, 2)).reshape(-1, step).any(1)
    edges = np.flatnonzero(np.diff(np.r_[False, wide, False]))
    out = []
    for x0, x1 in edges.reshape(-1, 2):
        deep = np.flatnonzero(part[x0 * step : x1 * step].any((0, 2)))
        corner = np.array([x0, deep[0] // step, first])
        end = np.array([x1, deep[-1] // step + 1, min(first + SLAB, BRICKS[2])])
        out += block(work, coarse, corner, end)
    return first, out


def block(work, coarse, corner, end):
    # Work with a margin so that surfaces just outside still count.
    low = LOW + corner * BRICK - PAD
    shape = tuple(int(v) for v in (end - corner) * BRICK + 2 * PAD)
    inner = tuple(slice(PAD, n - PAD) for n in shape)
    grid = np.stack(np.meshgrid(*[np.arange(PAD, n - PAD) for n in shape], indexing="ij"), -1)
    cells = grid.reshape(-1, 3)
    rough = ndimage.map_coordinates(coarse, ((cells + low - LOW + 0.5) / COARSE - 0.5).T, order=1, mode="nearest")
    cells, rough = cells[rough > -7], rough[rough > -7]

    def pick(name):
        p = np.load(work / f"{name}.p.npy", "r")
        some = np.flatnonzero((p[:, 2] > low[2] - 1) & (p[:, 2] < low[2] + shape[2] + 1))
        return some, np.array(p[some]), np.array(np.load(work / f"{name}.n.npy", "r")[some])

    _, sp, sn = pick("skin")
    away, j = nearest(sp, sn, low, shape, cells)
    outward = ((cells + low - sp[j]) * sn[j]).sum(1) if len(sp) else np.zeros(len(cells))
    side = np.where(np.abs(rough) >= COARSE, rough < 0, outward > 0)
    fine = np.where(side, -away, away)
    blend = np.clip((away - 5) / 2, 0, 1)
    depth = np.where(away > PAD - 1, rough, fine * (1 - blend) + rough * blend)
    whole = np.full(shape, -7.0, np.float32)
    whole[tuple(cells.T)] = depth
    depth = ndimage.gaussian_filter(whole, 0.8)[tuple(cells.T)]
    use = depth > -2.5
    cells, depth = cells[use], depth[use]
    if not len(cells):
        return []

    def group(name):
        some, p, n = pick(name)
        away, owner = nearest(p, n, low, shape, cells)
        z = np.load(work / f"{name}.z.npy", "r")
        near = np.flatnonzero((z[:, 1] >= low[2] - 1) & (z[:, 0] <= low[2] + shape[2] + 1))
        t = np.load(work.parent / f"{name}.t.npy", "r")[near]
        if len(t):
            ids, local = np.unique(t, return_inverse=True)
            corners = np.array(np.load(work / f"{name}.p.npy", "r")[ids], np.float64)
            inside = solid(corners, local.reshape(-1, 3), low, shape)[tuple(cells.T)]
        else:
            inside = np.zeros(len(cells), bool)
        return np.where(inside, away, -away), np.where(owner >= 0, some[owner] if len(some) else 0, -1)

    bone, _ = group("bone")
    flesh, owner = group("muscle")
    blood, who = group("blood")
    nerve, _ = group("nerve")
    organ, part = group("organ")
    named = owner >= 0
    pick_ = np.where(named, owner, 0)
    mesh = np.where(named, np.load(work / "muscle.m.npy", "r")[pick_].astype(np.int64), -1)
    name = np.where(named, tint(mesh), 0)
    spread = np.zeros((2, *shape), np.float32)
    spread[(0, *cells.T)] = np.where(named, np.load(work / "muscle.w.npy", "r")[pick_], 0)
    spread[(1, *cells.T)] = named
    spread = np.stack([ndimage.gaussian_filter(v, 1.5)[tuple(cells.T)] for v in spread])
    tendon = np.where(named, spread[0] / np.maximum(spread[1], 1e-3), 0)
    grain = np.where(named[:, None], np.load(work / "muscle.f.npy", "r")[pick_], 128)
    tubes, organs = np.zeros(256, np.uint8), np.zeros(256, np.uint8)
    for code, value in TUBES.items():
        tubes[code] = value
    for code, value in ORGANS.items():
        organs[code] = value << 2
    kind = np.where(who >= 0, tubes[np.load(work.parent / "blood.k.npy", "r")[np.maximum(who, 0)]], 0)
    row = np.full(shape, -1, np.int32)
    row[tuple(cells.T)] = np.arange(len(cells))
    for a, b, radius, sort in json.loads((work / "vessels.json").read_text(encoding="utf8")):
        a, b = np.array(a) - low, np.array(b) - low
        lo = np.maximum(np.floor(np.minimum(a, b) - radius - 7).astype(int), 0)
        hi = np.minimum(np.ceil(np.maximum(a, b) + radius + 8).astype(int), shape)
        if (hi <= lo).any():
            continue
        reach = row[tuple(slice(*v) for v in zip(lo, hi))]
        reach = reach[reach >= 0]
        q, axis = cells[reach] - a, b - a
        t = np.clip(q @ axis / (axis @ axis), 0, 1)
        here = radius - np.linalg.norm(q - t[:, None] * axis, axis=1)
        nearer = here > blood[reach]
        blood[reach[nearer]], kind[reach[nearer]] = here[nearer], sort
    # A nerve beside an artery stays outside it.
    nerve = np.minimum(nerve, -blood - 0.3)
    kind = np.where(nerve > blood, 3, kind)
    tube = np.maximum(blood, nerve)
    kind = kind | np.where(part >= 0, organs[np.load(work.parent / "organ.k.npy", "r")[np.maximum(part, 0)]], 0)
    # Muscles of a living limb are packed. Close the gaps between them, leave
    # tendons thin, and keep the septum where two of them meet.
    where = cells + low + 0.5
    grow = 6 * places(where[:, 0], where[:, 2]) * (1 - tendon / 255) + 0.4
    flesh = flesh + np.clip(np.minimum(grow, depth - 3.6 - flesh), 0, None) * np.clip((depth - 3) / 4, 0, 1)
    label = np.zeros(shape, np.int32)
    label[tuple(cells.T)] = np.where(flesh > -1.5, mesh + 1, 0)
    label = settle(label)
    edge = np.zeros(shape, bool)
    for k in range(3):
        one, two = [slice(None)] * 3, [slice(None)] * 3
        one[k], two[k] = slice(None, -1), slice(1, None)
        a, b = label[tuple(one)], label[tuple(two)]
        differ = (a != b) & (a > 0) & (b > 0)
        edge[tuple(one)] |= differ
        edge[tuple(two)] |= differ
    septum = ndimage.distance_transform_edt(~edge).astype(np.float32)
    septum = ndimage.gaussian_filter(np.minimum(septum, 8), 0.8)[tuple(cells.T)]
    flesh = np.minimum(flesh, septum - 0.62)
    mesh = label[tuple(cells.T)]
    name = np.where(mesh > 0, tint(mesh), name)
    # A narrow shaft has a thick wall and a wide joint end a thin one.
    thick = np.full(shape, -9.0, np.float32)
    thick[tuple(cells.T)] = bone
    thick = ndimage.maximum_filter(thick[::2, ::2, ::2], 11)[tuple((cells // 2).T)]
    wall = np.clip(3.6 - 0.22 * (thick - 4), 1.0, 3.6)
    name = np.where(bone > -1, np.round(wall * 50), name)
    # The fitted layers graze each other in places. Bone keeps its shape,
    # skin keeps its thickness, and muscle gives way to both.
    bone = np.minimum(bone, depth - 1.6)
    flesh = np.minimum(np.minimum(flesh, depth - 2.4), -bone - 0.15)

    def code(value):
        return np.clip(np.round(128 + 20 * value), 0, 255).astype(np.uint8)

    values = dict(bone=code(bone), flesh=code(flesh), tube=code(tube), organ=code(organ),
                  depth=np.clip(np.round(depth * 4), 0, 255).astype(np.uint8),
                  tendon=np.clip(np.round(tendon), 0, 255).astype(np.uint8),
                  name=name.astype(np.uint8), kind=kind.astype(np.uint8))
    # Outside, every distance reads as far away and the depth as zero.
    dense = {k: np.full(shape, k in ("bone", "flesh", "tube", "organ"), np.uint8) for k in FIELDS}
    axis = np.full((*shape, 2), 128, np.uint8)
    full = np.zeros(shape, bool)
    at = tuple(cells.T)
    for k in FIELDS:
        dense[k][at] = values[k]
        dense[k] = dense[k][inner]
    axis[at] = grain
    full[at] = True
    axis, full = axis[inner][2::4, 2::4, 2::4], full[inner]
    out = []
    for x, y, z in np.ndindex(*(np.array(full.shape) // BRICK)):
        s = tuple(slice(k * BRICK, (k + 1) * BRICK) for k in (x, y, z))
        if not full[s].any():
            continue
        g = tuple(slice(k * BRICK // 4, (k + 1) * BRICK // 4) for k in (x, y, z))
        # Store x fastest, then y, then z, one field after another.
        raw = b"".join(dense[k][s].transpose(2, 1, 0).tobytes() for k in FIELDS)
        raw += axis[g].transpose(2, 1, 0, 3).tobytes()
        out.append((x + int(corner[0]), y + int(corner[1]), z + int(corner[2]), zlib.compress(raw, 4)))
    return out


def strands(path, item, height):
    """Every hair that bends with the skin: its first vertex in the body file,
    how many follow, and its root in sixteenths of a millimetre."""
    nv, nt = item["vertices"], item["triangles"]
    v = np.memmap(path.parent / (item["asset"] + ".bin"), "<f4", "r", shape=(nv, 16))
    t = np.memmap(path.parent / (item["asset"] + ".bin"), "<u4", "r", offset=64 * nv, shape=(nt, 3))
    first, found = 0, []
    for section in item["sections"]:
        faces = t[first : first + section["triangles"]]
        first += section["triangles"]
        if section["layer"] != "hair":
            continue
        low, high = faces.min(1), np.maximum.accumulate(faces.max(1))
        # Hair of the head that starts above the jaw rides on the skull.
        if v[low[0] : high[-1] + 1, 2].min() > 1.511 + height:
            continue
        starts = low[np.r_[0, np.flatnonzero(low[1:] > high[:-1]) + 1]]
        counts = np.diff(np.r_[starts, high[-1] + 1])
        roots = np.round(np.array(v[:, :3][starts]) * 16000).astype(int)
        table = np.zeros(len(starts), [("first", "<u4"), ("root", "<i2", 3), ("count", "<u2")])
        table["first"], table["root"], table["count"] = starts, roots, np.minimum(counts, 65535)
        found.append(table)
    return np.concatenate(found) if found else np.zeros(0, "V12")


def write(path, height, spread, slabs, hair):
    """A 48-byte header (HGF1, version, stature, spread, lowest corner in mm,
    bricks per axis, place and number of the hairs), then an offset and length
    per brick in z, y, x order. An absent brick has length 0. Each brick
    inflates to 4096 bytes per entry of
    FIELDS, x fastest, then 64 octahedral fibre directions on a 4 mm grid.
    bone, flesh, tube and organ hold 128 + 20 mm of signed distance, positive
    inside. depth holds quarter millimetres below the skin. kind holds a tube
    type in bits 0 and 1 and an organ type in bits 2 to 4. name is one tint per
    muscle, or 50 times the wall thickness in mm where there is bone."""
    index = np.zeros((BRICKS[2], BRICKS[1], BRICKS[0], 2), "<u4")
    # Offsets count 16-byte units from the start of the file.
    base = struct.calcsize("<4sIff3i3I2I") + index.nbytes
    base = (base + 15) & ~15
    body, at = [], base
    for _, bricks in sorted(slabs):
        for x, y, z, data in bricks:
            index[z, y, x] = at // 16, len(data)
            pad = -len(data) % 16
            body.append(data + bytes(pad))
            at += len(data) + pad
    size = *map(int, LOW), *map(int, BRICKS)
    header = struct.pack("<4sIff3i3I2I", b"HGF1", 2, height, spread, *size, at // 16, len(hair))
    head = header + index.tobytes()
    body.append(hair.tobytes())
    partial = path.with_suffix(".part")
    with partial.open("wb") as out:
        out.write(head + bytes(base - len(head)))
        out.writelines(body)
    partial.replace(path)
    return at + hair.nbytes


def bake(folder, residents, decoder, jobs, keep):
    if keep:
        keep.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=keep) as temp, ProcessPoolExecutor(jobs) as pool:
        work = Path(temp)
        for group, points, faces in pool.map(load, *zip(*[(folder, g, work, decoder) for g in GROUPS])):
            print(f"{group}: {points} points, {faces} faces", flush=True)
        for number, path in enumerate(residents):
            doc = json.loads(path.read_text(encoding="utf8"))
            h, spread = doc["motion"]["stature"], doc["motion"].get("spread", 0)
            man = work / f"man-{number}"
            man.mkdir()
            skin = next(i for i in doc["items"] if i["slot"] == "body")
            exterior(path, skin, man)
            splay = Stance.splay + math.degrees(spread)
            list(pool.map(fit, *zip(*[(g, work, man.name, h, splay) for g in GROUPS])))
            swell(man)
            vessels(man, np.load(work / "bone.m.npy").astype(np.int64))
            list(pool.map(finish, GROUPS, [work] * len(GROUPS), [man.name] * len(GROUPS)))
            starts = [(man, k) for k in range(0, int(BRICKS[2]), SLAB)]
            slabs = list(pool.map(slab, starts))
            output = path.with_name("flesh.hgf")
            size = write(output, h, spread, slabs, strands(path, skin, h))
            count = sum(len(b) for _, b in slabs)
            print(f"{output}: {count} bricks, {size / 2**20:.0f} MB", flush=True)


if __name__ == "__main__":
    opts = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    opts.add_argument("folder", type=Path, help="full registered bake with every internal page")
    opts.add_argument("residents", nargs="+", type=Path)
    opts.add_argument("--decoder", type=Path, help="optional HumanGenProc compressed page reader")
    opts.add_argument("--jobs", type=int, default=6)
    opts.add_argument("--work", type=Path, help="folder with a few free GB for temporary arrays")
    args = opts.parse_args()
    bake(args.folder, args.residents, args.decoder, args.jobs, args.work)
