"""Another head for a fitted woman, light or full.

python tools/people/heads.py FOLDER NAME

NAME is one of casts.py. The generator knows men only, and a face of theirs that
was stretched into that of a woman looked damaged. So the shape of her head
comes from heads.npz, which makehuman.py made from the adult women of MakeHuman:
one place in space for each place of the map that all our heads share. Her skin
goes there, and what lies on her head goes along. Her eyes, the edges of the
lids and her neck stay, because the game turns the eyes about a fixed point and
the clothes were cut for the neck.

features.py then makes the skin, the brows and the lashes fit the new shape,
hairdo.py the hair and facepaint.py the colours. A woman whose cloths are laid
anew needs the head first: heads.py, linen.py, then `finish` of this file.

FOLDER is changed in place. Its files may be shared with other folders, for each
is written anew. Lengths are millimetres on the Village axes over the sole of
the first resident. What is known about faces stands in
docs/engineering/people/women.md.
"""

import json
import os
import sys
import zlib
from functools import lru_cache
from pathlib import Path

import casts
import chins
import face
import numpy as np
import traits
from front import EYE, rims
from scipy.interpolate import LinearNDInterpolator, RectBivariateSpline, griddata
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree
from skin import HEIGHT, SIDE
from skull import ramp

HERE = Path(__file__).resolve().parent
ROWS, COLUMNS = np.arange(60.0, 949.0, 6.0), np.arange(-504.0, 505.0, 6.0)
BROAD = 2.5  # steps of the grid, about 6 mm on her
FORMS = 0.85  # of the forms of another face
UNIT, FROM = 0.02, np.array((0.0, 0.0, 1600.0))  # as makehuman.py packs them
THROAT = 1440.0, 1482.0  # below it nothing moves, above it everything
CHIN = 205.0, 250.0  # rows in which the map goes on from the chin to the throat
LIDS = 8.0, 11.0  # below and above, from their edge to where the skin goes the whole way
CLOTHS = "veil", "wimple", "coif", "hood", "hat"
SHORT = 22.0  # the hairs of a face


@lru_cache
def table():
    with np.load(HERE / "heads.npz") as f:
        steps = f["heads"]
        for axis in (2, 1):
            steps = np.cumsum(steps, axis=axis, dtype="<i2")
        return f["there"], dict(zip(f["names"].tolist(), UNIT * steps + FROM, strict=True))


def shape(name):
    """Her head on the grid of the map, without a place where we have no map."""
    there, every = table()
    if name in casts.BETWEEN:
        mix = casts.BETWEEN[name]
        grid = mix.share * every[mix.a] + (1.0 - mix.share) * every[mix.b]
    else:
        grid = every[name]
    # The other mesh is half a millimetre askew. Nobody's nose shall be.
    look = casts.named(name)
    grid = slighter((grid + grid[:, ::-1] * [-1.0, 1.0, 1.0]) / 2, look.small)
    if look.traits:
        grid = grid + traits.shift(look.traits)
    return np.where(there[..., None], grid, np.nan)


def slighter(grid, small):
    """A jaw that is narrower by this share."""
    row, side = ROWS[:, None], abs(COLUMNS)[None]
    grid = grid.copy()
    grid[..., 0] *= 1 - small * ramp(355, 260, row) * ramp(110, 185, row) * ramp(40, 190, side)
    return grid


