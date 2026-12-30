"""How somebody speaks: full forms where people run words together, “one” for “you”
or “we”, turns that come back too often, and sentences that come back within one
talk. Part of review.py."""

import re
from collections import Counter, defaultdict

SHORT = re.compile(r"\w(?:'(?:m|s|re|ve|ll|d)|n't)\b", re.I)
#: Full forms that stand before another word, where people would run them together.
FULL = re.compile(
    r"\b(?:I am|I have (?!to\b|a\b|the\b|no\b|two\b|my\b)|I will|I would|do not|does not|did not|is not|are not|was not|cannot|will not|would not|have not|has not|"
    r"(?:it|that|he|she|there) is|(?:you|we|they) are)\b(?=\s+\w)",
    re.I,
)
ONE = re.compile(
    r"\b(?:(?:so that|as|if|when|what|where|than|how|whether) one (?!of\b|is\b|has\b|was\b|goes\b)\w+|one (?:sees|can|could|may|must|might|should|sets|does|gets|notices|knows|hears|waits|speaks|needs|says|walks)\b|does one\b|can one\b)",
    re.I,
)
#: So large a share of full forms is a voice of its own and needs a word in moments.json.
STIFF, ENOUGH = 0.3, 6
#: So often may somebody use one turn of phrase in the street, by different lines.
TURNS, LONG = 3, 4
#: So many words in a row do not come back within one way through a talk.
AGAIN = 6


def words(text):
    return re.findall(r"[a-z]+(?:'[a-z]+)?", re.sub(r"\([^)]*\)|\{\w*\}", " | ", text).lower().replace("’", "'"))


def turns(text, n):
    for part in re.split(r"[.?!|]", re.sub(r"\{\w*\}", "|", text)):
        w = words(part)
        yield from (tuple(w[i : i + n]) for i in range(len(w) - n + 1))


def voices(db, manner, found):
    """Each speaker by himself, over all that he says."""
    by = defaultdict(list)
    for row in db.execute("select * from lines where kind in ('said','chosen') and part not in ('program','menu')").fetchall():
        by[row["speaker"] or "anybody"].append(row)
        if m := ONE.search(row["text"]):
            found.add("“one” for “you”", row["id"], f"“{m[0]}”")
    for who, rows in sorted(by.items()):
        full = [(r["id"], m[0]) for r in rows for m in FULL.finditer(r["text"])]
        short = sum(len(SHORT.findall(r["text"])) for r in rows)
        if len(full) >= ENOUGH and len(full) > STIFF * (len(full) + short) and who not in manner:
            found.add("stiff", full[0][0], f"{who} uses {len(full)} full forms and {short} short ones, such as “{full[0][1]}”")
        seen = defaultdict(set)
        for r in rows:
            if not r["file"].endswith("words.json"):
                continue
            for turn in turns(r["text"], LONG):
                seen[turn].add(r["id"])
        told = set()
        for turn, ids in sorted(seen.items(), key=lambda it: -len(it[1])):
            if who != "anybody" and len(ids) > TURNS and not ids & told:
                told |= ids
                found.add("a turn that comes back", sorted(ids)[0], f"{who} says “{' '.join(turn)}” in {len(ids)} lines")


def twice(ways, found):
    """ways: a talk by name with all ways through it, each a list of what is said."""
    told = set()
    for name, all_of in ways:
        for way in all_of:
            seen = {}
            for k, line in enumerate(way):
                for turn in set(turns(line, AGAIN)):
                    if turn in seen and seen[turn] != k and (name, turn[:3]) not in told and not any((name, seen_) in told for seen_ in (turn[1:4],)):
                        told.add((name, turn[:3]))
                        found.add("said twice", f"talk.{name}.start.1", f"“{' '.join(turn)}” comes twice on one way through the talk")
                    seen.setdefault(turn, k)


JOINTS = re.compile(r",\s+(and|because|so|but|since|only)\b", re.I)


def joints(lines):
    """How many of the sentences of a talk are joined, and by which word most often."""
    sentences = [s for line in lines for s in re.split(r"(?<=[.?!])\s+", line) if s.strip()]
    kinds = Counter(m[1].lower() for s in sentences for m in [JOINTS.search(s)] if m)
    word, n = max(kinds.items(), key=lambda it: it[1], default=("", 0))
    return len(sentences), sum(kinds.values()), word, n
