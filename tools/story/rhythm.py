"""How everything sounds that a player hears or reads, one text after another.

    python tools/story/rhythm.py FOLDER CHECKER [NAME...]

CHECKER is a program that checks prose and is no part of this repository. It gets
only what is said, without the names of the speakers and
without stage directions, in the order in which a player hears it. A talk with
choices is several texts, one for each way through it. For each text it prints
what the checker measures: how much of the change between long and short
sentences goes up and down in a regular wave, in the strongest passage of 15
sentences, and how many sentences have three parts. Beside that stand plain
numbers: how many words a sentence has, how far they differ, how many are short
or long, how many short ones follow each other, and how many exchanges end in a
short line. It fails if a text is outside the limits below. The checker itself
never fails a text for its rhythm, so its own count of findings says nothing
about it.

Numbers do not make a good line. Every text has to be read aloud as well. With
NAME only the texts whose names begin so are looked at.
"""

import json
import re
import statistics
import subprocess
import sys
from pathlib import Path

import check
import lines as source

ROOT = Path(__file__).resolve().parents[2]
SHORT, LONG, PASSAGE = 5, 12, 15


class Limits:
    """A person speaks in shorter sentences than somebody who tells a story."""

    def __init__(self, mean, spread, short, long, run, ends):
        self.mean, self.spread, self.short, self.long, self.run, self.ends = mean, spread, short, long, run, ends


SPOKEN = Limits(mean=8, spread=4, short=0.36, long=0.12, run=3, ends=0.5)
TOLD = Limits(mean=9, spread=4.5, short=0.3, long=0.2, run=3, ends=1)
# Somebody whom he meets says one line, and nothing follows it.
SINGLE = Limits(mean=7, spread=3, short=0.3, long=0.05, run=10**6, ends=1)
# So much of a passage may follow one regular wave, and so many of the sentences
# may have three parts. By chance one passage in fifty reaches 0.45.
WAVE, TRIPLES = 0.45, 0.15


def spoken(line):
    """A line without what he does, which stands in brackets."""
    return re.sub(r"\([^)]*\)", "", line).strip()


def ways(talk):
    """All ways through a talk, each as lines and where an exchange ends. Of two lines
    with opposite conditions only one is on each way."""
    found = []
    terms = {term for turns in talk["parts"].values() for turn in turns if len(turn.get("if", ())) == 1 for term in turn["if"]}
    other = lambda term: term.replace("!=", "=") if "!=" in term else term.replace("=", "!=")
    pairs = {term for term in terms if ">" not in term and "<" not in term and other(term) in terms}

    def go(part, heard, ends, seen, begin=0, holds=frozenset()):
        heard, ends = list(heard), list(ends)
        for k, turn in enumerate(talk["parts"][part][begin:], begin + 1):
            own = [term for term in turn.get("if", ()) if term in pairs]
            if any(other(term) in holds for term in own):
                continue
            for term in own:
                if term not in holds:
                    go(part, heard, ends, seen, k - 1, holds | {other(term)})
                    holds = holds | {term}
            if "say" in turn:
                heard.append(spoken(turn["say"]))
            elif "ask" in turn:
                ends.append(len(heard) - 1)
                for choice in turn["ask"]:
                    line = [spoken(choice["say"])] if spoken(choice["say"]) else []
                    if choice.get("then") and choice["then"] not in seen:
                        go(choice["then"], heard + line, ends, seen | {choice["then"]}, holds=holds)
                    else:
                        found.append((heard + line, [*ends, len(heard) - 1]))
                return
            elif "go" in turn:
                if turn["go"] not in seen:
                    go(turn["go"], heard, ends, seen | {turn["go"]}, holds=holds)
                    if "if" in turn and not own:
                        # Whoever has not decided so goes on here.
                        go(part, heard, ends, seen, k, holds)
                    return
        found.append((heard, [*ends, len(heard) - 1]))

    go("start", [], [], {"start"})
    return found


def talks():
    for path in sorted((ROOT / "assets/story/talks").glob("*.json")):
        talk = json.loads(path.read_text(encoding="utf-8"))
        for i, (lines, ends) in enumerate(ways(talk)):
            yield f"talk {talk['id']} {i + 1}", lines, SPOKEN, {k for k in ends if k >= 0}