class Body:
    """One form of a body: its corners with places in millimetres, and the faces
    of each section."""

    def __init__(self, folder, item, stature):
        self.folder, self.item, self.stature = Path(folder), item, stature
        _, v, t = face.corners(self.folder, item)
        self.v, self.t = v.copy(), t
        self.p = 1000.0 * (v[:, :3].astype("f8") - [0.0, 0.0, stature])
        self.mapped = face.on_map(v, item, t)

    @property
    def far(self):
        return bool(self.item.get("far"))

    def layers(self, layer):
        first, found = 0, []
        for section in self.item["sections"]:
            k = self.t[first : first + section["triangles"]]
            first += section["triangles"]
            if section["layer"] == layer:
                found.append(k)
        return found

    @property
    def skin(self):
        return self.layers("skin")[0]

    @property
    def hair(self):
        return self.layers("hair")

    def turning(self):
        """What turns with the eyes."""
        own, first = np.zeros(len(self.v), bool), 0
        for section in self.item["sections"]:
            if section.get("binding") == "gaze":
                own[self.t[first : first + section["triangles"]]] = True
            first += section["triangles"]
        return own

    def eyes(self):
        own = np.zeros(len(self.v), bool)
        for k in self.layers("eyes"):
            own[k] = True
        return own

    def at(self):
        """Rows and columns of the corners with a place in the map."""
        return self.v[self.mapped, 13] * HEIGHT, self.v[self.mapped, 12] * SIDE - SIDE // 2

    def changed(self, p, v, t):
        """Take other corners. The faces that are new belong to the last hair."""
        self.item["sections"][-1]["triangles"] += len(t) - len(self.t)
        self.p, self.v, self.t = p, v, t
        self.item["vertices"], self.item["triangles"] = len(v), len(t)
        self.mapped = face.on_map(v, self.item, t)

    def save(self):
        self.v[:, :3] = self.p / 1000.0 + [0.0, 0.0, self.stature]
        path = self.folder / (self.item["asset"] + ".bin")
        fresh = path.with_suffix(".fresh")
        with fresh.open("wb") as f:
            self.v.astype("<f4").tofile(f)
            self.t.astype("<u4").tofile(f)
        os.replace(fresh, path)


def woman(folder):
    """What stands in her folder about her, and the forms of her body."""
    folder = Path(folder)
    man = json.loads((folder / "resident.json").read_text())
    stature = man["motion"].get("stature", 0.0)
    return man, [Body(folder, item, stature) for item in man["items"] if item["slot"] == "body"]


def told(folder, man):
    path = Path(folder) / "resident.json"
    fresh = path.with_suffix(".fresh")
    fresh.write_text(json.dumps(man))
    os.replace(fresh, path)


def covered(man):
    return any(item["slot"] in CLOTHS for item in man["items"])


def hairs(t):
    """The first and the last corner of each hair: runs of corners that faces
    join, as src/people/mouth.rs reads them."""
    first = t.min()
    count = t.max() - first + 2
    step = np.zeros(count, int)
    np.add.at(step, t.min(1) - first, 1)
    np.add.at(step, t.max(1) - first, -1)
    end = np.flatnonzero(np.cumsum(step)[: count - 1] <= 0)
    return np.r_[0, end[:-1] + 1] + first, end + first


# How her head goes over to the new one.


def filled(move):
    """The shifts of the grid, also where there is no map."""
    gone = np.isnan(move[..., 0])
    rows, columns = np.meshgrid(ROWS, COLUMNS, indexing="ij")
    move = move.copy()
    move[gone] = griddata(np.column_stack((rows[~gone], columns[~gone])), move[~gone], np.column_stack((rows[gone], columns[gone])), "nearest")
    move[gone] = np.stack([gaussian_filter(move[..., k], 2) for k in range(3)], -1)[gone]
    return move


def broad(move):
    """Only what is broad in the shape of the other mesh. Its faces are 5 mm wide,
    so the lids, the lips and the wings of the nose have no form of their own in
    it. Hers have, and they go along as they are. Below the chin the map folds,
    and there each place keeps its own shift."""
    soft = gaussian_filter(move, (BROAD, BROAD, 0), mode="nearest")
    soft = move + ramp(235, 285, ROWS)[:, None, None] * (soft - move)
    # The ridge of the brow and the bridge of the nose tell a man from afar. They
    # are wholly those of a woman.
    row, side = ROWS[:, None], abs(COLUMNS)[None]
    hers = ramp(415, 455, row) * ramp(760, 690, row) * np.maximum(ramp(78, 52, side), ramp(528, 560, row) * ramp(330, 260, side))
    # Below the lids the generator has pouches, which nobody else shall get.
    hers = np.maximum(hers, ramp(415, 440, row) * ramp(492, 482, row) * ramp(68, 92, side) * ramp(250, 222, side))
    fine = gaussian_filter(move, (0.8, 0.8, 0), mode="nearest")
    return soft + hers[..., None] * (fine - soft)


