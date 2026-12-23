"""A shirt of riveted mail over the aketon. Every link is there.

The shirt is cut and hung like a heavy limp cloth. The links lie in level rows
round the body and round the sleeves, as many in each row. On the hung sheet
they are then drawn together until each one holds its neighbours. The shirt has
no motion of its own yet. Its links ride on the moving cloth of the aketon
beneath.
"""

import numpy as np
from mesh import unit, write_item
from scipy.interpolate import LinearNDInterpolator
from scipy.ndimage import map_coordinates
from scipy.spatial import cKDTree

from . import aketon, cut, hang, links, shirt
from .fit import studio
from .hang import length
from .panels import ramp
from .sewn import Surface, slit_distance
from .tangle import Tangle

NAME = "mail-shirt"
#: Heavy and limp. It hardly gives way on the bias and folds no closer than its
#: links allow. Where cloth would fold, the links slide together first.
MAIL = hang.Cloth(8.4, 5.0e-4, 40.0, 8.0, 7.6, 0.75)
GAP = 4.8  # from the crests of the quilting to the middle of the links
BETWEEN = 2.0 * GAP + MAIL.thick  # two layers of it between arm and body
HEM = 712.0
ARM = 412.0  # from the shoulder over the elbow
DEEP = 42.0  # how much lower than those of a shirt its armholes are
PITCH = 8.6  # from link to link along a row of the cut
LEAST = 4.7  # between the middles of two links
HOLE = 6.6  # a place so far from the middle of every link is a hole
RIM = 22.0  # so far the links may draw back from an open edge
MOUTH = 60.0  # and so far one looks into a wide sleeve
SEAT = aketon.CREST + GAP  # from the middle of the padding to a link that lies on it
ARMS = 1.0, 2.0  # what marks the links of the sleeves in the order of the cut


class Padded(hang.Man):
    """The man in his aketon. What he wears over it lies on that."""

    def __init__(self, outer, inner, legs, man):
        points, normals, sleeve = [], [], []
        for name in cut.NAMES:
            p = outer.point[name].reshape(-1, 3)
            points.append(p)
            normals.append(inner.normal[name].reshape(-1, 3))
            sleeve.append(np.full(len(p), float(name in cut.SLEEVES)))
        # The shirt lies round the collar.
        points.append(outer.collar[0])
        normals.append(outer.collar[1])
        sleeve.append(np.zeros(len(outer.collar[0])))
        # His hands stay below the sleeves.
        hand = (man.weight > 0.97) & (man.points[:, 2] < man.wrist + 40.0)
        points.append(man.points[hand])
        normals.append(man.normals[hand])
        sleeve.append(np.ones(hand.sum()))
        self.sleeve = np.concatenate(sleeve)
        trunk = [outer.point[name].reshape(-1, 3) for name in cut.NAMES[:2]]
        super().__init__(np.concatenate(points), np.concatenate(normals), [*trunk, *legs], man.h, man.spread)

    def arm(self, p):
        """The cut tells which part is a sleeve. Over the shoulder both blend."""
        x, z = np.abs(p[:, 0]), p[:, 2] - 0.7 * self.h
        t = ramp(z, 1172.0, 1262.0)
        w = self.sleeve * (1 - t) + ramp(x, 128.0, 226.0) * t
        return w * ramp(z, 1492.0, 1392.0)


def pit(h):
    """The armholes are cut deep, because two layers of mail and the padding
    of arm and body lie beside each other there."""
    return shirt.pit(h) - DEEP


def shape(man):
    """Straight and wide enough to go on over the head and the padding."""
    h = man.h
    under = pit(h)
    drop = under - aketon.level(h) + 16.0
    round_ = 2 * np.pi * GAP
    chest = max(aketon.girth(man, under - 12.0 * k) for k in range(5)) + round_ + 84.0
    hips = max(aketon.girth(man, 900.0 + 0.6 * h + 12.0 * k) for k in range(-10, 5)) + round_ + 120.0
    # A man can be stouter where the girdle goes round than under his arms.
    belly = max(aketon.girth(man, aketon.level(h) + 12.0 * k) for k in range(-3, 4)) + round_ + 60.0
    waist = max(chest - 40.0, belly)
    return cut.Cut(
        chest=chest / 4.0,
        waist=waist / 4.0,
        hem=max(hips, waist + 40.0) / 4.0,
        flare=drop,
        length=under - HEM - 0.5 * h + 16.0,
        arm=ARM + 0.55 * h,
        bicep=492.0,
        cuff=440.0,  # wide enough to hang free of the padding
        neck=98.0,
        scoop=148.0,
        nape=46.0,  # below the collar of the coat
        slit=62.0,
        front=400.0 + DEEP,
        back=414.0 + DEEP,
    )


