"""Test the register of the village: houses, kin, ages, offices, deaths and names.

    python tools/story/people.py           report, exit code 1 on a fault
    python tools/story/people.py --mutate  prove that each test catches its fault

The register is data in assets/story/residents.json. This looks for a child
older than its mother, two people under one name, a juror without a holding,
an empty house with cows in it, somebody the story needs who has died before,
and a real tenant's name on an invented person. Whether these people are good
company is not for a script to say.
"""

import copy
import json
import re
import sys
from collections import Counter
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "assets" / "story"
YORK = DATA.parent / "life" / "york-people.json"
HOUSE = "id row kind oxgangs rent_farthings lived_in arrears_farthings beasts note basis".split()
PERSON = (
    "id name called sex age house place_in_house work offices reads origin kin wants knows speaks fate_1369 basis"
).split()
AWAY = "id name called sex age from work offices reads kin wants knows speaks basis".split()
ROWS = "west north east south church".split()
OFFICES = {
    "grave": 1, "jurors": 12, "hayward": 1, "pinder": 1, "constable": 1,
    "ale-tasters": 2, "byrlawmen": 2, "holy-water clerk": 1,
}  # fmt: skip
SINGLE = {"jurors": "juror", "ale-tasters": "ale-taster", "byrlawmen": "byrlawman"}
#: Rent of an oxgang and of a cottage for a year, in farthings.
OXGANG, COTTAGE = 432, 96
SICKNESS = "1369-06-20", "1369-11-05"
FATES = {"lives": ["outcome"], "dies": ["outcome", "date"], "open": ["outcome", "turns_on", "date_if_lost"]}
#: Without them the last scenes cannot be played.
NEEDED = "hugh william margaret richard agnes nicholas walter maud juliana".split()
#: Names from the rolls. No invented person may carry one.
TENANTS = (
    "Lyelff Cawod Martynson Pryket Geoffrey Schephird Whyt Henrykesson Heslerton Euphemia Gemelyng Akclum Broune Robyn Dowson"
).split() + "Walter del Hill|William del Hill|John Robertson|John Robson|John Thomson|John Watson".split("|")
WRONG = {
    "a dash": r"—|–",
    "a contrast": r"\bnot (?:just|only|merely)\b|\bnot [^.,]{1,40}, but\b",
    "a word of another time": r"\b(okay|teenager|medieval|feudal|minutes?|seconds|police|economy|trauma|resources?|"
    r"community|process)\b",
    "two spaces": r"  ",
    "an odd character": r"[^\x20-\x7e]",
}


def houses(book):
    for h in book["houses"]:
        n, beasts = h["oxgangs"], h["beasts"]
        if list(h) != HOUSE or h["row"] not in ROWS or h["basis"] not in "ERC":
            yield f"{h['id']}: a field is missing or wrong"
        if (h["kind"] == "holding") != (n in (2, 3)):
            yield f"{h['id']}: a {h['kind']} with {n} oxgangs"
        if any(type(v) is not int or v < 0 for v in [h["rent_farthings"], h["arrears_farthings"], *beasts.values()]):
            yield f"{h['id']}: a sum or a herd is no whole number"
        if h["rent_farthings"] != (n * OXGANG or COTTAGE):
            yield f"{h['id']}: the rent does not fit the land"
        large = beasts["oxen"] + beasts["horses"] + beasts["cows"]
        if n and (large > 3 * n or beasts["sheep"] > 30 * n or beasts["pigs"] > 3 * n or beasts["geese"] > 5 * n):
            yield f"{h['id']}: more beasts than the common allows"
        if not h["lived_in"] and any(beasts.values()):
            yield f"{h['id']}: beasts in an empty house"
        if h["lived_in"] and not any(p["house"] == h["id"] for p in book["people"]):
            yield f"{h['id']}: lived in by nobody"
    lived = [h for h in book["houses"] if h["lived_in"]]
    if (len(book["houses"]), len(lived), sum(h["oxgangs"] for h in lived)) != (30, 24, 35):
        yield "the houses do not add up to 30, 24 lived in, 35 oxgangs held"