def told_apart(grid):
    """The forms of a face between 3 and 15 mm: cheeks, the hollow that runs from
    the nose round the mouth, the lips and the chin."""
    return gaussian_filter(grid, (1.0, 1.0, 0), mode="nearest") - gaussian_filter(grid, (5.5, 5.5, 0), mode="nearest")


def lower():
    """Where these forms come from another head: the lower face without the nose,
    and only a little of the lips and the chin, or she would look like a man."""
    row, side = ROWS[:, None], abs(COLUMNS)[None]
    share = ramp(205, 250, row) * ramp(470, 410, row) * ramp(265, 195, side)
    share = share * (1 - ramp(100, 62, side) * ramp(332, 350, row))
    share = share * (1 - 0.85 * ramp(175, 130, side) * ramp(262, 280, row) * ramp(352, 336, row))
    return (share * (1 - 0.85 * ramp(290, 265, row)))[..., None]


def on_grid(body):
    grid = np.meshgrid(ROWS, COLUMNS, indexing="ij")
    return LinearNDInterpolator(np.column_stack(body.at()), body.p[body.mapped])(*grid)


class Beside:
    """From the ears backward the head moves as one smooth whole, and each ear as
    one piece. Else its front would go with the map, its back with the nearest
    skin, and it would tear."""

    EAR, SIZE = np.array((70.0, -8.0, 1568.0)), np.array((15.0, 27.0, 29.0))
    WIDE, FEW = 11.0, 60

    def __init__(self, p, move, rows, columns):
        ear = (abs(columns) > 366) & (rows > 395) & (rows < 585)
        some = np.flatnonzero(~ear & (p[:, 2] > THROAT[0]))
        some = some[np.unique(np.round(p[some] / 3.0), axis=0, return_index=True)[1]]
        self.tree, self.move = cKDTree(p[some]), move[some]
        around = np.array([[self.EAR[0] - 6.0, self.EAR[1] + y, self.EAR[2] + z] for y in (-22, -10, 8) for z in (-20, 0, 20)])
        self.ears = [self.soft(around * [side, 1, 1]).mean(0) for side in (1, -1)]

    def soft(self, q):
        out = np.empty_like(q)
        for a in range(0, len(q), 200_000):
            far, who = self.tree.query(q[a : a + 200_000], self.FEW, workers=-1)
            w = np.exp(-(far**2 - far[:, :1] ** 2) / (2 * self.WIDE**2))
            out[a : a + 200_000] = (self.move[who] * w[..., None]).sum(1) / w.sum(1, keepdims=True)
        return out

    def __call__(self, q, move):
        """The shifts of places that had these."""
        m = ramp(-56, -42, q[:, 1])
        k = np.flatnonzero(m > 0)
        new = self.soft(q[k])
        for side, ear in zip((1, -1), self.ears, strict=True):
            w = 1.0 - ramp(1.0, 1.9, np.linalg.norm((q[k] * [side, 1, 1] - self.EAR) / self.SIZE, axis=1))
            new += w[:, None] * (ear - new)
        move = move.copy()
        move[k] += m[k, None] * (new - move[k])
        return move


