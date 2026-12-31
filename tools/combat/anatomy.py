"""Bake a local, non-renderable contact field from full HumanGenProc layers.

Usage: python tools/combat/anatomy.py BAKED_FOLDER RESIDENT_JSON [RESIDENT_JSON...]
The fitted exterior controls contact. Internal pages never replace the covered
character or become renderable game geometry.
"""
import argparse
import hashlib
import json
import math
import re
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import distance_transform_edt

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "people"))
from rig.stance import Stance  # noqa: E402

STEP = 0.008
SHAPE = (256, 80, 128)  # z, y, x
START = np.array([-64, -40, -6], dtype=np.int32)
SKIN, CLOTH, BONE, MUSCLE, ORGANS, VESSELS = 1, 2, 4, 8, 16, 32
BITS = {**dict.fromkeys((0, 1, 3, 4, 5, 6, 8, 9, 10, 23, 24), BONE),
        14: MUSCLE, 15: VESSELS, 18: ORGANS}
# One bit for each piece of armour, in the order of src/combat/armour.rs.
ARMOUR = {slot: 1 << i for i, slot in enumerate(
    ("aketon", "mail", "plates", "aventail", "helmet", "gauntlet-right", "gauntlet-left"))}
# A mail skirt can hang this far from the thigh that it covers.
REACH = 0.080
# HumanGenProc's Full, fitted and registered v3 manifests.
MANIFESTS = {
    "41db0384122479a99a953c2189e9d5a519401cc2e3ae09c83da128e4cac20daf",
    "f4dcc5d2193a0ccf1965c72a4d56f4fc0cff9094944837266a11c6bfb6bcff61",
}


def verified(path, size, digest, decoder):
    if path.stat().st_size > size + 4096:
        raise ValueError(f"Oversized page {path.name}")
    raw = path.read_bytes()
    if len(raw) != size or hashlib.sha256(raw).hexdigest() != digest:
        if decoder is None:
            raise ValueError(f"Expected a raw Full bake or --decoder for {path.name}")
        raw = subprocess.run([str(decoder), str(size)], input=raw,
                             stdout=subprocess.PIPE, check=True).stdout
    if len(raw) != size or hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"Incorrect full-detail page {path.name}")
    return raw