def people(book):
    home = {h["id"]: h for h in book["houses"]}
    everybody = book["people"] + book["outsiders"]
    by = {p["id"]: p for p in everybody}
    for field in ("id", "name", "called", "wants", "knows", "speaks"):
        for value, n in Counter(p[field] for p in everybody if p.get(field)).items():
            if n > 1:
                yield f"{n} people share one {field}: {value}"
    for p in book["people"]:
        if list(p) != PERSON:
            yield f"{p['id']}: a field is missing or wrong"
        if p["house"] not in home:
            yield f"{p['id']}: there is no house {p['house']}"
        # Agnes hides in one of the empty ones. That is part of the story.
        elif not home[p["house"]]["lived_in"] and p["id"] != "agnes":
            yield f"{p['id']}: lives in an empty house"
    for p in book["outsiders"]:
        if [k for k in p if k != "note"] != AWAY:
            yield f"{p['id']}: a field is missing or wrong"
    children = {}
    for p in everybody:
        for role, other in p["kin"].items():
            if other not in by:
                yield f"{p['id']}: the {role} {other} is nobody"
                continue
            q = by[other]
            years = q["age"] - p["age"]
            if role == "mother":
                children.setdefault(other, []).append(p["age"])
                if q["sex"] != "f" or not 16 <= years <= 45:
                    yield f"{p['id']}: the mother {other} was {years}"
            elif role == "father" and (q["sex"] != "m" or not 17 <= years <= 60):
                yield f"{p['id']}: the father {other} was {years}"
            elif role == "spouse" and (q["kin"].get("spouse") != p["id"] or min(p["age"], q["age"]) < 15):
                yield f"{p['id']}: {other} does not know of the marriage"
    for mother, ages in children.items():
        if len(set(ages)) < len(ages):
            yield f"{mother}: two children of the same age"


def offices(book):
    home = {h["id"]: h for h in book["houses"]}
    held = {}
    for office, row in book["offices"].items():
        for h in row["holders"]:
            held.setdefault(h["id"], set()).add(SINGLE.get(office, office))
    counted = {k: len({h["id"] for h in v["holders"]}) for k, v in book["offices"].items()}
    if counted != OFFICES:
        yield f"the number of men in office is wrong: {counted}"
    for who in held.keys() - {p["id"] for p in book["people"]}:
        yield f"{who}: holds an office and does not live here"
    for p in book["people"]:
        mine = set(p["offices"])
        if mine != held.get(p["id"], set()):
            yield f"{p['id']}: the offices do not agree"
        if mine and (p["sex"] != "m" or (p["age"] < 21 and mine != {"holy-water clerk"})):
            yield f"{p['id']}: cannot hold {', '.join(sorted(mine))}"
        if "juror" in mine and home[p["house"]]["kind"] != "holding":
            yield f"{p['id']}: a juror without a holding"
        if "juror" in mine and "grave" in mine:
            yield f"{p['id']}: the grave sits on his own jury"


def fates(book, arc):
    dead, still_open = {}, 0
    for p in book["people"]:
        f = p["fate_1369"]
        if list(f) != FATES.get(f["outcome"]):
            yield f"{p['id']}: a fate without its fields"
        day = f.get("date") or f.get("date_if_lost")
        if day and not SICKNESS[0] <= day <= SICKNESS[1]:
            yield f"{p['id']}: {day} is outside the pestilence"
        still_open += f["outcome"] == "open"
        if f["outcome"] == "dies":
            dead[p["id"]] = f["date"]
    if still_open > 4:
        yield "more than four fates are open"
    for who in NEEDED:
        if who in dead:
            yield f"{who} is needed in the last scenes and dies"
    known = {p["id"] for p in book["people"] + book["outsiders"]}
    # People of York have a list of their own.
    known |= {p["id"] for p in json.loads(YORK.read_text(encoding="utf-8"))["outsiders"]}
    for scene in arc["scenes"]:
        for who in scene["people"]:
            if who not in known:
                yield f"scene {scene['id']}: nobody is called {who}"
            elif dead.get(who, "9") < scene["date"]:
                yield f"scene {scene['id']}: {who} is dead by then"


def words(book):
    text = json.dumps(book, ensure_ascii=False)
    for name in TENANTS:
        if re.search(rf"\b{name}\b", text):
            yield f"{name} is a name from the rolls"
    for what, pattern in WRONG.items():
        for hit in re.finditer(pattern, text):
            yield f"{what}: ...{text[max(0, hit.start() - 40) : hit.end() + 30]}..."


