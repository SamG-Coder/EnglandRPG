"""The belt of a nobleman, low on his hips, with gilt plaques and a dagger, in
millimetres.

It lies on the skirt of the cotehardie and moves with that. Every plaque keeps
its shape and follows the place where it is riveted on. The dagger hangs before
his right thigh. Belts like this are on many figures of the time. This one is
ours, see docs/history/ranks.md.
"""

import numpy as np
from mesh import unit, write_item

from . import finish, fit, gilt, leather, textile
from . import wear as marks
from .fit import studio

NAME = "plaque-belt"
COLUMNS = 288
ROWS = 6
WIDTH = 31.0
THICK = 2.6
LEVEL = 872.0  # height of its middle at the sides
FALL = 17.0  # lower in front
PITCH = 34.0  # between two plaques
HIDE = np.array([0.052, 0.012, 0.011])
BLUE = np.array([0.012, 0.045, 0.210])
RED = np.array([0.300, 0.010, 0.014])
WOOD = np.array([0.040, 0.022, 0.014])
GLASS = 0.075  # reflection of enamel
AT = -112.0  # the dagger, along the belt from the clasp to his left


class Ring:
    """The bent strap, as a function of the way along it and across it."""

    def __init__(self, cloud, h):
        a = np.linspace(-1.5 * np.pi, 0.5 * np.pi, COLUMNS + 1)
        level = LEVEL + 0.6 * h - FALL * np.clip(-np.sin(a), 0.0, 1.0) ** 1.5 + 3.0 * np.cos(a)
        way = np.column_stack((np.cos(a), np.sin(a)))
        levels = np.arange(level.min() - 27.0, level.max() + 28.0, 3.0)
        radii = fit.support(cloud, levels, np.zeros((len(levels), 2)), way[:-1], np.full(len(levels), 1.2), halfwidth=5.0)
        radii = fit.soften(fit.soften(radii, 3, axis=1, loop=True), 3)
        radii = np.concatenate((radii, radii[:, :1]), 1)
        rows = np.linspace(-0.5, 0.5, ROWS + 1)[:, None] * WIDTH
        height = level + rows
        radius = fit.interpolate(radii[..., None], levels, height)[..., 0]
        self.inner = np.dstack((radius[..., None] * way, height))
        self.out = finish.normal_at(self.inner)
        self.out *= np.sign((self.out[..., :2] * way).sum(-1).mean())
        self.grid = self.inner + THICK * self.out
        run = fit.arc_distance(self.grid[ROWS // 2], 0)
        # He wears the clasp in front, where the angle is a quarter back.
        self.long = run[-1]
        self.run = run - np.interp(-0.5 * np.pi, a, run)

    def place(self, along, up, lift=0.0):
        """A point over the strap, with the directions to his left, upwards and
        away from him."""
        along = (along - self.run[0]) % self.long + self.run[0]
        col = float(np.interp(along, self.run, np.arange(COLUMNS + 1)))
        row = float(np.clip((0.5 + up / WIDTH) * ROWS, 0.0, ROWS))
        i, j = min(int(row), ROWS - 1), min(int(col), COLUMNS - 1)
        u, v = col - j, row - i

        def sample(f):
            return (f[i, j] * (1 - u) + f[i, j + 1] * u) * (1 - v) + (f[i + 1, j] * (1 - u) + f[i + 1, j + 1] * u) * v

        out = unit(sample(self.out))
        axes = gilt.frame(out, [0.0, 0.0, 1.0])
        return sample(self.grid) + lift * out, axes


def strap(ring):
    """The leather with its two edges."""
    p, n = studio(ring.grid), studio(ring.out)
    flat = np.stack(np.broadcast_arrays(ring.run, np.linspace(0.0, WIDTH, ROWS + 1)[:, None]), -1)
    flip = bool((finish.normal_at(p) * n).sum() < 0)
    shade = 1.0 + 0.12 * leather.wear_field(p, 8.0)
    yield finish.surface(p, n, HIDE * shade[..., None], flip, flat)
    for draw, _ in finish.turn(p, n, np.zeros((*p.shape[:2], 2)), HIDE, flip, THICK, grain=flat):
        yield draw


def boss(at, axes, radius, colour, rough=0.16):
    """A low drop of enamel in its setting."""
    t = np.linspace(0.0, 0.5 * np.pi, 7)
    dome = np.column_stack((radius * np.cos(t), 0.42 * radius * np.sin(t)))
    dome[-1, 0] = 0.02
    layer, v, faces = gilt.turned(dome, axes, at, sides=24, colour=colour, rough=rough)
    v[:, 7] = GLASS
    rim = np.array([[radius + 1.5, 0.0], [radius + 1.3, 0.9], [radius + 0.5, 1.15], [radius - 0.2, 0.5]])
    return gilt.joined([(layer, v, faces), gilt.turned(rim, axes, at, sides=24)])


def plaque(at, axes, colour):
    """A square of gilt silver with a flower of enamel and a bead in each corner."""
    half = 12.4
    corners = [(half, -half), (half, half), (-half, half), (-half, -half)]
    parts = [gilt.block(corners, axes, at, 2.4)]
    frame = [(half - 2.2, -half + 2.2), (half - 2.2, half - 2.2), (-half + 2.2, half - 2.2), (-half + 2.2, -half + 2.2)]
    top = at + 2.0 * axes[2]
    parts.append(gilt.block(frame, axes, top, 0.9, bevel=0.5, rough=0.36))
    parts.append(boss(top + 0.9 * axes[2], axes, 5.0, colour))
    for x in (-1.0, 1.0):
        for y in (-1.0, 1.0):
            here = top + 0.8 * axes[2] + 8.0 * (x * axes[0] + y * axes[1])
            parts.append(gilt.button(here, axes, 1.7))
    return gilt.joined(parts)


def clasp(ring):
    """A quatrefoil in front, larger than the plaques, and the tag below it."""
    at, axes = ring.place(0.0, 0.0)
    parts = []
    disc = np.array([[12.4, 0.0], [12.4, 2.6], [11.2, 3.5], [8.6, 3.2], [0.02, 3.0]])
    for angle in np.radians([0.0, 90.0, 180.0, 270.0]):
        here = at + 11.0 * (np.cos(angle) * axes[0] + np.sin(angle) * axes[1])
        parts.append(gilt.turned(disc, axes, here, sides=28))
        parts.append(boss(here + 3.1 * axes[2] + 1.5 * (np.cos(angle) * axes[0] + np.sin(angle) * axes[1]), axes, 3.6, BLUE))
    parts.append(boss(at + 3.4 * axes[2], axes, 6.6, RED))
    return at, gilt.joined(parts)


def ellipse(profile, axes, at, *, sides=28, square=1.0):
    """A long body along the first two axes. The profile lists the way along
    it, half its width and half its thickness."""
    d, wide, thick = np.asarray(profile, float).T
    a = np.linspace(0.0, 2 * np.pi, sides + 1)
    c, s = np.cos(a), np.sin(a)
    c, s = np.sign(c) * np.abs(c) ** square, np.sign(s) * np.abs(s) ** square
    local = np.stack((wide[:, None] * c, -np.broadcast_to(d[:, None], (len(d), len(a))), thick[:, None] * s), -1)
    away = local * [1.0, 0.0, 1.0]
    away[0, :, 1], away[-1, :, 1] = 1e-3, -1e-3
    return at + local @ axes, away @ axes


def dagger(ring, outside):
    """Hilt, scabbard and its mounts as one stiff thing, and where it hangs."""
    at, axes = ring.place(AT, -0.5 * WIDTH)
    # It leans on the skirt below the belt.
    below = outside[(np.abs((outside - at) @ axes[0]) < 14.0) & (outside[:, 2] < at[2] - 60.0)]
    ahead = np.sign(axes[2, 1])
    below = below[np.sign(below[:, 1]) == ahead]
    far = np.percentile((below - at) @ (axes[2] * [1.0, 1.0, 0.0]), 96.0) if len(below) else 0.0
    down = unit(np.array([0.0, 0.0, -1.0]) + np.clip(far / 110.0, -0.05, 0.5) * axes[2] * [1.0, 1.0, 0.0] - 0.07 * axes[0])
    out = unit(axes[2] - down * (axes[2] @ down))
    axes = np.array([np.cross(out, down) * -1.0, -down, out])
    axes[0] = unit(np.cross(axes[1], axes[2]))
    root = at + 11.5 * out + 6.0 * down
    draws = []

    def metal(profile, **how):
        grid, away = ellipse(profile, axes, root, **how)
        draws.append(gilt.sheet(grid, out=away))

    def plain(profile, colour, rough, spec, **how):
        grid, away = ellipse(profile, axes, root, **how)
        layer, v, t = gilt.sheet(grid, colour, rough, out=away)
        v[:, 7] = spec
        draws.append((layer, v, t))

    plain([(26, 15.0, 5.6), (60, 14.2, 5.4), (120, 11.6, 4.9), (178, 8.4, 4.3)], HIDE * 0.8, 0.55, 0.039)
    metal([(-1, 0.1, 0.1), (-1, 15.2, 6.0), (0, 16.4, 7.0), (25, 16.0, 6.8), (27, 16.6, 7.2), (30, 16.6, 7.2), (31, 14.6, 5.4)])
    metal([(168, 8.8, 4.2), (169, 10.2, 5.6), (173, 10.0, 5.5), (192, 7.6, 4.8), (203, 3.6, 3.4), (207, 0.1, 0.1)])
    # Two bars across the hilt, as on a baselard, with the grip between them.
    metal([(-11, 0.1, 0.1), (-11, 30.0, 4.6), (-9.6, 31.4, 6.0), (-3.4, 31.4, 6.0), (-2, 30.0, 4.6), (-2, 0.1, 0.1)], square=0.55)
    metal([(-109, 0.1, 0.1), (-109, 23.0, 4.6), (-107.6, 24.4, 6.0), (-101.4, 24.4, 6.0), (-100, 23.0, 4.6), (-100, 0.1, 0.1)], square=0.55)
    d = np.linspace(-100.0, -11.0, 23)
    swell = 9.6 + 2.6 * np.sin(np.pi * (d + 100.0) / 89.0) + 0.45 * np.cos(2.2 * (d + 100.0))
    plain(np.column_stack((d, swell, 0.72 * swell)), WOOD, 0.38, 0.042)
    for x in (-9.5, 9.5):
        # A short loop of leather goes up from the locket to the belt.
        z = np.linspace(-26.0, 10.0, 10)
        lift = np.interp(z, [-26.0, -10.0, 10.0], [-10.2, -6.4, 6.9])
        band = np.stack([np.column_stack((np.full(10, x + k), -z, lift)) for k in (-3.2, 3.2)])
        layer, v, t = gilt.sheet(root + band @ axes, HIDE, 0.6, out=axes[2])
        v[:, 7] = 0.039
        draws.append((layer, v, t))
    return gilt.joined(draws), at + 60.0 * down


def make(folder, outer, motion, h):
    """One item of leather and gilt that rides on the coat."""
    skirt = np.concatenate([outer.point[n].reshape(-1, 3) for n in ("front", "back")])
    ring = Ring(skirt, h)

    def loose(draw):
        layer, v, t = draw
        motion.maps.append(motion.seat(v[:, :3] * 1000.0, np.zeros(len(v), bool)))
        return layer, v, t

    def stiff(at, draw):
        cell = motion.seat(at[None], np.zeros(1, bool))
        motion.maps.append(np.broadcast_to(cell, (len(draw[1]), 6)).astype("<u2"))
        return draw

    def parts():
        for layer, v, t in strap(ring):
            v[:, 12:14] *= textile.REPEAT / leather.REPEAT
            v[:, 7] = marks.LEATHER
            yield loose((layer, v, t))
        count = int((ring.long - 58.0) // PITCH)
        for k in range(count):
            along = 0.5 * ring.long + (k - 0.5 * (count - 1)) * PITCH
            at, axes = ring.place(along, 0.0)
            yield stiff(at, plaque(at, axes, BLUE if k % 2 else RED))
        yield stiff(*clasp(ring))
        draw, at = dagger(ring, skirt)
        yield stiff(at, draw)

    item = write_item(folder, "girdle", NAME, parts())
    motion.write(folder / (NAME + ".cloth"), item["vertices"], cloth=None, slit=0.0, rides=True)
    if not (folder / "calfskin.maps").exists():
        leather.swatch(folder / "calfskin.maps")
    # Away from him, for whatever lies over the belt.
    return dict(item, fabric="leather", swatch="calfskin"), (ring.grid[1:-1] + 4.0 * ring.out[1:-1], ring.out[1:-1])
