"""Plays the scenes that stand in files, day by day, as many players would.

    python tools/story/play.py            how often each talk, act and line comes

assets/story/scenes says when a scene is, who stands where, what he can do there
and what people say of it, and assets/story/talks what is said. check.py asks this
file for everything in them that cannot be: a name that nobody has, a choice that
nobody reads, somebody in two places at one hour, a question without an answer that
he could give, a scene that never ends, a line that nobody ever hears.
"""

import json
import random
import re
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STORY, LIFE = ROOT / "assets/story", ROOT / "assets/life"
WALKS = 900
#: What the program itself sets, and to what.
PROGRAM = {"debt": {"paid"}, "sword": {"kept", "sold"}}
BOUT = ("won", "lost", "left")
WITH = ("fists", "swords", "wood")
#: Things and objects that are made together with the scenes.
THINGS = {"tally", "tally-bundle", "wool", "purse", "water-bottle"}
OBJECTS = set(
    "bowl bowl-spoon tally tally-hung tally-hung-2 tally-hung-3 tally-hung-4 tally-bundle sheet sheet-roll list seal-king "
    "seal-church fleece wool-sack sack sack-2 sack-3 sack-4 folding-stool court-table purse water-bottle shoe practice-blade "
    "pail flail sheaf rake".split()
)
SCENE = set("id arc basis by name when until where after before if over missed opens stands acts props news".split())
KEYS = {
    "opens": set("what days hours after before if".split()),
    "stands": set("place days hours after before if sits who".split()),
    "acts": set("id place at high reach line name says sets gives pence passes wakes to begins after before if days hours".split()),
    "props": set("object place at turn after before if days hours".split()),
    "news": set("id who after before if days hours ask say".split()),
}
#: How long a line may be that he reads at the foot of a picture.
LONGEST, NAME = 150, 28
TERM = re.compile(r"([\w-]+)(!=|>=|<|=)(.+)")


@lru_cache(None)
def number(iso):
    y, m, d = (int(v) for v in iso.split("-"))
    a = (14 - m) // 12
    y, m = y + 4800 - a, m + 12 * a - 3
    return d + (153 * m + 2) // 5 + 365 * y + y // 4 - 32083


def scenes():
    paths = sorted((STORY / "scenes").glob("*.json"))
    return {path.stem: json.loads(path.read_text(encoding="utf-8")) for path in paths}


def names(folder, key):
    found = set()
    for path in folder:
        book = json.loads(path.read_text(encoding="utf-8"))
        for one in book if isinstance(book, list) else book.get("things", ()):
            found.add(one.get(key))
    return found


@lru_cache(None)
def parts(term):
    return TERM.match(term).groups()


def meets(terms, flags):
    for term in terms or ():
        flag, sign, want = parts(term)
        have = flags.get(flag)
        if sign in (">=", "<"):
            if have is None or (int(have) >= int(want)) != (sign == ">="):
                return False
        elif (have is not None and have in want.split("|")) != (sign == "="):
            return False
    return True


def listed(it):
    return [it] if isinstance(it, str) else list(it or ())


def holds(it, state, hour=None):
    """Whether the condition of a talk, an act, a prop or a line holds now."""
    days, hours = it.get("days"), it.get("hours")
    if days and not number(days[0]) <= state["day"] <= number(days[1] or "1370-12-31"):
        return False
    if hours and hour is not None and not hours[0] <= hour < hours[1]:
        return False
    return (
        all(name in state["had"] for name in listed(it.get("after")))
        and not any(name in state["had"] for name in listed(it.get("before")))
        and meets(it.get("if"), state["flags"])
    )


def choices(talk):
    for part in talk["parts"].values():
        for turn in part:
            yield from turn.get("ask", ())


