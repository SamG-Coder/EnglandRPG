"""The people who come into the story from outside, each made from the light men.

python tools/people/story.py LIGHT_MEN OUT [NAME ...]
python tools/people/story.py LIGHT_MEN OUT cecily FINISHED_WOMEN LIGHT_WOMEN

LIGHT_MEN holds the light men of crowd.py. OUT gets one folder for each name of
assets/story/residents.json in PEOPLE. All light people stand in one frame, so the
clothes of one fit another. `Stranger.takes` says what he has from whom, `without`
what he does not wear, and `after` what is sewn, hung or worn down at the end.

All of them are invented (C). What they wear keeps within docs/history/ranks.md.
Lengths are metres in the files, over the sole of the first resident.
"""

import json
import os
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

import crowd
import living
import numpy as np
import strands
from scipy.ndimage import gaussian_filter1d, minimum_filter1d
from skull import ramp

LEATHER = 11.4  # repeats of the map of calfskin in a metre
BLUE, RED = (0.024, 0.054, 0.122), (0.205, 0.024, 0.018)  # deep woad and strong madder
LIGHTS, HAIRS = Path("out/men-light"), Path("out/people-new/hair")
SOLE, HIP = -0.02, 0.94  # of the first resident
DUST = np.array((0.235, 0.195, 0.145))


class Piece:
    """One garment of a light man, near or far, open for changes."""

    def __init__(self, folder, item):
        self.path, self.item = Path(folder) / (item["asset"] + ".bin"), item
        raw = self.path.read_bytes()
        self.v = np.frombuffer(raw, "<f4", 16 * item["vertices"]).reshape(-1, 16).copy()
        self.t = np.frombuffer(raw, "<u4", offset=self.v.nbytes).reshape(-1, 3).copy()

    def save(self):
        self.item.update(vertices=len(self.v), triangles=len(self.t))
        fresh = self.path.with_suffix(".fresh")
        with fresh.open("wb") as f:
            self.v.astype("<f4").tofile(f)
            self.t.astype("<u4").tofile(f)
        fresh.replace(self.path)


class Wearer:
    """A folder with somebody in it."""

    def __init__(self, folder):
        self.folder = Path(folder)
        self.man = json.loads((self.folder / "resident.json").read_text())
        self.stature = self.man["motion"]["stature"]

    def items(self, *slots):
        return [i for i in self.man["items"] if i["slot"] in slots]

    def pieces(self, *slots):
        return [Piece(self.folder, i) for i in self.items(*slots)]

    def add(self, slot, v, t, swatch, fabric, far, layer="cloth", binding="sewn"):
        asset = f"{slot}-{'far' if far else 'near'}"
        item = dict(slot=slot, asset=asset, vertices=len(v), triangles=len(t), sections=[dict(layer=layer, triangles=len(t))])
        if binding:
            item["sections"][0]["binding"] = binding
        if swatch:
            item |= dict(swatch=swatch, fabric=fabric)
        if far:
            item["far"] = True
        with (self.folder / f"{asset}.bin").open("wb") as f:
            v.astype("<f4").tofile(f)
            t.astype("<u4").tofile(f)
        self.man["items"].append(item)

    def tell(self):
        path = self.folder / "resident.json"
        path.unlink()
        path.write_text(json.dumps(self.man))


def composed(lights, base, takes, without, out):
    """A light man with clothes of others."""
    me = Wearer(lights / base if (lights / base).exists() else out.parents[1] / base)
    out.mkdir(parents=True)
    given = [(me, i) for i in me.man["items"] if i["slot"] not in without and not any(i["slot"] in slots for slots in takes.values())]
    for other, slots in takes.items():
        source = Wearer(lights / other)
        given += [(source, i) for i in source.items(*slots)]
    for source, item in given:
        raw = (source.folder / (item["asset"] + ".bin")).read_bytes()
        if source is me:
            os.link(source.folder / (item["asset"] + ".bin"), out / (item["asset"] + ".bin"))
        else:
            v = np.frombuffer(raw, "<f4", 16 * item["vertices"]).reshape(-1, 16).copy()
            if item["slot"] == "hose":
                # Legs are longer on a taller man, and everybody stands on the ground.
                v[:, 2] = SOLE + (v[:, 2] - SOLE) * (HIP + me.stature - SOLE) / (HIP + source.stature - SOLE)
            elif item["slot"] != "boots":
                v[:, 2] += me.stature - source.stature
            (out / (item["asset"] + ".bin")).write_bytes(v.tobytes() + raw[v.nbytes :])
        for path in source.folder.glob(f"{item.get('swatch') or '-'}.maps"):
            if not (out / path.name).exists():
                os.link(path, out / path.name)
    man = dict(me.man, items=[i for _, i in given])
    (out / "resident.json").write_text(json.dumps(man))
    return out


def dye(piece, old, new, least=0.15):
    """Another dye in the same worn cloth, whatever the old one was."""
    v, old, new = piece.v, np.array(old), np.array(new)
    share = v[:, 8:11] / old
    depth = share.min(1)
    own = (share.max(1) < 2.1 * depth + 0.25) & (v[:, 7] < 0.2) & (depth > least) & (depth < 2.0)
    v[own, 8:11] = np.maximum(v[own, 8:11] + depth[own, None].clip(0.0, 1.5) * (new - old), 0.004)


def noise(p, wide, seed):
    """Smooth patches from -1 to 1 in space."""
    r = np.random.default_rng(seed)
    out = np.zeros(len(p))
    for k in range(3):
        way = r.normal(size=(10, 3))
        way *= 2 ** (0.8 * k) / wide / np.linalg.norm(way, axis=1, keepdims=True)
        out += np.sin(2 * np.pi * (p @ way.T) + r.uniform(0, 6.3, 10)).sum(1) / 4.5 / 1.6**k
    return np.clip(out / 1.6, -1, 1)


def dusty(who, high, much, seed):
    """The road on his boots, his hose and the hem of his coat."""
    for piece in who.pieces("boots", "hose", "cote"):
        z = piece.v[:, 2]
        low = z.min() if piece.item["slot"] == "boots" else -0.02
        reach = high if piece.item["slot"] != "cote" else 0.12
        low = z.min() if piece.item["slot"] == "cote" else low
        share = much * np.exp(-(((z - low) / reach) ** 1.4)) * (1 + 0.45 * noise(piece.v[:, :3], 0.05, seed))
        share = np.clip(share * (1.0 if piece.item["slot"] == "boots" else 0.45), 0, 0.85)[:, None]
        piece.v[:, 8:11] = (1 - share) * piece.v[:, 8:11] + share * DUST
        piece.save()


def front(piece, x, z, wide=0.018):
    """How far forward a coat reaches at these heights beside the middle."""
    v = piece.v[piece.v[:, 15] < 0.5] if piece.v[:, 15].any() else piece.v
    near = v[(abs(v[:, 0] - x) < wide) & (v[:, 1] < 0.02)]
    y = np.array([near[abs(near[:, 2] - k) < 0.012, 1].min(initial=np.inf) for k in z])
    ok = np.flatnonzero(np.isfinite(y))
    ok = ok[np.argsort(z[ok])]
    return np.interp(z, z[ok], y[ok])


def ribbon(path, side, wide, thick, colour, tint=0.0, repeat=LEATHER, rough=0.038, tip=0.05, seed=0):
    """A strap along a path. `side` says for each place of it where its breadth lies."""
    path, side = np.asarray(path, float), np.asarray(side, float)
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    along = np.gradient(path, axis=0)
    along /= np.linalg.norm(along, axis=1, keepdims=True)
    side = side - (side * along).sum(1, keepdims=True) * along
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    out = np.cross(side, along)
    # Its edges are rounded, and its end is cut to a point.
    ring = np.array([(-1, 0), (-0.93, 0.8), (-0.6, 1), (0, 1), (0.6, 1), (0.93, 0.8), (1, 0), (0.93, -0.8), (0, -1), (-0.93, -0.8)])
    small = np.clip((run[-1] - run) / tip, 0.0, 1.0) ** 0.7 if tip else np.ones(len(run))
    a, b = 0.5 * wide * np.maximum(small, 0.12)[:, None] * ring[None, :, 0], 0.5 * thick * ring[None, :, 1]
    p = path[:, None] + a[..., None] * side[:, None] + b[..., None] * out[:, None]
    n = (ring[None, :, 0] * abs(ring[None, :, 0]) ** 5)[..., None] * side[:, None] + ring[None, :, 1, None] * out[:, None]
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    m, k = len(path), len(ring)
    v = np.zeros((m * k, 16), "f4")
    v[:, :3], v[:, 4:7] = p.reshape(-1, 3), n.reshape(-1, 3)
    v[:, 3], v[:, 7] = 0.95, rough
    worn = 1.0 + 0.16 * noise(v[:, :3], 0.03, seed) + 0.25 * np.tile(abs(ring[:, 0]) > 0.9, m) + tint
    v[:, 8:11] = np.array(colour) * worn[:, None]
    v[:, 12] = np.repeat(run * repeat, k)
    v[:, 13] = np.tile(ring[:, 0] * 0.5 * wide * repeat, m)
    v[:, 14] = -3
    i, j = np.meshgrid(np.arange(m - 1), np.arange(k), indexing="ij")
    q = np.stack((i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j), -1).reshape(-1, 4)
    t = np.concatenate((q[:, :3], q[:, [0, 2, 3]]))
    ends = [[0, x + 1, x] for x in range(1, k - 1)] + [[(m - 1) * k, (m - 1) * k + x, (m - 1) * k + x + 1] for x in range(1, k - 1)]
    t = np.concatenate((t, ends))
    f = np.cross(v[t[:, 1], :3] - v[t[:, 0], :3], v[t[:, 2], :3] - v[t[:, 0], :3])
    wrong = (f * v[t, 4:7].sum(1)).sum(1) < 0
    t[wrong] = t[wrong][:, [0, 2, 1]]
    return v, t.astype("<u4")


