"""The women of York, made from a few light ones as crowd.py makes the men.

python tools/people/townswomen.py LIGHT_FOLDERS OUT [NAME ...]

LIGHT_FOLDERS holds what tools/people/light.py made of each woman of woman.py
in the clothes of FITTED, with bare heads below their linen. OUT and OUT.json
are like those of crowd.py. OUT-cast.json says which woman of
assets/life/york-people.json has which body. All of them are older than twenty.
What is known about their dress stands in docs/engineering/people/women.md.
"""

import json
import sys
from collections import Counter
from pathlib import Path

import crowd
import woman
from crowd import Person

#: What each light woman was fitted with. The second dress of a body is made
#: with attire.py from her first.
FITTED = {
    "maid": ("boots", "grey-kirtle", "linen-apron", "kerchief"),
    "maid-bare": ("boots", "madder-kirtle", "linen-girdle"),
    "wife": ("boots", "blue-kirtle", "girdle", "veil"),
    "wife-apron": ("boots", "green-kirtle", "linen-apron", "kerchief"),
    "matron": ("boots", "russet-kirtle", "linen-apron", "kerchief"),
    "matron-wimple": ("boots", "madder-kirtle", "girdle", "wimple", "veil"),
    "widow": ("boots", "grey-kirtle", "veil", "wimple"),
    "widow-apron": ("boots", "russet-kirtle", "linen-apron", "kerchief"),
    "lass": ("boots", "green-kirtle", "linen-girdle"),
    "lass-apron": ("boots", "blue-kirtle", "linen-apron", "kerchief"),
    "goodwife": ("boots", "madder-kirtle", "linen-apron", "kerchief"),
    "goodwife-veil": ("boots", "green-kirtle", "girdle", "veil"),
    "alewife": ("boots", "grey-kirtle", "linen-apron", "veil"),
    "alewife-wimple": ("boots", "blue-kirtle", "girdle", "wimple", "veil"),
    "crone": ("boots", "russet-kirtle", "wimple", "veil"),
    "crone-apron": ("boots", "grey-kirtle", "linen-apron", "kerchief"),
}
# What a woman can be in York by her clothes, in the words of
# assets/life/york-people.json and york-places.json. An apron is for work, a
# veil that falls to the shoulders is not.
WORK = (
    "maidservant", "dairy seller", "poulterer", "fruit seller", "gardener", "potter",
    "basket maker", "baker", "chandler", "water carrier", "hawker", "tailor",
)
HOUSE = ("housewife", "brewer", "clothier", "chandler", "baker", "poulterer", "draper", "tailor")
CRAFT = (*HOUSE, "turner", "lorimer", "girdler", "cutler", "cordwainer")
STALL = (
    "dairy seller", "poulterer", "brewer", "baker", "gardener", "potter", "basket maker",
    "countrywoman", "fruit seller", "hawker", "water carrier", "housewife", "chandler", "butcher", "fishmonger", "cornmonger",
)


def her(name, body, rank, can, age, note, dye="", hair="", skin="", head="", **more):
    """One woman. She is fair whatever her rank, for women work at home. Only
    those of the market and the country are weathered, and nobody is tanned."""
    skin = skin or woman.WOMEN[body.split("-")[0]].tone
    wool = next(k.split("-")[0] for k in FITTED[body] if k.endswith("-kirtle"))
    dyes = {"cote": (wool, dye)} if dye else {}
    more = dict(head=head or name, kerchief="kerchief" in FITTED[body]) | more
    return Person(name, body, rank, can, note, age, dyes, hair, face=body.split("-")[0], skin=skin, woman=True, **more)