def fit(man):
    wear = hang.Wear(
        cloth=MAIL,
        gap=GAP,
        slit=16.0,
        creases=(0, 0),
        sharp=(0.0, 0.0),
        span=(60.0, 180.0),
        crease=(900.0, 900.0),
        seed=21,
        cuff=0.0,
        firm=1.0,
        moves=(
            (0.24, (0.0, 24.0, 0.0, 0.0), 4.0),
            (0.26, (4.0, 10.0, 8.0, 5.0), 3.0),
            (0.28, (1.0, 16.0, -6.0, -4.0), 3.0),
            (0.22, (2.0, 6.0, 3.0, 2.0), 3.0),
            (0.18, (0.0, 0.0, 0.0, 0.0), 3.0),
        ),
        rest=((0.30, 4.0), (0.50, 8.0)),
    )
    waist = aketon.level(man.h)
    folds = hang.Belt(man, waist, aketon.BELT, wear.gap, wear.seed)
    fine, drape = hang.hang(shape(man), man, wear, pit(man.h), folds)
    surface = Surface(fine, drape.grids())
    even(surface)
    surface.ease(alone)
    return surface, wear, waist


def alone(surface):
    """The sheet of links has one layer and lies everywhere."""
    whole = {n: np.ones(p.shape[:2], bool) for n, p in surface.point.items()}
    return (surface.point,), (whole,)


def even(surface, rows=16):
    """Give the rows at the height of the armholes one distance again.

    The solver sets the rows of each piece before it joins the pieces. Some
    rows beside the seam stay stretched and others pressed together. Cloth
    hides that, but links would show a line across the breast. Every column
    keeps its way through space and shares it out anew."""
    layout = surface.layout
    group = np.full(layout.count(), -1)
    group[surface.node] = surface.group
    old = surface.list(surface.point).copy()
    new = {n: p.copy() for n, p in surface.point.items()}
    for yoke in cut.YOKES:
        piece = yoke.split("-")[0]
        top = {g: k for k, g in enumerate(group[layout.grid(piece)[-1]])}
        for c, g in enumerate(group[layout.grid(yoke)[0]]):
            k = top[g]
            low, high = surface.point[piece][-1 - rows :, k], surface.point[yoke][1 : rows + 1, c]
            line = np.concatenate((low, high))
            low, high = surface.flat[piece][-1 - rows :, k], surface.flat[yoke][: rows + 1, c]
            step = np.r_[length(np.diff(low, axis=0)), length(np.diff(high, axis=0))]
            run, flat = (np.r_[0.0, np.cumsum(v)] for v in (length(np.diff(line, axis=0)), step))
            at = flat * run[-1] / flat[-1]
            line = np.column_stack([np.interp(at, run, v) for v in line.T])
            new[piece][-1 - rows :, k] = line[: rows + 1]
            new[yoke][: rows + 1, c] = line[rows:]
    # The sleeves follow the edge that they are sewn to.
    x = surface.list(new)
    own = np.ones(len(x))
    for name in cut.SLEEVES:
        own[layout.grid(name)] = 1e-6
    share = np.bincount(surface.group, own[surface.node])
    for k in range(3):
        mean = np.bincount(surface.group, own[surface.node] * x[surface.node, k]) / share
        x[surface.node, k] = mean[surface.group]
    for name in cut.SLEEVES:
        g = layout.grid(name)
        fall = ramp(np.arange(len(g)), len(g) - 13.0, len(g) - 1.0)[:, None, None]
        x[g[:-1]] += (fall * (x[g[-1]] - old[g[-1]]))[:-1]
    # Links cannot fold as sharply as the sheet, least of all where the
    # pieces of the cut meet. What stands out is pressed flat, without moving
    # the rows.
    tangle = Tangle(layout)
    tangle.weld(x)
    seams = np.concatenate([x[layout.grid(yoke)[0]] for yoke in cut.YOKES])
    share = np.maximum(0.2, np.exp(-((cKDTree(seams).query(x)[0] / 22.0) ** 2)))
    flat = x.copy()
    tangle.smooth(flat, share, 40)
    normal = surface.list(surface.directions(surface.pieces(x)))
    x += np.einsum("ij,ij->i", flat - x, normal)[:, None] * normal
    surface.point = surface.pieces(x)
    surface.normal = surface.directions(surface.point)


