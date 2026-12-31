"""Test the beginnings: three people, one story, and a first hour that teaches.

    python tools/story/starts.py           report, exit code 1 on a fault
    python tools/story/starts.py --mutate  prove that each test catches its fault
    python tools/story/starts.py --write   write docs/story/beginnings.md again

The beginnings are data in assets/story/beginnings.json. This looks for a
lesson that nobody gives, somebody who asks for something and is not there, a
choice that no ending remembers, a road that takes longer than its days, an
event of the common story in which one of the three has nothing to do, and a
way of William's through the story, as he goes it while somebody else is
played, that cannot be gone.
"""

import copy
import json
import random
import re
import sys
from pathlib import Path

import check

DOC = Path(__file__).resolve().parents[2] / "docs" / "story" / "beginnings.md"
#: How far each town lies up the road, as check.NORTH counts it.
TOWNS = {"wharram": 0, "york": 22, "loch-ness": 392}
WALKS = 400


def texts(start):
    yield "line", start["line"]
    yield "wrong", start["wrong"]
    yield "why", start["why"]
    for s in start["scenes"]:
        yield s["id"], s["what"]
        yield s["id"], s["play"]
        for o in s["choice"]["options"]:
            yield s["id"], o["text"]
            yield s["id"], o.get("then", "")
    for it in start["teaches"]:
        yield it["lesson"], it["what"]
    yield from start["middle"].items()
    for it in start["ends"]:
        yield it["id"], it["text"]


def check_people(book, arc, people):
    seen = set()
    for s in book["beginnings"]:
        for who in [s["who"], *(p for x in s["scenes"] for p in x["people"]), *(t["who"] for t in s["teaches"])]:
            if who != "nobody" and who not in people:
                yield f"{s['id']}: nobody is called '{who}'"
        if s["who"] in seen or s["line"] in seen:
            yield f"{s['id']}: is the same as another one"
        seen |= {s["who"], s["line"]}
        if len(s["line"]) > 76 or not s["line"].endswith("."):
            yield f"{s['id']}: the line does not fit under a picture"
        ends = {who: x.get("until", x["date"]) for x in arc["scenes"] + s["scenes"] for who in x.get("dies", ())}
        for x in s["scenes"]:
            for who in x["people"]:
                if who in ends and ends[who] < x["date"]:
                    yield f"{s['id']}: {who} is dead since {ends[who]} and is in {x['id']}"
            if s["who"] not in x["people"]:
                yield f"{x['id']}: {s['who']} is not there"


def check_lessons(book, _arc, people):
    for s in book["beginnings"]:
        given = [t["lesson"] for t in s["teaches"]]
        for lesson in book["lessons"]:
            if given.count(lesson) != 1:
                yield f"{s['id']}: {given.count(lesson)} moments teach '{lesson}'"
        for t in s["teaches"]:
            if not t["quick"] or not t["when"]:
                yield f"{s['id']}: '{t['lesson']}' cannot be passed quickly"
            said = t["what"]
            # Nobody of 1368 says the name of a key, and no window opens.
            for hit in re.finditer(r"\b(press|key [A-Z]|button|click|tutorial|menu|save|controller|quest)\b", said, re.I):
                yield f"{s['id']}: '{hit[0]}' in '{t['lesson']}' is no word of theirs"


def check_text(book, _arc, _people):
    for s in book["beginnings"]:
        for where, text in texts(s):
            for why, pattern in check.WRONG.items():
                for hit in re.finditer(pattern, text, re.IGNORECASE):
                    yield f"{s['id']} {where}: '{hit[0]}' is {why}"


def check_roads(book, arc, _people):
    for s in book["beginnings"]:
        last = None
        if s["scenes"] and s["scenes"][0]["date"] != s["date"]:
            yield f"{s['id']}: begins on another day than its first scene"
        for x in s["scenes"]:
            place = x["place"].lower()
            here = 0 if "wharram" in place else check.north(place) or (392 if "glen urquhart" in place else 0)
            if last:
                days = check.number(x["date"]) - check.number(last[0])
                if days < 0:
                    yield f"{x['id']}: comes before the scene ahead of it"
                if abs(here - last[1]) > check.CART * max(days, 0.5):
                    yield f"{x['id']}: {abs(here - last[1])} miles are too far"
            last = x["date"], here
        if set(s["ways"]) != {b["id"] for b in book["beginnings"]} - {s["id"]}:
            yield f"{s['id']}: does not reach every other town"
        if s["id"] not in TOWNS:
            yield f"{s['id']}: nobody knows where that is"


def check_events(book, arc, _people):
    scenes = {s["id"]: s for s in arc["scenes"]}
    for name in book["events"]:
        if name not in scenes:
            yield f"the story has no event '{name}'"
    for s in book["beginnings"]:
        if list(s["middle"]) != book["events"]:
            yield f"{s['id']}: has no part in {sorted(set(book['events']) ^ set(s['middle']))}"
        named = {x["id"] for x in s["scenes"]}
        for x in s["scenes"]:
            for cause in x["because"]:
                if cause not in scenes and cause not in named:
                    yield f"{x['id']}: '{cause}' is no scene"


