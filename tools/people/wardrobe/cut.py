"""Flat pieces of a tunic with set-in sleeves, in millimetres on the uncut cloth.

Front and back, two half yokes on each side and a pair of sleeves. Each piece
is one grid, so the same rows and columns serve the drape, the finished mesh
and the moving cloth. The flat place of a node is also its grain coordinate.
"""

from dataclasses import astuple, dataclass

import numpy as np

# Trunk rows, half a panel, yoke rows and sleeve rows of the drape.
ROWS, HALF, YOKE, SLEEVE = 96, 48, 48, 96
NAMES = ("front", "back", "front-left", "front-right", "back-left", "back-right", "left", "right")
YOKES = NAMES[2:6]
SLEEVES = NAMES[6:]
# Share of a yoke, from the armpit upwards, where the neck slit starts and ends.
SLIT = (1 / 2, 3 / 4)
# Where the skirt widens, from one side seam to the other. Gores let into the
# cloth there give soft folds that begin at the waist.
GORES = {"front": (-0.70, -0.23, 0.26, 0.67), "back": (-0.62, -0.17, 0.31, 0.75)}


@dataclass
class Cut:
    chest: float  # half of one panel at the armpit
    waist: float  # half of one panel where the skirt begins to open
    hem: float
    flare: float  # depth of that place below the armpit
    length: float  # armpit to hem
    arm: float  # shoulder end to cuff over the crown
    bicep: float
    cuff: float
    front: float = 374.0  # armpit to the neck point
    back: float = 400.0
    slope: float = 72.0  # fall of the shoulder
    shoulder: float = 226.0  # centre to the armhole
    neck: float = 84.0
    scoop: float = 78.0
    nape: float = 20.0
    slit: float = 92.0
    rise: float = 0.0  # how far a deep neck climbs at once beside the slit


class Pieces:
    """Grids of nodes, one for each named piece, sewn together along edges.

    A garment says how many nodes each piece has and which edges meet."""

    names = ()

    def finer(self, k):
        """The same pieces with so many times the steps."""
        return type(self)(*(k * n for n in astuple(self)))

    def starts(self):
        sizes = [np.prod(self.shape(name)) for name in self.names]
        return dict(zip(self.names, np.cumsum([0, *sizes[:-1]]).tolist(), strict=True))

    def count(self):
        return sum(int(np.prod(self.shape(name))) for name in self.names)

    def grid(self, name):
        shape = self.shape(name)
        return self.starts()[name] + np.arange(np.prod(shape)).reshape(shape)

    def _within(self):
        """Nodes to the left, right, below and above in the same piece."""
        near = np.empty((self.count(), 4), np.int64)
        for name in self.names:
            g = self.grid(name)
            p = np.pad(g, 1, mode="edge")
            sides = p[1:-1, :-2], p[1:-1, 2:], p[:-2, 1:-1], p[2:, 1:-1]
            near[g.ravel()] = np.stack(sides, -1).reshape(-1, 4)
        return near

    def around(self):
        """The same nodes, continued across the seams. An open edge gives the
        node itself."""
        inside = self._within()
        near = inside.copy()
        for a, b in self.edges().values():
            for one, two in ((a, b), (b, a)):
                here, there = (self._side(run, inside) for run in (one, two))
                # The node beyond a seam lies one step inside the other piece.
                near[one, here] = inside[two, there ^ 1]
        return near

    def across(self):
        """Every seam as rows of four nodes: one step inside the first piece,
        the two that are sewn together and one step inside the second."""
        near = self._within()
        for name, (a, b) in self.edges().items():
            here, there = (self._side(run, near) for run in (a, b))
            yield name, np.stack((near[a, here ^ 1], a, b, near[b, there ^ 1]), 1)

    @staticmethod
    def _side(run, near):
        """Which edge of its piece each node of a sewn run lies on."""
        side = np.full(len(run), -1)
        for a, b in ((slice(None, -1), slice(1, None)), (slice(1, None), slice(None, -1))):
            for k, along in enumerate((2, 2, 0, 0)):
                follows = (near[run[a], along] == run[b]) | (near[run[a], along + 1] == run[b])
                edge = near[run[a], k] == run[a]
                here = side[a]
                here[(here < 0) & follows & edge & (run[a] != run[b])] = k
                side[a] = here
        if (side < 0).any():
            raise ValueError("Broken seam in the cut")
        return side

    def sewn(self):
        """Group and node of every sewn node. Corners join up to eight."""
        parent = np.arange(self.count())

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        for a, b in self.edges().values():
            for i, j in zip(a, b, strict=True):
                i, j = find(i), find(j)
                parent[max(i, j)] = min(i, j)
        root = np.array([find(i) for i in range(len(parent))])
        size = np.bincount(root, minlength=len(root))
        node = np.flatnonzero(size[root] > 1)
        return np.unique(root[node], return_inverse=True)[1], node


