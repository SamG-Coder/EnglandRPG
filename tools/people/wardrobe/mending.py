"""Patches that a poor man has sewn over the worn places of his cote.

Each is a piece of other cloth with its edges turned under, laid on the wool
and held by coarse stitches all round. It lies on one piece of the cut and
follows the same nodes as the cloth below it. Lengths are millimetres.
"""

from dataclasses import dataclass

import numpy as np
from mesh import unit
from scipy.interpolate import LinearNDInterpolator

from . import cote, finish, textile
from .fit import studio
from .panels import ramp
from .seams import running
from .sewn import DETAIL, take

STEP = 1.8
THREAD = np.array([0.36, 0.29, 0.19])


@dataclass(frozen=True)
class Patch:
    piece: str  # of the cut
    place: tuple  # on the wearer, on the Village axes
    size: tuple
    turn: float  # degrees
    tint: tuple


#: Where such a cote wears through: both elbows, the lap, a shoulder and the
#: seat. The heights are those of the first resident.
WORN = (
    Patch("right", (-262.0, 95.0, 1135.0), (92.0, 118.0), 8.0, (0.066, 0.045, 0.030)),
    Patch("left", (262.0, 95.0, 1150.0), (84.0, 96.0), -14.0, (0.180, 0.150, 0.108)),
    Patch("front", (-92.0, -200.0, 720.0), (118.0, 142.0), 5.0, (0.150, 0.082, 0.046)),
    Patch("front", (118.0, -190.0, 860.0), (74.0, 82.0), -9.0, (0.052, 0.050, 0.048)),
    Patch("front-left", (118.0, -120.0, 1330.0), (70.0, 58.0), 12.0, (0.118, 0.108, 0.092)),
    Patch("back", (60.0, 200.0, 790.0), (150.0, 128.0), -4.0, (0.074, 0.058, 0.042)),
)


def chart(surface, name, flat):
    """Rows and columns of places on the uncut cloth of one piece."""
    g = surface.flat[name]
    low, high = flat.min((0, 1)) - 14.0, flat.max((0, 1)) + 14.0
    near = ((g > low) & (g < high)).all(-1)
    rows = np.stack(np.nonzero(near), -1).astype(float)
    at = LinearNDInterpolator(g[near], rows)(flat)
    if np.isnan(at).any():
        raise ValueError("A patch lies over the edge of its piece")
    return at


def sew(patch, surface, height, motion, h, seed):
    """One patch with its stitches, bound like the wool below it."""
    name = patch.piece
    place = np.array(patch.place) + [0.0, 0.0, h * np.interp(patch.place[2], [541.0, 1500.0], [0.2, 1.0])]
    away = np.linalg.norm(surface.point[name] - place, axis=-1)
    middle = surface.flat[name][np.unravel_index(np.argmin(away), away.shape)]
    rng = np.random.default_rng(seed)
    wide, high = patch.size
    u = np.linspace(-1.0, 1.0, round(wide / STEP) + 1)
    v = np.linspace(-1.0, 1.0, round(high / STEP) + 1)
    # Nobody cut it square. Each side bows a little and leans.
    bow = rng.uniform(-0.05, 0.05, 4)
    lean = rng.uniform(-0.07, 0.07, 4)
    x, y = np.meshgrid(u, v)
    across = 0.5 * wide * x * (1.0 + bow[0] * (1 - y * y) + lean[0] * y + lean[1] * x * y)
    along = 0.5 * high * y * (1.0 + bow[1] * (1 - x * x) + lean[2] * x + lean[3] * x * y)
    a = np.radians(patch.turn)
    flat = np.stack((across * np.cos(a) - along * np.sin(a), across * np.sin(a) + along * np.cos(a)), -1)
    try:
        at = chart(surface, name, middle + flat)
    except ValueError:
        return
    edge = np.minimum((1.0 - np.abs(x)) * 0.5 * wide, (1.0 - np.abs(y)) * 0.5 * high)
    pull = 0.45 * np.sin(1.25 * (across + along)) * np.exp(-(((edge - 4.0) / 3.0) ** 2))
    lift = -0.5 + 2.4 * ramp(edge, 0.0, 1.7) + 0.35 * ramp(edge, 9.0, 7.0) + pull
    n = unit(take(surface.normal[name], at))
    p = take(surface.point[name], at) + (take(height[name], at) + lift)[..., None] * n
    m = finish.normal_at(p, loop=False)
    m = m if (m * n).sum(-1).mean() > 0.0 else -m
    q, k = studio(p), studio(m)
    flip = np.dot(np.cross(q[9, 10] - q[9, 9], q[10, 9] - q[9, 9]), k[9, 9]) < 0.0
    grain = textile.grain(np.stack((across, along), -1) + 40.0 * seed, 1.0)
    colour = cote.dye(q, k, grain, np.broadcast_to(patch.tint, p.shape))

    def bound(draw, places):
        motion.attach(name, places.reshape(-1, 2) / DETAIL)
        return draw

    yield bound(finish.surface(q, k, colour, flip, grain), at)
    i, j = (int(round(3.4 / STEP)) for _ in range(2))
    for run in ((i, slice(j, -j)), (-1 - i, slice(j, -j)), (slice(i, -i), j), (slice(i, -i), -1 - j)):
        yield bound(*running(q[run], k[run], THREAD, 6.4, 0.42, 100 * seed, chart=at[run]))