PEOPLE = (
    her(
        "maid", "maid", "servant", (*WORK, "spinster"), 21,
        "Slender and just over twenty, in a grey kirtle with a linen apron, light brown hair under a kerchief",
    ),
    her(
        "spinster", "maid-bare", "commoner", (*WORK, "spinster", "countrywoman"), 24,
        "In a madder kirtle with a linen girdle, her red plaits without a cloth, as only the unmarried go",
        head="ellen",
    ),
    her(
        "dairymaid", "maid", "commoner", (*WORK, "spinster"), 23,
        "Slender, in green with a linen apron, fair hair under a kerchief",
        "green",
    ),
    her(
        "wife", "wife", "craftsman", CRAFT, 36,
        "In a woad blue kirtle with a leather girdle and a short veil over brown hair",
        shade="half", long=0.78,
    ),
    her(
        "baker", "wife-apron", "craftsman", (*STALL, *CRAFT[6:], "maidservant"), 32,
        "In a dull green kirtle with a linen apron, light hair under a kerchief",
        head="goodwife", hair="light", shade="half",
    ),
    her(
        "merchant-wife", "wife", "merchant", HOUSE, 39,
        "In murrey with a leather girdle and a white veil over black hair",
        "murrey", long=1.15, seed=5,
    ),
    her(
        "matron", "matron", "commoner", (*STALL, "spinster"), 50,
        "Stout and fifty, in a russet kirtle with a linen apron and a kerchief, reddened by the market",
        shade="grey",
    ),
    her(
        "innkeeper", "matron-wimple", "craftsman", CRAFT, 47,
        "Stout, in a madder kirtle with a leather girdle, a wimple below her chin and a veil over it",
        skin="pale", shade="half", seed=2,
    ),
    her(
        "poulterer", "matron", "commoner", (*STALL, "spinster", "widow"), 55,
        "Stout, in the undyed wool of brown sheep with a linen apron, grey hair under a kerchief",
        "undyed", shade="cream",
    ),
    her(
        "widow", "widow", "craftsman", ("widow", "spinster", *CRAFT), 64,
        "Lean and past sixty, in dark grey with a wimple below her chin and a veil over it",
        "dark-grey",
    ),
    her(
        "herb-seller", "widow-apron", "commoner", ("widow", *STALL), 61,
        "Lean, in a russet kirtle with a linen apron and a kerchief over grey hair",
        skin="weathered", shade="flax",
    ),
    her(
        "old-widow", "widow", "commoner", ("widow", "basket maker", "turner", "tailor"), 70,
        "White and bent, in brown with a wimple and a short veil",
        "brown", stoop=0.045, shade="grey", long=0.85, seed=3,
    ),
    her(
        "lass", "lass", "commoner", (*WORK, "spinster", "countrywoman"), 24,
        "Tall, in a green kirtle with a linen girdle, with two fair plaits and no cloth on her head",
    ),
    her(
        "water-woman", "lass-apron", "commoner", (*WORK, "spinster"), 26,
        "Tall, in blue with a linen apron, brown hair under a kerchief",
        shade="half",
    ),
    her(
        "goodwife", "goodwife", "craftsman", (*CRAFT, "maidservant", "dairy seller"), 33,
        "Small and sturdy, in a madder kirtle with a linen apron, dark hair under a kerchief",
        shade="cream",
    ),
    her(
        "draper-wife", "goodwife-veil", "merchant", HOUSE, 30,
        "Small, in a dark green kirtle with a leather girdle and a white veil over fair hair",
        "dark-green", head="lady",
    ),
    her(
        "alewife", "alewife", "commoner", (*STALL, "housewife"), 46,
        "Tall and strong, in a grey kirtle with a linen apron and a short veil",
        shade="flax", long=0.74,
    ),
    her(
        "goldsmith-wife", "alewife-wimple", "merchant", HOUSE, 43,
        "Tall, in a woad blue kirtle with a leather girdle, a wimple and a long veil",
        skin="pale", long=1.12,
    ),
    her(
        "crone", "crone", "commoner", ("widow", "clothier"), 71,
        "Small, thin and bent, in a russet kirtle with a wimple and a veil over white hair",
        head="old-widow",
        stoop=0.050,
    ),
    her(
        "basket-woman", "crone-apron", "commoner", ("widow", "basket maker", "countrywoman", "hawker"), 67,
        "Small and thin, in the undyed wool of brown sheep with a linen apron and a kerchief",
        "undyed", head="herb-seller", skin="weathered", stoop=0.030,
    ),
)


YORK = Path(__file__).resolve().parents[2] / "assets/life/york-people.json"


def bodies(people, there=PEOPLE):
    """Which of our women stands for each woman of York: one with her trade and
    about her age, and no body more often than needed."""
    used, out = Counter(), {}
    for p in people:
        if p["sex"] != "f":
            continue
        trade = p["called"].removeprefix("the ")
        fits = [b for b in there if trade in b.can] or there
        best = min(fits, key=lambda b: (abs(b.age - p["age"]) / 3 + 2.0 * used[b.name] + 0.5 * used["head", b.head], b.name))
        used.update((best.name, ("head", best.head)))
        out[p["id"]] = best
    return out


def main(lights, out, *names):
    crowd.main(lights, out, *names, people=PEOPLE)
    out = Path(out).resolve()
    there = [p for p in PEOPLE if (out / p.name / "resident.json").exists()]
    people = json.loads(YORK.read_text(encoding="utf-8"))["outsiders"]
    men = [dict(who=who, body=(out / b.name / "resident.json").as_posix()) for who, b in bodies(people, there).items()]
    (out.parent / f"{out.name}-cast.json").write_text(json.dumps(dict(version=1, men=men), indent=1) + "\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