class Piece:
    """One piece of the shirt, from its flat place to its place in space."""

    def __init__(self, surface, name):
        g, p = surface.flat[name], surface.point[name]
        self.name, self.flat = name, g
        grid = np.moveaxis(np.indices(g.shape[:2]), 0, -1).reshape(-1, 2)
        self.find = LinearNDInterpolator(g.reshape(-1, 2), grid.astype(float))
        self.rim = np.concatenate((g[0], g[1:, -1], g[-1, -2::-1], g[-2:0:-1, 0]))
        fr, fc = np.gradient(g, axis=0), np.gradient(g, axis=1)
        pr, pc = np.gradient(p, axis=0), np.gradient(p, axis=1)
        det = fc[..., 0] * fr[..., 1] - fr[..., 0] * fc[..., 1]
        det = np.where(np.abs(det) < 0.05, np.nan, det)[..., None]
        # How space moves with a millimetre along and up the flat sheet.
        self.across = np.nan_to_num((fr[..., 1:] * pc - fc[..., 1:] * pr) / det)
        self.up = np.nan_to_num((fc[..., :1] * pr - fr[..., :1] * pc) / det)
        self.point = p

    def inside(self, q, margin):
        """Whether places lie in the piece, by crossings of its outline."""
        a, b = self.rim, np.roll(self.rim, -1, 0)
        x, y = q[:, 0], q[:, 1]
        odd = np.zeros(len(q), bool)
        away = np.full(len(q), np.inf)
        for (ax, ay), (bx, by) in zip(a, b, strict=True):
            if ay == by:
                continue
            cross = (ay > y) != (by > y)
            odd ^= cross & (x < (bx - ax) * (y - ay) / (by - ay + 1e-12) + ax)
        for k in range(0, len(a), 2):
            d = self.rim[(k + 2) % len(a)] - a[k]
            t = np.clip((q - a[k]) @ d / max(d @ d, 1e-9), 0.0, 1.0)
            away = np.minimum(away, length(q - a[k] - t[:, None] * d))
        return odd & (away > margin)

    def take(self, chart):
        at = np.moveaxis(chart, -1, 0)

        def value(field):
            return np.stack([map_coordinates(f, at, order=1, mode="nearest") for f in np.moveaxis(field, -1, 0)], -1)

        return value(self.point), value(self.across), value(self.up)


class Row:
    """Links gathered from all pieces. `row` and `turn` count them upwards and
    round the body or a sleeve. A single link has neither and says -1."""

    FIELDS = "point", "along", "up", "pitch", "row", "turn", "arm", "edge"

    def __init__(self):
        self.parts = {k: [] for k in self.FIELDS}

    def add(self, **values):
        count = len(values["point"])
        for k in self.FIELDS:
            v = np.asarray(values[k], float)
            self.parts[k].append(np.broadcast_to(v, (count, *v.shape[1:])) if v.ndim else np.full(count, v))

    def all(self):
        return {k: np.concatenate(v) for k, v in self.parts.items()}


