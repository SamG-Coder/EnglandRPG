"""The grown people of the village who have no full body: who is made from whom.

python tools/people/villagers.py LIGHT_MEN FINISHED_WOMEN LIGHT_WOMEN OUT [NAME ...]

LIGHT_MEN holds the light men of crowd.py, FINISHED_WOMEN what anew.py made for
York and LIGHT_WOMEN the light women that those came from. OUT gets one folder for
each name of assets/story/residents.json in the tables below. Ages and work are
those of that file. Whoever sleeps in the same house or works in the same yard has
another body, another head and other dyes. What each wears is C, within what
docs/history/ranks.md says about people who plough: russet, undyed wool and brown
or grey sheep for most, a dye for those with three oxgangs and for a feast.
"""

import json
import shutil
import sys
from dataclasses import replace
from pathlib import Path

import anew
import casts
import crowd
import men
import numpy as np
import townswomen
from casts import Cast, Mix
from crowd import DYES, WORN, Person
from traits import TRAITS


def his(name, body, age, note, hair="", skin="field", beard="whole", rank="commoner", looks=None, **dyes):
    """A man. A dye names the new colour, and OLD says which one his body has."""
    return Person(name, body, rank, (), note, age, {slot: (OLD[body][slot], new) for slot, new in dyes.items()}, hair, beard, skin=skin, looks=looks or {})


#: The dyes of the light men.
OLD = {
    "lean": dict(cote="blue", hose="grey-hose"),
    "fair": dict(cote="madder", hood="green", hose="hose"),
    "short": dict(cote="green", hose="hose"),
    "hooded": dict(cote="russet", hood="blue", hose="hose"),
    "dark": dict(cote="blue", hose="hose"),
    "old": dict(cote="russet", hood="grey", hose="hose"),
    "apprentice": dict(cote="russet", hose="hose"),
    "thin": dict(cote="grey", hose="hose"),
    "stout": dict(cote="madder", hose="grey-hose"),
    "craftsman": dict(cote="green", hose="hose"),
    "ancient": dict(cote="grey", hose="grey-hose"),
    "clerk": dict(),
}
MEN = (
    his("thomas-hudson", "lean", 52, "Farms three oxgangs, in a tawny cote with a felt hat", cote="tawny"),
    his("john-hudson", "fair", 21, "His son, in brick red with a dark hood", "light", cote="brick", hood="dark-grey"),
    his("walter", "short", 45, "With a plough team of his own, in russet under a straw hat", "dark", cote="russet", hose="brown"),
    his("robert-perysman", "hooded", 24, "Walter's ploughman, in brown sheep's wool with a russet hood", "red", cote="sheep", hood="russet"),
    his("john-adamson", "dark", 34, "Watches the corn, in undyed wool", "light", cote="undyed", hose="grey"),
    his("john-wrightson", "old", 64, "Whom they ask where a strip ends, in grey with a brown hood", cote="grey", hood="brown"),
    his("william-nikson", "hooded", 38, "Shears for others, in brown with a grey hood", "brown", cote="brown", hood="grey", hose="dark-grey"),
    his("thomas-rede", "apprentice", 19, "Strikes for the smith, in grey with a leather apron", "black", cote="dark-grey", hose="brown"),
    his("ralph-webster", "thin", 44, "Frames houses, in russet with a leather apron", "brown", cote="russet", hose="dark-grey"),
    his("john-nelson", "stout", 35, "Kills pigs for the neighbours, in brick red with an apron", "light", cote="brick"),
    his("thomas-sisson", "lean", 50, "The weaver, pale from his loom, in a dark grey cote of his own", skin="weathered", cote="dark-grey"),
    his("laurence", "craftsman", 29, "Cuts and sews, in pale blue with a coif", "dark", skin="weathered", cote="pale-blue", hose="grey"),
    his("richard-lowson", "ancient", 68, "Mends harness, in brown sheep's wool", "white", cote="sheep"),
    his("john-del-garth", "dark", 46, "Sells butter at Malton, in dark green", "red", cote="dark-green", hose="dark-grey"),
    his("william-del-garth", "fair", 18, "His son, in woad blue with a brown hood", "brown", cote="woad", hood="brown"),
    his("william-theker", "short", 52, "Lays hedges, in brown sheep's wool under a straw hat", "brown", cote="sheep", hose="dark-grey"),
    his("roger", "stout", 50, "The miller, white with flour", "fair", skin="weathered", cote="undyed"),
    his("william-perkynson", "hooded", 20, "His son, in undyed wool with a madder hood", "fair", cote="undyed", hood="madder", hose="grey"),
    his("robert-del-grene", "hooded", 40, "The shepherd, in grey with a brown hood", "dark", cote="grey", hood="brown", looks=dict(beard="long")),
    his("john-hobson", "dark", 28, "Thatches and digs, in russet", "black", cote="russet", hose="brown"),
    his("thomas", "clerk", 38, "The chaplain, shaved, in a long black gown", "brown", skin="pale", rank="clergy"),
)