def check_choices(book, _arc, _people):
    for s in book["beginnings"]:
        used = {term for it in s["ends"] for term in it["if"]}
        for x in s["scenes"]:
            options = x["choice"]["options"]
            if len(options) < 2:
                yield f"{x['id']}: he decides nothing"
            for o in options:
                sets = {f"{f}={v}" for f, v in o["sets"].items()}
                if not sets & used:
                    yield f"{x['id']}: no ending remembers '{o['id']}'"
        if len(s["ends"]) < 3:
            yield f"{s['id']}: ends nearly the same whatever he does"


def check_usual(book, arc, _people):
    choices = {s["id"]: s for s in arc["scenes"] if "choice" in s}
    for name in choices.keys() ^ book["usual"].keys():
        yield f"usual: '{name}' is no choice, or nobody makes it"
    owner = {id(o): s["id"] for s in choices.values() for o in s["choice"]["options"]}
    left = []

    def pick(options, _many):
        # His luck in a fight, or whether he was there at all.
        if isinstance(options[0], str):
            return options[:1]
        name = owner[id(options[0])]
        taken = [o for o in options if o["id"] in book["usual"].get(name, ())]
        if len(taken) != len(book["usual"].get(name, ())) or not taken:
            left.append(name)
            return options[:1]
        return taken

    end = check.walk(arc, pick)
    yield from (f"usual: {fault}" for fault in end["faults"])
    yield from (f"usual: '{name}' cannot be chosen there" for name in left)
    if end["flags"].get("adam") != "home":
        yield "usual: Adam does not come home"


def check_ends(book, arc, _people):
    """Whatever he does, something is told of it at the end."""
    for s in book["beginnings"]:
        heard = set()
        for seed in range(WALKS):
            dice = random.Random(seed)
            if s["scenes"]:
                flags = {}
                for x in s["scenes"]:
                    flags.update(dice.choice(x["choice"]["options"])["sets"])
            else:
                flags = check.walk(arc, check.chance(seed))["flags"]
            found = [it["id"] for it in s["ends"] if check.meets(it["if"], flags)]
            if not found:
                yield f"{s['id']}: a way without an ending"
            heard.update(found)
        for it in s["ends"]:
            if it["id"] not in heard:
                yield f"{s['id']}: nobody ever hears the ending '{it['id']}'"


TESTS = [check_people, check_lessons, check_text, check_roads, check_events, check_choices, check_usual, check_ends]


def run(book, arc, people, quiet=False):
    faults = []
    for test in TESTS:
        found = list(dict.fromkeys(test(book, arc, people)))
        faults += found
        if not quiet:
            print(f"{test.__name__[6:]:8s} {'ok' if not found else str(len(found)) + ' faults'}")
            for fault in found[:12]:
                print("         " + fault)
    return faults


def spoil(book):
    def edit(words, change):
        b = copy.deepcopy(book)
        change({s["id"]: s for s in b["beginnings"]}, b)
        return words, b

    yield edit("0 moments teach", lambda s, b: s["york"]["teaches"].pop())
    yield edit("nobody is called", lambda s, b: s["york"].update(who="lancelot"))
    yield edit("is dead since", lambda s, b: s["york"]["scenes"][3]["people"].append("bernard"))
    yield edit("does not fit under", lambda s, b: s["wharram"].update(line="He " + "very " * 20 + "sad."))
    yield edit("no word of theirs", lambda s, b: s["wharram"]["teaches"][2].update(what="Press the button, says Margaret."))
    yield edit("another time", lambda s, b: s["loch-ness"]["scenes"][0].update(what="It takes ten minutes."))
    yield edit("too far", lambda s, b: s["loch-ness"]["scenes"][2].update(date="1369-02-20"))
    yield edit("does not reach", lambda s, b: s["york"]["ways"].pop("wharram"))
    yield edit("has no part", lambda s, b: s["loch-ness"]["middle"].pop("seal"))
    yield edit("no ending remembers", lambda s, b: s["york"]["ends"].pop())
    yield edit("cannot be chosen", lambda s, b: b["usual"].update(tweed=["show"], cross=["unasked"]))
    yield edit("is no choice", lambda s, b: b["usual"].pop("home"))
    yield edit("no event", lambda s, b: b["events"].append("coronation"))
    yield edit("nobody ever hears", lambda s, b: s["wharram"]["ends"].append({"id": "x", "if": ["adam=king"], "text": "x"}))
    yield edit("passed quickly", lambda s, b: s["wharram"]["teaches"][0].update(quick=""))


NAMES = {"wharram": "William, at Wharram", "york": "Martin, at York", "loch-ness": "Ewen, at Loch Ness"}