def joined(*parts):
    v, t, n = [], [], 0
    for a, b in parts:
        v.append(a)
        t.append(b + n)
        n += len(a)
    return np.concatenate(v), np.concatenate(t).astype("<u4")


def long_belt(who, colour=(0.150, 0.070, 0.032)):
    """A belt that was made for a broader man. What is left of it beyond the buckle goes
    round under itself and hangs down before his left thigh."""
    for girdle in who.pieces("girdle"):
        far = bool(girdle.item.get("far"))
        old = np.median(girdle.v[:, 8:11], axis=0)
        girdle.v[:, 8:11] = np.clip(girdle.v[:, 8:11] / old * np.array(colour), 0.004, 0.6)
        girdle.save()
        cote = next(p for p in who.pieces("cote") if bool(p.item.get("far")) == far)
        g = girdle.v[girdle.v[:, 1] < -0.1]
        z = np.median(g[abs(g[:, 0]) < 0.05][:, 2])
        x = np.linspace(0.012, 0.078, 14)
        y = np.array([g[abs(g[:, 0] - k) < 0.012, 1].min() for k in x])
        out = gaussian_filter1d(minimum_filter1d(y, 3), 1.2) - 0.0032
        flat = np.column_stack((x, out, np.full(len(x), z)))
        # Down over the belt, then as gravity has it on the front of the coat.
        down = np.linspace(z - 0.004, z - 0.43, 16 if far else 46)
        under = front(cote, 0.098, down)
        under = gaussian_filter1d(minimum_filter1d(under, 7), 2.5, mode="nearest") - 0.0062
        lean = 0.092 + 0.010 * ramp(z, z - 0.05, down) + 0.012 * np.sin((z - down) * 7.0)
        turn = np.column_stack((np.linspace(0.080, 0.092, 5), np.linspace(out[-1] - 0.001, min(under[0], out[-1]) - 0.004, 5), z + np.array((0.0, 0.004, 0.006, 0.004, 0.0))))
        first = ribbon(flat, np.tile((0, 0, 1.0), (len(flat), 1)), 0.026, 0.0034, colour, tip=0, seed=3)
        knot = np.concatenate((turn, np.column_stack((lean, under, down))))
        side = np.tile((1.0, -0.12, 0.0), (len(knot), 1))
        side[:5] = np.column_stack((np.linspace(0.2, 1, 5), np.zeros(5), np.linspace(1, 0.1, 5)))
        last = ribbon(knot, side, 0.026, 0.0034, colour, seed=4)
        who.add("ends", *joined(first, last), girdle.item["swatch"], "leather", far)