#: Name, age, whose body in York, the two heads that hers stands between, the dye
#: of her kirtle, the colour of her hair, whose cheeks she has, and her work.
WOMEN = (
    ("magota", 47, "matron", "wife", "matron", "russet", "brown", "poor", "milks ewes and makes cheese"),
    ("alice-hudson", 33, "goodwife", "lady", "dairymaid", "tawny", "light", "fair", "runs the dairy of Thomas Hudson"),
    ("joan", 44, "alewife", "innkeeper", "wife", "brick", "dark", "merchant", "brews and sells ale"),
    ("isabel-joandoghter", 19, "spinster", "ellen", "lady", "undyed", "dark", "thin", "serves the ale, in two plaits"),
    ("beatrice-carter", 34, "baker", "goodwife", "maid", "brown", "red", "tall", "grinds malt and milks"),
    ("juliana", 36, "water-woman", "widow", "maid", "grey", "black", "lean", "combs wool, a widow"),
    ("emma-colynson", 37, "goodwife", "matron", "dairymaid", "woad", "brown", "stout", "feeds a household of eight"),
    ("alice-gibdoghter", 18, "maid", "dairymaid", "ellen", "sheep", "fair", "short", "milks for Walter"),
    ("christian-adamson", 31, "dairymaid", "wife", "goodwife", "russet", "light", "lean", "milks and spins flax"),
    ("isolda-wrightson", 60, "herb-seller", "widow", "innkeeper", "grey", "white", "old", "keeps the garden"),
    ("joan-nikson", 32, "baker", "dairymaid", "wife", "undyed", "dark", "fair", "has a child of ten weeks"),
    ("alice-nikson", 27, "water-woman", "goodwife", "ellen", "russet", "fair", "craftsman", "reaps and binds"),
    ("katherine-scot", 36, "goodwife", "lady", "matron", "madder", "black", "tall", "works the bellows of the smith"),
    ("emma-webster", 37, "baker", "poulterer", "lady", "woad", "light", "short", "keeps bees"),
    ("alice-rogerson", 41, "wife", "wife", "innkeeper", "madder", "brown", "merchant", "the reeve's wife, in a veil"),
    ("avice", 71, "old-widow", "poulterer", "widow", "dark-grey", "white", "ancient", "the reeve's mother"),
    ("agnes-nelson", 33, "dairymaid", "maid", "poulterer", "brick", "red", "stout", "brews and keeps two cows"),
    ("agnes", 22, "lass", "maid", "dairymaid", "sheep", "black", "thin", "reaps by the day and sleeps where she may"),
    ("emma-sisson", 45, "matron", "goodwife", "widow", "dark-green", "dark", "lean", "winds yarn for the weaver"),
    ("margery-lowson", 30, "water-woman", "ellen", "wife", "sheep", "red", "poor", "runs two oxgangs, a widow"),
    ("ellen", 26, "maid", "ellen", "ellen", "madder", "light", "tall", "keeps the house of Richard"),
    ("alice-del-garth", 41, "goldsmith-wife", "matron", "lady", "tawny", "light", "fair", "runs the largest dairy"),
    ("alice-theker", 46, "poulterer", "poulterer", "goodwife", "brown", "brown", "merchant", "spins and keeps geese"),
    ("denise", 43, "innkeeper", "innkeeper", "lady", "russet", "red", "stout", "the midwife, wife of the miller"),
    ("alice-del-grene", 35, "goodwife", "ellen", "matron", "undyed", "fair", "craftsman", "milks ewes on the wold"),
    ("joan-hobson", 24, "maid", "goodwife", "lady", "brown", "brown", "fair", "hands up the straw to the thatcher"),
    ("maud", 52, "herb-seller", "matron", "poulterer", "sheep", "white", "poor", "fires the common oven"),
)
IRIS = (0.15, 0.225, 0.27), (0.14, 0.18, 0.17), (0.13, 0.17, 0.12), (0.12, 0.095, 0.05), (0.085, 0.06, 0.032), (0.17, 0.21, 0.23)
WEATHERED = "ploughs", "reaps", "ewes", "oven", "garden", "oxgangs", "bees", "straw", "geese"


