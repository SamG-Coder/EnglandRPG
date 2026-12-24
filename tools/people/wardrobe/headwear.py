"""What people wear on their heads: a coif, a felt hat and a straw hat.

A coif is a close cap of linen that covers hair and ears and is tied below the
chin. A hat sits on the skull above the ears. Each follows the head alone, as a
helmet does. Lengths are millimetres on the Village axes, heights are those of
the first resident and move with the stature. What is known about them stands
in docs/history/ranks.md.
"""

import numpy as np
from mesh import unit, write_item
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter, map_coordinates, maximum_filter
from scipy.spatial import cKDTree

from . import finish, shirt, textile
from . import wear as marks
from .cord import line
from .cote import dye
from .coverage import strands
from .fit import studio
from .panels import ramp
from .seams import running

MIDDLE = np.array([0.0, -10.0, 1625.0])
#: Turned from the middle of the brow round to the nape, and how far down from
#: the crown the edge of the coif lies there, in degrees.
EDGE = (
    (0.0, 30.0, 52.0, 66.0, 79.0, 108.0, 145.0, 180.0),
    (62.0, 66.0, 79.0, 104.0, 134.0, 141.0, 139.0, 136.0),
)
SNUG = 5.0  # linen over the skin, with flat hair between
BAND = 1660.0  # the lower edge of a crown, above the ears
FELT, STRAW = np.array([0.030, 0.021, 0.015]), np.array([0.560, 0.390, 0.150])
STALK = 5.0  # plaited straw is so much coarser than linen
TAPE = 1.7


class Shell:
    """How far the head reaches in each direction, ears and all."""

    ROWS, COLUMNS = 72, 144

    def __init__(self, skin, middle):
        self.middle = middle
        polar, turn, r = self.see(skin)
        far = np.zeros((self.ROWS + 1, self.COLUMNS))
        at = np.rint(polar / np.pi * self.ROWS).astype(int), np.rint(turn / (2 * np.pi) * self.COLUMNS).astype(int) % self.COLUMNS
        np.maximum.at(far, at, r)
        for _ in range(12):
            far = np.where(far > 0, far, maximum_filter(far, 3, mode=("nearest", "wrap")))
        self.far = gaussian_filter(maximum_filter(far, 3, mode=("nearest", "wrap")), 1.1, mode=("nearest", "wrap"))

    def see(self, points):
        """Angle from the crown, angle round from the brow to his left, and
        distance of points."""
        d = points - self.middle
        r = np.linalg.norm(d, axis=-1)
        polar = np.arccos(np.clip(d[..., 2] / np.maximum(r, 1e-9), -1.0, 1.0))
        return polar, np.arctan2(d[..., 0], -d[..., 1]), r

    def reach(self, polar, turn):
        polar, turn = np.broadcast_arrays(polar, turn)
        at = polar / np.pi * self.ROWS, (turn / (2 * np.pi) * self.COLUMNS) % self.COLUMNS
        return map_coordinates(np.pad(self.far, ((0, 0), (0, 1)), mode="wrap"), at, order=1, mode="nearest")


def way(polar, turn):
    polar, turn = np.broadcast_arrays(polar, turn)
    return np.stack((np.sin(polar) * np.sin(turn), -np.sin(polar) * np.cos(turn), np.cos(polar)), -1)


def head(skin, h):
    """The skin of the head and the shell round it."""
    p, n = skin
    high = p[:, 2] > 1440.0 + h
    p, n = p[high], n[high]
    # Without the shoulders, which lie in the same directions as the neck.
    return p, n, Shell(p[p[:, 2] > 1532.0 + h], MIDDLE + [0.0, 0.0, h])


