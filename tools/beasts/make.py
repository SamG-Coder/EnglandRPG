"""Make a horse, step by step: `make.py WORK body flat paint`. Each step leaves its result in WORK.

    body   the skin as a mesh, and what carries each place of it
    bend   grey pictures of poses that ask much of the skin
    flat   the skin cut into flat pieces, side by side in one chart
    paint  the colour, the relief and the shine in that chart
    small  eyes and iron
    hair   mane, tail and feather
    pack   the files that the engine reads, in the folder beside WORK
"""
import sys
import time
from pathlib import Path

import numpy as np
import torch

import chart
import coat
import hair
import look
import mesh
import pony
import rig
from field import read

TRIANGLES = 370_000
# Texels of the chart, and how much closer it looks at the head than at the rest.
CHART = (2880, 2912)
CLOSER = 1.4
START = time.time()


def say(*what):
    print(f"{time.time() - START:6.1f} s ", *what, flush=True)


def smooth_normals(field, p):
    """Which way the skin faces, from the field and not from the triangles."""
    s = look.Sampler(field)
    n = read(s.normal(torch.tensor(p, dtype=torch.float32), 0.0012)).astype(float)
    n[:, 0] = np.where(np.abs(p[:, 0]) < 1e-6, 0, n[:, 0])
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)


def body(work):
    f = pony.body(0.005, 0.00125)
    say("field", list(f.value.shape))
    p, t = mesh.reduce(*mesh.surface(f), TRIANGLES)
    say("mesh", len(p), "places", len(t), "triangles")
    n = smooth_normals(f, p)
    flat = mesh.normals(p, t)
    # Deep in a fold the field can look the wrong way.
    n = np.where((n * flat).sum(1, keepdims=True) > 0.2, n, flat)
    k = rig.Skeleton()
    w, own = rig.weigh(p, t, k)
    say("weights")
    np.savez(work / "body.npz", p=p, t=t.astype(np.int32), n=n, own=own, w=w.astype(np.float32))
    for name, (j, at) in k.points.items():
        d = look.Sampler(f)(torch.tensor(at[None], dtype=torch.float32))
        print(f"  {name:18} {k.names[j]:20} {float(d) * 1000:7.1f} mm from the skin")
    print("  withers", round(float(p[np.abs(p[:, 1] + 0.40) < 0.03][:, 2].max()), 4), " length",
          round(float(np.ptp(p[(p[:, 2] < 1.2) & (p[:, 2] > 0.75) & (p[:, 1] > -0.85)][:, 1])), 3))  # fmt: skip


POSES = {
    "stand": ({}, {}),
    "graze": ({"trunk": (4, 0, 0), "neck-1": (68, 0, 0), "neck-2": (18, 0, 0), "neck-3": (-8, 0, 0), "head": (-44, 0, 0)}, {}),
    "flank": ({"neck-1": (8, 0, 36), "neck-2": (0, 0, 42), "neck-3": (0, 0, 42), "head": (0, 0, 34)}, {}),
    "canter-1": ({
        "blade-left": (-14, 0, 0), "shoulder-left": (-24, 0, 0), "elbow-left": (-8, 0, 0), "fore-fetlock-left": (-12, 0, 0),
        "blade-right": (13, 0, 0), "shoulder-right": (22, 0, 0), "elbow-right": (12, 0, 0), "fore-fetlock-right": (-35, 0, 0),
        "hip-left": (30, 0, 0), "stifle-left": (-16, 0, 0), "hock-left": (22, 0, 0), "hind-fetlock-left": (-20, 0, 0),
        "hip-right": (-30, 0, 0), "stifle-right": (24, 0, 0), "hock-right": (-26, 0, 0),
    }, {}),
    "canter-2": ({
        "blade-left": (-9, 0, 0), "shoulder-left": (-22, 0, 0), "elbow-left": (-50, 0, 0), "knee-left": (105, 0, 0),
        "fore-fetlock-left": (55, 0, 0), "fore-coffin-left": (20, 0, 0),
        "hip-left": (-24, 0, 0), "stifle-left": (48, 0, 0), "hock-left": (-62, 0, 0), "hind-fetlock-left": (45, 0, 0),
        "hind-coffin-left": (15, 0, 0),
    }, {}),
    "blink": ({"jaw": (8, 0, 0)}, {}),
}  # fmt: skip


def whole(k, **shares):
    """Lids and ears turned by a share of their whole turn."""
    from scipy.spatial.transform import Rotation

    names = {name.replace("_", "-"): share for name, share in shares.items()}
    return {name: Rotation.from_rotvec(np.radians(k.whole[name]) * share).as_euler("xyz", degrees=True) for name, share in names.items()}


