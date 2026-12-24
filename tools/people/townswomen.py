"""The women of York, made from a few light ones as crowd.py makes the men.

python tools/people/townswomen.py LIGHT_FOLDERS OUT [NAME ...]

LIGHT_FOLDERS holds what tools/people/light.py made of each woman of woman.py
in the clothes of FITTED. OUT and OUT.json are like those of crowd.py. All of
them are older than twenty. What is known about their dress stands in
docs/engineering/people/women.md.
"""

import sys

import crowd
from crowd import Person

#: What each light woman was fitted with, from which man and with which pieces.
FITTED = {
    "maid": ("boots", "grey-kirtle", "linen-apron", "kerchief"),
    "wife": ("boots", "blue-kirtle", "girdle", "veil"),
    "matron": ("boots", "russet-kirtle", "linen-apron", "kerchief"),
    "widow": ("boots", "grey-kirtle", "veil", "wimple"),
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


def her(name, body, rank, can, note, dye="", hair="", old=""):
    dyes = {"cote": (old, dye)} if dye else {}
    return Person(name, body, rank, can, note, dyes, hair, woman=True)


PEOPLE = (
    her(
        "maid", "maid", "servant", (*WORK, "spinster"),
        "Slender and just over twenty, in a grey kirtle with a linen apron, her brown hair under a kerchief",
    ),
    her(
        "second-maid", "maid", "servant", (*WORK, "spinster"),
        "The same in madder red with fair hair",
        "madder", "fair", "grey",
    ),
    her(
        "third-maid", "maid", "commoner", (*WORK, "spinster", "countrywoman"),
        "The same in green with red hair",
        "green", "red", "grey",
    ),
    her(
        "wife", "wife", "craftsman", HOUSE,
        "A woman of thirty-six in a woad blue kirtle with a leather girdle and a white veil",
    ),
    her(
        "second-wife", "wife", "merchant", HOUSE,
        "The same in murrey with light hair",
        "murrey", "light", "blue",
    ),
    her(
        "third-wife", "wife", "craftsman", HOUSE,
        "The same in tawny with black hair",
        "tawny", "black", "blue",
    ),
    her(
        "matron", "matron", "commoner", STALL,
        "Stout and fifty, in a russet kirtle with a linen apron and a kerchief",
    ),
    her(
        "second-matron", "matron", "commoner", STALL,
        "The same in the undyed wool of brown sheep",
        "undyed", "brown", "russet",
    ),
    her(
        "third-matron", "matron", "craftsman", STALL,
        "The same in dark green, already grey",
        "dark-green", "white", "russet",
    ),
    her(
        "widow", "widow", "craftsman", ("widow", "clothier", "chandler"),
        "Past sixty, in a dark grey kirtle with a wimple below her chin and a veil over it",
        "dark-grey", "", "grey",
    ),
    her(
        "second-widow", "widow", "commoner", ("widow", "countrywoman", "basket maker"),
        "The same in brown",
        "brown", "", "grey",
    ),
)


if __name__ == "__main__":
    crowd.main(*sys.argv[1:], people=PEOPLE)