class Play:
    """The scenes and talks of one arc of days, and who plays them."""

    def __init__(self, arc, talks, files):
        self.files = files
        arcs = {s["id"] for s in arc["scenes"] if s["part"] == 1}
        self.talks = {n: t for n, t in talks.items() if t["arc"] in arcs and t.get("by", "william") == "william"}
        self.acts = {act["id"]: act for f in files.values() for act in f["acts"]}
        self.fights = {c["fight"]["id"]: c["fight"] for t in self.talks.values() for c in choices(t) if "fight" in c}
        self.seen, self.faults = Counter(), Counter()

    def town(self, talk, day):
        """Where the one with whom he speaks is on that day."""
        for f in self.files.values():
            for stand in f["stands"]:
                if talk["with"] in stand["who"] and number(stand["days"][0]) <= day <= number(stand["days"][1]):
                    if stand["place"] != "wharram" and (talk["arc"] == f["arc"] and talk["id"] not in HOME):
                        return stand["place"]
        return "wharram"

    def speak(self, talk, state, dice):
        """One way through a talk. Gives back whether he has had it to its end."""
        part, turns, k = "start", talk["parts"]["start"], 0
        self.seen[f"talk {talk['id']} start"] += 1
        said = 0
        while k < len(turns):
            turn, k = turns[k], k + 1
            if not meets(turn.get("if"), state["flags"]):
                continue
            to = None
            if "say" in turn:
                said += 1
                self.seen[f"line {talk['id']} {part} {k}"] += 1
            elif "go" in turn:
                to = turn["go"]
            elif "ask" in turn:
                if said > 16:
                    self.faults[f"{talk['id']}: {said} lines before he can choose something"] += 1
                said = 0
                able = [n for n, c in enumerate(turn["ask"]) if self.can(c, state)]
                if not able:
                    self.faults[f"{talk['id']}: in '{part}' he may have nothing to answer"] += 1
                    return True
                if all(turn["ask"][n].get("pence", 0) < 0 for n in able) and len(able) == len(turn["ask"]):
                    self.faults[f"{talk['id']}: in '{part}' every answer costs money"] += 1
                n = dice.choice(able)
                choice = turn["ask"][n]
                self.seen[f"choice {talk['id']} {part} {k}.{n + 1}"] += 1
                self.does(choice, state)
                if "fight" in choice:
                    state["fight"] = choice["fight"]
                if choice.get("leaves"):
                    return False
                if "then" not in choice:
                    return True
                to = choice["then"]
            if to is not None:
                if to not in talk["parts"]:
                    self.faults[f"{talk['id']}: there is no part '{to}'"] += 1
                    return True
                part, turns, k = to, talk["parts"][to], 0
                self.seen[f"talk {talk['id']} {part}"] += 1
        return True

    @staticmethod
    def can(it, state):
        enough = state["purse"] + min(it.get("pence", 0), 0) >= 0
        return enough and meets(it.get("if"), state["flags"]) and all(state["bag"][t] + min(n, 0) >= 0 for t, n in it.get("gives", {}).items())

    @staticmethod
    def does(it, state):
        for flag, value in it.get("sets", {}).items():
            if re.match(r"[+-]\d", value):
                value = str(int(state["flags"].get(flag, 0)) + int(value))
            state["flags"][flag] = value
        state["purse"] += it.get("pence", 0)
        for thing, n in it.get("gives", {}).items():
            state["bag"][thing] += n

    def bout(self, state, dice):
        fight = state.pop("fight", None)
        if fight:
            state["flags"][fight["id"]] = dice.choice(BOUT)
            state["had"].add(fight["id"])

    def walk(self, seed):
        dice = random.Random(seed)
        keen, poor = dice.choice((1.0, 0.9, 0.6, 0.3)), dice.random() < 0.3
        state = {"day": 0, "had": set(), "flags": {"sword": dice.choice(("kept", "sold"))}, "purse": 0, "bag": Counter()}
        first = min(number(t["days"][0]) for t in self.talks.values() if "days" in t)
        spans = [(number(a), number(b)) for a, b in DAYS]
        for a, b in spans:
            for day in range(a, b + 1):
                if day < first:
                    continue
                state["day"] = day
                if day == number("1368-09-04"):
                    state["purse"] = 9
                    state["bag"].clear()
                if day == number("1368-09-26") and dice.random() < 0.1:
                    state["flags"]["debt"] = "paid"
                self.one_day(state, dice, keen)
                state["purse"] += 0 if poor else dice.choice((0, 2, 2, 4))
                for own, f in self.files.items():
                    last = f.get("until", f.get("when", [None])[0])
                    if last and number(last) == day and not set(f["over"]) & state["had"]:
                        if meets(f.get("if"), state["flags"]) and "missed" in f:
                            self.seen[f"missed {own}"] += 1
                            state["had"].add(f"missed {own}")
                            self.does({k: v for k, v in f["missed"].items() if k != "gives"}, state)
        for own, f in self.files.items():
            if f["over"] and set(f["over"]) & state["had"]:
                self.seen[f"over {own}"] += 1
            elif f["over"] and f"missed {own}" not in state["had"] and meets(f.get("if"), state["flags"]):
                self.faults[f"scene {own}: neither ends nor is missed on some way"] += 1
        return state

    def one_day(self, state, dice, keen):
        away = dice.random() < 0.8 and any(self.town(t, state["day"]) != "wharram" and holds(t, state) for t in self.talks.values())
        day_in_spain = state["day"] <= number(DAYS[0][1])
        tried = set()
        for hour in [h / 2 for h in range(10, 46)]:
            here = "camp" if day_in_spain else "york" if away and 9 <= hour < 15 else "wharram"
            for own, act in self.acts.items():
                if own not in state["had"] and own not in tried and act["place"] == here and holds(act, state, hour) and self.can(act, state):
                    if dice.random() > keen:
                        tried.add(own)
                        continue
                    self.does(act, state)
                    state["had"].add(own)
                    self.seen[f"act {own}"] += 1
            due = [t for n, t in self.talks.items() if n not in state["had"] and n not in tried and holds(t, state, hour)]
            due = [t for t in due if (t.get("place") or self.town(t, state["day"])) == here]
            for talk in due:
                if not holds(talk, state, hour) or talk["id"] in state["had"]:
                    continue
                if dice.random() > keen:
                    tried.add(talk["id"])
                    continue
                if self.speak(talk, state, dice):
                    state["had"].add(talk["id"])
                    self.seen[f"had {talk['id']}"] += 1
                    self.bout(state, dice)
                else:
                    tried.add(talk["id"])
        for f in self.files.values():
            for prop in f["props"]:
                if holds(prop, state):
                    self.seen[f"prop {f['id']} {f['props'].index(prop)}"] += 1
        for who in self.people:
            lines = [n for f in self.files.values() for n in f["news"] if who in n["who"] or not n["who"]]
            lines.sort(key=lambda n: not n["who"])
            first = next((n for n in lines if "ask" not in n and f"news {n['id']}" not in state["had"] and holds(n, state)), None)
            asked = [n for n in lines if "ask" in n and f"news {n['id']}" not in state["had"] and holds(n, state)][:3]
            for one in [first, *asked]:
                if one and dice.random() < 0.4:
                    state["had"].add(f"news {one['id']}")
                    self.seen[f"news {one['id']}"] += 1