def bend(work, names=None):
    d = np.load(work / "body.npz")
    k = rig.Skeleton()
    hold = rig.three(d["w"].astype(float))
    folder = work.parent / "grey"
    folder.mkdir(exist_ok=True)
    for name in names or POSES:
        turns, moves = POSES[name]
        if name == "blink":
            turns = turns | whole(k, lid_left_upper=1, lid_left_lower=1, ear_left=0.8, ear_right=0.2)
        spin, shift = rig.pose(k, turns, moves)
        p, n = rig.follow(d["p"], d["n"], hold, spin, shift)
        j, at = k.points["muzzle"]
        muzzle = rig.turned(spin[j], at) + shift[j]
        say(name, "muzzle at", muzzle.round(3))
        views = {"stand": ("left",), "blink": ("head", "eye"), "graze": ("left", "front-quarter"), "flank": ("front-quarter", "above", "left"),
                 }.get(name, ("left", "right", "front-quarter", "back-quarter"))  # fmt: skip
        for view in views:
            eye, to, fov = look.VIEWS[view]
            if name in ("graze", "flank", "canter-1", "canter-2"):
                fov *= 1.12
            mesh.picture(p, d["t"], n, eye, to, fov, (900, 700), path=folder / f"bend-{name}-{view}.png")


def flat(work):
    d = np.load(work / "body.npz")
    p, t = d["p"], d["t"]
    region = np.median(rig.regions(d["own"], rig.Skeleton())[t], axis=1).astype(int)
    closer = np.where((region > 0) & (region < 4), CLOSER, 1.0)
    old, t, lie, own = chart.flatten(p, t, region, closer)
    uv, scale = chart.pack(lie, t, own, CHART)
    say(own.max() + 1, "pieces,", len(old), "corners,", round(scale), "texels to a metre")
    np.savez(work / "flat.npz", old=old, t=t.astype(np.int32), uv=uv)


