"""Every line that the game can say or show, and every line of the story that is
not in the game yet, each with an id that does not change when others come and go.

    python tools/story/lines.py [--missing]

The lines come from assets/story, assets/life, docs/story/scenes.md and from the
Rust sources. --missing lists what looks like a line and is neither among them
nor in one of the lists below that say why it is none. book.py prints all of them
and review.py looks at each.
"""

import hashlib
import json
import re
import sys
from dataclasses import dataclass, field
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STORY, LIFE = ROOT / "assets/story", ROOT / "assets/life"


@dataclass
class Line:
    id: str
    text: str
    #: said, chosen, read (a letter or a board), told (what the book tells between
    #: the talks), shown (a name, a hint or a menu) or direction.
    kind: str
    file: str
    speaker: str = ""
    listener: str = ""
    #: The scene of arc.json or beginnings.json, the talk, and the part of it.
    scene: str = ""
    talk: str = ""
    part: str = ""
    begins: str = ""
    ends: str = ""
    #: On what it depends that anybody hears it.
    needs: list = field(default_factory=list)
    in_game: bool = True


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def short(text):
    return hashlib.sha1(text.encode()).hexdigest()[:6]


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


# The story.


def scene_of():
    """How the book calls a scene that a talk names. One of a beginning has the
    beginning before its own name."""
    starts = read(STORY / "beginnings.json")["beginnings"]
    full = {s["id"]: f"{start['id']}.{s['id']}" for start in starts for s in start["scenes"]}
    return lambda name: full.get(name, name)


def talks(arc):
    dates = {s["id"]: (s["date"], s.get("until", s["date"])) for s in arc["scenes"]}
    called = scene_of()
    for path in sorted((STORY / "talks").glob("*.json")):
        talk, file = read(path), f"assets/story/talks/{path.name}"
        him, other = talk.get("by", "william"), talk["with"]
        begins, ends = talk.get("days", dates.get(talk["arc"], ("", "")))
        ends = ends or dates[talk["arc"]][1]
        needs = [*talk.get("if", ()), *([f"after {talk['after']}"] if talk.get("after") else [])]
        common = dict(file=file, scene=called(talk["arc"]), talk=talk["id"], begins=begins, ends=ends)
        for part, turns in talk["parts"].items():
            for n, turn in enumerate(turns, 1):
                here = dict(common, part=part, needs=needs + list(turn.get("if", ())))
                own = f"talk.{talk['id']}.{part}.{n}"
                if "say" in turn:
                    to = turn.get("to", other if turn["who"] == him else him)
                    yield Line(own, turn["say"], "said", speaker=turn["who"], listener=to, **here)
                for k, choice in enumerate(turn.get("ask", ()), 1):
                    needs_too = here["needs"] + list(choice.get("if", ()))
                    yield Line(f"{own}.a{k}", choice["say"], "chosen", speaker=him, listener=other, **{**here, "needs": needs_too})
        if "called" in talk:
            yield Line(f"talk.{talk['id']}.called", talk["called"], "shown", needs=needs, **common)
        if "hint" in talk:
            yield Line(f"talk.{talk['id']}.hint", talk["hint"], "shown", needs=needs, **common)


def staged():
    """What the scenes in files show and what people say of them: the name of each
    scene, what he does there and reads of it, and the lines of the neighbours."""
    called = scene_of()
    for path in sorted((STORY / "scenes").glob("*.json")):
        play, file = read(path), f"assets/story/scenes/{path.name}"
        begins = play.get("when", [""])[0]
        common = dict(file=file, scene=called(play["arc"]), talk=play["id"], begins=begins, ends=play.get("until", begins))
        own, needs = f"stage.{play['id']}", list(play.get("if", ()))
        yield Line(f"{own}.name", play["name"], "shown", part="stage", needs=needs, **common)
        if "says" in play.get("missed", {}):
            yield Line(f"{own}.missed", play["missed"]["says"], "told", part="stage", needs=needs, **common)
        for act in play["acts"]:
            first, last = act.get("days", (common["begins"], common["ends"]))
            here = {**common, "begins": first, "ends": last or "", "needs": needs + list(act.get("if", ()))}
            for key, kind in (("line", "shown"), ("name", "shown"), ("says", "told")):
                if key in act:
                    yield Line(f"{own}.{act['id']}.{key}", act[key], kind, part="stage", **here)
        for news in play["news"]:
            first, last = news.get("days", (common["begins"], common["ends"]))
            here = {**common, "begins": first, "ends": last or "", "needs": needs + list(news.get("if", ()))}
            for who in news["who"] or [""]:
                name = f"news.{news['id']}" + (f".{who}" if len(news["who"]) > 1 else "")
                yield Line(name, news["say"], "said", speaker=who, listener="william", part="news", **here)
            if "ask" in news:
                yield Line(f"news.{news['id']}.ask", news["ask"], "chosen", speaker="william", listener=(news["who"] or [""])[0], part="news", **here)


