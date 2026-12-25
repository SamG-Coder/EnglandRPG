"""Many different people from a few light men: other dyes, other hair, a beard
taken off or cut short.

python tools/people/crowd.py LIGHT_FOLDERS OUT [NAME ...]

LIGHT_FOLDERS holds what tools/people/light.py made of each fitted man, in a
folder under his name. OUT gets one folder for each person in PEOPLE, and
OUT.json says for each what he is and what he can be in a market. The
shape of his clothes stays, so whoever shares a `body` has the same face and
must not stand beside his double. What is known about the dyes and the dress of
each rank stands in docs/history/ranks.md.
"""

import json
import os
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

import complexion
import face
import heads
import linen
import numpy as np
import skull
import tuck
from wardrobe import cote, hose, robe

# Dyes of the time as they lie in the corners of the cloth: the wool of brown
# and grey sheep, tan bark, madder, woad, weld, and one over the other.
DYES = {
    "undyed": (0.225, 0.180, 0.128),
    "brown": (0.082, 0.052, 0.034),
    "grey": (0.116, 0.108, 0.094),
    "dark-grey": (0.050, 0.047, 0.043),
    "russet": (0.128, 0.064, 0.034),
    "madder": (0.142, 0.036, 0.024),
    "brick": (0.190, 0.068, 0.040),
    "sanguine": (0.118, 0.020, 0.018),
    "murrey": (0.080, 0.017, 0.025),
    "black": (0.022, 0.020, 0.020),
    "woad": (0.040, 0.070, 0.112),
    "pale-blue": (0.092, 0.128, 0.158),
    "weld": (0.300, 0.205, 0.055),
    "tawny": (0.205, 0.108, 0.045),
    "green": (0.050, 0.070, 0.024),
    "dark-green": (0.022, 0.040, 0.020),
    "sheep": (0.112, 0.090, 0.066),
    "white": (0.420, 0.375, 0.295),
}
# What the wardrobe dyed the cloth of the light men with.
WORN = {
    **cote.CLOTHS,
    "murrey": robe.GOWN.tint,
    "habit": robe.HABIT.tint,
    "hose": hose.DYE,
    "grey-hose": hose.GREY,
}
# The middle colour of a head of hair, as the men of the village have it.
HAIR = {
    "black": (0.052, 0.028, 0.019),
    "dark": (0.075, 0.039, 0.026),
    "brown": (0.115, 0.050, 0.025),
    "red": (0.178, 0.054, 0.027),
    "light": (0.226, 0.100, 0.040),
    "fair": (0.384, 0.221, 0.088),
    "white": (0.500, 0.460, 0.385),
}
# Heights over the sole of the first resident, in metres. A strand that begins
# before the ears and below them belongs to the beard.
BEARD, EARS, THROAT = 1.576, -0.018, 1.44
STYLES = ("whole", "short", "gone")
# The skin of each rank, as complexion.py has them. Whoever works outside is
# tanned. A craftsman who stands at a stall says so himself.
SKINS = dict(
    noble="pale", merchant="pale", clergy="pale", servant="pale", craftsman="pale", commoner="field", poor="field"
)


@dataclass(frozen=True)
class Person:
    name: str
    body: str  # the light man he is made of
    rank: str
    can: tuple  # what he can be in York, as assets/life/york-people.json says it
    note: str
    age: int  # as he looks
    #: For each slot the dye it has and the one it gets.
    dyes: dict = field(default_factory=dict)
    hair: str = ""
    beard: str = "whole"
    #: Whose face he has, if that is not the name of the light man.
    face: str = ""
    #: The face as it was fitted. Everybody else gets one by his name (`mix.py`).
    own: bool = False
    #: The tone of his skin, if his work gives him another than his rank.
    skin: str = ""
    #: How far his shoulders lie back behind a head that reaches forward.
    stoop: float = 0.0
    woman: bool = False
    #: Which head of casts.py she gets, and the chance by which her linen falls.
    head: str = ""
    seed: int = 1
    kerchief: bool = False
    #: One of the shades of linen.py, and how long her veil is.
    shade: str = ""
    long: float = 1.0


def dyed(v, old, new):
    """Another dye in the same worn cloth.

    Dirt and light patches lie over the dye, so the channel in which least has
    been added tells how much of the dye is there. Thread, patches of other
    cloth, fur and metal have other colours and keep them."""
    old, new = np.array(WORN[old]), np.array(DYES[new])
    share = v[:, 8:11] / old
    depth = share.min(1)
    own = (share.max(1) < 2.1 * depth + 0.25) & (v[:, 7] < 0.2) & (depth > 0.15) & (depth < 2.0)
    v[own, 8:11] = np.maximum(v[own, 8:11] + depth[own, None].clip(0.0, 1.5) * (new - old), 0.004)
    return v


