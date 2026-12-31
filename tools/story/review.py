"""Three checks on the whole story, in this order: how it sounds, whether it
contradicts itself, and whether it fits the years 1368 to 1370.

    python tools/story/review.py FOLDER CHECKER [--planted]

It builds the database and the book first (book.py). CHECKER is the program that
checks prose for rhythm and against a sheet of facts. It is no part of this
repository, and with - in its place the two things that only it can do are left
out. FOLDER/report.html and report.txt hold what was found, each with the
id of its line. --planted breaks the story once in every way that is checked, and
fails if one of these faults is not found.

What no program can judge stands in the report as open: whether somebody would say
this at such a moment, whether a joke is one, and whatever has no source yet.
Somebody who has not written the line reads that, with the source beside it.
"""

import html
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

import book
import check
import database
import lines
import manner
import places
import rhythm

HEARD = "kind in ('said','chosen','read','told')"
NUMBERS = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}
NUMBERS |= {w: n for w, n in zip("thirty forty fifty sixty seventy eighty ninety".split(), range(30, 100, 10))}
NUMBERS |= {f"{a}-{b}": NUMBERS[a] + NUMBERS[b] for a in ("twenty", "thirty", "forty", "fifty", "sixty") for b in "one two three four five six seven eight nine".split()}
NUMBER = "(" + "|".join(sorted(NUMBERS, key=len, reverse=True)) + r"|\d+)"
COINS = {"farthing": 1, "halfpenny": 2, "penny": 4, "penn": 4, "pence": 4, "shilling": 48, "mark": 640, "pound": 960}


def value(word):
    word = word.lower()
    return NUMBERS.get(word, int(word) if word.isdigit() else None)


class Found:
    """What a check has found: a kind, the id of a line, and what is wrong."""

    def __init__(self):
        self.all = []

    def add(self, kind, own, what):
        self.all.append((kind, own, what))


def judged(row):
    return row["from"] and re.match(r"\d{4}-\d\d-\d\d$", row["from"])


# How it sounds.


def sounds(folder, tool, every=None):
    reasons = {row["talk"]: row["rhythm"] for row in DB.execute("select * from moments where rhythm is not null and read is not null")}
    manner = {f"{kind} {who}": why for kind in ("street", "program") for who, why in lines.read(lines.STORY / "moments.json")["manner"].items()}
    out = []
    for name, line, wrong in rhythm.measure(folder / "rhythm", tool, every or rhythm.texts()):
        kind, _, rest = name.partition(" ")
        why = reasons.get(rest.rsplit(" ", 1)[0]) if kind == "talk" else manner.get(name)
        out.append((name, line, wrong, why))
    return out


# Whether it contradicts itself.


def by_sheet(folder, tool, found):
    """The checker of prose, with a sheet of all that holds on that day. The story
    is cut where something changes, and each piece has a sheet of its own."""
    fixed = check.json.loads((check.DATA / "facts.json").read_text(encoding="utf-8"))["fixed"]
    dead = {r["id"]: r for r in DB.execute("select id, called, died, dies_if from people where died is not null")}
    cuts = sorted({"0000", *(r["died"] for r in dead.values())})
    rows = DB.execute(f"select * from lines where {HEARD} and part not in ('street','work','menu','program') and \"from\" is not null order by \"from\", place").fetchall()
    pieces = defaultdict(list)
    for row in rows:
        pieces[max(c for c in cuts if c <= row["from"])].append(row)
    states = ["alive", "living", "well", "better", "up again", "married"]
    for n, (cut, piece) in enumerate(sorted(pieces.items())):
        gone = [r for r in dead.values() if r["died"] <= cut and r["dies_if"] == "[]"]
        facts = [f for f in fixed] + [{"subject": r["called"], "property": "state", "value": "dead", "alternatives": states} for r in gone]
        seen, sheet = set(), []
        for fact in facts:
            key = (fact["subject"].lower(), fact["property"])
            if key not in seen:
                seen.add(key)
                sheet.append(fact)
        own = folder / f"sheet-{n}"
        own.mkdir(parents=True, exist_ok=True)
        (own / "world.json").write_text(json.dumps({"title": f"From {cut}", "facts": sheet}, indent=1), encoding="utf-8")
        text, at, head = [], {}, 1
        for i, row in enumerate(piece):
            text += [f"# {i}", "", row["text"].replace("\n", " "), ""]
            at[str(i)] = row["id"]
        (own / "text.md").write_text("\n".join(text), encoding="utf-8")
        subprocess.run([str(Path(tool).resolve()), "check", str(own / "world.json"), str(own / "text.md"), str(own / "report")], check=True, capture_output=True)
        for it in json.loads((own / "report/report.json").read_text(encoding="utf-8"))["findings"]:
            found.add("sheet of facts", at[it["scene"]], it["message"])
    return sum(map(len, pieces.values())), len(pieces)


