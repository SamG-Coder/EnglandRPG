"""Whether what somebody says about light and places fits: the length of a day, the
moon, and where he has been. Part of review.py."""

import json
import re

#: The day of the year with the least or the most light, by a word.
LENGTHS = [(re.compile(r"\bshortest\b(?! way)", re.I), min), (re.compile(r"\blongest\b(?! way)", re.I), max)]
MOONS = [(re.compile(r"\bfull moon\b", re.I), ("full",)), (re.compile(r"\b(?:new moon|no moon|without a moon|moonless)\b", re.I), ("new",))]
#: Minutes by which such a word may be wrong.
MINUTES = 2
WAS = r"\bI(?:'ve| have|'d| had)?(?: only| never| ever| once| still| just)*(?: (?:been|was|went|came|come|walked|worked|lived|stood|got(?! to)|left|rode|sailed|used to \w+))\b[^.?!]*?"
FARTHEST = re.compile(r"\b(?:never|not) (?:been )?(?:any )?(?:further|farther) than (?P<a>[A-Z]\w+)|\bonly (?:ever )?been to (?P<b>[A-Z]\w+)", re.I)


def light(db, found):
    """Words about the longest day, the shortest day and the moon, against the sky of
    that day at that place."""
    from database import julian, moon, sun

    dated = """select l.*, e.latitude from lines l left join events e on e.id=l.scene where l."from" like '____-__-__'"""
    for row in db.execute(dated).fetchall():
        day = julian(row["from"])
        for says, best in LENGTHS:
            if (m := says.search(row["text"])) and re.search(r"\b(day|year|night)\b", row["text"], re.I):
                long = lambda n: (lambda r: r[1] - r[0])(sun(n, row["latitude"] or 54.07))
                year = [long(day + k) for k in range(-182, 183)]
                off = abs(long(day) - best(year)) * 60
                if off > MINUTES:
                    found.add("the light", row["id"], f"“{m[0]}”, but the day is {off:.0f} minutes off that")
        for says, faces in MOONS:
            if (m := says.search(row["text"])) and moon(day) not in faces:
                found.add("the light", row["id"], f"“{m[0]}”, but the moon is {moon(day)}")
    for row in db.execute("select * from moments where day is not null and street=0").fetchall():
        event = db.execute("select e.* from events e join lines l on l.scene=e.id where l.talk=? limit 1", (row["talk"],)).fetchone()
        rise, down = sun(julian(row["day"]), event["latitude"] if event else 54.07)
        first, last = json.loads(row["hours"])
        for says, at in ((r"\bat sunset|sun has just gone", down), (r"\bat sunrise", rise)):
            if (m := re.search(says, row["called"] or "")) and not first - 0.75 <= at <= last + 0.75:
                found.add("the light", f"talk.{row['talk']}.start.1", f"“{m[0]}” is at {at:.1f}, and they speak from {first:g} to {last:g}")
        for says, faces in MOONS:
            if (m := says.search(row["weather"] or "")) and moon(julian(row["day"])) not in faces:
                found.add("the light", f"talk.{row['talk']}.start.1", f"“{m[0]}”, but the moon is {moon(julian(row['day']))}")


def been(db, found):
    """Whoever tells where he was has been there, or has a reason to say so."""
    far = {r["place"]: r["from_wharram"] for r in db.execute("select * from miles")}
    says = re.compile(WAS + rf"\b({'|'.join(far)})\b")
    for row in db.execute("select * from lines where kind in ('said','chosen') and speaker<>''").fetchall():
        places = {r["place"]: r["truly"] for r in db.execute("select * from been where person=?", (row["speaker"],))}
        if not places:
            continue
        for m in says.finditer(row["text"]):
            if "never" not in m[0] and m[1] not in places:
                found.add("where he has been", row["id"], f"{row['speaker']} speaks of {m[1]} as if he had been there")
        if m := FARTHEST.search(row["text"]):
            limit = (m["a"] or m["b"]).capitalize()
            beyond = [p for p in places if far.get(p, 0) > far.get(limit, 0) + 1 or m["b"] and p != limit]
            if limit in far and beyond:
                found.add("where he has been", row["id"], f"“{m[0]}”, but he has been, or says that he has been, at {', '.join(beyond)}")