def trimmed(v, t, style, stature):
    """His hair with the beard cut short or taken off. A strand is a tube of
    rings of three corners, and its faces come in order from the root."""
    first = t[::6, 0]
    begins = np.r_[True, first[1:] != first[:-1] + 3]
    strand = np.cumsum(begins) - 1
    root = first[begins]
    x, y, z = v[root, :3].T
    beard = (z < BEARD + stature) & (z > THROAT + stature) & (y < EARS) & (np.abs(x) < 0.095)
    if style == "gone":
        return v, t[~np.repeat(beard[strand], 6)]
    rows = np.flatnonzero(beard[strand])
    rings = np.unique(np.concatenate([first[rows], first[rows] + 3]))
    order = np.argsort(root)
    whose = order[np.searchsorted(root[order], rings, side="right") - 1]
    corner = (rings[:, None] + np.arange(3)).reshape(-1)
    base = v[root[whose].repeat(3) + np.tile(np.arange(3), len(rings)), :3]
    v = v.copy()
    v[corner, :3] = base + 0.42 * (v[corner, :3] - base)
    return v, t


def groomed(v, t, faces, person, stature):
    """The body with other hair. It comes last in the file, after `faces`."""
    skin, hair = t[:faces], t[faces:]
    if not len(hair):
        return v, t
    if person.beard != "whole":
        v, hair = trimmed(v, hair, person.beard, stature)
    if person.hair:
        own = np.unique(hair)
        colour = v[own, 8:11]
        # Grey hairs stay grey, however dark the others were. If nearly all
        # are pale, that is the colour of a fair man.
        grey = colour.min(1) > 0.6 * colour.max(1)
        grey &= grey.mean() < 0.9
        middle = np.median(colour[~grey] if (~grey).any() else colour, axis=0)
        new = np.array(HAIR[person.hair])
        share = (colour / np.maximum(middle, 1e-4)).mean(1, keepdims=True).clip(0.35, 2.2)
        turned = np.where(grey[:, None] & (new.max() < 0.45), colour, share * new)
        v = v.copy()
        # The game takes no brighter corner without a map.
        v[own, 8:11] = turned.clip(0.0, 1.0)
    ids, t = np.unique(np.concatenate((skin, hair)), return_inverse=True)
    return v[ids], t.reshape(-1, 3)


def share(source, target):
    """The same file under another name, without a second copy of it."""
    try:
        os.link(source, target)
    except OSError:
        shutil.copyfile(source, target)


def make(source, out, person):
    man = json.loads((source / "resident.json").read_text())
    stature = man["motion"]["stature"]
    worn = {item["slot"] for item in man["items"]}
    out.mkdir(parents=True)
    for path in source.glob("*.maps"):
        share(path, out / path.name)
    for item in man["items"]:
        path = source / (item["asset"] + ".bin")
        change = person.dyes.get(item["slot"])
        bend = person.stoop and item["slot"] not in ("hose", "boots")
        body = item["slot"] == "body"
        if not change and not body and not bend:
            share(path, out / path.name)
            continue
        raw = path.read_bytes()
        v = np.frombuffer(raw, "<f4", 16 * item["vertices"]).reshape(-1, 16).copy()
        t = np.frombuffer(raw, "<u4", offset=v.nbytes).reshape(-1, 3)
        if change:
            v = dyed(v, *change)
        if body:
            _, own = complexion.skin(np.frombuffer(raw, "<u1"), item)
            times = complexion.share(v[own], stature, person.skin or SKINS[person.rank])
            if times is not None:
                v[own, 8:11] = np.minimum(v[own, 8:11] * times, 1.6)
            faces = sum(s["triangles"] for s in item["sections"] if s["layer"] != "hair")
            if not person.woman:
                v, t = groomed(v, t, faces, person, stature)
            item["sections"][-1]["triangles"] = len(t) - faces
        if bend:
            v = skull.moved(v, stature, lambda p: skull.stooped(p, person.stoop), 1.0)
        item.update(vertices=len(v), triangles=len(t))
        with (out / path.name).open("wb") as f:
            v.astype("<f4").tofile(f)
            t.astype("<u4").tofile(f)
    (out / "resident.json").write_text(json.dumps(man))
    if person.woman:
        heads.give(out, person.head)
        if worn & {"veil", "wimple"}:
            linen.lay(out, person.seed, person.kerchief, person.shade, person.long)
        heads.finish(out, person.head, person.skin, HAIR.get(person.hair, ()))
        tuck.main(out, hers=True)
    else:
        face.main(out)
        tuck.main(out, source.parent / "apprentice")


