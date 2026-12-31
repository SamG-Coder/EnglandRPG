"""Test the story against its own calendar, people, knowledge and choices.

    python tools/story/check.py           report, exit code 1 on a fault
    python tools/story/check.py --mutate  prove that each test catches its fault

The story is data in assets/story/arc.json. This walks it as many players
would, each with other choices and other luck in a fight, and looks for what
cannot be: a dead man who speaks, a secret that nobody could have told or that
comes without a sign, a promise without an answer, a choice that changes
nothing, a lost fight that ends the story, a scene that could be left out. It
cannot say whether the story is good.
"""

import copy
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

import play

DATA = Path(__file__).resolve().parents[2] / "assets" / "story"
WALKS = 4000
#: Miles from the village, and how far a loaded cart gets in a day.
MILES = {"pocklington": 10, "malton": 6.5, "driffield": 11, "kilham": 13, "beverley": 19}
#: The same along the road north, from one place to the next.
NORTH = {"village": 0, "york": 22, "durham": 90, "tweed": 172, "perth": 262, "mounth": 312, "urquhart": 392, "inverness": 407}
CART = 14
MARKETS = {"pocklington": {2, 5}, "thursday market": {1, 3, 5}}
#: Real people may be spoken of. They do not act.
REAL = "Edward Percy Euphemia Heslerton Aton Thoresby Gemelyng Scrope Urswick Lancaster".split()
WRONG = {
    "a word of another time": r"\b(okay|teenager|medieval|feudal|Black Death|Black Prince|Middle Ages|"
    r"potato\w*|tobacco|minutes?|seconds|police|economy|trauma|process(?:ed|ing)? (?:his|her|the) \w+|"
    r"closure|agenda|resources?|community)\b",
    "a turn of phrase the brief rules out": r"\bnot (?:just|only|merely)\b|\bIt (?:is|was) not [^.]*, (?:but|it)\b|—|"
    r"\b(testament to|tapestry|shadows of|whispers? of|the weight of|haunt\w*)\b",
}


# --- the calendar of the fourteenth century


def number(iso):
    """Julian day number of a date in the calendar in use at the time."""
    y, m, d = (int(v) for v in iso.split("-"))
    a = (14 - m) // 12
    y, m = y + 4800 - a, m + 12 * a - 3
    return d + (153 * m + 2) // 5 + 365 * y + y // 4 - 32083


def weekday(iso):
    """Monday is 0."""
    return number(iso) % 7


def easter(year):
    d = (19 * (year % 19) + 15) % 30
    e = (2 * (year % 4) + 4 * (year % 7) - d + 34) % 7
    return number(f"{year}-{(d + e + 114) // 31:02}-{(d + e + 114) % 31 + 1:02}")


def after(iso, day):
    """The first such weekday after this date."""
    n = number(iso) + 1
    return n + (day - n) % 7


def feasts(year):
    y = str(year)
    return {
        "At Michaelmas": number(y + "-09-29"),
        "the Tuesday after Michaelmas": after(y + "-09-29", 1),
        "At Martinmas": number(y + "-11-11"),
        "From Lammas": number(y + "-08-01"),
        "On All Souls' Day": number(y + "-11-02"),
        "From Ascension Day": easter(year) + 39,
        "the Sunday after Midsummer": after(y + "-06-24", 6),
        "On Saint Thomas's day": number(y + "-12-21"),
        "On the night of Epiphany": number(y + "-01-06"),
        "On Easter Day": easter(year),
    }


# --- conditions, and one walk through the story


def meets(terms, flags):
    """'a=x|y', 'a!=x' and 'trust>=1' all have to hold."""
    for term in terms or ():
        flag, sign, want = re.match(r"(\w+)(!=|>=|<|=)(.+)", term).groups()
        have = flags.get(flag)
        if sign in (">=", "<"):
            if have is None or (have >= int(want)) != (sign == ">="):
                return False
        elif (have is not None and have in want.split("|")) != (sign == "="):
            return False
    return True


def settled(terms, flags):
    return all(re.match(r"\w+", term)[0] in flags for term in terms)


def decisions(scene):
    """What he decides in a scene, one after the other."""
    return [c for c in (scene.get("choice"), *scene.get("choices", ())) if c]


def speak_for_her(flags):
    """How many neighbours speak for his mother at the court. Whoever has his word
    does, and Walter and Maud fall silent if both have it for the same land."""
    given = sum(flags.get(f"p{n}") == "made" for n in range(1, 8))
    return given - 2 * (flags.get("p2") == flags.get("p3") == "made")


def answers(arc, flags):
    """What became of each promise he made, as far as that is settled.

    A line may name a flag that is not set yet. It counts only when all of its
    flags are.
    """
    found = {}
    for line in arc["account"]:
        if "promise" in line and settled(line["if"], flags) and meets(line["if"], flags):
            found.setdefault(line["promise"], []).append(line["kept"])
    return found


