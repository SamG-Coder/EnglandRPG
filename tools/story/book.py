"""The whole story as a book, from the first page to the last, out of the database.

    python tools/story/book.py FOLDER

FOLDER/story.db is built anew. FOLDER/book.txt is for a checker of prose, with one
heading for each text and only what is said, read or told in it. FOLDER/book.html
is for a reader, with a table of contents. Beside each line stands its id, which
leads to the place in the game. A test in review.py fails if a line is missing.
"""

import html
import json
import sys
from pathlib import Path

import database
import lines

STYLE = """
:root{--ink:#26221c;--soft:#756c5e;--line:#d9d0bf;--page:#f7f2e8;--gold:#8a5a12;--not:#a33;--panel:#efe8d9}
@media(prefers-color-scheme:dark){:root{--ink:#e6dfd1;--soft:#9c9282;--line:#3b362d;--page:#1c1a16;--gold:#d8a853;--not:#e07a6a;--panel:#26231d}}
*{box-sizing:border-box}body{margin:0;background:var(--page);color:var(--ink);font:17px/1.6 Georgia,serif;display:grid;grid-template-columns:300px 1fr}
nav{position:sticky;top:0;height:100vh;overflow:auto;padding:24px 18px;border-right:1px solid var(--line);font-size:14px;line-height:1.45}
nav a{color:inherit;text-decoration:none;display:block;padding:2px 0}nav a:hover{color:var(--gold)}nav b{display:block;margin:14px 0 4px;color:var(--gold)}
main{max-width:1000px;padding:36px 44px 120px;min-width:0}h1{font-size:34px;margin:0 0 8px}h2{font-size:27px;margin:64px 0 10px;border-top:2px solid var(--gold);padding-top:18px}
h3{font-size:21px;margin:42px 0 6px}h4{font-size:17px;margin:26px 0 4px}.when{color:var(--soft);font-size:15px;margin:0 0 10px}
.moment{background:var(--panel);border-left:3px solid var(--gold);padding:10px 16px;margin:10px 0 14px;font-size:15px}.none{color:var(--not)}
p.l{margin:3px 0;display:grid;grid-template-columns:1fr 215px;gap:18px}p.l>span:first-child{min-width:0;overflow-wrap:anywhere}
p.l>a{color:var(--soft);font:11px/1.9 Consolas,monospace;text-align:right;overflow-wrap:anywhere;text-decoration:none}p.l:target{background:var(--panel);outline:2px solid var(--gold)}
.who{color:var(--gold)}.choice{padding-left:22px}.choice:before{content:""}.told{color:var(--ink)}.direction{font-style:italic;color:var(--soft)}
.shown{color:var(--soft)}.state{border:1px solid var(--line);border-radius:3px;padding:0 4px}.note>span:first-child{color:var(--soft)}.note .state,.plan .state{color:var(--not)}.tag{color:var(--soft);font-size:13px}.part{margin:12px 0 2px;color:var(--soft);font-size:14px}
@media(max-width:900px){body{display:block}nav{position:static;height:auto}main{padding:20px}p.l{grid-template-columns:1fr}p.l>a{text-align:left}}
"""
MONTHS = "January February March April May June July August September October November December".split()
#: What becomes of a line: heard or seen in the game now, written out for a scene that
#: is not in the game yet, a plan of what happens, or a note for whoever builds it.
STATES = {
    "heard": "somebody says it in the game",
    "seen": "it stands on the screen in the game",
    "written": "written out for a scene that is not in the game yet",
    "plan": "what happens in a scene, in the words of the plan. Nobody sees it so far",
    "note": "a note for whoever builds it. It never reaches the screen",
}
NOTES = ("play", "quick", "when", "otherwise", "with", "arms", "avoid")
KIND = {"said": "", "chosen": "choice", "told": "told", "direction": "direction", "read": "told", "shown": "shown"}


def state(row):
    if row["in_game"]:
        return "heard" if row["kind"] in ("said", "chosen") else "seen"
    if row["file"].endswith("scenes.md"):
        return "written"
    return "note" if row["id"].split(".")[-1] in NOTES else "plan"


def known(row):
    """The name by which a reader knows somebody."""
    words = (row["name"] or row["called"] or row["id"]).split()
    if row["town"] == "York":
        return row["name"]
    words = [word.rstrip(",") for word in words]
    return " ".join(words[: 2 if words[0] in ("Master", "Sir", "John", "Prior", "Robert") and len(words) > 1 else 1])


