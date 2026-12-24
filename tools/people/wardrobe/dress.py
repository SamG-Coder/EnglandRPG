"""Named optional pieces, ordered from the skin outwards.

A selection changes the fitted wardrobe only. Keep the opaque body pack,
its identity and the base pose independent of any replaceable clothing.
"""

import math

import cover
import numpy as np

from . import aketon, aventail, boot, cote, girdle, hood, hose, kirtle, last, links, mail, shirt
from .fit import vertices
from .hang import Man

SIDES = {"right": -1, "left": 1}
#: Degrees that the arms stand off for the padding and the mail on both sides.
ARMOUR = 12.0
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
    "blue-hood",
    "russet-hood",
    "grey-hood",
    "madder-hood",
    "girdle",
    "purse",
    "aketon",
    "mail",
    "bascinet",
    "russet-kirtle",
    "grey-kirtle",
    "madder-kirtle",
)


def woollen(wear):
    """The cloth of the cote he wears, if he wears one."""
    worn = [cloth for cloth in cote.CLOTHS if ("cote" if cloth == "blue" else f"{cloth}-cote") in wear]
    if len(worn) > 1:
        raise ValueError("Choose one cote")
    return worn[0] if worn else None


def gown(wear):
    """The cloth of her kirtle, if a woman is dressed."""
    worn = [cloth for cloth in kirtle.CLOTHS if f"{cloth}-kirtle" in wear]
    if len(worn) > 1 or worn and len(set(wear) - {"boots", "waxed-boots"}) > 1:
        raise ValueError("A kirtle is worn over the smock and with shoes alone")
    return worn[0] if worn else None


def hooded(wear):
    """The cloth of his hood, if he has one."""
    worn = [cloth for cloth in cote.CLOTHS if f"{cloth}-hood" in wear]
    if len(worn) > 1:
        raise ValueError("Choose one hood")
    return worn[0] if worn else None


def spread(wear):
    """Upper layers require room to fit the sleeves and hem."""
    if "grey-hose" in wear and {"hose", "hose-right", "hose-left"}.intersection(wear):
        raise ValueError("Choose one pair of hose")
    if "waxed-boots" in wear and "boots" in wear:
        raise ValueError("Choose one pair of boots")
    if gown(wear):
        return 5.6
    cloth = woollen(wear)
    if "girdle" in wear and not cloth and "mail" not in wear:
        raise ValueError("The waist girdle is fitted over the wool cote or the mail")
    if "purse" in wear and not ("girdle" in wear and cloth):
        raise ValueError("The purse hangs from the girdle over the wool cote")
    if hooded(wear) and not cloth:
        raise ValueError("The cape of the hood is fitted over the wool cote")
    if {"mail", "bascinet"}.intersection(wear) and "aketon" not in wear:
        raise ValueError("Mail is worn over the aketon")
    if "aketon" in wear:
        if cloth or "shirt" in wear:
            raise ValueError("The aketon hides the shirt and does not fit over a cote")
        return ARMOUR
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


def directions(folder, item):
    """Points and directions of a whole item."""
    v = np.memmap(folder / (item["asset"] + ".bin"), "<f4", "r", shape=(item["vertices"], 16))
    return v[:, :3].astype(float) * 1000.0, v[:, 4:7].astype(float)


def fit(folder, items, skin, delta, wear, inset=(0.0, 0.0)):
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
    if gown(wear):
        # The linen cover is her outside from the neck to the knee.
        bare = naked(folder, items[0])
        legs = bare[0][bare[0][:, 2] < cover.KNEE + 20.0]
        under = [linen, legs, *(vertices(folder, item) for item in items[2:])]
        bare = [np.concatenate(k) for k in zip(bare, directions(folder, items[1]), strict=True)]
        spare = math.radians(spread(wear))
        man = Man(*bare, under, delta, spare, inset=inset, calf=kirtle.HEM + 12.0)
        items.extend(kirtle.make(folder, man, gown(wear)))
        return footwear
    cloth = woollen(wear)
    if "shirt" in wear or cloth or "aketon" in wear:
        under = [linen, *(vertices(folder, item) for item in leg.values())]
        bare = naked(folder, items[0])
        man = Man(*bare, under, delta, math.radians(spread(wear)))
        if "aketon" in wear:
            armour(folder, items, man, bare, under, wear)
        elif cloth:
            belt = dict(belted="girdle" in wear, pursed="purse" in wear)
            worn, outside, motion = cote.make(folder, man, **belt, cloth=cloth)
            items.extend(worn)
            if hooded(wear):
                wool = f"{cloth}-twill"
                items.append(hood.make(folder, outside, bare, motion, man.h, hooded(wear), wool))
        else:
            items.append(shirt.make(folder, man)[0])
    return footwear


def armour(folder, items, man, bare, legs, wear):
    """Padding, mail, girdle and helmet, each fitted over the one before."""
    between = mail.BETWEEN if "mail" in wear else 0.0
    item, over, middle, motion = aketon.make(folder, man, bare[0], between)
    collar = over.collar
    items.append(item)
    if "mail" in wear:
        item, over, waist = mail.make(folder, over, middle, motion, legs, man)
        items.append(item)
        if "girdle" in wear:
            # The strap lies on the links, not on the middle of the sheet.
            ring = cote.gathers(over, waist)
            ring[:, :2] += links.HALF * ring[:, :2] / np.linalg.norm(ring[:, :2], axis=1, keepdims=True)
            items.extend(girdle.make(folder, ring, man.h))
    if "bascinet" in wear:
        item, helm, parts = aventail.make(folder, bare, over, collar, man.h)
        aventail.hidden(folder, items[0], helm["asset"], *parts)
        items.extend((item, dict(helm, covers=items[0]["asset"])))


def shod(folder, items, leg, skin, *, waxed=False):
    soles = []
    for side, sign in SIDES.items():
        under = vertices(folder, leg[side]) if side in leg else np.empty((0, 3))
        item = boot.make(folder, skin, under, sign, waxed=waxed)
        items.append(item)
        foot = vertices(folder, item)
        soles.append(foot[foot[:, 2] < last.BOTTOM + 3.0])
    return np.vstack(soles) * 0.001, last.SOLES * 0.001