def walk(arc, pick):
    """Play once. `pick(options, many)` stands for the player and his luck."""
    flags, known, past, faults = {}, {}, [], []
    for name, fact in arc["facts"].items():
        known[name] = set(fact["known"])

    def tell(scene, news):
        fact, one, other = news
        if one not in known[fact]:
            faults.append(f"{scene['id']}: {one} cannot know '{fact}' yet")
        if one not in scene["people"]:
            faults.append(f"{scene['id']}: {one} is not there to tell '{fact}'")
        known[fact].add(other)

    for scene in arc["scenes"]:
        real = meets(scene.get("if"), flags)
        if not real and "otherwise" not in scene:
            faults.append(f"{scene['id']}: nothing happens on this way")
        for fact, who in scene.get("finds", ()) if real else ():
            if who not in scene["people"]:
                faults.append(f"{scene['id']}: {who} is not there to find '{fact}'")
            known[fact].add(who)
        for news in scene.get("tells", ()) if real else ():
            tell(scene, news)
        # A day that he may miss, as if he had known nothing of it.
        missed = scene.get("missed")
        if missed and pick(["there"] * 7 + ["away"], False) == ["away"]:
            flags.update(missed["sets"])
            past.append((scene["id"], ["missed"]))
            continue
        if scene["id"] == "chosen":
            flags["voices"] = speak_for_her(flags)
        for choice in decisions(scene):
            if not meets(choice.get("if"), flags):
                continue
            open_to_him = [o for o in choice["options"] if meets(o.get("needs"), flags)]
            taken = pick(open_to_him, choice.get("many", False))
            for option in taken:
                flags.update(option.get("sets", {}))
                for news in option.get("tells", ()):
                    tell(scene, news)
            past.append((scene["id"], [o["id"] for o in taken]))
            fight = scene.get("fight", {})
            fought = "by" not in fight or any(o["id"] in fight["by"] for o in taken)
            if fight.get("lost") and fought:
                if pick(["won", "lost"], False) == ["lost"]:
                    flags.update(fight["lost"]["sets"])
                    past.append((scene["id"], ["lost"]))
                else:
                    flags.update(fight.get("won", {}).get("sets", {}))
        if scene["id"] == arc["beside_from"]:
            lines = [v for v in arc["account"] if settled(v["if"], flags) and meets(v["if"], flags)]
            flags["beside"] = figures(arc, lines)["beside"]
        if scene["id"] == arc.get("trust_from", "name"):
            kept = [v for p, vs in answers(arc, flags).items() for v in vs if p != "p7"]
            flags["trust"] = sum(1 if v else -1 for v in kept)
        for rule in arc.get("derived", ()):
            if rule["after"] == scene["id"]:
                hit = any(meets(terms, flags) for terms in rule["if"])
                flags[rule["flag"]] = rule["then" if hit else "else"]
    lines = [line for line in arc["account"] if meets(line["if"], flags)]
    return {"flags": flags, "past": past, "lines": lines, "faults": faults, "known": known}


def figures(arc, lines):
    """Fires, people beside him at the barn and sown oxgangs, as the lines have it."""
    start, sums = arc["village"], Counter()
    for line in lines:
        sums.update(line.get("counts", {}))
    held = start["oxgangs_held"]
    seed = held if sums["open"] else sums["seed"]
    return {
        "fires": start["fires"] + sums["smoke"],
        "beside": max(start["beside"] + sums["stand"], 0),
        "sown": max(min(held, seed, start["hands"] + sums["sown"]), 0),
    }


def chance(seed):
    dice = random.Random(seed)

    def pick(options, many):
        if many:
            share = dice.random()
            return [o for o in options if dice.random() < share]
        return [dice.choice(options)] if options else []

    return pick


# --- the tests


def check_dates(arc, _people):
    last = arc["from"]
    by_id = {s["id"]: s for s in arc["scenes"]}
    for s in arc["scenes"]:
        if not arc["from"] <= s["date"] <= arc["to"]:
            yield f"{s['id']}: {s['date']} lies outside the story"
        if s["date"] < last:
            yield f"{s['id']}: comes before the scene ahead of it"
        if s.get("until", s["date"]) < s["date"]:
            yield f"{s['id']}: ends before it begins"
        last = s["date"]
        here, year = number(s["date"]), int(s["date"][:4])
        text = s["what"]
        for words, day in feasts(year).items():
            if words in text and here != day:
                yield f"{s['id']}: '{words}' is another day than {s['date']}"
        if re.search(r"\bOn Sunday\b|\bAfter mass\b", text) and weekday(s["date"]) != 6:
            yield f"{s['id']}: {s['date']} is no Sunday"
        if "After Plough Monday" in text and not after(f"{year}-01-06", 0) < here < number(f"{year}-02-02"):
            yield f"{s['id']}: Plough Monday is not just past"
        for place, days in MARKETS.items():
            if place in s["place"].lower() and weekday(s["date"]) not in days:
                yield f"{s['id']}: no market at {place} on {s['date']}"
    if {"seal", "souls"} <= by_id.keys() and number(by_id["souls"]["date"]) - number(by_id["seal"]["date"]) != 40:
        yield "souls: sanctuary does not last forty days"


