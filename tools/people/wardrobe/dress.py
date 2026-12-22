"""Named optional pieces, ordered from the skin outwards.

A selection changes the fitted wardrobe only. Keep the opaque body pack,
its identity and the base pose independent of any replaceable clothing.
"""

import numpy as np

from . import boot, cote, hose, last, shirt
from .fit import vertices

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
    "girdle",
)


def spread(wear):
    """Upper layers require room to fit the sleeves and hem."""
    if "grey-hose" in wear and {"hose", "hose-right", "hose-left"}.intersection(wear):
        raise ValueError("Choose one pair of hose")
    if "waxed-boots" in wear and "boots" in wear:
        raise ValueError("Choose one pair of boots")
    if "girdle" in wear and "cote" not in wear:
        raise ValueError("The waist girdle is fitted over the wool cote")
    if "cote" in wear:
        return 5.6
    return 3.15 if "shirt" in wear else 0.0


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
    if "shirt" in wear or "cote" in wear:
        layered = "cote" in wear
        under = np.vstack([linen, *(vertices(folder, item) for item in leg.values())])
        inner, support = shirt.fit(skin, under, delta, layered=layered)
        items.append(shirt.make(folder, inner, support, delta, layered=layered))
        if layered:
            items.extend(cote.make(folder, inner, delta, belted="girdle" in wear))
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