def turned(points, wide, colour, centre, lean=(0.0, 0.0), sides=14, rough=0.038, seed=0):
    """Something round that hangs upright: `wide` is its radius at each height of
    `points`, below `centre`. `lean` is how far its end stands off to the side and front."""
    z, wide = np.asarray(points, float), np.asarray(wide, float)
    a = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    share = (z / max(z[-1], 1e-6))[:, None]
    p = np.stack((wide[:, None] * np.cos(a) + share * lean[0], wide[:, None] * np.sin(a) + share * lean[1], np.repeat(-z[:, None], sides, 1)), -1)
    slope = np.gradient(wide, z)[:, None]
    n = np.stack((np.cos(a) + 0 * slope, np.sin(a) + 0 * slope, np.repeat(slope, sides, 1)), -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    m = len(z)
    v = np.zeros((m * sides, 16), "f4")
    v[:, :3], v[:, 4:7] = p.reshape(-1, 3) + centre, n.reshape(-1, 3)
    v[:, 3], v[:, 7], v[:, 14] = 0.95, rough, -3
    v[:, 8:11] = np.repeat(np.atleast_2d(colour) * np.ones((m, 1)), sides, 0) * (1.0 + 0.15 * noise(v[:, :3], 0.02, seed))[:, None]
    v[:, 12], v[:, 13] = np.tile(a, m) * wide.max() * LEATHER, np.repeat(z, sides) * LEATHER
    i, j = np.meshgrid(np.arange(m - 1), np.arange(sides), indexing="ij")
    q = np.stack((i * sides + j, (i + 1) * sides + j, (i + 1) * sides + (j + 1) % sides, i * sides + (j + 1) % sides), -1).reshape(-1, 4)
    t = np.concatenate((q[:, :3], q[:, [0, 2, 3]]))
    f = np.cross(v[t[:, 1], :3] - v[t[:, 0], :3], v[t[:, 2], :3] - v[t[:, 0], :3])
    wrong = (f * v[t, 4:7].sum(1)).sum(1) < 0
    t[wrong] = t[wrong][:, [0, 2, 1]]
    return v, t.astype("<u4")


def pen_case(who, x=-0.105, leather=(0.050, 0.026, 0.016)):
    """A case of leather for the pens with a small horn of ink beside it, both on cords
    from his girdle."""
    for cote in who.pieces("cote"):
        far = bool(cote.item.get("far"))
        girdle = next(p for p in who.pieces("girdle") if bool(p.item.get("far")) == far)
        g = girdle.v[(girdle.v[:, 1] < 0) & (abs(girdle.v[:, 0] - x) < 0.02)]
        top, y = g[:, 2].max(), g[:, 1].min()
        z = np.linspace(top - 0.02, top - 0.26, 13)
        coat = front(cote, x, z)
        parts, sides = [], 8 if far else 16
        for at, first, points, wide in (
            # The case with its cap, and the horn.
            (x, 0.055, (0, 0.002, 0.004, 0.048, 0.0485, 0.052, 0.0525, 0.150, 0.156, 0.158), (0.0005, 0.013, 0.0145, 0.0145, 0.0160, 0.0160, 0.0138, 0.0128, 0.011, 0.0005)),
            (x + 0.040, 0.075, (0, 0.002, 0.006, 0.010, 0.0105, 0.030, 0.042, 0.050, 0.053), (0.0005, 0.006, 0.0066, 0.0066, 0.009, 0.0135, 0.0125, 0.008, 0.0005)),
        ):
            start = top - first
            low = float(np.interp(-start, -z, coat))
            lower = float(np.interp(-(start - points[-1]), -z, coat))
            r = max(wide)
            stand = min(low, lower, y + 0.01) - r - 0.001
            parts.append(turned(points, wide, leather, (at, stand, start), sides=sides, seed=int(1e3 * abs(at))))
            for side in (-1, 1):
                a = np.linspace(0, 1, 7)
                cord = np.column_stack((at + side * (0.004 + 0.007 * a), np.interp(a, (0, 0.6, 1), (y - 0.004, y - 0.004, stand)), top + 0.001 - a * (first + 0.012)))
                parts.append(ribbon(cord, np.tile((1.0, 0, 0), (7, 1)), 0.0032, 0.0026, (0.16, 0.12, 0.08), tip=0))
        who.add("ends", *joined(*parts), girdle.item["swatch"], "leather", far)


def hood_tail(who, long, wide=0.030):
    """The tail that hangs from the point of a hood behind his back."""
    for hood in who.pieces("hood"):
        far = bool(hood.item.get("far"))
        v = hood.v
        back = v[(abs(v[:, 0]) < 0.03) & (v[:, 1] > 0.05)]
        start = back[np.argmax(back[:, 1] + 0.3 * back[:, 2])]
        cote = next(p for p in who.pieces("cote") if bool(p.item.get("far")) == far)
        z = np.linspace(start[2] + 0.01, start[2] - long, 8 if far else 26)
        cloth = np.concatenate((v[abs(v[:, 0]) < 0.03], cote.v[abs(cote.v[:, 0]) < 0.03]))
        y = np.array([cloth[abs(cloth[:, 2] - k) < 0.014, 1].max(initial=-1.0) for k in z])
        y = gaussian_filter1d(np.where(y > 0, y, np.interp(z, z[y > 0][::-1], y[y > 0][::-1])), 1.0, mode="nearest") + 0.0065
        y[0] = start[1] - 0.012
        path = np.column_stack((start[0] + 0.012 * np.sin((z[0] - z) * 9), y, z))
        colour = np.median(v[:, 8:11], axis=0)
        a, t = ribbon(path, np.tile((1.0, 0, 0), (len(z), 1)), wide, 0.009, colour, repeat=5.0, rough=float(np.median(v[:, 7])), tip=0.03, seed=7)
        hood.t = np.concatenate((hood.t, t + len(hood.v)))
        hood.v = np.concatenate((hood.v, a))
        hood.item["sections"][-1]["triangles"] = len(hood.t)
        hood.save()


def gilbert(who):
    for piece in who.pieces("cote", "hood"):
        dye(piece, crowd.WORN["habit"], (0.026, 0.030, 0.044) if piece.item["slot"] == "cote" else (0.070, 0.015, 0.024))
        piece.save()
    hood_tail(who, 0.26)
    pen_case(who)


def palmer(who):
    for piece in who.pieces("cote"):
        dye(piece, crowd.WORN["russet"], (0.112, 0.084, 0.054))
        piece.save()
    for piece in who.pieces("hood"):
        dye(piece, crowd.WORN["blue"], (0.060, 0.066, 0.028))
        piece.save()
    slim_neck(who, 0.93)
    slimmer(who, "hose", "cote")
    hem = min(p.v[p.v[:, 15] < 0.5, 2].min() for p in who.pieces("cote"))
    for piece in who.pieces("hose"):
        # Thighs like his come through that coat, and nobody sees them below it.
        faces_of(piece, piece.v[piece.t, 2].max(1) < hem + 0.13)
        piece.save()
    for piece in who.pieces("shirt"):
        faces_of(piece, piece.v[piece.t, 2].max(1) - who.stature < 1.30)
        piece.save()
    dusty(who, 0.16, 0.5, 8)


# What age, want and work have done to clothes.


def faces_of(piece, keep):
    """The piece with these faces alone."""
    ids, t = np.unique(piece.t[keep], return_inverse=True)
    piece.v, piece.t = piece.v[ids], t.reshape(-1, 3).astype("<u4")
    piece.item["sections"][-1]["triangles"] = len(piece.t)


def torn(who, places, hem, seed):
    """Tears in a coat, through which old linen shows, and a hem that has frayed."""
    for cote in who.pieces("cote"):
        v, t = cote.v, cote.t
        middle, n = v[t, :3].mean(1), v[t, 4:7].mean(1)
        waver = noise(middle, 0.035, seed)
        gone = np.zeros(len(t), bool)
        for x, z, long, wide, lean in places:
            on = (abs(n[:, 1]) > 0.2) & (middle[:, 1] < -0.02) & (v[t, 15].max(1) < 0.5)
            a, b = middle[:, 0] - x, middle[:, 2] - z - who.stature
            a, b = a * np.cos(lean) + b * np.sin(lean), b * np.cos(lean) - a * np.sin(lean)
            gone |= on & ((a / wide) ** 2 + (b / long) ** 2 < 1 + 0.55 * waver)
        low = v[v[:, 15] < 0.5, 2].min()
        turn = np.arctan2(middle[:, 1], middle[:, 0])
        steps = 0.5 + 0.5 * np.sin(turn * 5 + seed) * np.sin(turn * 13 + 2) + 0.35 * waver
        frayed = (v[t, 15].max(1) < 0.5) & (middle[:, 2] < low + hem * np.clip(steps, 0, 1.4))
        # Linen behind the tears.
        outer = gone & (n[:, 1] < 0)
        ids, back = np.unique(t[outer], return_inverse=True)
        linen = v[ids].copy()
        linen[:, :3] -= 0.0030 * linen[:, 4:7]
        linen[:, 8:11] = np.array((0.36, 0.31, 0.225)) * (0.78 + 0.22 * noise(linen[:, :3], 0.03, seed + 1))[:, None]
        # Threads at the edges have lost their dye.
        edge = np.zeros(len(v), bool)
        edge[t[gone | frayed]] = True
        v[edge, 8:11] = 0.55 * v[edge, 8:11] + 0.45 * np.array((0.21, 0.185, 0.15))
        keep = np.flatnonzero(~(gone | frayed))
        cote.t = np.concatenate((t[keep], back.reshape(-1, 3) + len(v)))
        cote.v = np.concatenate((v, linen))
        faces_of(cote, slice(None))
        cote.save()


def soiled(who, slots, colour, much, seed):
    """Old dirt in patches."""
    for piece in who.pieces(*slots):
        share = much * np.clip(0.5 + 0.7 * noise(piece.v[:, :3], 0.11, seed), 0, 1)[:, None]
        piece.v[:, 8:11] = (1 - share) * piece.v[:, 8:11] + share * np.array(colour)
        piece.save()


def straw_shoes(who, seed=3):
    """Straw wound round shoes whose soles come off."""
    r = np.random.default_rng(seed)
    for boots in who.pieces("boots"):
        far = bool(boots.item.get("far"))
        parts = []
        for side in (1, -1):
            foot = boots.v[boots.v[:, 0] * side > 0]
            ways = [((0, 1, 0), at, 0.0) for at in (-0.150, -0.138, -0.085, -0.073)] + [((0, 0.62, 0.78), 0.022, 0.0), ((0, 0.0, 1.0), 0.115, 0.0)]
            for way, at, _ in ways:
                way = np.array(way) / np.linalg.norm(way)
                q = foot[abs(foot[:, :3] @ way - at) < 0.007, :3]
                if way[2] < 0.5:
                    q = q[q[:, 2] < 0.13]
                if len(q) < 12:
                    continue
                middle = (q.min(0) + q.max(0)) / 2
                e1 = np.array((1.0, 0, 0))
                e2 = np.cross(way, e1)
                a = np.arctan2((q - middle) @ e2, (q - middle) @ e1)
                far_ = np.linalg.norm(q - middle, axis=1)
                turn = np.linspace(-np.pi, np.pi, 14 if far else 30)
                out = np.array([far_[abs(np.angle(np.exp(1j * (a - k)))) < 0.22].max(initial=0.0) for k in turn])
                out = np.where(out > 0, out, np.median(out[out > 0]))
                for k in range(2 if far else 6):
                    wind = turn * 4 + k * 2 * np.pi / 6
                    rr = out + 0.0035 + 0.0022 * np.cos(wind)
                    p = middle + (rr * np.cos(turn))[:, None] * e1 + (rr * np.sin(turn))[:, None] * e2 + (0.0040 * np.sin(wind) + r.normal(0, 0.0006, len(turn)))[:, None] * way
                    p[:, 2] = np.maximum(p[:, 2], -0.0195)
                    colour = np.array((0.34, 0.245, 0.095)) * r.uniform(0.65, 1.15)
                    parts.append(ribbon(p, np.tile(way, (len(p), 1)), 0.0034 if not far else 0.006, 0.0022, colour, tip=0, seed=int(r.integers(99))))
                if not far:
                    for _ in range(5):
                        start = p[len(p) // 2 + r.integers(-4, 5)] + (0, 0, 0.002)
                        end = start + r.normal(0, 0.022, 3) + (0.0, 0.0, 0.022)
                        parts.append(ribbon(np.linspace(start, end, 4), np.tile((1.0, 0.2, 0), (4, 1)), 0.0026, 0.0014, np.array((0.37, 0.27, 0.11)) * r.uniform(0.7, 1.1), tip=0.01))
        who.add("straw", *joined(*parts), "calfskin", "leather", far, binding=None)


def unshaven(who, much=0.30, seed=1):
    """Five days without a razor."""
    import heads

    who.tell()
    for body in heads.woman(who.folder)[1]:
        rows, columns = body.at()
        own = np.flatnonzero(body.mapped)
        side = abs(columns)
        share = ramp(352, 338, rows) * ramp(176, 205, rows) * ramp(372, 330, side) * np.where(rows > 290, 1 - ramp(108, 84, side) * ramp(292, 300, rows) * ramp(334, 326, rows), 1.0)
        cheek = ramp(345, 215, side + 0.55 * np.maximum(rows - 300, 0))
        share = np.clip(share * np.maximum(cheek, 0.35) * (0.8 + 0.35 * noise(body.p[own] / 1000, 0.012, seed)), 0, 1)
        body.v[own, 8:11] *= 1 - much * share[:, None] * np.array((0.80, 0.92, 0.95))
        body.save()
    who.man = json.loads((who.folder / "resident.json").read_text())


def inky(who, seed=2):
    """Ink on the fingers that hold the pen."""
    for body in who.pieces("body"):
        v = body.v
        hand = (v[:, 0] < -0.2) & (v[:, 2] - who.stature < 0.80) & (v[:, 2] > 0.4) & (v[:, 14] == -3)
        front_ = np.quantile(v[hand, 1], 0.55)
        tip = v[hand, 2].min()
        share = hand * ramp(front_ + 0.012, front_ - 0.012, v[:, 1]) * ramp(tip + 0.105, tip + 0.050, v[:, 2])
        ends = ramp(tip + 0.060, tip + 0.035, v[:, 2])
        share = np.clip(share * np.maximum(0.93 * ends, 0.45 + 0.9 * noise(v[:, :3], 0.016, seed)), 0, 0.93)[:, None]
        v[:, 8:11] = (1 - share) * v[:, 8:11] + share * np.array((0.020, 0.018, 0.030))
        body.save()


def hands_only(who, wrist=0.884):
    """Arms that end inside the sleeves of another man's gown, which hang a little more
    to the front than his did."""
    for cote in who.pieces("cote"):
        v = cote.v
        arm = v[:, 15] > 0.5
        z = v[:, 2] - who.stature
        v[arm, 1] -= 0.024 * ramp(1.08, 0.88, z[arm])
        v[arm, 0] += np.sign(v[arm, 0]) * 0.004 * ramp(1.08, 0.88, z[arm])
        cote.save()
    fewer_skin(who, lambda p: (abs(p[..., 0]).min(1) > 0.2) & (p[..., 2].min(1) - who.stature > wrist) & (p[..., 2].max(1) - who.stature < 1.25))


def no_feet(who):
    """Feet that are inside shoes now."""
    fewer_skin(who, lambda p: p[..., 2].min(1) <= 0.35)


def fewer_skin(who, gone):
    for body in who.pieces("body"):
        n = body.item["sections"][0]["triangles"]
        skin = body.t[:n]
        keep = ~gone(body.v[skin, :3])
        first = body.item["sections"][0]["triangles"] = int(keep.sum())
        rest = body.t[n:]
        ids, t = np.unique(np.concatenate((skin[keep], rest)), return_inverse=True)
        body.v, body.t = body.v[ids], t.reshape(-1, 3).astype("<u4")
        assert first < len(body.t)
        body.save()


def shorter(who, hem):
    """A gown that was cut for somebody smaller."""
    for cote in who.pieces("cote"):
        v = cote.v
        skirt = (v[:, 15] < 0.5) & (v[:, 2] - who.stature < 0.93)
        low = v[skirt, 2].min()
        top = 0.93 + who.stature
        v[skirt, 2] = top - (top - v[skirt, 2]) * (top - hem) / (top - low)
        cote.save()


def tall_boots(who, high=0.47, leather=(0.092, 0.043, 0.022)):
    """Boots for a horse, up to the knee: soft leather over his hose."""
    for hose in who.pieces("hose"):
        v = hose.v
        top = high + 0.10 * who.stature
        own = v[:, 2] < top + 0.004 * noise(v[:, :3], 0.06, 2)
        near = np.exp(-(((v[:, 2] - top + 0.012) / 0.012) ** 2))
        side = np.sign(v[:, 0])
        for k in (1, -1):
            leg = side == k
            for z0 in np.arange(0.02, top + 0.02, 0.02):
                ring = leg & (v[:, 2] >= z0) & (v[:, 2] < z0 + 0.02)
                if ring.sum() > 5:
                    middle = v[ring, :2].mean(0)
                    off = v[ring, :2] - middle
                    size = np.linalg.norm(off, axis=1, keepdims=True)
                    v[ring, :2] += off / np.maximum(size, 1e-5) * ((0.0035 + 0.004 * near[ring]) * own[ring])[:, None]
        worn = 1 + 0.3 * noise(v[:, :3], 0.05, 6)
        v[own, 8:11] = (np.array(leather) * worn[:, None])[own]
        v[own, 7] = 0.040
        hose.save()
    for boots in who.pieces("boots"):
        old = np.median(boots.v[:, 8:11], axis=0)
        boots.v[:, 8:11] = np.clip(boots.v[:, 8:11] / old * np.array(leather), 0.004, 0.5)
        boots.save()


def big_purse(who, times=1.45):
    for purse in who.pieces("purse"):
        v = purse.v
        top = v[:, 2].max()
        at = np.array((np.median(v[:, 0]), v[:, 1].max(), top))
        v[:, :3] = at + (v[:, :3] - at) * (times, 0.5 + 0.5 * times, times)
        purse.save()


def slim_neck(who, times):
    """A neck that fits into the hood of another man."""
    for body in who.pieces("body"):
        v = body.v
        z = v[:, 2] - who.stature
        own = (abs(v[:, 0]) < 0.12) & (v[:, 14] == -3)
        share = own * ramp(1.40, 1.435, z) * ramp(1.500, 1.478, z)
        middle = np.array((0.0, np.median(v[own & (abs(z - 1.46) < 0.01), 1])))
        v[:, :2] = middle + (v[:, :2] - middle) * (1 - (1 - times) * share)[:, None]
        body.save()


def lifted(who, much, slot="hood"):
    """The back of a hood that lies closer to the neck, where the skin of another ends
    higher."""
    for hood in who.pieces(slot):
        v = hood.v
        z = v[:, 2] - who.stature
        high = ramp(1.40, 1.47, z) * ramp(0.16, 0.05, abs(v[:, 0])) * ramp(-0.045, 0.02, v[:, 1])
        v[:, 2] += much * high
        v[:, 1] -= 0.45 * much * high * ramp(0.03, 0.08, v[:, 1])
        hood.save()


def neat_collar(who, rounds=14):
    """The edge of a shirt at the neck without the jags that few faces leave."""
    from weld import Skin

    for shirt in who.pieces("shirt"):
        v = shirt.v
        z = v[:, 2] - who.stature
        share = (ramp(1.345, 1.375, z) * (v[:, 15] < 0.5))[:, None]
        now = 1000.0 * v[:, :3].astype(float)
        mesh = Skin(now, shirt.t)
        for _ in range(rounds):
            q = mesh.p
            q = q + 0.6 * (mesh.mean(q) - q)
            moved = mesh.moved(now, q)
            now = now + share * (moved - now)
            mesh = Skin(now, shirt.t)
        v[:, :3] = now / 1000.0
        shirt.save()


#: The upper teeth from the middle outward: how broad each is and how far it reaches
#: below the line of the lips, in millimetres. *Estimate*, after the usual sizes.
TEETH = ((8.4, 3.5), (6.6, 2.7), (7.5, 3.2), (6.9, 2.1), (6.7, 1.4))


def teeth(who, seed=1, white=(0.64, 0.545, 0.385)):
    """The upper teeth, which the light forms and the full ones lack. They sit fast in the
    head behind the lips and are seen when he speaks. The hollow of the mouth is there, and
    it gets the dark red of a mouth instead of black."""
    import anthropometry
    import heads

    who.tell()
    man, forms = heads.woman(who.folder)
    r = np.random.default_rng(seed)
    m = anthropometry.landmarks(forms[0])
    line, back = m["sto"][2], m["sto"][1] + 6.2
    wide = [w * r.uniform(0.96, 1.04) for w, _ in TEETH]
    edge = np.r_[0, np.cumsum(wide)]
    parts = []
    for side in (1, -1):
        for k, (_, low) in enumerate(TEETH):
            u, h = np.linspace(-1, 1, 9), np.linspace(0, 1, 8)
            run = edge[k] + (u + 1) / 2 * wide[k]
            # Along the arch, which is a bow that opens to the back.
            s = np.linspace(0, 45, 300)
            x = np.cumsum(np.r_[0, 1 / np.sqrt(1 + (0.066 * np.linspace(0, 27, 299)) ** 2)] * s[1])
            x = np.interp(run, s, x)
            y = back + 0.033 * x**2
            turn = np.arctan(0.066 * x)
            low_ = low + r.normal(0, 0.18)
            tip = low_ - (0.9 if k == 2 else 0.45) * abs(u) ** (1.4 if k == 2 else 4)
            z = line - tip[None] + h[:, None] * (9.5 + tip[None])
            # Round to its neighbours, thin at its edge, and a little out of line.
            deep = 1.15 * abs(u) ** 3.2 + r.normal(0, 0.18)
            deep = deep[None] + 0.9 * (1 - h[:, None]) ** 3 * 0.35 + 0.5 * h[:, None] ** 2
            nx, ny = np.sin(turn), np.cos(turn)
            px, py = x[None] - nx[None] * deep, y[None] + ny[None] * deep
            grid = np.stack((side * px, py, z), -1)
            behind = grid + np.stack((-side * nx, ny, 0 * ny), -1)[None] * np.array(2.6 + 1.6 * h)[:, None, None]
            whole = np.concatenate((grid, behind[:, ::-1]), 1)
            whole = np.concatenate((whole, whole[:, :1]), 1)
            rows, columns = whole.shape[:2]
            v = np.zeros((rows * columns, 16), "f4")
            v[:, :3] = whole.reshape(-1, 3)
            i, j = np.meshgrid(np.arange(rows - 1), np.arange(columns - 1), indexing="ij")
            q = np.stack((i * columns + j, i * columns + j + 1, (i + 1) * columns + j + 1, (i + 1) * columns + j), -1).reshape(-1, 4)
            # Its lower edge is closed.
            cap = np.array([(a, b, 2 * len(u) - 1 - b, 2 * len(u) - 1 - a) for a, b in zip(range(len(u) - 1), range(1, len(u)), strict=True)])
            q = np.concatenate((q, cap))
            t = np.concatenate((q[:, :3], q[:, [0, 2, 3]]))
            middle = v[:, :3].mean(0)
            face = np.cross(v[t[:, 1], :3] - v[t[:, 0], :3], v[t[:, 2], :3] - v[t[:, 0], :3])
            wrong = (face * (v[t, :3].mean(1) - middle)).sum(1) < 0
            t[wrong] = t[wrong][:, [0, 2, 1]]
            face[wrong] *= -1
            n = np.zeros((len(v), 3))
            for c in range(3):
                np.add.at(n, t[:, c], face)
            v[:, 4:7] = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
            high = np.repeat(h, columns)
            tone = np.array(white) * r.uniform(0.88, 1.06) * (0.93 if k == 2 else 1.0)
            colour = tone * (1.0 - 0.28 * np.tile(np.r_[abs(u) ** 6, np.ones(len(u) + 1) * 0.8], rows)[:, None])
            gum = ramp(0.80, 0.90, high + 0.05 * np.tile(np.r_[abs(u) ** 2, np.zeros(len(u) + 1)], rows))[:, None]
            v[:, 8:11] = (1 - gum) * colour + gum * np.array((0.26, 0.085, 0.070))
            v[:, 3], v[:, 7], v[:, 14] = 0.8, 0.030, -1
            parts.append((v, t.astype("<u4")))
    v, t = joined(*parts)
    v[:, :3] = v[:, :3] / 1000.0 + (0, 0, who.stature)
    for body in forms:
        k = np.unique(body.skin)
        p = body.p[k]
        inside = k[(body.v[k, 14] == -1) & (abs(p[:, 0]) < 32) & (p[:, 1] < -55) & (abs(p[:, 2] - line) < 20) & (body.v[k, 8:11].max(1) < 0.05)]
        body.v[inside, 8:11] = (0.055, 0.016, 0.013)
        body.save()
    who.man = man
    who.add("teeth", v, t, None, None, False, binding="head")


def bared(who, *covers, deep=0.030):
    """No skin where cloth lies close over it: a light body has none there, or it would
    come through as he moves."""
    from makehuman import Near

    for body in who.pieces("body"):
        far = bool(body.item.get("far"))
        cloth = [p for p in who.pieces(*covers) if bool(p.item.get("far")) == far]
        n = body.item["sections"][0]["triangles"]
        gone = np.zeros(n, bool)
        middle = body.v[body.t[:n], :3].mean(1)
        some = np.flatnonzero((middle[:, 2] - who.stature > 0.5) & (middle[:, 2] - who.stature < 1.50))
        for piece in cloth:
            v, t = piece.v, piece.t
            # The outside alone.
            up = np.cross(v[t[:, 1], :3] - v[t[:, 0], :3], v[t[:, 2], :3] - v[t[:, 0], :3])
            near = Near(v[:, :3].astype(float), t[(np.linalg.norm(up, axis=1) > 1e-12)])
            f, w, away = near(middle[some], None, 4)
            foot = (w[..., None] * v[near.t[f], :3]).sum(1)
            n_ = (w[..., None] * v[near.t[f], 4:7]).sum(1)
            to = foot - middle[some]
            along = abs((to * n_).sum(1)) / np.maximum(np.linalg.norm(to, axis=1), 1e-9)
            gone[some[(away < deep) & ((along > 0.80) | (away < 0.003))]] = True
        # What shows keeps a little rim that goes on below the cloth.
        _, weld = np.unique(np.round(body.v[:, :3], 5), axis=0, return_inverse=True)
        w = weld.ravel()[body.t[:n]]
        for _ in range(3):
            open_ = np.zeros(w.max() + 1, bool)
            open_[w[~gone]] = True
            gone &= ~open_[w].any(1)
        rest = body.t[n:]
        ids, t = np.unique(np.concatenate((body.t[:n][~gone], rest)), return_inverse=True)
        body.item["sections"][0]["triangles"] = int((~gone).sum())
        body.v, body.t = body.v[ids], t.reshape(-1, 3).astype("<u4")
        body.save()


def slimmer(who, slot, below, times=0.84):
    """Hose that lie well below a coat that was cut for thinner legs."""
    hem = min(p.v[p.v[:, 15] < 0.5, 2].min() for p in who.pieces(below))
    for piece in who.pieces(slot):
        v = piece.v
        for side in (1, -1):
            leg = v[:, 0] * side > 0
            for z in np.arange(hem - 0.04, v[:, 2].max() + 0.02, 0.02):
                ring = leg & (v[:, 2] >= z) & (v[:, 2] < z + 0.02)
                if ring.any():
                    middle = np.median(v[ring, :2], axis=0) * (1.0, 1.0)
                    share = 1 - (1 - times) * ramp(hem - 0.03, hem + 0.05, v[ring, 2])
                    v[ring, :2] = middle + (v[ring, :2] - middle) * share[:, None]
        piece.save()


def hugh(who):
    for piece in who.pieces("cote", "hood"):
        dye(piece, crowd.WORN["habit"], (0.046, 0.039, 0.034) if piece.item["slot"] == "cote" else (0.092, 0.080, 0.062))
        piece.save()
    shorter(who, 0.33)
    bared(who, "cote")
    hands_only(who)


def dune(who):
    for piece in who.pieces("cote", "hood"):
        dye(piece, crowd.WORN["russet" if piece.item["slot"] == "cote" else "blue"], (0.098, 0.088, 0.060) if piece.item["slot"] == "cote" else (0.060, 0.047, 0.036))
        piece.save()
    soiled(who, ("cote", "hood", "hose", "shirt"), (0.060, 0.048, 0.034), 0.55, 4)
    torn(who, ((-0.085, 1.145, 0.050, 0.013, 0.4), (0.075, 0.78, 0.085, 0.017, -0.12), (-0.095, 0.70, 0.045, 0.024, 0.2), (0.02, 0.61, 0.05, 0.012, 0.3)), 0.055, 6)
    unshaven(who)
    slim_neck(who, 0.96)
    straw_shoes(who)


def peter(who):
    no_feet(who)
    for piece in who.pieces("cote", "hood"):
        dye(piece, crowd.WORN["habit"], (0.058, 0.066, 0.034) if piece.item["slot"] == "cote" else (0.030, 0.036, 0.020))
        piece.save()
    bared(who, "cote")
    hands_only(who)
    slim_neck(who, 0.95)
    lifted(who, 0.020)
    inky(who)


def giles(who):
    for piece in who.pieces("cote", "hat"):
        if piece.item["slot"] == "cote":
            dye(piece, crowd.WORN["murrey"], (0.036, 0.024, 0.040))
        else:
            piece.v[:, 8:11] *= 0.35
        piece.save()
    neat_collar(who)


def simon(who):
    for piece in who.pieces("cote"):
        dye(piece, crowd.WORN["blue"], (0.032, 0.050, 0.030))
        piece.save()
    for hat in who.pieces("hat"):
        hat.v[:, 8:11] = np.clip(hat.v[:, 8:11] / np.median(hat.v[:, 8:11], axis=0) * (0.175, 0.128, 0.080), 0.01, 0.5)
        hat.save()
    tall_boots(who)
    big_purse(who)
    dusty(who, 0.10, 0.4, 9)


def adam(who):
    bared(who, "shirt")
    soiled(who, ("shirt",), (0.215, 0.165, 0.110), 0.55, 5)
    dusty(who, 0.15, 0.5, 4)


def inserted(body, v, t):
    """More skin for a body. The corners of its first section must stay together."""
    n = body.item["sections"][0]["triangles"]
    end = int(body.t[:n].max()) + 1
    old = np.where(body.t >= end, body.t + len(v), body.t)
    body.t = np.concatenate((old[:n], t.astype("<u4") + end, old[n:])).astype("<u4")
    body.v = np.concatenate((body.v[:end], v, body.v[end:]))
    body.item["sections"][0]["triangles"] = n + len(t)


def pushed_up(who, cuff=1.035, elbow=1.135):
    """Sleeves that were pushed up below the elbow, with the bare forearms that the
    light forms do not have under their sleeves."""
    s = who.stature
    for cote in who.pieces("cote"):
        far = bool(cote.item.get("far"))
        body = next(p for p in who.pieces("body") if bool(p.item.get("far")) == far)
        shirts = [p for p in who.pieces("shirt") if bool(p.item.get("far")) == far]
        for side in (1, -1):
            v = cote.v
            arm = (v[:, 15] > 0.5) & (v[:, 0] * side > 0)
            z = np.arange(0.90, 1.16, 0.02)
            middle = np.array([(v[arm & (abs(v[:, 2] - s - k) < 0.012), :2].min(0) + v[arm & (abs(v[:, 2] - s - k) < 0.012), :2].max(0)) / 2 for k in z])
            skin = (body.v[:, 14] == -3) & (body.v[:, 0] * side > 0.2) & (body.v[:, 2] - s > 0.80) & (body.v[:, 2] - s < 0.95)
            top = np.quantile(body.v[skin, 2], 0.985) - s
            wrist = skin & (body.v[:, 2] - s > top - 0.030)
            q = body.v[wrist]
            hand = (q[:, :2].min(0) + q[:, :2].max(0)) / 2

            def axis(k, z=z, middle=middle, hand=hand, top=top):
                along = np.stack([np.interp(k, z, middle[:, j]) for j in (0, 1)], -1)
                near = ramp(top + 0.10, top, np.asarray(k))[..., None]
                return near * hand + (1 - near) * along

            sides = 12 if far else 28
            turn = np.linspace(0, 2 * np.pi, sides, endpoint=False)
            a = np.arctan2(q[:, 1] - hand[1], q[:, 0] - hand[0])
            r = np.hypot(q[:, 1] - hand[1], q[:, 0] - hand[0])
            close = [np.argsort(abs(np.angle(np.exp(1j * (a - k)))) + 6.0 * abs(q[:, 2] - s - top + 0.012))[:5] for k in turn]
            rim = np.array([r[k].mean() for k in close])
            rim = gaussian_filter1d(rim, 0.03 * sides, mode="wrap")
            up = np.linspace(top - 0.016, elbow, 5 if far else 20)
            share = np.clip((up - up[0]) / (elbow - up[0]), 0, 1)[:, None]
            # The muscle lies on the outside below the elbow.
            full = 0.0365 + 0.0035 * np.cos(turn - (0.0 if side > 0 else np.pi) + 0.5 * side)
            radius = (1 - ramp(0.0, 0.75, share)) * (rim - 0.0006)[None] + ramp(0.0, 0.75, share) * full[None]
            p = np.stack((np.cos(turn) * radius, np.sin(turn) * radius), -1) + axis(up)[:, None]
            new = np.zeros((len(up) * sides, 16), "f4")
            new[:, :2], new[:, 2] = p.reshape(-1, 2), np.repeat(up + s, sides)
            new[:, 4:6] = np.tile(np.column_stack((np.cos(turn), np.sin(turn))), (len(up), 1))
            new[:, 3], new[:, 14] = 0.97, -3
            new[:, 7] = np.median(q[:, 7])
            colour = np.array([np.median(q[k, 8:11], axis=0) for k in close])
            colour = 0.4 * colour + 0.6 * np.median(colour, axis=0)
            new[:, 8:11] = np.tile(colour, (len(up), 1)) * (1 + 0.05 * noise(new[:, :3], 0.03, 11))[:, None]
            at = np.array([np.median(q[k, 12:14], axis=0) for k in close])
            # The map of the arm goes on; a small part of it is enough.
            new[:, 12:14] = np.tile(0.25 * at + 0.75 * np.median(at, axis=0), (len(up), 1)) + np.repeat(0.012 * np.sin(np.pi * share), sides, 0) * (0.3, 1.0)
            i, j = np.meshgrid(np.arange(len(up) - 1), np.arange(sides), indexing="ij")
            f = np.stack((i * sides + j, i * sides + (j + 1) % sides, (i + 1) * sides + (j + 1) % sides, (i + 1) * sides + j), -1).reshape(-1, 4)
            inserted(body, new, np.concatenate((f[:, :3], f[:, [0, 2, 3]])))
            for cloth, room in ((cote, 0.0065), *((p, 0.0040) for p in shirts)):
                w = cloth.v
                own = (w[:, 15] > 0.5) & (w[:, 0] * side > 0) & (w[:, 2] - s < elbow + 0.06)
                old = w[own, 2] - s
                low = old.min()
                new_z = np.where(old < elbow + 0.06, elbow + 0.06 - (elbow + 0.06 - old) * (elbow + 0.06 - cuff) / (elbow + 0.06 - low), old)
                off = w[own, :2] - axis(np.maximum(old, 0.90))
                size = np.maximum(np.linalg.norm(off, axis=1), 1e-5)
                way = off / size[:, None]
                b = np.arctan2(off[:, 1], off[:, 0])
                # Cloth that was pushed together lies in rings.
                bunch = ramp(elbow + 0.06, elbow, new_z)
                rings = 0.0042 * np.sin(new_z * 2 * np.pi / 0.021 + 1.1 * np.sin(b * 2 + side) + 0.8 * np.sin(b * 3)) + 0.003 * np.sin(b * 2 + new_z * 90)
                least = 0.0385 + room + bunch * (0.0055 + rings)
                far_ = np.maximum(size * (1 + 0.10 * bunch), least)
                w[own, :2] = axis(new_z) + way * far_[:, None]
                w[own, 2] = new_z + s
        body.save()
        for cloth in (cote, *shirts):
            upright(cloth)
            cloth.save()


def upright(piece):
    """The directions of the corners of a sleeve that has been moved, from its faces."""
    v, t = piece.v, piece.t
    own = np.flatnonzero(v[:, 15] > 0.5)
    _, weld = np.unique(np.round(v[:, :3], 5), axis=0, return_inverse=True)
    weld = weld.ravel()
    n = np.cross(v[t[:, 1], :3] - v[t[:, 0], :3], v[t[:, 2], :3] - v[t[:, 0], :3])
    # The two sides of the cloth meet at its hem and must not cancel out.
    total = np.zeros((weld.max() + 1, 3))
    for k in range(3):
        np.add.at(total, weld[t[:, k]], n * np.sign((n * v[t[:, k], 4:7]).sum(1))[:, None] ** 2)
    new = total[weld]
    size = np.linalg.norm(new, axis=1)
    good = own[size[own] > 1e-9]
    new = new[good] / size[good, None]
    v[good, 4:7] = new * np.where((new * v[good, 4:7]).sum(1) < -0.2, -1, 1)[:, None]


def cecily(who):
    pushed_up(who)
    dusty(who, 0.10, 0.35, 12)


#: Where hair was cut off along the rim of a bowl: how far back, and how high.
RIM = (-95.0, -55.0, -10.0, 40.0, 95.0), (1640.0, 1632.0, 1597.0, 1584.0, 1578.0)
LIVERY = (0.118, 0.020, 0.018), (0.044, 0.068, 0.094)  # the halves of a servant's coat


def plain(piece, new):
    """One dye for a coat that was made of two."""
    v, halves = piece.v, []
    for old in LIVERY:
        share = v[:, 8:11] / np.array(old)
        depth = share.min(1)
        halves.append((share.max(1) < 2.1 * depth + 0.25) & (v[:, 7] < 0.2) & (depth > 0.15))
    for own in (halves[0], halves[1] & ~halves[0]):
        if not own.any():
            continue
        light = v[own, 8:11].mean(1)
        v[own, 8:11] = np.clip(light / np.median(light), 0.35, 1.9)[:, None] * np.array(new)


def stephen(who):
    for piece in who.pieces("cote", "hood"):
        plain(piece, BLUE if piece.item["slot"] == "cote" else RED)
        piece.save()
    long_belt(who)
    dusty(who, 0.14, 0.62, 5)


@dataclass(frozen=True)
class Stranger:
    name: str
    age: int
    base: str
    note: str
    takes: dict = field(default_factory=dict)
    without: tuple = ()
    dyes: dict = field(default_factory=dict)
    hair: str = ""
    skin: str = "field"
    rank: str = "commoner"
    looks: dict = field(default_factory=dict)
    after: object = None
    #: From whom his hair, his beard and his brows are (strands.py).
    hairs: dict = field(default_factory=dict)


PEOPLE = (
    Stranger(
        "stephen", 31, "tall",
        "Leads archers for pay. Tall and well fed, in a blue coat and a red hood, with a belt that goes round him too far",
        takes={"servant": ("cote", "hood", "girdle", "buckle", "shirt", "hose")},
        without=("purse",),
        hair="dark",
        looks=dict(
            within=2.0, eyes="hazel", belly=0.024, smile=3.2, eye=dict(up=1.3, low=0.3, tilt=2.0, wide=0.04), calm=0.6, tone=0.02,
            skin=living.Skin(uneven=0.42, red=0.5, freckles=0.12, marks=0.1, moles=0.35, threads=0.05, spots=0.0, tired=0.05, weather=0.45),
            traits={
                "head": -0.5, "long": 0.8, "broad": -0.15, "cheekbones": 0.7, "square": 0.2, "jaw": 0.6, "chin-wide": 0.3, "chin-long": 0.55, "chin-out": 0.45,
                "nose-wide": -0.7, "tip-wide": -0.6, "nose-long": 0.1, "nose-deep": 0.3, "hump": -0.2, "tip": 0.25, "mouth-wide": -0.35, "lower-lip": 0.35, "upper-lip": 0.15,
                "brow": 0.15, "brow-high": 0.6, "forehead": 0.2, "temples": 0.2,
            },
        ),
        after=stephen,
        hairs=dict(
            head=dict(of="henry", colour=(0.040, 0.022, 0.014), cut=0.92),
            beard=dict(of="craftsman", colour=(0.052, 0.026, 0.015), cut=0.9),
            brow=dict(of="second", colour=(0.048, 0.027, 0.017), share=0.85, shape=dict(up=1.8, thin=0.80, arch=1.6, tilt=3.0, gap=1.0)),
        ),
    ),
    Stranger(
        "gilbert", 48, "clerk",
        "Under-steward. Courteous and neat, clean-shaven, in a long dark blue gown with a murrey hood, a pen case at his girdle",
        hair="brown", skin="pale", rank="clergy",
        looks=dict(
            eyes="grey", smile=1.6, within=2.0, eye=dict(up=-0.6, tilt=-1.5), calm=0.6,
            skin=living.Skin(uneven=0.5, red=0.6, freckles=0.05, marks=0.45, moles=0.4, threads=0.15, spots=0.0, tired=0.35, weather=0.1),
            traits={
                "head": -0.9, "long": 0.9, "broad": -0.6, "fat": -0.6, "cheeks": -0.5, "cheekbones": 0.5, "jaw": -0.5, "chin-wide": -0.6, "chin-long": 0.6,
                "chin-out": 0.3, "nose-long": 0.8, "nose-wide": -0.9, "nose-deep": 0.35, "hump": 0.35, "tip-wide": -0.9, "tip": -0.3, "mouth-wide": -0.5, "upper-lip": -0.9,
                "lower-lip": -0.5, "brow-high": 0.5, "forehead": 0.5, "temples": -0.5, "jowls": 0.2,
            },
        ),
        after=gilbert,
        hairs=dict(
            head=dict(of="richard", colour=(0.058, 0.034, 0.022), grey=0.45),
            brow=dict(of="friar", colour=(0.090, 0.060, 0.042), grey=0.40, share=0.45, shape=dict(up=1.5, thin=0.62, arch=1.8)),
        ),
    ),
    Stranger(
        "william-palmer", 45, "stout",
        "Farms at Fimber. Broad and red in the face, in the brown wool of the sheep with a green hood",
        takes={"hooded": ("cote", "hood", "shirt", "girdle", "buckle")},
        without=("apron",),
        hair="light",
        looks=dict(
            eyes="blue", belly=0.05, tone=-0.03, smile=1.0, within=2.0, eye=dict(up=-0.5, low=-0.4, tilt=-2.0, wide=-0.05),
            skin=living.Skin(uneven=0.95, red=2.6, freckles=0.3, marks=0.7, moles=0.5, threads=1.4, spots=0.2, tired=0.6, weather=1.0),
            traits={
                "head": 0.8, "broad": 0.9, "square": 0.9, "fat": 0.6, "long": -0.4, "cheeks": 0.7, "jowls": 0.6, "jaw": 0.8, "chin-wide": 0.8,
                "chin-long": -0.2, "nose-long": -0.5, "nose-wide": 0.9, "nose-deep": -0.1, "hump": -0.7, "bow": -0.5, "tip": 0.8, "tip-wide": 1.0, "mouth-wide": -0.1,
                "upper-lip": -0.6, "lower-lip": 0.2, "brow": 0.4, "brow-high": -0.3, "forehead": -0.3,
            },
        ),
        after=palmer,
        hairs=dict(
            head=dict(of="craftsman", colour=(0.150, 0.072, 0.034), grey=0.25, receding=20.0),
            beard=dict(of="noble", colour=(0.135, 0.075, 0.042), grey=0.4, cut=0.22, shade=0.30),
            brow=dict(of="craftsman", colour=(0.240, 0.130, 0.068), grey=0.15, share=0.6, shape=dict(thin=0.9, tilt=-2.0)),
        ),
    ),
    Stranger(
        "hugh", 18, "apprentice",
        "The holy-water clerk. Thin and earnest, his hair cut round, in a rusty black gown that is a little short for him",
        takes={"clerk": ("cote", "hood", "girdle", "buckle")},
        without=("apron", "shirt"),
        hair="brown", skin="weathered",
        looks=dict(
            eyes="grey", smile=0.2, within=2.0, eye=dict(up=1.0, low=0.3, wide=0.06), calm=0.7,
            skin=living.Skin(uneven=0.30, red=0.8, freckles=0.35, marks=0.0, moles=0.4, threads=0.0, spots=0.15, tired=0.10, weather=0.10),
            traits={
                "head": -0.6, "long": 0.2, "broad": -0.7, "wedge": 0.1, "fat": 0.25, "cheeks": 0.55, "cheekbones": 0.1, "jaw": -0.45, "chin-wide": -0.3,
                "chin-long": -0.65, "chin-out": -0.3, "nose-long": -0.55, "nose-wide": -0.8, "nose-deep": -0.7, "hump": -0.6, "tip": 0.5, "tip-wide": -0.7, "mouth-wide": -0.85,
                "upper-lip": 0.6, "lower-lip": 0.5, "brow": -0.5, "brow-high": 0.7, "forehead": 0.5, "temples": 0.1, "jowls": -0.5,
            },
        ),
        after=hugh,
        hairs=dict(
            head=dict(of="servant", colour=(0.066, 0.031, 0.017), rim=RIM),
            brow=dict(of="servant", colour=(0.120, 0.064, 0.036), share=0.5, shape=dict(up=2.5, thin=0.60, arch=1.2)),
        ),
    ),
    Stranger(
        "john-dune", 22, "hooded",
        "An archer who has come down. Unshaven, in a torn coat, his shoes tied with straw",
        hair="light",
        looks=dict(
            eyes="green", smile=-0.4, within=2.0, broken=1.0, eye=dict(up=0.2, tilt=-4.0), calm=0.3, tone=-0.04,
            traits={
                "head": -0.6, "long": 0.5, "broad": -0.3, "fat": -1.0, "cheeks": -1.0, "cheekbones": 1.0, "temples": -0.9, "jaw": 0.2, "chin-long": 0.4,
                "chin-wide": -0.2, "nose-long": 0.2, "nose-wide": 0.1, "hump": 0.7, "tip": -0.2, "mouth-wide": 0.3, "lower-lip": 0.7, "upper-lip": 0.5, "brow": 0.5,
                "brow-high": -0.2, "brow-angle": 0.4,
            },
        ),
        after=dune,
        hairs=dict(
            head=dict(of="alan", colour=(0.110, 0.058, 0.027), cut=1.05),
            beard=dict(of="henry", colour=(0.075, 0.040, 0.021), keep=lambda root, size: size < 4.5, cut=1.35, wide=1.15, shade=0.40),
            brow=dict(of="alan", colour=(0.105, 0.056, 0.028), share=0.75, shape=dict(tilt=-4.0, scar=4.5)),
        ),
    ),
    Stranger(
        "peter", 38, "friar",
        "Clerk of the king's escheator, with a tonsure and ink on his fingers, in a plain good gown",
        takes={"clerk": ("cote", "hood", "girdle", "buckle", "hose", "boots")},
        without=("ends",),
        hair="black", skin="pale", rank="clergy",
        looks=dict(
            eyes="brown", smile=1.0, within=2.0, eye=dict(up=-1.6, low=-0.9, wide=-0.02), calm=0.8,
            skin=living.Skin(uneven=0.35, red=0.5, freckles=0.0, marks=0.1, moles=0.4, threads=0.05, spots=0.0, tired=0.3, weather=0.0),
            traits={
                "head": 1.0, "broad": 0.6, "long": -0.7, "fat": 0.8, "cheeks": 0.9, "square": -0.4, "jaw": -0.7, "chin-long": -0.7, "chin-out": -0.7,
                "chin-wide": -0.1, "nose-long": -0.8, "nose-deep": -0.5, "hump": -0.8, "tip": 0.6, "tip-wide": 0.3, "mouth-wide": -0.9, "lower-lip": 0.6, "upper-lip": 0.2,
                "brow": -0.6, "brow-high": 0.5, "forehead": 0.7, "temples": 0.7,
            },
        ),
        after=peter,
        hairs=dict(
            head=dict(of="friar", colour=(0.020, 0.014, 0.011), grey=0.06),
            beard=dict(of="friar", colour=(0.020, 0.015, 0.013), cut=0.45, shade=0.22),
            brow=dict(of="friar", colour=(0.030, 0.021, 0.016), share=0.45, shape=dict(up=2.5, thin=0.55, arch=2.0, gap=2.5, long=0.76)),
        ),
    ),
    Stranger(
        "giles", 55, "merchant",
        "Master Giles, the archbishop's sequestrator. Grey and heavy, in a dark gown with fur at its edges",
        hair="brown", skin="pale",
        looks=dict(
            eyes="blue", within=2.8, bags=2.0, eye=dict(up=-1.1, low=0.5, tilt=-3.0), calm=0.6, belly=0.035, smile=-0.6,
            traits={
                "head": 0.4, "broad": 0.4, "long": 0.3, "fat": 1.0, "cheeks": 1.0, "jowls": 1.0, "jaw": 0.2, "chin-long": 0.0, "chin-wide": 0.5,
                "nose-long": 1.0, "nose-wide": 0.7, "nose-deep": 0.6, "hump": 0.3, "tip": -0.9, "tip-wide": 0.8, "mouth-wide": 0.1, "upper-lip": -0.9, "lower-lip": 0.4,
                "brow": 0.6, "brow-high": -0.4, "brow-angle": -0.5, "temples": -0.2,
            },
        ),
        after=giles,
        hairs=dict(
            head=dict(of="merchant", colour=(0.060, 0.040, 0.028), grey=0.88),
            beard=dict(of="richard", colour=(0.300, 0.280, 0.240), cut=0.5, shade=0.08, share=0.7),
            brow=dict(of="merchant", colour=(0.055, 0.040, 0.030), grey=0.8, shape=dict(thin=1.35, tilt=-3.0)),
        ),
    ),
    Stranger(
        "simon", 45, "lean",
        "Bailiff of the prior of Haltemprice. Riding clothes, a big purse and a sour look",
        dyes={"hose": ("grey-hose", "dark-grey")},
        hair="black",
        looks=dict(
            eyes="hazel", smile=-2.0, within=2.0, eye=dict(up=-0.9, low=-0.3, tilt=2.0), calm=0.4,
            traits={
                "head": -0.3, "long": 0.6, "broad": -0.2, "fat": -0.5, "cheeks": -0.8, "cheekbones": 0.7, "jaw": 0.4, "chin-long": 0.5, "chin-out": 0.5,
                "chin-wide": -0.15, "nose-long": 0.2, "nose-wide": -0.45, "nose-deep": -0.8, "hump": 0.6, "bow": 0.4, "tip": -0.4, "mouth-wide": -0.5, "upper-lip": -0.8,
                "lower-lip": -0.3, "brow": 0.9, "brow-high": -0.6, "brow-angle": -0.55, "jowls": 0.35,
            },
        ),
        after=simon,
        hairs=dict(
            head=dict(of="noble", colour=(0.024, 0.017, 0.013), grey=0.35),
            beard=dict(of="merchant", colour=(0.030, 0.021, 0.016), grey=0.45, shade=0.30, keep=lambda root, size: ((root[:, 2] > 1533) & (abs(root[:, 0]) < 36) & (root[:, 1] < -85)) | (size < 2)),
            brow=dict(of="merchant", colour=(0.030, 0.021, 0.016), grey=0.2, share=0.8, shape=dict(up=-1.0, tilt=7.0, gap=-1.0, thin=1.1)),
        ),
    ),
    Stranger(
        "adam", 28, "adam-light",
        "William's elder brother. An archer in Spain in his shirt, his hose and one shoe",
        looks=dict(
            traits={}, keep=True, within=0.0, smile=2.4, eye=dict(up=0.5, tilt=1.0), calm=0.3, eyes="blue", tone=0.0,
            skin=living.Skin(uneven=0.35, red=0.9, freckles=0.1, marks=0.1, moles=0.3, threads=0.1, spots=0.0, tired=0.25, weather=0.5),
        ),
        after=adam,
        hairs=dict(
            head=dict(of="second", colour=(0.074, 0.034, 0.018)),
            beard=dict(of="william", colour=(0.088, 0.040, 0.021), cut=0.85),
            brow=dict(of="william", colour=(0.080, 0.039, 0.021), share=0.8),
        ),
    ),
)


def make(lights, out, p):
    shutil.rmtree(out / p.name, ignore_errors=True)
    kit = out / f".{p.name}"
    shutil.rmtree(kit, ignore_errors=True)
    composed(lights, p.base, p.takes, p.without, kit)
    try:
        person = crowd.Person(p.name, p.base, p.rank, (), p.note, p.age, p.dyes, p.hair, skin=p.skin, looks=dict(within=1.5) | p.looks)
        # tuck.py measures against the apprentice beside the source.
        crowd.make(kit, out / p.name, person, lights / "apprentice")
    finally:
        shutil.rmtree(kit, ignore_errors=True)
    finished(out / p.name, p)


def finished(folder, p):
    for old in folder.glob("*.hga"):
        old.unlink()
    if p.after:
        who = Wearer(folder)
        p.after(who)
        who.tell()
    if p.hairs:
        strands.planted(folder, p.hairs, HAIRS)
    who = Wearer(folder)
    teeth(who, len(p.name) + p.age)
    who.tell()


def daughter(lights, women, light_women, out):
    """Cecily: the head of her mother at eighteen, on the body of the girl of York with two
    plaits."""
    import casts
    import villagers

    look = casts.Cast(
        age=18, form="thin", iris=(0.17, 0.21, 0.23), hair=(0.150, 0.083, 0.042), wide=0.85, lift=0.9, arch=0.95, shade=0.7, cheeks=1.55, small=0.05, heavy=-1.6, lips=1.15,
        chin=dict(chin=42.0, nose=19.2),
        traits={
            "head": 0.35, "fat": 0.25, "cheeks": 0.6, "nose-long": -0.7, "nose-wide": -0.3, "tip": 0.55, "tip-wide": -0.3, "hump": -0.5, "chin-long": -0.4, "jaw": -0.4,
            "upper-lip": 0.35, "lower-lip": 0.35, "mouth-wide": -0.1, "brow-angle": 0.2, "brow": -0.3,
        },
        skin=dict(freckles=0.75, moles=0.4, tired=0.0, marks=0.0, threads=0.0, uneven=0.7),
    )
    casts.BETWEEN["cecily"] = casts.Mix("widow", "ellen", 0.35, look)
    p = CECILY
    shutil.rmtree(out / p.name, ignore_errors=True)
    villagers.woman((p.name, p.age, p.base, "russet", p.hair, "thin", "reaps"), women, light_women, lights, out)
    finished(out / p.name, p)
    strands.split(out / p.name)


CECILY = Stranger(
    "cecily", 18, "lass",
    "William's sister. Two plaits and no veil, in plain russet with her sleeves pushed up",
    hair="brown", after=cecily,
)


def main(lights, out, *names):
    lights, out = Path(lights), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    if "cecily" in names:
        women, light_women, names = Path(names[-2]), Path(names[-1]), names[:-2]
        daughter(lights, women, light_women, out)
        print("cecily is made")
        if len(names) == 1:
            return
    for p in PEOPLE:
        if not names or p.name in names:
            make(lights, out, p)
            print(p.name, "is made")


if __name__ == "__main__":
    main(*sys.argv[1:])
