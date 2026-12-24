"""What a day's work buys in Wharram Percy, September 1368 to November 1369.

    python tools/story/ledger.py             all answers, exit code 1 if a rule is broken
    python tools/story/ledger.py --check     only the rules
    python tools/story/ledger.py --mutate    prove that each rule catches its fault
    --spine FILE                             compare the people with the table in the spine as well

It reads assets/story/work.json. No wage and no price stands in this file.
Money is whole farthings and shares are fractions. A player's year is lived day
by day: Sundays and feasts are free, rain takes its share of the rest, and on a
day without an employer's food he pays for his own.
"""

import copy
import json
import re
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "assets" / "story"
DAYS = "Mon Tue Wed Thu Fri Sat Sun".split()
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
MICHAELMAS = "1368-09-29"
ALONE = ("reap", "bind", "thresh", "dough")


# --- the calendar of the time


def number(iso):
    """Julian day number of a date in the calendar in use at the time."""
    y, m, d = (int(v) for v in iso.split("-"))
    a = (14 - m) // 12
    y, m = y + 4800 - a, m + 12 * a - 3
    return d + (153 * m + 2) // 5 + 365 * y + y // 4 - 32083


def date(n):
    c = n + 32082
    d = (4 * c + 3) // 1461
    e = c - 1461 * d // 4
    m = (5 * e + 2) // 153
    return f"{d - 4800 + m // 10}-{m + 3 - 12 * (m // 10):02}-{e - (153 * m + 2) // 5 + 1:02}"


def say(n):
    """Sat 9 Sep 1368"""
    y, m, d = date(n).split("-")
    return f"{DAYS[n % 7]} {int(d)} {MONTHS[int(m) - 1]} {y}"


def easter(year):
    d = (19 * (year % 19) + 15) % 30
    e = (2 * (year % 4) + 4 * (year % 7) - d + 34) % 7
    return number(f"{year}-{(d + e + 114) // 31:02}-{(d + e + 114) % 31 + 1:02}")


def feasts(work):
    """Every day but Sunday on which nobody works."""
    book, found = work["calendar"], {}
    for year in range(int(work["from"][:4]), int(work["to"][:4]) + 1):
        for day, name in book["fixed"].items():
            found[number(f"{year}-{day}")] = name
        for shift, name in book["from_easter"].items():
            found[easter(year) + int(shift)] = name
        for a, b, name in book["closed"]:
            for n in range(number(f"{year}-{a}"), number(f"{year + (b < a)}-{b}") + 1):
                found.setdefault(n, name)
    return found


def working(work, first, last):
    """The days from first to last on which people work."""
    holy = feasts(work)
    return [n for n in range(first, last + 1) if n % 7 != 6 and n not in holy]