def steps():
    """What the compass says where nobody waits to speak with him."""
    file = "assets/story/steps.json"
    for step in read(STORY / "steps.json")["steps"]:
        yield Line(f"step.{step['id']}", step["name"], "shown", file, talk=step["after"], needs=[f"after {step['after']}"])


def choices(own, scene, common, him):
    for key, group in (("choice", scene.get("choice")), *((f"choice{n}", c) for n, c in enumerate(scene.get("choices", ()), 2))):
        if not group:
            continue
        for option in group["options"]:
            needs = common.get("needs", []) + list(option.get("needs", ()))
            here = {**common, "needs": needs}
            yield Line(f"{own}.{key}.{option['id']}", option["text"], "chosen", speaker=him, listener=group.get("asks") or "", **here)
            if "then" in option:
                yield Line(f"{own}.{key}.{option['id']}.then", option["then"], "told", **here)


def told(arc):
    file = "assets/story/arc.json"
    for scene in arc["scenes"]:
        own = f"scene.{scene['id']}"
        common = dict(file=file, scene=scene["id"], begins=scene["date"], ends=scene.get("until", scene["date"]), needs=list(scene.get("if", ())), in_game=False)
        for key in ("what", "play", "otherwise"):
            if key in scene:
                yield Line(f"{own}.{key}", scene[key], "told", **common)
        yield from choices(own, scene, common, "william")
        fight = scene.get("fight", {})
        for key in ("with", "arms", "avoid"):
            if key in fight:
                yield Line(f"{own}.fight.{key}", fight[key], "told", **common)
        if "lost" in fight:
            yield Line(f"{own}.fight.lost", fight["lost"]["text"], "told", **common)
        if "missed" in scene:
            yield Line(f"{own}.missed", scene["missed"]["text"], "told", **common)
        if "lesson" in scene:
            yield Line(f"{own}.lesson.lost", scene["lesson"]["lost"], "told", **common)
    last = arc["scenes"][-1]["date"]
    for line in arc["account"]:
        yield Line(f"end.{line['id']}", line["text"], "told", file, scene=line.get("at", ""), part="account", begins=last, ends=last, needs=list(line.get("if", ())), in_game=False)
    for n, line in enumerate(arc["afterwards"], 1):
        yield Line(f"after.{n}", line["text"], "told", file, part="afterwards", begins=line["date"], ends=line["date"], in_game=False)