def scenes():
    """What is said in docs/story/scenes.md, without names and directions."""
    text = (ROOT / "docs/story/scenes.md").read_text(encoding="utf-8")
    for part in text.split("\n## ")[1:]:
        name, body = part.split("\n", 1)
        heard = []
        for line in re.sub(r"^>\s?", "", body, flags=re.M).split("\n"):
            said = re.match(r"^[A-Z][A-Z ]+\. (.*)", line)
            chosen = re.match(r"^`>` \*(.*?)\*", line)
            if said:
                heard.append(source.plain(re.sub(r"\*[^*]*\*", "", said[1])))
            elif chosen:
                heard.append(chosen[1])
        if heard:
            yield f"scene {name.strip()}", heard, SPOKEN, set()


def told():
    """What the game tells: the beginnings, the plays and how it ends."""
    book = json.loads((check.DATA / "beginnings.json").read_text(encoding="utf-8"))
    for start in book["beginnings"]:
        yield f"begin {start['id']} line", [start["line"]], None, set()
        for scene in start["scenes"]:
            lines = [scene["what"]]
            for option in scene["choice"]["options"]:
                lines += [option["text"], option.get("then", "")]
            yield f"begin {start['id']} {scene['id']}", lines, TOLD, set()
        yield f"begin {start['id']} hour", [x["what"] for x in start["teaches"]], TOLD, set()
        yield f"begin {start['id']} ends", [x["text"] for x in start["ends"]], TOLD, set()
    arc = json.loads((check.DATA / "arc.json").read_text(encoding="utf-8"))
    for scene in arc["scenes"]:
        lines = [scene["what"]]
        for option in scene.get("choice", {}).get("options", ()):
            lines += [option["text"], option.get("then", "")]
        yield f"arc {scene['id']}", lines, TOLD, set()
    for seed in range(4):
        end = check.walk(arc, check.chance(seed))
        yield f"end {seed + 1}", [line["text"] for line in end["lines"]], TOLD, set()


def group(line):
    """Whose street line this is: somebody with lines of his own, or people who do
    the same."""
    if line.part == "news":
        return f"news {line.talk}"
    if line.part == "work":
        return f"work {line.talk}"
    if line.part == "program":
        return f"program {line.talk}"
    if line.speaker:
        return f"street {line.speaker}"
    case = line.talk
    for name, words in (
        ("sellers", ("stall", "sells")),
        ("buyers", ("buy", "shop", "well")),
        ("York guards", ("guard", "bar-", "street-watch", "market-keeper", "castle")),
        ("prisoners", ("cell",)),
        ("the watch at night", ("watch", "who goes", "steps", "out with", "no answer", "stand still", "go home", "take the sword", "kept", "good night", "your night", "answers", "sent home", "let through")),
        ("the barn", ("barn", "not in there", "away from", "he goes", "blade", "sword at", "a thing")),
        ("after a killing", ("murder", "he has killed", "give yourself", "lets him", "hold him", "a dead", "he lies", "where is he", "there he", "knows that", "thinks that", "stop fighting")),
        ("York talk", ("talk", "market", "staith", "cross", "pen", "wagon", "porter", "ward", "street", "water", "stroll")),
    ):
        if case.startswith(words):
            return f"street {name}"
    return "street the village"


def brief():
    """The cases of the street whose lines are short on purpose, each with the reason:
    a cry, a whisper, a call into the dark."""
    street = source.read(source.STORY / "moments.json")["street"]
    return {case: it["rhythm"] for case, it in street.items() if "rhythm" in it}


def passers():
    """What somebody says whom he only meets, or for whom he works, and what the
program lets people say. No line of these follows another. What moments.json calls
    short on purpose, with a reason, is left out."""
    all_of, left = {}, brief()
    for line in source.everything():
        if line.kind == "said" and line.part in ("street", "work", "program", "news") and line.speaker != "william":
            if line.part == "street" and line.talk in left:
                continue
            text = re.sub(r"\{\w*\}", "somebody", line.text)
            all_of.setdefault(group(line), []).append(text)
    for name, texts in sorted(all_of.items()):
        yield name, texts, SINGLE if len(texts) > 4 else None, set()


def longest(short):
    best = now = 0
    for it in short:
        now = now + 1 if it else 0
        best = max(best, now)
    return best


