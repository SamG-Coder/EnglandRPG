"""Brings the jaw and the cheeks of a light man or woman onto the line of a real face.

python tools/people/jaw.py FOLDER [m|f]

The faces of the generator are as broad beside the mouth as below the eyes, and
some swell there once more. A face is broadest at the cheekbones. From there it
runs in, slowly down to the corner of the jaw and fast from there to the chin.
The breadth of each face is measured level by level and brought to that line.
A lean face stays leaner than that. A chin that lies too far back or too high
makes any cheek look swollen and leaves no edge from the ear to the chin, so
it comes forward and down, and the edge of the jaw with it. Beard, coif and hood on it go along.
Nothing happens to a face that has it.

What one face needs beyond that stands in `jaws.json`, in millimetres. Run this
once on a fresh copy, for a second run would add those again.

Heights are over the sole of the first resident, in metres, as in `skull.py`.
"""

import json
import os
import sys
import zlib
from pathlib import Path

import numpy as np
import skull

#: Breadth at these heights as a share of the breadth at the cheekbones.
HEIGHTS = np.array([1.485, 1.495, 1.505, 1.515, 1.525, 1.535, 1.545, 1.555, 1.565, 1.575, 1.590])
LINES = {
    "m": np.array([0.50, 0.58, 0.665, 0.735, 0.79, 0.835, 0.87, 0.905, 0.94, 0.975, 1.0]),
    "f": np.array([0.40, 0.49, 0.605, 0.705, 0.775, 0.83, 0.875, 0.915, 0.95, 0.98, 1.0]),
}
OWN = 0.030  # so much broader or narrower at the corner of the jaw is one than another
LEAN = {"m": 0.92, "f": 0.97}  # the narrowest that a face may be, against its line
FRONT = -0.030  # what lies farther back belongs to the ears and the neck
#: How far forward the chin lies at least, and how low it ends at most, in metres.
CHIN = {"m": (0.1215, 1.4845), "f": (0.1090, 1.4920)}

#: What `jaws.json` can say of a face: which place, and which way it moves.
KEYS = (
    "cheek_in",  # beside the nostrils, both sides
    "beside_in",  # beside the mouth, both sides
    "corner_out",  # the corner of the jaw below the ear
    "edge_down",  # the edge of the jaw between ear and chin
    "chin_forward",
    "chin_down",
    "chin_wide",  # on each side
    "pad_back",  # the soft pad at the corner of the mouth
    "bone_out",  # the cheekbone below the outer eye
)
MOST = dict.fromkeys(KEYS, 8.0) | {"chin_down": 14.0, "chin_wide": 6.0}  # millimetres, either way
TABLE = Path(__file__).with_name("jaws.json")


def chin(p, t):
    """How far forward the chin lies and at what height it ends."""
    own = p[np.unique(t)]
    own = own[(np.abs(own[:, 0]) < 0.008) & (own[:, 1] < -0.080) & (own[:, 2] > 1.465) & (own[:, 2] < 1.512)]
    forward = -own[:, 1].min()
    return forward, own[own[:, 1] < -(forward - 0.012), 2].min()


def reached(p, forward, down):
    """Where each point lies when the chin comes so far forward and down. What
    is nearer to the ear comes less far, so the whole jaw grows."""
    y, z = p[:, 1], p[:, 2]
    low = skull.ramp(1.532, 1.508, z) * skull.ramp(1.455, 1.480, z)
    share = np.clip((-0.010 - y) / 0.100, 0.0, 1.0)
    return p + np.column_stack((0.0 * y, -forward * low * share, -down * low * skull.ramp(-0.015, -0.070, y)))


def section(p, t, height):
    """Half the breadth of the face at a height, from the edges that cross it."""
    a, found = p[t], []
    for i, j in ((0, 1), (1, 2), (2, 0)):
        u, w = a[:, i], a[:, j]
        cross = (u[:, 2] - height) * (w[:, 2] - height) < 0
        s = ((height - u[cross, 2]) / (w[cross, 2] - u[cross, 2]))[:, None]
        found.append(u[cross] + s * (w[cross] - u[cross]))
    found = np.concatenate(found)
    found = found[(found[:, 1] < FRONT) & (np.abs(found[:, 0]) < 0.09)]
    return 0.5 * np.ptp(found[:, 0]) if len(found) else np.nan


def breadths(p, t):
    """Half the breadth of a face at all heights of the line."""
    return np.array([section(p, t, z) for z in HEIGHTS])


def wanted(half, sex, name):
    """What the breadths of this face should be."""
    more = np.random.default_rng(zlib.crc32(("jaw " + name).encode())).uniform(-OWN, OWN)
    corner = skull.bell(HEIGHTS, 1.530, 0.022)
    line = half[-1] * (LINES[sex] + more * corner)
    lean = np.clip(half, LEAN[sex] * line, line)
    # Never broader below than above, or there is a hollow under the cheekbone.
    return np.minimum.accumulate(lean[::-1])[::-1]


