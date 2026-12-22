"""Named optional pieces, ordered from the skin outwards.

A selection changes the fitted wardrobe only. Keep the opaque body pack,
its identity and the base pose independent of any replaceable clothing.
"""

import math

import numpy as np

from . import boot, cote, hose, last, shirt
from .fit import vertices
from .hang import Man

SIDES = {"right": -1, "left": 1}
CHOICES = (
    "hose",
    "hose-right",
    "hose-left",
    "grey-hose",
    "boots",
    "waxed-boots",
    "shirt",
    "cote",
    "russet-cote",
    "grey-cote",
    "madder-cote",
    "girdle",
)


def woollen(wear):
    """The cloth of the cote he wears, if he wears one."""
    worn = [cloth for cloth in cote.CLOTHS if ("cote" if cloth == "blue" else f"{cloth}-cote") in wear]
    if len(worn) > 1:
        raise ValueError("Choose one cote")
    return worn[0] if worn else None


def spread(wear):
    """Upper layers require room to fit the sleeves and hem."""
    if "grey-hose" in wear and {"hose", "hose-right", "hose-left"}.intersection(wear):
        raise ValueError("Choose one pair of hose")
    if "waxed-boots" in wear and "boots" in wear:
        raise ValueError("Choose one pair of boots")
    cloth = woollen(wear)
    if "girdle" in wear and not cloth:
        raise ValueError("The waist girdle is fitted over the wool cote")
    if cloth:
        return 5.6
    return 3.15 if "shirt" in wear else 0.0


def naked(folder, body):
    """Points and directions of the standing skin, without hair or lining."""
    path = folder / (body["asset"] + ".bin")
    v = np.memmap(path, "<f4", "r", shape=(body["vertices"], 16))
    t = np.memmap(path, "<u4", "r", offset=v.nbytes, shape=(body["triangles"], 3))
    first = 0
    used = []
    for section in body["sections"]:
        if section["layer"] == "skin":
            used.append(np.unique(t[first : first + section["triangles"]]))
        first += section["triangles"]
    used = np.unique(np.concatenate(used))
    return v[used, :3].astype(float) * 1000.0, v[used, 4:7].astype(float)


def fit(folder, items, skin, delta, wear):
    if not wear:
        return None
    linen = vertices(folder, items[1])
    leg = {}
    grey = "grey-hose" in wear
    for side, sign in SIDES.items():
        if grey or "hose" in wear or f"hose-{side}" in wear:
            items.append(hose.make(folder, skin, linen, sign, delta, grey=grey))
            leg[side] = items[-1]
    footwear = None
    if "boots" in wear or "waxed-boots" in wear:
        footwear = shod(folder, items, leg, skin, waxed="waxed-boots" in wear)
    cloth = woollen(wear)
    if "shirt" in wear or cloth:
        under = [linen, *(vertices(folder, item) for item in leg.values())]
        man = Man(*naked(folder, items[0]), under, delta, math.radians(spread(wear)))
        if cloth:
            items.extend(cote.make(folder, man, belted="girdle" in wear, cloth=cloth))
        else:
            items.append(shirt.make(folder, man))
    return footwear


def shod(folder, items, leg, skin, *, waxed=False):
    soles = []
    for side, sign in SIDES.items():
        under = vertices(folder, leg[side]) if side in leg else np.empty((0, 3))
        item = boot.make(folder, skin, under, sign, waxed=waxed)
        items.append(item)
        foot = vertices(folder, item)
        soles.append(foot[foot[:, 2] < last.BOTTOM + 3.0])
    return np.vstack(soles) * 0.001, last.SOLES * 0.001