def outward(p):
    """Directions of a grid that closes at the crown and round the head."""
    n = finish.normal_at(p)
    n[0] = unit(n[1].mean(0))
    return n if (n[len(n) // 2] * (p[len(n) // 2] - p.mean((0, 1)))).sum() > 0 else -n


def hidden(folder, body, name, shell, edge, over, tucked=False):
    """Hair that would stand through a cap or that nobody can see under it.

    `edge` gives how far down the cap reaches at each turn, `over` its distance
    from the middle in every direction. Hair can be tucked in, so that none that
    grows below the cap comes out in front."""
    spans = []
    for first, end, centre, points in strands(folder, body):
        near = np.flatnonzero(centre[:, 2] > shell.middle[2] - 190.0)
        if not len(near):
            continue
        steps = np.linspace(0.0, 1.0, 10)
        at = first[near, None] + 3 * np.rint(steps * ((end - first)[near, None] // 3 - 1)).astype(np.int64)
        q = np.asarray(points[(at - first[0]).ravel()], float).reshape(*at.shape, 3)
        polar, turn, r = shell.see(q)
        below = polar < edge(turn)
        gone = np.zeros(len(first), bool)
        through = (below & (r > over(polar, turn) - 0.8)).any(1)
        gone[near] = through | (below[:, 0] if tucked else below.all(1))
        begins, ends = gone & ~np.r_[False, gone[:-1]], gone & ~np.r_[gone[1:], False]
        if gone.any():
            spans.append(np.column_stack((first[begins], end[ends])))
    with (folder / (name + ".cover")).open("xb") as f:
        np.vstack(spans).astype("<u4").tofile(f)


def soiled(share):
    """A head sweats, and hands take a hat by its edge."""

    def mark(v):
        p = v[:, :3].astype(float) * 1000.0
        cloud, broken = marks.field(p, 31.0, 40), marks.field(p, 11.0, 41)
        v[:, 8:11] *= 1.0 + (0.035 * cloud + 0.025 * broken)[:, None]
        marks._soil(v, share * (1.0 + 0.4 * cloud + 0.3 * broken), marks.CLOTH)

    return mark


def coif(folder, body, skin, h):
    """The cap with its seam over the crown, the hem and the two tapes."""
    p, n, shell = head(skin, h)
    turn = np.linspace(-np.pi, np.pi, 385)
    # More columns where the edge runs down before the ear.
    dense = np.cumsum(1.0 + 2.2 * np.exp(-(((np.abs(np.degrees(turn)) - 66.0) / 15.0) ** 2)))
    turn = np.interp(np.linspace(dense[0], dense[-1], 385), dense, turn)
    low = PchipInterpolator(*map(np.radians, EDGE))
    edge = lambda a: low(np.abs(np.angle(np.exp(1j * np.asarray(a)))))
    share = np.linspace(0.0, 1.0, 97)[:, None]
    polar = share * edge(turn)
    out = way(polar, turn)
    r = shell.reach(polar, turn) + SNUG
    # Gathers where the tape draws it together at the nape, and slack creases.
    behind = ramp(np.abs(np.degrees(turn)), 118.0, 150.0) * ramp(share, 0.62, 1.0)
    r = r + 2.0 * behind * np.cos(46.0 * turn + 1.3 * np.sin(9.0 * turn))
    place = shell.middle + r[..., None] * out
    flat = place.reshape(-1, 3)
    r = r + 0.9 * (marks.field(flat, 24.0, 42) + 0.5 * marks.field(flat, 11.0, 43)).reshape(r.shape) * ramp(share, 0.05, 0.3)
    side = place[..., 0]
    r = r + 0.8 * ramp(np.abs(side), 0.6, 2.0) * ramp(np.abs(side), 8.0, 6.0)
    r = r + 0.7 * ramp((1.0 - share) * edge(turn) * r, 11.0, 9.0)
    p1 = shell.middle + r[..., None] * out
    normal = outward(p1)
    rel = p1 - shell.middle
    chart = np.stack((1.05 * rel[..., 1], 95.0 * np.arctan2(rel[..., 0], rel[..., 2])), -1)
    grain = textile.grain(chart, 1.17)
    tint = np.broadcast_to(1.12 * shirt.DYE, p1.shape)

    def parts():
        q, m = studio(p1), studio(normal)
        a, b, c = q[40, 40], q[41, 40], q[40, 41]
        flip = np.dot(np.cross(c - a, b - a), m[40, 40]) < 0.0
        yield finish.surface(q, m, tint, flip, grain)
        for draw, _ in finish.turn(q, m, np.zeros((*q.shape[:2], 2)), 1.12 * shirt.DYE, flip, 1.4, (-1,), grain=grain):
            yield draw
        yield finish.surface(q[72:] - 1.4 * m[72:], -m[72:], 0.7 * tint[72:], not flip, grain[72:])
        row = len(share) - 1 - 9.0 / (edge(turn) * r[-1]) * (len(share) - 1)
        rows = np.arange(len(share))
        seam = [np.array([np.interp(at, rows, k) for at, k in zip(row, g.T, strict=True)]) for g in (*np.moveaxis(q, -1, 0), *np.moveaxis(m, -1, 0))]
        yield running(np.stack(seam[:3], -1), unit(np.stack(seam[3:], -1)), shirt.DYE, 4.0, 0.3, 61)
        yield from tapes(p1, turn, p, n, h)

    name = "linen-coif"
    item = write_item(folder, "coif", name, marks.marked(bound(parts()), soiled(0.05)))
    table = Shell(p1.reshape(-1, 3), shell.middle)
    hidden(folder, body, name, shell, edge, table.reach, tucked=True)
    textile_linen(folder)
    return dict(item, fabric="linen", swatch="short-linen", covers=body["asset"])


def tapes(cap, turn, skin, normals, h):
    """From both lower corners down below the chin, a flat knot and two ends."""
    # Imported here, because the plaits are only made for women.
    from plaits import over

    tree = cKDTree(skin)
    ends = []
    for side in (-1.0, 1.0):
        k = int(np.argmin(np.abs(np.degrees(turn) - 84.0 * side)))
        path = np.array([cap[-1, k] + [0, 0, 5.0], [52.0 * side, -44.0, 1512.0 + h], [30.0 * side, -72.0, 1492.0 + h], [4.0 * side, -80.0, 1486.0 + h]])
        s = np.linspace(0.0, 3.0, 46)
        path = np.stack([np.interp(s, range(4), c) for c in path.T], -1)
        path = over(path, tree, skin, normals, TAPE + 0.7)
        ends.append(path[-1])
        yield line(studio(path), TAPE, 1.1 * shirt.DYE, False)
    knot = 0.5 * (ends[0] + ends[1]) + [0.0, -1.5, -1.0]
    t = np.linspace(0.0, 2.0 * np.pi, 15)
    yield line(studio(knot + np.stack((4.2 * np.sin(t), -1.5 + 1.6 * np.sin(2 * t), 3.0 * np.cos(t)), -1)), TAPE, 1.1 * shirt.DYE, False)
    for side, long in ((-1.0, 46.0), (1.0, 38.0)):
        d = np.linspace(0.0, 1.0, 10)
        path = knot + np.stack((side * (2.0 + 9.0 * d), 3.0 - 4.0 * np.sin(2.6 * d), -long * d), -1)
        path = over(path, tree, skin, normals, TAPE + 0.6)
        yield line(studio(path), TAPE, 1.1 * shirt.DYE, False)


def bound(parts):
    """The whole piece is stiff and follows the head."""
    for layer, v, t in parts:
        yield (layer, "head"), v, t


def textile_linen(folder):
    if not (folder / "short-linen.maps").exists():
        textile.linen(folder / "short-linen.maps")


#: Height of the crown, width of the brim, how far that is turned up in front
#: and behind, how far it hangs and how wavy it is.
SHAPES = {"felt": (92.0, 31.0, 33.0, 46.0, 3.0, 0.9), "straw": (84.0, 98.0, 0.0, 0.0, 12.0, 3.0)}


def hat(folder, body, skin, h, kind, swatch):
    """A round crown and a brim, one piece of felt or one long plait of straw
    sewn in rounds."""
    _, _, shell = head(skin, h)
    high, wide, before, behind, droop, wavy = SHAPES[kind]
    turn = np.linspace(-np.pi, np.pi, 289)
    ahead = 0.5 + 0.5 * np.cos(turn)
    band = BAND + h + 9.0 * ahead - shell.middle[2]
    ring = np.full(len(turn), 95.0)
    for _ in range(20):
        ring = 0.5 * ring + 0.5 * np.sin(np.arctan2(ring, band)) * shell.reach(np.arctan2(ring, band), turn)
    ring = ring + 7.0
    angle = np.linspace(0.5 * np.pi, 0.0, 54)[:, None]
    crown = ring * np.cos(angle) ** 0.62
    up = band + high * np.sin(angle) ** 0.86
    out = np.linspace(0.0, 1.0, 26)[1:, None]
    # Felt turns up in a round, straw goes straight out.
    brim = ring + wide * (np.sin(0.5 * np.pi * out) if kind == "felt" else out)
    rise = before + (behind - before) * (1.0 - ahead)
    level = band - droop * out + rise * out**1.7
    level = level + wavy * out * (np.sin(3.0 * turn + 0.7) + 0.6 * np.sin(5.0 * turn))
    r, z = np.concatenate((crown, brim)), np.concatenate((up, level))
    p = np.stack((r * np.sin(turn), -r * np.cos(turn), z), -1)
    polar, a, far = shell.see(p + shell.middle)
    # A flat skull carries the crown, and hair lies between.
    least = shell.reach(polar, a) + 6.0
    p = p * np.where((polar < np.arctan2(ring, band)) & (far < least), least / np.maximum(far, 1e-6), 1.0)[..., None]
    p[:, -1] = p[:, 0]
    p = p + shell.middle
    run = np.cumsum(np.r_[np.zeros((1, len(turn))), np.linalg.norm(np.diff(p, axis=0), axis=-1)], axis=0)
    n = outward(p)
    lump = marks.field(p.reshape(-1, 3), 28.0, 45).reshape(r.shape)
    round_ = np.broadcast_to(turn, run.shape)
    if kind == "straw":
        # Each round of the plait lies a little over the one before it.
        step = (run / 11.0 + 0.5 * turn / np.pi) % 1.0
        lift = 1.5 * step ** 0.6 - 0.5 + 0.5 * lump
        tint = STRAW * (0.80 + 0.30 * step + 0.10 * lump)[..., None]
        flat = np.stack((90.0 * round_, run), -1) / STALK
    else:
        lift = 1.6 * lump * ramp(run, 0.0, 20.0)
        flat = np.stack((90.0 * round_, run), -1)
        tint = dye(studio(p), studio(n), flat, np.broadcast_to(FELT, p.shape))
    p = p + lift[..., None] * n
    p[:, -1] = p[:, 0]
    n = outward(p)
    grain = textile.grain(flat, 1.0)

    def parts():
        q, m = studio(p), studio(n)
        flip = np.dot(np.cross(q[30, 41] - q[30, 40], q[31, 40] - q[30, 40]), m[30, 40]) < 0.0
        yield finish.surface(q, m, tint, flip, grain)
        dark = FELT if kind == "felt" else 0.8 * STRAW
        for draw, _ in finish.turn(q, m, np.zeros((*q.shape[:2], 2)), dark, flip, 3.0, (-1,), grain=grain):
            yield draw
        under = slice(40, None)
        yield finish.surface(q[under] - 3.0 * m[under], -m[under], 0.85 * tint[under], not flip, grain[under])

    name = f"{kind}-hat"
    item = write_item(folder, "hat", name, marks.marked(bound(parts()), soiled(0.03)))
    inside = p[:54] - 4.0 * n[:54]
    table = Shell(inside.reshape(-1, 3), shell.middle)
    limit = lambda a: np.interp(np.angle(np.exp(1j * np.asarray(a))), turn, np.arctan2(ring, band))
    hidden(folder, body, name, shell, limit, table.reach)
    if kind == "straw":
        textile_linen(folder)
        return dict(item, fabric="linen", swatch="short-linen", covers=body["asset"])
    return dict(item, fabric="wool", swatch=swatch, covers=body["asset"])
