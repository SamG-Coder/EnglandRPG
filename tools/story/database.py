"""One database of the whole story, built from the files in assets/story and
assets/life. The files stay the source, and nobody edits the database.

    python tools/story/database.py OUT.db

People with what they are and own, places, every day of the calendar with its sun,
events with who was there, objects with their owners, promises, debts, offices, who
knows which secret since when, all claims about the time with their sources, every
line with its circumstances, and which claim covers which word. What holds has a
first and a last day. A condition is a decision of the player as in arc.json.
"""

import json
import math
import sqlite3
import sys
from pathlib import Path

import lines

TABLES = """
create table people(id text primary key, name text, called text, sex text, town text, house text, place_in_house text,
 born int, died text, dies_if text, work text, speaks text, wants text, knows text, reads int, basis text);
create table kin(person text, relation text, other text);
create table houses(id text primary key, row text, kind text, oxgangs real, rent int, lived_in int, arrears int, beasts text, note text, basis text);
create table places(id text, name text, town text, x real, y real, does text, basis text);
create table days(date text primary key, weekday text, feast text, sunrise real, sunset real, moon text);
create table events(id text primary key, date text, until text, place text, what text, basis text, source text, latitude real, sunrise real, sunset real);
create table been(person text, place text, truly int);
create table miles(place text primary key, from_wharram real);
create table present(event text, person text);
create table rounds(person text, day text, hour real, place text, town text);
create table objects(id text primary key, name text, words text, basis text);
create table owners(object text, person text, "from" text, "to" text, needs text);
create table offices(person text, office text, "from" text, "to" text, words text);
create table promises(id text primary key, asked_by text, for_what text, made text, tested text);
create table debts(id text primary key, person text, creditor text, farthings int, "from" text, "to" text, words text, basis text);
create table secrets(id text primary key, text text, words text);
create table knows(secret text, person text, "from" text, needs text);
create table burials(person text, date text);
create table stages(id text primary key, arc text, name text, begins text, hour real, ends text, over text, missed text);
create table stands(stage text, place text, person text, x real, y real, when_ text);
create table claims(id text primary key, topic text, text text, grade text, "from" text, "to" text, place text, hold text, sum text);
create table sources(claim text, name text, link text, at text);
create table covers(word text, claim text);
create table too_young(word text, claim text);
create table moments(talk text primary key, day text, hours text, called text, place text, weather text, before text, past text, hears text, who text, rhythm text, read text, street int);
create table lines(id text primary key, text text, kind text, speaker text, listener text, scene text, talk text, part text,
 "from" text, "to" text, needs text, in_game int, file text, place int);
"""
NEW_YEAR_FEASTS = {"12-25": "Christmas Day", "01-06": "Epiphany"}


def julian(date):
    year, month, day = map(int, date.split("-"))
    a = (14 - month) // 12
    y, m = year + 4800 - a, month + 12 * a - 3
    return day + (153 * m + 2) // 5 + 365 * y + y // 4 - 32083


def iso(number):
    c = number + 32082
    d = (4 * c + 3) // 1461
    e = c - 1461 * d // 4
    m = (5 * e + 2) // 153
    return f"{d - 4800 + m // 10:04}-{m + 3 - 12 * (m // 10):02}-{e - (153 * m + 2) // 5 + 1:02}"


HOME = 54.07


def latitude(place, facts):
    """How far north a place is, in degrees. Whatever is not listed is in Yorkshire."""
    return next((it["degrees"] for it in facts["latitudes"] if any(w in place.lower() for w in it["words"])), HOME)


def sun(number, latitude=HOME):
    """Rise and set in hours of the sun, with the light bent by the air."""
    n = number - 2451545.0
    g = math.radians((357.528 + 0.9856003 * n) % 360)
    way = math.radians((280.460 + 0.9856474 * n + 1.915 * math.sin(g) + 0.020 * math.sin(2 * g)) % 360)
    tilt = math.radians(23.439 + 0.013 * (2000 - 1369) / 100)
    down = math.asin(math.sin(tilt) * math.sin(way))
    lat = math.radians(latitude)
    half = (math.sin(math.radians(-0.833)) - math.sin(lat) * math.sin(down)) / (math.cos(lat) * math.cos(down))
    hours = math.degrees(math.acos(max(-1, min(1, half)))) / 15
    return 12 - hours, 12 + hours