# What a man can be in York by his clothes. The words are those of
# assets/life/york-people.json.
APRON = (
    "craftsman", "baker", "butcher", "chandler", "potter", "pewterer", "glover", "girdler",
    "cordwainer", "tailor", "barber", "saddler", "spurrier", "cutler", "locksmith",
    "basket maker", "fruit seller", "hawker", "journeyman",
)
BENCH = (
    "journeyman", "craftsman", "cordwainer", "saddler", "girdler", "spurrier", "cutler",
    "locksmith", "pewterer", "glover", "potter", "butcher", "mason", "basket maker",
)
ROAD = (
    "carter", "countryman", "gardener", "labourer", "porter", "swineherd", "water carrier",
    "hawker", "fruit seller", "basket maker", "watchman", "toll keeper", "mason", "potter",
)
TRADER = (
    "market keeper", "clothier", "toll keeper", "tailor", "barber", "cutler", "saddler",
    "apothecary", "mercer", "craftsman", "spurrier", "girdler", "watchman",
)
# Those who keep the peace in York.
SERJEANT = ("serjeant",)
WARD = ("watchman", "gate ward")
AGED = ("hawker", "basket maker", "gardener", "fruit seller", "countryman", "toll keeper")
RICH = ("merchant", "mercer", "clothier", "apothecary", "market keeper")