def ages(found):
    people = {r["id"]: r for r in DB.execute("select * from people where born is not null")}
    says = re.compile(rf"\b(?:(?P<who>[A-Z]\w+) (?:is|was) {NUMBER.replace('(', '(?P<n>', 1)}(?: years old)?(?=[ ,.]*(?:and|,|\.|$))|(?:man|woman|boy|girl|widow|lad) of {NUMBER.replace('(', '(?P<m>', 1)}\b(?! (?:the|this|men|shilling|pence)))")
    called = defaultdict(list)
    for r in people.values():
        for name in {r["called"], r["name"], (r["name"] or "").split(" ")[0]}:
            called[name].append(r)
    for row in DB.execute(f"select * from lines where {HEARD} and \"from\" is not null").fetchall():
        if not judged(row):
            continue
        year = int(row["from"][:4])
        for m in says.finditer(row["text"]):
            n = value(m["n"] or m["m"])
            who = called.get(m["who"], []) if m["who"] else [people[r["person"]] for r in DB.execute("select person from present where event=?", (row["scene"],)) if r["person"] in people]
            there = {r["person"] for r in DB.execute("select person from present where event=?", (row["scene"],))}
            who = [r for r in who if r["id"] in there] or who
            if n and n > 9 and who and all(abs(year - r["born"] - n) > 1 for r in who):
                found.add("age", row["id"], f"“{m[0]}”, but " + ", ".join(f"{r['called']} is {year - r['born']}" for r in who[:4]))


def miles(place):
    """How far up the road it is. The streets of York are in York."""
    return check.north(place + " york" if re.search("stonegate|walmgate|goodramgate|bootham|minster", place, re.I) else place)


def in_two_places(found):
    rows = DB.execute("select p.person, e.* from present p join events e on e.id=p.event order by p.person, e.date").fetchall()
    # A scene that says by what means they come from so far on the same day.
    drives = {s["id"]: s["by"]["miles"] for s in lines.read(lines.STORY / "arc.json")["scenes"] if "by" in s}
    last = {}
    for row in rows:
        before = last.get(row["person"])
        last[row["person"]] = row
        if not before or before["date"] != row["date"] or before["place"] == row["place"] or before["id"].split(".")[-1] == row["id"].split(".")[-1]:
            continue
        far = [miles(r["place"]) for r in (before, row)]
        if None in far and set(far) != {None} or None not in far and abs(far[0] - far[1]) > max(20, drives.get(row["id"], 0)):
            found.add("two places on one day", f"scene.{row['id']}.what" if "." not in row["id"] else f"begin.{row['id']}.what", f"{row['person']} is at {before['place']} and at {row['place']} on {row['date']}")
    for row in DB.execute("select * from moments where day is not null and street=0").fetchall():
        for who in json.loads(row["who"]):
            for e in DB.execute("select e.* from present p join events e on e.id=p.event where p.person=? and e.date=?", (who, row["day"])):
                talk = DB.execute("select scene from lines where talk=? limit 1", (row["talk"],)).fetchone()
                if talk and e["id"] != talk["scene"] and None not in (far := [miles(e["place"]), miles(row["place"])]) and abs(far[0] - far[1]) > 20:
                    found.add("two places on one day", f"talk.{row['talk']}.start.1", f"{who} is at {e['place']} on that day")


def after_death(found):
    for row in DB.execute("select l.*, p.died, p.called, p.dies_if from lines l join people p on p.id=l.speaker where p.died is not null and l.\"from\" > p.died").fetchall():
        if row["dies_if"] == "[]":
            found.add("speaks after death", row["id"], f"{row['called']} died on {row['died']} and speaks on {row['from']}")


def too_early(found):
    knows = defaultdict(list)
    for r in DB.execute("select * from knows"):
        knows[r["secret"], r["person"]].append(r["from"])
    for secret in DB.execute("select * from secrets").fetchall():
        for pattern in json.loads(secret["words"]):
            says = re.compile(pattern, re.I)
            for row in DB.execute("select * from lines where kind in ('said','chosen') and speaker<>'' and \"from\" is not null").fetchall():
                if not says.search(row["text"]):
                    continue
                since = knows.get((secret["id"], row["speaker"]))
                if not since or min(since) > (row["to"] or row["from"]):
                    found.add("knows it too early", row["id"], f"{row['speaker']} gives away “{secret['text']}” " + (f"and learns it on {min(since)}" if since else "and never learns it"))