def page(book, arc, people):
    """docs/story/beginnings.md, from the data."""
    title = {s["id"]: s["what"].split(". ")[0] for s in arc["scenes"]}
    say = lambda who: people[who]["called"] if who in people else ""
    out = [
        "# Three beginnings, one story",
        "",
        "*Written by `python tools/story/starts.py --write` from [`assets/story/beginnings.json`](../../assets/story/beginnings.json). Change it there.*",
        "",
        "Whoever starts a new game chooses where he begins. Each beginning has a person of its own and a first hour of its own. From October 1368 on all three are drawn into the same events, and it ends for each of them where he comes from. All of it is **C**. [The story](README.md) says what it stands on.",
        "",
        "The three belong together. Each has done one small wrong with the same two sheets of writing, the pardon that names a dead man and the letter that names a living one. One left his brother and said nothing. One read the pardon and kept a line to himself. One gave the letter to the wrong man. Whoever has played one of them meets the other two, and knows something about them that they do not say.",
        "",
        "| | " + " | ".join(NAMES[s["id"]] for s in book["beginnings"]) + " |",
        "|---|" + "---|" * len(book["beginnings"]),
    ]
    row = lambda name, get: out.append(f"| {name} | " + " | ".join(get(s) for s in book["beginnings"]) + " |")
    row("The line under his picture", lambda s: s["line"])
    row("Begins on", lambda s: s["date"])
    row("What he has done", lambda s: s["wrong"])
    row("What draws him in", lambda s: s["why"])
    row("His way to the others", lambda s: " ".join(s["ways"].values()))
    out += [
        "",
        "While somebody else is played William goes his own way through the story. What he does then stands under `usual`, and the script tests that it can be done.",
        "",
        "## What the first hour teaches",
        "",
        "Nobody explains the game. Somebody needs something, and to do it one has to do it. No window opens and nothing stops. The small key at a thing that can be used shows as always, and a key that he has not needed yet shows once, at the moment when he needs it. Nobody has to do any of it, and whoever knows the game does it unasked and goes on.",
        "",
    ]
    for lesson, name in book["lessons"].items():
        out += [f"**{name[0].upper() + name[1:]}**", "", "| | Where, and who asks | What happens | Whoever knows it |", "|---|---|---|---|"]
        for s in book["beginnings"]:
            t = next(t for t in s["teaches"] if t["lesson"] == lesson)
            who = f", {say(t['who'])}" if t["who"] != "nobody" else ""
            out.append(f"| {people[s['who']]['called']} | {t['when'][0].upper() + t['when'][1:]}{who} | {t['what']} | {t['quick']} |")
        out.append("")
    out += ["## The scenes before the story takes them in", "", "William's are the first ones of [the story](README.md).", ""]
    for s in book["beginnings"]:
        for x in s["scenes"]:
            out += [f"**{x['place'][0].upper() + x['place'][1:]}, {x['date']}.** {x['what']}", "", *(f"- {o['text']}" for o in x["choice"]["options"]), ""]
    out += [
        "## The same events, seen by three",
        "",
        "| | " + " | ".join(people[s["who"]]["called"] for s in book["beginnings"]) + " |",
        "|---|" + "---|" * len(book["beginnings"]),
    ]
    dates = {s["id"]: s["date"] for s in arc["scenes"]}
    for name in book["events"]:
        out.append(f"| {dates[name]}. {title[name]}. | " + " | ".join(s["middle"][name] for s in book["beginnings"]) + " |")
    out += ["", "## How it ends for each of them", ""]
    for s in book["beginnings"]:
        out += [f"**{NAMES[s['id']]}**", "", *(f"- {it['text']}" for it in s["ends"]), ""]
    out += [
        "## More towns later",
        "",
        "A new beginning is a new entry in the data: a person, a line, a wrong that has to do with one of the two sheets, scenes, twelve lessons, a part in each event, and endings. Hull has the ship that brought William home and the father of a boy called Robert who is somebody else. Durham has the bishop's men who look for Simon's load. Stirling has the clerk who writes down what Urquhart is said to cost.",
        "",
    ]
    return "\n".join(out)


def main():
    book = json.loads((check.DATA / "beginnings.json").read_text(encoding="utf-8"))
    arc = json.loads((check.DATA / "arc.json").read_text(encoding="utf-8"))
    people = check.register()
    if "--write" in sys.argv:
        DOC.write_text(page(book, arc, people), encoding="utf-8", newline="\n")
        print(f"written: {DOC.name}")
    if "--mutate" in sys.argv:
        missed = 0
        for words, broken in spoil(book):
            hit = any(words in fault for fault in run(broken, arc, people, True))
            missed += not hit
            print(f"{'caught' if hit else 'MISSED'}  {words}")
        return 1 if missed else 0
    faults = run(book, arc, people)
    if DOC.exists() and DOC.read_text(encoding="utf-8") != page(book, arc, people):
        faults.append("page")
        print("page     docs/story/beginnings.md is older than the data")
    count = len(book["beginnings"])
    print(f"\n{count} beginnings, {len(book['lessons'])} lessons in each, {len(book['events'])} events in common")
    return 1 if faults else 0


if __name__ == "__main__":
    raise SystemExit(main())
