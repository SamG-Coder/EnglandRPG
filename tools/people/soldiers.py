"""Archers of a company on the road, put together from the finished men of York.

python tools/people/soldiers.py LIGHT_MEN YORK_MEN OUT [NUMBER ...]

YORK_MEN holds the folders of crowd.py that stand in York, LIGHT_MEN the men they were made
of. Each soldier wears what some of York wear, and has a head of his own upon one of the
light men, so that a street of them needs no map that York has not. They are for a crowd:
nobody talks with them.

What they wear (C): shirt, hose, shoes, and a cote or the quilted jack of the watch,
some with a hood round the neck, all of it worn, faded and dusty.
"""

import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

import crowd
import fair
import heads
import living
import men
import numpy as np
from makehuman import Near
from scipy.spatial import cKDTree
from skull import ramp
from story import Wearer, composed, dusty, fewer_skin, noise, soiled, unshaven

COTE = ("cote", "shirt", "girdle", "buckle")
JACK = ("aketon", "shirt", "hose", "boots")
MUD = (0.075, 0.060, 0.043)
#: What five months of Castile make of a skin that has been in the fields of England:
#: browner and less red. And what weeks of the flux make of a pale one.
BURNT, ILL = (0.80, 0.94, 0.86), (0.87, 0.90, 0.86)


@dataclass(frozen=True)
class Clothes:
    #: Whose they are, and what he has from others.
    base: str
    takes: dict = field(default_factory=dict)
    without: tuple = ("apron", "purse", "ends", "coif")
    #: Colours of his things. What is not named keeps its own.
    dyes: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Head:
    age: int
    #: The light man whose skull, map and hair he has.
    base: str
    hair: str
    traits: dict
    looks: dict = field(default_factory=dict)
    #: Days without a razor, as a share of the darkest stubble.
    stubble: float = 0.0
    sick: float = 0.0


CLOTHES = (
    Clothes("countryman", {"water-carrier": ("hood",)}, dyes={"cote": (0.105, 0.086, 0.060)}),
    Clothes("young-porter", dyes={"cote": (0.060, 0.074, 0.090), "hood": (0.080, 0.068, 0.054)}),
    Clothes("watchman", {"man-of-the-watch": JACK, "labourer": ("hood",)}, ("apron", "purse", "cote", "girdle", "buckle"), {"hood": (0.115, 0.042, 0.030)}),
    Clothes("water-carrier", dyes={"cote": (0.062, 0.070, 0.036), "hood": (0.120, 0.082, 0.036)}),
    Clothes("locksmith", {"watchman": COTE}, dyes={"cote": (0.110, 0.066, 0.042)}),
    Clothes("young-mason", {"countryman": COTE, "young-porter": ("hood",)}, dyes={"cote": (0.135, 0.120, 0.094), "hood": (0.050, 0.060, 0.072)}),
    Clothes("mason", dyes={"cote": (0.088, 0.078, 0.062)}),
    Clothes("labourer", {"man-of-the-watch": JACK, "water-carrier": ("hood",)}, ("apron", "purse", "cote", "girdle", "buckle"), {"aketon": (0.150, 0.118, 0.078), "hood": (0.052, 0.058, 0.034)}),
    Clothes("second-journeyman", {"man-of-the-watch": JACK, "young-porter": ("hood",)}, ("apron", "cote", "girdle", "buckle"), {"aketon": (0.235, 0.200, 0.145), "hood": (0.044, 0.056, 0.074)}),
    Clothes("carter", {"labourer": (*COTE, "hood")}, dyes={"cote": (0.082, 0.056, 0.040), "hood": (0.110, 0.046, 0.032)}),
)