def moon(number):
    age = (number - 2451550.1) % 29.530588853
    names = ("new", "waxing", "half", "waxing", "full", "waning", "half", "waning")
    return names[int(age / 29.530588853 * 8 + 0.5) % 8]


def feast(date, easter, fixed, moving):
    month_day = date[5:]
    return fixed.get(month_day) or NEW_YEAR_FEASTS.get(month_day) or moving.get(str(julian(date) - easter[date[:4]]), "")


def easter(year):
    moon_ = (19 * (year % 19) + 15) % 30
    ahead = (2 * (year % 4) + 4 * (year % 7) - moon_ + 34) % 7
    day = moon_ + ahead + 114
    return f"{year:04}-{day // 31:02}-{day % 31 + 1:02}"


def fill(db):
    read = lines.read
    arc, work = read(lines.STORY / "arc.json"), read(lines.STORY / "work.json")
    facts, moments = read(lines.STORY / "facts.json"), read(lines.STORY / "moments.json")
    register, claims = read(lines.STORY / "residents.json"), {"claims": []}
    if (lines.STORY / "claims.json").exists():
        claims = read(lines.STORY / "claims.json")
    put = lambda table, *values: db.execute(f"insert into {table} values({','.join('?' * len(values))})", values)
    dies = {}
    for scene in arc["scenes"]:
        for who in scene.get("dies", ()):
            dies[who] = (scene.get("until", scene["date"]), json.dumps(scene.get("if", [])))
    dies |= {it["who"]: (it["date"], "[]") for it in facts["deaths"]}
    for who, one in lines.people().items():
        fate = one.get("fate_1369", {})
        died, needs = dies.get(who, (fate.get("date") if fate.get("outcome") == "dies" else None, "[]"))
        born = 1368 - one["age"] if "age" in one else None
        put("people", who, one.get("name"), one.get("called"), one.get("sex"), one["town"], one.get("house"), one.get("place_in_house"), born, died, needs, "; ".join(one.get("work", ())), one.get("speaks"), one.get("wants"), one.get("knows"), int(bool(one.get("reads"))), one.get("basis"))
        for relation, other in (one.get("kin") or {}).items():
            for it in other if isinstance(other, list) else [other]:
                put("kin", who, relation, it)
    for house in register["houses"]:
        put("houses", house["id"], house["row"], house["kind"], house["oxgangs"], house["rent_farthings"], int(house["lived_in"]), house.get("arrears_farthings", 0), json.dumps(house.get("beasts", {})), house.get("note"), house.get("basis"))
    for name, town in (("places", "Wharram Percy"), ("york-places", "York"), ("stamford-places", "Stamford Bridge")):
        for place in read(lines.LIFE / f"{name}.json").get("places", ()):
            at = place.get("at") or (None, None)
            put("places", place["id"], place.get("name"), town, at[0], at[1], place.get("does"), place.get("basis"))
    fixed, moving = work["calendar"]["fixed"], work["calendar"]["from_easter"]
    easters = {str(y): julian(easter(y)) for y in range(1365, 1372)}
    moving = {**moving, "0": "Easter Sunday", "49": "Whit Sunday", "-46": "Ash Wednesday", "-7": "Palm Sunday"}
    for number in range(julian("1365-10-01"), julian("1371-01-01")):
        date, (rise, down) = iso(number), sun(number)
        put("days", date, ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")[number % 7], feast(date, easters, fixed, moving), round(rise, 2), round(down, 2), moon(number))
    def event(own, scene):
        north = latitude(scene["place"], facts)
        light = [round(h, 2) for h in sun(julian(scene["date"]), north)]
        put("events", own, scene["date"], scene.get("until", scene["date"]), scene["place"], scene["what"], scene.get("basis"), scene.get("source"), north, *light)

    for it in facts["been"]:
        for truly, all_of in ((1, it["at"]), (0, it.get("says", ()))):
            for place in all_of:
                put("been", it["who"], place, truly)
    for place, far in facts["miles"].items():
        put("miles", place, far)
    for scene in arc["scenes"]:
        event(scene["id"], scene)
        for who in scene["people"]:
            put("present", scene["id"], who)
    for start in read(lines.STORY / "beginnings.json")["beginnings"]:
        for scene in start["scenes"]:
            own = f"{start['id']}.{scene['id']}"
            event(own, scene)
            for who in scene["people"]:
                put("present", own, who)
    for path in sorted((lines.STORY / "scenes").glob("*.json")):
        play = read(path)
        day, hour = play.get("when", (None, None))
        put("stages", play["id"], play["arc"], play["name"], day, hour, play.get("until", day), json.dumps(play["over"]), json.dumps(play.get("missed")))
        for it in play["stands"]:
            when = " ".join(f"{k} {json.dumps(it[k])}" for k in ("days", "hours", "after", "before", "if") if k in it)
            for who, (at, _) in it["who"].items():
                put("stands", play["id"], it["place"], who, *at, when)
    for name, town in (("rounds", "Wharram Percy"), ("york-rounds", "York")):
        book = read(lines.LIFE / f"{name}.json")
        legs = {day["id"]: day for day in book["days"]}
        for one in book["rounds"]:
            for kind in ("work", "rest"):
                for leg in legs.get(one.get(kind), {}).get("legs", ()):
                    if isinstance(leg.get("from"), (int, float)):
                        to = leg["to"] if isinstance(leg["to"], str) else ", ".join(map(str, leg["to"]))
                        put("rounds", one["who"], kind, leg["from"], to, town)
    for it in facts["objects"]:
        put("objects", it["id"], it["name"], json.dumps(it["words"]), it["basis"])
        for own in it["owners"]:
            put("owners", it["id"], own["who"], own["from"], own.get("to"), json.dumps(own.get("if", [])))
    for it in facts["offices"]:
        put("offices", it["who"], it["office"], it["from"], it.get("to"), json.dumps(it["words"]))
    for own, it in arc["promises"].items():
        put("promises", own, it["asks"], it["for"], "asking", it["tested"])
    for it in facts["debts"]:
        put("debts", it["id"], it["who"], it["to"], it["farthings"], it["from"], it.get("to_day"), json.dumps(it["words"]), it["basis"])
    for own, it in arc["facts"].items():
        put("secrets", own, it["text"], json.dumps(facts["secrets"].get(own, [])))
        for who in it["known"]:
            if not any(own == one["secret"] and who == one["who"] for one in facts["learns"]):
                put("knows", own, who, it["from"], "[]")
    for it in facts["learns"]:
        put("knows", it["secret"], it["who"], it["date"], "[]")
    for scene in arc["scenes"]:
        for secret, _, to in scene.get("tells", None) or ():
            put("knows", secret, to, scene["date"], json.dumps(scene.get("if", [])))
        for option in scene.get("choice", {}).get("options", ()):
            for secret, _, to in option.get("tells", ()):
                put("knows", secret, to, scene["date"], json.dumps([f"{k}={v}" for k, v in option.get("sets", {}).items()]))
    for it in facts["burials"]:
        put("burials", it["who"], it["date"])
    for it in claims["claims"]:
        put("claims", it["id"], it["topic"], it["text"], it["grade"], it.get("from"), it.get("to"), it.get("where"), it.get("hold"), json.dumps(it["sum"]) if it.get("sum") else None)
        for source in it.get("sources", ()):
            put("sources", it["id"], source["name"], source.get("link", ""), source.get("at", ""))
        for word in it.get("covers", ()):
            put("covers", word.lower(), it["id"])
        for word in it.get("too_young", ()):
            put("too_young", word.lower(), it["id"])
    for table, street in (("talks", 0), ("street", 1)):
        for own, it in moments[table].items():
            put("moments", own, it.get("day"), json.dumps(it.get("hours")), it.get("called"), it.get("place"), it.get("weather"), it.get("before"), it.get("past"), it.get("hears"), json.dumps(it.get("who", {})), it.get("rhythm"), it.get("read"), street)
    for n, line in enumerate(lines.everything()):
        put("lines", line.id, line.text, line.kind, line.speaker, line.listener, line.scene, line.talk, line.part, line.begins or None, line.ends or None, json.dumps(line.needs), int(line.in_game), line.file, n)


def build(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript(TABLES)
    fill(db)
    db.commit()
    return db


def main():
    db = build(sys.argv[1])
    for (name,) in db.execute("select name from sqlite_master where type='table' order by name").fetchall():
        print(f"{db.execute(f'select count(*) from {name}').fetchone()[0]:7} {name}")
    today = db.execute("select * from days where date='1368-09-04'").fetchone()
    print(dict(today))


if __name__ == "__main__":
    main()