# Days of the winter of the long road and what they are called.
COMING = {
    "1369-11-25": r"Saint Katherine", "1369-12-01": r"December", "1369-12-02": r"Advent",
    "1369-12-21": r"Saint Thomas", "1369-12-25": r"Christmas|Yule", "1370-01-01": r"January|new year",
    "1370-01-06": r"Epiphany|Twelfth", "1370-02-01": r"February", "1370-02-02": r"Candlemas",
    "1370-03-01": r"March", "1370-04-01": r"April", "1370-04-14": r"Easter",
}
# What is still to come may be named as such.
LATER = r"(?:until|till|before|by|at|for) (?:the )?$"


def earliest(arc):
    """The first day on which each scene that waits for him can be."""
    first = {s["id"]: number(s["date"]) for s in arc["scenes"]}
    for s in arc["scenes"]:
        waits = s.get("waits")
        if waits:
            day = first.get(waits["after"], 0) + waits["nights"]
            first[s["id"]] = max(day, number(waits["first"]) if "first" in waits else 0)
    return first


def check_waits(arc, _people):
    """From the letter on a scene waits for him. Nobody in it may name a day
    that has not come for somebody who rode there without a rest."""
    scenes, seen, waiting = arc["scenes"], {}, False
    first = earliest(arc)
    for s in scenes:
        waits = s.get("waits")
        if waiting and not waits:
            yield f"{s['id']}: comes on a day and does not wait for him"
        waiting |= s["id"] == "letter"
        if waits:
            if waits["after"] not in seen:
                yield f"{s['id']}: waits for '{waits['after']}', which has not been"
            elif number(s["date"]) < first[s["id"]]:
                yield f"{s['id']}: the tale is there before it can be"
            options = s.get("choice", {}).get("options", ())
            texts = [s["what"], s["play"], *(o[key] for o in options for key in ("text", "then") if key in o)]
            for day, pattern in COMING.items():
                for text in texts if number(day) > first[s["id"]] else ():
                    for hit in re.finditer(pattern, text):
                        if not re.search(LATER, text[: hit.start()], re.IGNORECASE):
                            yield f"{s['id']}: '{hit[0]}' may not have come yet"
        seen[s["id"]] = s


def north(place):
    """How far up the road this is. Whatever is not on it is near the village."""
    return next((far for name, far in NORTH.items() if name in place.lower()), 0)


def check_roads(arc, _people):
    for a, b in zip(arc["scenes"], arc["scenes"][1:]):
        both = set(a["people"]) & set(b["people"])
        far = max((MILES[p] for p in MILES if p in (a["place"] + " " + b["place"]).lower()), default=0)
        far = max(far, abs(north(a["place"]) - north(b["place"])))
        days = number(b["date"]) - number(a["date"])
        # Whoever sets out before light with a light cart gets further in one day.
        reach = max(CART * max(days, 0.5), b.get("by", {}).get("miles", 0))
        if both and a["place"] != b["place"] and far > reach:
            yield f"{b['id']}: {far} miles are too far since {a['id']}"


def check_people(arc, people):
    if not people:
        return
    ends = {}
    for s in arc["scenes"]:
        for who in s["people"]:
            if who not in people:
                yield f"{s['id']}: nobody is called '{who}'"
            elif who in ends and ends[who] < s["date"]:
                yield f"{s['id']}: {who} is dead since {ends[who]}"
        for who in s.get("dies", ()):
            ends[who] = s.get("until", s["date"])
            fate = str(people.get(who, {}).get("fate_1369"))
            if "dies" not in fate:
                yield f"{s['id']}: {who} dies here and lives in the register"
    for who, person in people.items():
        day = re.search(r"\d{4}-\d\d-\d\d", str(person.get("fate_1369")))
        if day and "dies" in str(person["fate_1369"]):
            late = [s["id"] for s in arc["scenes"] if who in s["people"] and s["date"] > day[0]]
            if late:
                yield f"{who} dies on {day[0]} and is in {', '.join(late)}"


