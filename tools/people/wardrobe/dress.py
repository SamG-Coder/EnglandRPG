"""Named optional pieces, ordered from the skin outwards.

A selection changes the fitted wardrobe only. Keep the opaque body pack,
its identity and the base pose independent of any replaceable clothing.
"""

import numpy as np

from . import boot, hose, last
from .fit import vertices

SIDES = {"right": -1, "left": 1}
CHOICES = ("hose", "hose-right", "hose-left", "boots")


def fit(folder, items, skin, delta, wear):
    if not wear:
        return None
    linen = vertices(folder, items[1])
    leg = {}
    for side, sign in SIDES.items():
        if "hose" in wear or f"hose-{side}" in wear:
            items.append(hose.make(folder, skin, linen, sign, delta))
            leg[side] = items[-1]
    if "boots" not in wear:
        return None
    soles = []
    for side, sign in SIDES.items():
        under = vertices(folder, leg[side]) if side in leg else np.empty((0, 3))
        item = boot.make(folder, skin, under, sign)
        items.append(item)
        foot = vertices(folder, item)
        soles.append(foot[foot[:, 2] < last.BOTTOM + 3.0])
    return np.vstack(soles) * 0.001, last.SOLES * 0.001