def beginnings():
    file, book = "assets/story/beginnings.json", read(STORY / "beginnings.json")
    # What may come before a beginning, such as Spain. Its scene stands in the arc.
    for it in book.get("before", ()):
        first = dict(file=file, scene=it["id"], part="before", begins=it["date"], ends=it["date"])
        yield Line(f"before.{it['id']}.town", it["town"], "shown", **first)
        yield Line(f"before.{it['id']}.line", it["line"], "shown", **first)
    for start in book["beginnings"]:
        own = f"begin.{start['id']}"
        first = dict(file=file, scene=own, begins=start["date"], ends=start["date"], in_game=False)
        yield Line(f"{own}.town", start["town"], "shown", **{**first, "in_game": True})
        yield Line(f"{own}.line", start["line"], "shown", **{**first, "in_game": True})
        for key in ("wrong", "why"):
            yield Line(f"{own}.{key}", start[key], "told", **first)
        for scene in start["scenes"]:
            at = dict(file=file, scene=f"{start['id']}.{scene['id']}", begins=scene["date"], ends=scene.get("until", scene["date"]), needs=list(scene.get("if", ())), in_game=False)
            for key in ("what", "play"):
                if key in scene:
                    yield Line(f"{own}.{scene['id']}.{key}", scene[key], "told", **at)
            yield from choices(f"{own}.{scene['id']}", scene, at, start["who"])
        for lesson in start["teaches"]:
            for key in ("when", "what", "quick"):
                yield Line(f"{own}.hour.{lesson['lesson']}.{key}", lesson[key], "told", speaker="", part="first hour", **first)
        for to, way in start.get("ways", {}).items():
            yield Line(f"{own}.way.{to}", way, "told", part="ways", **first)
        for end in start["ends"]:
            last = {**first, "begins": "1370-03-01", "ends": "1370-04-14"}
            yield Line(f"{own}.end.{end['id']}", end["text"], "told", part="ends", needs=list(end.get("if", ())), **last)


#: The scenes of docs/story/scenes.md and where they belong in the arc.
WRITTEN = {
    "The other shoe": "camp",
    "Home": "home",
    "The sheet": "market",
    "The fourth bowl": "truth",
    "The writing": "seal",
    "The last line": "letter",
    "Is there a cart?": "water",
    "Two pails": "again",
}


def plain(text):
    """Without the marks for words in another language."""
    return re.sub(r"_([^_]+)_", r"\1", text).strip()


def written(arc):
    """The scenes that are written out. What stands between stars is a direction, and
    between underscores a word in another language, which is said."""
    file, scenes = "docs/story/scenes.md", {s["id"]: s for s in arc["scenes"]}
    text = (ROOT / file).read_text(encoding="utf-8")
    names = {n["called"].upper(): i for i, n in people().items()}
    for part in text.split("\n## ")[1:]:
        title, body = part.split("\n", 1)
        scene = scenes[WRITTEN[title.strip()]]
        common = dict(file=file, scene=scene["id"], part=title.strip(), begins=scene["date"], ends=scene.get("until", scene["date"]), in_game=False)
        n = 0
        for line in re.sub(r"^>\s?", "", body, flags=re.M).split("\n"):
            line = line.strip()
            if not line:
                continue
            n += 1
            own = f"written.{slug(title)}.{n}"
            said = re.match(r"^([A-Z][A-Z ]+)\. (.*)", line)
            chosen = re.match(r"^`>` (.*)", line)
            if said:
                who = said[1].strip()
                yield Line(own, plain(re.sub(r"\s*\*[^*]*\*\s*", " ", said[2])), "said", speaker=names.get(who, slug(who)), **common)
                for k, aside in enumerate(re.findall(r"\*([^*]*)\*", said[2]), 1):
                    yield Line(f"{own}.d{k}", aside, "direction", **common)
            elif chosen:
                own_words = re.match(r"^\*(.*?)\*\s*(.*)", chosen[1])
                yield Line(own, own_words[1] if own_words else chosen[1], "chosen", speaker="william", **common)
                if own_words and own_words[2]:
                    yield Line(f"{own}.then", own_words[2].replace("*", ""), "told", **common)
            else:
                yield Line(own, line.replace("*", ""), "read" if common["scene"] == "letter" and line.startswith("_") else "direction", **common)


# The living village and York.


def street():
    file, words = "assets/life/words.json", read(LIFE / "words.json")
    for case, by in words["lines"].items():
        for who, all_of in by.items():
            for n, text in enumerate(all_of, 1):
                yield Line(f"street.{slug(case)}.{who}.{n}", text, "said", file, speaker="" if who == "anybody" else who, listener="william", talk=case, part="street")
    for case, text in words["asks"].items():
        yield Line(f"ask.{slug(case)}", text, "said", file, speaker="william", talk=case, part="street")
    for place, names in words["places"].items():
        for n, name in enumerate(names, 1):
            yield Line(f"where.{slug(place)}.{n}", name, "shown", file, talk=place, part="places")
    for feast, name in words["feasts"].items():
        yield Line(f"feast.{slug(feast)}", name, "shown", file, part="feasts")


