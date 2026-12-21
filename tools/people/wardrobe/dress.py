"""Named optional pieces, ordered from the skin outwards.

A selection changes the fitted wardrobe only. Keep the opaque body pack,
its identity and the base pose independent of any replaceable clothing.
"""

import numpy as np

from . import boot, hose, last, shirt
from .fit import vertices

SIDES = {"right": -1, "left": 1}
CHOICES = ("hose", "hose-right", "hose-left", "boots", "shirt")


def spread(wear):
    """Upper layers require room to fit the sleeves and hem."""
    return 3.15 if "shirt" in wear else 0.0


def fit(folder, items, skin, delta, wear):
    if not wear:
        return None
    linen = vertices(folder, items[1])
    leg = {}
    for side, sign in SIDES.items():
        if "hose" in wear or f"hose-{side}" in wear:
            items.append(hose.make(folder, skin, linen, sign, delta))
            leg[side] = items[-1]
    footwear = None
    if "boots" in wear:
        footwear = shod(folder, items, leg, skin)
    if "shirt" in wear:
        under = np.vstack([linen, *(vertices(folder, item) for item in leg.values())])
        items.append(shirt.make(folder, skin, under, delta))
    return footwear


def shod(folder, items, leg, skin):
    soles = []
    for side, sign in SIDES.items():
        under = vertices(folder, leg[side]) if side in leg else np.empty((0, 3))
        item = boot.make(folder, skin, under, sign)
        items.append(item)
        foot = vertices(folder, item)
        soles.append(foot[foot[:, 2] < last.BOTTOM + 3.0])
    return np.vstack(soles) * 0.001, last.SOLES * 0.001