@dataclass(frozen=True)
class Layout(Pieces):
    """Number of steps along each piece. The sewn edges match at every size."""

    rows: int = ROWS
    half: int = HALF
    yoke: int = YOKE
    sleeve: int = SLEEVE
    names = NAMES

    def shape(self, name):
        if name in ("front", "back"):
            return self.rows + 1, 2 * self.half + 1
        if name in YOKES:
            return self.yoke + 1, self.half + 1
        return self.sleeve + 1, 2 * self.yoke + 1

    def slit(self):
        return tuple(int(round(k * self.yoke)) for k in SLIT)

    def edges(self):
        """Every sewn edge as two equally long runs of nodes."""
        g = {name: self.grid(name) for name in NAMES}
        front, back = g["front"], g["back"]
        low, top = self.slit()
        half, yoke = self.half, self.yoke
        fl, fr, bl, br = (g[name] for name in YOKES)
        left, right = g["left"], g["right"]
        return {
            "side-left": (front[:, -1], back[:, 0]),
            "side-right": (front[:, 0], back[:, -1]),
            "course": (
                np.r_[front[-1, : half + 1], front[-1, half:], back[-1, : half + 1], back[-1, half:]],
                np.r_[fr[0], fl[0], bl[0], br[0]],
            ),
            "shoulder-left": (fl[-1], bl[-1, ::-1]),
            "shoulder-right": (fr[-1], br[-1, ::-1]),
            "front": (fl[: low + 1, 0], fr[: low + 1, -1]),
            "back": (bl[: top + 1, -1], br[: top + 1, 0]),
            "armhole-left": (left[-1], np.r_[fl[:, -1], bl[yoke - 1 :: -1, 0]]),
            "armhole-right": (right[-1], np.r_[br[:, -1], fr[yoke - 1 :: -1, 0]]),
            "under-left": (left[:, 0], left[:, -1]),
            "under-right": (right[:, 0], right[:, -1]),
        }


def curve(a, b, c, d, steps, fine=200):
    """Stations at equal distance along a cubic curve."""
    t = np.linspace(0.0, 1.0, fine + 1)[:, None]
    s = 1.0 - t
    p = s**3 * a + 3 * s * s * t * b + 3 * s * t * t * c + t**3 * d
    length = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    at = np.linspace(0.0, length[-1], steps + 1)
    return np.column_stack([np.interp(at, length, k) for k in p.T])


def fill(bottom, top, left, right):
    """Blend four edges. Rows run from the bottom, columns from the left."""
    shape = (1,) * (bottom.ndim - 1)
    u = np.linspace(0.0, 1.0, len(bottom)).reshape(1, -1, *shape)
    v = np.linspace(0.0, 1.0, len(left)).reshape(-1, 1, *shape)
    ruled = (1 - v) * bottom[None] + v * top[None] + (1 - u) * left[:, None] + u * right[:, None]
    low = (1 - u) * bottom[0] + u * bottom[-1]
    high = (1 - u) * top[0] + u * top[-1]
    return ruled - (1 - v) * low - v * high


def courses(cut):
    """Depth and half width of the trunk rows."""
    y = np.linspace(-cut.length, 0.0, ROWS + 1)
    grow = (cut.hem - cut.waist) / (cut.length - cut.flare)
    upper = np.interp(y, [-cut.flare, 0.0], [cut.waist, cut.chest])
    return y, np.where(y < -cut.flare, cut.waist + grow * (-cut.flare - y), upper), grow


def spread(u, gores, share=0.72, width=0.055):
    """How far the skirt has opened at each column. Most of it is in the gores."""
    step = np.tanh((u[:, None] - np.array(gores)) / width).mean(1)
    step = 2.0 * (step - step[0]) / (step[-1] - step[0]) - 1.0
    return u + share * (step - u)