def sums():
    """What the story says about numbers, worked out from the data."""
    one = lambda q: DB.execute(q).fetchone()[0]
    born = lambda who: one(f"select born from people where id='{who}'")
    return [
        ("two years of rent for two oxgangs are thirty-six shillings", 2 * one("select rent from houses where id='west-5'"), one("select farthings from debts where id='arrears'"), "thirty-six shillings"),
        ("half a year's rent of the six cold houses is thirty shillings", one("select sum(rent) from houses where lived_in=0") / 2, 30 * 48, "thirty shillings"),
        ("thirty houses are on the roll", one("select count(*) from houses"), 30, "thirty houses"),
        ("six of them are cold, so twenty-four smoke", one("select count(*) from houses where lived_in=1"), 24, "Twenty-four"),
        ("Adam is two years older than William", born("william") - born("adam"), 2, "younger brother"),
        ("Richard has been grave for nine years", 1368 - int(one("select \"from\" from offices where person='richard' and office='grave'")[:4]), 9, "nine years"),
        ("Robert went three years ago", 1368 - 1365, 3, "three years"),
        ("Adam's money is ten shillings", one("select farthings from debts where id='adam'"), 480, "ten shillings"),
    ]


def adds_up(found, items=None):
    for text, a, b, words in items or sums():
        rows = DB.execute(f"select id from lines where {HEARD} and text like ?", (f"%{words}%",)).fetchall()
        if a != b:
            found.add("a sum", rows[0]["id"] if rows else "", f"{text}: the data give {a:g} and not {b:g}")
        elif not rows:
            found.add("a sum", "", f"{text}: no line says “{words}” any more")


def two_owners(found):
    rows = DB.execute("select w.rowid n, w.*, o.name from owners w join objects o on o.id=w.object order by object, \"from\"").fetchall()
    for a in rows:
        for b in rows:
            if a["n"] >= b["n"] or a["object"] != b["object"] or a["person"] == b["person"]:
                continue
            both = {t.split("=")[0]: t for t in json.loads(a["needs"])}
            if any(both.get(t.split("=")[0], t) != t for t in json.loads(b["needs"])):
                continue
            if a["from"] < (b["to"] or "9") and b["from"] < (a["to"] or "9"):
                found.add("two owners", f"scene.{a['object']}", f"{a['name']} belongs to {a['person']} and to {b['person']} from {max(a['from'], b['from'])} on")


def offices(found):
    says = re.compile(r"\b(?:I'm|I am) (?:the )?(constable|steward|grave|priest|chaplain)\b", re.I)
    for row in DB.execute("select * from lines where kind='said' and speaker<>'' and \"from\" is not null").fetchall():
        for m in says.finditer(row["text"]):
            has = DB.execute("select * from offices where person=? and (office=? or words like ?) and \"from\"<=? and (\"to\" is null or \"to\">=?)", (row["speaker"], m[1].lower(), f'%"{m[1].lower()}"%', row["from"], row["from"])).fetchone()
            if not has:
                found.add("an office", row["id"], f"{row['speaker']} is no {m[1].lower()} on {row['from']}")


def told(event):
    """The id of the line that tells what happens in a scene."""
    return f"{'begin' if '.' in event else 'scene'}.{event}.what"


WEEK = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()


def weekdays(found):
    """The story names a day of the week or a feast for a scene on another day."""
    for event in DB.execute("select * from events").fetchall():
        days = DB.execute("select * from days where date between ? and ?", (event["date"], event["until"])).fetchall()
        first, own = event["what"].split(". ")[0], told(event["id"])
        for name in WEEK:
            if re.search(rf"\b[Oo]n (?:the |a )?{name}\b(?! (?:the|before))", first) and all(d["weekday"] != name for d in days):
                found.add("a weekday", own, f"“{name}”, but it is {days[0]['weekday']}")
        for name in ("Martinmas", "All Souls", "Michaelmas", "Candlemas", "Lammas", "Epiphany", "Easter Day"):
            if re.search(rf"\b(?:At|On) {name}\b", first):
                if name == "Easter Day":
                    if all(d["feast"] != "Easter Sunday" for d in days):
                        found.add("a feast", own, f"“{name}” is not on {event['date']}")
                    continue
                near = {"Martinmas": "11-11", "All Souls": "11-02", "Michaelmas": "09-29", "Candlemas": "02-02", "Lammas": "08-01", "Epiphany": "01-06"}[name]
                if all(d["date"][5:] != near for d in days):
                    found.add("a feast", own, f"“{name}” is on {near} and the scene on {event['date']}")


#: Words that belong to an hour of the day, from and to, or to months.
HOURS = [
    (r"\bgood (morrow|morning)\b", 3.5, 12), (r"\bgood (even|evening)\b", 14.5, 22), (r"\bgood ?night\b", 17, 28.5),
    (r"\b(have|had|your|for|to) (supper)\b", 14, 22), (r"\bbreakfast\b", 4, 10.5), (r"\bbefore (the )?sun is up\b", 2, 7),
    (r"\bcurfew (is|has been) rung\b|\bcurfew bell is ringing\b", 19.5, 28),
]
MONTHS = [
    (r"\b(reap(s|ing|ers?)?|harvest)\b", (8, 9)), (r"\b(snow|frozen|frost)\b", (11, 12, 1, 2, 3)), (r"\b(lambing|new lambs)\b", (3, 4, 5)),
    (r"\bhay(making)?\b", (6, 7)), (r"\bstubble\b", (8, 9, 10)), (r"\bplough(ing)?\b", (9, 10, 11, 1, 2, 3, 4)),
]
CHEERFUL = re.compile(r"\b(laughs?|laughing|merry|sings|a good joke|dance[sd]?)\b", re.I)