HEADS = (
    # A veteran with a broken nose.
    Head(42, "tall", "black", {"head": -0.5, "long": 0.6, "fat": -0.9, "cheeks": -0.9, "cheekbones": 0.9, "temples": -0.7, "jaw": 0.6, "chin-long": 0.4, "chin-wide": 0.5, "nose-long": 0.5, "nose-wide": 0.6, "hump": 0.8, "tip": -0.4, "mouth-wide": 0.5, "upper-lip": -0.8, "lower-lip": -0.3, "brow": 0.9, "brow-high": -0.5, "brow-angle": -0.4, "jowls": 0.3},
         dict(broken=0.9, bags=0.6, eye=dict(up=-0.9, tilt=-2.0), receding=16.0, cut=0.7, grey=0.12, brow=0.95, bushy=1.15, beard="stubble", smile=-1.6), stubble=0.62),
    # A farmer's son, broad and good-natured.
    Head(20, "apprentice", "brown", {"head": 0.9, "broad": 0.9, "long": -0.7, "fat": 0.6, "cheeks": 0.9, "square": 0.3, "jaw": 0.2, "chin-long": -0.7, "chin-wide": 0.4, "chin-out": -0.2, "nose-long": -0.9, "nose-wide": 0.7, "nose-deep": -0.6, "hump": -0.9, "tip": 0.9, "tip-wide": 0.7, "mouth-wide": 0.6, "upper-lip": 0.3, "lower-lip": 0.6, "brow": -0.5, "brow-high": 0.6, "forehead": 0.3},
         dict(eye=dict(up=0.5, wide=0.03), cut=1.15, brow=0.6, bushy=0.8, smile=2.2, beard="gone")),
    # Heavy, with a full red beard.
    Head(46, "stout", "red", {"head": 0.7, "broad": 0.8, "fat": 1.0, "cheeks": 0.8, "jowls": 1.0, "square": 0.7, "jaw": 0.5, "chin-long": -0.3, "chin-wide": 0.6, "nose-long": 0.2, "nose-wide": 1.0, "tip-wide": 1.0, "tip": -0.2, "hump": -0.3, "mouth-wide": 0.2, "upper-lip": -0.4, "lower-lip": 0.5, "brow": 0.6, "brow-high": -0.3, "forehead": -0.2},
         dict(bags=0.9, eye=dict(up=-1.0, low=-0.4, wide=-0.05), belly=0.045, receding=10.0, beard="whole", thick=1.1, bushy=1.1, smile=0.8)),
    # Long and narrow, with a fair beard.
    Head(31, "hooded", "fair", {"head": -0.8, "long": 1.0, "broad": -0.8, "fat": -0.3, "cheekbones": 0.3, "wedge": 0.4, "jaw": -0.5, "chin-long": 0.7, "chin-wide": -0.5, "chin-out": 0.4, "nose-long": 0.8, "nose-wide": -0.8, "nose-deep": 0.3, "hump": 0.1, "tip-wide": -0.8, "tip": 0.2, "mouth-wide": -0.6, "upper-lip": 0.1, "lower-lip": 0.2, "brow-high": 0.4, "forehead": 0.6, "temples": -0.2},
         dict(eye=dict(up=0.7, tilt=2.0), beard="whole", cut=1.2, brow=0.7, smile=0.6)),
    # Very thin and ill.
    Head(23, "thin", "black", {"head": -0.6, "long": 0.7, "broad": -0.4, "fat": -1.0, "cheeks": -1.0, "cheekbones": 1.0, "temples": -1.0, "jaw": -0.2, "chin-long": 0.3, "chin-wide": -0.5, "nose-long": 0.3, "nose-wide": -0.4, "nose-deep": 0.2, "hump": 0.4, "tip": -0.1, "mouth-wide": 0.2, "upper-lip": 0.4, "lower-lip": 0.7, "brow": 0.3, "brow-high": 0.1, "brow-angle": 0.5},
         dict(eye=dict(up=0.3, low=0.6, tilt=-4.0), bags=0.8, cut=1.2, smile=-1.8), stubble=0.5, sick=1.0),
    # The oldest but one, bald and grey, and ill as well.
    Head(50, "poor", "", {"head": 0.2, "long": 0.2, "fat": -0.8, "cheeks": -0.8, "cheekbones": 0.6, "square": 0.4, "jaw": 0.1, "jowls": 0.6, "chin-long": 0.1, "nose-long": 0.7, "nose-wide": 0.3, "nose-deep": 0.5, "hump": 0.5, "bow": 0.5, "tip": -0.7, "mouth-wide": -0.2, "upper-lip": -0.9, "lower-lip": -0.5, "brow": 0.5, "brow-high": -0.4, "forehead": 0.6},
         dict(eye=dict(up=-0.8, tilt=-3.0), bags=1.2, beard="short", grey=0.7, bushy=1.2, smile=-1.2), sick=0.8),
    # Small, round and flat in the face, under the straw hat.
    Head(36, "short", "dark", {"head": 0.8, "broad": 0.5, "long": -0.5, "fat": 0.3, "cheeks": 0.3, "cheekbones": 0.7, "square": 0.8, "jaw": 0.9, "chin-long": -0.2, "chin-wide": 0.8, "chin-out": 0.5, "nose-long": -0.6, "nose-wide": 0.8, "nose-deep": -0.8, "hump": -0.4, "tip": 0.2, "mouth-wide": 0.7, "upper-lip": -0.5, "lower-lip": -0.1, "brow": 0.8, "brow-high": -0.7, "jowls": 0.2},
         dict(eye=dict(up=-1.2, low=-0.5, tilt=1.0), brow=0.95, bushy=1.2, smile=0.4), stubble=0.62),
    # Cropped, with a strong chin.
    Head(29, "fair", "light", {"head": -0.2, "square": 0.9, "broad": 0.2, "long": 0.4, "fat": -0.4, "cheeks": -0.3, "cheekbones": 0.4, "jaw": 1.0, "chin-long": 0.6, "chin-wide": 0.9, "chin-out": 0.8, "nose-long": -0.1, "nose-wide": -0.2, "nose-deep": 0.1, "hump": -0.1, "tip": 0.3, "mouth-wide": 0.4, "upper-lip": 0.2, "lower-lip": 0.3, "brow": 0.4, "brow-high": 0.0, "temples": 0.3},
         dict(eye=dict(up=0.2, tilt=3.0), cut=0.28, smile=0.2, brow=0.9), stubble=0.62),
    # The youngest look: a narrow face, a pointed nose, red hair.
    Head(21, "servant", "red", {"head": -0.7, "wedge": 0.4, "broad": -0.7, "long": 0.1, "fat": -0.3, "cheeks": 0.2, "jaw": -0.6, "chin-long": -0.2, "chin-wide": -0.5, "chin-out": -0.5, "nose-long": 0.4, "nose-wide": -0.9, "nose-deep": 0.6, "hump": 0.2, "tip": 0.6, "tip-wide": -0.9, "mouth-wide": -0.8, "upper-lip": 0.5, "lower-lip": 0.2, "brow": -0.7, "brow-high": 0.8, "forehead": 0.4},
         dict(eye=dict(up=1.0, low=0.3, wide=0.04), cut=0.95, brow=0.55, bushy=0.8, beard="gone", smile=0.8)),
    # Grey, with a moustache.
    Head(50, "dark", "", {"head": 0.1, "long": 0.4, "broad": 0.1, "fat": 0.0, "cheeks": -0.4, "jowls": 0.9, "jaw": 0.5, "chin-long": 0.5, "chin-wide": 0.3, "chin-out": 0.3, "nose-long": 0.6, "nose-wide": 0.2, "nose-deep": 0.2, "hump": 0.7, "bow": -0.3, "tip": -0.2, "tip-wide": 0.5, "mouth-wide": 0.1, "upper-lip": -0.6, "brow": 0.8, "brow-high": 0.2, "brow-angle": 0.5, "forehead": -0.3},
         dict(eye=dict(up=-0.5, tilt=-1.0), bags=0.7, beard="lip", thick=1.4, grey=0.8, bushy=1.25, receding=12.0, cut=0.8, smile=-0.6), stubble=0.3),
)


