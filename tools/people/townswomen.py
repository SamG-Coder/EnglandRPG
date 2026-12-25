"""The women of York, made from a few light ones as crowd.py makes the men.

python tools/people/townswomen.py LIGHT_FOLDERS OUT [NAME ...]

LIGHT_FOLDERS holds what tools/people/light.py made of each woman of woman.py
in the clothes of FITTED. OUT and OUT.json are like those of crowd.py. All of
them are older than twenty. What is known about their dress stands in
docs/engineering/people/women.md.
"""

import sys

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
# assets/life/york-people.json. An apron is for work, a veil that falls to the
# shoulders is not.
WORK = (
    "maidservant", "dairy seller", "poulterer", "fruit seller", "gardener", "potter",
    "basket maker", "baker", "chandler", "water carrier", "hawker",
)
HOUSE = ("housewife", "brewer", "clothier", "chandler", "baker", "poulterer")
STALL = (
    "dairy seller", "poulterer", "brewer", "baker", "gardener", "potter", "basket maker",
    "countrywoman", "fruit seller", "hawker", "water carrier", "housewife",
)


def her(name, body, rank, can, age, note, dye="", hair="", skin="", **more):
    """One woman. She is fair whatever her rank, for women work at home. Only
    those of the market and the country are weathered, and nobody is tanned."""
    skin = skin or woman.WOMEN[body.split("-")[0]].tone
    wool = next(k.split("-")[0] for k in FITTED[body] if k.endswith("-kirtle"))
    dyes = {"cote": (wool, dye)} if dye else {}
    return Person(name, body, rank, can, note, age, dyes, hair, face=body.split("-")[0], skin=skin, woman=True, **more)


PEOPLE = (
    her(
        "maid", "maid", "servant", (*WORK, "spinster"), 21,
        "Slender and just over twenty, in a grey kirtle with a linen apron, light brown hair under a kerchief",
        own=True,
    ),
    her(
        "spinster", "maid-bare", "commoner", (*WORK, "spinster", "countrywoman"), 24,
        "In a madder kirtle with a linen girdle, her red plaits without a cloth, as only the unmarried go",
        hair="red",
    ),
    her(
        "dairymaid", "maid", "commoner", (*WORK, "spinster"), 23,
        "Slender, in green with a linen apron, fair hair under a kerchief",
        "green", "fair",
    ),
    her(
        "wife", "wife", "craftsman", HOUSE, 36,
        "In a woad blue kirtle with a leather girdle and a white veil over brown hair",
        own=True,
    ),
    her(
        "baker", "wife-apron", "craftsman", (*STALL, "housewife", "maidservant"), 32,
        "In a dull green kirtle with a linen apron, light hair under a kerchief",
        hair="light",
    ),
    her(
        "merchant-wife", "wife", "merchant", HOUSE, 39,
        "In murrey with a leather girdle and a white veil over black hair",
        "murrey", "black",
    ),
    her(
        "matron", "matron", "commoner", STALL, 50,
        "Stout and fifty, in a russet kirtle with a linen apron and a kerchief, reddened by the market",
        own=True,
    ),
    her(
        "innkeeper", "matron-wimple", "craftsman", (*HOUSE, "clothier"), 47,
        "Stout, in a madder kirtle with a leather girdle, a wimple below her chin and a veil over it",
        hair="brown", skin="pale",
    ),
    her(
        "poulterer", "matron", "commoner", STALL, 55,
        "Stout, in the undyed wool of brown sheep with a linen apron, grey hair under a kerchief",
        "undyed", "white",
    ),
    her(
        "widow", "widow", "craftsman", ("widow", "clothier", "chandler"), 64,
        "Lean and past sixty, in dark grey with a wimple below her chin and a veil over it",
        "dark-grey", own=True,
    ),
    her(
        "herb-seller", "widow-apron", "commoner", ("widow", "countrywoman", "basket maker", "gardener", "hawker"), 61,
        "Lean, in a russet kirtle with a linen apron and a kerchief over grey hair",
        skin="weathered",
    ),
    her(
        "old-widow", "widow", "commoner", ("widow", "basket maker"), 70,
        "White and bent, in brown with a wimple and a veil",
        "brown", "white", stoop=0.045,
    ),
    her(
        "lass", "lass", "commoner", (*WORK, "spinster", "countrywoman"), 24,
        "Tall, in a green kirtle with a linen girdle, freckled, with two red plaits and no cloth on her head",
        own=True,
    ),
    her(
        "water-woman", "lass-apron", "commoner", (*WORK, "spinster"), 26,
        "Tall, in blue with a linen apron, brown hair under a kerchief",
        hair="brown",
    ),
    her(
        "goodwife", "goodwife", "craftsman", (*HOUSE, "maidservant", "dairy seller"), 33,
        "Small and sturdy, in a madder kirtle with a linen apron, dark hair under a kerchief",
        own=True,
    ),
    her(
        "draper-wife", "goodwife-veil", "merchant", HOUSE, 30,
        "Small, in a dark green kirtle with a leather girdle and a white veil over fair hair",
        "dark-green", "fair",
    ),
    her(
        "alewife", "alewife", "commoner", (*STALL, "housewife"), 46,
        "Tall and strong, in a grey kirtle with a linen apron and a veil",
        own=True,
    ),
    her(
        "goldsmith-wife", "alewife-wimple", "merchant", HOUSE, 43,
        "Tall, in a woad blue kirtle with a leather girdle, a wimple and a veil",
        hair="dark", skin="pale",
    ),
    her(
        "crone", "crone", "commoner", ("widow", "clothier"), 71,
        "Small, thin and bent, in a russet kirtle with a wimple and a veil over white hair",
        own=True, stoop=0.050,
    ),
    her(
        "basket-woman", "crone-apron", "commoner", ("widow", "basket maker", "countrywoman", "hawker"), 67,
        "Small and thin, in the undyed wool of brown sheep with a linen apron and a kerchief",
        "undyed", skin="weathered", stoop=0.030,
    ),
)


if __name__ == "__main__":
    crowd.main(*sys.argv[1:], people=PEOPLE)