class Book:
    """Collects headings and lines for both forms of the book."""

    def __init__(self, db):
        self.db = db
        self.lines = {row["id"]: row for row in db.execute("select * from lines order by place")}
        self.names = {row["id"]: known(row) for row in db.execute("select id, called, name, town from people")}
        self.page, self.plain, self.toc, self.printed, self.n, self.counts = [], [], [], set(), 0, {}

    def day(self, date, light=None):
        row = self.db.execute("select * from days where date=?", (date,)).fetchone()
        if not row:
            return date or ""
        y, m, d = map(int, date.split("-"))
        clock = lambda h: f"{int(h)}:{int(h % 1 * 60):02}"
        extra = f", {row['feast']}" if row["feast"] else ""
        return f"{row['weekday']} {d} {MONTHS[m - 1]} {y}{extra}. The sun is up from {clock((light or row)['sunrise'])} to {clock((light or row)['sunset'])}"

    def head(self, level, text, note="", listed=True):
        self.n += 1
        own = f"h{self.n}"
        self.page.append(f'<h{level} id="{own}">{html.escape(text)}</h{level}>')
        if note:
            self.page.append(f'<p class="when">{html.escape(note)}</p>')
        if listed:
            self.toc.append((level, own, text))
        self.plain.append(f"\n{'=' * 3 if level < 3 else '-' * 3} {text}")
        if note:
            self.plain.append(f"    {note}")

    def part(self, text):
        self.page.append(f'<p class="part">{html.escape(text)}</p>')
        self.plain.append(f"  ({text})")

    def put(self, row, name=True, extra=""):
        self.printed.add(row["id"])
        who = self.names.get(row["speaker"], row["speaker"].replace("-", " ").title()) if row["speaker"] and row["kind"] in ("said", "chosen") else ""
        kind = KIND[row["kind"]]
        needs = [it for it in json.loads(row["needs"]) if not it.startswith("after ")]
        tag = f' <span class="tag">[{html.escape(", ".join([*needs, *([extra] if extra else [])]))}]</span>' if needs or extra else ""
        first = f'<span class="who">{html.escape(who)}.</span> ' if who and name else ""
        if row["kind"] == "chosen":
            first = '<span class="who">&#9656;</span> ' + first
        text = html.escape(row["text"]).replace("\n", "<br>")
        own, what = html.escape(row["id"]), state(row)
        self.counts[what] = self.counts.get(what, 0) + 1
        mark = f'<span class="state {what}">{what}</span> ' if what not in ("heard", "seen") else ""
        self.page.append(f'<p class="l {what}" id="{own}"><span class="{kind}">{first}{text}{tag}</span><a href="#{own}">{mark}{own}</a></p>')
        self.plain.append(f"  {('> ' if row['kind'] == 'chosen' else '') + (who + ': ' if who and name else '')}{row['text']}   [{'' if what in ('heard', 'seen') else what + ' '}{row['id']}]")

    def moment(self, own, street=False):
        row = self.db.execute("select * from moments where talk=? and street=?", (own, int(street))).fetchone()
        if not row:
            what = "No circumstances are written down for this yet." if not street else "No circumstances yet: hour, place, what they are doing."
            self.page.append(f'<p class="moment none">{what}</p>')
            self.plain.append(f"  !! {what}")
            return
        bits = []
        if row["day"]:
            bits.append(self.day(row["day"]).split(". The sun")[0])
        for key in ("called", "place", "weather"):
            if row[key]:
                bits.append(row[key])
        hours = json.loads(row["hours"] or "null")
        if street and hours:
            clock = lambda h: f"{int(h % 24)}:{int(h % 1 * 60):02}"
            bits.insert(0, "at any hour" if hours == [0, 24] else f"from {clock(hours[0])} to {clock(hours[1])}")
        text = [". ".join(b[:1].upper() + b[1:] for b in bits) + "."]
        text += [row[key] for key in ("before", "past") if row[key]]
        for who, it in json.loads(row["who"]).items():
            name = "Whoever speaks" if who == "speaker" else self.names.get(who, who)
            bits = [f"{name} {it.get('does', '')}", it.get("since", ""), ", ".join(it.get("state", ()))]
            bits += [f"wants {it['wants']}"] if "wants" in it else []
            bits += [f"keeps back {it['keeps']}"] if "keeps" in it else []
            text.append(". ".join(b[:1].upper() + b[1:] for b in bits if b) + ".")
        if row["hears"]:
            text.append(f"In hearing: {row['hears']}.")
        if row["rhythm"]:
            text.append(f"Rhythm: {row['rhythm']}")
        self.page.append('<div class="moment">' + "<br>".join(html.escape(t) for t in text) + "</div>")
        self.plain += [f"  // {t}" for t in text]

    def some(self, where, *values):
        return self.db.execute(f"select * from lines where {where} order by place", values).fetchall()