def judge(name, scene, limits, ends):
    """One line of the table, and what is wrong with the text."""
    rows = scene["rows"]
    words = [row["words"] for row in rows]
    short = [n <= SHORT for n in words]
    spread = statistics.pstdev(words)
    waves = scene["rhythm"]["windows_15"]
    wave, at = max(zip(waves, range(len(waves))), default=(0, 0))
    triples = scene["rhythm"]["triples"]
    # The last sentence of the line before a choice, and of the whole talk.
    lasts = [max(i for i, row in enumerate(rows) if row["line"] == 3 + 2 * k) for k in ends]
    close = sum(short[i] for i in lasts) / max(1, len(lasts))
    n = len(rows)
    line = (
        f"{name:44.44} {n:4} {statistics.mean(words):6.1f} {spread:6.1f} {100 * sum(short) / n:5.0f}% "
        f"{100 * sum(w > LONG for w in words) / n:5.0f}% {longest(short):4} {wave:6.2f} {triples:4}"
    )
    wrong = []
    if limits is None:
        return line, wrong
    say = wrong.append
    if statistics.mean(words) < limits.mean:
        say(f"{statistics.mean(words):.1f} words in a sentence, at least {limits.mean}")
    if n > 9 and spread < limits.spread:
        say(f"sentences differ by {spread:.1f} words, at least {limits.spread}")
    if sum(short) > max(1, limits.short * n):
        say(f"{100 * sum(short) / n:.0f} % have {SHORT} words or fewer, at most {100 * limits.short:.0f} %")
    if n > 6 and sum(w > LONG for w in words) < limits.long * n:
        say(f"{100 * sum(w > LONG for w in words) / n:.0f} % have more than {LONG} words, at least {100 * limits.long:.0f} %")
    if longest(short) > limits.run:
        say(f"{longest(short)} short ones after each other, at most {limits.run}")
    if len(lasts) > 1 and close > limits.ends:
        say(f"{sum(short[i] for i in lasts)} of {len(lasts)} exchanges end in a short line")
    if triples > max(2, TRIPLES * n):
        say(f"{triples} of {n} sentences have three parts")
    if limits.run < 10**6:
        # The strongest passages that do not lie over each other.
        taken = []
        for score, k in sorted(zip(waves, range(len(waves))), reverse=True):
            if score < WAVE:
                break
            if all(abs(k - it) >= PASSAGE for it in taken):
                taken.append(k)
                part = [str(w) for w in words[k : k + PASSAGE]]
                say(f'a wave of {score:.2f} from "{rows[k]["text"][:40]}": {" ".join(part)}')
    return line, wrong


def texts():
    """Everything that is heard or read, by name: the lines, the limits, and
    where an exchange ends."""
    every = [t for source in (talks, scenes, told, passers) for t in source()]
    every = [(name, [x for x in lines if x], limits, ends) for name, lines, limits, ends in every]
    return [t for t in every if t[1]]


def measure(folder, tool, every):
    """The table and what is wrong with each text."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "world.json").write_text('{"title": "Rhythm"}', encoding="utf-8")
    prose = "\n\n".join(f"# {i}\n\n" + "\n\n".join(lines) for i, (_, lines, *_) in enumerate(every))
    (folder / "heard.md").write_text(prose + "\n", encoding="utf-8")
    done = [Path(tool).resolve(), "check", folder / "world.json", folder / "heard.md", folder / "report"]
    subprocess.run([str(x) for x in done], check=True, capture_output=True)
    report = json.loads((folder / "report/report.json").read_text(encoding="utf-8"))
    heads = [i + 1 for i, line in enumerate(prose.split("\n")) if line.startswith("# ")]
    for (name, _, limits, ends), scene, head in zip(every, report["scenes"], heads):
        for row in scene["rows"]:
            row["line"] -= head - 1
        yield name, *judge(name, scene, limits, ends)


HEAD = f"{'':44} {'said':>4} {'words':>6} {'spread':>6} {'short':>6} {'long':>6} {'run':>4} {'wave':>6} {'in 3':>4}"


def main():
    folder, tool, only = sys.argv[1], sys.argv[2], sys.argv[3:]
    every = [t for t in texts() if not only or any(t[0].startswith(o) for o in only)]
    print(HEAD)
    bad = 0
    for _, line, wrong in measure(folder, tool, every):
        print(line)
        for it in wrong:
            print(f"      {it}")
        bad += bool(wrong)
    print(f"\n{len(every)} texts, {bad} do not sound right")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