class Shift:
    """How the skin of one form goes from her head to the head of a cast, and
    everything on it."""

    def __init__(self, body, name, like=None, light=None):
        p, rows, columns = body.p[body.mapped], *body.at()
        now, goal = on_grid(body), shape(name)
        if light is not None:
            import average

            goal = average.shared(goal, str(light))
        move = broad(filled(goal - now))
        if like is not None:
            # The other mesh has a smooth plate from the temple to the jaw. The
            # head of `like` lends her the forms that a living face has there.
            new = filled(now) + move
            move += FORMS * lower() * (told_apart(filled(like)) - told_apart(new))
        self.fields = [RectBivariateSpline(ROWS, COLUMNS, k) for k in np.moveaxis(move, -1, 0)]
        self.edge = rims(body.p, body.skin)
        move = self.chin(p, self.by_map(rows, columns), rows)
        self.beside = Beside(p, move, rows, columns)
        self.move, self.tree = self.beside(p, move), cKDTree(p)

    def by_map(self, rows, columns):
        r, c = np.clip(rows, ROWS[0], ROWS[-1]), np.clip(columns, COLUMNS[0], COLUMNS[-1])
        return np.column_stack([f.ev(r, c) for f in self.fields])

    @staticmethod
    def chin(p, move, rows):
        """Below the chin the map jumps from the front to the throat. There the
        shift is even in space."""
        k = np.flatnonzero((p[:, 2] < 1540) & (p[:, 2] > 1440))
        tree = cKDTree(p[k])
        weight = np.maximum(tree.query(p[k], 7)[0][:, -1], 0.3) ** 2 * np.where(rows[k] > CHIN[0], 3.0, 1.0)
        soft = move.copy()
        for i in np.flatnonzero((p[:, 2] < 1535) & (p[:, 2] > 1445) & (rows < CHIN[1])):
            near = tree.query_ball_point(p[i], 16)
            w = np.exp(-((p[k][near] - p[i]) ** 2).sum(1) / (2 * 6.0**2)) * weight[near]
            soft[i] = w @ move[k][near] / w.sum()
        return move + ramp(248, 216, rows)[:, None] * (soft - move)

    def carried(self, q):
        """The shift of whatever lies on the skin."""
        out = np.empty_like(q)
        for a in range(0, len(q), 300_000):
            far, who = self.tree.query(q[a : a + 300_000], 8, workers=-1)
            wide = np.maximum(0.6 * far[:, -1:], 2.0)
            w = np.exp(-0.5 * ((far - far[:, :1]) / wide) ** 2)
            out[a : a + 300_000] = (self.move[who] * w[..., None]).sum(1) / w.sum(1, keepdims=True)
        return self.beside(q, out)

    def share(self, p):
        """Nothing at the edges of the lids and in the neck."""
        far = self.edge.query(p[:, [0, 2]])[0]
        near = ramp(-78, -86, p[:, 1])
        return ramp(*THROAT, p[:, 2]) * (1.0 - near * (1.0 - ramp(0, 1, (far - 0.6) / (np.where(p[:, 2] < 1599, *LIDS) - 0.6))))


def rounded(p):
    """The back of a head whose hair is drawn over it to two plaits: widest at the
    height of the ears."""
    y = p[:, 1] - 10.0
    far = np.maximum(np.hypot(p[:, 0], y), 1.0)
    out = 10.0 * np.exp(-(((p[:, 2] - 1577.0) / 30.0) ** 2)) - 4.5 * np.exp(-(((p[:, 2] - 1662.0) / 26.0) ** 2))
    out *= ramp(5, 55, y)
    return np.column_stack((out * p[:, 0] / far, out * y / far, 0.0 * y))


def reshaped(body, shift, full, again=False):
    """The places of a form with the new head."""
    p, by = body.p, np.zeros_like(body.p)
    by[body.mapped] = shift.move if full or not body.far else shift.beside(p[body.mapped], shift.chin(p[body.mapped], shift.by_map(*body.at()), body.at()[0]))
    strand = np.zeros(len(p), bool)
    for t in body.hair:
        strand[t] = True
    rest = np.flatnonzero(~body.mapped & ~strand & (p[:, 2] > THROAT[0]))
    by[rest] = shift.carried(p[rest])
    for t in body.hair:
        lo, hi = hairs(t)
        own = np.arange(lo.min(), hi.max() + 1)
        # Each ring of a hair goes as a whole, and the short ones of the face
        # keep their form.
        rings = p[own].reshape(-1, 3, 3).mean(1)
        up = rings[:, 2] > THROAT[0]
        move = np.zeros_like(rings)
        move[up] = shift.carried(rings[up])
        size = np.linalg.norm(p[lo] - p[hi], axis=1)
        first, last = (lo - lo.min()) // 3, (hi - lo.min()) // 3
        for i in np.flatnonzero((size < SHORT) & (p[lo][:, 1] < -60) & (p[lo][:, 2] > 1480)):
            move[first[i] : last[i] + 1] = move[first[i]]
        by[own] = np.repeat(move, 3, 0)
    if full and not again:
        by += rounded(p + by)
    by *= shift.share(p)[:, None]
    by[body.turning()] = 0.0
    solid = ~strand
    by[solid] = face.joined(p[solid] / 1000.0, by[solid], body.mapped[solid])
    return p + by