def check_text(arc, _people):
    texts = [(s["id"], v) for s in arc["scenes"] for v in (s["what"], s["play"], s.get("otherwise", ""))]
    texts += [
        (s["id"], o[k]) for s in arc["scenes"] if "choice" in s for o in s["choice"]["options"] for k in ("text", "then") if k in o
    ]
    texts += [(s["id"], s["lesson"]["lost"]) for s in arc["scenes"] if "lesson" in s]
    texts += [(s["id"], s["fight"]["lost"]["text"]) for s in arc["scenes"] if s.get("fight", {}).get("lost")]
    texts += [(line["id"], line["text"]) for line in arc["account"]]
    for where, text in texts:
        for why, pattern in WRONG.items():
            for hit in re.finditer(pattern, text, re.IGNORECASE):
                yield f"{where}: '{hit[0]}' is {why}"
    for line in arc["account"]:
        if re.match(r"(He|She|They|It|His|Her|Their)\b", line["text"]):
            yield f"account: '{line['id']}' does not say who"
        if line["at"] not in ("table", "walk", "later", "north") or ("promise" in line) != (line["at"] == "table"):
            yield f"account: '{line['id']}' is heard in the wrong place"
    for s in arc["scenes"]:
        for who in s["people"]:
            if any(name.lower() in who for name in REAL):
                yield f"{s['id']}: {who} is a real person and acts"
        if s["basis"] not in ("E", "R", "C"):
            yield f"{s['id']}: no label for its basis"
        if s["basis"] == "E" and "source" not in s:
            yield f"{s['id']}: evidence without a source"


def check_walks(arc, _people, walks=WALKS):
    seen, picked, spread = Counter(), Counter(), Counter()
    ends = {"fires": Counter(), "beside": Counter(), "sown": Counter()}
    kept_most = 0
    for seed in range(walks):
        end = walk(arc, chance(seed))
        yield from (f"walk {seed}, {fault}" for fault in end["faults"])
        for line in end["lines"]:
            seen[line["id"]] += 1
        for scene, options in end["past"]:
            for option in options:
                picked[scene, option] += 1
        found = answers(arc, end["flags"])
        for promise in arc["promises"]:
            made = end["flags"].get(promise) == "made"
            if made and len(found.get(promise, ())) != 1:
                yield f"walk {seed}, {promise}: {len(found.get(promise, ()))} answers to one promise"
            if not made and promise in found:
                yield f"walk {seed}, {promise}: an answer without a promise"
        kept_most = max(kept_most, sum(v[0] for v in found.values()))
        spread[len(end["lines"])] += 1
        for name, count in figures(arc, end["lines"]).items():
            ends[name][count] += 1
    for line in arc["account"]:
        if not seen[line["id"]]:
            yield f"account: nobody ever hears '{line['id']}'"
    for s in arc["scenes"]:
        for o in s.get("choice", {}).get("options", ()):
            if not picked[s["id"], o["id"]]:
                yield f"{s['id']}: nobody can choose '{o['id']}'"
    for name, counts in ends.items():
        if max(counts) - min(counts) < 3:
            yield f"figures: the {name} come out nearly the same whatever he does"
    if max(ends["fires"]) > arc["village"]["houses"]:
        yield "figures: more fires than houses"
    if max(ends["sown"]) < 0.9 * arc["village"]["oxgangs_held"]:
        yield "figures: no choice gets the seed into the ground"
    arc["_kept_most"], arc["_lines"], arc["_ends"] = kept_most, (min(spread), max(spread)), ends
    if kept_most == len(arc["promises"]):
        yield "promises: he can keep them all, so none of them costs him anything"


def effects(arc, flag, value):
    """The lines and turns that only this choice brings about."""
    found = set()
    for line in arc["account"]:
        for term in line["if"]:
            name, sign, want = re.match(r"(\w+)(!=|>=|<|=)(.+)", term).groups()
            if name == flag and (value in want.split("|")) == (sign == "="):
                found.add(line["id"])
    for s in arc["scenes"]:
        parts = [s.get("if")] + [o.get("needs") for o in s.get("choice", {}).get("options", ())]
        for terms in parts:
            for term in terms or ():
                if term.startswith((flag + "=", flag + "!=")) and value in term:
                    found.add("scene " + s["id"])
    return found


def comes_of(arc, sets):
    """The lines and turns that are open to whoever has chosen all of this."""

    def open_to(terms):
        own = [term for term in terms or () if re.match(r"\w+", term)[0] in sets]
        return bool(own) and meets(own, sets)

    found = {line["id"] for line in arc["account"] if open_to(line["if"])}
    for s in arc["scenes"]:
        parts = [s.get("if")] + [o.get("needs") for o in s.get("choice", {}).get("options", ())]
        found |= {"scene " + s["id"] for terms in parts if open_to(terms)}
    return found


