"""Makes a man of the crowd somebody of his own.

The fitted men are cousins: one generator gave them the same eyes, the same nose
and the same mouth, and most have the same reddish beard. `Looks` holds in what a
man differs from the one he is made of, `drawn` gives everybody looks from his
name, his age and his work, and `change` puts them on a light man. No map is
painted, for the store of maps on the card is nearly full: skin and eyes differ by
the colours in their corners.

* his head: the traits of traits.py, each within what people have, over a head that
  stays undamaged. The lids and the eyes do not move;
* brows, hairline, cut, beard and how grey he is;
* how red, tanned or pale he is, and the colour of his eyes;
* a belly.

Lengths are millimetres on the Village axes over the sole of the first resident.
What is known about hair and beards stands in docs/history/ranks.md.
"""

import json
import zlib
from dataclasses import dataclass, field, replace
from pathlib import Path

import anthropometry
import average
import casts
import chins
import face
import fair
import features
import heads
import lids
import living
import numpy as np
import skull
from front import opening, rims
from grain import BLOOD, MELANIN
from scipy.ndimage import gaussian_filter
from skull import ramp
from traits import MOST, TRAITS, shift

SPREAD = 0.52  # of a trait in one direction, as standard deviation
UP = 0.9  # millimetres that the corners of his mouth rise
SHAVED = casts.Cast()
BRIGHT = 1.6  # the game takes no corner that is much brighter
#: What turns the grey-blue irises of the maps into those of other people. Their
#: corners are as bright as the game takes, so nothing here is above 1.
EYES = {"blue": (1, 1, 1), "grey": (1.0, 0.91, 0.77), "green": (0.89, 1.0, 0.59), "hazel": (1.0, 0.73, 0.37), "brown": (0.80, 0.45, 0.21)}
#: How often each is seen in the north of England. *Estimate*.
OFTEN = 0.36, 0.24, 0.15, 0.13, 0.12
#: The eyes stay where they are, so a head that grows much around them looks blown up.
WHOLE, ROUND = 0.26, ("head", "square", "broad", "wedge", "fat", "cheeks", "brow-angle", "brow")
BEARDS = "whole", "short", "gone", "stubble", "lip", "chin", "long", "forked"


@dataclass(frozen=True)
class Looks:
    traits: dict = field(default_factory=dict)
    #: The brows: how many of the hairs are left, how long and how thick they are.
    brow: float = 1.0
    bushy: float = 1.0
    #: Millimetres by which his hair begins higher, the bald place on the crown,
    #: and how long the hair is beside that of his source.
    receding: float = 0.0
    bald: float = 0.0
    cut: float = 1.0
    beard: str = "whole"
    grey: float = 0.0
    eyes: str = "blue"
    skin: living.Skin = living.Skin()
    #: Lighter or darker than others of his work.
    tone: float = 0.0
    belly: float = 0.0
    #: Millimetres that the corners of his mouth lie higher than those of others.
    smile: float = 0.0
    #: How broad the hairs of his beard are beside those of his source.
    thick: float = 1.0
    #: No measure of his face is farther from the mean than this many spreads.
    within: float = 0.0
    #: The form of his eyes beside those of his source, see `eyed`.
    eye: dict = field(default_factory=dict)
    #: Bags below the eyes, and a nose that was broken, each from 0 to 1.
    bags: float = 0.0
    broken: float = 0.0
    #: Whether his face keeps the lengths that it has.
    keep: bool = False
    #: The share of the patches in the map of his skin that is taken out of his face.
    calm: float = 0.0


def seeded(name):
    return zlib.crc32(name.encode()) % 1_000_003