def paint(work):
    from scipy.ndimage import distance_transform_edt

    d, f = np.load(work / "body.npz"), np.load(work / "flat.npz")
    p, n, t, uv = d["p"][f["old"]], d["n"][f["old"]], f["t"], f["uv"]
    face, share = mesh.raster(uv[t], CHART)
    y, x = np.nonzero(face >= 0)
    face, share = face[y, x], share[y, x]
    say(len(face), "texels,", round(100 * len(face) / CHART[0] / CHART[1]), "of a hundred are skin")
    # The two directions of the chart on each triangle, as the engine finds them.
    e, g = p[t[:, 1:]] - p[t[:, :1]], uv[t[:, 1:]] - uv[t[:, :1]]
    sign = np.sign(g[:, 0, 0] * g[:, 1, 1] - g[:, 0, 1] * g[:, 1, 0])[:, None]
    du = (g[:, 1, 1:] * e[:, 0] - g[:, 0, 1:] * e[:, 1]) * sign
    dv = (g[:, 0, :1] * e[:, 1] - g[:, 1, :1] * e[:, 0]) * sign
    grain = coat.Grain(d["p"], d["n"])
    deep = rig.hollows(d["p"].astype(float), d["n"], d["t"])[f["old"]]
    planes = [np.zeros((CHART[1], CHART[0], 3), np.uint8) for _ in range(3)]
    for part in np.array_split(np.arange(len(face)), len(face) // 600_000 + 1):
        k, w = t[face[part]], share[part][..., None]
        q, m = (p[k] * w).sum(1), coat.unit((n[k] * w).sum(1))
        colour, rough, hair = coat.colours(coat.Place(q, m))
        tone, slope = grain(q, m)
        colour *= np.exp(0.12 * hair * tone)[:, None]
        # Dust and shade stay between the muscles, and the coat shines on top of them.
        hollow = np.clip(((deep[k] * w[..., 0]).sum(1) + 0.20) / 0.35, -0.7, 1.2)
        colour *= np.exp(-0.24 * np.minimum(4 * hair, 1) * hollow)[:, None]
        slope *= hair[:, None]
        u = coat.unit(du[face[part]] - m * (m * du[face[part]]).sum(1, keepdims=True))
        v = np.cross(m, u)
        v *= np.where((v * dv[face[part]]).sum(1, keepdims=True) < 0, -1, 1)
        bump = coat.unit(np.stack([-(slope * u).sum(1), -(slope * v).sum(1), np.ones(len(part))], 1))
        finish = np.stack([np.ones(len(part)), rough, np.zeros(len(part))], 1)
        for plane, value in zip(planes, (coat.picture(colour), 0.5 * bump + 0.5, finish)):
            plane[y[part], x[part]] = np.round(np.clip(value, 0, 1) * 255)
    say("painted")
    bare = np.ones((CHART[1], CHART[0]), bool)
    bare[y, x] = False
    i, j = distance_transform_edt(bare, return_distances=False, return_indices=True)
    planes = [plane[i, j] for plane in planes]
    chart.write(work / "bay.maps", planes)
    from PIL import Image

    for name, plane in zip(("colour", "relief", "finish"), planes):
        Image.fromarray(plane).save(work / f"bay-{name}.png")


def eyes():
    """Two balls with a brown iris and a pupil that lies across, as places, faces and light."""
    g, a, u = pony.LIDS.g, pony.LIDS.a, pony.LIDS.u
    ring = np.radians(np.concatenate([np.linspace(0, 52, 40), np.linspace(58, 180, 12)]))
    around = np.linspace(0, 2 * np.pi, 96, endpoint=False)
    far, turn = np.meshgrid(ring, around, indexing="ij")
    way = np.cos(far)[..., None] * g + np.sin(far)[..., None] * (np.cos(turn)[..., None] * a + np.sin(turn)[..., None] * u)
    size = pony.EYE_RADIUS * pony.HEAD + 0.0008 * coat.ramp(np.radians(42), 0, far)
    p = pony.grown(pony.EYE) + way * size[..., None]
    across, high = np.degrees(far) * np.cos(turn), np.degrees(far) * np.sin(turn)
    pupil = coat.ramp(1.10, 0.95, np.hypot(across / 18, high / 8.5))
    rim = coat.ramp(36, 41, np.degrees(far))
    white = coat.ramp(46, 60, np.degrees(far))
    rays = 0.75 + 0.25 * np.sin(turn * 37 + 3 * np.sin(turn * 5)) * np.sin(np.degrees(far) * 0.5)
    c = coat.linear((50, 29, 17)) * rays[..., None]
    c = c + (coat.linear((8, 7, 8)) - c) * pupil[..., None]
    c = c + (coat.linear((24, 17, 13)) - c) * rim[..., None]
    c = c + (coat.linear((120, 104, 92)) - c) * white[..., None]
    n, k = far.shape
    i = np.arange(n - 1)[:, None] * k + np.arange(k)[None]
    j = np.arange(n - 1)[:, None] * k + (np.arange(k)[None] + 1) % k
    t = np.concatenate([np.stack([i, i + k, j], 2).reshape(-1, 3), np.stack([j, i + k, j + k], 2).reshape(-1, 3)])
    p, m, c = p.reshape(-1, 3), way.reshape(-1, 3), c.reshape(-1, 3)
    if (np.cross(p[t[5000, 1]] - p[t[5000, 0]], p[t[5000, 2]] - p[t[5000, 0]]) @ m[t[5000, 0]]) < 0:
        t = t[:, ::-1]
    t = t[mesh.area(p, t) > 1e-13]
    return p, m, t, c


def shoe(f, toe, heel):
    """A band of iron below the wall of a hoof, open at the heels."""
    from skimage.measure import marching_cubes

    s = look.Sampler(f)
    h = 0.0009
    x, y, z = np.arange(0.030, 0.186, h), np.arange(toe - 0.02, heel + 0.05, h), np.arange(-0.003, 0.0115, h)
    gx, gy = np.meshgrid(x, y, indexing="ij")
    flat = np.stack([gx, gy, np.full_like(gx, pony.SHOE + 0.003)], 2).reshape(-1, 3)
    d = read(s(torch.tensor(flat, dtype=torch.float32))).reshape(gx.shape)
    # The hollow of the sole is not a border of the shoe.
    middle = (toe + heel) / 2
    d = np.where(np.hypot((gx - 0.107) / 0.040, (gy - middle) / 0.045) < 1, np.minimum(d, -0.02), d)
    from scipy.ndimage import distance_transform_edt
    from skimage.morphology import convex_hull_image

    # The iron is bent round, whatever has broken out of the horn.
    inside = convex_hull_image(d < 0)
    d = np.where(inside, -distance_transform_edt(inside), distance_transform_edt(~inside)) * h
    band = np.maximum(d - 0.0004, -(d + 0.020 - 0.004 * coat.ramp(middle, heel, gy)))
    band = np.maximum(band, np.where((np.abs(gx - 0.107) < 0.025) & (gy > middle), 0.004, -0.02))
    band = np.maximum(band, gy - (heel + 0.006))
    high = np.abs(z - pony.SHOE / 2) - pony.SHOE / 2
    a, b = band[:, :, None], high[None, None]
    k = 0.0012
    value = np.maximum(a, b) + np.maximum(k - np.abs(a - b), 0) ** 2 / (4 * k)
    from scipy.ndimage import gaussian_filter

    v, t, _, _ = marching_cubes(gaussian_filter(value, (1.0, 1.0, 0.6)), 0.0, gradient_direction="descent")
    p = np.stack([np.interp(v[:, i], np.arange(len(line)), line) for i, line in enumerate((x, y, z))], 1)
    return mesh.reduce(p, t, 2200)


def small(work):
    f = pony.body(0.006, 0.0018)
    out = {}
    p, n, t, c = eyes()
    say("eyes", len(t))
    parts = [(p, n, t, c, 0.02, 0.040, "eye-left"), (p * [-1, 1, 1], n * [-1, 1, 1], t[:, ::-1], c, 0.02, 0.040, "eye-right")]
    for end, toe, heel in (("fore", -0.597, -0.480), ("hind", 0.435, 0.548)):
        p, t = shoe(f, toe, heel)
        n = mesh.normals(p, t)
        rust = np.clip(0.5 + 0.6 * coat.noise(p, 0.012, 4) + 0.3 * coat.noise(p, 0.003, 5), 0, 1)[:, None]
        c = coat.linear((62, 58, 56)) * (1 - rust) + coat.linear((68, 53, 42)) * rust
        say("shoe", end, len(t))
        parts += [(p, n, t, c, 0.48, 0.070, f"{end}-coffin-left"), (p * [-1, 1, 1], n * [-1, 1, 1], t[:, ::-1], c, 0.48, 0.070, f"{end}-coffin-right")]
    k = rig.Skeleton()
    rows, faces, own, count, first = [], [], [], [], 0
    for p, n, t, c, rough, shine, joint in parts:
        row = np.zeros((len(p), 16), np.float32)
        row[:, 0:3], row[:, 3], row[:, 4:7], row[:, 7], row[:, 8:11], row[:, 14] = p, rough, n, shine, c, -1
        rows.append(row)
        faces.append(t + first)
        own.append(np.full(len(p), k[joint]))
        count.append(len(t))
        first += len(p)
    np.savez(work / "small.npz", rows=np.concatenate(rows), t=np.concatenate(faces), own=np.concatenate(own),
             eyes=sum(count[:2]), iron=sum(count[2:]))  # fmt: skip


def hairs(work, only=None):
    """Every hair with its colour and with what carries each of its rings."""
    from scipy.spatial import cKDTree

    f = pony.body(0.005, 0.0020)
    body_, r = hair.Body(look.Sampler(f)), np.random.default_rng(12)
    say("field")
    d, k = np.load(work / "body.npz"), rig.Skeleton()
    skin = cKDTree(d["p"])
    black, brown = (25, 21, 20), (74, 52, 38)
    out = {}
    for name, line, wide in (
        ("mane", hair.mane(body_, r, 12_000), 0.00016), ("forelock", hair.forelock(body_, r, 2_600), 0.00014),
        ("tail", hair.tail(body_, r, 12_000), 0.00017), ("feather", hair.feather(body_, r, 12_000), 0.00010),
    ):  # fmt: skip
        n, rings = line.shape[:2]
        say(name, n, "hairs", n * (rings - 1), "pieces")
        s = np.linspace(0, 1, rings)[None]
        radius = wide * r.uniform(0.7, 1.25, (n, 1)) * (1 - 0.65 * coat.ramp(0.55, 1.0, s))
        light = hair.shades(r, line, black, brown if name != "feather" else (48, 38, 32))
        rows, faces = hair.tubes(line, radius, light, r.uniform(0.30, 0.42, n))
        _, root = skin.query(line[:, 0])
        hold = np.zeros((n, rings), dtype=[("joint", "u1", 4), ("weight", "<u2", 2)])
        for part in np.array_split(np.arange(n), n // 4000 + 1):
            w = np.repeat(d["w"][root[part]].astype(np.float64)[:, None], rings, 1)
            carry(k, name, line[part], s, w)
            hold[part] = rig.three(w.reshape(-1, w.shape[2])).reshape(len(part), rings)
        out |= {f"{name}_rows": rows, f"{name}_t": faces, f"{name}_hold": np.repeat(hold.reshape(-1), 3)}
    np.savez(work / "hair.npz", **out)


def carry(k, name, line, s, w):
    """Long hair leaves the skin at its root and goes over to joints of its own."""
    long = np.concatenate([np.zeros((len(line), 1)), np.linalg.norm(np.diff(line, axis=1), axis=2).cumsum(1)], 1)
    if name == "mane":
        # The withers have no joint for hair, and what grows between the ears goes with its neighbours.
        pairs = [("trunk", "trunk"), ("neck-1", "mane-1"), ("neck-2", "mane-2"), ("neck-3", "mane-3"), ("head", "mane-3")]
        go = np.clip(long / k.hair["mane-1"], 0, 1)
        w[:] = rig.handed(w[:, 0], go, [(k[a], k[b]) for a, b in pairs])
    elif name == "forelock":
        go = np.clip(long / k.hair["forelock"], 0, 1)
        w[:] = rig.handed(w[:, 0], go, [(k["head"], k["forelock"]), (k["neck-3"], k["neck-3"])])
    elif name == "tail":
        z = k.at[[k[f"tail-{i}"] for i in range(1, 7)], 2]
        at = np.interp(-line[..., 2], -z, np.arange(6))
        i = np.minimum(at.astype(int), 4)
        f, go = at - i, coat.ramp(0.0, 0.18, s)
        w *= (1 - go)[..., None]
        a, b = np.indices(i.shape)
        w[a, b, k["tail-1"] + i] += (1 - f) * go
        w[a, b, k["tail-1"] + i + 1] += f * go


def pack(work):
    import json
    import shutil

    folder = work.parent / "bay"
    folder.mkdir(exist_ok=True)
    d, f, e = np.load(work / "body.npz"), np.load(work / "flat.npz"), np.load(work / "small.npz")
    old = f["old"]
    rows = np.zeros((len(old), 16), np.float32)
    # The chart has the roughness and the colour. This leaves them as they are.
    shine = coat.shine(coat.Place(d["p"], d["n"]))
    rows[:, 0:3], rows[:, 3], rows[:, 4:7], rows[:, 7], rows[:, 8:11] = d["p"][old], 1, d["n"][old], shine[old], 1
    rows[:, 12:14], rows[:, 14] = f["uv"] / CHART, -3
    hold = rig.three(d["w"].astype(float))[old]
    small = np.zeros(len(e["own"]), hold.dtype)
    small["joint"][:, :3] = e["own"][:, None]
    small["weight"][:, 0] = 65535
    items = []

    def write(name, rows, faces, hold, sections, chart=None):
        assert len(rows) == len(hold) and sum(n for _, n in sections) == len(faces)
        with open(folder / f"{name}.bin", "wb") as out:
            rows.astype("<f4").tofile(out)
            faces.astype("<u4").tofile(out)
        hold.tofile(folder / f"{name}.hold")
        item = {"asset": name, "vertices": len(rows), "triangles": len(faces)}
        if chart:
            item["chart"] = chart
        items.append(item | {"sections": [{"layer": layer, "triangles": int(n)} for layer, n in sections]})

    faces = np.concatenate([f["t"], e["t"] + len(rows)])
    write("skin", np.concatenate([rows, e["rows"]]), faces, np.concatenate([hold, small]),
          [("other", len(f["t"])), ("other", e["eyes"]), ("metal", e["iron"])], "bay")  # fmt: skip
    h = np.load(work / "hair.npz")
    rows, faces, hold, sections, first = [], [], [], [], 0
    for group in (("mane", "forelock"), ("tail",), ("feather",)):
        sections.append(("hair", sum(len(h[f"{name}_t"]) for name in group)))
        for name in group:
            rows.append(h[f"{name}_rows"])
            faces.append(h[f"{name}_t"] + first)
            hold.append(h[f"{name}_hold"])
            first += len(rows[-1])
    write("mane", np.concatenate(rows), np.concatenate(faces), np.concatenate(hold), sections)
    shutil.copyfile(work / "bay.maps", folder / "bay.maps")
    text = json.dumps({"version": 1, "size": 1.0, "items": items}, indent=1)
    (folder / "horse.json").write_text(text, encoding="utf-8")
    for item in items:
        print("  ", item["asset"], item["vertices"], "corners", item["triangles"], "triangles", [s["triangles"] for s in item["sections"]])
    print("  ", sum(p.stat().st_size for p in folder.iterdir()) / 1e6, "MB in", folder)


STEPS = {"body": body, "bend": bend, "flat": flat, "paint": paint, "small": small, "hair": hairs, "pack": pack}

if __name__ == "__main__":
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    for step in sys.argv[2:]:
        # Some steps take a list, such as `bend=graze,flank`.
        step, _, chosen = step.partition("=")
        STEPS[step](folder, *([chosen.split(",")] if chosen else []))