def check_choices(arc, _people):
    for s in arc["scenes"]:
        missed = s.get("missed")
        if missed and not comes_of(arc, missed["sets"]):
            yield f"{s['id']}: to stay away changes nothing"
        for choice in decisions(s):
            yield from check_choice(arc, s, choice)


def check_choice(arc, s, choice):
    what = {}
    for o in choice["options"]:
        if not o.get("sets"):
            yield f"{s['id']}: '{o['id']}' is forgotten at once"
        if o.get("sets"):
            what[o["id"]] = comes_of(arc, o["sets"])
    for one, all_of_it in what.items():
        if not all_of_it:
            yield f"{s['id']}: '{one}' changes nothing"
    if not choice.get("many"):
        needs = {o["id"]: set(o.get("needs", ())) for o in choice["options"]}
        # Options that he never has at the same time may lead to one end.
        apart = lambda a, b: any(t.replace("!=", "=") in needs[b] for t in needs[a] if "!=" in t)
        pairs = [(a, b) for a in what for b in what if a < b and what[a] == what[b]]
        pairs = [(a, b) for a, b in pairs if not apart(a, b) and not apart(b, a)]
        for a, b in pairs:
            yield f"{s['id']}: '{a}' and '{b}' come to the same"


def check_signs(arc, _people):
    """Every secret can be suspected before anybody tells it."""
    scenes = {s["id"]: s for s in arc["scenes"]}
    order = {name: i for i, name in enumerate(scenes)}

    def hears(scene):
        news = [*scene.get("finds", ()), *scene.get("tells", ())]
        for option in scene.get("choice", {}).get("options", ()):
            news += option.get("tells", ())
        return {n[0] for n in news if n[-1] == "william"}

    for name, fact in arc["facts"].items():
        if "william" in fact["known"]:
            continue
        told = [order[s["id"]] for s in arc["scenes"] if name in hears(s)]
        if not told:
            yield f"{name}: he never learns it"
            continue
        for where, words in fact.get("signs", ()):
            if words not in json.dumps(scenes[where], ensure_ascii=False):
                yield f"{name}: '{words}' does not stand in {where}"
        if not any(order[where] < min(told) for where, _ in fact.get("signs", ())):
            yield f"{name}: comes without a sign"


def check_causes(arc, _people):
    """No scene comes out of nowhere, and none could be left out."""
    before, used = [], set()
    for s in arc["scenes"]:
        why = s.get("because", ())
        for cause in why:
            if cause not in before and cause not in arc["outside"]:
                yield f"{s['id']}: '{cause}' does not come before it"
        if before and not set(why) & set(before):
            yield f"{s['id']}: comes out of nowhere"
        used.update(why)
        before.append(s["id"])
    for name in before[:-1]:
        if name not in used:
            yield f"{name}: could be left out, nothing follows from it"


def check_shape(arc, _people):
    fights = [s for s in arc["scenes"] if "fight" in s]
    for s in fights:
        if not s["fight"].get("avoid"):
            yield f"{s['id']}: no way round this fight"
        if not s["fight"].get("lost"):
            yield f"{s['id']}: nobody knows how it goes on after a defeat"
            continue
        for flag, value in s["fight"]["lost"]["sets"].items():
            if not effects(arc, flag, value):
                yield f"{s['id']}: a defeat changes nothing"
        if s["fight"]["with"].startswith("robbers") and s["part"] == 1:
            yield f"{s['id']}: the story opens with a raid"
    parts = {s["part"] for s in arc["scenes"]}
    for part in parts:
        if not any(s["part"] == part and "choice" in s for s in arc["scenes"]):
            yield f"part {part}: he decides nothing"
    home, year, last = (next(s for s in arc["scenes"] if s["id"] == name) for name in ("home", "green", "again"))
    if "looks past him" not in home["what"] or "looking past him" not in year["what"]:
        yield "the end of the year does not answer his coming home"
    asks = "Adam seeing to the horse"
    if last is not arc["scenes"][-1] or asks not in home["what"].replace("asks whether Adam is", "Adam") or asks not in last["what"]:
        yield "the last scene does not answer his coming home"
    count = Counter(w for s in arc["scenes"] for w in s["people"])
    for promise in arc["promises"].values():
        if count[promise["asks"]] < 2:
            yield f"{promise['asks']} asks for something and is not seen again"


def talks():
    """The talks that can be played, by their names."""
    all_of_them = sorted((DATA / "talks").glob("*.json"))
    return {path.stem: json.loads(path.read_text(encoding="utf-8")) for path in all_of_them}


