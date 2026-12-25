"""Tucks in what comes out where it should not.

python tools/people/tuck.py FOLDER [LIGHT_MAN_WITH_A_BARE_NECK]

A light man has fewer corners than the one he was made from. Between them his
shirt can come through the gown over it, and the front of a hood that lies on
his shoulders can stand before his chin. Here the shirt goes a little under
whatever covers it, and the hood below the chin. The skin of his neck ends
where the hood hid it, so he gets the neck of a man who shows his, at the place
of his own. Run it once, after the face.
"""

import json
import os
import sys
from pathlib import Path

import numpy as np
from face import HEIGHT, LAST, SIDE, carried, corners, joined, on_map, upright
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from skull import ramp

DEEP = 0.003  # metres that a shirt lies under what covers it
REACH = 0.016  # as far as it looks for a cover
MOST = 0.005  # and as far as it goes in one round
ROUNDS = 4
FARTHEST = 0.014  # in all rounds together
#: Places in a triangle by the shares of its corners: the corners, the sides and the middle.
SPOTS = np.array(
    [[1, 0, 0], [0, 1, 0], [0, 0, 1], [0.5, 0.5, 0], [0, 0.5, 0.5], [0.5, 0, 0.5]]
    + [[0.34, 0.33, 0.33], [0.6, 0.2, 0.2], [0.2, 0.6, 0.2], [0.2, 0.2, 0.6]]
)
LOW = 0.004  # metres between the chin and the hood below it
NECK = 1.405, 1.530  # metres over the sole of the first resident
CHEEK = 1.600  # as high as one looks in beside a wimple
STRIP = 0.09  # metres that a facing is wide at most
CUFF = 0.0035  # and that a cuff of linen is drawn in
BESIDE = 14.0  # steps of the map around the edge of a skin
INWARD = 0.0012  # metres that the neck of another lies under the skin that a man has


def covers(v, t):
    """Points all over the outer side of a garment, and which way it faces there."""
    p = v[:, :3].astype("f8")
    a, b, c = (p[t[:, i]] for i in range(3))
    n = np.cross(b - a, c - a)
    size = np.linalg.norm(n, axis=1)
    middle = (a + b + c) / 3
    out = middle.copy()
    out[:, 2] = 0.0
    keep = (size > 1e-10) & ((n * out).sum(1) > -0.2 * size * np.linalg.norm(out, axis=1))
    n = n[keep] / size[keep, None]
    a, b, c, middle = a[keep], b[keep], c[keep], middle[keep]
    parts = [middle, (a + b) / 2, (b + c) / 2, (c + a) / 2, *((q + middle) / 2 for q in (a, b, c))]
    return np.vstack(parts), np.tile(n, (len(parts), 1))


def over(p, points, ways, deep):
    """How far each place has to go so that it lies under the cover near it, and which way."""
    far, who = cKDTree(points).query(p, 6, distance_upper_bound=REACH)
    found = np.isfinite(far)
    who = np.where(found, who, 0)
    above = ((p[:, None] - points[who]) * ways[who]).sum(-1)
    above = np.where(found, above, -np.inf)
    most = above.argmax(1)
    row = np.arange(len(p))
    need = np.clip(above[row, most] + deep, 0.0, MOST)
    # Beside the edge of the cover nothing lies on it, and there it stays.
    aside = p - points[who[row, 0]]
    aside -= (aside * ways[who[row, 0]]).sum(1, keepdims=True) * ways[who[row, 0]]
    need = np.where(found[:, 0], need, 0.0) * ramp(0.010, 0.005, np.linalg.norm(aside, axis=1))
    return need, ways[who[row, most]]


def under(p, points, ways, t=None, deep=DEEP):
    """Where the corners go so that they and the triangles between them lie under the cover."""
    out = p.copy()
    if t is None:
        need, way = over(out, points, ways, deep)
        return out - need[:, None] * way
    for _ in range(ROUNDS):
        total, weight = np.zeros_like(out), np.zeros(len(out))
        for share in SPOTS:
            need, way = over(np.einsum("i,ijk->jk", share, out[t.T]), points, ways, deep)
            for i in range(3):
                np.add.at(total, t[:, i], (-need * share[i])[:, None] * way)
                np.add.at(weight, t[:, i], share[i] * (need > 0))
        out += total / np.maximum(weight, 1e-9)[:, None]
        # All corners in one place stay together, and none goes far.
        out = p + joined(p, out - p, np.ones(len(p), bool))
        far = np.linalg.norm(out - p, axis=1, keepdims=True)
        out = p + (out - p) * np.minimum(1.0, FARTHEST / np.maximum(far, 1e-12))
    return out