def moments(found):
    talks = {r["talk"] for r in DB.execute("select distinct talk from lines where file like '%story/talks/%'")}
    cases = {r["talk"] for r in DB.execute("select distinct talk from lines where part='street' and kind='said' and speaker<>'william' or part='street' and speaker=''")}
    have = {(r["talk"], r["street"]): r for r in DB.execute("select * from moments")}
    for own in sorted(talks):
        if (own, 0) not in have:
            found.add("no circumstances", f"talk.{own}.start.1", "nobody has written down out of what moment they speak")
    for own in sorted(cases):
        if (own, 1) not in have:
            first = DB.execute("select id from lines where talk=? and part='street' limit 1", (own,)).fetchone()
            found.add("no circumstances", first["id"], f"“{own}” has no hour, place or doing")
    for row in DB.execute("select * from lines where kind in ('said','chosen')").fetchall():
        # What is said at work has its hours under the name of the calling.
        at_work = row["part"] == "work"
        it = have.get((f"work {row['talk']}", 1) if at_work else (row["talk"], int(row["part"] == "street")))
        hours = json.loads(it["hours"]) if it and it["hours"] and it["hours"] != "null" else None
        day = (it["day"] if it else None) or row["from"]
        for pattern, first, last in HOURS:
            if hours and re.search(pattern, row["text"], re.I):
                a, b = hours[0], hours[1] if hours[1] >= hours[0] else hours[1] + 24
                if b < first or a > last:
                    found.add("the hour", row["id"], f"“{re.search(pattern, row['text'], re.I)[0]}” between {a:g} and {b:g}")
        if day and re.match(r"\d{4}-\d\d", day) and row["kind"] == "said":
            for pattern, all_of in MONTHS:
                m = re.search(pattern, row["text"], re.I)
                if m and int(day[5:7]) not in all_of:
                    found.add("the season", row["id"], f"“{m[0]}” in {book.MONTHS[int(day[5:7]) - 1]}")
            if CHEERFUL.search(row["text"]) and DB.execute("select 1 from burials where date=?", (day,)).fetchone():
                found.add("a burial", row["id"], f"“{CHEERFUL.search(row['text'])[0]}” on the day of a burial")


# Whether it fits the time.

SUM = re.compile(rf"\b(?:(?P<shillings>one|two|three|four|five|six|seven|eight) and (?P<over>two|four|six|eight|ten)pence|(?P<n>{NUMBER[1:-1]}|a|an) (?P<unit>farthings?|half ?penn(?:y|ies)|penn(?:y|ies)|pence|shillings?|marks?|pounds?)|(?P<joined>half|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|eighteen|twenty)(?P<p>pence|penny))\b", re.I)


#: Words that stand beside many sums and say nothing about what is paid for.
GENERAL = set("man men day days year company food house village lord people work pay paid money rent farthing penny pence shilling pound a the of one night week hand keep office board behind roll grave owe edge bit bowl box fold bread seed helper watch guard barn dish kid pot".split()) | {"ten shillings", "in his place", "let off"}


def farthings(m):
    if m["shillings"]:
        return 48 * NUMBERS[m["shillings"].lower()] + 4 * NUMBERS[m["over"].lower()]
    if m["joined"]:
        n = 0.5 if m["joined"].lower() == "half" else NUMBERS[m["joined"].lower()]
        return n * 4
    n = 1 if m["n"].lower() in ("a", "an") else value(m["n"])
    unit = m["unit"].lower().replace(" ", "")
    if unit.startswith("halfp"):
        return n * 2
    return n * next(v for k, v in COINS.items() if unit.startswith(k))


#: Forms of a verb that look like the plural of a word in -f.
VERBS = set("serves saves gives loves moves proves drives arrives believes lives waves leaves behaves deserves".split())


def stem(word):
    if word in VERBS:
        return word[:-1]
    for end, new in (("ies", "y"), ("ves", "f"), ("ches", "ch"), ("shes", "sh"), ("sses", "ss"), ("xes", "x"), ("'s", ""), ("s", "")):
        if word.endswith(end) and len(word) > len(end) + 2 and not word.endswith("ss"):
            return word[: -len(end)] + new
    return word