def check_talks(arc, people):
    """A talk says what the story says: the same people, days and choices."""
    scenes = {s["id"]: s for s in arc["scenes"] + arc.get("_own", [])}
    names = set()
    for name, talk in arc.get("_talks", {}).items():
        scene = scenes.get(talk["arc"])
        if talk["id"] != name or not scene:
            yield f"{name}: belongs to no scene"
            continue
        names.add(name)
        there = {talk.get("by", "william"), talk["with"], *talk.get("others", ())}
        for who in there - set(scene["people"]):
            yield f"{name}: {who} is not in the scene {scene['id']}"
        first, last = talk.get("days", (scene["date"], scene["date"]))
        until = scene.get("until", scene["date"])
        if "waits" in scene:
            if "days" in talk and (last or first != scene["waits"].get("first")):
                yield f"{name}: {scene['id']} waits for him, and the talk does not"
            if "days" not in talk and "place" not in talk:
                yield f"{name}: does not say where it waits for him"
        elif not last or not scene["date"] <= first <= until or last < first or number(last) - number(until) > 7:
            yield f"{name}: {first} to {last} are not the days of {scene['id']}"
        before = names | set(arc["_talks"]) | {a["id"] for s in arc.get("_scenes", {}).values() for a in s["acts"]}
        before |= {c["fight"]["id"] for t in arc["_talks"].values() for c in play.choices(t) if "fight" in c}
        if talk.get("after") and talk["after"] not in before:
            yield f"{name}: comes after a talk that nobody has"
        if talk.get("kind") not in ("story", "favour"):
            yield f"{name}: the compass does not know what it is"
        by = talk.get("known", {}).get("by")
        if by and (by not in arc["_talks"] or arc["_talks"][by].get("by") != talk.get("by")):
            yield f"{name}: he cannot have heard of it in {by}"
        options = {o["id"]: o for c in decisions(scene) for o in c["options"]}
        ours = {f for s in arc["scenes"] for c in decisions(s) for o in c["options"] for f in o.get("sets", ())}
        own = {(f, v) for o in options.values() for f, v in o.get("sets", {}).items()}
        said, asked = set(), False
        for part in talk["parts"].values():
            for turn in part:
                if "say" in turn and turn["who"] not in there:
                    yield f"{name}: {turn['who']} is not there"
                texts = [turn["say"]] if "say" in turn else [c["say"] for c in turn.get("ask", ())]
                for text in texts:
                    for why, pattern in WRONG.items():
                        for hit in re.finditer(pattern, text, re.IGNORECASE):
                            yield f"{name}: '{hit[0]}' is {why}"
                for choice in turn.get("ask", ()):
                    sets = set(choice.get("sets", {}).items())
                    asked |= bool({f for f, _ in sets} & {f for f, _ in own})
                    said |= sets
                    for flag, value in sets - own:
                        # What only these scenes know is looked at in play.py.
                        if arc.get("_scenes") and (flag not in ours or flag in arc["promises"] and value == "refused"):
                            continue
                        yield f"{name}: the story knows no {flag}={value}"
                    for option in options.values():
                        if sets and sets == set(option["sets"].items()) and choice.get("pence", 0) != option.get("pence", 0):
                            yield f"{name}: '{option['id']}' costs something else in the story"
        # Several talks may share the decision of one scene.
        said |= {(f, v) for t in arc["_talks"].values() if t["arc"] == talk["arc"] for c in play.choices(t) for f, v in c.get("sets", {}).items()}
        said |= {(f, v) for s in arc.get("_scenes", {}).values() if s["arc"] == talk["arc"] for it in (s.get("missed", {}), *s["acts"]) for f, v in it.get("sets", {}).items()}
        if asked and own - said:
            yield f"{name}: nobody can choose {', '.join(sorted('='.join(it) for it in own - said))}"


def check_scenes(arc, people):
    """The scenes that stand in files, played from beginning to end."""
    walks = 60 if arc.get("_quick") else play.WALKS
    yield from play.faults(arc, people, arc.get("_talks", {}), arc.get("_scenes", {}), walks)


TESTS = [
    check_talks,
    check_scenes,
    check_dates,
    check_waits,
    check_roads,
    check_people,
    check_text,
    check_walks,
    check_choices,
    check_signs,
    check_causes,
    check_shape,
]


def run(arc, people, quiet=False, walks=WALKS):
    faults = []
    for test in TESTS:
        args = (arc, people, walks) if test is check_walks else (arc, people)
        found = list(dict.fromkeys(re.sub(r"^walk \d+, ", "", f) for f in test(*args)))
        faults += found
        if not quiet:
            print(f"{test.__name__[6:]:8s} {'ok' if not found else str(len(found)) + ' faults'}")
            for fault in found[:12]:
                print("         " + fault)
    return faults


