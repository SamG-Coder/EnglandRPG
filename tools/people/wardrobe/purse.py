"""A leather purse that hangs from the girdle, in millimetres.

A round piece of calf is drawn together at its neck with a thong, and the same
thong goes over the girdle. A few coins weigh the bottom down. The purse lies
on the skirt of the cote and moves with that. A purse of leather on a girdle is
in Chaucer. This form is a reconstruction, see docs/history/people.md.
"""

import numpy as np
from exterior import village
from mesh import unit, write_item
from scipy.spatial import cKDTree

from . import finish, leather, textile
from . import wear as marks
from .cord import line
from .fit import studio
from .girdle import WIDTH
from .panels import ramp

AT = 112.0  # along the girdle from the buckle to his left
DROP = 34.0  # from the lower edge of the girdle to the thong round the neck
HEIGHT = 112.0  # from that thong to the bottom
FRILL = 21.0
WIDE, NECK = 49.0, 14.5  # half its width
DEEP, THIN = 23.0, 10.5  # from back to front at the belly and half of it at the neck
CALF = np.array([0.150, 0.066, 0.030])
THONG = np.array([0.062, 0.027, 0.014])
ROUND = 1.6  # half the thickness of the thong
SEED = 27


def outline(d):
    """Half the width and the depth at so many millimetres below the neck."""
    t = np.maximum(d, 0.0) / HEIGHT
    full = ramp(t, -0.08, 0.60)
    end = np.sqrt(np.maximum(1.0 - (np.maximum(t - 0.62, 0.0) / 0.38) ** 2, 0.0))
    open_ = np.maximum(-d, 0.0) / FRILL
    wide = (NECK + (WIDE - NECK) * full) * end + 13.0 * open_**0.8
    deep = (2.0 * THIN + (DEEP - 2.0 * THIN) * full) * end + 9.0 * open_**0.8
    return wide, deep


def bag():
    """Points as (to his left, down, outwards) on rows from the frill to the
    bottom and columns all round, with their places on the uncut leather."""
    rng = np.random.default_rng(SEED)
    low = 0.62 * HEIGHT
    down = np.r_[
        np.linspace(-FRILL, 0.0, 22)[:-1],
        np.linspace(0.0, low, 64)[:-1],
        low + (HEIGHT - low) * np.sin(np.linspace(0.0, 0.497 * np.pi, 48)),
    ][:, None]
    a = np.linspace(0.0, 2.0 * np.pi, 289)
    c, s = np.cos(a), np.sin(a)
    wide, deep = outline(down)
    x = wide * np.sign(c) * np.abs(c) ** 0.88
    # It is round in front and lies flat on the skirt.
    front = s > 0.0
    out = deep * np.where(front, np.abs(s) ** 0.88, -0.16 * np.abs(s))
    # Pleats of unequal size run down from the thong and up into the frill.
    k = np.arange(10, 17)
    pleat = (rng.uniform(0.5, 1.0, len(k)) * np.cos(a[:, None] * k + rng.uniform(0, 2 * np.pi, len(k)))).sum(1)
    pleat = np.tanh(1.6 * pleat / np.abs(pleat).max())
    far = 26.0 * (1.0 + 0.5 * np.cos(3.0 * a + 1.0) + 0.3 * np.cos(5.0 * a))
    size = 2.5 * np.where(down > 0.0, np.exp(-down / far), 1.0 + 0.9 * np.maximum(-down, 0.0) / FRILL)
    size = size * np.where(front, 1.0, 0.45)
    x, out = x + size * pleat * c, out + size * pleat * s
    # Coins press softly against the front near the bottom.
    press = np.zeros_like(x)
    for cx, cy, r in zip(rng.uniform(-26, 26, 9), rng.uniform(64, 97, 9), rng.uniform(9.0, 13.5, 9), strict=True):
        lump = np.exp(-((np.hypot(x - cx, down - cy) / r) ** 4))
        press = np.maximum(press, rng.uniform(0.4, 1.0) * lump)
    out = out + 1.1 * press * front * ramp(out, 4.0, 12.0)
    p = np.stack((x, np.broadcast_to(down, x.shape), out + 1.5 + 0.16 * deep), -1)
    p = p + (leather.wear_field(p, 15.0) * ramp(down, 4.0, 30.0) * ramp(down, HEIGHT, HEIGHT - 14.0))[..., None] * [
        0.3,
        0.0,
        0.55,
    ]
    p[:, -1] = p[:, 0]
    around = np.linalg.norm(np.diff(p, axis=1), axis=-1)
    around = np.concatenate((np.zeros((len(p), 1)), np.cumsum(around, axis=1)), 1)
    along = np.linalg.norm(np.diff(p, axis=0), axis=-1).mean(1)
    st = np.stack((around, np.broadcast_to(np.r_[0.0, np.cumsum(along)][:, None], around.shape)), -1)
    return p, st