def eyed(body, cast):
    """Her eyes further apart or closer together, and the openings turned: the
    lids slide round the balls."""
    p = body.p
    side, x, z = np.sign(p[:, 0]), abs(p[:, 0]) - EYE[0], p[:, 2] - EYE[1]
    share = ramp(32, 17, np.hypot(x, z)) * ramp(-55, -72, p[:, 1])
    turn = np.radians(cast.tilt) * share * ~body.turning()
    out = cast.apart * share * np.clip((x + EYE[0] - 3) / 9, 0, 1)
    moved = p.copy()
    moved[:, 0] = side * (EYE[0] + x * np.cos(turn) - z * np.sin(turn) + out)
    moved[:, 2] = EYE[1] + z * np.cos(turn) + x * np.sin(turn)
    kept = side == 0
    moved[kept] = p[kept]
    return moved


def give(folder, name, again=False, like=None, light=None):
    """Her head and all that lies on it in the shape of this cast. With
    `again` her eyes and what she wears there stay. `like` is the grid of a head whose forms
    her cheeks and her mouth get. `light` is the folder of the light men, from whom
    average.py makes the measured face that all casts have in common."""
    man, forms = woman(folder)
    full = not man.get("light")
    shift, cast = Shift(forms[0], name, like, light), casts.named(name)
    before = [body.p for body in forms]
    for body in forms:
        body.p = reshaped(body, shift, full, again)
        if not again:
            body.p = eyed(body, cast)
    below = [Body(folder, item, forms[0].stature) for item in man["items"] if item["slot"] == "wimple"]
    if not again:
        below = []
    lay = [cloth.p for cloth in below]
    want = chins.wanted(name, cast.age, **cast.chin)
    if light is None:
        chins.give(forms, below, want)
    else:
        import average

        chins.all_go(forms, below, average.within(forms[0], dict(nose=want.nose, third=want.nose + want.chin)))
        chins.soft(forms, below, want)
    for one, old in zip((*forms, *below), (*before, *lay), strict=True):
        turned(one, old, one.p)
        one.save()
    for item in man["items"]:
        if not again and item["slot"] in face.WORN and item["slot"] != "body":
            cloth = Body(folder, item, forms[0].stature)
            high = cloth.p[:, 2] > THROAT[0]
            old = cloth.p.copy()
            cloth.p[high] += shift.carried(cloth.p[high]) * shift.share(cloth.p[high])[:, None]
            turned(cloth, old, cloth.p)
            cloth.save()


def turned(body, old, new):
    """The directions of the solid corners after their faces have turned."""
    count = sum(s["triangles"] for s in body.item["sections"] if s["layer"] != "hair")
    turn = face.upright(new, body.t[:count]) - face.upright(old, body.t[:count])
    n = body.v[:, 4:7] + turn
    size = np.linalg.norm(n, axis=1, keepdims=True)
    kept = (abs(turn).max(1) > 1e-6) & (size[:, 0] > 0.3)
    body.v[kept, 4:7] = (n / np.maximum(size, 1e-9))[kept]


def finish(folder, name, tone="pale", hair=(), again=False):
    """Skin, brows, lashes, hair and colours for a woman with the shape of this
    cast. `hair` is another colour than that of the cast. `again` is for a woman
    who has the hair of a finished one already."""
    import facepaint
    import features
    import hairdo

    man, forms = woman(folder)
    cast, full = casts.named(name), not man.get("light")
    before = None
    for body in forms:
        hairdo.dyed(body, hair or cast.hair)
        if not full and not again:
            hairdo.fuller(body)
            hairdo.finer(body)
        old = body.p.copy()
        before = before or features.Softened(body, cast)
        features.skin(body, cast, before, full)
        rim = rims(body.p, body.skin)
        if not full:
            hairdo.laid(folder, man, body)
        brow, lash = features.hairs(body, cast, rim, full)
        features.coloured(body, cast, brow, lash)
        features.directed(body, old)
        if not full and not again:
            hairdo.plaited(body)
        body.save()
    told(folder, man)
    (facepaint.whole if full else facepaint.paint)(folder, cast, tone, seed=zlib.crc32(name.encode()) % 1_000_003)
    for body in woman(folder)[1]:
        hairdo.scalp(body)
        body.save()


def main(folder, name):
    give(folder, name)
    finish(folder, name)


if __name__ == "__main__":
    main(*sys.argv[1:])