def holds(claim, line):
    """Whether a claim about the time holds on the days of a line."""
    first, last = line["from"] or "1368-01-01", line["to"] or "1370-12-31"
    return (claim["from"] or "0") <= last and first <= (claim["to"] or "9")


def history(found, limit=None):
    """Lays each line against the claims. Gives back how many words are backed by a
    claim of which grade, and all that has none."""
    covers, young, prices = defaultdict(list), {}, []
    for r in DB.execute("select c.*, v.word from covers v join claims c on c.id=v.claim"):
        covers[r["word"]].append(r)
    for r in DB.execute("select * from too_young"):
        young[r["word"]] = r["claim"]
    for r in DB.execute("select * from claims where sum is not null"):
        prices.append((r, json.loads(r["sum"])))
    plain = set((Path(__file__).with_name("plain.txt")).read_text(encoding="utf-8").split()) if Path(__file__).with_name("plain.txt").exists() else set()
    names = {w.lower().strip(".,'") for r in DB.execute("select name, called from people") for n in (r["name"], r["called"]) if n for w in n.split()}
    names |= {w.lower().strip(".,'") for r in DB.execute("select place from events") for w in r["place"].split() if w[:1].isupper()}
    # Proved is only what somebody has read, with the page or the paragraph.
    for r in DB.execute("select * from claims c where grade='E' and not exists(select 1 from sources s where s.claim=c.id and s.at<>'')"):
        found.add("nobody has read the source", f"claim.{r['id']}", r["text"])
    facts = lines.read(lines.STORY / "facts.json")
    own_sums, own_lines = facts["sums"], facts["own_sums"]
    names |= {w.lower() for name in facts["names"] for w in name.split()}
    longest = max((len(w.split()) for w in covers), default=1)
    backed, open_words, open_sums = Counter(), defaultdict(list), []
    rows = DB.execute(f"select * from lines where {HEARD} and part not in ('menu')").fetchall()
    for row in rows[:limit]:
        text = re.sub(r"\{\w*\}", " ", row["text"])
        words = re.findall(r"[A-Za-z][A-Za-z'’-]*", text)
        low = [w.lower().replace("’", "'").rstrip("'") for w in words]
        for word, claim in young.items():
            if re.search(rf"\b{re.escape(word)}\b", text, re.I):
                found.add("too young", row["id"], f"“{word}”: {DB.execute('select text from claims where id=?', (claim,)).fetchone()[0]}")
        i = 0
        while i < len(low):
            for n in range(min(longest, len(low) - i), 0, -1):
                phrase = " ".join(low[i : i + n])
                hit = covers.get(phrase) or covers.get(" ".join([*low[i : i + n - 1], stem(low[i + n - 1])]))
                if hit:
                    # Only what already held on that day counts, and the best of it.
                    then = [h for h in hit if holds(h, row)]
                    if then:
                        backed[min((h["grade"] for h in then), key="ERC".index)] += 1
                    else:
                        open_words[f"{phrase} (only from {min(str(h['from'] or h['to'])[:4] for h in hit)})"].append(row["id"])
                    i += n
                    break
            else:
                word = stem(low[i])
                if word not in plain and low[i] not in plain and word not in names and low[i] not in names and value(low[i]) is None and len(word) > 2:
                    open_words[word].append(row["id"])
                i += 1
        for m in SUM.finditer(text):
            sum_ = farthings(m)
            # The thing has to stand in the same sentence, by a word of its own.
            begin = max(text.rfind(it, 0, m.start()) for it in ".?!") + 1
            end = min((n for n in (text.find(it, m.end()) for it in ".?!") if n >= 0), default=len(text))
            around = text[begin:end].lower()
            fits = [(c, s) for c, s in prices if holds(c, row) and any(re.search(rf"\b{re.escape(w)}s?\b", around) for w in s["words"] if w not in GENERAL)]
            if re.match(r"\s*of\b", text[m.end() :]) and "pound" in m[0].lower():
                continue  # A weight.
            if row["id"] in own_lines or not fits and m[0].lower() in own_sums:
                backed["own"] += 1
            elif not fits:
                open_sums.append((row["id"], m[0], text))
            elif all(not s["low"] * 0.5 <= sum_ <= s["high"] * 2 for _, s in fits):
                c, s = fits[0]
                found.add("a price or a wage", row["id"], f"“{m[0]}”, but {c['text']}")
            else:
                backed["sum"] += 1
    return backed, open_words, open_sums, len(rows)



def light(found):
    places.light(DB, found)


def been(found):
    places.been(DB, found)


def voices(found):
    manner.voices(DB, lines.read(lines.STORY / "moments.json")["manner"], found)


def twice(found):
    talks = ((path.stem, [way for way, _ in rhythm.ways(lines.read(path))]) for path in sorted((lines.STORY / "talks").glob("*.json")))
    manner.twice(talks, found)