def drawn(name, age, outside=0.3, clergy=False, beards=BEARDS, fat=0.0, **own):
    """The looks of somebody of this name and age."""
    r = np.random.default_rng(seeded(name))
    years = np.clip((age - 20) / 45, 0, 1.1)
    traits = {k: float(np.clip(r.normal(0, WHOLE if k in ROUND else SPREAD), -0.95, 0.95)) for k in TRAITS}
    # What years and weight do to a face.
    traits["nose-long"] = float(np.clip(traits["nose-long"] + 0.35 * years - 0.1, -0.9, 1))
    traits["jowls"] = float(np.clip(0.8 * years + 0.5 * fat + 0.3 * traits["jowls"], -0.5, 1))
    traits["cheeks"] = float(np.clip(traits["cheeks"] + 0.4 * fat - 0.45 * years, -1, 0.7))
    traits["fat"] = float(np.clip(0.55 * fat + traits["fat"], -0.6, 0.8))
    traits["upper-lip"] = float(np.clip(traits["upper-lip"] - 0.5 * years, -1, 1))
    # The young cannot grow every beard, and priests shave.
    if clergy:
        beard = "gone" if r.random() < 0.8 else "stubble"
    else:
        odds = {"whole": 3.0, "short": 2.6, "gone": 2.2 + 4 * (age < 24), "stubble": 1.6, "lip": 0.9, "chin": 1.0, "long": 2.2 * years, "forked": 0.9 * (age > 28)}
        if age < 21:
            odds |= {"whole": 0.2, "long": 0, "forked": 0, "chin": 0.3}
        some = [b for b in BEARDS if b in beards]
        p = np.array([odds[b] for b in some])
        beard = str(r.choice(some, p=p / p.sum()))
    lost = np.clip(r.normal(0.55, 0.5), 0, 1.6) * np.clip((age - 24) / 36, 0, 1)
    looks = dict(
        traits=traits,
        brow=r.uniform(0.55, 1.0), bushy=r.uniform(0.75, 1.15) + 0.20 * years * r.random(),
        receding=28.0 * lost, bald=55.0 if clergy else 62.0 * max(lost - 0.75, 0),
        cut=float(r.choice((0.55, 0.75, 0.95, 1.15, 1.35), p=(0.18, 0.27, 0.27, 0.18, 0.10))),
        beard=beard,
        grey=float(np.clip(r.normal(1.25 * years - 0.35, 0.18), 0, 1)),
        eyes=str(r.choice(list(EYES), p=OFTEN)),
        skin=living.drawn(seeded(name) + 1, age, outside, freckles=0.0, moles=0.0, spots=0.0),
        tone=float(r.normal(0, 0.05)),
        belly=0.045 * float(np.clip(fat, 0, 1)),
    )
    return Looks(**looks | own)