def road():
    """What whoever takes him along says on the way to the north and home again."""
    file = "assets/life/highlands-legs.json"
    for leg in read(LIFE / "highlands-legs.json")["legs"]:
        for n, said in enumerate(leg["said"], 1):
            for way in ("north", "home"):
                if way in said:
                    case = f"road-{leg['place']}"
                    yield Line(f"{case}.{way}.{n}", said[way], "said", file, speaker=leg["guide"], listener="william", talk=case, part="street")


def work():
    file = "assets/life/callings.json"
    for calling in read(LIFE / "callings.json"):
        own, master = f"work.{calling['id']}", calling["master"]
        for key, text in calling["says"].items():
            yield Line(f"{own}.{key}", text, "said", file, speaker=master, listener="william", talk=calling["id"], part="work")
        for key in ("name", "at", "begins", "does"):
            yield Line(f"{own}.{key}", calling[key], "shown", file, talk=calling["id"], part="work")
        for task in calling["tasks"]:
            for key in ("line", "how"):
                if key in task:
                    yield Line(f"{own}.{task['id']}.{key}", task[key], "shown", file, talk=calling["id"], part="work")
        for rank in calling["ranks"]:
            yield Line(f"{own}.rank.{rank['days']}", rank["name"], "shown", file, talk=calling["id"], part="work")


def leaves(it, path=()):
    if isinstance(it, str):
        yield path, it
    elif isinstance(it, dict):
        for key, one in it.items():
            yield from leaves(one, (*path, str(key)))
    elif isinstance(it, list):
        for n, one in enumerate(it):
            name = str(one.get("id", one.get("who", n))) if isinstance(one, dict) else str(n)
            yield from leaves(one, (*path, name))


#: In every file of assets/life and assets/story: what nobody reads in the game.
#: It says where a thing comes from, how the data are to be read, or what belongs
#: to the program.
NOTES = {"about", "waiting", "known", "basis", "hold", "note", "source", "sources", "from", "to", "id", "body", "mesh", "file"}
#: The same for one file: the last or the first name on the way to a text.
QUIET = {
    "assets/story/residents.json": None,  # The register. database.py takes all of it.
    "assets/story/work.json": None,  # The accounts of the year, for the checks.
    "assets/story/claims.json": None,
    "assets/story/moments.json": None,
    "assets/story/facts.json": None,
    "assets/story/arc.json": {"place", "title", "parts", "outside", "facts", "promises", "derived", "village", "corn", "beside_from", "by", "if", "needs", "sets", "dies", "asks", "people", "signs", "tells"},
    "assets/story/beginnings.json": {"events", "usual", "lessons", "place", "middle", "first", "if", "sets", "people", "because"},
    "assets/story/rounds.json": None,
    "assets/story/scenes": {"place", "object", "arc", "by", "over", "with", "if", "after", "before", "days", "when", "until", "sets", "gives"},
    "assets/life/rounds.json": None,
    "assets/life/york-rounds.json": None,
    "assets/life/seats.json": None,
    "assets/life/yard.json": None,
    "assets/life/rods.json": None,
    "assets/life/objects.json": None,
    "assets/life/beasts/pony.json": None,
    "assets/life/horses.json": {"at"},
    "assets/life/highlands-legs.json": {"said"},
    "assets/life/outsiders.json": {"wants", "knows", "speaks", "work"},
    "assets/life/york-people.json": {"work"},
}


def rest(taken):
    """Names, prices and small texts in the other files of assets/life."""
    for path in sorted(LIFE.rglob("*.json")):
        file = path.relative_to(ROOT).as_posix()
        if file in taken or QUIET.get(file, ()) is None:
            continue
        for way, text in leaves(read(path)):
            if set(way) & (NOTES | set(QUIET.get(file, ()))) or not re.search(r"[A-Za-z]{2}", text):
                continue
            if " " not in text.strip() and way[-1] not in ("name", "called", "told", "looks"):
                continue
            who = way[-1] if way[-1] in people() else ""
            yield Line(f"{path.stem}.{'.'.join(slug(w) for w in way)}", text, "said" if who else "shown", file, speaker=who, part=path.stem)


