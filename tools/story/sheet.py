"""Write one play of the story as prose, for a checker of continuity in prose.

    python tools/story/sheet.py FOLDER [PLAYS]

A checker of prose reads a sheet of facts (assets/story/world.json) and a text with
a heading for each scene. A story with choices is many texts, so this writes
PLAYS of them, each with other choices, and beside them one with every line of
every talk and one with the scenes that are written out. For everybody who
dies, a second sheet holds from that day on, for the text after it. In
planted.md every fact of the sheet is broken once, and the checker has to find
each of them. Then

    CHECKER check FOLDER/world.json FOLDER/play-0.md FOLDER/report-0 --strict
"""

import json
import re
import sys
from pathlib import Path

import check

ROOT = Path(__file__).resolve().parents[2]


def told(scene, taken, lines):
    """What a play has of this scene, with what he chose in it."""
    yield scene["what"]
    for option in scene.get("choice", {}).get("options", ()):
        if option["id"] in taken:
            yield option["text"]
            if "then" in option:
                yield option["then"]
    if "lost" in taken:
        yield scene["fight"]["lost"]["text"]
    yield from lines


def play(arc, seed):
    end = check.walk(arc, check.chance(seed))
    past = {}
    for name, taken in end["past"]:
        past.setdefault(name, []).extend(taken)
    flags = end["flags"]
    parts = []
    for scene in arc["scenes"]:
        if not check.meets(scene.get("if"), flags) and "otherwise" in scene:
            text = [scene["otherwise"]]
        else:
            text = list(told(scene, past.get(scene["id"], ()), ()))
        if scene["id"] == arc["scenes"][-1]["id"]:
            text += [line["text"] for line in end["lines"]]
        parts.append((scene["id"], scene["date"], "\n\n".join(text)))
    return parts


def talks():
    for path in sorted((ROOT / "assets/story/talks").glob("*.json")):
        talk = json.loads(path.read_text(encoding="utf-8"))
        lines = []
        for part in talk["parts"].values():
            for turn in part:
                if "say" in turn:
                    lines.append(f"{turn['who'].title()} says. {turn['say']}")
                for choice in turn.get("ask", ()):
                    lines.append(choice["say"].strip("()"))
        yield talk["id"], "", "\n\n".join(lines)


def written():
    """The scenes in docs/story/scenes.md without their marks."""
    text = (ROOT / "docs/story/scenes.md").read_text(encoding="utf-8")
    for part in text.split("\n## ")[1:]:
        name, body = part.split("\n", 1)
        yield name.strip(), "", re.sub(r"`>`|^>\s?|\*", "", body, flags=re.M).strip()


def beginnings():
    """The scenes that the other two have before the story takes them in."""
    book = json.loads((check.DATA / "beginnings.json").read_text(encoding="utf-8"))
    for start in book["beginnings"]:
        texts = [(x["id"], "", "\n\n".join([x["what"], *(o["text"] + " " + o.get("then", "") for o in x["choice"]["options"])])) for x in start["scenes"]]
        lessons = "\n\n".join(t["what"] for t in start["teaches"])
        yield start["id"], [*texts, ("first hour", "", lessons), ("endings", "", "\n\n".join(e["text"] for e in start["ends"]))]


def planted(world, text):
    """The same text with one mistake for each fact of the sheet."""
    wrong = [f"There were {fact['alternatives'][0]} {fact['subject']} that day." for fact in world["facts"]]
    return text + "\n\n# planted\n\n" + "\n\n".join(wrong) + "\n"


def save(path, parts):
    path.write_text("\n\n".join(f"# {name}\n\n{text}" for name, _, text in parts) + "\n", encoding="utf-8")


def main():
    folder = Path(sys.argv[1])
    plays = int(sys.argv[2]) if len(sys.argv) > 2 else 6
    folder.mkdir(parents=True, exist_ok=True)
    arc = json.loads((check.DATA / "arc.json").read_text(encoding="utf-8"))
    people = check.register()
    world = json.loads((check.DATA / "world.json").read_text(encoding="utf-8"))
    (folder / "world.json").write_text(json.dumps(world, indent=1), encoding="utf-8")
    save(folder / "talks.md", list(talks()))
    save(folder / "scenes.md", list(written()))
    ends = {who: s.get("until", s["date"]) for s in arc["scenes"] for who in s.get("dies", ())}
    for who, day in ends.items():
        name = people[who]["called"]
        wrong = ["alive", "living", "well", "better", "up again"]
        fact = {"subject": name, "property": "state", "value": "dead", "alternatives": wrong}
        sheet = {"title": f"After {day}", "facts": [fact]}
        (folder / f"world-{who}.json").write_text(json.dumps(sheet, indent=1), encoding="utf-8")
    for seed in range(plays):
        parts = play(arc, seed)
        save(folder / f"play-{seed}.md", parts)
        for who, day in ends.items():
            late = [it for it in parts if it[1] > day]
            save(folder / f"late-{who}-{seed}.md", late)
    for name, parts in beginnings():
        save(folder / f"begin-{name}.md", parts)
    text = (folder / "play-0.md").read_text(encoding="utf-8")
    (folder / "planted.md").write_text(planted(world, text), encoding="utf-8")
    print(f"{plays} plays, {len(ends)} deaths, {len(world['facts'])} facts and as many planted mistakes, in {folder}")


if __name__ == "__main__":
    main()
