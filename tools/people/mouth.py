"""Gives a light man back a mouth of natural size, after his skull and his jaw.

python tools/people/mouth.py FOLDER
python tools/people/mouth.py shape LIGHT_FOLDER...

The shifts of `skull.py` and `jaw.py` act on every height by itself. They pull
the lips apart, fill the line between them and make a mouth far too narrow or
too broad. A place in the map of the head is the same place on every face, so
the mouth is not pushed back but laid down anew from the mean of the fitted
faces, in `mouth.json`: millimetres from the middle of the line. The skin
around it runs over into the face as it is, and the beard goes along. Run this
once, for a second run would pull that skin further.

Men from 20 to 30 have a mouth 51.1 mm wide with a deviation of 4.8, and 13.1
mm of red with one of 3.8 (Granada, PMC6714104, table 2). The lips end behind
the line from the tip of the nose to the chin, the upper by 4 mm and the lower
by 2, each with 2 more or less (Ricketts).
"""

import json
import os
import sys
import zlib
from pathlib import Path

import numpy as np
from complexion import skin
from scipy.interpolate import LinearNDInterpolator, RegularGridInterpolator
from scipy.spatial import cKDTree
from skull import ramp

SHAPE = Path(__file__).with_name("mouth.json")
MAPPED = -3  # skin with a place in the map
SIDE, HEIGHT = 1024, 8192  # of the map before it was made smaller
#: In that map the lips meet at this row, and end so far from this column.
LINE, MIDDLE, CORNER = 312, 512, 124
ROWS, COLUMNS = np.arange(195, 366, 3), np.arange(0, 181, 6)
#: The red begins at these rows.
UPPER, LOWER = LINE + 22, LINE - 26

WIDE = 48.0, 57.0
RED = 11.5, 15.5
RED_OLD = 9.0, 11.5  # lips grow thin with age
OLD = 55
NOSE = 19.0, 22.0  # from the line up to the nose
#: How far behind the line from nose to chin each lip has to stay.
BEHIND = {"upper": 2.6, "lower": 1.4}


def places(v):
    """Rows and columns from the middle of the mouth, for corners with a map."""
    return v[:, 13] * HEIGHT, v[:, 12] * SIDE - MIDDLE


def line(c):
    """The row where the lips meet, by the column. It falls to the corners."""
    return LINE - 0.6 - 4.4 * ramp(55, CORNER, np.abs(c))


def surface(v, rows, columns):
    """Where these places of the map lie on his face, in millimetres."""
    r, c = places(v)
    near = (v[:, 14] == MAPPED) & (r > 120) & (r < 480) & (np.abs(c) < 240)
    face = LinearNDInterpolator(np.column_stack((r[near], c[near])), 1000.0 * v[near, :3].astype("f8"))
    return face(rows, columns)


def drawn(name, age):
    """What is his own about his mouth, always the same for a name."""
    rng = np.random.default_rng(zlib.crc32(("mouth " + name).encode()))
    red = RED_OLD if age >= OLD else RED
    return dict(
        wide=rng.uniform(*WIDE),
        red=rng.uniform(*red),
        nose=rng.uniform(*NOSE),
        corners=rng.uniform(0.2, 2.0),  # up
    )


def table(shape, own):
    """The mouth of the mean face with his own measures."""
    p = np.array(shape, "f8")
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    r, c = np.meshgrid(ROWS, COLUMNS, indexing="ij")
    at, corner = np.searchsorted(ROWS, LINE), np.interp(CORNER, COLUMNS, np.arange(len(COLUMNS)))
    half = np.interp(corner, np.arange(len(COLUMNS)), x[at])
    # Outside the corner and beyond the red the skin keeps its breadth.
    x = x + (0.5 * own["wide"] / half - 1.0) * np.minimum(x, half)
    level = z[at][None]
    red = np.array([np.interp(row, ROWS, z[:, 0]) for row in (LOWER, UPPER)])
    less = own["red"] / (red[1] - red[0])
    z = level + (less - 1.0) * np.clip(z - level, red[0], red[1]) + (z - level)
    # Thin lips also stand out less.
    lips = ramp(LOWER - 22, LOWER, r) * ramp(UPPER + 22, UPPER, r)
    y = y + 0.45 * (1.0 - less) * lips * (y[at][None] - y)
    y = y + 0.9 * np.exp(-(((r - line(c)) / 4.0) ** 2)) * ramp(CORNER + 10, CORNER - 10, c)
    y = y + 0.5 * np.exp(-(((r - line(c)) / 9.0) ** 2) - ((c - CORNER) / 11.0) ** 2)
    z = z + own["corners"] * ramp(50, CORNER, c)
    return np.stack((x, y, z), axis=-1)