# The program.


def literals(source):
    """All texts of a Rust source outside of its tests: the line, the text and
    what stands before it."""
    i, n, line, depth, skipped, waits = 0, len(source), 1, 0, None, False
    raw, letter = re.compile(r'b?r(#*)"'), re.compile(r"'(\\.[^']*|[^\\'])'")
    while i < n:
        c = source[i]
        if c == "\n":
            line, i = line + 1, i + 1
        elif source.startswith("//", i):
            end = source.find("\n", i)
            i = n if end < 0 else end
        elif source.startswith("#[cfg(test)]", i) or source.startswith("#[test]", i):
            waits, i = True, i + 6
        elif (m := raw.match(source, i)) and not (i and (source[i - 1].isalnum() or source[i - 1] == "_")):
            end = source.find('"' + m[1], m.end())
            if skipped is None:
                yield line, source[m.end() : end], source[max(0, i - 160) : i]
            line, i = line + source.count("\n", i, end), end + 1 + len(m[1])
        elif c == '"':
            j = i + 1
            while source[j] != '"':
                j += 2 if source[j] == "\\" else 1
            if skipped is None:
                text = re.sub(r"\\\n\s*", "", source[i + 1 : j]).replace('\\"', '"').replace("\\n", "\n")
                yield line, text, source[max(0, i - 160) : i]
            line, i = line + source.count("\n", i, j), j + 1
        elif c == "'" and (m := letter.match(source, i)):
            i = m.end()
        else:
            if c == "{":
                depth += 1
                if waits and skipped is None:
                    skipped, waits = depth, False
            elif c == ";" and skipped is None:
                waits = False
            elif c == "}":
                if skipped == depth:
                    skipped = None
                depth -= 1
            i += 1


#: A text behind one of these is a message for whoever builds or starts the game.
MESSAGE = re.compile(
    r"(ensure!|bail!|anyhow!|\.context|with_context|expect|panic!|assert\w*!|unreachable!|e?print(ln)?!|env::var\w*|include_\w+!|Part::new|\.label|debug_name)\W[^;\"]*$",
    re.S,
)
#: Folders and files without a word for the player: they draw, load, measure or
#: check. The menu and the studio speak of the program and not of 1368.
ENGINE = re.compile(
    r"src/(accel|gpu|renderer|scene|combat/(?!alert|impact|armour)|people|sound|dlss|nvidia|viewer/living/review|viewer/(village_|menu_|pacing_)?review|"
    r"viewer/stream|main|accel|gpu|renderer|scene|dlss|gate|bread|site|tree|pond|footing|motion|studio|heavens|wind|parish/keep|viewer/lab|"
    r"viewer\.rs|combat\.rs|crash|foliage|surfaces|landscape|lab|bake|png|review|terrain|place)"
)
MENU = re.compile(r"src/(menu|legend/keys|title|legend\.rs|visits|weather|settings|preferences)")
#: Here people speak.
#: The files in which somebody speaks. What the others say is a notice beside a key,
#: such as a price or why something does not work.
SPEAKS = {"law/words.rs", "law/hunt.rs", "law/minds.rs", "folk/talk.rs", "doom.rs", "horses/carrier.rs", "horses/carrier/events.rs", "horses/carrier/wayside.rs"}
#: What these files say is told, on these days. A line beside a key stays a hint.
TELLS = {"src/week.rs": ("1368-09-05", "1368-09-08")}
SENTENCE = re.compile(r"[A-Za-z]{2,}[,.!?]? [A-Za-z{]")