#: The days that are played: two in Spain, and from his return to Martinmas.
DAYS = (("1367-07-29", "1367-07-30"), ("1368-09-04", "1368-10-12"))
#: Talks of a scene in a town that are had at home.
HOME = {"market-home"}


def names_fit(arc, people, talks, files):
    """Everything in the files that names something else."""
    arcs = {s["id"]: s for s in arc["scenes"]}
    acts = [(f, act) for f in files.values() for act in f.get("acts", ())]
    fights = {c["fight"]["id"] for t in talks.values() for c in choices(t) if "fight" in c}
    all_names = [*talks, *(a["id"] for _, a in acts), *fights]
    for name, n in Counter(all_names).items():
        if n > 1:
            yield f"{name}: two talks or acts have this name"
    known = set(all_names)
    things = names((LIFE / "things").glob("*.json"), "id") | THINGS
    objects = names([LIFE / "objects.json"], "name") | OBJECTS

    def condition(where, it):
        for name in [*listed(it.get("after")), *listed(it.get("before"))]:
            if name not in known:
                yield f"{where}: nobody ever has '{name}'"
        for term in it.get("if", ()):
            if not TERM.match(term):
                yield f"{where}: '{term}' is no condition"
        if "days" in it and it["days"][1] and it["days"][1] < it["days"][0]:
            yield f"{where}: ends before it begins"

    def does(where, it):
        for thing in it.get("gives", ()):
            if thing not in things:
                yield f"{where}: there is no thing '{thing}'"

    def lives(where, who, it):
        if who not in people:
            yield f"{where}: nobody is called '{who}'"

    for own, f in files.items():
        where = f"scene {own}"
        for key in set(f) - SCENE:
            yield f"{where}: nobody reads '{key}'"
        if f["id"] != own or f["arc"] not in arcs or f["basis"] not in ("E", "R", "C"):
            yield f"{where}: belongs to nothing"
            continue
        yield from condition(where, f)
        if len(f["name"]) > NAME:
            yield f"{where}: its name is longer than {NAME} letters"
        for name in f["over"]:
            if name not in known:
                yield f"{where}: nobody ever has '{name}'"
        if "when" in f and not arcs[f["arc"]]["date"] <= f["when"][0] <= arcs[f["arc"]].get("until", arcs[f["arc"]]["date"]):
            yield f"{where}: {f['when'][0]} is no day of {f['arc']}"
        if "missed" in f:
            yield from does(where, f["missed"])
            if len(f["missed"].get("says", "")) > LONGEST:
                yield f"{where}: what he reads is longer than {LONGEST} letters"
        if f["over"] and "missed" not in f:
            yield f"{where}: nobody knows what happens without him"
        for list_, keys in KEYS.items():
            for it in f.get(list_, ()):
                name = f"{where}, {list_[:-1]} {it.get('id', '')}"
                for key in set(it) - keys:
                    yield f"{name}: nobody reads '{key}'"
                yield from condition(name, it)
                yield from does(name, it)
                who = it.get("who", ())
                for one in who:
                    yield from lives(name, one, it)
                for text in (it.get(k, "") for k in ("say", "says", "ask")):
                    if len(text) > LONGEST or not text.isascii():
                        yield f"{name}: a line is longer than {LONGEST} letters or not plain: {text[:40]}"
        for prop in f["props"]:
            if prop["object"] not in objects:
                yield f"{where}: there is no object '{prop['object']}'"
    for own, talk in talks.items():
        for c in choices(talk):
            yield from does(own, c)
            fight = c.get("fight")
            if fight and (fight["with"] not in WITH or fight["who"] not in people):
                yield f"{own}: nobody can fight like that"
        if talk["arc"] in {f["arc"] for f in files.values()}:
            for part in talk["parts"].values():
                for turn in part:
                    for text in [turn.get("say", ""), *(c["say"] for c in turn.get("ask", ()))]:
                        if len(text) > LONGEST or not text.isascii():
                            yield f"{own}: a line is longer than {LONGEST} letters or not plain: {text[:40]}"