CONTRADICTIONS = (ages, in_two_places, after_death, too_early, adds_up, two_owners, offices, weekdays, moments, light, been, twice)


def leaning():
    """Talks in which one kind of joint, such as “..., and”, holds a third of the
    sentences together. It is no fault yet, but it can turn into a pattern."""
    for path in sorted((lines.STORY / "talks").glob("*.json")):
        for way, _ in rhythm.ways(lines.read(path)):
            n, joined, word, times = manner.joints(way)
            if times > 3 and times > n / 3:
                yield path.stem, f"{times} of {n} sentences go on with “, {word}”"
                break


def lost_in_print(folder):
    """Lines whose words are not all in the book, as text and as a page."""
    flat = lambda text: " ".join(re.findall(r"[^\W_]+", html.unescape(text)))
    plain = flat((folder / "book.txt").read_text(encoding="utf-8"))
    page = flat(re.sub(r"<[^>]+>", " ", re.sub(r"<style>.*?</style>", " ", (folder / "book.html").read_text(encoding="utf-8"), flags=re.S)))
    return [r["id"] for r in DB.execute("select id, text from lines") if flat(r["text"]) not in plain or flat(r["text"]) not in page]

#: One fault of each kind. The first word is the check that has to find it.
PLANTED = [
    ("age", "insert into lines values('planted.1','She is a woman of seventy.','said','gilbert','william','chosen','x','x','1368-10-03','1368-10-03','[]',1,'',90001)"),
    ("two places on one day", "insert into present values('fog','gilbert'),('gate','john-carter'); insert into events(id, date, until, place, what, basis, source) values('planted','1368-11-13','1368-11-13','Adam''s house at Urquhart','','C',''); insert into present values('planted','alan')"),
    ("speaks after death", "insert into lines values('planted.3','I am still here.','said','john-carter','william','meeting','x','x','1369-09-09','1369-09-09','[]',1,'',90003)"),
    ("knows it too early", "insert into lines values('planted.4','Adam lives, I heard.','said','margaret','william','home','x','x','1368-09-04','1368-09-04','[]',1,'',90004)"),
    ("a sum", "update houses set rent=900 where id='west-8'"),
    ("two owners", "insert into owners values('coat','alan','1369-10-01',null,'[]')"),
    ("an office", "insert into lines values('planted.7','I am constable here.','said','alan','william','work','x','x','1368-09-05','1368-09-05','[]',1,'',90007)"),
    ("a weekday", "update events set what='On the Sunday after that they meet.' where id='market'"),
    ("a feast", "update events set what='At Martinmas they meet.' where id='market'"),
    ("no circumstances", "delete from moments where talk='home-table'"),
    ("the hour", "insert into lines values('planted.11','Good morrow, Will.','said','margaret','william','home','home-table','x','1368-09-04','1368-09-04','[]',1,'',90011)"),
    ("the season", "insert into lines values('planted.12','They are reaping today.','said','walter','william','agnes','x','x','1369-01-17','1369-01-17','[]',1,'',90012)"),
    ("a burial", "insert into lines values('planted.13','He laughs all day.','said','alan','william','first','x','x','1369-07-07','1369-07-07','[]',1,'',90013)"),
    ("the light", "update events set what='On the longest day of the year he counts.' where id='count'; update lines set text='On the longest day of the year he counts.' where id='scene.count.what'"),
    ("where he has been", "insert into lines values('planted.16','I was never further than Malton in my life.','said','john-carter','william','work','x','x','1368-09-05','1368-09-05','[]',1,'',90016)"),
    ("“one” for “you”", "insert into lines values('planted.17','Take a light, so that one sees who you are.','said','alan','william','work','x','x','1368-09-05','1368-09-05','[]',1,'',90017)"),
    ("stiff", "insert into lines values('planted.18','I am here. I will not go. It is not mine. He does not say so. We are late. They are gone now. There is nothing.','said','denise','william','work','x','x','1368-09-05','1368-09-05','[]',1,'',90018)"),
    ("a turn that comes back", "insert into lines values('planted.19a','As constable I ask you to go home.','said','henry-rogerson','william','work','xa','x','1368-09-05','1368-09-05','[]',1,'words.json',90190); insert into lines values('planted.19b','As constable I ask you for a light.','said','henry-rogerson','william','work','xb','x','1368-09-05','1368-09-05','[]',1,'words.json',90191); insert into lines values('planted.19c','As constable I ask you what you want.','said','henry-rogerson','william','work','xc','x','1368-09-05','1368-09-05','[]',1,'words.json',90192); insert into lines values('planted.19d','As constable I ask you to be quiet.','said','henry-rogerson','william','work','xd','x','1368-09-05','1368-09-05','[]',1,'words.json',90193)"),
    ("nobody has read the source", "insert into claims values('n','law','Nobody has looked this up.','E',null,null,'England',null,null); insert into sources values('n','A book','','')"),
    ("too young", "insert into claims values('p','hours','Nobody said tomato in 1368.','E',null,null,'England',null,null); insert into too_young values('tomato','p'); insert into lines values('planted.14','Give me a tomato.','said','alan','william','work','x','x','1368-09-05','1368-09-05','[]',1,'',90014)"),
    ("a price or a wage", "insert into claims values('q','price','A loaf cost a farthing.','E',null,null,'England',null,'{\"of\":\"loaf\",\"words\":[\"loaf\"],\"low\":1,\"high\":2}'); insert into lines values('planted.15','A loaf costs ten shillings.','said','alan','william','work','x','x','1368-09-05','1368-09-05','[]',1,'',90015)"),
]