def due(i, share):
    """Does the i-th day fall to this share? One in two is every other day, from the first."""
    p, q = share
    return (i * p + q // 2) // q > ((i - 1) * p + q // 2) // q


def rains(i, share):
    """Is the i-th working day lost to rain?

    Steps of the golden section spread the wet days evenly and keep them out of
    step with every second day. A day that is wet at a small share is wet at a
    larger one as well.
    """
    p, q = share
    return i * 89 % 144 * q < 144 * p


# --- money


def coin(v):
    """Farthings as people said them."""
    if v < 0:
        return "owes " + coin(-v)
    pence, rest = divmod(int(v), 4)
    text = ["", "¼", "½", "¾"][rest]
    shillings, pence = divmod(pence, 12)
    text = f"{pence or ''}{text}" if text else str(pence)
    pounds, shillings = divmod(shillings, 20) if shillings >= 40 else (0, shillings)
    parts = [f"£{pounds}" if pounds else "", f"{shillings}s" if shillings else "", f"{text}d" if text != "0" else ""]
    return " ".join(part for part in parts if part) or "0d"


def part(share):
    return "{} in {}".format(*share)


def day_pay(job):
    """Coin for one whole day, as far as there is enough of the work."""
    return int(job["pay_farthings"] * min(Fraction(*job["per_day"]), job["offered"]))


def full_day(job, food):
    """Coin with food for a day filled with this work, to hold against the records."""
    return job["pay_farthings"] * Fraction(*job["per_day"]) - (0 if job["food"] else food)


def find(work, kind, name):
    return next(row for row in work[kind] if row["id"] == name)


def open_on(job, n):
    if job.get("weekdays") and DAYS[n % 7] not in job["weekdays"]:
        return False
    return any(number(a) <= n <= number(b) for a, b in job["when"])


# --- a player's days


def live(work, who, last, lost=None, goal=None, only=None, purse=None, own=True):
    """Live from the morning after he comes home to the evening of the last day.

    `goal` stops when the purse holds that much. `only` names the one job he
    takes, and then he starts on its first day. `own` keeps back the days for
    his mother's land and the office, on which the house feeds him.
    """
    man, start = work["players"][who], work["players"]["start"]
    lost = lost or work["rain"]["lost"]
    food, autumn = work["food"]["day_farthings"], number(MICHAELMAS)
    purse = start["purse_farthings"] if purse is None else purse
    first, last = number(start["date"]) + 1, number(last)
    if only:
        first = max(first, min(number(a) for a, _ in find(work, "jobs", only)["when"]))
    open_days = set(working(work, first, last))
    i = after = 0
    done, weeks = Counter(), Counter()
    for n in range(first, last + 1):
        job, at_home = None, False
        if n in open_days:
            i += 1
            if own and n > autumn:
                after += 1
                at_home = due(after, man["from_michaelmas_own_work"])
            if due(i, man["works"]) and not at_home:
                job = choose(work, man, n, rains(i, lost), only, weeks)
        if job:
            purse += day_pay(job)
            done[job["id"]] += 1
            weeks[job["id"], n // 7] += 1
        if not at_home and not (job and job["food"]):
            purse -= food
        if only is None:
            purse -= man["evening_farthings"] + (0 if n in open_days else man["holiday_farthings"])
            purse -= sum(cost for day, cost, _ in man["spends"] if number(day) == n)
        if goal is not None and purse >= goal:
            return {"purse": purse, "days": done, "on": n}
    return {"purse": purse, "days": done, "on": None}


def choose(work, man, n, wet, only, weeks):
    """What he does for wages today, if there is anything."""
    food = work["food"]["day_farthings"]
    usual = only or (man["picks"] if man["picks"] != "best" and open_on(find(work, "jobs", man["picks"]), n) else None)
    offers = [
        j
        for j in work["jobs"]
        if open_on(j, n)
        and (usual is None or j["id"] == usual)
        and j["beginner"]
        and not j.get("night")
        and (j["indoors"] or not wet)
        and weeks[j["id"], n // 7] < j.get("per_week", 7)
    ]
    return max(offers, key=lambda j: day_pay(j) + food * j["food"], default=None)


def eve(iso):
    return date(number(iso) - 1)


# --- the answers


def head(text):
    print(f"\n{text}\n" + "-" * len(text))


def tell_calendar(work):
    head("Days")
    first, last, autumn = number(work["from"]), number(work["to"]), number(MICHAELMAS)
    days, holy, share = working(work, first + 1, last - 1), feasts(work), work["rain"]["lost"]
    wet = sum(rains(i, share) for i in range(1, len(days) + 1))
    print(f"{len(days)} working days between {say(first)} and {say(last)}, {wet} of them lost to rain")
    print(f"rain takes {part(share)}, tested with " + " and ".join(part(t) for t in work["rain"]["tests"]))
    free = [say(n)[:-9] for n in range(first + 1, autumn) if n in holy]
    print(f"{sum(n < autumn for n in days)} of them before {say(autumn)}. Feasts until then: {', '.join(free)}")


def by_month(work):
    """For each month the jobs a beginner can have by day.

    A day counts as served if one of them, open all week, brings him his food
    and as much again.
    """
    found, food = {}, work["food"]["day_farthings"]
    for n in working(work, number(work["from"]) + 1, number(work["to"]) - 1):
        row = found.setdefault(date(n)[:7], [0, 0, {}])
        here = [j for j in work["jobs"] if open_on(j, n) and j["beginner"] and not j.get("night")]
        row[0] += 1
        row[1] += any(day_pay(j) + food * j["food"] >= 2 * food and "per_week" not in j for j in here)
        row[2].update({j["id"]: day_pay(j) for j in here})
    return found


def tell_months(work):
    head("Work through the year, by day, for a man without a special skill")
    for month, (days, served, jobs) in by_month(work).items():
        best = sorted(jobs, key=lambda k: -jobs[k])
        print(f"{MONTHS[int(month[5:]) - 1]} {month[:4]}  {served:2d} of {days:2d} days  best {coin(max(jobs.values(), default=0)):>3s}  {', '.join(best)}")


def tell_wages(work):
    head("Pay for a full day, held against the records (coin, with food)")
    food = work["food"]["day_farthings"]
    for j in work["jobs"]:
        r, v = work["wage_records"][j["kind"]], full_day(j, food)
        verdict = "above the evidence" if v > r["high"] else "below it" if v < r["low"] else "inside"
        print(f"{j['id']:10s} {coin(v):>4s}   recorded {coin(r['low']):>3s} to {coin(r['high']):>4s}   {verdict}   {(j.get('basis') or '?')[0]}")
    above = [j["id"] for j in work["jobs"] if full_day(j, food) > work["wage_records"][j["kind"]]["high"]]
    print(f"Paid above the evidence: {', '.join(above) or 'none'}")


def on_offer(sword, n):
    """The first day from here on when somebody will sell it."""
    days = [max(n, number(a)) for a, b in sword["when"] if number(b) >= n]
    return min(days) if days else None


def tell_swords(work):
    base, tests = work["rain"]["lost"], work["rain"]["tests"]
    man, start = work["players"]["careful"], work["players"]["start"]
    head(f"Swords in days of work, after food, rain {part(base)}")
    print("First the days worked at one job alone, from an empty purse and the first day of that job. A dash means that")
    print("the season ends too early, or that the work never brings more than his food.")
    print("Then the first day on which the careful man has the money and somebody sells the sword. He starts with")
    print(f"{coin(start['purse_farthings'])}. After Michaelmas {part(man['from_michaelmas_own_work'])} of his days is his own, in the last column none.")
    print(f"{'':9s} {'price':>7s} " + "".join(f"{j:>7s}" for j in ALONE) + "   " + "".join(f"{w:17s}" for w in ("can have it", *(f"rain {part(t)}" for t in tests))) + "wages only")
    for s in work["swords"]:
        for price in s["price_farthings"]:
            days = [live(work, "careful", eve("1369-08-01"), goal=price, only=job, purse=0, own=False) for job in ALONE]
            cells = "".join(f"{r['days'][job] if r['on'] else '-':>7}" for job, r in zip(ALONE, days))
            when = []
            for share, own in ((base, True), *((t, True) for t in tests), (base, False)):
                got = live(work, "careful", eve(work["to"]), lost=share, goal=price, own=own)["on"]
                day = on_offer(s, got) if got else None
                when.append(say(day) if day else "never")
            print(f"{s['id']:9s} {coin(price):>7s} {cells}   " + "".join(f"{w:17s}" for w in when).rstrip())


def pull(sword, work):
    """Moment of the weight about the hand behind the cross, against the sword in the game."""
    grip = -next(x for name, _, x in sword["parts"] if name.startswith("grip"))
    return sword["mass_kg"] * (sword["balance_m"] + grip)


def in_game(work):
    return next(s for s in work["swords"] if s.get("in_game"))


def tell_iron(work):
    head("The swords as things")
    iron, now = work["metal"]["iron_farthings_per_kg"], in_game(work)
    for s in work["swords"]:
        mass, balance = from_parts(s)
        print(
            f"{s['id']:9s} {s['mass_kg']:.3f} kg  {s['length_m']:.3f} m  balance {s['balance_m']:.3f} m from the cross "
            f"(parts give {mass:.3f} kg, {balance:.3f} m)  pull on the wrist {100 * pull(s, work) / pull(now, work):3.0f}  "
            f"iron at most {coin(-(-s['mass_kg'] * iron // 1))}  mending {coin(sum(c for _, c in s['mend']))}"
        )
    print("The pull is the weight times the distance from the hand. The sword in the game now is 100.")


def tell_michaelmas(work):
    head("What he owns on the morning of " + say(number(MICHAELMAS)))
    shares = [work["rain"]["lost"], *work["rain"]["tests"]]
    print(f"{'rain':24s}" + "".join(f"{part(s):>14s}" for s in shares))
    for who in ("careful", "careless"):
        ends = [live(work, who, eve(MICHAELMAS), lost=s) for s in shares]
        print(f"{who:24s}" + "".join(f"{coin(e['purse']):>14s}" for e in ends))
        print("   days worked at " + ", ".join(f"{j} {k}" for j, k in ends[0]["days"].items()))
    gives, asks = in_game(work)["price_farthings"]
    left = live(work, "careful", eve(MICHAELMAS))["purse"] - asks
    print(f"Whoever kept his sword has that as well. The smith would give {coin(gives)} for it.")
    print(f"A careful man who gave that money away and bought the sword back for {coin(asks)} has {coin(left)} left.")


def tell_arrears(work):
    debt, man = find(work, "debts", "arrears"), work["players"]["careful"]
    head(f"His mother's arrears, {coin(debt['farthings'])}")
    best = max(r["high"] for r in work["wage_records"].values())
    for day in debt["due"]:
        every, some = (live(work, "careful", eve(day), own=o)["purse"] for o in (False, True))
        less = f", or {coin(some)} if {part(man['from_michaelmas_own_work'])} of his days after Michaelmas is his own" if some != every else ""
        days = len(working(work, number(work["from"]) + 1, number(day) - 1))
        verdict = "Enough" if days * best >= debt["farthings"] else "Still short"
        print(f"{say(number(day))}: the careful man has {coin(every)}, {100 * every // debt['farthings']}% of it{less}")
        print(f"   {days} working days without rain or food at {coin(best)}, the highest day's pay in any record, are {coin(days * best)}. {verdict}")
    when = live(work, "careful", eve(work["to"]), goal=debt["farthings"], own=False)["on"]
    print(f"Every possible day for wages and nothing bought: {say(when) if when else 'not within the story'}. The rent of the new year is not in that.")


def tell_bills(work):
    head("What the story asks him to pay, out of wages alone")
    man, adams = work["players"]["careful"], work["players"]["start"]["adams_farthings"]
    print(f"The careful man, with {part(man['from_michaelmas_own_work'])} of his days for himself after Michaelmas and with every day for wages. The third")
    print(f"column adds the {coin(adams)} of Adam's pay to the first, in case they are not spent. Each bill stands alone.")
    print(f"{'':10s}  {'asked':>6s} {'half':>9s}     {'every':>9s}     {'Adam':>9s}")
    for b in work["bills"]:
        some, every = (live(work, "careful", eve(b["date"]), own=o)["purse"] for o in (True, False))
        cells = "".join(f"{coin(v):>9s} {'yes' if v >= b['farthings'] else 'NO':3s} " for v in (some, every, some + adams))
        print(f"{b['date']}  {coin(b['farthings']):>6s} {cells} {b['what']}")


def loaf(work, quarter):
    """Weight of the farthing loaf in grams when a quarter of wheat costs this much."""
    b = work["bread"]
    white = Fraction(b["white_loaf_shillings_times_price"] * 4, quarter)
    return (white + b["coarser_by_shillings"]) * Fraction(*b["whole_wheat_factor"]) * b["shilling_weight_mg"] / 1000


def tell_1369(work):
    head("The same wages at the prices of autumn 1369")
    was, now = (work["bread"]["quarter_farthings"][y] for y in ("1368", "1369"))
    reap, late, common = (day_pay(find(work, "jobs", k)) for k in ("reap", "reap-1369", "thresh"))
    print(f"a quarter of wheat {coin(was)} and {coin(now)}, the farthing loaf {int(loaf(work, was))} g and {int(loaf(work, now))} g")
    for name, a, b in (("ordinary work", common, common), ("harvest", reap, late)):
        print(f"{name}: {coin(a)} bought {float(a * loaf(work, was) / 1000):.1f} kg of bread, {coin(b)} buys {float(b * loaf(work, now) / 1000):.1f} kg")
        print(f"   days for a quarter of wheat: {float(Fraction(was, a)):.0f}, then {float(Fraction(now, b)):.0f}")
    p, q = work["food"]["grain_share"]
    food = work["food"]["day_farthings"]
    dear = food * (1 + Fraction(p, q) * (Fraction(now, was) - 1))
    print(f"a day's food goes from {coin(food)} to about {float(dear / 4):.1f}d, if {p} parts in {q} of it are bread and ale")
    s = in_game(work)["price_farthings"][1]
    print(f"a sword at {coin(s)} is worth {float(Fraction(8 * s, was)):.1f} bushels of wheat, then {float(Fraction(8 * s, now)):.1f}")


def tell_barn(work):
    b = work["barn"]
    head("Two carts at the tithe barn")
    load = b["carts"] * b["quarters_per_cart"]
    was, now = (work["bread"]["quarter_farthings"][y] for y in ("1368", "1369"))
    print(f"{b['quarters']} quarters are worth {coin(b['quarters'] * was)} at the prices of 1368 and {coin(b['quarters'] * now)} in autumn 1369")
    print(f"{b['carts']} carts take {load} quarters, worth {coin(load * now)}. That is one part in {b['quarters'] // load}")
    print(f"threshing it takes {load * Fraction(*b['days_to_thresh_a_quarter'])} men's days, the whole barn {b['quarters'] * Fraction(*b['days_to_thresh_a_quarter'])}")


def slice_sums(work):
    """What he has earned by the feast, and what is left after sword and supper."""
    s = work["first_slice"]
    earned = s["purse_farthings"] + day_pay(find(work, "jobs", s["job"])) * len(s["days"])
    return earned, earned - s["price_farthings"], earned - s["price_farthings"] - work["food"]["day_farthings"]


def tell_slice(work):
    s, b = work["first_slice"], work["bread"]
    head("The first playable slice")
    earned, left, last = slice_sums(work)
    pay = coin(day_pay(find(work, "jobs", s["job"])))
    print(f"{coin(s['purse_farthings'])} and {len(s['days'])} days at {pay} with food make {coin(earned)} by the evening of {say(number(s['days'][-1][0]))}")
    print(f"The sword costs {coin(s['price_farthings'])} on {say(number(s['handover']))}. {coin(left)} is left, and {coin(last)} after that day's food")
    reap = live(work, "careful", eve(MICHAELMAS), goal=s["price_farthings"], only="reap", own=False)
    print(f"With reaping it would be {reap['days']['reap']} days, by the evening of {say(reap['on'])}")
    grams = b["dough_grams"] * Fraction(*b["baked_from_dough"])
    print(f"One trough makes {float(grams / 1000):.1f} kg of bread, worth {float(grams / loaf(work, b['quarter_farthings']['1368'])):.1f} farthing loaves")


# --- the rules


def from_parts(sword):
    mass = sum(m for _, m, _ in sword["parts"])
    return mass, sum(m * x for _, m, x in sword["parts"]) / mass


def entries(work):
    """Everything that has to say where it comes from."""
    for kind in ("jobs", "swords", "goods", "law", "debts"):
        for row in work[kind]:
            yield f"{kind.rstrip('s')} {row['id']}", row
    for name, row in work["wage_records"].items():
        yield f"wage record {name}", row
    for name in ("calendar", "rain", "food", "metal", "bread", "barn", "first_slice"):
        yield name, work[name]


NEEDED = {
    "jobs": "id name months when hires place hours pay_farthings unit per_day offered food needs hands wrong changes hold kind",
    "swords": "id name offers place when price_farthings mass_kg length_m balance_m parts condition flaw find mend hold numbers",
    "goods": "id name unit price_farthings when hold",
    "law": "id name when where risk then hold",
}
UNITS = {"day", "acre", "sheep", "piece", "errand"}


def rule_fields(work):
    """Every entry is whole, and those the answers count with are there."""
    s = work["first_slice"]
    wanted = [("jobs", j) for j in (*ALONE, "reap-1369", s["job"])] + [("swords", s["sword"]), ("debts", "arrears")]
    for kind, name in wanted:
        if not any(row.get("id") == name for row in work[kind]):
            yield f"{kind}: '{name}' is missing, and the ledger counts with it"
    for kind, names in NEEDED.items():
        ids = Counter(row.get("id") for row in work[kind])
        for row in work[kind]:
            missing = [k for k in names.split() if k not in row or row[k] in ("", None, [], {})]
            if missing:
                yield f"{kind} {row.get('id')}: nothing under {', '.join(missing)}"
            if ids[row.get("id")] > 1:
                yield f"{kind} {row['id']}: there twice"
            sums = row.get("price_farthings", row.get("pay_farthings"))
            for v in sums if isinstance(sums, list) else [sums] if sums is not None else []:
                if type(v) is not int or v < 1:
                    yield f"{kind} {row['id']}: {v} is no sum in whole farthings"
            if isinstance(sums, list) and sums != sorted(sums):
                yield f"{kind} {row['id']}: the low price is the higher one"
    for j in work["jobs"]:
        if j.get("unit") not in UNITS:
            yield f"jobs {j.get('id')}: '{j.get('unit')}' is no unit"
        if j.get("kind") not in work["wage_records"]:
            yield f"jobs {j.get('id')}: no record to hold '{j.get('kind')}' against"
    for s in work["swords"]:
        if set(s.get("find", ())) != {"sight", "tap", "bend", "grip"}:
            yield f"swords {s.get('id')}: a buyer has four ways to try it"


def rule_basis(work):
    known = work["sources"]
    for name, row in entries(work):
        basis = row.get("basis") or ""
        mark, _, rest = basis.partition(" ")
        if mark not in ("E", "R", "C"):
            yield f"{name}: no basis"
            continue
        given = [part.strip() for part in rest.split(";") if part.strip()]
        if mark in "ER" and not given:
            yield f"{name}: marked {mark} without a source"
        for part in given:
            if not any(part == key or part.startswith(key + " ") for key in known):
                yield f"{name}: nobody knows the source '{part}'"


def rule_wages(work):
    food = work["food"]["day_farthings"]
    for j in work["jobs"]:
        record = work["wage_records"][j["kind"]]
        if not record["low"] <= full_day(j, food) <= record["high"]:
            yield f"job {j['id']}: {coin(full_day(j, food))} a day is beyond the recorded {coin(record['low'])} to {coin(record['high'])}"


def rule_scrap(work):
    iron = work["metal"]["iron_farthings_per_kg"]
    for s in work["swords"]:
        if s["price_farthings"][0] < s["mass_kg"] * iron:
            yield f"sword {s['id']}: cheaper than its iron"


def rule_things(work):
    metal = work["metal"]
    for s in work["swords"]:
        mass, balance = from_parts(s)
        if abs(mass - s["mass_kg"]) > 0.0006 or abs(balance - s["balance_m"]) > 0.0011:
            yield f"sword {s['id']}: the parts give {mass:.3f} kg and {balance:.3f} m"
        # Those with room for both hands are held against their own kind.
        limits = {**metal, **metal["two_hands"]} if s.get("two_hands") else metal
        for name in ("mass_kg", "length_m", "balance_from_cross_m"):
            low, high = limits[name]
            v = s["balance_m" if name.startswith("balance") else name]
            if not low <= v <= high:
                yield f"sword {s['id']}: {v} is outside what survives ({name} {low} to {high})"
    if len([s for s in work["swords"] if s.get("in_game")]) != 1:
        yield "swords: exactly one has to be the sword in the game"
    listed = ROOT / "fixtures" / "arms" / "swords.json"
    for made in json.loads(listed.read_text(encoding="utf-8")) if listed.exists() else []:
        told = next((s for s in work["swords"] if s["id"] == made["id"]), None)
        if told is None:
            yield f"sword {made['id']}: the game has it and the story does not"
            continue
        mass, balance = made["mass"], made["centre"] - made["steel"][0]
        if abs(mass - told["mass_kg"]) > 0.0006 or abs(balance - told["balance_m"]) > 0.0011:
            yield f"sword {made['id']}: the game now has {mass:.3f} kg and {balance:.3f} m"


def rule_months(work):
    for month, (days, served, jobs) in by_month(work).items():
        if days and not served:
            yield f"{month}: a month without work"
        elif served * 2 < days:
            yield f"{month}: work on {served} of {days} days"
    low, high = number(work["from"]), number(work["to"])
    for kind in ("jobs", "swords"):
        for row in work[kind]:
            seen = set()
            for a, b in row["when"]:
                if not low < number(a) <= number(b) < high:
                    yield f"{kind} {row['id']}: {a} to {b} lies outside the story"
                seen |= {int(date(n)[5:7]) for n in range(number(a), number(b) + 1)}
            if "months" in row and seen != set(row["months"]):
                yield f"{kind} {row['id']}: the months do not fit the dates"


def rule_names(work, spine=None):
    people, roles = work["people"], work["roles"]
    for kind, field in (("jobs", "hires"), ("swords", "offers")):
        for row in work[kind]:
            for who in row[field]:
                if who not in people and who not in roles:
                    yield f"{kind} {row['id']}: nobody is called '{who}'"
    for d in work["debts"]:
        if d["who"] not in people:
            yield f"debt {d['id']}: nobody is called '{d['who']}'"
    known = set(re.findall(r"[A-Z][a-z]+", " ".join([*people.values(), *work["places"], *work["words"], *work["calendar"]["fixed"].values()])))
    for name, row in entries(work):
        if name.split()[0] not in ("job", "sword", "good", "law"):
            continue
        for text in re.findall(r'"((?:[^"\\]|\\.)*)"', json.dumps({k: v for k, v in row.items() if k not in ("basis", "id")}, ensure_ascii=False)):
            for hit in re.finditer(r"(?<![.?!:]\s)(?<!^)\b[A-Z][a-z]+", text):
                if hit[0] not in known:
                    yield f"{name}: nobody knows '{hit[0]}'"
    register = DATA / "residents.json"
    if register.exists():
        book = json.loads(register.read_text(encoding="utf-8"))
        there = {p["id"] for p in book["people"] + book.get("outsiders", [])}
        for who in people:
            if who not in there and who not in ("adam", "robert"):
                yield f"people: '{who}' is not in the register"
    if spine:
        rows = re.findall(r"^\| ([a-z][a-z-]*) \| ([^|]+?) \|", Path(spine).read_text(encoding="utf-8"), re.MULTILINE)
        table = {k: v for k, v in rows if k != "id"}
        for who in table.keys() ^ people.keys():
            yield f"people: '{who}' is only in {'the spine' if who in table else 'this file'}"
        for who in table.keys() & people.keys():
            if table[who] != people[who]:
                yield f"people: {who} is '{table[who]}' in the spine"


def rule_story(work):
    """The sums in the story have to be the sums in here."""
    path = DATA / "arc.json"
    if not path.exists():
        return
    arc = json.loads(path.read_text(encoding="utf-8"))
    asked = {s["id"]: {abs(o["pence"]) * 4 for o in s.get("choice", {}).get("options", ()) if o.get("pence")} for s in arc["scenes"]}
    dates = {s["id"]: s["date"] for s in arc["scenes"]}
    for b in work["bills"]:
        if b["scene"] not in asked:
            yield f"bill {b['scene']}: the story has no such scene"
        elif asked[b["scene"]] and b["farthings"] not in asked[b["scene"]]:
            yield f"bill {b['scene']}: the story asks for {', '.join(coin(v) for v in sorted(asked[b['scene']]))}"
        elif asked[b["scene"]] and dates[b["scene"]] != b["date"]:
            yield f"bill {b['scene']}: the story has it on {dates[b['scene']]}"
    gives, sold = in_game(work)["price_farthings"][0], asked.get("work")
    if sold and gives not in sold:
        yield f"sword {in_game(work)['id']}: the smith gives {coin(gives)} here and {', '.join(coin(v) for v in sorted(sold))} in the story"


def rule_slice(work):
    s = work["first_slice"]
    if s["price_farthings"] not in find(work, "swords", s["sword"])["price_farthings"]:
        yield "first slice: its sword has another price"
    earned, _, last = slice_sums(work)
    if last < 0:
        yield f"first slice: {coin(earned)} do not pay for sword and supper"
    code = ROOT / "src" / "weather.rs"
    skies = set(re.findall(r'\(Self::\w+, "(\w+)"', code.read_text(encoding="utf-8"))) if code.exists() else set()
    for day, sky in s["days"]:
        n = number(day)
        if not working(work, n, n) or not open_on(find(work, "jobs", s["job"]), n):
            yield f"first slice: nobody works on {day}"
        if skies and sky not in skies:
            yield f"first slice: the game has no weather '{sky}'"
    if number(s["handover"]) not in feasts(work):
        yield f"first slice: {s['handover']} is no feast"


RULES = [rule_fields, rule_basis, rule_wages, rule_scrap, rule_things, rule_months, rule_names, rule_story, rule_slice]


def judge(work, spine=None, quiet=False):
    faults = []
    for rule in RULES:
        found = list(dict.fromkeys(rule(work, spine) if rule is rule_names else rule(work)))
        faults += found
        if not quiet:
            print(f"{rule.__name__[5:]:8s} {'ok' if not found else str(len(found)) + (' fault' if len(found) == 1 else ' faults')}")
            for fault in found:
                print("         " + fault)
        if found and rule is rule_fields:
            if not quiet:
                print("The other rules wait until every entry is whole.")
            break
    return faults


def spoil(work):
    """One broken copy for each fault that has to be found."""

    def broken(words, change):
        w = copy.deepcopy(work)
        change(w)
        return words, w

    yield broken("no basis", lambda w: find(w, "jobs", "reap").update(basis=""))
    yield broken("without a source", lambda w: find(w, "jobs", "mow").update(basis="E"))
    yield broken("nobody knows the source", lambda w: find(w, "goods", "ale").update(basis="E Hearsay"))
    yield broken("cheaper than its iron", lambda w: find(w, "swords", "durham").update(price_farthings=[5, 36]))
    yield broken("beyond the recorded", lambda w: find(w, "jobs", "bind").update(pay_farthings=40))
    yield broken("beyond the recorded", lambda w: find(w, "jobs", "ditch").update(pay_farthings=4))
    yield broken("a month without work", lambda w: [j.update(beginner=False) for j in w["jobs"] if 12 in j["months"] and j["id"] not in ("dough", "smith")])
    yield broken("the ledger counts with it", lambda w: w["jobs"].remove(find(w, "jobs", "thresh")))
    yield broken("no record to hold", lambda w: find(w, "jobs", "hay").update(kind="dancing"))
    yield broken("nobody is called", lambda w: find(w, "jobs", "carter").update(hires=["ralph"]))
    yield broken("nobody knows 'Ralph'", lambda w: find(w, "jobs", "ditch").update(changes="He works beside Ralph."))
    yield broken("no sum in whole farthings", lambda w: find(w, "goods", "loaf").update(price_farthings=[0.5, 1]))
    yield broken("the parts give", lambda w: find(w, "swords", "york").update(balance_m=0.12))
    yield broken("outside what survives", lambda w: find(w, "swords", "fair").update(mass_kg=1.9))
    yield broken("outside what survives", lambda w: find(w, "swords", "long").update(mass_kg=1.1))
    yield broken("the months do not fit", lambda w: find(w, "jobs", "hay").update(months=[6]))
    yield broken("nobody works on", lambda w: w["first_slice"]["days"].append(["1368-09-10", "fair"]))
    yield broken("do not pay for sword and supper", lambda w: w["first_slice"].update(purse_farthings=32))
    yield broken("the game has no weather", lambda w: w["first_slice"].update(days=[["1368-09-05", "hail"]]))
    if (DATA / "arc.json").exists():
        yield broken("the story asks for", lambda w: next(b for b in w["bills"] if b["scene"] == "gap").update(farthings=100))
        yield broken("in the story", lambda w: in_game(w).update(price_farthings=[44, 56]))


ANSWERS = [tell_calendar, tell_months, tell_wages, tell_swords, tell_iron, tell_michaelmas, tell_arrears, tell_bills, tell_1369, tell_barn, tell_slice]


def main(args):
    spine = args[args.index("--spine") + 1] if "--spine" in args else None
    work = json.loads((DATA / "work.json").read_text(encoding="utf-8"))
    if "--mutate" in args:
        missed = 0
        for words, bad in spoil(work):
            hit = any(words in fault for fault in judge(bad, quiet=True))
            missed += not hit
            print(f"{'caught' if hit else 'MISSED'}  {words}")
        return 1 if missed else 0
    if "--check" not in args and not any(rule_fields(work)):
        for answer in ANSWERS:
            answer(work)
        head("Rules")
    return 1 if judge(work, spine) else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