def trunk(surface, row, lower, count, rows):
    """Whole rings of links round the body, from the hem to the armpits."""
    pieces = [Piece(surface, n) for n in cut.NAMES[:2]]
    for j in range(rows):
        share = (np.arange(count) + 0.5 * (j % 2)) / count
        for k, piece in enumerate(pieces):
            turn = np.flatnonzero((share >= 0.5 * k) & (share < 0.5 * (k + 1)))
            own = share[turn] * 2.0 - k
            edge = surface.edge[piece.name]
            up = edge["bottom"][:, edge["bottom"].shape[1] // 2]
            r = float(np.interp((j + 0.5) * lower, up, np.arange(len(up))))
            run = edge["left"]
            i, t = int(min(r, len(run) - 2)), r - int(min(r, len(run) - 2))
            line = run[i] * (1 - t) + run[i + 1] * t
            col = np.interp(own * line[-1], line, np.arange(len(line)))
            point, along, high = piece.take(np.column_stack((np.full(len(col), r), col)))
            pitch = 2.0 * line[-1] / count * length(along)
            row.add(point=point, along=along, up=high, pitch=pitch, row=j, turn=turn, arm=0.0, edge=(j + 0.5) * lower)


def shoulders(surface, row, lower, count, rows, chest):
    """The rows go on over the breast and the back up to the shoulders."""
    high = max(surface.flat[n][..., 1].max() for n in cut.YOKES)
    step = 4.0 * chest / count
    for name in cut.YOKES:
        piece = Piece(surface, name)
        neck = surface.neck[name]
        opening = np.minimum(neck, slit_distance(surface, name))
        for j in range(rows, rows + int(high / lower) + 1):
            y = (j - rows + 0.5) * lower
            share = 2.0 * (np.arange(count) + 0.5 * (j % 2)) / count - (0.0 if name.startswith("front") else 1.0)
            side = name.endswith("left") == name.startswith("front")
            turn = np.flatnonzero((share >= 0.0) & (share < 1.0) & ((share > 0.5 - 1.0e-6) == side))
            q = np.column_stack(((2.0 * share[turn] - 1.0) * chest, np.full(len(turn), y)))
            # Below the slit both halves are one sheet with links in its middle.
            middle = np.abs(q[:, 0]) < 1.5
            q[middle, 0] = 1.5 if side else -1.5
            own = piece.inside(q, 1.4)
            q, turn = q[own], turn[own]
            if not len(q):
                continue
            chart = piece.find(q)
            fine = np.isfinite(chart).all(1)
            fine[fine] = map_coordinates(opening, chart[fine].T, order=1) > 1.4
            middle = np.abs(q[:, 0]) < 1.6
            chart[middle, 1] = np.rint(chart[middle, 1] / (len(neck[0]) - 1)) * (len(neck[0]) - 1)
            point, along, up = piece.take(chart[fine])
            edge = map_coordinates(neck, chart[fine].T, order=1)
            pitch = step * length(along)
            row.add(point=point, along=along, up=up, pitch=pitch, row=j, turn=turn[fine], arm=0.0, edge=edge)


def sleeves(surface, row, lower, count):
    for name, arm in zip(cut.SLEEVES, ARMS, strict=True):
        piece = Piece(surface, name)
        g = surface.flat[name]
        left, right = g[:, 0], g[:, -1]
        base = left[-1, 1]
        wide = right[-1, 0] - left[-1, 0]
        for j in range(int(g[..., 1].max() / lower) + 1):
            y = (j + 0.5) * lower
            share = (np.arange(count) + 0.25 + 0.5 * (j % 2)) / count - 0.5
            half = np.interp(y, right[:, 1], right[:, 0]) if y < base else 0.5 * wide
            q = np.column_stack((2.0 * share * half, np.full(count, y)))
            turn = np.flatnonzero(piece.inside(q, 1.4 if y > base else 0.0))
            q = q[turn]
            if not len(q):
                continue
            chart = piece.find(q)
            fine = np.isfinite(chart).all(1)
            point, along, up = piece.take(chart[fine])
            pitch = 2.0 * half / count * length(along)
            row.add(point=point, along=along, up=up, pitch=pitch, row=j, turn=turn[fine], arm=arm, edge=y)


def parted(place):
    """Without links that would lie in another one."""
    p = place["point"]
    keep = np.ones(len(p), bool)
    for a, b in np.sort(cKDTree(p).query_pairs(LEAST, output_type="ndarray"), axis=1):
        if keep[a] and keep[b]:
            keep[b] = False
    return {k: v[keep] for k, v in place.items()}


def joining(surface, place):
    """The links with single ones in the holes that the rows leave at an
    armhole and on the shoulder, as the maker closes them."""
    pieces = [Piece(surface, name) for name in cut.NAMES]
    spots = {k: np.concatenate([getattr(p, k).reshape(-1, 3) for p in pieces]) for k in ("point", "across", "up")}
    mark = dict(zip(cut.SLEEVES, ARMS, strict=True))
    arm = np.concatenate([np.full(p.point[..., 0].size, mark.get(p.name, 0.0)) for p in pieces])
    edge = np.concatenate([surface.neck.get(n, surface.edge[n]["bottom"]).ravel() for n in cut.NAMES])
    more = np.zeros(0, int)
    for _ in range(12):
        near = cKDTree(np.concatenate((place["point"], spots["point"][more]))).query(spots["point"])[0]
        open_ = np.flatnonzero((near > HOLE) & (edge > RIM))
        if not len(open_):
            break
        # The middle of each hole first, and only one link into one hole.
        open_ = open_[np.argsort(-near[open_], kind="stable")]
        taken = np.zeros(len(open_), bool)
        close = cKDTree(spots["point"][open_]).query_ball_point(spots["point"][open_], PITCH - 0.6)
        for k, others in enumerate(close):
            taken[k] = not taken[[j for j in others if j < k]].any()
        more = np.r_[more, open_[taken]]
    row = Row()
    row.add(**place)
    row.add(
        point=spots["point"][more],
        along=spots["across"][more],
        up=spots["up"][more],
        pitch=PITCH,
        row=-1.0,
        turn=-1.0,
        arm=arm[more],
        edge=edge[more],
    )
    return row.all()


class Net:
    """The links of the shirt and which of them go through each other."""

    def __init__(self, surface, place, rise):
        self.place, self.rise = place, rise
        self.sheet = surface.list(surface.point), surface.list(surface.normal)
        self.tree = cKDTree(self.sheet[0])
        self.find()

    def woven(self):
        """The two links above and the two below that the rows give to each."""
        row, turn, arm = (self.place[k].astype(int) for k in ("row", "turn", "arm"))
        own = np.flatnonzero(row >= 0)
        count = np.array([turn[arm == k].max(initial=0) + 1 for k in range(3)])
        table = np.full((3, row.max() + 3, count.max()), -1)
        table[arm[own], row[own], turn[own]] = own
        four = np.full((len(row), 4), -1)
        for k, (right, up) in enumerate(((0, 1), (1, 1), (0, -1), (1, -1))):
            beside = (turn[own] - 1 + row[own] % 2 + right) % count[arm[own]]
            four[own, k] = table[arm[own], row[own] + up, beside]
        p = self.place["point"]
        far = length(p[four] - p[:, None]) > 2.0 * links.OPEN
        four[far] = -1
        return four

    def find(self):
        """Which link goes through which. Where rows of two pieces meet, and
        round a single link, the nearest free ones take the open places."""
        p = self.place["point"]
        own = np.arange(len(p))
        x, y, _ = links.frames(self.place["along"], self.place["up"])
        # Rows of body and sleeve turn from one direction to the other.
        away, near = cKDTree(p).query(p, 18, workers=4)
        d = x[near]
        d = d * np.sign((d * x[:, None]).sum(-1, keepdims=True))
        x = unit((d * np.exp(-((away / 8.0) ** 2))[..., None]).sum(1))
        z = unit(np.cross(x, y))
        self.x, self.y = x, np.cross(z, x)
        away, near = away[:, 1:], near[:, 1:]
        d = p[near] - p[:, None]
        u = np.einsum("nkd,nd->nk", d, self.x) / PITCH
        v = np.einsum("nkd,nd->nk", d, self.y) / self.rise
        # Two layers of the sheet may lie side by side in the armpit.
        middle = p[:, None] + 0.5 * d
        k = self.tree.query(middle, workers=4)[1]
        off = np.abs(((middle - self.sheet[0][k]) * self.sheet[1][k]).sum(-1))
        there = (away < 14.0) & (off < 2.2)
        four = self.woven()
        room = (four < 0).sum(1)
        for k, (right, up) in enumerate(((-0.5, 1.0), (0.5, 1.0), (-0.5, -1.0), (0.5, -1.0))):
            off = np.hypot(u - right, 0.8 * (v - up))
            off[~there | (u * right < 0.01) | (v * up < 0.15) | (room[near] == 0)] = np.inf
            off[(near[:, :, None] == four[:, None]).any(-1)] = np.inf
            best = off.argmin(1)
            good = (four[:, k] < 0) & (off[own, best] < 0.75)
            four[good, k] = near[own, best][good]
        self.four = four
        a, k = np.nonzero(four >= 0)
        self.pairs = np.unique(np.sort(np.column_stack((a, four[a, k])), axis=1), axis=0)
        # The others keep apart, most of all those two rows away.
        a, b = np.repeat(own, near.shape[1]), near.ravel()
        side, high = np.abs(u.ravel()), np.abs(v.ravel())
        least = np.where(high < 0.5, 5.8, np.where((high > 1.5) & (side < 0.5), 9.4, HOLE))
        free = (a < b) & there.ravel()
        free &= ~np.isin(a * len(p) + b, self.pairs @ [len(p), 1])
        self.apart = np.column_stack((a, b))[free], least[free]

    def draw(self, rounds=300):
        """Draw the links together on the hung sheet. That gives way on the
        bias like cloth, but links reach each other only so far."""
        p = self.place["point"]
        n = len(p)
        (a, b), ((c, e), least) = self.pairs.T, (self.apart[0].T, self.apart[1])
        share = 0.9 / np.maximum(np.bincount(self.pairs.ravel(), minlength=n), 1)[:, None]

        def moved(one, other, d):
            return np.stack([np.bincount(one, k, n) - np.bincount(other, k, n) for k in d.T], -1)

        x, last = p, p
        for turn in range(rounds):
            if turn % 15 == 0:
                k = self.tree.query(x, workers=4)[1]
                where, way = (f[k] for f in self.sheet)
            # Each keeps some of its last step, so that slack travels far.
            x, last = x + 0.9 * (x - last), x
            d = x[b] - x[a]
            size = length(d)
            off = np.maximum(size - links.OPEN, 0.0) + np.minimum(size - links.SHUT, 0.0)
            x = x + share * moved(a, b, d * (off / (size + 1e-9))[:, None])
            d = x[e] - x[c]
            size = length(d)
            x = x + moved(c, e, d * (0.25 * np.minimum(size - least, 0.0) / (size + 1e-9))[:, None])
            x = x - ((x - where) * way).sum(1, keepdims=True) * way
        self.place["point"] = x

    def lean(self):
        """Lay each link along its neighbours. It leans against theirs."""
        place, four = self.place, self.four
        there = four >= 0
        q = place["point"][four]
        up, down = there[:, 0] & there[:, 1], there[:, 2] & there[:, 3]
        along = (q[:, 1] - q[:, 0]) * up[:, None] + (q[:, 3] - q[:, 2]) * down[:, None]
        both = np.maximum(up.astype(int) + down, 1)[:, None]
        place["along"] = np.where((up | down)[:, None], along / both, PITCH * self.x)
        place["up"], place["pitch"] = self.y, length(place["along"])
        way = np.where(place["row"] % 2 > 0, 1, -1)
        a, b = self.pairs.T
        for arm in ARMS:
            own = place["arm"] == arm
            seam = own[a] != own[b]
            if (way[a] * way[b])[seam].sum() > 0:
                way[own] *= -1
        beside = np.bincount(a, way[b], len(way)) + np.bincount(b, way[a], len(way))
        way = np.where((place["row"] < 0) & (beside != 0), -np.sign(beside), way)
        place["odd"] = way > 0


def lattice(surface, shape):
    """Where every link lies. Rows of two pieces meet at the armhole and on
    the shoulder. Links that would lie in each other there are left out, and
    the holes between them are closed."""
    count = 2 * round(2.0 * shape.chest / PITCH)
    rows = round(shape.length / links.ROW)
    lower = shape.length / rows
    row = Row()
    trunk(surface, row, lower, count, rows)
    shoulders(surface, row, lower, count, rows, shape.chest)
    base = surface.flat["left"]
    wide = base[-1, -1, 0] - base[-1, 0, 0]
    sleeves(surface, row, lower, round(wide / PITCH))
    place = parted(row.all())
    # Draw the net together, and once more after closing its holes.
    for rounds in (300, 200):
        net = Net(surface, place, lower)
        net.draw(rounds)
        place = joining(surface, parted(net.place))
    net = Net(surface, place, lower)
    net.lean()
    return net.place


def held(place, motion):
    """The cell of the coat that carries each link. Beside an armhole that is
    the nearer one of body and sleeve, whichever part of the shirt it is in."""
    p, arm = place["point"], place["arm"] > 0.5
    seats = [motion.seat(p, np.full(len(p), part)) for part in (False, True)]
    feet = [motion.foot(seat) for seat in seats]
    away = [length(p - foot) for foot, _ in feet]
    alike = (feet[0][1] * feet[1][1]).sum(1) > 0.0
    arm = np.where(alike, away[1] < away[0], arm)
    return np.where(arm[:, None], seats[1], seats[0])


def beside(at, out, by, way, most=30.0):
    """How far along the coat the next link is that a place on it carries."""
    away, k = cKDTree(by).query(at, 24, distance_upper_bound=most, workers=4)
    k = np.where(np.isfinite(away), k, 0)
    along = np.abs(((by[k] - at[:, None]) * out[:, None]).sum(-1)) < 7.0
    along &= (way[k] * out[:, None]).sum(-1) > 0.3
    return np.where(along, away, most).min(1)


def lining(coat, motion, place, seat):
    """Rows of links on the coat itself, wherever it carries none of the shirt.

    That is inside its folds, and where the shirt hangs clear of it. Nobody
    sees them until he lifts an arm or bends. Then a fold opens, and without
    them the padding would show."""
    row, seats = Row(), []
    arms = dict(zip(cut.SLEEVES, ARMS, strict=True))
    carried = motion.foot(seat)
    for name in cut.NAMES:
        piece, arm = Piece(coat, name), arms.get(name, 0.0)
        low, high = (f(piece.flat.reshape(-1, 2), axis=0) for f in (np.min, np.max))
        j, i = np.meshgrid(*(np.arange(int(d / s) + 2) for d, s in zip((high - low)[::-1], (links.ROW, PITCH))), indexing="ij")
        q = np.stack((low[0] + (i + 0.5 * (j % 2)) * PITCH, low[1] + (j + 0.5) * links.ROW), -1).reshape(-1, 2)
        own = piece.inside(q, 2.0)
        chart = piece.find(q[own])
        fine = np.isfinite(chart).all(1)
        chart, j = chart[fine], j.ravel()[own][fine]
        motion.attach(name, chart / aketon.DETAIL)
        cells = motion.maps.pop()
        foot, out = motion.foot(cells)
        # Not beyond a hem, and not where one sees the coat in a sleeve. A cuff
        # hangs beside the skirt, so a sleeve asks the links of its own arm.
        point = foot + SEAT * out
        part = np.flatnonzero(place["arm"] == arm)
        near = part[cKDTree(place["point"][part]).query(point)[1]]
        clear = place["edge"][near] > (MOUTH if arm else RIM)
        clear &= beside(foot, out, *carried) > HOLE
        _, along, up = piece.take(chart[clear])
        row.add(point=point[clear], along=along, up=up, pitch=PITCH, row=j[clear], turn=-1.0, arm=arm, edge=2.0 * MOUTH)
        seats.append(cells[clear])
    more = row.all()
    return dict(more, odd=more["row"] % 2 > 0), np.concatenate(seats)


def worn(place, h):
    """Shares of sweat and of rubbing at each link."""
    p = place["point"].copy()
    p[:, 2] *= 1500.0 / (1500.0 + h)
    x, y, z = p.T
    pit = np.exp(-(((np.abs(x) - 185.0) / 60.0) ** 2) - ((z - 1215.0) / 85.0) ** 2)
    neck = np.exp(-(place["edge"] / 26.0) ** 2) * (z > 1300.0) * (place["arm"] < 0.5)
    belt = np.exp(-(((z - 1001.0) / 26.0) ** 2)) * (place["arm"] < 0.5)
    hem = ramp(z, 800.0, 712.0) * (place["arm"] < 0.5)
    wet = 0.85 * pit + 0.7 * neck + 0.55 * belt + 0.45 * hem
    rubbed = 0.9 * ramp(z, 1350.0, 1430.0) + 0.5 * belt + 0.35 * np.exp(-(((np.abs(x) - 250.0) / 50.0) ** 2))
    return np.clip(wet, 0.0, 1.2), np.clip(rubbed, 0.0, 1.0)


def make(folder, outer, inner, motion, legs, man):
    """The shirt, its hung sheet and how high the girdle sits on it."""
    padded = Padded(outer, inner, legs, man)
    surface, _, waist = fit(padded)
    place = lattice(surface, shape(padded))
    seat = held(place, motion)
    more, below = lining(inner, motion, place, seat)
    place = {k: np.concatenate((place[k], more[k])) for k in place}
    centre, along, up = (studio(place[k]) for k in ("point", "along", "up"))
    points, normals, faces = links.rings(centre, along, up, place["pitch"], place["odd"], 1279)
    count = points.shape[1]
    motion.maps.append(np.repeat(np.concatenate((seat, below)), count, 0))
    wet, rubbed = worn(place, man.h)

    def village(a):
        return a[..., [0, 2, 1]] * [1.0, -1.0, 1.0]

    v = links.iron(village(points), village(normals), 47, wet=wet, rubbed=rubbed)
    item = write_item(folder, "mail", NAME, [("cloth", v, faces)])
    motion.write(folder / (NAME + ".cloth"), item["vertices"], cloth=MAIL, slit=16.0, rides=True)
    return dict(item, fabric="mail"), surface, waist