def run(book, arc):
    return {
        "houses": list(houses(book)),
        "people": list(people(book)),
        "offices": list(offices(book)),
        "fates": list(fates(book, arc)),
        "words": list(words(book)),
    }


def spoil(book):
    """The register with one fault at a time, and what the test has to say."""

    def edit(words, change):
        b = copy.deepcopy(book)
        found = {x["id"]: x for x in b["houses"] + b["people"] + b["outsiders"]}
        change(b, found)
        return words, b

    dies = {"outcome": "dies", "date": "1369-09-01"}
    yield edit("share one id", lambda b, x: x["alan"].update(id="hugh"))
    yield edit("share one name", lambda b, x: x["alan"].update(name=x["hugh"]["name"]))
    yield edit("father nobody is nobody", lambda b, x: x["ellen"]["kin"].update(father="nobody"))
    yield edit("the mother magota was", lambda b, x: x["magota"].update(age=33))
    yield edit("does not know of the marriage", lambda b, x: x["isolda-wrightson"].update(kin={}))
    yield edit("there is no house", lambda b, x: x["cecily"].update(house="west-13"))
    yield edit("lives in an empty house", lambda b, x: x["cecily"].update(house=x["agnes"]["house"]))
    yield edit("lived in by nobody", lambda b, x: x["thomas"].update(house="church-2"))
    yield edit("a field is missing", lambda b, x: x["maud"].pop("speaks"))
    yield edit("do not add up", lambda b, x: b["houses"].pop())
    yield edit("more beasts than", lambda b, x: x["west-5"]["beasts"].update(sheep=90))
    yield edit("no whole number", lambda b, x: x["west-5"].update(arrears_farthings=1.5))
    yield edit("the rent does not fit", lambda b, x: x["west-5"].update(rent_farthings=1))
    yield edit("cannot hold", lambda b, x: x["john-hobson"].update(sex="f"))
    yield edit("number of men in office", lambda b, x: b["offices"]["jurors"]["holders"].pop())
    yield edit("the offices do not agree", lambda b, x: x["walter"].update(offices=[]))
    yield edit("outside the pestilence", lambda b, x: x["laurence"]["fate_1369"].update(date="1369-06-01"))
    yield edit("dies", lambda b, x: x["maud"].update(fate_1369=dies))
    yield edit("is dead by then", lambda b, x: x["hugh"].update(fate_1369={**dies, "date": "1369-07-22"}))
    yield edit("a name from the rolls", lambda b, x: x["john-gibbeman"].update(name="Reynold Martynson"))
    yield edit("another time", lambda b, x: x["maud"].update(wants="She wants resources."))


def main():
    book = json.loads((DATA / "residents.json").read_text(encoding="utf-8"))
    arc = json.loads((DATA / "arc.json").read_text(encoding="utf-8"))
    if "--mutate" in sys.argv:
        missed = 0
        for expected, broken in spoil(book):
            hit = any(expected in fault for group in run(broken, arc).values() for fault in group)
            missed += not hit
            print(f"{'caught' if hit else 'MISSED'}  {expected}")
        return 1 if missed else 0
    faults = 0
    for name, found in run(book, arc).items():
        faults += len(found)
        print(f"{name:8} {'ok' if not found else ''}")
        for fault in found:
            print(f"  {fault}")
    folk, lived = book["people"], [h for h in book["houses"] if h["lived_in"]]
    housed = sum(p["house"] in {h["id"] for h in lived} for p in folk)
    dead = sum(p["fate_1369"]["outcome"] == "dies" for p in folk)
    print(
        f"\n{housed} people in {len(lived)} of {len(book['houses'])} houses, {len(folk) - housed} in one that ought to be empty, "
        f"{len(book['outsiders'])} from outside\n"
        f"{sum(p['age'] < 15 for p in folk)} are fourteen or younger, {sum(p['age'] >= 60 for p in folk)} are sixty or older\n"
        f"{dead} die in 1369 and {sum(p['fate_1369']['outcome'] == 'open' for p in folk)} fates hang on the player"
    )
    return 1 if faults else 0


if __name__ == "__main__":
    raise SystemExit(main())