def below(p, chin):
    """Where the front of a hood goes so that it lies under his chin. `chin` is its lowest place."""
    x, y, z = p.T
    front = ramp(-0.035, -0.080, y) * ramp(0.110, 0.045, np.abs(x))
    rim = (np.abs(x) < 0.030) & (y < chin[1] + 0.015) & (z < chin[2] + 0.045)
    if not rim.any():
        return p
    over = z[rim].max() - (chin[2] - LOW)
    if over <= 0:
        return p
    out = p.copy()
    out[:, 2] -= over * front * ramp(z[rim].max() - 0.130, z[rim].max(), z) * (z < chin[2] + 0.060)
    return out


def missing(uv, t, v, own, skin):
    """The triangles of the other neck that this man lacks, and a few around the edge of his."""
    sheet = Image.new("1", (SIDE, LAST))
    draw = ImageDraw.Draw(sheet)
    for piece in spot(v[skin[own[skin].all(1)], 12:14].astype("f8")):
        draw.polygon([tuple(q) for q in piece], fill=1, outline=1)
    # Steps of the map from each place of his skin to where it ends.
    inside = distance_transform_edt(np.pad(np.asarray(sheet), 1))[1:-1, 1:-1]
    column, row = np.clip(spot(uv).astype(int), 0, [SIDE - 1, LAST - 1]).T
    t = t[(inside[row, column] < BESIDE)[t].any(1)]
    old, new = np.unique(t, return_inverse=True)
    return old, new.reshape(-1, 3)


def bare(folder, form, high=NECK[1]):
    """The neck of one who shows it, up to a height: places over the sole, place in the map, triangles."""
    man = json.loads((Path(folder) / "resident.json").read_text())
    item = next(i for i in man["items"] if i["asset"] == "body-" + form)
    _, v, t = corners(Path(folder), item)
    p = v[:, :3].astype("f8") - [0.0, 0.0, man["motion"].get("stature", 0.0)]
    t = t[: item["sections"][0]["triangles"]]
    z = p[:, 2]
    here = on_map(v, item, t) & (z < high) & (z > NECK[0]) & (np.hypot(p[:, 0], p[:, 1] + 0.02) < 0.115)
    t = t[here[t].all(1)]
    old, new = np.unique(t, return_inverse=True)
    return p[old], v[old, 12:14].astype("f8"), new.reshape(-1, 3)


def spot(uv):
    """Rows and columns of the map, so that a step is about as long both ways."""
    return uv * [SIDE, HEIGHT]


def slimmer(p, hood, high=NECK[1]):
    """The neck drawn in towards its middle where it would come through the hood, softly all around."""
    middle = np.array([0.0, -0.02])
    q = p[:, :2] - middle
    angle, r = np.arctan2(q[:, 0], -q[:, 1]), np.hypot(*q.T)
    h = hood[(hood[:, 2] > NECK[0] - 0.02) & (hood[:, 2] < high + 0.02)]
    a, s = np.arctan2(h[:, 0], -(h[:, 1] + 0.02)), np.hypot(h[:, 0], h[:, 1] + 0.02)
    # The hood that lies nearest to the middle, in a grid of directions and heights.
    turns, steps = np.linspace(-np.pi, np.pi, 73), np.arange(NECK[0] - 0.01, high + 0.02, 0.006)
    room = np.full((len(turns), len(steps)), np.inf)
    for i, turn in enumerate(turns):
        near = np.abs((a - turn + np.pi) % (2 * np.pi) - np.pi) < 0.09
        for j, step in enumerate(steps):
            k = near & (np.abs(h[:, 2] - step) < 0.006)
            if k.any():
                room[i, j] = s[k].min()
    i = np.clip(((angle + np.pi) / (2 * np.pi) * 72).round().astype(int), 0, 72)
    j = np.clip(((p[:, 2] - steps[0]) / 0.006).round().astype(int), 0, len(steps) - 1)
    need = np.clip(r - (room[i, j] - DEEP), 0.0, 0.012)
    far, who = cKDTree(np.column_stack((0.06 * angle, p[:, 2]))).query(
        np.column_stack((0.06 * angle, p[:, 2])), min(40, len(p))
    )
    need = np.maximum(need, (need[who] * np.exp(-0.5 * (far / 0.006) ** 2)).max(1))
    need = need[who].mean(1)
    out = p.copy()
    out[:, :2] -= q * (need / np.maximum(r, 1e-6))[:, None]
    return out


def fitted(p, uv, t, v, own, stature, hood, high=NECK[1]):
    """That neck at the place of his own, as new corners. It lies a little under what skin he has."""
    his = np.flatnonzero(own)
    at = v[his, :3].astype("f8") - [0.0, 0.0, stature]
    far, who = cKDTree(spot(v[his, 12:14].astype("f8"))).query(spot(uv), 4)
    weight = 1.0 / np.maximum(far, 0.05) ** 2
    his_place = (at[who] * weight[..., None]).sum(1) / weight.sum(1, keepdims=True)
    known = far[:, 0] < 5.0
    by = carried(p, cKDTree(p[known]), (his_place - p)[known])
    new = p + by
    new -= INWARD * upright(new, t)
    new = slimmer(new, hood[0] - [0.0, 0.0, stature], high)
    more = v[his[who[:, 0]]].copy()
    more[:, :3] = new + [0.0, 0.0, stature]
    more[:, 4:7] = upright(new, t)
    more[:, 12:14] = uv
    return more