def flags_fit(arc, talks, files):
    """What is asked for can be decided, and what is decided is asked for."""
    first = {s["id"] for s in arc["scenes"] if s["part"] == 1}
    talks = {own: talk for own, talk in talks.items() if talk["arc"] in first}
    told = {(f, v) for s in arc["scenes"] for c in [s.get("choice"), *s.get("choices", ())] if c for o in c["options"] for f, v in o.get("sets", {}).items()}
    sets, wants = {}, []

    def put(it, where):
        for flag, value in it.get("sets", {}).items():
            sets.setdefault(flag, {}).setdefault(value, where)

    def ask(it, where):
        for term in listed(it.get("if")):
            if m := TERM.match(term):
                wants.append((where, *m.groups()))

    for own, talk in talks.items():
        ask(talk, own)
        for part in talk["parts"].values():
            for turn in part:
                ask(turn, own)
                for c in turn.get("ask", ()):
                    ask(c, own)
                    put(c, own)
                    if "fight" in c:
                        for how in BOUT:
                            sets.setdefault(c["fight"]["id"], {}).setdefault(how, "program")
    for own, f in files.items():
        ask(f, own)
        put(f.get("missed", {}), own)
        for list_ in KEYS:
            for it in f.get(list_, ()):
                ask(it, own)
                if list_ == "acts":
                    put(it, own)
    for flag, values in PROGRAM.items():
        for value in values:
            sets.setdefault(flag, {}).setdefault(value, "program")
    for where, flag, sign, want in wants:
        have = sets.get(flag)
        if not have:
            yield f"{where}: nobody ever decides '{flag}'"
        elif sign in ("=", "!="):
            for value in want.split("|"):
                if value not in have:
                    yield f"{where}: nobody ever has {flag}={value}"
    asked = {flag for _, flag, *_ in wants}
    for flag, values in sets.items():
        if flag in asked:
            continue
        for value, where in values.items():
            if where != "program" and (flag, value) not in told and not any(f"{flag}=" in t or f"{flag}!" in t for line in arc["account"] for t in line["if"]):
                yield f"{where}: nobody ever asks for {flag}={value}"


