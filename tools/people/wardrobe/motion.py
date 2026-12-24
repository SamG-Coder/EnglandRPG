"""The moving cloth under a hung garment.

WVE3 begins like WVE1: nodes, ordered quad cells and one attachment for each
render vertex. Then follow the pieces as grids with the taut length of every
step, the sewn nodes, the neck slit and the dressed body the cloth rests on.
WVE4 has only the first part. It rides on the nodes of the garment before it,
so two layers of one hung surface share one simulation and cannot cross.
"""

import struct

import numpy as np
from mesh import unit
from scipy.spatial import cKDTree

from . import cut as pattern
from .cut import Layout
from .hang import length, shell, tube
from .panels import quads

LIVE = Layout(32, 16, 16, 48)
SKIN, GARMENT = 0, 1
TRUNK, ARM, SHOULDER = 0, 1, 2  # a shoulder carries the body and the sleeve
NEIGHBOURS = 8
# Below this height a sleeve may lie beside the body. Within the second
# distance of each other both keep no more than the third from the skin.
BESIDE = (1330.0, 50.0, 4.5)
TIE = np.dtype([("ends", "<u2", 2), ("most", "<f4")])
THREAD = np.dtype(
    [("place", "<f4", 4), ("taut", "<f4", 2), ("near", "<u4"), ("sleeve", "<u4"), ("next", "<u2", 4)]
)
PLACE = np.dtype(
    [
        ("point", "<f4", 3),
        ("kind", "<u4"),
        ("normal", "<f4", 3),
        ("limb", "<u4"),
        ("near", "<u2", NEIGHBOURS),
    ]
)