def necked(folder, item, stature, neck, hood, high=NECK[1]):
    """Writes his body with a neck under the hood, and says how many corners came to it."""
    _, v, t = corners(folder, item)
    part = item["sections"][0]
    if part["layer"] != "skin":
        raise ValueError(f"{folder}: the skin does not come first")
    end = part["triangles"]
    whole = on_map(v, item, t)
    z = v[:, 2] - stature
    own = whole & (z > 1.40) & (z < high + 0.05) & (np.hypot(v[:, 0], v[:, 1] + 0.02) < 0.135)
    uv = neck[1]
    more = fitted(*neck, v, own, stature, hood, high).astype("<f4")
    old, strip = missing(uv, neck[2], v, whole, t[:end])
    more = more[old]
    # The game wants the corners of each section in one piece.
    last = t[:end].max() + 1
    t = np.where(t >= last, t + len(more), t).astype("<u4")
    v = np.vstack((v[:last], more, v[last:]))
    t = np.vstack((t[:end], strip + last, t[end:])).astype("<u4")
    part["triangles"] += len(strip)
    item["vertices"], item["triangles"] = len(v), len(t)
    stored(folder, item, v, t)
    return len(more)


def unfaced(v, t):
    """A gown without what is turned in at its hem and its cuffs. The few long
    sides of these strips would cut through the cloth before them."""
    _, weld = np.unique(np.round(v[:, :3], 5), axis=0, return_inverse=True)
    w = weld.reshape(-1)[t]
    pairs = np.concatenate((w[:, :2], w[:, 1:]))
    part = connected_components(coo_matrix((np.ones(len(pairs)), pairs.T), (w.max() + 1,) * 2))[1][w[:, 0]]
    p = v[t, :3].astype("f8")
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    keep = np.ones(len(t), bool)
    for k in np.unique(part):
        own = part == k
        z = p[own][:, :, 2]
        # A sleeve is a tube around its own middle.
        middle = p[own].mean((0, 1))
        middle[2] = 0.0
        if abs(middle[0]) < 0.1:
            middle[:] = 0.0
        out = (n[own][:, :2] * (p[own].mean(1) - middle)[:, :2]).sum()
        keep[own] = out > 0 or np.ptp(z) > STRIP or own.sum() < 30 or z.min() > v[:, 2].min() + 0.9
    return t[keep]


def cuffs(p, sleeve, over, over_sleeve):
    """The linen drawn in where it goes into the sleeve over it."""
    out = p.copy()
    for side in (-1, 1):
        own = np.flatnonzero((sleeve > 0.5) & (p[:, 0] * side > 0.1))
        wool = over[(over_sleeve > 0.5) & (over[:, 0] * side > 0.1)]
        if not len(own) or not len(wool):
            continue
        end = np.percentile(wool[:, 2], 0.5)
        z = p[own, 2]
        near = own[(z > end - 0.014) & (z < end + 0.09)]
        for low in np.arange(end - 0.014, end + 0.09, 0.013):
            k = near[(p[near, 2] >= low) & (p[near, 2] < low + 0.013)]
            ring = own[np.abs(p[own, 2] - low - 0.0065) < 0.013]
            if len(k):
                middle = p[ring, :2].mean(0)
                off = p[k, :2] - middle
                far = np.linalg.norm(off, axis=1, keepdims=True)
                share = ramp(end - 0.014, end - 0.002, p[k, 2]) * ramp(end + 0.09, end + 0.05, p[k, 2])
                out[k, :2] -= off / np.maximum(far, 1e-6) * np.minimum(CUFF, 0.15 * far) * share[:, None]
    return out


def legs(p, t, hem):
    """Corners and faces of her legs or boots below a long gown. A stride would
    push them through the wool, so they grow thin above its hem and then end."""
    start = max(hem + 0.05, 0.12)
    side = np.where(p[:, 0] > 0, 1.0, -1.0)
    low = (np.abs(p[:, 0]) < 0.20) & (p[:, 2] < 0.60)
    thin = np.where(low, 0.7 * ramp(start, start + 0.09, p[:, 2]), 0.0)[:, None]
    new = p.copy()
    new[:, :2] += thin * (np.column_stack((0.070 * side, np.full(len(p), 0.005))) - p[:, :2])
    gone = low & (p[:, 2] > start + 0.07)
    return new, t[~gone[t].any(1)]