def look(name, age, form, hair):
    """How she is finished: her colours, brows, lids and lines, from her name and her age."""
    r = np.random.default_rng(men.seeded(name))
    years = float(np.clip((age - 26) / 40, 0, 1))
    own = {k: float(np.clip(r.normal(0, 0.24), -0.5, 0.5)) for k in TRAITS}
    grey = np.clip((age - 42) / 26, 0, 1)
    colour = (1 - grey) * np.array(crowd.HAIR[hair]) * r.uniform(0.85, 1.15) + grey * np.array((0.42, 0.39, 0.34))
    return Cast(
        age=age, form=form, years=years, lines=0.9 * years**1.4, iris=IRIS[r.integers(len(IRIS))], hair=tuple(np.round(colour, 3)),
        wide=r.uniform(0.75, 0.98), lift=r.uniform(-0.6, 0.9), arch=r.uniform(0.55, 1.15), ink=float(1 - 0.8 * grey), shade=r.uniform(0.62, 0.8),
        few=0.35 * float(grey), cheeks=r.uniform(0.8, 1.5), heavy=1.2 * years * r.uniform(0.6, 1.2), small=r.uniform(0.03, 0.06), traits=own,
    )


def head_of(name):
    """What her head is called in casts.py. Ellen has a namesake there."""
    return f"{name}-of-the-village" if name in casts.CASTS else name


for name, age, _, a, b, _, hair, form, _ in WOMEN:
    share = float(np.random.default_rng(men.seeded(name) + 1).uniform(0.35, 0.65))
    casts.BETWEEN[head_of(name)] = Mix(a, b, share, look(name, age, form, hair))


def redyed(folder, old, new):
    """Another dye in her kirtle, which has one of crowd.py already."""
    for item in json.loads((folder / "resident.json").read_text())["items"]:
        if item["slot"] != "cote":
            continue
        path = folder / (item["asset"] + ".bin")
        raw = path.read_bytes()
        v = np.frombuffer(raw, "<f4", 16 * item["vertices"]).reshape(-1, 16).copy()
        kept = WORN.get("her")
        WORN["her"] = old
        v = crowd.dyed(v, "her", new)
        if kept is None:
            del WORN["her"]
        fresh = path.with_suffix(".fresh")
        fresh.write_bytes(v.astype("<f4").tobytes() + raw[v.nbytes :])
        fresh.replace(path)


def woman(row, finished, lights, light_men, out):
    name, age, body, *_, dye, hair, _, work = row
    source = next(p for p in townswomen.PEOPLE if p.name == body)
    outside = any(word in work for word in WEATHERED)
    person = replace(source, name=name, age=age, head=head_of(name), hair="", skin="weathered" if outside else "pale")
    # Her linen lies as it lay on the woman of York.
    anew.make(finished / body, lights / source.body, light_men, out / name, person, lay=lambda *_: None)
    old = source.dyes.get("cote")
    wool = next(k.split("-")[0] for k in townswomen.FITTED[source.body] if k.endswith("-kirtle"))
    redyed(out / name, DYES[old[1]] if old else WORN[wool], dye)


def main(light_men, finished, lights, out, *names):
    light_men, finished, lights, out = map(Path, (light_men, finished, lights, out))
    out.mkdir(parents=True, exist_ok=True)
    for p in MEN:
        if not names or p.name in names:
            shutil.rmtree(out / p.name, ignore_errors=True)
            crowd.make(light_men / p.body, out / p.name, p)
    for row in WOMEN:
        if not names or row[0] in names:
            shutil.rmtree(out / row[0], ignore_errors=True)
            woman(row, finished, lights, light_men, out)


if __name__ == "__main__":
    main(*sys.argv[1:])
