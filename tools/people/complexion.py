"""Gives a fitted man, full or light, the skin of somebody from Yorkshire.

python tools/people/complexion.py FOLDER [pale|weathered|field]

Some sheets of the generator are far darker than others, and nobody chose that
for these people. The colour in the corners of the skin is brought to that of
fair northern skin in the middle of the face. What differs from place to place,
like lips, ears and knuckles, keeps its share. Whoever is about right already
stays as he is.

How fair a skin is, is measured by its typology angle, atan((L* - 50) / b*):
over 41 degrees it counts as light, from 28 to 10 as tanned.
"""

import json
import os
import sys
from pathlib import Path

import numpy as np

# The middle of the face, by where somebody's work is. The map over it is 0.503
# where it changes nothing. "pale" is 49 degrees, for women and for whoever works
# or lives indoors: clergy, merchants, servants, most crafts. "weathered" is 43,
# for who stands in the street and the market. "field" is 25, the skin of the men
# of the village, for labourers who are out in every weather.
TONES = {"pale": (1.19, 0.68, 0.51), "weathered": (1.145, 0.60, 0.445), "field": (1.04, 0.44, 0.305)}
LIPS = 0.335, 0.205  # green and blue of the lips against their red
RIGHT = 0.05  # so far from the tone nobody is changed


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
    return None if np.abs(times - 1.0).max() < RIGHT else times


def lips(v, stature):
    """The skin with lips of a soft red. A fair tone takes them along, and then
    they are lilac under the map."""
    x, y, z = v[:, :3].T
    face = v[(z > 1.55 + stature) & (z < 1.68 + stature) & (y < -0.06) & (np.abs(x) < 0.09), 8:11]
    r, g, b = np.median(face, axis=0)
    red, green, blue = np.maximum(v[:, 8:11], 1e-4).T
    here = (np.abs(x) < 0.030) & (np.abs(z - 1.532 - stature) < 0.017) & (y < -0.085)
    # One on the lips, nothing on the skin around them.
    share = here * np.clip((0.95 - green / red * r / g) / 0.20, 0.0, 1.0)
    v = v.copy()
    v[:, 9] = green * (1.0 - share) + share * np.minimum(green, LIPS[0] * red)
    v[:, 10] = blue * (1.0 - share) + share * np.minimum(blue, LIPS[1] * red)
    return v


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
        if times is not None:
            v[own, 8:11] = np.minimum(v[own, 8:11] * times, 1.6)
        v[own] = lips(v[own], man["motion"]["stature"])
        # Another man may share this file.
        fresh = path.with_suffix(".fresh")
        raw.tofile(fresh)
        os.replace(fresh, path)
        print(f"{path.stem}: skin {'right' if times is None else 'times ' + str(np.round(times, 2))}")


if __name__ == "__main__":
    main(*sys.argv[1:])
