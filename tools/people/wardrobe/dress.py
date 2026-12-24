"""Named optional pieces, ordered from the skin outwards.

A selection changes the fitted wardrobe only. Keep the opaque body pack,
its identity and the base pose independent of any replaceable clothing.
"""

import math

import cover
import numpy as np

from . import (
    aketon,
    aventail,
    boot,
    cote,
    cotehardie,
    gilt,
    girdle,
    hipbelt,
    hood,
    hose,
    kirtle,
    last,
    links,
    mail,
    mantle,
    shirt,
    textile,
)
from .fit import vertices
from .hang import Man

SIDES = {"right": -1, "left": 1}
#: Degrees that the arms stand off for the padding and the mail on both sides.
ARMOUR = 12.0
#: The same for the padded silk of a nobleman.
TIGHT = 6.4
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
    "parted-hose",
    "pointed-shoes",
    "cotehardie",
    "hip-belt",
    "dagged-hood",
    "mantle",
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
    whole = {"grey-hose", "parted-hose"}.intersection(wear)
    if len(whole) > 1 or whole and {"hose", "hose-right", "hose-left"}.intersection(wear):
        raise ValueError("Choose one pair of hose")
    if len({"boots", "waxed-boots", "pointed-shoes"}.intersection(wear)) > 1:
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
    if {"hip-belt", "dagged-hood", "mantle"}.intersection(wear) and "cotehardie" not in wear:
        raise ValueError("The hip belt, the dagged hood and the mantle are fitted over the cotehardie")
    if "cotehardie" in wear:
        if cloth or "shirt" in wear:
            raise ValueError("The cotehardie hides the shirt and does not fit over a cote")
        return TIGHT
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
        elif "parted-hose" in wear:
            dye = hose.SCARLET if side == "right" else hose.AZURE
            items.append(hose.make(folder, skin, linen, sign, delta, dye, fine=True))
            leg[side] = items[-1]
    footwear = None
    if {"boots", "waxed-boots", "pointed-shoes"}.intersection(wear):
        how = dict(waxed="waxed-boots" in wear, pointed="pointed-shoes" in wear)
        footwear = shod(folder, items, leg, skin, **how)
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
    if {"shirt", "aketon", "cotehardie"}.intersection(wear) or cloth:
        under = [linen, *(vertices(folder, item) for item in leg.values())]
        bare = naked(folder, items[0])
        man = Man(*bare, under, delta, math.radians(spread(wear)))
        if "aketon" in wear:
            armour(folder, items, man, bare, under, wear)
        elif "cotehardie" in wear:
            noble(folder, items, man, bare, leg.values(), wear)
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


def noble(folder, items, man, bare, legs, wear):
    """The padded silk coat and what a nobleman wears over it.

    The hood lies on the mantle, but it moves with the coat. So it is hung last
    and stands before the mantle in the list."""
    item, outer, motion = cotehardie.make(folder, man)
    items.append(item)
    coat = [outer.list(k) for k in (outer.point, outer.normal)]
    studs = gilded(folder, item)
    below = [coat]
    if "hip-belt" in wear:
        item, strap = hipbelt.make(folder, outer, motion, man.h)
        items.append(item)
        below.append([k.reshape(-1, 3) for k in strap])
    wool, fine = hose.FINE, None
    if not (folder / f"{wool}.maps").exists():
        textile.wool(folder / f"{wool}.maps", 1367)
    if "mantle" in wear:
        hand = bare[0][:, 2] < 860.0 + 0.5 * man.h
        hand &= (np.abs(bare[0][:, 0]) > 190.0) & (bare[0][:, 2] > 640.0)
        below.append([k[hand] for k in bare])
        below.extend(facing(folder, item) for item in legs)
        fine = mantle.Mantle(man, [np.concatenate(k) for k in zip(*below, strict=True)])
    if "dagged-hood" in wear:
        over = hood.buttoned(coat, studs)
        if fine:
            over = hood.over(over, fine.outside())
        dyes = hose.SCARLET, hose.AZURE
        items.append(hood.noble(folder, over, bare, motion, man.h, *dyes, wool, fine is not None))
    if fine:
        items.append(fine.write(folder, wool))


def gilded(folder, item):
    """Points on the buttons of a coat down its front."""
    v = np.fromfile(folder / (item["asset"] + ".bin"), "<f4", 16 * item["vertices"]).reshape(-1, 16)
    p = v[v[:, 7] > gilt.SHINE - 0.1, :3].astype(float) * 1000.0
    return p[(np.abs(p[:, 0]) < 90.0) & (p[:, 1] < 0.0)]


def facing(folder, item):
    """Points and directions of a piece that is already made."""
    v = np.fromfile(folder / (item["asset"] + ".bin"), "<f4", 16 * item["vertices"]).reshape(-1, 16)
    return v[:, :3].astype(float) * 1000.0, v[:, 4:7].astype(float)


def shod(folder, items, leg, skin, **how):
    soles = []
    for side, sign in SIDES.items():
        under = vertices(folder, leg[side]) if side in leg else np.empty((0, 3))
        item = boot.make(folder, skin, under, sign, **how)
        items.append(item)
        foot = vertices(folder, item)
        soles.append(foot[foot[:, 2] < last.BOTTOM + 3.0])
    return np.vstack(soles) * 0.001, last.SOLES * 0.001