def within(cells, points):
    """The nearest place in one cell for each point, as the shares across and
    along that a file stores, and the distance to it."""
    a, b, c, d = cells.transpose(1, 0, 2)
    u = v = np.full((len(points), 1), 0.5)
    for _ in range(5):
        off = (a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v - points
        x = (b - a) * (1 - v) + (d - c) * v
        y = (c - a) * (1 - u) + (d - b) * u
        xx, xy, yy = ((m * n).sum(1, keepdims=True) for m, n in ((x, x), (x, y), (y, y)))
        ox, oy = (off * x).sum(1, keepdims=True), (off * y).sum(1, keepdims=True)
        det = np.maximum(xx * yy - xy * xy, 1e-6)
        u = np.clip(u - (ox * yy - oy * xy) / det, 0.0, 1.0)
        v = np.clip(v - (oy * xx - ox * xy) / det, 0.0, 1.0)
    off = (a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v - points
    return np.rint(np.column_stack((u, v)) * 65535), length(off)


def scatter(points, spacing, rng):
    """Evenly spread points no closer than the spacing."""
    tree = cKDTree(points)
    free = np.ones(len(points), bool)
    kept = []
    for i in rng.permutation(len(points)):
        if free[i]:
            kept.append(i)
            free[tree.query_ball_point(points[i], spacing)] = False
    return np.array(sorted(kept))


class Body:
    """Places on the skin and inner clothing that carry the cloth."""

    def __init__(self, man):
        rng = np.random.default_rng(1183)
        h = man.h
        points, normals, kinds, limbs = [], [], [], []

        def add(p, n, kind, limb):
            points.append(p)
            normals.append(n)
            kinds.append(np.full(len(p), kind))
            limbs.append(np.broadcast_to(limb, len(p)))

        # Shoulders, chest and arms down to the knuckles.
        p, n, w = (a[: man.upper] for a in (man.points, man.normals, man.weight))
        high = p[:, 2] > man.pit
        hanging = (w > 0.5) & ~high & (p[:, 2] > 770.0 + 0.45 * h)
        # Arm and ribs face each other in the armpit. The skin over the top of
        # the shoulder is one surface under the body and the sleeve.
        joined = (w > 0.25) & (w <= 0.7) | (p[:, 2] > 1285.0 + 0.75 * h)
        limb = np.select([joined, w > 0.7], [SHOULDER, ARM], TRUNK)
        for part, spacing in ((high, 21.0), (hanging, 16.5)):
            q = np.flatnonzero(part)
            q = q[scatter(p[q], spacing, rng)]
            add(p[q], n[q], SKIN, limb[q])
        p, n = man.ribs
        q = scatter(p, 22.0, rng)
        add(p[q], n[q], SKIN, TRUNK)
        # The hips over every inner layer, then each leg to the calf.
        crotch = 836.0 + 0.66 * h
        first, last = ((z - 480.0) / 6.0 for z in (crotch, 1050.0 + 0.7 * h))
        rows = slice(int(np.ceil(first)), int(last) + 1, 4)
        q, out = shell(man.radius, 480.0)
        shape = (*man.radius.shape, 3)
        add(*(a.reshape(shape)[rows, ::5].reshape(-1, 3) for a in (q, out)), GARMENT, TRUNK)
        for side in (-1.0, 1.0):
            own = man.trunk[(man.trunk[:, 0] * side > 2.0) & (man.trunk[:, 2] < crotch + 30.0)]
            centre = (87.0 * side, -4.0)
            low = man.low
            q, out = shell(tube(own, low, crotch, sectors=96, centre=centre), low, centre=centre)
            q, out = (a.reshape(-1, 96, 3) for a in (q, out))
            knee = int((400.0 + 0.4 * h - low) / 6.0)
            for part in ((slice(0, knee, 6), slice(None, None, 6)), (slice(knee, None, 4), slice(None, None, 4))):
                add(q[part].reshape(-1, 3), out[part].reshape(-1, 3), GARMENT, TRUNK)
        self.points = np.concatenate(points)
        self.normals = np.concatenate(normals)
        self.kind = np.concatenate(kinds)
        self.limb = np.concatenate(limbs)
        self.near = self._neighbours()

    def cover(self, points, outward, sleeve):
        """Skin beside the armhole carries whatever lies on it when fitted."""
        for limb, own in ((ARM, ~sleeve), (TRUNK, sleeve)):
            away, k = cKDTree(points[own]).query(self.points)
            same = np.einsum("ij,ij->i", self.normals, outward[own][k]) > 0.5
            here = (self.limb == limb) & (self.kind == SKIN) & (away < 26.0) & same
            self.limb[here] = SHOULDER
        self.near = self._neighbours()

    def _neighbours(self):
        """Steps a sliding thread can take without jumping to another limb,
        one in each direction over the skin."""
        _, k = cKDTree(self.points).query(self.points, k=72)
        k = k[:, 1:]
        n = self.normals
        same = self.limb[k] + self.limb[:, None] != ARM + TRUNK
        same |= self.limb[k] == self.limb[:, None]
        same &= np.einsum("ijk,ik->ij", n[k], n) > 0.1
        side = np.cross(n, np.where(abs(n[:, 2:]) < 0.8, [[0.0, 0.0, 1.0]], [[0.0, 1.0, 0.0]]))
        side /= length(side)[:, None]
        up = np.cross(n, side)
        step = self.points[k] - self.points[:, None]
        angle = np.arctan2(np.einsum("ijk,ik->ij", step, up), np.einsum("ijk,ik->ij", step, side))
        sector = np.floor((angle / (2 * np.pi) + 0.5) * NEIGHBOURS).astype(int) % NEIGHBOURS
        result = np.repeat(np.arange(len(k))[:, None], NEIGHBOURS, 1)
        for j in range(k.shape[1] - 1, -1, -1):
            i = np.flatnonzero(same[:, j])
            result[i, sector[i, j]] = k[i, j]
        return result

    def nearest(self, points, sleeve):
        """Nearest place on the arms or on the trunk, with the shoulders."""
        k = np.flatnonzero(self.limb != (TRUNK if sleeve else ARM))
        return k[cKDTree(self.points[k]).query(points)[1]]


class Motion:
    """Simulation grid of one hung surface."""

    def __init__(self, surface, man, sag, gap, layout=LIVE, body=None):
        self.layout = layout
        names = layout.names
        self.cells = np.concatenate([quads(layout.grid(name)) for name in names])
        steps = {name: self._steps(surface.point[name].shape, name) for name in names}
        self.steps = {name: tuple(s / 2 for s in step) for name, step in steps.items()}

        def gather(field):
            parts = [field[name][:: steps[name][0], :: steps[name][1]] for name in names]
            return np.concatenate([p.reshape(-1, *p.shape[2:]) for p in parts])

        self.points = gather(surface.point)
        self.outward = gather(surface.normal)
        self.sag = gather(sag)
        self.taut = np.concatenate([self._taut(surface, name, steps[name]) for name in names])
        sleeve = np.zeros(layout.count(), bool)
        for name in set(names).intersection(pattern.SLEEVES):
            sleeve[layout.grid(name)] = True
        self.sleeve = sleeve
        if body is None:
            body = Body(man)
            body.cover(self.points, self.outward, sleeve)
        self.body = body
        self.near = np.zeros(layout.count(), np.int64)
        for part in (False, True):
            own = sleeve == part
            self.near[own] = body.nearest(self.points[own], part)
        offset = self.points - body.points[self.near]
        rest = np.einsum("ij,ij->i", offset, body.normals[self.near])
        self.clear = np.clip(rest, 0.0, gap)
        self.support = self._support(man)
        self.maps = []

    def make_room(self):
        """A broad man has little room between his arm and his side. A sleeve
        could catch there in the garment while he walks, and its lining would
        show at the elbow. So both lie closer to him, and the sleeves stray
        less than half as far."""
        low, reach, least = BESIDE
        for part in (False, True):
            own = np.flatnonzero(self.sleeve == part)
            away = cKDTree(self.points[self.sleeve != part]).query(self.points[own])[0]
            close = own[(away < reach) & (self.points[own, 2] < low)]
            self.clear[close] = np.minimum(self.clear[close], least)
        self.sag[self.sleeve] *= 0.45

    def _steps(self, shape, name):
        h, w = self.layout.shape(name)
        return (shape[0] - 1) // (h - 1), (shape[1] - 1) // (w - 1)

    def _taut(self, surface, name, step):
        """Length of the cloth from each node to the next column and row."""
        g = surface.flat[name]
        r, c = step
        across = length(np.diff(g, axis=1))[::r]
        along = length(np.diff(g, axis=0))[:, ::c]
        across = np.add.reduceat(across, np.arange(0, across.shape[1], c), axis=1)
        along = np.add.reduceat(along, np.arange(0, along.shape[0], r), axis=0)
        h, w = self.layout.shape(name)
        taut = np.zeros((h, w, 2))
        taut[:, :-1, 0] = across
        taut[:-1, :, 1] = along
        return taut.reshape(-1, 2)

    def _support(self, man):
        """The point of the body whose movement each node follows.

        Below the waist the cloth hangs from the hips. The legs only push it.
        """
        place = self.body.points[self.near].copy()
        kind = np.where(self.body.kind[self.near] == GARMENT, 2.0, 0.0)
        low = (place[:, 2] < 1040.0 + 0.7 * man.h) & ~self.sleeve
        place[low] = self.points[low]
        kind[low] = 1.0
        cuff = self.sleeve & (place[:, 2] < man.wrist - 12.0)
        place[cuff, 2] = man.wrist - 12.0
        return np.column_stack((place * 0.001, kind))

    def attach(self, name, chart):
        """Bind render points given in rows and columns of the drape."""
        g = self.layout.grid(name)
        row, col = (chart[:, k] / self.steps[name][k] for k in (0, 1))
        i = np.clip(np.floor(row + 1e-9).astype(int), 0, g.shape[0] - 2)
        j = np.clip(np.floor(col + 1e-9).astype(int), 0, g.shape[1] - 2)
        uv = [np.rint(np.clip(t, 0.0, 1.0) * 65535) for t in (col - j, row - i)]
        corners = [g[i, j], g[i, j + 1], g[i + 1, j], g[i + 1, j + 1]]
        self.maps.append(np.column_stack([*corners, *uv]).astype("<u2"))

    def seat(self, points, sleeve):
        """The nearest cell for loose points that lie over this cloth, on the
        sleeves or on the rest of it."""
        found = np.zeros((len(points), 6), "<u2")
        for part in (False, True):
            own = np.flatnonzero(sleeve == part)
            names = pattern.SLEEVES if part else pattern.NAMES[:6]
            grids = [self.layout.grid(name) for name in names]
            corners = [np.stack((g[:-1, :-1], g[:-1, 1:], g[1:, :-1], g[1:, 1:]), -1) for g in grids]
            corners = np.concatenate([c.reshape(-1, 4) for c in corners])
            place = self.points[corners]
            near = cKDTree(place.mean(1)).query(points[own], k=8)[1]
            least = np.full(len(own), np.inf)
            for k in near.T:
                uv, away = within(place[k], points[own])
                better = away < least
                least[better] = away[better]
                found[own[better]] = np.column_stack((corners[k], uv))[better]
        return found

    def nearest(self, points):
        """The nodes of the front or back that lie closest to some places."""
        body = np.flatnonzero(~self.sleeve)
        return body[cKDTree(self.points[body]).query(points)[1]]

    def hold(self, points, corners):
        """One wide cell for a stiff thing that lies on the cloth. It follows
        these four nodes together."""
        cell = np.broadcast_to(corners, (len(points), 4))
        return np.column_stack((cell, within(self.points[cell], points)[0])).astype("<u2")

    def bridge(self, left, right, across, along):
        """Bind a patch between two edges of nodes, such as behind the slit."""
        i = np.clip(np.floor(along).astype(int), 0, len(left) - 2)
        corners = [left[i], right[i], left[i + 1], right[i + 1]]
        uv = [np.rint(np.clip(t, 0.0, 1.0) * 65535) for t in (across, along - i)]
        self.maps.append(np.column_stack([*corners, *uv]).astype("<u2"))

    def lay(self, nodes, chart):
        """Bind a piece that lies over the cloth to a wide net of its nodes. It
        spans the folds between them and does not follow each one."""
        row, col = chart.reshape(-1, 2).T
        i = np.clip(np.floor(row).astype(int), 0, nodes.shape[0] - 2)
        j = np.clip(np.floor(col).astype(int), 0, nodes.shape[1] - 2)
        uv = [np.rint(np.clip(t, 0.0, 1.0) * 65535) for t in (col - j, row - i)]
        corners = [nodes[i, j], nodes[i, j + 1], nodes[i + 1, j], nodes[i + 1, j + 1]]
        self.maps.append(np.column_stack([*corners, *uv]).astype("<u2"))

    def place(self, corners, uv):
        """Where a set of attachments lies on the resting grid."""
        return self._between(self.points, corners, uv)

    def foot(self, maps):
        """The place on the resting grid that carries each attachment, and the
        way out of the cloth there."""
        corners, uv = maps[:, :4], maps[:, 4:]
        return self.place(corners, uv), unit(self._between(self.outward, corners, uv))

    @staticmethod
    def _between(field, corners, uv):
        u, v = (uv / 65535.0).T
        a, b, c, d = field[corners].transpose(1, 0, 2)
        u, v = u[:, None], v[:, None]
        return (a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v

    def neckline(self, slit):
        """Rows of the opening at the neck, the nodes on both sides of it and
        how far those may part. A garment of another cut has none."""
        if not isinstance(self.layout, Layout):
            return (), (), ()
        low, top = self.layout.slit()
        rows = np.arange(low + 1, top + 1)
        sides = [self.layout.grid(name)[rows, k] for name, k in (("front-left", 0), ("front-right", -1))]
        return rows, sides, slit * 0.001 * np.linspace(0.0, 1.0, top - low + 1)[1:] ** 0.8

    def write(self, path, count, *, cloth, slit, rides=False, covers=0):
        maps = np.concatenate(self.maps)
        self.maps = []
        if len(maps) != count:
            raise ValueError("Incomplete cloth attachment")
        travel = np.clip(self.sag * 0.001, 0.0, 0.22)
        clear = np.minimum(self.clear * 0.001, 0.02)
        nodes = np.column_stack((self.points * 0.001, travel, self.outward, clear))
        if not np.isfinite(nodes).all() or len(nodes) > 65535:
            raise ValueError("Invalid moving cloth")
        group, node = self.layout.sewn()
        body = self.body
        rows, sides, gap = self.neckline(slit)
        with path.open("xb") as f:
            magic = b"WVE4" if rides else b"WVE3"
            f.write(struct.pack("<4sIII", magic, len(nodes), len(self.cells), len(maps)))
            nodes.astype("<f4").tofile(f)
            self.cells.astype("<u2").tofile(f)
            maps.tofile(f)
            if rides:
                return
            shapes = [self.layout.shape(name) for name in self.layout.names]
            f.write(struct.pack("<4I", len(shapes), len(node), len(rows), len(body.points)))
            f.write(struct.pack("<4f", cloth.mass, cloth.bend * 1e6, cloth.shear, covers))
            np.array(shapes, "<u2").tofile(f)
            order = np.argsort(group, kind="stable")
            np.column_stack((node[order], group[order])).astype("<u2").tofile(f)
            ties = np.zeros(len(rows), TIE)
            if len(rows):
                ties["ends"] = np.column_stack(sides)
                ties["most"] = gap
            ties.tofile(f)
            threads = np.zeros(len(nodes), THREAD)
            threads["place"] = self.support
            threads["taut"] = self.taut * 0.001
            threads["near"] = self.near
            threads["sleeve"] = self.sleeve
            threads["next"] = self.layout.around()
            threads.tofile(f)
            places = np.zeros(len(body.points), PLACE)
            places["point"] = body.points * 0.001
            places["kind"] = body.kind
            places["normal"] = body.normals
            places["limb"] = body.limb
            places["near"] = body.near
            places.tofile(f)


def looseness(surface, man, *, waist=None, share=1.0):
    """How far the cloth may hang away under its own weight, in millimetres.

    It is held at the neck, over the shoulders and at the crown of a sleeve.
    A belt grips it. The skirt below hangs free.
    """
    sag = {}
    h = man.h
    for name, p in surface.point.items():
        z = p[..., 2]
        if name in pattern.SLEEVES:
            d = surface.edge[name]["top"]
            s = np.interp(d, [0.0, 60.0, 190.0, 330.0, 560.0, 640.0], [5.0, 9.0, 17.0, 20.0, 18.0, 12.0])
        else:
            levels = [541.0 + 0.2 * h, 700.0 + 0.5 * h, 860.0 + 0.6 * h, 1000.0 + 0.67 * h]
            levels += [1183.0 + 0.75 * h, 1330.0 + 0.9 * h, 1440.0 + h, 1500.0 + h]
            s = np.interp(z, levels, [165.0, 120.0, 72.0, 40.0, 17.0, 8.0, 3.5, 2.0])
            if waist is not None and name in ("front", "back"):
                y = z - waist
                hold = np.interp(np.abs(y), [13.0, 20.0, 60.0, 150.0], [0.0, 2.5, 14.0, 60.0])
                s = np.minimum(s, np.where(y < 0, 1.25 * hold, hold))
        sag[name] = s * share
    return sag