class Place:
    """Where the purse hangs. It leans on the outermost folds of the skirt."""

    def __init__(self, front, outside):
        spots = front.project(AT + np.array([0.0, 0.0, 5.0]), np.array([-0.5 * WIDTH, 0.0, 0.0]), 0.0)[0]
        edge, face, beside = village(spots)
        self.side = unit((beside - face) * [1.0, 1.0, 0.0])
        self.out = np.cross(self.side, [0.0, 0.0, 1.0])
        p = outside[0] - edge
        x, down, off = p @ self.side, -p[:, 2], p @ self.out
        near = (np.abs(x) < WIDE) & (off > -40.0) & (off < 60.0)
        high, low = (
            np.percentile(off[near & (down > a) & (down < b)], 97.0)
            for a, b in ((8.0, DROP + 0.3 * HEIGHT), (DROP + 0.5 * HEIGHT, DROP + HEIGHT))
        )
        lean = np.clip((low - high) / (0.6 * HEIGHT), 0.0, 0.45)
        self.down = unit(np.array([0.0, 0.0, -1.0]) + lean * self.out)
        self.off = unit(self.out + [0.0, 0.0, lean])
        self.neck = edge + (high + 1.0) * self.out - [0.0, 0.0, DROP]

    def __call__(self, p):
        return self.neck + p[..., :1] * self.side + p[..., 1:2] * self.down + p[..., 2:] * self.off


def leatherwork(place):
    """The bag, the inside of its open frill and the cut edge above."""
    p, st = bag()
    p = studio(place(p))
    n = finish.normal_at(p)
    if (n * (p - p.mean(1, keepdims=True))).sum(-1).mean() < 0.0:
        raise ValueError("The purse is inside out")
    grain = leather.wear_field(p, 7.0)
    colour = CALF * (1.0 + 0.09 * grain + 0.06 * leather.wear_field(p, 2.6))[..., None]
    yield finish.surface(p, n, colour, False, st)
    rows = slice(0, 23)
    yield finish.surface(p[rows] - 1.3 * n[rows], -n[rows], 0.8 * colour[rows], True, st[rows])
    for draw, _ in finish.turn(p, n, np.zeros((*p.shape[:2], 2)), CALF, False, 1.3, (0,)):
        yield draw


def thong(place, front):
    """Twice round the neck, over the girdle on both sides, and two loose ends."""
    skin = bag()[0]
    skin = skin[:, skin[len(skin) // 2, :, 2] > 6.0].reshape(-1, 3)
    near = cKDTree(skin[:, :2])

    def on(x, d):
        """Places of the thong on the front of the bag."""
        high = skin[near.query(np.stack((x, d), -1), k=5)[1], 2].max(-1)
        return np.stack((x, d, high + ROUND + 0.2), -1)

    a = np.linspace(0.5 * np.pi, 4.9 * np.pi, 60)
    wide, deep = outline(np.zeros(1))
    middle = 1.5 + 0.55 * deep
    turn = np.stack(
        ((wide + 1.0) * np.cos(a), np.linspace(-2.0, 2.0, len(a)), middle + (0.6 * deep + 1.0) * np.sin(a)), -1
    )
    paths = [studio(place(turn))]
    for side in (-1.0, 1.0):
        # Out of the open frill, over its back and up to the girdle.
        start = np.array([[5.0 * side, 0.0, 0.0], [7.0 * side, -11.0, 9.0], [8.5 * side, -22.0, 4.5]])
        start[0, 2] = middle[0]
        up = np.array([-15.0, -9.0, 0.0, 9.0, 13.6, 12.0, 3.0])
        lift = np.array([3.2, 1.9, 1.7, 1.9, 0.2, -2.9, -3.4])
        paths.append(np.concatenate((studio(place(start)), front.project(AT + 9.0 * side, up, lift)[0].reshape(-1, 3))))
    for side, size in ((-1.0, 47.0), (1.0, 36.0)):
        d = np.linspace(0.0, size, 12)
        loose = on(side * (2.5 + 7.0 * np.sin(1.3 * d / size)) + 1.2 * np.sin(4.0 * d / size), d)
        # It hangs straight over the pleats and does not follow each one.
        loose[:, 2] = np.maximum(loose[:, 2], np.interp(d, d[[0, -1]], loose[[0, -1], 2]))
        paths.append(studio(place(loose)))
    t = np.linspace(0.0, 2.0 * np.pi, 25)
    knot = on(3.6 * np.sin(t) + 1.5 * np.sin(2 * t), 0.5 + 3.0 * np.cos(t))
    knot[:, 2] += 2.4 + 1.3 * np.sin(3 * t)
    paths.append(studio(place(knot)))
    for path in paths:
        yield line(path, ROUND, THONG, False)


def make(folder, front, outside, motion):
    place = Place(front, outside)
    corners = np.array([[x, d, 0.0] for d in (-DROP, HEIGHT) for x in (-WIDE, WIDE)])
    cell = motion.nearest(place(corners))

    def parts():
        for draws in (leatherwork(place), thong(place, front)):
            for layer, v, t in draws:
                v[:, 12:14] *= textile.REPEAT / leather.REPEAT
                marks.purse(v)
                motion.maps.append(motion.hold(v[:, :3] * 1000.0, cell))
                yield layer, v, t

    name = "leather-purse"
    item = write_item(folder, "purse", name, parts())
    motion.write(folder / (name + ".cloth"), item["vertices"], cloth=None, slit=0.0, rides=True)
    leather.swatch(folder / "calfskin.maps")
    return dict(item, fabric="leather", swatch="calfskin")