def over(who, slot, below, gap=0.009, wide=0.05):
    """A garment that lies upon another, which is thicker than what it was made for. How far
    each place goes out depends on the place alone and changes slowly, so nothing tears."""
    for piece, under in zip(who.pieces(slot), who.pieces(below), strict=True):
        v, u = piece.v, under.v
        # Out of a point between the shoulders.
        way = v[:, :3] - (0, 0.01, who.stature + 1.18)
        way /= np.linalg.norm(way, axis=1, keepdims=True)
        far, near = cKDTree(u[:, :3]).query(v[:, :3])
        deep = gap - ((v[:, :3] - u[near, :3]) * way).sum(1)
        deep = np.where(far < 0.06, np.clip(deep, 0, 0.05), 0) * ramp(1.47, 1.43, v[:, 2] - who.stature)
        spots = v[:: max(len(v) // 4000, 1), :3]
        tree = cKDTree(v[:, :3])
        high = np.array([np.quantile(deep[k], 0.9) for k in tree.query_ball_point(spots, wide / 2)])
        d, k = cKDTree(spots).query(v[:, :3], 40)
        weight = np.exp(-((d / (wide / 2)) ** 2)) + 1e-9
        v[:, :3] += ((weight * high[k]).sum(1) / weight.sum(1))[:, None] * way
        piece.save()


def tucked(who, slot, *below, gap=0.006):
    """What lies below a garment stays below it: it goes in where nobody sees it."""
    middle = np.array((0, 0.01, who.stature + 1.18))
    for piece, *under in zip(who.pieces(slot), *(who.pieces(k) for k in below), strict=True):
        way = piece.v[:, :3] - middle
        out = np.linalg.norm(way, axis=1)
        tree = cKDTree(way / out[:, None])
        for u in under:
            own = u.v[:, :3] - middle
            far = np.linalg.norm(own, axis=1)
            angle, near = tree.query(own / far[:, None], 10)
            # The innermost cloth that covers this place.
            cover = np.where(angle < 0.05, out[near], np.inf).min(1) - gap
            share = np.where((angle[:, 0] < 0.04) & (far - cover < 0.06), np.minimum(cover / far, 1), 1)
            u.v[:, :3] = middle + own * share[:, None]
            u.save()


def redyed(piece, new):
    """The whole garment in one dye, whatever it had before. Light and dark places stay."""
    v = piece.v
    cloth = v[:, 7] < 0.2
    light = v[:, 8:11] @ np.array((0.3, 0.5, 0.2))
    light = np.clip(light / np.median(light[cloth]), 0.6, 1.5)
    v[cloth, 8:11] = light[cloth, None] * np.array(new)
    piece.save()


def toned(who, tone, line=0.0):
    """Another tone over his whole skin. Below `line` lies what a hood has covered since
    February. Lips are dry: paler, and rough."""
    who.tell()
    for body in heads.woman(who.folder)[1]:
        own = np.flatnonzero(body.mapped)
        rows, columns = body.at()
        lip = fair.lip_red(rows.astype("f4"), (columns + 512).astype("f4"))[:, None]
        by = np.tile(np.array(tone), (len(own), 1))
        if line:
            covered = ramp(line + 0.012, line - 0.012, body.p[own, 2] / 1000)[:, None] * (body.p[own, 2] / 1000 > 1.2)[:, None]
            by *= 1 + covered * (np.array((1.16, 1.36, 1.46)) - 1)
        crust = 0.5 + 0.5 * noise(body.p[own] / 1000, 0.004, 5)[:, None]
        by *= 1 + lip * (np.array((0.78, 0.96, 0.98)) - 1 + 0.12 * crust)
        body.v[own, 8:11] = np.minimum(body.v[own, 8:11] * by, 1.6)
        body.save()
    who.man = Wearer(who.folder).man


def ill(who, much):
    """Pale, with dark hollows round the eyes, as after weeks of the flux."""
    for body in who.pieces("body"):
        v = body.v
        own = v[:, 14] == -3
        eyes = v[v[:, 14] == -2, :3]
        if len(eyes):
            for side in (1, -1):
                ball = eyes[eyes[:, 0] * side > 0].mean(0)
                q = v[:, :3] - ball - (0, 0, -0.010)
                hollow = own * np.exp(-((q[:, 0] / 0.021) ** 2) - (q[:, 2] / 0.014) ** 2) * (v[:, 1] < ball[1] + 0.01)
                v[:, 8:11] *= 1 - 0.34 * much * hollow[:, None] * np.array((0.85, 1.0, 0.9))
        body.v[:, 8:11] = np.minimum(v[:, 8:11], 1.99)
        body.save()


def dressed(york, folder, number):
    """The clothes alone are wanted of this man of York."""
    p = CLOTHES[number - 1]
    shutil.rmtree(folder, ignore_errors=True)
    composed(york, p.base, p.takes, p.without, folder)
    who = Wearer(folder)
    for slot, new in p.dyes.items():
        for piece in who.pieces(slot):
            redyed(piece, new)
    outer = "aketon" if who.items("aketon") else "cote"
    if any("hood" in slots for slots in p.takes.values()):
        over(who, "hood", outer)
        tucked(who, "hood", outer, "shirt")
    soiled(who, ("cote", "aketon", "hood", "hose", "shirt"), MUD, 0.38, number)
    dusty(who, 0.30, 0.85, number)
    faded(who, number)
    who.tell()


def cuffed(who, over=0.055):
    """Sleeves that go round his own wrists and hide where his arms begin."""
    for far in (False, True):
        (body,), sleeves = ([p for p in who.pieces(*k) if bool(p.item.get("far")) == far] for k in (("body",), ("cote", "aketon", "shirt")))
        for side in (1, -1):
            v = body.v
            hand = v[(v[:, 0] * side > 0.17) & (abs(v[:, 2] - who.stature - 0.85) < 0.35), :3]
            if len(hand) < 50:
                raise SystemExit(f"{who.folder}: a hand is missing")
            top = hand[:, 2].max()
            wrist = hand[hand[:, 2] > top - 0.025, :2].mean(0)
            arms = [(p, (p.v[:, 0] * side > 0.15) & (p.v[:, 15] > 0.5)) for p in sleeves]
            low = min(p.v[own, 2].min() for p, own in arms if own.any())
            longer = max(over - (top - low), 0)
            for p, own in arms:
                ring = own & (abs(p.v[:, 2] - max(top, low + 0.02)) < 0.02)
                if not ring.any():
                    continue
                aside = np.clip(wrist - p.v[ring, :2].mean(0), -0.03, 0.03)
                share = own * ramp(1.12, 0.92, p.v[:, 2] - who.stature)
                p.v[:, :2] += share[:, None] * aside
                p.v[:, 2] -= share * longer
        for p in sleeves:
            p.save()


def shaved_neck(who):
    """No strands on the throat of a man without a beard."""
    who.tell()
    man, forms = heads.woman(who.folder)
    for body in forms:
        lo, hi, root, _ = men.strands(body)
        men.kept(body, (root[:, 2] < 1535) & (root[:, 1] < 45), lo, hi)
        body.save()
    heads.told(who.folder, man)
    who.man = Wearer(who.folder).man


def stubbled(who, much, seed):
    """Days without a razor. Dark ends of hair take the red out of a skin, or it looks like
    shade."""
    before = [p.v[:, 8:11].copy() for p in who.pieces("body")]
    unshaven(who, much, seed)
    for body, old in zip(who.pieces("body"), before, strict=True):
        share = np.clip(1 - body.v[:, 8] / np.maximum(old[:, 0], 1e-6), 0, 0.9)[:, None]
        body.v[:, 8:11] = old * (1 - share * np.array((1.12, 0.92, 0.74)))
        body.save()


def off_the_neck(who, room=0.0015):
    """Folds of a hood that run through the neck of another man lie on it."""
    for (body,), hoods in zip(*(([p for p in who.pieces(k) if bool(p.item.get("far")) == far] for far in (False, True)) for k in ("body", "hood")), strict=True):
        t = body.t[: body.item["sections"][0]["triangles"]]
        t = t[(abs(body.v[t, 2] - who.stature - 1.46) < 0.08).all(1) & (np.linalg.norm(body.v[t, :2].mean(1), axis=1) > 0.03)]
        for hood in hoods:
            v = hood.v
            own = np.flatnonzero((abs(v[:, 2] - who.stature - 1.46) < 0.06) & (abs(v[:, 0]) < 0.11))
            f, w, away = Near(body.v[:, :3].astype(float), t)(v[own, :3].astype(float), None, 6)
            foot, up = ((w[..., None] * body.v[t[f], k]).sum(1) for k in (slice(0, 3), slice(4, 7)))
            high = ((v[own, :3] - foot) * up).sum(1)
            push = np.where(away < 0.012, np.clip(room - high, 0, 0.010), 0)
            # What lies round about goes along.
            d, k = cKDTree(v[own, :3]).query(v[own, :3], 16)
            push = np.maximum(push, (push[k] * ramp(0.012, 0.0, d)).max(1))
            v[own, :3] += push[:, None] * up
            hood.save()


def slots(folder):
    return tuple(dict.fromkeys(i["slot"] for i in Wearer(folder).man["items"] if i["slot"] != "body"))


def make(lights, york, out, number):
    p, name = HEADS[number - 1], f"soldier-{number}"
    out = out.resolve()
    clothes, kit, folder = out / f".clothes-{number}", out / f".kit-{number}", out / str(number)
    for old in (kit, folder):
        shutil.rmtree(old, ignore_errors=True)
    try:
        dressed(york, clothes, number)
        composed(lights, p.base, {clothes: slots(clothes)}, slots(lights / p.base), kit)
        skin = living.Skin(uneven=0.45, red=0.25, freckles=0.0, marks=0.15, moles=0.3, threads=0.1, spots=0.0, tired=0.5, weather=0.1 if p.sick else 0.9)
        looks = dict(traits=p.traits, within=2.3, skin=skin, calm=0.7) | p.looks
        person = crowd.Person(name, p.base, "commoner", (), "An archer of the company", p.age, hair=p.hair, skin="pale" if p.sick else "field", looks=looks)
        crowd.make(kit, folder, person, lights / "apprentice")
    finally:
        for old in (kit, clothes):
            shutil.rmtree(old, ignore_errors=True)
    who = Wearer(folder)
    if who.items("hood"):
        # It has come down upon the shoulders of another man.
        off_the_neck(who)
        tucked(who, "hood", "aketon" if who.items("aketon") else "cote", "shirt")
        who.tell()
    cuffed(who)
    if p.looks.get("beard", "gone") == "gone":
        shaved_neck(who)
    if p.stubble:
        stubbled(who, p.stubble, number)
    toned(who, ILL if p.sick else BURNT, 0 if p.sick or who.items("hood") else 1.43)
    if p.sick:
        ill(who, p.sick)
    # Legs and feet of a source who went bare-legged lie in hose and boots now.
    s = who.stature
    fewer_skin(who, lambda q: (q[..., 2].max(1) - s < 0.62) & (q[..., 2].min(1) - s > -0.2) & (abs(q[..., 0]).max(1) < 0.24))
    who.tell()


def faded(who, seed, much=0.30):
    """Shoulders and hoods that the sun of a summer has bleached."""
    for piece in who.pieces("cote", "hood", "aketon"):
        v = piece.v
        up = np.clip(v[:, 6], 0, 1) * ramp(1.0, 1.35, v[:, 2] - who.stature)
        share = much * up * (0.8 + 0.4 * noise(v[:, :3], 0.09, seed + 20))
        light = v[:, 8:11].mean(1, keepdims=True) * 1.35 + 0.012
        v[:, 8:11] += np.clip(share, 0, 0.6)[:, None] * (light - v[:, 8:11])
        piece.save()


def main(lights, york, out, *numbers):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for number in map(int, numbers or range(1, len(HEADS) + 1)):
        make(Path(lights), Path(york), out, number)
        print(number, HEADS[number - 1].base, "is made")


if __name__ == "__main__":
    main(*sys.argv[1:])