PEOPLE = (
    Person(
        "merchant", "merchant", "merchant",
        RICH,
        "Rich, stout and past fifty, in a long murrey gown with fur at its edges, a beaver hat and a purse",
        52,
        own=True,
    ),
    Person(
        "draper", "merchant", "merchant",
        RICH,
        "The same gown in dark green, his beard cut short",
        47,
        {"cote": ("murrey", "dark-green")},
        hair="dark",
        beard="short",
    ),
    Person(
        "mercer", "tall", "merchant",
        (*RICH, "squire"),
        "Tall and fair with a small beard, in a long gown of woad blue with fur at its edges and a madder hood",
        29,
        {"cote": ("murrey", "woad")},
        hair="fair",
        own=True,
    ),
    Person(
        "apothecary", "tall", "merchant",
        RICH,
        "The same gown in tawny with a dark hood, dark and shaved",
        34,
        {"cote": ("murrey", "tawny"), "hood": ("madder", "dark-grey")},
        hair="dark",
        beard="gone",
    ),
    Person(
        "craftsman", "craftsman", "craftsman",
        APRON,
        "Strong, in a green cote with a coif and a linen apron",
        34,
        own=True,
        skin="weathered",
    ),
    Person(
        "second-baker", "craftsman", "craftsman",
        APRON,
        "The same in russet, with brown hose and no beard",
        28,
        {"cote": ("green", "russet"), "hose": ("hose", "brown")},
        hair="dark",
        beard="gone",
    ),
    Person(
        "glover", "craftsman", "craftsman",
        APRON,
        "The same in pale blue, his dark beard short",
        32,
        {"cote": ("green", "pale-blue"), "hose": ("hose", "grey")},
        hair="black",
        beard="short",
    ),
    Person(
        "chandler", "craftsman", "craftsman",
        APRON,
        "The same in undyed wool with brown hair and a short beard",
        39,
        {"cote": ("green", "undyed"), "hose": ("hose", "dark-grey")},
        hair="brown",
        beard="short",
    ),
    Person(
        "pewterer", "craftsman", "craftsman",
        APRON,
        "The same in grey, his beard red",
        36,
        {"cote": ("green", "grey"), "hose": ("hose", "brown")},
        hair="red",
    ),
    Person(
        "butcher", "stout", "craftsman",
        APRON,
        "Stout, in a madder cote with a linen apron, red hair and a short greying beard",
        50,
        hair="red",
        beard="short",
        face="merchant",
        skin="weathered",
    ),
    Person(
        "potter", "stout", "craftsman",
        APRON,
        "The same in undyed wool, dark and shaved",
        45,
        {"cote": ("madder", "undyed"), "hose": ("grey-hose", "brown")},
        hair="black",
        beard="gone",
        face="merchant",
        skin="weathered",
    ),
    Person(
        "porter", "hooded", "commoner",
        ROAD,
        "Strong, in a russet cote with a girdle and a blue hood on his shoulders",
        33,
        face="craftsman",
    ),
    Person(
        "water-carrier", "hooded", "commoner",
        ROAD,
        "The same in green with a brown hood, fair and shaved",
        27,
        {"cote": ("russet", "green"), "hood": ("blue", "brown"), "hose": ("hose", "grey")},
        hair="fair",
        beard="gone",
        face="craftsman",
    ),
    Person(
        "labourer", "hooded", "commoner",
        ROAD,
        "The same in undyed wool with a madder hood, his beard black and short",
        38,
        {"cote": ("russet", "undyed"), "hood": ("blue", "madder"), "hose": ("hose", "dark-grey")},
        hair="black",
        beard="short",
        face="craftsman",
    ),
    Person(
        "journeyman", "thin", "craftsman",
        BENCH,
        "A thin youth in a grey cote with a leather apron",
        20,
        own=True,
        skin="weathered",
    ),
    Person(
        "second-journeyman", "thin", "craftsman",
        BENCH,
        "The same in brick red with fair hair",
        22,
        {"cote": ("grey", "brick"), "hose": ("hose", "grey")},
        hair="fair",
        skin="weathered",
    ),
    Person(
        "locksmith", "thin", "craftsman",
        BENCH,
        "The same in brown with black hair",
        23,
        {"cote": ("grey", "brown"), "hose": ("hose", "dark-grey")},
        hair="black",
    ),
    Person(
        "young-mason", "thin", "craftsman",
        BENCH,
        "The same in dull green with dark hair",
        21,
        {"cote": ("grey", "green"), "hose": ("hose", "undyed")},
        hair="dark",
        skin="field",
    ),
    Person(
        "carter", "dark", "commoner",
        ROAD,
        "Dark with a moustache, in a blue cote with a girdle and a purse",
        41,
        own=True,
    ),
    Person(
        "countryman", "dark", "commoner",
        ROAD,
        "The same in undyed wool, shaved",
        36,
        {"cote": ("blue", "undyed"), "hose": ("hose", "brown")},
        hair="brown",
        beard="gone",
    ),
    Person(
        "watchman", "dark", "commoner",
        ROAD,
        "The same in brown, his hair black",
        43,
        {"cote": ("blue", "brown"), "hose": ("hose", "grey")},
        hair="black",
    ),
    Person(
        "gardener", "old", "commoner",
        ROAD,
        "White beard, in a russet cote with a linen girdle and a grey hood on his head",
        66,
        own=True,
    ),
    Person(
        "old-labourer", "old", "commoner",
        ROAD,
        "The same in dark grey with a brown hood",
        63,
        {"cote": ("russet", "dark-grey"), "hood": ("grey", "brown"), "hose": ("hose", "undyed")},
        beard="short",
    ),
    Person(
        "fruit-seller", "short", "commoner",
        ROAD,
        "Short and strong, badly shaved, in a green cote with a straw hat",
        38,
        own=True,
    ),
    Person(
        "mason", "short", "craftsman",
        ROAD,
        "The same in undyed wool with red hair",
        36,
        {"cote": ("green", "undyed"), "hose": ("hose", "grey")},
        hair="red",
        skin="field",
    ),
    Person(
        "swineherd", "short", "commoner",
        ROAD,
        "The same in brown with black hair",
        40,
        {"cote": ("green", "brown"), "hose": ("hose", "undyed")},
        hair="black",
    ),
    Person(
        "market-keeper", "lean", "craftsman",
        TRADER,
        "Lean with a grey moustache, in a blue cote with a felt hat and a purse",
        55,
        own=True,
        skin="weathered",
    ),
    Person(
        "saddler", "lean", "craftsman",
        TRADER,
        "The same in madder, shaved",
        50,
        {"cote": ("blue", "madder"), "hose": ("grey-hose", "brown")},
        beard="gone",
    ),
    Person(
        "apprentice", "apprentice", "craftsman",
        BENCH,
        "Slight and beardless with red-brown curls, in a russet cote with a leather apron",
        18,
        own=True,
    ),
    Person(
        "second-apprentice", "apprentice", "craftsman",
        BENCH,
        "The same in pale blue with fair hair",
        17,
        {"cote": ("russet", "pale-blue"), "hose": ("hose", "grey")},
        hair="fair",
    ),
    Person(
        "young-carter", "fair", "commoner",
        ROAD,
        "Fair and shaved, in a madder cote with a girdle and a green hood on his shoulders",
        25,
        own=True,
    ),
    Person(
        "young-porter", "fair", "commoner",
        ROAD,
        "The same in blue with a grey hood and brown hair",
        27,
        {"cote": ("madder", "woad"), "hood": ("green", "grey"), "hose": ("hose", "brown")},
        hair="brown",
    ),
    Person(
        "old-man", "ancient", "commoner",
        AGED,
        "White and stooped, in a grey cote with a linen girdle",
        70,
        hair="white",
        own=True,
        stoop=0.045,
    ),
    Person(
        "old-hawker", "ancient", "commoner",
        AGED,
        "The same in brown, more bent and with a short beard",
        73,
        {"cote": ("grey", "brown"), "hose": ("grey-hose", "undyed")},
        hair="white",
        beard="short",
        stoop=0.060,
    ),
    Person(
        "vicar", "clerk", "clergy",
        ("vicar choral",),
        "A clerk of the Minster in a long black gown with a hood and a coif, shaved",
        45,
        {"cote": ("habit", "black"), "hood": ("habit", "black")},
        beard="gone",
        face="lean",
    ),
    Person(
        "second-vicar", "clerk", "clergy",
        ("vicar choral", "apothecary"),
        "The same in dark brown, with brown hair",
        38,
        {"cote": ("habit", "brown"), "hood": ("habit", "brown")},
        hair="brown",
        beard="gone",
        face="lean",
    ),
    Person(
        "grey-friar", "friar", "clergy",
        ("friar",),
        "A Franciscan with a shaved crown, a rope and bare feet",
        44,
        own=True,
        skin="weathered",
    ),
    Person(
        "second-grey-friar", "friar", "clergy",
        ("friar",),
        "His companion in a browner habit with black hair",
        40,
        {"cote": ("habit", "sheep"), "hood": ("habit", "sheep")},
        hair="black",
        skin="weathered",
    ),
    Person(
        "servant", "servant", "servant",
        ("servant", "squire"),
        "Red-haired and young, in the livery of a house, sanguine on his right and blue on his left",
        24,
        own=True,
    ),
    Person(
        "second-servant", "servant", "servant",
        ("servant", "porter"),
        "Another of the same house with fair hair and brown hose",
        22,
        {"hose": ("grey-hose", "brown")},
        hair="fair",
    ),
    Person(
        "poor-man", "poor", "poor",
        ("poor man",),
        "Bald and grey, in a patched grey cote with a linen girdle, with bare legs and bare feet",
        58,
        own=True,
    ),
    Person(
        "second-poor-man", "poor", "poor",
        ("poor man",),
        "The same patches on brown wool, his beard short and brown",
        49,
        {"cote": ("grey", "brown")},
        hair="brown",
        beard="short",
    ),
    Person(
        "squire", "noble", "noble",
        ("squire",),
        "A lord in crimson silk with a mantle lined with fur",
        30,
        own=True,
    ),
    Person(
        "serjeant", "mail", "craftsman",
        SERJEANT,
        "In a mail shirt over a quilted coat, with a steel cap and a collar of mail",
        41,
        hair="dark",
        beard="short",
        skin="weathered",
    ),
    Person(
        "second-serjeant", "mail", "craftsman",
        SERJEANT,
        "The same with a red beard",
        35,
        hair="red",
        skin="weathered",
    ),
    Person(
        "third-serjeant", "mail", "craftsman",
        SERJEANT,
        "The same, young and shaved",
        27,
        hair="fair",
        beard="gone",
        skin="weathered",
    ),
    Person(
        "man-of-the-watch", "quilt", "commoner",
        WARD,
        "In a quilted coat, with a steel cap and a collar of mail",
        38,
        hair="brown",
        beard="short",
        skin="weathered",
    ),
    Person(
        "second-man-of-the-watch", "quilt", "commoner",
        WARD,
        "The same, dark and shaved",
        30,
        hair="black",
        beard="gone",
        skin="weathered",
    ),
)


def main(lights, out, *names, people=PEOPLE):
    lights, out = Path(lights), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    chosen = [p for p in people if (p.name in names if names else (lights / p.body / "resident.json").exists())]
    for person in chosen:
        shutil.rmtree(out / person.name, ignore_errors=True)
        make(lights / person.body, out / person.name, person)
        print("CROWD", person.name, person.rank, flush=True)
    there = [p for p in people if (out / p.name / "resident.json").exists()]
    table = [
        dict(
            name=p.name, folder=f"{out.name}/{p.name}", rank=p.rank, age=p.age,
            can=list(p.can), looks=p.note, body=p.head or p.face or p.body, head="fitted" if p.own and not p.woman else p.name,
        )
        | (dict(sex="f") if p.woman else {})
        for p in there
    ]
    out.with_suffix(".json").write_text(json.dumps(dict(version=1, people=table), indent=1) + "\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