def profile(v):
    """Tip of the nose, chin and both lips, seen from the side."""
    rows = np.arange(186, 441, 2)
    p = surface(v, rows, 0 * rows)

    def tip(low, high):
        own = p[(rows >= low) & (rows <= high)]
        return own[np.nanargmin(own[:, 1]), 1:]

    return tip(366, 440), tip(190, 256), tip(LINE + 6, 345), tip(270, LINE - 6)


def behind(nose, chin, lip):
    """How far a lip stays behind the line from the nose to the chin."""
    along = (nose - chin) / np.linalg.norm(nose - chin)
    off = lip - chin
    return off[0] * along[1] - off[1] * along[0]


def share(v):
    """How much of each corner belongs to the mouth."""
    r, c = places(v)
    c = np.abs(c)
    out = ramp(366, 342, r) * ramp(218, 270, r) * ramp(180, 136, c)
    return np.where(v[:, 14] == MAPPED, out, 0.0)


def target(v, shape, own):
    """Where each corner of the skin goes, in millimetres."""
    r, c = places(v)
    laid = table(shape, own)
    grid = RegularGridInterpolator((ROWS, COLUMNS), laid, bounds_error=False, fill_value=None)
    base, fold = surface(v, np.array([354.0, 246.0]), np.zeros(2))
    ours = grid(np.array([[354.0, 0.0], [246.0, 0.0]]))
    # Chins differ more than the skin below the nose, which the upper lip continues.
    deep = 0.75 * (base[1] - ours[0, 1]) + 0.25 * (fold[1] - ours[1, 1])
    at = np.array([0.0, deep, base[2] - own["nose"]])
    # Of the profile only the lips change here, nose and chin stay.
    nose, chin, _, _ = profile(v)
    middle = np.arange(LINE + 6, 346, 3), np.arange(270, LINE - 5, 3)
    out = 0.0
    for rows, least in zip(middle, BEHIND.values(), strict=True):
        lip = grid(np.column_stack((rows, 0 * rows))) + at
        out = max(out, least - behind(nose, chin, lip[lip[:, 1].argmin(), 1:]))
    at[1] += out
    side = np.where(c < 0, -1.0, 1.0)
    p = grid(np.column_stack((np.clip(r, ROWS[0], ROWS[-1]), np.minimum(np.abs(c), COLUMNS[-1]))))
    return p * np.column_stack((side, 0 * side + 1, 0 * side + 1)) + at


def facing(at, p):
    """Directions of a surface at its places in the map, `at`, by the slope of
    the points `p` around each. The faces of a light form are too uneven for
    that. Nothing is taken from the other lip."""
    out = np.zeros_like(p)
    # What lies in the line itself looks halfway between both.
    off = at[:, 0] - line(at[:, 1])
    for side in (off < 0.8, off > -0.8):
        k = cKDTree(at[side]).query(at[side], k=min(20, side.sum()))[1]
        way = at[side][k] - at[side][:, None]
        near = np.exp(-(way**2).sum(-1) / 9.0**2)[..., None]
        rows = np.concatenate((np.ones_like(near), way), -1)
        square = np.einsum("nki,nkj->nij", rows * near, rows) + 1e-6 * np.eye(3)
        slope = np.linalg.solve(square, np.einsum("nki,nkj->nij", rows * near, p[side][k]))
        way = np.cross(slope[:, 1], slope[:, 2])
        out[side] += way / np.maximum(np.linalg.norm(way, axis=1, keepdims=True), 1e-15)
    return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-15)


def turned(n, was, now):
    """The directions `n` with the turn that takes `was` to `now`."""
    axis = np.cross(was, now)
    cos = (was * now).sum(1, keepdims=True)
    away = (axis * n).sum(1, keepdims=True)
    out = cos * n + np.cross(axis, n) + axis * away / np.maximum(1.0 + cos, 0.2)
    return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)


