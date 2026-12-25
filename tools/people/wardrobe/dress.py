"""Named optional pieces, ordered from the skin outwards.

A selection changes the fitted wardrobe only. Keep the opaque body pack,
its identity and the base pose independent of any replaceable clothing.
"""

import math

import cover
import numpy as np

from . import (
    aketon,
    apron,
    aventail,
    boot,
    cote,
    cotehardie,
    gilt,
    girdle,
    headwear,
    hipbelt,
    hood,
    hose,
    kerchief,
    kirtle,
    last,
    links,
    mail,
    loose,
    mantle,
    purse,
    robe,
    sash,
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
    "green-cote",
    "parted-cote",
    "patches",
    "gown",
    "habit",
    "blue-hood",
    "russet-hood",
    "grey-hood",
    "madder-hood",
    "green-hood",
    "friar-hood",
    "hood-up",
    "girdle",
    "linen-girdle",
    "cord",
    "linen-apron",
    "leather-apron",
    "purse",
    "coif",
    "felt-hat",
    "straw-hat",
    "aketon",
    "mail",
    "bascinet",
    "russet-kirtle",
    "grey-kirtle",
    "madder-kirtle",
    "green-kirtle",
    "blue-kirtle",
    "kerchief",
    "veil",
    "wimple",
    "parted-hose",
    "pointed-shoes",
    "cotehardie",
    "hip-belt",
    "dagged-hood",
    "mantle",
)


#: What a man wears round his waist, and of what it is if not of leather.
ROUND = {"girdle": None, "linen-girdle": "linen", "cord": "rope", "linen-apron": "band", "leather-apron": "band"}
#: What can be worn with a kirtle.
HOODS = {f"{cloth}-hood" for cloth in hood.KINDS if cloth != "friar"} | {"hood-up"}
HERS = {"boots", "waxed-boots", "kerchief", "veil", "wimple", *ROUND, *HOODS}
LONG = {"gown": robe.GOWN, "habit": robe.HABIT}


def one_of(wear, choices, what):
    """The one of several pieces that he wears, if any."""
    worn = [name for name in choices if name in wear]
    if len(worn) > 1:
        raise ValueError(f"Choose one {what}")
    return worn[0] if worn else None


def woollen(wear):
    """The cloth of the cote he wears, if he wears one."""
    worn = [cloth for cloth in cote.CLOTHS if ("cote" if cloth == "blue" else f"{cloth}-cote") in wear]
    if len(worn) > 1:
        raise ValueError("Choose one cote")
    return worn[0] if worn else None


def gown(wear):
    """The cloth of her kirtle, if a woman is dressed."""
    worn = [cloth for cloth in kirtle.CLOTHS if f"{cloth}-kirtle" in wear]
    if len(worn) > 1 or worn and set(wear) - {f"{worn[0]}-kirtle", *HERS}:
        raise ValueError("A kirtle is worn over the smock, and with what women wear")
    if not worn and {"kerchief", "veil", "wimple"}.intersection(wear):
        raise ValueError("Kerchief, veil and wimple go with a kirtle")
    if "wimple" in wear and "veil" not in wear or {"kerchief", "veil"}.issubset(wear):
        raise ValueError("She wears a kerchief or a veil, and a wimple below a veil")
    if worn and HOODS.intersection(wear) and not {"hood-up", "kerchief"}.issubset(wear):
        raise ValueError("A woman has her hood on, over a kerchief")
    if worn and "hood-up" in wear and not hooded(wear):
        raise ValueError("There is no hood to put on")
    return worn[0] if worn else None


