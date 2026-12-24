"""Gives a fitted man, full or light, the skin of somebody from Yorkshire.

python tools/people/complexion.py FOLDER [pale|weathered]

Some sheets of the generator are far darker than others, and nobody chose that
for these men. The colour in the corners of the skin is brought to that of the
men of the village in the middle of the face. What differs from place to place,
like lips, ears and knuckles, keeps its share. Whoever is about right already
stays as he is.
"""

import json
import os
import sys
from pathlib import Path

import numpy as np

# The middle of the face, as the six men of the village have it, and one who
# has stood in sun and wind for longer.
TONES = {"pale": (1.04, 0.435, 0.300), "weathered": (0.95, 0.375, 0.255)}
RIGHT = 0.20  # so far from the tone nobody is changed


def skin(raw, body):
    """The corners of his skin, and which of them they are."""
    v = raw[: 64 * body["vertices"]].view("<f4").reshape(-1, 16)
    t = raw[64 * body["vertices"] :].view("<u4").reshape(-1, 3)
    first, used = 0, []
    for section in body["sections"]:
        if section["layer"] == "skin":
            used.append(np.unique(t[first : first + section["triangles"]]))
        first += section["triangles"]
    return v, np.unique(np.concatenate(used))


def share(v, stature, tone):
    """What his skin has to be multiplied by, or nothing if it is right."""
    x, y, z = v[:, :3].T
    face = v[(z > 1.55 + stature) & (z < 1.68 + stature) & (y < -0.06) & (np.abs(x) < 0.09), 8:11]
    times = np.array(TONES[tone]) / np.median(face, axis=0)
    near = min(np.abs(np.array(t) / np.median(face, axis=0) - 1.0).max() for t in TONES.values())
    return None if near < RIGHT else times


def main(folder, tone="weathered"):
    folder = Path(folder)
    man = json.loads((folder / "resident.json").read_text())
    for body in man["items"]:
        if body["slot"] != "body":
            continue
        path = folder / (body["asset"] + ".bin")
        raw = np.fromfile(path, "<u1")
        v, own = skin(raw, body)
        times = share(v[own], man["motion"]["stature"], tone)
        if times is None:
            print(f"{path.stem}: his skin is right")
            continue
        v[own, 8:11] = np.minimum(v[own, 8:11] * times, 1.6)
        # Another man may share this file.
        fresh = path.with_suffix(".fresh")
        raw.tofile(fresh)
        os.replace(fresh, path)
        print(f"{path.stem}: skin times {np.round(times, 2)}")


if __name__ == "__main__":
    main(*sys.argv[1:])