def talk(book, own):
    path = lines.STORY / "talks" / f"{own}.json"
    data = lines.read(path)
    names = " and ".join(book.names.get(w, w) for w in (data.get("by", "william"), data["with"], *data.get("others", ())))
    first, last = data.get("days", ("", ""))
    book.head(4, f"Spoken in the game: {names}", f"{own}. From {first} to {last}" if first else own)
    book.moment(own)
    rows = book.some("talk=? and file=?", own, f"assets/story/talks/{own}.json")
    jumps = {}
    for part, turns in data["parts"].items():
        for turn in turns:
            for choice in turn.get("ask", ()):
                jumps[choice["say"], part] = choice.get("then")
    part = None
    for row in rows:
        if row["part"] != part and row["part"]:
            part = row["part"]
            if part != "start":
                book.part(part)
        then = jumps.get((row["text"], row["part"]))
        book.put(row, extra=f"goes on in “{then}”" if row["kind"] == "chosen" and then else "")


def scene(book, own, talks):
    db = book.db
    event = db.execute("select * from events where id=?", (own,)).fetchone()
    there = [book.names.get(r["person"], r["person"]) for r in db.execute("select person from present where event=?", (own,))]
    until = f" until {event['until']}" if event["until"] != event["date"] else ""
    book.head(3, f"{own.split('.')[-1].replace('-', ' ').capitalize()} · {event['place']}", f"{book.day(event['date'], event)}{until}. {', '.join(there)}. Grade {event['basis'] or '-'}")
    rows = book.some("scene=? and talk='' and file not like '%scenes.md' and part=''", own)
    for row in rows:
        book.put(row)
    for it in talks.get(own, ()):
        talk(book, it)
    for play in book.db.execute("select * from stages where arc=? order by begins, id", (own,)).fetchall():
        book.head(4, f"As it can be played: {play['name']}", f"{play['id']}. {book.day(play['begins'])}, {play['hour']:g} o'clock, until {play['ends']}" if play["begins"] else play["id"])
        for row in book.some("talk=? and part='stage'", play["id"]):
            book.put(row)
        for row in book.db.execute("select * from stands where stage=? order by rowid", (play["id"],)).fetchall():
            book.part(f"{book.names.get(row['person'], row['person'])} is at {row['place']} {row['x']:g}, {row['y']:g} {row['when_']}")
        said = book.some("talk=? and part='news'", play["id"])
        if said:
            book.part("What people say of it")
        for row in said:
            book.put(row)
    spelled = book.some("scene=? and file like '%scenes.md'", own)
    if spelled:
        book.head(4, "Written out, not in the game yet", spelled[0]["part"])
        for row in spelled:
            book.put(row)