def table(traits):
    """How far his skin goes, on the grid of face.py."""
    return shift(traits)[: (900 - 60) // 6 + 1, 4:-4]


# His hair.


def strands(body):
    lo, hi = heads.hairs(body.hair[-1])
    root = body.p[lo]
    return lo, hi, root, np.linalg.norm(root - body.p[hi], axis=1)


def kept(body, gone, lo, hi):
    """The body without these strands."""
    out = np.zeros(len(body.v), bool)
    for i in np.flatnonzero(gone):
        out[lo[i] : hi[i] + 1] = True
    hair = body.hair[-1]
    first = len(body.t) - len(hair)
    t = np.concatenate((body.t[:first], hair[~out[hair[:, 0]]]))
    ids, t = np.unique(t, return_inverse=True)
    body.changed(body.p[ids], body.v[ids], t.reshape(-1, 3))


def scaled(body, which, lo, hi, much):
    """Strands shorter or longer, from their roots."""
    much = np.broadcast_to(much, len(lo))
    for i in np.flatnonzero(which):
        own = slice(lo[i], hi[i] + 1)
        middle = body.p[own].reshape(-1, 3, 3).mean(1)
        new = middle[0] + much[i] * (middle - middle[0])
        body.p[own] += np.repeat(new - middle, 3, 0)


def scalp(root, size, brow):
    return ~brow & (root[:, 2] > 1545) & ((root[:, 1] > -20) | (root[:, 2] > 1618)) & (size > 4)


def bearded(root):
    return (root[:, 2] < 1576) & (root[:, 2] > 1440) & (root[:, 1] < -18) & (abs(root[:, 0]) < 95)


def groomed(body, looks, seed):
    r = np.random.default_rng(seed + 3)
    rim = rims(body.p, body.skin)
    lo, hi, root, size = strands(body)
    brow = features.browed(root, size, rim)
    head, beard = scalp(root, size, brow), bearded(root) & ~brow
    # Brows.
    for i in np.flatnonzero(brow):
        own = slice(lo[i], hi[i] + 1)
        w = body.p[own].reshape(-1, 3, 3)
        middle = w.mean(1, keepdims=True)
        new = middle[:1] + looks.bushy * (middle - middle[:1])
        body.p[own] = (new + min(looks.bushy, 1.25) * (w - middle)).reshape(-1, 3)
    gone = brow & (r.random(len(lo)) > looks.brow)
    # The cut, the hairline and the crown.
    if looks.cut != 1.0:
        scaled(body, head, lo, hi, looks.cut * r.uniform(0.9, 1.1, len(lo)))
    front = head & (root[:, 1] < -30)
    if looks.receding > 1 and front.sum() > 50:
        x = root[front][:, 0]
        bins = np.linspace(-80, 80, 17)
        low = np.array([np.percentile(root[front][abs(x - b) < 9][:, 2], 4) if (abs(x - b) < 9).sum() > 4 else np.nan for b in bins])
        ok = np.isfinite(low)
        base = np.interp(root[:, 0], bins[ok], low[ok])
        deep = looks.receding * (0.45 + 0.75 * np.exp(-(((abs(root[:, 0]) - 46) / 17) ** 2)))
        gone |= front & (root[:, 2] - base < deep * r.uniform(0.75, 1.15, len(lo)))
    if looks.bald > 5:
        far = np.linalg.norm((root - (0, 38.0, 1700.0)) * (1, 1, 0.8), axis=1)
        gone |= head & (far < looks.bald * r.uniform(0.88, 1.08, len(lo)))
    # The beard.
    lip = beard & (root[:, 2] > 1533) & (abs(root[:, 0]) < 34) & (root[:, 1] < -85)
    chin = beard & ~lip & (abs(root[:, 0]) < 27) & (root[:, 1] < -62)
    kind = looks.beard
    if kind == "gone":
        gone |= beard
    elif kind == "stubble":
        scaled(body, beard, lo, hi, 0.13)
        gone |= beard & (r.random(len(lo)) > 0.7)
    elif kind == "short":
        scaled(body, beard, lo, hi, 0.42)
    elif kind == "lip":
        gone |= beard & ~lip
        scaled(body, lip, lo, hi, 0.9)
    elif kind == "chin":
        gone |= beard & ~lip & ~chin
        scaled(body, chin, lo, hi, 1.1)
    elif kind in ("long", "forked"):
        scaled(body, beard & ~lip, lo, hi, np.where(chin, 1.75, 1.25))
        if kind == "forked":
            for i in np.flatnonzero(chin):
                own = slice(lo[i], hi[i] + 1)
                run = np.linspace(0, 1, (hi[i] - lo[i] + 1) // 3).repeat(3)
                side = np.sign(root[i, 0]) or 1.0
                body.p[own, 0] += run**1.4 * (side * 13.0 - 0.55 * root[i, 0])
    if looks.thick != 1.0:
        for i in np.flatnonzero(beard & ~gone):
            own = slice(lo[i], hi[i] + 1)
            w = body.p[own].reshape(-1, 3, 3)
            middle = w.mean(1, keepdims=True)
            body.p[own] = (middle + looks.thick * (w - middle)).reshape(-1, 3)
    # Some hairs are grey, and those of a beard sooner.
    if looks.grey > 0.02:
        share = np.clip(looks.grey * np.where(beard, 1.35, 1.0), 0, 0.97)
        for i in np.flatnonzero((r.random(len(lo)) < share) & ~gone):
            own = slice(lo[i], hi[i] + 1)
            old = body.v[own, 8:11]
            body.v[own, 8:11] = 0.18 * old + 0.82 * np.array((0.42, 0.40, 0.36)) * r.uniform(0.75, 1.15)
    kept(body, gone, lo, hi)


# His skin and his eyes.


def coloured(body, looks, seed):
    rows, columns = body.at()
    own = np.flatnonzero(body.mapped)
    p = body.p[own]
    m, h, g = living.laid(p, rows, columns, 0.55, looks.skin, seed)
    fade = ramp(150, 215, rows)
    m, h, g = (k * fade for k in (m - np.median(m), h - np.median(h) + 0.02, g))
    # The red of the lips is in the map. Wind and sun make it browner and no paler.
    lip = fair.lip_red(rows.astype("f4"), (columns + 512).astype("f4"))
    m, h, g = (k * (1 - lip) for k in (m, h, g))
    m = m - looks.tone * (1 - lip) + lip * (0.03 + 0.10 * looks.skin.weather)
    h = h + 0.03 * lip
    new = body.v[own, 8:11] * np.exp(-(np.outer(m, MELANIN) + np.outer(h, BLOOD) + g[:, None]))
    body.v[own, 8:11] = np.minimum(new, BRIGHT)
    if looks.eyes != "blue":
        turning = body.turning()
        for side in (1, -1):
            k = np.flatnonzero(turning & (body.p[:, 0] * side > 0))
            q = body.p[k]
            tip = q[q[:, 1] < q[:, 1].min() + 0.4].mean(0)
            far = np.hypot(q[:, 0] - tip[0], q[:, 2] - tip[2])
            share = (ramp(6.6, 5.4, far) * ramp(tip[1] + 9, tip[1] + 6, q[:, 1]))[:, None]
            body.v[k, 8:11] = body.v[k, 8:11] * (1 + share * (np.array(EYES[looks.eyes]) - 1))


def calmed(folder, body, much):
    """Red and pale patches of the map become weaker, by the colours in the corners. The
    map itself is shared with others and stays."""
    raw = np.memmap(Path(folder) / f"{body.item['swatch']}.maps", "u1", "r")
    w, h = np.frombuffer(raw[:8], "<u4")
    sheet = (np.asarray(raw[8 : 8 + w * h * 4]).reshape(h, w, 4)[::2, ::2, :3].astype("f4") / 255) ** 2.2
    sheet = np.stack([gaussian_filter(sheet[..., k], w / 2048 * 4.0) for k in range(3)], -1)
    own = np.flatnonzero(body.mapped)
    rows, columns = body.at()
    at = np.clip((body.v[own][:, [13, 12]] * sheet.shape[:2]).astype(int), 0, np.array(sheet.shape[:2]) - 1)
    here = np.log(np.maximum(sheet[at[:, 0], at[:, 1]], 1e-4))
    side = abs(columns)
    face = ramp(205, 240, rows) * ramp(780, 720, rows) * ramp(350, 290, side)
    # Lips, eyes and what lies in their shade keep their colour.
    face = face * (1 - fair.lip_red(rows.astype("f4"), (columns + 512).astype("f4")))
    face = face * (1 - ramp(455, 480, rows) * ramp(560, 535, rows) * ramp(50, 75, side) * ramp(260, 235, side))
    plain = (face > 0.8) & (body.p[own][:, 1] < -60)
    middle = np.median(here[plain], axis=0)
    off = np.clip(here - middle, -0.6, 0.6)
    body.v[own, 8:11] = np.minimum(body.v[own, 8:11] * np.exp(-(much * face)[:, None] * off), BRIGHT)


def rounder(p, much):
    """A belly under his coat, in metres."""
    x, y, z = p.T
    out = much * np.exp(-(((z - 1.06) / 0.125) ** 2)) * ramp(0.05, -0.06, y) * np.exp(-((x / 0.15) ** 4))
    return p - np.column_stack((0 * x, out, 0 * x))


#: How stout those are who are made of a light man, from -1 to 1.
BUILD = dict(merchant=0.7, stout=0.9, thin=-0.7, lean=-0.5, poor=-0.6, ancient=-0.6, old=-0.2, craftsman=0.3, friar=0.4, clerk=0.2, apprentice=-0.3)
#: The share of the day that each skin of complexion.py is out of doors.
OUTSIDE = dict(pale=0.15, weathered=0.5, field=0.9)


def of(person, skin):
    """The looks of somebody in the table of crowd.py."""
    known = {} if person.beard == "whole" else {"beard": person.beard}
    return drawn(person.name, person.age, OUTSIDE[skin], person.rank == "clergy", fat=BUILD.get(person.body, 0.0), **known | person.looks)


def eyed(body, up=0.0, low=0.0, tilt=0.0, wide=0.0):
    """Eyes of another form. The lids slide round the balls, which stay where the game
    turns them: `up` and `low` are the millimetres by which they open farther, `tilt` how
    many degrees the outer corners lie higher, `wide` the share by which each is longer.
    The lashes and the wet edge of the lids go along."""
    p = body.p.copy()
    moving = body.turning()
    for side in (1, -1):
        middle, radius, _ = lids.ball(p, body.item["sections"], body.t, side)
        x, lower, high = opening(p, body.skin, side)
        out, above, far = lids.seen(p, middle, side)
        rim = np.degrees(np.arctan2(x - side * middle[0], radius))
        order = np.argsort(rim)
        rim, (top, bottom) = rim[order], (np.degrees(np.arcsin(np.clip((k[order] - middle[2]) / radius, -0.99, 0.99))) for k in (high, lower))
        first, last = rim[0], rim[-1]
        inside = np.clip((out - first) / (last - first), 0, 1)
        # Nothing at the corners, most over the iris.
        bow = np.sin(np.pi * inside) ** 0.7
        t_, b_ = np.interp(out, rim, top), np.interp(out, rim, bottom)
        near = ramp(radius + 10, radius + 4, far) * (p[:, 1] < middle[1]) * (p[:, 0] * side > 0) * ramp(last + 32, last + 6, out) * ramp(first - 22, first - 4, out)
        over, under_ = ramp(36, 2, above - t_) * (above > (t_ + b_) / 2), ramp(-36, -2, above - b_) * (above <= (t_ + b_) / 2)
        degree = np.degrees(1.0 / radius)
        turn = near * bow * (up * degree * over - low * degree * under_)
        # The whole slit about its middle.
        whole = near * np.maximum(over, under_)
        turn += whole * np.tan(np.radians(tilt)) * (out - (first + last) / 2)
        aside = whole * wide * (out - (first * 0.8 + last * 0.2))
        for t in body.hair:
            lo, hi = heads.hairs(t)
            own = np.concatenate([np.arange(a, b + 1) for a, b in zip(lo, hi, strict=True)])
            who = np.repeat(lo, hi - lo + 1)
            turn[own], aside[own] = turn[who], aside[who]
        turn[moving] = aside[moving] = 0
        a, o = np.radians(above + turn), np.radians(out + aside)
        q = middle + far[:, None] * np.column_stack((side * np.sin(o) * np.cos(a), -np.cos(o) * np.cos(a), np.sin(a)))
        use = (abs(turn) > 1e-4) | (abs(aside) > 1e-4)
        p[use] = q[use]
    body.p = p


def bagged(p, much):
    """Bags below the eyes: a soft pouch with a furrow under it."""
    x, z = abs(p[:, 0]) - 32.0, p[:, 2] - 1600.0
    bow = 3.5 * (x / 17.0) ** 2
    on = ramp(-70, -84, p[:, 1]) * np.exp(-((x / 15.0) ** 4))
    # Soft, as wide as the triangles there: a narrow furrow looks like a cut.
    pouch = np.exp(-(((z + 14.0 - bow) / 5.0) ** 2))
    furrow = np.exp(-(((z + 24.0 - bow) / 5.0) ** 2))
    return p + np.column_stack((0 * x, -much * on * (1.9 * pouch - 0.9 * furrow), -0.5 * much * on * pouch))


def broken(p, much, side=1.0):
    """A nose that was broken once: its bridge stands to one side, with a step where the
    bone ends, and the tip comes back."""
    x, y, z = p.T
    ridge = np.exp(-((x / 13.0) ** 2)) * ramp(-100, -112, y)
    aside = 3.4 * np.exp(-(((z - 1584.0) / 9.5) ** 2)) - 1.5 * np.exp(-(((z - 1565.0) / 8.0) ** 2))
    step = 1.9 * np.exp(-(((z - 1588.0) / 5.0) ** 2)) - 1.6 * np.exp(-(((z - 1576.0) / 5.5) ** 2))
    return p + np.column_stack((side * much * ridge * aside, -much * ridge * step, 0 * x))


def change(folder, name, looks):
    """Puts these looks on the light man in this folder, near and far."""
    folder, seed = Path(folder), seeded(name)
    if not any(body.mapped.any() for body in heads.woman(folder)[1]):
        print(f"{name}: a skin without a map stays as it is")
        return
    if looks.traits:
        face.change(folder, table(looks.traits), higher=False)
    man, forms = heads.woman(folder)
    if {item["slot"] for item in man["items"]} & {"coif", "hat", "hood"}:
        # Longer hair would come through what he wears on his head.
        looks = replace(looks, cut=min(looks.cut, 1.0))
    coif = [heads.Body(folder, item, forms[0].stature) for item in man["items"] if item["slot"] == "coif"]
    before = [one.p for one in (*forms, *coif)]
    if not looks.keep:
        chins.lengthen(forms, coif, *chins.his(name))
    if looks.within:
        go = average.within(forms[0], {}, anthropometry.MEN, looks.within, looks.within)
        for body in forms:
            old, body.p = body.p, go(body.p)
            for t in body.hair:
                lo, hi = heads.hairs(t)
                own = np.concatenate([np.arange(a, b + 1) for a, b in zip(lo, hi, strict=True)])
                body.p[own] = old[own] + (go(old[lo]) - old[lo])[np.repeat(np.arange(len(lo)), hi - lo + 1)]
        for cloth in coif:
            cloth.p = go(cloth.p)
    for one, old in zip((*forms, *coif), before, strict=True):
        heads.turned(one, old, one.p)
    for cloth in coif:
        cloth.save()
    soft = None
    for body in forms:
        # Whoever is shaved shows the corners of his mouth.
        soft = soft or features.Softened(body, SHAVED)
        old = body.p
        body.p = features.cornered(body.p, body.skin, soft, UP + looks.smile)
        heads.turned(body, old, body.p)
        old = body.p
        if looks.eye:
            eyed(body, **looks.eye)
        strand = np.zeros(len(body.p), bool)
        for t in body.hair:
            strand[t] = True
        solid = ~(strand | body.eyes())
        for change_, much in ((bagged, looks.bags), (broken, looks.broken)):
            if much:
                body.p = np.where(solid[:, None], change_(body.p, much), body.p)
        heads.turned(body, old, body.p)
        groomed(body, looks, seed)
        coloured(body, looks, seed)
        if looks.calm:
            calmed(folder, body, looks.calm)
        body.save()
    heads.told(folder, man)
    if looks.belly > 0.002:
        for item in json.loads((folder / "resident.json").read_text())["items"]:
            raw, v, t = face.corners(folder, item)
            v = skull.moved(v, forms[0].stature, lambda p: rounder(p, looks.belly), 0.7)
            path = folder / (item["asset"] + ".bin")
            fresh = path.with_suffix(".fresh")
            with fresh.open("wb") as f:
                v.astype("<f4").tofile(f)
                t.tofile(f)
            fresh.replace(path)