def spoil(arc, people):
    """One broken copy for each fault that has to be found."""

    def scene(a, name):
        return next(s for s in a["scenes"] if s["id"] == name)

    def edit(words, change):
        a, p = copy.deepcopy(arc), copy.deepcopy(people)
        change(a, p)
        return words, a, p

    yield edit("the story knows no", lambda a, p: a["_talks"]["home-table"]["parts"]["start"][-1]["ask"][0].update(sets={"home": "sea"}))
    yield edit("the compass does not know", lambda a, p: a["_talks"]["quills"].pop("kind"))
    yield edit("cannot have heard of it", lambda a, p: a["_talks"]["quills"]["known"].update(by="terms"))
    yield edit("nobody can choose", lambda a, p: a["_talks"]["home-table"]["parts"]["start"][-1]["ask"].pop())
    yield edit("is not in the scene", lambda a, p: a["_talks"]["home-richard"].update({"with": "nicholas"}))
    yield edit("are not the days", lambda a, p: a["_talks"]["home-margaret"].update(days=["1368-10-04", "1368-10-09"]))
    yield edit("the talk does not", lambda a, p: a["_talks"]["carrier"].update(days=["1369-11-15", "1369-11-20"]))
    yield edit("where it waits", lambda a, p: a["_talks"]["on-the-seat"].pop("place"))
    yield edit("does not wait for him", lambda a, p: scene(a, "gate").pop("waits"))
    yield edit("which has not been", lambda a, p: scene(a, "roll")["waits"].update(after="count"))
    yield edit("before it can be", lambda a, p: scene(a, "water")["waits"].update(nights=40))
    yield edit("may not have come yet", lambda a, p: scene(a, "gate").update(what="Duncan asks what an Englishman sells in December."))
    yield edit("another day", lambda a, p: scene(a, "chosen").update(date="1368-09-28"))
    yield edit("no Sunday", lambda a, p: scene(a, "seal").update(date="1369-09-24"))
    yield edit("no market", lambda a, p: scene(a, "market").update(date="1368-09-15"))
    yield edit("comes before", lambda a, p: scene(a, "fog").update(date="1368-10-01"))
    yield edit("too far", lambda a, p: (scene(a, "market").update(place="beverley"), scene(a, "asking").update(date="1368-09-17")))
    yield edit("is dead since", lambda a, p: scene(a, "account")["people"].append("thomas"))
    yield edit("nobody is called", lambda a, p: scene(a, "fog")["people"].append("ralph"))
    yield edit("cannot know", lambda a, p: scene(a, "chosen").update(tells=[["pardon", "walter", "richard"]]))
    yield edit("is not there", lambda a, p: scene(a, "green").update(tells=[["pardon", "stephen", "cecily"]]))
    yield edit("another time", lambda a, p: scene(a, "smoke").update(what="He counts for ten minutes."))
    yield edit("rules out", lambda a, p: scene(a, "smoke").update(what="It is not smoke, but a testament to loss."))
    yield edit("changes nothing", lambda a, p: scene(a, "watch")["choice"]["options"][0].update(sets={"watch": "sang"}))
    yield edit("come to the same", lambda a, p: scene(a, "gap")["choice"]["options"][0].update(sets={"gap": "walter"}))
    yield edit("0 answers", lambda a, p: a["account"].remove(next(v for v in a["account"] if v["id"] == "p5-broken")))
    yield edit("nobody ever hears", lambda a, p: a["account"].append({"id": "ghost", "at": "walk", "if": ["gap=never"], "text": "Nothing."}))
    yield edit("keep them all", lambda a, p: [v.update(kept=True) for v in a["account"] if "promise" in v])
    yield edit("no way round", lambda a, p: scene(a, "fog")["fight"].update(avoid=""))
    yield edit("without a sign", lambda a, p: a["facts"]["belt"].update(signs=[["souls", "a belt"]]))
    yield edit("does not stand in", lambda a, p: scene(a, "price").update(what="Stephen walks round the village."))
    yield edit("out of nowhere", lambda a, p: scene(a, "fog").update(because=["war"]))
    yield edit("could be left out", lambda a, p: scene(a, "key")["because"].remove("call"))
    yield edit("nearly the same", lambda a, p: [v.get("counts", {}).pop("smoke", 0) for v in a["account"]])
    yield edit("into the ground", lambda a, p: a["village"].update(hands=12))
    yield edit("end of the year does not answer", lambda a, p: scene(a, "green").update(what="He goes to bed."))
    yield edit("last scene does not answer", lambda a, p: scene(a, "again").update(what="He goes to bed."))
    yield edit("too far", lambda a, p: scene(a, "gate").update(date="1369-12-10"))
    yield edit("after a defeat", lambda a, p: scene(a, "seal")["fight"].pop("lost"))
    yield edit("a defeat changes nothing", lambda a, p: scene(a, "market")["fight"]["lost"].update(sets={"nose": "red"}))
    stage = lambda a, name: a["_scenes"][name]
    yield edit("nobody ever has 'market-shoes'", lambda a, p: stage(a, "market")["over"].append("market-shoes"))
    yield edit("nobody reads 'colour'", lambda a, p: stage(a, "market")["props"][0].update(colour="red"))
    yield edit("there is no thing 'gold'", lambda a, p: stage(a, "market")["missed"].update(gives={"gold": 1}))
    yield edit("there is no object 'throne'", lambda a, p: stage(a, "market")["props"][0].update(object="throne"))
    yield edit("nobody ever decides 'weather'", lambda a, p: stage(a, "market")["news"][0].update({"if": ["weather=wet"]}))
    yield edit("nobody ever has market=sung", lambda a, p: stage(a, "market")["news"][0].update({"if": ["market=sung"]}))
    yield edit("nobody ever asks for hat=lost", lambda a, p: stage(a, "threshing")["acts"][0].update(sets={"hat": "lost"}))
    yield edit("stands in two places", lambda a, p: stage(a, "market")["stands"][0]["who"].update(stephen=[[0, 0], [1, 1]]) or stage(a, "market")["stands"][0].update(hours=[6, 12]))
    yield edit("may have nothing to answer", lambda a, p: a["_talks"]["thresh"]["parts"]["start"][-1].update(ask=[{"say": "Pay.", "pence": -900, "then": "pay"}]))
    yield edit("neither ends nor is missed", lambda a, p: stage(a, "threshing").pop("missed"))
    yield edit("a line is longer", lambda a, p: stage(a, "work")["news"][0].update(say="x" * 151))
    yield edit("does not say who", lambda a, p: a["account"][-1].update(text="He still has it."))
    yield edit("in the wrong place", lambda a, p: a["account"][0].update(at="later"))