def write(folder):
    folder = Path(folder)
    db = database.build(folder / "story.db")
    book = Book(db)
    arc, starts = lines.read(lines.STORY / "arc.json"), lines.read(lines.STORY / "beginnings.json")["beginnings"]
    talks, called = {}, lines.scene_of()
    for path in sorted((lines.STORY / "talks").glob("*.json"), key=lambda p: (lines.read(p).get("days", [""])[0], p.name)):
        talks.setdefault(called(lines.read(path)["arc"]), []).append(path.stem)
    book.head(1, "The Tenth Sheaf", "Everything that the game says or shows, and everything that is written for it. Sentences in the middle, ids at the side.", False)
    for what, means in STATES.items():
        book.part(f"{what}: {means}")
    book.head(2, "Three beginnings")
    for start in starts:
        who, own = book.names.get(start["who"], start["who"]), f"begin.{start['id']}"
        book.head(3, f"{start['town']}: {who}", book.day(start["date"]))
        for row in book.some("scene=? and part=''", own):
            book.put(row)
        for it in start["scenes"]:
            scene(book, f"{start['id']}.{it['id']}", talks)
        book.head(4, f"The first hour of {who}", "What he learns while he plays, without a word about keys")
        for row in book.some("scene=? and part='first hour'", own):
            book.put(row)
        for row in book.some("scene=? and part='ways'", own):
            book.put(row)
    part = 0
    for it in arc["scenes"]:
        if it["part"] != part:
            part = it["part"]
            book.head(2, f"{part}. {arc['parts'][part - 1]}")
        scene(book, it["id"], talks)
    known = {s["id"] for s in arc["scenes"]} | {f"{b['id']}.{s['id']}" for b in starts for s in b["scenes"]}
    left = [t for name, all_of in talks.items() for t in all_of if name not in known]
    for it in left:
        talk(book, it)
    book.head(2, "How it ends")
    book.head(3, "What is told at the table and after it", "Each line only for whoever has played it so")
    for row in book.some("part='account'"):
        book.put(row)
    for start in starts:
        book.head(3, f"The end for {book.names.get(start['who'], start['who'])}")
        for row in book.some("scene=? and part='ends'", f"begin.{start['id']}"):
            book.put(row)
    book.head(3, "Afterwards")
    for row in book.some("part='afterwards'"):
        book.put(row)
    book.head(2, "In the street", "What people say when somebody speaks to them or meets them")
    case = None
    for row in book.some("part='street'"):
        if row["talk"] != case:
            case = row["talk"]
            asked = db.execute("select text from lines where id=?", (f"ask.{lines.slug(case)}",)).fetchone()
            book.head(4, case.capitalize(), f"He can ask: {asked['text']}" if asked else "", False)
            book.moment(case, True)
        book.put(row)
    book.head(2, "At work")
    for it in lines.read(lines.LIFE / "callings.json"):
        book.head(3, f"{it['name']}, for {book.names.get(it['master'], it['master'])}")
        book.moment(f"work {it['id']}", True)
        for row in book.some("part='work' and talk=?", it["id"]):
            book.put(row)
    book.head(2, "Herbs, horses and what somebody lends")
    for row in book.some("kind='said' and part in ('herbs','horses','stock')"):
        book.put(row)
    book.head(2, "Law, trade and the watch, out of the program", "Braces stand for a name, a thing or a sum")
    where = None
    for row in book.some("part='program' and kind='said'"):
        if row["talk"] != where:
            where = row["talk"]
            book.head(3, where)
        book.put(row, False)
    book.head(2, "What the screen shows")
    where = None
    for row in book.some("kind='shown' and part not in ('york-people')"):
        if row["id"] in book.printed:
            continue
        name = row["part"] or row["file"].split("/")[-1].split(":")[0]
        if name != where:
            where = name
            book.head(3, name)
        book.put(row)
    book.head(2, "The people of York", "Their names are shown when somebody speaks to them")
    for row in book.some("part='york-people'"):
        book.put(row)
    rest = [row for own, row in book.lines.items() if own not in book.printed]
    if rest:
        book.head(2, "Left over")
        for row in rest:
            book.put(row)
    book.head(2, "What we claim about the time")
    topic = None
    for row in db.execute("select * from claims order by topic, id").fetchall():
        if row["topic"] != topic:
            topic = row["topic"]
            book.head(3, topic.capitalize())
        links, names = [], []
        for source in db.execute("select * from sources where claim=?", (row["id"],)):
            name = html.escape(source["name"])
            at = f", {html.escape(source['at'])}" if source["at"] else ""
            links.append((f'<a href="{html.escape(source["link"])}">{name}</a>' if source["link"] else name) + at)
            names.append(f"{source['name']}{', ' + source['at'] if source['at'] else ''} <{source['link']}>")
        book.page.append(f'<p class="l" id="claim.{row["id"]}"><span><b>{row["grade"]}</b> {html.escape(row["text"])} <span class="tag">{"; ".join(links)}</span></span><a href="#claim.{row["id"]}">{row["id"]}</a></p>')
        book.plain.append(f"  {row['grade']} {row['text']} ({'; '.join(names)})   [{row['id']}]")
    toc = "".join(f'<a href="#{own}" style="padding-left:{(level - 2) * 12}px{";color:var(--gold);margin-top:10px" if level == 2 else ""}">{html.escape(t)}</a>' for level, own, t in book.toc if level < 4)
    page = f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>The Tenth Sheaf</title><style>{STYLE}</style><nav>{toc}</nav><main>{"".join(book.page)}</main></html>'
    (folder / "book.html").write_text(page, encoding="utf-8")
    (folder / "book.txt").write_text("\n".join(book.plain) + "\n", encoding="utf-8")
    return db, book


def main():
    db, book = write(sys.argv[1])
    print(f"{len(book.printed)} of {len(book.lines)} lines, {len(book.toc)} headings, in {sys.argv[1]}")
    sys.exit(len(book.printed) != len(book.lines))


if __name__ == "__main__":
    main()