OF_THE_TIME = ("too young", "a price or a wage", "nobody has read the source")


def planted(folder, tool):
    caught = []
    for kind, fault in PLANTED:
        DB.execute("savepoint fault")
        for one in fault.split("; "):
            DB.execute(one)
        found, before = Found(), Found()
        for test in (*CONTRADICTIONS, voices):
            test(found)
        if kind in OF_THE_TIME:
            history(found)
        DB.execute("rollback to fault")
        for test in (*CONTRADICTIONS, voices):
            test(before)
        if kind in OF_THE_TIME:
            history(before)
        new = [it for it in found.all if it not in before.all and it[0] == kind]
        caught.append((kind, new[0][2] if new else ""))
    again = Found()
    manner.twice([("planted", [["Henry is coming round the corner now.", "Then go.", "I said Henry is coming round the corner now."]])], again)
    caught.append(("said twice", again.all[0][2] if again.all else ""))
    every = lines.everything()
    short = [line for line in every if line.id != "written.the-writing.27"]
    caught.append(("a lost word", " ".join(lines.lost_words(short)[:5])))
    if tool == "-":
        return finish(caught)
    text = ["They came in. He sat down. She stood up. It was cold. Nobody spoke. The fire went out."]
    _, _, wrong = next(rhythm.measure(folder / "planted", tool, [("planted", text, rhythm.SPOKEN, set())]))
    caught.append(("rhythm", wrong[0] if wrong else ""))
    DB.execute("savepoint fault")
    DB.execute("insert into lines values('planted.0','The cold houses number is seven that year.','told','','','smoke','','','1368-10-10','1368-10-10','[]',1,'',90000)")
    found = Found()
    by_sheet(folder / "planted-sheets", tool, found)
    DB.execute("rollback to fault")
    caught.append(("sheet of facts", next((w for k, own, w in found.all if own == "planted.0"), "")))
    return finish(caught)


def finish(caught):
    lost = [kind for kind, what in caught if not what]
    for kind, what in caught:
        print(f"{'found' if what else 'MISSED':7} {kind:24} {what}")
    print(f"{len(caught) - len(lost)} of {len(caught)} planted faults are found")
    return lost


