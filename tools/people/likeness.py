"""How alike people are: which two could be taken for the same person?

python tools/people/likeness.py FOLDER [FOLDER ...]

Each folder holds a fitted person. All heads share one map, so the same place of the
map is the same place on every face. The tool compares, for each pair,

* the shape of eyes, brow, nose, mouth, cheeks and jaw, without how large a head is
  or how it is turned, in millimetres;
* the hair and the beard: how much of each part of the head is covered, and in what
  colour;
* the clothes: the slots that are worn and their colours.

It prints the pairs that are most alike. Two people who can stand beside each other
should differ by LEAST in all, where 1 is what tells two brothers apart.
"""

import itertools
import json
import sys
from pathlib import Path

import heads
import numpy as np
from scipy.ndimage import gaussian_filter

LEAST = 1.6
#: Rows and columns of the map with the features of a face, and their weight.
PARTS = (((560, 660), 230, 0.8), ((455, 560), 240, 1.3), ((345, 470), 100, 1.6), ((262, 345), 150, 1.3), ((205, 262), 170, 1.0), ((300, 470), 330, 0.7))
#: So many millimetres, steps of lightness and shares of hair tell brothers apart.
FACE, HAIR, CLOTH = 1.1, 13.0, 16.0


def shape(body):
    grid = heads.on_grid(body)
    return np.where(np.isfinite(grid), grid, np.nan)


def weights():
    w = np.zeros((len(heads.ROWS), len(heads.COLUMNS)))
    for (low, high), side, much in PARTS:
        w[(heads.ROWS[:, None] >= low) & (heads.ROWS[:, None] < high) & (abs(heads.COLUMNS)[None] < side)] = much
    return w


def apart(a, b, w):
    """The mean distance of two faces laid onto each other."""
    k = np.isfinite(a[..., 0]) & np.isfinite(b[..., 0]) & (w > 0)
    p, q, m = a[k], b[k], w[k] / w[k].sum()
    p, q = p - m @ p, q - m @ q
    u, s, v = np.linalg.svd((p * m[:, None]).T @ q)
    turn = u @ np.diag((1, 1, np.sign(np.linalg.det(u @ v)))) @ v
    size = np.trace(np.diag(s)) / (m @ (p * p).sum(1))
    # A larger head is another person, but only a little.
    size = 1 + 0.5 * (size - 1)
    return float(np.sqrt(m @ ((size * p @ turn - q) ** 2).sum(1)))


def light(colour):
    """Lightness, red and yellow of linear colours, in steps that look alike."""
    r, g, b = np.cbrt(np.clip(colour, 1e-4, 1)).T
    return np.stack((116 * (0.2126 * r + 0.7152 * g + 0.0722 * b), 160 * (r - g), 70 * (g - b)), -1)


#: Parts of the head as heights and how far forward, in millimetres of rest.
HEAD = {
    "crown": lambda p: p[:, 2] > 1690,
    "brow": lambda p: (p[:, 2] > 1640) & (p[:, 1] < -40),
    "temple": lambda p: (p[:, 2] > 1590) & (p[:, 2] < 1640) & (abs(p[:, 0]) > 55),
    "nape": lambda p: (p[:, 2] < 1590) & (p[:, 1] > 20),
    "lip": lambda p: (p[:, 2] > 1535) & (p[:, 2] < 1562) & (p[:, 1] < -95),
    "chin": lambda p: (p[:, 2] < 1525) & (p[:, 1] < -60),
    "cheek": lambda p: (p[:, 2] < 1575) & (p[:, 1] < -20) & (abs(p[:, 0]) > 40),
}


def groom(body):
    out = []
    v, ids = body.v, np.unique(np.concatenate(body.hair)) if len(body.hair) else np.zeros(0, int)
    p, c = body.p[ids], light(v[ids, 8:11])
    for part in HEAD.values():
        k = part(p)
        full = np.tanh(k.sum() / 6000.0)
        out.append(np.r_[full, c[k].mean(0) if k.any() else (0, 0, 0)])
    return np.array(out)


def clothes(folder, man):
    out = {}
    for item in man["items"]:
        if item["slot"] in ("body", "shirt", "buckle", "boots", "braies") or item.get("far") or item.get("worn") is False:
            continue
        v = np.fromfile(Path(folder) / (item["asset"] + ".bin"), "<f4", 16 * item["vertices"]).reshape(-1, 16)
        out[item["slot"]] = light(np.median(v[:, 8:11], 0)[None])[0]
    return out


class Look:
    def __init__(self, folder):
        man, forms = heads.woman(folder)
        self.name, body = Path(folder).name, forms[0]
        self.face, self.hair, self.dress = shape(body), groom(body), clothes(folder, man)
        self.high = 1000 * man["motion"].get("stature", 0.0)


#: How much of a person each garment is.
SIZE = dict(cote=1.0, gown=1.2, habit=1.2, mantle=1.0, hood=0.8, hat=0.6, coif=0.5, apron=0.6, hose=0.4, veil=0.8, wimple=0.5, girdle=0.15, purse=0.1)


def differ(a, b, w):
    """What tells them apart by face, by hair and by clothes. 1 is a pair of brothers."""
    face = apart(a.face, b.face, w) / FACE
    covered = a.hair[:, 0] - b.hair[:, 0]
    both = np.minimum(a.hair[:, 0], b.hair[:, 0])
    tint = np.linalg.norm(a.hair[:, 1:] - b.hair[:, 1:], axis=1) / HAIR * both
    hair = float(np.sqrt((1.6 * covered**2 * 4 + tint**2).mean()))
    dress = 0.0
    for slot in set(a.dress) | set(b.dress):
        if slot in a.dress and slot in b.dress:
            dress += SIZE.get(slot, 0.2) * min(np.linalg.norm(a.dress[slot] - b.dress[slot]) / CLOTH, 1.5) ** 2
        else:
            dress += SIZE.get(slot, 0.2)
    return face, hair, float(np.sqrt(dress))


def main(*folders):
    looks, w = [Look(f) for f in folders], weights()
    rows = []
    for a, b in itertools.combinations(looks, 2):
        f, h, d = differ(a, b, w)
        rows.append((np.sqrt(f * f + h * h + 0.5 * d * d), f, h, d, a.name, b.name))
    rows.sort()
    faces = np.array([r[1] for r in rows])
    print(f"{len(looks)} people, {len(rows)} pairs: faces differ by {np.median(faces) * FACE:.2f} mm in the middle, {faces.min() * FACE:.2f} at the least")
    print(f"{sum(r[0] < LEAST for r in rows)} pairs below {LEAST}, {sum(r[1] < 1 for r in rows)} pairs with the face of a brother or nearer")
    for r in rows[:18]:
        print("%.2f  face %.2f hair %.2f clothes %.2f  %s and %s" % r)


if __name__ == "__main__":
    main(*sys.argv[1:])