def strode(folder, own):
    """Take that part of her legs away in one of her two forms."""
    hem = corners(folder, own["cote"])[1][:, 2].min()
    for slot in ("body", "boots"):
        if slot not in own:
            continue
        item = own[slot]
        _, v, t = corners(folder, item)
        first = item["sections"][0]["triangles"]
        new, kept = legs(v[:, :3].astype("f8"), t[:first], hem)
        v = v.copy()
        v[:, :3] = new
        item["sections"][0]["triangles"] = len(kept)
        t = np.concatenate((kept, t[first:]))
        item["triangles"] = len(t)
        stored(folder, item, v, t)


def stored(folder, item, v, t):
    path = folder / (item["asset"] + ".bin")
    fresh = path.with_suffix(".fresh")
    with fresh.open("wb") as f:
        v.astype("<f4").tofile(f)
        t.tofile(f)
    os.replace(fresh, path)


def written(folder, item, v, t, p):
    """The garment with its corners at new places."""
    turn = upright(p, t) - upright(v[:, :3].astype("f8"), t)
    n = v[:, 4:7] + turn
    size = np.linalg.norm(n, axis=1, keepdims=True)
    kept = (np.abs(turn).max(1) > 1e-6) & (size[:, 0] > 0.3)
    new = v.copy()
    new[:, :3] = p
    new[kept, 4:7] = (n / np.maximum(size, 1e-9))[kept]
    stored(folder, item, new, t)


def main(folder, neck=None, hers=False):
    """`hers` is for a woman: her gown loses its facings, her cuffs are drawn in
    and her legs end above its hem."""
    folder = Path(folder)
    man = json.loads((folder / "resident.json").read_text())
    stature = man["motion"].get("stature", 0.0)
    for form in ("near", "far"):
        own = {i["slot"]: i for i in man["items"] if i["asset"].endswith("-" + form)}
        told = []
        if "hood" in own:
            _, v, t = corners(folder, own["body"])
            face = v[on_map(v, own["body"], t), :3].astype("f8")
            z = face[:, 2] - stature
            chin = face[(np.abs(face[:, 0]) < 0.015) & (face[:, 1] < -0.095) & (z > 1.45) & (z < 1.52)]
            _, v, t = corners(folder, own["hood"])
            old = v[:, :3].astype("f8")
            new = below(old, chin[chin[:, 2].argmin()])
            if (new != old).any():
                written(folder, own["hood"], v, t, new)
                told.append(f"hood {1000 * (old - new)[:, 2].max():.0f} mm lower")
            if neck and (Path(neck) / "resident.json").exists():
                count = necked(folder, own["body"], stature, bare(neck, form), covers(np.column_stack((new, v[:, 3:])), t))
                told.append(f"a neck of {count} corners")
        if "wimple" in own:
            # Between the linen and a cheek one can look in as far as the ear.
            _, v, t = corners(folder, own["wimple"])
            linen = covers(v, t)
            if neck and (Path(neck) / "resident.json").exists():
                count = necked(folder, own["body"], stature, bare(neck, form, CHEEK), linen, CHEEK)
                told.append(f"cheeks and a neck of {count} corners")
        if hers and {"shirt", "cote"} <= own.keys():
            _, v, t = corners(folder, own["cote"])
            old, new = np.unique(unfaced(v, t), return_inverse=True)
            wool, t = v[old], new.reshape(-1, 3).astype("<u4")
            told.append(f"{own['cote']['triangles'] - len(t)} faces of its facings off the gown")
            own["cote"].update(vertices=len(wool), triangles=len(t))
            own["cote"]["sections"][0]["triangles"] = len(t)
            stored(folder, own["cote"], wool, t)
            strode(folder, own)
            told.append("legs that end above the hem")
            _, v, t = corners(folder, own["shirt"])
            p = cuffs(v[:, :3].astype("f8"), v[:, 15], wool[:, :3].astype("f8"), wool[:, 15])
            written(folder, own["shirt"], v, t, p)
        if "shirt" in own and "cote" in own:
            _, v, t = corners(folder, own["cote"])
            points, ways = covers(v, t)
            _, v, t = corners(folder, own["shirt"])
            old = v[:, :3].astype("f8")
            new = under(old, points, ways, t)
            moved = np.linalg.norm(new - old, axis=1)
            if moved.max() > 1e-5:
                written(folder, own["shirt"], v, t, new)
                told.append(f"{(moved > 1e-4).sum()} corners of the shirt under the cote, at most {1000 * moved.max():.0f} mm")
        print(folder.name, form + ":", "; ".join(told) or "nothing to tuck")
    fresh = folder / "resident.fresh"
    fresh.write_text(json.dumps(man))
    os.replace(fresh, folder / "resident.json")


if __name__ == "__main__":
    main(*sys.argv[1:])