def moved(p, half, want):
    """Where each point of the head lies on the new line."""
    x, y, z = p.T
    # The lowest levels are half neck already, and there it ends.
    more = np.interp(z, HEIGHTS, want - half, left=0.0, right=0.0)
    more = more * skull.ramp(1.478, 1.502, z) * skull.ramp(1.596, 1.578, z) * skull.ramp(0.030, FRONT, y)
    here = np.interp(z, HEIGHTS, half)
    # Nose, lips and the middle of the chin keep their places.
    far = skull.ramp(0.30, 1.0, np.abs(x) / here)
    return p + np.column_stack((np.sign(x) * more * far, 0.0 * x, 0.0 * x))


def own(p, mm):
    """What this one face needs in some places, see KEYS."""
    x, y, z = p.T
    s, a = np.sign(x), np.abs(x)
    k = {key: 0.001 * mm.get(key, 0.0) for key in KEYS}
    bell, ramp = skull.bell, skull.ramp
    side = ramp(0.018, 0.050, a) * ramp(0.030, FRONT, y)
    out = -k["cheek_in"] * bell(z, 1.565, 0.012) * side - k["beside_in"] * bell(z, 1.538, 0.012) * side
    out += k["corner_out"] * bell(z, 1.522, 0.012) * bell(y, -0.018, 0.022) * ramp(0.030, 0.050, a)
    out += k["bone_out"] * bell(z, 1.588, 0.010) * ramp(0.040, 0.058, a) * ramp(0.010, FRONT, y)
    chin = ramp(-0.070, -0.095, y) * ramp(1.522, 1.506, z) * ramp(1.460, 1.482, z)
    out += k["chin_wide"] * chin * ramp(0.004, 0.018, a) * ramp(0.046, 0.030, a)
    edge = bell(a, 0.046, 0.013) * bell(y, -0.050, 0.024) * ramp(1.535, 1.512, z) * ramp(1.455, 1.480, z)
    pad = bell(a, 0.036, 0.009) * bell(z, 1.537, 0.011) * ramp(-0.065, -0.085, y)
    lower = ramp(1.532, 1.508, z) * ramp(1.455, 1.480, z)
    # Below the lips a chin may lose or gain more than a centimetre.
    end = ramp(1.526, 1.484, z) * ramp(1.436, 1.472, z)
    front = np.clip((-0.010 - y) / 0.100, 0.0, 1.0)
    return p + np.column_stack(
        (
            s * out,
            k["pad_back"] * pad - k["chin_forward"] * lower * front,
            -k["edge_down"] * edge - k["chin_down"] * end * ramp(-0.015, -0.070, y),
        )
    )


def corners(raw, item):
    """The corners of a file and its triangles."""
    size = 64 * item["vertices"]
    return raw[:size].view("<f4").reshape(-1, 16), raw[size:].view("<u4").reshape(-1, 3)


def skin(raw, item):
    """The triangles of his skin."""
    first, used = 0, []
    for part in item["sections"]:
        if part["layer"] == "skin":
            used.append(corners(raw, item)[1][first : first + part["triangles"]])
        first += part["triangles"]
    return np.concatenate(used)


def main(folder, sex="m"):
    folder = Path(folder)
    man = json.loads((folder / "resident.json").read_text())
    stature = man["motion"].get("stature", 0.0)
    body = next(item for item in man["items"] if item["slot"] == "body" and not item.get("far"))
    raw = np.fromfile(folder / (body["asset"] + ".bin"), "<u1")
    p, t = corners(raw, body)[0][:, :3] - [0.0, 0.0, stature], skin(raw, body)
    ahead, end = chin(p, t)
    forward, down = max(CHIN[sex][0] - ahead, 0.0), max(end - CHIN[sex][1], 0.0)
    p = reached(p, forward, down)
    half = breadths(p, t)
    want = wanted(half, sex, folder.name)
    mine = json.loads(TABLE.read_text(encoding="utf8")).get(folder.name, {}) if TABLE.exists() else {}
    # The files know a height only as closely as this.
    if not mine and max(np.abs(want - half)[2:].max(), 0.5 * forward, 0.5 * down) < 0.0012:
        print(f"{folder.name}: his jaw is right")
        return
    for item in man["items"]:
        path = folder / (item["asset"] + ".bin")
        raw = np.fromfile(path, "<u1")
        v, t = corners(raw, item)
        new = skull.moved(v, stature, lambda p: own(moved(reached(p, forward, down), half, want), mine), 1.45)
        fresh = path.with_suffix(".fresh")
        with fresh.open("wb") as f:
            new.astype("<f4").tofile(f)
            t.tofile(f)
        os.replace(fresh, path)
    print(f"{folder.name}: breadth beside the mouth {2000 * half[5]:.0f} mm, now {2000 * want[5]:.0f}, chin {1000 * forward:.0f} forward, {1000 * down:.0f} down")


if __name__ == "__main__":
    main(*sys.argv[1:])