def program():
    for path in sorted((ROOT / "src").rglob("*.rs")):
        file = path.relative_to(ROOT).as_posix()
        if "/tests" in file or file.endswith(("tests.rs", "_test.rs")) or ENGINE.match(file):
            continue
        seen = set()
        for number, text, before in literals(path.read_text(encoding="utf-8")):
            if not SENTENCE.search(text) or MESSAGE.search(before) or "|" in text or text in seen:
                continue
            seen.add(text)
            part = "menu" if MENU.match(file) else "program"
            says = any(file.endswith("living/" + it) for it in SPEAKS) and text[:1].isupper() and text.endswith((".", "?", "!"))
            kind = "said" if says and part == "program" else "told" if file in TELLS and text[1:2] != " " else "shown"
            begins, ends = TELLS.get(file, ("", ""))
            name = file.removeprefix("src/").removeprefix("viewer/living/").removesuffix(".rs")
            yield Line(f"code.{slug(name)}.{short(text)}", text, kind, f"{file}:{number}", part=part, talk=name, begins=begins, ends=ends)


_PEOPLE = {}


def people():
    """Everybody by id, with where the entry comes from."""
    if not _PEOPLE:
        register = read(STORY / "residents.json")
        for one in register["people"]:
            _PEOPLE[one["id"]] = {**one, "town": "Wharram Percy"}
        for one in register["outsiders"]:
            _PEOPLE[one["id"]] = {**one, "town": one.get("from", "")}
        for name in ("outsiders.json", "york-people.json"):
            book = read(LIFE / name)
            for one in book.get("people", book.get("outsiders", ())):
                _PEOPLE.setdefault(one["id"], {**one, "town": "York" if name.startswith("york") else "Wharram Percy"})
    return _PEOPLE


def everything():
    arc = read(STORY / "arc.json")
    all_of = [*beginnings(), *told(arc), *talks(arc), *staged(), *steps(), *written(arc), *street(), *road(), *work()]
    taken = {line.file for line in all_of}
    all_of += [*rest(taken), *program()]
    ids = set()
    for line in all_of:
        own, n = line.id, 2
        while line.id in ids:
            line.id, n = f"{own}.{n}", n + 1
        ids.add(line.id)
    return all_of


def missing(lines):
    """Texts in the data that look like lines and are none of these."""
    have = {line.text.strip() for line in lines}
    whole = "\n".join(have)
    for folder in (STORY, LIFE):
        for path in sorted(folder.rglob("*.json")):
            file = path.relative_to(ROOT).as_posix()
            quiet = QUIET.get(file, QUIET["assets/story/scenes"] if "story/scenes/" in file else ())
            if quiet is None:
                continue
            for way, text in leaves(read(path)):
                if " " not in text.strip() or set(way) & (NOTES | set(quiet)) or text.strip() in have:
                    continue
                if text.strip() not in whole:
                    yield f"{file}: {'.'.join(way)}: {text}"


def lost_words(lines):
    """Words of the written scenes that stand in no line. A whole line can be there
    and lack a word, such as one in another language between marks."""
    text = (ROOT / "docs/story/scenes.md").read_text(encoding="utf-8").split("\n## ", 1)[1]
    text = re.sub(r"^(?:> ?)?(?:[A-Z][A-Z ]+\. |`>`)", "", re.sub(r"^(?:## )?[^\n]*\n", "", text, count=1), flags=re.M)
    text = re.sub(r"^## .*$", "", text, flags=re.M)
    count = lambda it: Counter(re.findall(r"[a-z']+", it.lower()))
    have = count(" ".join(line.text for line in lines if line.file.endswith("scenes.md")))
    return sorted((count(text.replace("_", " ")) - have).elements())


def main():
    lines = everything()
    if "--missing" in sys.argv:
        left = list(missing(lines))
        print("\n".join(left[:200]))
        print(f"{len(left)} texts are missing")
        sys.exit(bool(left))
    count = {}
    for line in lines:
        key = line.part if line.part in ("street", "work", "menu", "program", "account") else ("talk" if line.talk else line.file.split("/")[-1].split(":")[0])
        count[key, line.kind] = count.get((key, line.kind), 0) + 1
    for (key, kind), n in sorted(count.items(), key=lambda it: -it[1]):
        print(f"{n:6} {kind:10} {key}")
    print(f"{len(lines)} lines")


if __name__ == "__main__":
    main()