def hooded(wear):
    """The cloth of his hood, if he has one."""
    worn = [cloth for cloth in hood.KINDS if f"{cloth}-hood" in wear]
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
    long = one_of(wear, LONG, "long gown")
    if long and cloth:
        raise ValueError("A long gown is worn instead of a cote")
    round_ = one_of(wear, ROUND, "girdle. An apron has a band of its own")
    if round_ and not (cloth or long) and "mail" not in wear:
        raise ValueError("The waist girdle is fitted over the wool cote or the mail")
    if long and not round_:
        raise ValueError("A long gown is held by a girdle")
    if {"linen-apron", "leather-apron", "patches"}.intersection(wear) and not cloth:
        raise ValueError("An apron and patches are fitted over the wool cote")
    if "purse" in wear and not ("girdle" in wear and (cloth or long)):
        raise ValueError("The purse hangs from the girdle over the wool cote")
    if hooded(wear) and not (cloth or long):
        raise ValueError("The cape of the hood is fitted over the wool cote")
    if "hood-up" in wear and not hooded(wear):
        raise ValueError("There is no hood to put on")
    if one_of(wear, ("coif", "felt-hat", "straw-hat"), "coif or hat") and "bascinet" in wear:
        raise ValueError("The helmet is worn on its own")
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
    if cloth or long:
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
            items.append(hose.make(folder, skin, linen, sign, delta, grey=grey, loose=loose.FITS["hose"]))
            leg[side] = items[-1]
        elif "parted-hose" in wear:
            dye = hose.SCARLET if side == "right" else hose.AZURE
            items.append(hose.make(folder, skin, linen, sign, delta, dye, fine=True, loose=loose.FITS["hose"]))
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
        hers(folder, items, man, wear)
        return footwear
    cloth, long = woollen(wear), one_of(wear, LONG, "long gown")
    if {"shirt", "aketon", "cotehardie"}.intersection(wear) or cloth or long:
        under = [linen, *(vertices(folder, item) for item in leg.values())]
        bare = naked(folder, items[0])
        if not leg:
            # Bare legs carry the skirt themselves.
            own = (bare[0][:, 2] < 780.0) & (np.abs(bare[0][:, 0]) < 185.0)
            under.append(bare[0][own])
        calf = max(LONG[long].hem - 60.0, 122.0) if long else None
        man = Man(*bare, under, delta, math.radians(spread(wear)), calf=calf)
        if "aketon" in wear:
            armour(folder, items, man, bare, under, wear)
        elif "cotehardie" in wear:
            noble(folder, items, man, bare, leg.values(), wear)
        elif cloth or long:
            common(folder, items, man, bare, wear)
        else:
            items.append(shirt.make(folder, man)[0])
    if one_of(wear, ("coif", "felt-hat", "straw-hat"), "coif or hat"):
        covered(folder, items, delta, wear)
    return footwear


def hers(folder, items, man, wear):
    """Smock and kirtle, then girdle or apron, and what covers her hair."""
    round_ = one_of(wear, ROUND, "girdle. An apron has a band of its own")
    worn, outside, motion, ring = kirtle.make(folder, man, gown(wear), bool(round_))
    items.extend(worn)
    if round_:
        # A woman is girt above the hips and not on them.
        waist = kirtle.waist(man.h)
        level = (waist - girdle.level(0.0, 0.0)) / 0.674
        if ROUND[round_]:
            items.extend(sash.make(folder, ring, level, outside, motion, ROUND[round_]))
        else:
            items.extend(girdle.make(folder, ring, level))
        if ROUND[round_] == "band":
            items.append(apron.make(folder, outside, motion, waist, kirtle.HEM + 170.0, round_.split("-")[0]))
    skin = naked(folder, items[0])
    if {"kerchief", "veil"}.intersection(wear):
        items.extend(kerchief.make(folder, items[0], skin, outside[0], man.h, wear))
    if hooded(wear):
        # On the road, over the linen on her head.
        linen = [directions(folder, item) for item in items if item["slot"] == "veil"]
        over = [np.concatenate(k) for k in zip(skin, *linen, strict=True)]
        wool = next(item["swatch"] for item in worn if item["slot"] == "cote")
        items.append(hood.make(folder, items[0], outside, over, motion, man.h, hooded(wear), wool, True))


def common(folder, items, man, bare, wear):
    """A cote or a long gown, and what is worn over it."""
    cloth, long = woollen(wear), one_of(wear, LONG, "long gown")
    round_ = one_of(wear, ROUND, "girdle")
    tied = ROUND[round_] if round_ else None
    if long:
        worn, outside, motion, ring = robe.make(folder, man, LONG[long], tied)
        if "purse" in wear:
            front = girdle.Front(girdle.cut(ring, man.h))
            worn.append(purse.make(folder, front, outside, motion))
    else:
        belt = dict(belted=bool(round_), pursed="purse" in wear, tied=tied, mended="patches" in wear)
        worn, outside, motion = cote.make(folder, man, **belt, cloth=cloth)
    items.extend(worn)
    kind = one_of(wear, ("linen-apron", "leather-apron"), "apron")
    if kind:
        # It ends a hand above the hem of the cote.
        low = 541.0 + 0.2 * man.h + 52.0
        how = outside, motion, cote.level(man.h), low, kind.split("-")[0]
        items.append(apron.make(folder, *how))
    if hooded(wear):
        wool = next(item["swatch"] for item in worn if item["slot"] == "cote")
        how = bare, motion, man.h
        items.append(hood.make(folder, items[0], outside, *how, hooded(wear), wool, "hood-up" in wear))


def covered(folder, items, delta, wear):
    """A coif or a hat on the skin of the head."""
    skin = naked(folder, items[0])
    if "coif" in wear:
        items.append(headwear.coif(folder, items[0], skin, delta))
        return
    kind = "felt" if "felt-hat" in wear else "straw"
    wool = next((item["swatch"] for item in items if item.get("fabric") == "wool"), None)
    items.append(headwear.hat(folder, items[0], skin, delta, kind, wool))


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
        items.append(hood.noble(folder, items[0], over, bare, motion, man.h, *dyes, wool, fine is not None))
    if fine:
        cape = vertices(folder, items[-1]) if "dagged-hood" in wear else None
        items.append(fine.write(folder, wool, cape))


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