def places_fit(files):
    """Nobody stands in two places at one hour. A condition that shuts the other one
    out is not looked at here, so 'after' and 'before' of one name part them."""
    at = {}
    for own, f in files.items():
        for stand in f["stands"]:
            for who in stand["who"]:
                at.setdefault(who, []).append((own, stand))
    for who, all_of in at.items():
        for i, (own, a) in enumerate(all_of):
            for other, b in all_of[i + 1 :]:
                da, db = a.get("days"), b.get("days")
                if da and db and (da[1] < db[0] or db[1] < da[0]):
                    continue
                ha, hb = a.get("hours", [0, 24]), b.get("hours", [0, 24])
                if ha[1] <= hb[0] or hb[1] <= ha[0]:
                    continue
                if set(listed(a.get("after"))) & set(listed(b.get("before"))) or set(listed(b.get("after"))) & set(listed(a.get("before"))):
                    continue
                if apart(a.get("if", ()), b.get("if", ())):
                    continue
                if a["who"][who] != b["who"][who]:
                    yield f"{who} stands in two places in {own} and {other}"


def apart(a, b):
    """Whether two conditions can never hold together."""
    return any(x.replace("!=", "=") == y for x in a for y in b if "!=" in x) or any(y.replace("!=", "=") == x for x in a for y in b if "!=" in y)


def faults(arc, people, talks, files, walks=WALKS):
    if not files:
        return
    yield from names_fit(arc, people, talks, files)
    yield from flags_fit(arc, talks, files)
    yield from places_fit(files)
    play = Play(arc, talks, files)
    play.people = sorted({who for f in files.values() for n in f["news"] for who in n["who"]} | {"avice"})
    for seed in range(walks):
        play.walk(seed)
    yield from play.faults
    arc["_played"] = play
    for own in expected(play) if walks == WALKS else ():
        if not play.seen[own]:
            yield f"nobody ever comes to: {own}"


def expected(play):
    """Everything that somebody has to see on some way."""
    for own, talk in play.talks.items():
        yield f"had {own}"
        for part, turns in talk["parts"].items():
            yield f"talk {own} {part}"
            for k, turn in enumerate(turns, 1):
                if "say" in turn:
                    yield f"line {own} {part} {k}"
                for n, _ in enumerate(turn.get("ask", ()), 1):
                    yield f"choice {own} {part} {k}.{n}"
    for own in play.acts:
        yield f"act {own}"
    for own, f in play.files.items():
        if f["over"]:
            yield f"over {own}"
            yield f"missed {own}"
        for k, _ in enumerate(f["props"]):
            yield f"prop {own} {k}"
        for n in f["news"]:
            yield f"news {n['id']}"


def main():
    import check

    arc = json.loads((STORY / "arc.json").read_text(encoding="utf-8"))
    found = list(faults(arc, check.register(), check.talks(), scenes()))
    for own, n in sorted(arc["_played"].seen.items()):
        if own.split()[0] in ("had", "act", "news", "over", "missed"):
            print(f"{n:5} of {WALKS}  {own}")
    print("\n".join(found))
    return bool(found)


if __name__ == "__main__":
    sys.exit(main())