def report(folder, parts, totals):
    page, plain = [], []

    def head(level, text):
        page.append(f"<h{level}>{html.escape(text)}</h{level}>")
        plain.append(f"\n{'#' * level} {text}\n")

    def say(text):
        page.append(f"<p>{html.escape(text)}</p>")
        plain.append(text)

    def row(own, what, quote=""):
        link = f'<a href="book.html#{html.escape(own)}">{html.escape(own)}</a>' if own else ""
        page.append(f'<p class="l"><span>{html.escape(what)}{f" <i>{html.escape(quote)}</i>" if quote else ""}</span><span>{link}</span></p>')
        plain.append(f"- {what} {f'({quote}) ' if quote else ''}[{own}]")

    texts = {r["id"]: r["text"] for r in DB.execute("select id, text from lines")}
    head(1, "What the three checks have found")
    for line in totals:
        say(line)
    head(2, "1. How it sounds")
    page.append(f"<pre>{html.escape(rhythm.HEAD)}\n")
    plain.append(rhythm.HEAD)
    for name, line, wrong, why in parts["rhythm"]:
        bad = wrong and not why
        shown = html.escape(line) if not bad else f"<b>{html.escape(line)}</b>"
        page.append(shown + "\n" + "".join(f"      {html.escape(w)}\n" for w in wrong) + (f"      A reason is given: {html.escape(why)}\n" if why else ""))
        plain += [line, *(f"      {w}" for w in wrong), *([f"      A reason is given: {why}"] if why else [])]
    page.append("</pre>")
    for kind, own, what in parts["voice"]:
        row(own, f"{kind}: {what}", texts.get(own, "")[:160])
    head(3, f"To watch, no fault: {len(parts['joints'])} talks lean on one kind of joint")
    for own, what in parts["joints"]:
        row(f"talk.{own}.start.1", f"{own}: {what}")
    head(2, "2. Whether it contradicts itself")
    kinds = defaultdict(list)
    for kind, own, what in parts["against"]:
        kinds[kind].append((own, what))
    for kind, all_of in sorted(kinds.items(), key=lambda it: (it[0] == "no circumstances", -len(it[1]))):
        head(3, f"{kind}: {len(all_of)}")
        for own, what in all_of:
            row(own, what, texts.get(own, "")[:160] if kind != "no circumstances" else "")
    head(2, "3. Whether it fits the years 1368 to 1370")
    kinds = defaultdict(list)
    for kind, own, what in parts["time"]:
        kinds[kind].append((own, what))
    for kind, all_of in kinds.items():
        head(3, f"{kind}: {len(all_of)}")
        for own, what in all_of:
            row(own, what, texts.get(own, "")[:160])
    head(3, f"Open: {len(parts['open sums'])} sums without a claim about that thing")
    for own, sum_, text in parts["open sums"]:
        row(own, sum_, text[:160])
    head(3, f"Open: {len(parts['open words'])} words that no claim backs and nobody has called plain")
    for word, where in sorted(parts["open words"].items(), key=lambda it: (-len(it[1]), it[0])):
        row(where[0], f"{word} × {len(where)}")
    head(3, f"Read and found right, with the reason: {len(parts['read'])}")
    for _, own, what in parts["read"]:
        row(own, what, texts.get(own, "")[:160])
    head(2, "What no program can judge")
    say("Whether somebody would say this at such a moment and in this mood. Whether a joke is one. Whether two sentences fit each other. Whether a source really says what the claim makes of it. Somebody who has not written the lines reads the book for that, with the claims beside it. Nothing of it is passed because it stands in no list here.")
    style = book.STYLE.replace("display:grid;grid-template-columns:300px 1fr", "")
    (folder / "report.html").write_text(f'<!doctype html><html lang="en"><meta charset="utf-8"><title>Report</title><style>{style} pre{{font-size:12px;overflow:auto}}</style><main>{"".join(page)}</main></html>', encoding="utf-8")
    (folder / "report.txt").write_text("\n".join(plain) + "\n", encoding="utf-8")


DB = None


def main():
    global DB
    folder, tool = Path(sys.argv[1]), sys.argv[2]
    DB, printed = book.write(folder)
    if "--planted" in sys.argv:
        sys.exit(bool(planted(folder, tool)))
    lost = len(printed.lines) - len(printed.printed)
    missing = list(database.lines.missing(database.lines.everything()))
    alone = tool == "-"
    words_lost = [*lost_in_print(folder), *lines.lost_words(lines.everything())]
    sound = [] if alone else sounds(folder, tool)
    against, time, voice = Found(), Found(), Found()
    voices(voice)
    joints = list(leaning())
    count, sheets = (0, 0) if alone else by_sheet(folder, tool, against)
    for test in CONTRADICTIONS:
        test(against)
    backed, open_words, open_sums, looked = history(time)
    bad = [it for it in sound if it[2] and not it[3]]
    # What somebody has read and found right, with the reason.
    passed = {(it["kind"], it["line"]): it["why"] for it in json.loads((check.DATA / "facts.json").read_text(encoding="utf-8"))["read"]}
    fine = [(kind, own, f"{what}. Read: {passed[kind, own]}") for it in (against, time) for kind, own, what in it.all if (kind, own) in passed]
    for it in (against, time):
        it.all = [one for one in it.all if one[:2] not in passed]
    words = {"E": "on record", "R": "likely", "C": "made up by us", "sum": "prices that fit", "own": "sums of our own, each with its reason"}
    grades = ", ".join(f"{backed[k]} {word}" for k, word in words.items() if backed[k])
    totals = [
        f"The book has {len(printed.printed)} of {len(printed.lines)} lines. {lost + len(missing)} texts of the game and {len(words_lost)} words are missing in it.",
        f"1. Rhythm: {len(bad)} of {len(sound)} texts do not sound right. {len(voice.all)} findings about how somebody speaks. {len(joints)} talks lean on one kind of joint.",
        f"2. Contradictions: {len(against.all)} findings, {sum(k == 'no circumstances' for k, *_ in against.all)} of them because no circumstances are written down. {count} lines were laid against {sheets} sheets of facts.",
        f"3. The time: {len(time.all)} findings in {looked} lines. Words and sums backed by a claim: {grades or 'none'}. Open: {len(open_words)} words and {len(open_sums)} sums.",
    ]
    report(folder, {"rhythm": sound, "voice": voice.all, "joints": joints, "against": against.all, "time": time.all, "open sums": open_sums, "open words": open_words, "read": fine}, totals)
    print("\n".join(totals))
    sys.exit(bool(lost or missing or words_lost or bad or voice.all or against.all or time.all or open_words or open_sums))


if __name__ == "__main__":
    main()