def trunk(cut, gores):
    """Straight to the waist. Below it the columns spread like a fan, each of
    the same length, so the hem hangs level."""
    y, width, grow = courses(cut)
    u = np.linspace(-1.0, 1.0, 2 * HALF + 1)
    turn = grow * spread(u, gores)
    x = width[:, None] * u
    drop = np.broadcast_to(y[:, None], x.shape).copy()
    low = y < -cut.flare
    depth = (-cut.flare - y[low])[:, None]
    x[low] = cut.waist * u + depth * np.sin(turn)
    drop[low] = -cut.flare - depth * np.cos(turn)
    return np.stack((x, drop), -1)


def yoke(cut, top, scoop, slit, hollow, rise=0.0):
    """One half above the armpit, columns from the centre to the armhole."""
    end = np.array([cut.shoulder, top - cut.slope])
    pit = np.array([cut.chest, 0.0])
    x = cut.shoulder - hollow
    armhole = curve(
        pit,
        np.array([cut.chest - 0.62 * (cut.chest - x), 2.0]),
        np.array([x - 4.0, 0.36 * end[1]]),
        end,
        YOKE,
    )
    low, high = (int(k * YOKE) for k in SLIT)
    base = np.array([0.0, top - scoop])
    point = np.array([cut.neck, top])
    ring = curve(
        base,
        np.array([0.6 * cut.neck, top - scoop + rise]),
        np.array([cut.neck - 0.05 * scoop, top - 0.5 * scoop]),
        point,
        YOKE - high,
    )
    if slit:
        height = np.interp(np.arange(high), [0, low, high], [0.0, base[1] - slit, base[1]])
    else:
        height = np.linspace(0.0, base[1], high + 1)[:-1]
    centre = np.vstack([np.column_stack([np.zeros(high), height]), ring])
    t = np.linspace(0.0, 1.0, HALF + 1)[:, None]
    return fill(t * pit, point + t * (end - point), centre, armhole)


def head(cut, steps):
    """Crown of the sleeve, raised until it fills the armhole with a little ease."""
    t = np.linspace(-1.0, 1.0, 801)
    crown = 0.5 + 0.5 * np.cos(np.pi * np.abs(t) ** 1.08)

    def outline(height):
        p = np.column_stack((t * cut.bicep * 0.5, height * crown))
        return p, np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]

    low, high = 20.0, 400.0
    for _ in range(40):
        middle = 0.5 * (low + high)
        if outline(middle)[1][-1] < 1.02 * steps.sum():
            low = middle
        else:
            high = middle
    p, s = outline(low)
    at = np.r_[0.0, np.cumsum(steps)] / steps.sum() * s[-1]
    return np.column_stack([np.interp(at, s, k) for k in p.T]), low


def sleeve(cut, first, second):
    """The front or back of the armhole comes first, from cuff to crown."""
    steps = [np.linalg.norm(np.diff(edge, axis=0), axis=1) for edge in (first, second)]
    crown, height = head(cut, np.r_[steps[0], steps[1][::-1]])
    crown = crown + [0.0, cut.arm - height]
    k = np.linspace(-0.5, 0.5, 2 * YOKE + 1)
    t = np.linspace(0.0, 1.0, SLEEVE + 1)[:, None]
    x = (1 - t) * k * cut.cuff + t * crown[:, 0]
    # Room at the elbow. The seam under the arm is not a straight taper.
    x += np.interp(t, [0.0, 0.30, 0.55, 1.0], [0.0, 0.10, 0.08, 0.0]) * k * cut.cuff
    return np.stack((x, t * crown[:, 1]), -1)


def pieces(cut):
    front = yoke(cut, cut.front, cut.scoop, cut.slit, 9.0, cut.rise)
    back = yoke(cut, cut.back, cut.nape, 0.0, 1.0)
    mirror = np.array([-1.0, 1.0])
    # Seen from outside, rows run upwards and columns to the right. The
    # wearer's left is at +X, so the columns of the back start there.
    return {
        "front": trunk(cut, GORES["front"]),
        "back": trunk(cut, GORES["back"]),
        "front-left": front,
        "front-right": (front * mirror)[:, ::-1],
        "back-left": (back * mirror)[:, ::-1],
        "back-right": back,
        "left": sleeve(cut, front[:, -1], back[:, -1]),
        "right": sleeve(cut, back[:, -1], front[:, -1]),
    }


def thin(grid, layout):
    """Every so many nodes of a drape grid, for a coarser layout."""
    rows, cols = grid.shape[:2]
    h, w = layout
    return grid[:: (rows - 1) // (h - 1), :: (cols - 1) // (w - 1)]