def pages(folder, decoder):
    raw = (folder / "full.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() not in MANIFESTS:
        raise ValueError("Expected a verified fitted Full HumanGenProc manifest")
    chunks = json.loads(raw)["chunks"]
    for i, chunk in enumerate(chunks):
        if not any(p["layer"] in BITS for p in chunk["pages"]):
            continue
        raw = verified(folder / f"full-{i:03}.bin", chunk["bytes"], chunk["sha256"], decoder)
        at = 0
        for page in chunk["pages"]:
            count, size = page["vertices"], page["triangles"]
            v = np.frombuffer(raw, "<f4", count * 6, at).reshape(-1, 6)
            at += count * 24
            t = np.frombuffer(raw, "<u2", size * 3, at).reshape(-1, 3)
            at += (size * 6 + 3) & ~3
            if page["layer"] in BITS:
                yield BITS[page["layer"]], v[:, :3], t
        if at != len(raw):
            raise ValueError("Invalid draw alignment")


def ramp(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    u = np.minimum(t, 1 - t)
    f = np.where(u < 0.1, 5 * u * u, u - 0.05) / 0.9
    return np.where(t > 0.5, 1 - f, f)


def fitted(v, pose):
    # Match the Studio's smooth stature warp before applying the Village
    # fitter. Spine and arm lengths change differently with height.
    p = v.copy()
    x, y = abs(v[:, 0]), v[:, 1]
    axial = (95 * ramp(y, 0.060, 0.478) + 65 * ramp(y, 0.480, 0.905)
             + 60 * ramp(y, 0.907, 1.409) + 10 * ramp(y, 1.409, 1.490))
    reach = 220 - 65 * ramp(-y, -1.409, -1.111) - 45 * ramp(-y, -1.111, -0.854)
    arm = (x > np.interp(y, [0.80, 1.09, 1.12, 1.21], [0.192, 0.169, 0.17, 0.152]))
    p[:, 1] += np.where(arm & (y < 1.409), reach, axial) * (pose.delta / 230000)
    use = (x > 0.122) & (p[:, 1] > 0.60 + pose.delta * 0.00048) & (p[:, 1] < 1.51 + pose.delta * 0.001)
    if use.any():
        p[use] = pose._arms(p[use].astype(np.float64) * 1000) * 0.001
    return p[:, (0, 2, 1)] * np.array([1, -1, 1], dtype=np.float32)


def raster(grid, verts, faces, bit):
    """Cover long triangles too. Bisect only above half a cell and
    stream bounded batches so a dense garment never needs a dense volume."""
    def splat(p):
        x, y, z = (np.floor(p / STEP).astype(np.int32) - START).T
        if (x.min() < 0 or y.min() < 0 or z.min() < 0 or x.max() >= grid.shape[2]
                or y.max() >= grid.shape[1] or z.max() >= grid.shape[0]):
            raise ValueError("Fitted vertex is outside the contact field")
        grid[z, y, x] |= bit

    for start in range(0, len(faces), 32768):
        a, b, c = verts[faces[start:start + 32768]].transpose(1, 0, 2)
        splat((a + b + c) / 3)
        for _ in range(16):
            ab, bc, ca = ((u - v) ** 2 for u, v in ((a, b), (b, c), (c, a)))
            lens = np.stack([ab.sum(1), bc.sum(1), ca.sum(1)])
            use = lens.max(0) > (0.72 * STEP) ** 2
            if not use.any():
                break
            edge = lens[:, use].argmax(0)
            points = np.stack([a[use], b[use], c[use]])
            k = np.arange(len(edge))
            a, b, c = (points[(edge + i) % 3, k] for i in range(3))
            mid = (a + b) * 0.5
            splat(mid)
            a, b, c = np.vstack([a, b]), np.vstack([mid, mid]), np.vstack([c, c])
        else:
            raise ValueError("Overlong triangle in contact surface")


def inside_field(p):
    cell = np.floor(p / STEP).astype(np.int32) - START
    return ((cell >= 0) & (cell < np.array(SHAPE[::-1]))).all(1)


def exterior(grid, armour, clothes, root, items):
    skin = None
    for number, item in enumerate(items):
        own = np.zeros(SHAPE, dtype=np.uint8)
        key = item["asset"]
        if not re.fullmatch("[a-z0-9-]{1,64}", key):
            raise ValueError("Invalid item name")
        nv, nt = item["vertices"], item["triangles"]
        path = root / (key + ".bin")
        if not (3 <= nv <= 7_500_000 and 0 < nt <= 13_000_000
                and path.stat().st_size == 64 * nv + 12 * nt):
            raise ValueError(f"Bad mesh length for {key}")
        vertices = np.memmap(path, "<f4", "r", shape=(nv, 16))
        indices = np.memmap(path, "<u4", "r", offset=nv * 64, shape=(nt, 3))
        first = 0
        for section in item["sections"]:
            stop = first + section["triangles"]
            layer = section["layer"]
            if layer in ("skin", "cloth", "metal"):
                # The permanent fitted cover is the contact surface where
                # protected skin is absent from the upstream exterior.
                bit = SKIN if item["slot"] == "body" else CLOTH
                faces = indices[first:stop]
                if item["slot"] == "mantle":
                    # It hangs wider than the field. What lies beyond that is
                    # too far from him to matter to a blow.
                    faces = faces[inside_field(vertices[:, :3])[faces].all(1)]
                raster(own, vertices[:, :3], faces, bit)
                if bit == SKIN and layer != "metal":
                    used = np.unique(indices[first:stop])
                    more = vertices[used][:, [0, 1, 2, 4, 5, 6]]
                    skin = more if skin is None else np.concatenate((skin, more))
            first = stop
        if first != nt:
            raise ValueError("Incomplete body sections")
        grid |= own
        cloth = own & CLOTH != 0
        clothes[cloth] |= 1 << number
        armour[cloth] |= ARMOUR.get(item["slot"], 0)
    return skin


def arm(p, spread):
    """Whether a place hangs beside the trunk, in the pose of the fitting. The
    border lies between the sleeve and the skirt, farther out for wide arms."""
    border = np.interp(p[:, 2], [0.80, 1.09, 1.12, 1.21], [0.192, 0.169, 0.17, 0.152])
    border += spread * (0.19 + 1.1 * np.maximum(1.09 - p[:, 2], 0.0))
    return (abs(p[:, 0]) > border) & (p[:, 2] < 1.21)


def cells(p):
    k = np.floor(p / STEP).astype(np.int32) - START
    return tuple(np.clip(k, 0, np.array(SHAPE[::-1]) - 1).T[::-1])


def cover(armour, skin, spread):
    """Give every place in and on the body the pieces that lie over it.

    They are looked for straight out from the skin, on the same limb. A hand
    beside the thigh is not under the skirt of the shirt."""
    point, normal = skin[:, :3], skin[:, 3:]
    limb = arm(point, spread)
    bits = np.zeros(len(point), dtype=np.uint8)
    for d in np.arange(0.0, REACH, 0.5 * STEP):
        p = point + d * normal
        own = (arm(p, spread) == limb) | (p[:, 2] > 1.19)
        bits |= np.where(own, armour[cells(p)], 0).astype(np.uint8)
    here = np.zeros(SHAPE, dtype=bool)
    here[cells(point)] = True
    over = np.zeros(SHAPE, dtype=np.uint8)
    np.bitwise_or.at(over, cells(point), bits)
    nearest = distance_transform_edt(~here, return_distances=False, return_indices=True)
    return armour | over[tuple(nearest)]


def bake(folder, path, decoder):
    motion = json.loads(path.read_bytes())["motion"]
    pose = Stance(motion["stature"] * 1000, splay=Stance.splay + math.degrees(motion.get("spread", 0)))
    grid = np.zeros(SHAPE, dtype=np.uint8)
    for bit, v, t in pages(folder, decoder):
        raster(grid, fitted(v, pose), t, bit)
    finish(path, grid)


def inside(path):
    """What the field beside this manifest already holds of the inside of him.
    It stays the same whatever he wears."""
    raw = path.with_name("anatomy.hga").read_bytes()
    if raw[:4] != b"HGA1" or raw[4:36] != hashlib.sha256(path.read_bytes()).digest():
        raise ValueError("His contact fields belong to other clothes. Bake them with tools/combat/anatomy.py first")
    grid = np.frombuffer(raw, np.uint8, offset=44).reshape(SHAPE)
    return grid & np.uint8(BONE | MUSCLE | ORGANS | VESSELS)


def finish(path, grid):
    """Put his skin and all that he owns round the inside of him, and write the
    fields beside his manifest."""
    raw = path.read_bytes()
    doc = json.loads(raw)
    h = doc["motion"]["stature"]
    spread = doc["motion"].get("spread", 0)
    armour = np.zeros(SHAPE, dtype=np.uint8)
    clothes = np.zeros(SHAPE, dtype="<u4")
    skin = exterior(grid, armour, clothes, path.parent, doc["items"])
    counts = [int(np.count_nonzero(grid & b)) for b in (SKIN, CLOTH, BONE, MUSCLE, ORGANS, VESSELS)]
    if not all(counts):
        raise ValueError("Incomplete contact layers")
    seal = hashlib.sha256(raw).digest(), h, spread
    write(path.with_name("anatomy.hga"), b"HGA1", seal, grid)
    print("skin, clothing, bone, muscle, organs, circulation", counts)
    # The field above holds all that he owns. This says whose cloth it is.
    cells = np.flatnonzero(clothes).astype("<u4")
    write(path.with_name("clothes.hga"), b"HGC1", seal, np.column_stack((cells, clothes.ravel()[cells])))
    if armour.any():
        armour = cover(armour, skin, spread)
        write(path.with_name("armour.hga"), b"HGW1", seal, armour)
        print({slot: int(np.count_nonzero(armour & bit)) for slot, bit in ARMOUR.items() if (armour & bit).any()})


def write(output, kind, seal, grid):
    data = struct.pack("<4s32sff", kind, *seal) + grid.tobytes()
    if output.exists() and output.read_bytes() == data:
        print(output, "already up to date")
    elif output.exists():
        raise FileExistsError(f"{output} belongs to another fit, use a fresh folder")
    else:
        part = output.with_name(output.name + ".part")
        part.write_bytes(data)
        part.replace(output)
        print(output)


if __name__ == "__main__":
    opts = argparse.ArgumentParser(description=__doc__)
    opts.add_argument("folder", type=Path, help="full registered bake, all internal chunks required")
    opts.add_argument("residents", nargs="+", type=Path)
    opts.add_argument("--decoder", type=Path, help="optional HumanGenProc compressed page reader")
    args = opts.parse_args()
    for path in args.residents:
        bake(args.folder, path, args.decoder)