def register():
    path = DATA / "residents.json"
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    folk = {p["id"]: p for p in data["people"] + data.get("outsiders", [])}
    # People of York with whom the story deals. They live in no house of the village.
    for name in ("york-people.json", "outsiders.json"):
        book = json.loads((DATA.parent / "life" / name).read_text(encoding="utf-8"))
        folk = {p["id"]: p for p in book["outsiders"]} | folk
    return folk


def main():
    arc = json.loads((DATA / "arc.json").read_text(encoding="utf-8"))
    arc["_talks"], arc["_scenes"] = talks(), play.scenes()
    book = json.loads((DATA / "beginnings.json").read_text(encoding="utf-8"))
    arc["_own"] = [s for start in book["beginnings"] for s in start["scenes"]]
    people = register()
    if "--mutate" in sys.argv:
        missed = 0
        # What these few players never come to is no fault.
        arc["_quick"] = True
        for words, broken, folk in spoil(arc, people):
            hit = any(words in fault for fault in run(broken, folk, True, 600))
            missed += not hit
            print(f"{'caught' if hit else 'MISSED'}  {words}")
        return 1 if missed else 0
    faults = run(arc, people)
    scenes = arc["scenes"]
    choices = [c for s in scenes for c in decisions(s)]
    ways = 1
    for c in choices:
        ways *= 2 ** len(c["options"]) if c.get("many") else len(c["options"])
    fights = [s for s in scenes if "fight" in s]
    opens = sum(any("scene" in e for o in s["choice"]["options"] for f, v in o.get("sets", {}).items() for e in effects(arc, f, v)) for s in scenes if "choice" in s)
    gaps = [number(b["date"]) - number(a["date"]) for a, b in zip(scenes, scenes[1:])]
    print(
        f"\n{len(scenes)} scenes over {number(arc['to']) - number(arc['from'])} days, {len(choices)} choices, "
        f"{len(fights)} fights, longest pause {max(gaps[1:])} days after his return"
    )
    print(f"{opens} of the choices open or close something in a later scene")
    print(f"{ways:.1e} ways through it, {WALKS} of them walked")
    secrets = sum("william" not in f["known"] for f in arc["facts"].values())
    print(f"{secrets} secrets, each with a sign before it comes out")
    print(f"at most {arc['_kept_most']} of {len(arc['promises'])} promises can be kept")
    print(f"{arc['_lines'][0]} to {arc['_lines'][1]} outcomes in one play, out of {len(arc['account'])}")
    words = {"fires": "fires in the last scene", "beside": "people beside him at the barn", "sown": "oxgangs sown of 35"}
    for name, counts in arc["_ends"].items():
        row = sorted(counts.elements())
        print(f"{row[0]} to {row[-1]} {words[name]}, half of the walks have {row[len(row) // 2]} or more")
    return 1 if faults else 0


if __name__ == "__main__":
    raise SystemExit(main())
