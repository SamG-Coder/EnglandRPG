"""Named optional pieces, ordered from the skin outwards.

A selection changes the fitted wardrobe only. Keep the opaque body pack,
its identity and the base pose independent of any replaceable clothing.
"""

from . import hose
from .fit import vertices

SIDES = {"right": -1, "left": 1}
CHOICES = ("hose", "hose-right", "hose-left")


def fit(folder, items, skin, delta, wear):
    if not wear:
        return
    linen = vertices(folder, items[1])
    for side, sign in SIDES.items():
        if "hose" in wear or f"hose-{side}" in wear:
            items.append(hose.make(folder, skin, linen, sign, delta))