def moved(v, t, stature, shape, own):
    """All corners of a body with another mouth. `t` are the faces of the skin."""
    v = v.copy()
    v[:, 2] -= stature
    ids = np.unique(t)
    face = v[ids]
    w = share(face)
    here = np.flatnonzero(w > 0)
    old = face[:, :3].astype("f8")
    new = old.copy()
    new[here] += w[here, None] * (0.001 * target(face, shape, own)[here] - old[here])

    mapped = np.flatnonzero(face[:, 14] == MAPPED)
    at = np.column_stack(places(face[mapped]))
    was, now = facing(at, old[mapped]), facing(at, new[mapped])
    way = turned(face[mapped, 4:7].astype("f8"), was, now)
    v[ids[mapped], 4:7] = np.where(w[mapped, None] > 0, way, face[mapped, 4:7])

    # Beard and the inside of the lips go with the skin next to them.
    rest = np.ones(len(v), bool)
    rest[ids[face[:, 14] == MAPPED]] = False
    rest &= (v[:, 2] > 1.47) & (v[:, 2] < 1.60) & (v[:, 1] < -0.05)
    rest = np.flatnonzero(rest)
    if len(rest):
        away, k = cKDTree(old[mapped]).query(v[rest, :3], k=8)
        near = 1.0 / (away + 5e-4) ** 2
        near /= near.sum(1, keepdims=True)
        step = (new - old)[mapped]
        v[rest, :3] += (step[k] * near[..., None]).sum(1)
    v[ids[here], :3] = new[here]
    v[:, 2] += stature
    return v


def faces(raw, item):
    """The faces of his skin."""
    t = raw[64 * item["vertices"] :].view("<u4").reshape(-1, 3)
    first, used = 0, []
    for part in item["sections"]:
        if part["layer"] == "skin":
            used.append(t[first : first + part["triangles"]])
        first += part["triangles"]
    return np.concatenate(used)


def age(name):
    """How old somebody of the crowd is. Of a stranger nothing is known."""
    from crowd import PEOPLE

    return next((p.age for p in PEOPLE if p.name == name), 35)


def main(folder):
    folder = Path(folder)
    man = json.loads((folder / "resident.json").read_text())
    stature = man["motion"].get("stature", 0.0)
    shape = json.loads(SHAPE.read_text())
    shape = np.array(shape["hundredths"], "f8").reshape(len(ROWS), len(COLUMNS), 3) / 100
    own = drawn(folder.name, age(folder.name))
    for item in man["items"]:
        if item["slot"] != "body":
            continue
        path = folder / (item["asset"] + ".bin")
        raw = np.fromfile(path, "<u1")
        v, _ = skin(raw, item)
        new = moved(v, faces(raw, item), stature, shape, own)
        fresh = path.with_suffix(".fresh")
        with fresh.open("wb") as f:
            new.astype("<f4").tofile(f)
            raw[64 * item["vertices"] :].tofile(f)
        os.replace(fresh, path)
    print(f"{folder.name}: mouth {own['wide']:.0f} mm wide, {own['red']:.0f} mm of red")


def mean(folders):
    """The mean mouth of fitted faces, both sides alike."""
    every = []
    r, c = np.meshgrid(ROWS, np.r_[-COLUMNS[:0:-1], COLUMNS], indexing="ij")
    for folder in map(Path, folders):
        man = json.loads((folder / "resident.json").read_text())
        item = next(i for i in man["items"] if i["slot"] == "body" and not i.get("far"))
        v, own = skin(np.fromfile(folder / (item["asset"] + ".bin"), "<u1"), item)
        p = surface(v[own], r, c)
        p = 0.5 * (p + p[:, ::-1] * [-1, 1, 1])[:, len(COLUMNS) - 1 :]
        every.append(p - [0, *p[ROWS == LINE][0, 0, 1:]])
    # A hood hides the skin below the chin of some of them.
    p = np.nanmean(every, axis=0)
    assert np.isfinite(p).all(), "no face has skin at some place of the mouth"
    # Beside the corner every one of them has a small knob, which catches the
    # light like a drop.
    from scipy.ndimage import gaussian_filter

    r, c = np.meshgrid(ROWS, COLUMNS, indexing="ij")
    knob = ramp(CORNER - 2, CORNER + 14, c) * ramp(176, 160, c) * ramp(264, 282, r) * ramp(352, 336, r)
    soft = np.stack([gaussian_filter(p[..., k], (4.0, 3.0), mode="nearest") for k in range(3)], -1)
    p[..., 1] += knob * (soft - p)[..., 1]
    SHAPE.write_text(json.dumps(dict(faces=len(every), hundredths=(100 * p).round().astype(int).ravel().tolist())) + "\n")


if __name__ == "__main__":
    if sys.argv[1] == "shape":
        mean(sys.argv[2:])
    else:
        main(sys.argv[1])
