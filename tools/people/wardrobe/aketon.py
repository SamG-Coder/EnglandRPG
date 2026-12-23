"""A quilted linen aketon, the stuffed coat that a man wears under his mail.

Two layers of linen are sewn through in upright channels and filled with old
linen and cotton. The cut lies close, because the mail has to go over it. The
hung surface is the middle of the padding. The quilting stands out from it.
See docs/history/armour.md for what is known and what is ours.
"""

from copy import copy

import numpy as np
from mesh import unit, write_item
from scipy.ndimage import gaussian_filter, minimum_filter
from scipy.spatial import ConvexHull, cKDTree

from . import cord, cut, finish, hang, sewn, shirt, textile
from . import wear as marks
from .fit import studio
from .hang import length, tube
from .motion import Motion, looseness
from .panels import ramp, refine, triangles
from .seams import running
from .sewn import DETAIL, Panel, Surface

NAME = "quilted-aketon"
FLAX = np.array([0.600, 0.492, 0.352])
THREAD = np.array([0.640, 0.545, 0.410])
CORD = np.array([0.300, 0.205, 0.120])
#: Two layers of linen and the stuffing. It hardly folds and keeps no crease.
PADDED = hang.Cloth(2.1, 3.0e-3, 60.0, 11.0, 10.5)
GAP = 8.0  # from the skin to the middle of the padding, over a thin shirt
SEAM, CREST = 1.0, 6.0  # outer face above that middle, at a seam and between two
TRUNK, ARM = 20, 14  # channels across one panel and round one sleeve
EDGE = 5.0  # thickness of a bound edge
COLLAR = 30.0  # low, because a helmet and its mail come down over it
THROAT = 20.0  # lower still in front, where his jaw and his beard come down
DEEP = 18.0  # how much lower than those of a shirt its armholes are
STEPS = 4  # of the collar between two nodes of the neck
BELT = 13.0  # half the width that the girdle grips


class Plain:
    """The short skirt of a stiff coat is not laid in folds."""

    def fit(self, layout, depth, place, flat):
        pass

    def search(self, drape):
        pass

    def project(self, drape):
        pass


def girth(man, height):
    """Taut line round the dressed body below the arms."""
    k = int(np.clip(round((height - 480.0) / 6.0), 0, len(man.radius) - 1))
    a = np.arange(man.radius.shape[1]) / man.radius.shape[1] * 2 * np.pi
    p = man.radius[k][:, None] * np.column_stack((np.cos(a), np.sin(a)))
    p = p[ConvexHull(p).vertices]
    return length(p - np.roll(p, 1, 0)).sum()


def level(h):
    """The natural waist, where the girdle goes round."""
    return 1001.0 + 0.674 * h


def pit(h):
    """The padding of the sleeve and of the body both need room in the armpit."""
    return shirt.pit(h) - DEEP


def shape(man):
    """Cut to the man, close at the waist, with a short full skirt."""
    h = man.h
    under = pit(h)
    drop = under - level(h) + 6.0
    round_ = 2 * np.pi * GAP
    chest = max(girth(man, under - 12.0 * k) for k in range(5)) + round_ + 62.0
    waist = girth(man, level(h) + 30.0) + round_ + 34.0
    hips = max(girth(man, 900.0 + 0.6 * h + 12.0 * k) for k in range(-4, 5)) + round_
    return cut.Cut(
        chest=chest / 4.0,
        waist=waist / 4.0,
        hem=(hips + 190.0) / 4.0,
        flare=drop - 30.0,
        length=under - 640.0 - 0.5 * h + 6.0,
        arm=616.0 + 0.48 * h,
        bicep=416.0,  # close, so that the mail finds room under the arm
        cuff=214.0,
        neck=82.0,
        scoop=142.0,  # below his chin by more than the collar
        nape=22.0,
        slit=64.0,
        front=392.0 + DEEP,
        back=397.0 + DEEP,
    )


def fit(man, between=0.0):
    """`between` is the room that something worn over it needs under the arm."""
    wear = hang.Wear(
        cloth=PADDED,
        gap=GAP,
        slit=5.0,
        creases=(40, 50),
        sharp=(5.0, 6.0),
        span=(60.0, 180.0),
        crease=(18.0, 22.0),
        seed=14,
        cuff=16.0,
        firm=6.0,
        moves=(
            (0.24, (0.0, 50.0, 0.0, 0.0), 4.0),
            (0.26, (4.0, 30.0, 8.0, 5.0), 3.0),
            (0.28, (1.0, 40.0, -6.0, -4.0), 3.0),
            (0.22, (3.0, 18.0, 3.0, 2.0), 3.0),
            (0.18, (0.0, 0.0, 0.0, 0.0), 3.0),
        ),
        rest=((0.25, 4.0), (0.45, 8.0)),
    )
    fine, drape = hang.hang(shape(man), man, wear, pit(man.h), Plain())
    surface = Surface(fine, drape.grids())
    crowd(surface, between)
    return surface, wear, level(man.h)


def crowd(surface, between=0.0):
    """Padding is pressed flat where two parts of the coat lie together, or
    have only so much between them."""
    some = np.concatenate([surface.layout.grid(n)[::2, ::2].ravel() for n in cut.NAMES])
    p, n = surface.list(surface.point), surface.list(surface.normal)
    pairs = cKDTree(p[some]).query_pairs(2.6 * CREST + between, output_type="ndarray")
    a, b = some[pairs].T
    facing = (n[a] * n[b]).sum(1) < 0.2
    a, b = a[facing], b[facing]
    room = np.full(len(p), np.inf)
    away = np.maximum(length(p[a] - p[b]) - between, 0.0)
    np.minimum.at(room, a, away)
    np.minimum.at(room, b, away)
    for name, here in surface.pieces(room).items():
        share = np.clip((0.5 * minimum_filter(here, 7) - 1.6) / (1.2 * CREST), 0.0, 1.0)
        surface.pressed[name] = np.minimum(share, gaussian_filter(share, 3.0))


def channels(surface, name):
    """Place across the channels, counted in channels, and their width."""
    g = surface.flat[name]
    if name in cut.YOKES:
        half = np.abs(g[0, :, 0]).max()
        return (0.5 * g[..., 0] / half + 0.5) * TRUNK, np.full((len(g), 1), 2.0 * half / TRUNK)
    run = surface.edge[name]["left"]
    count = ARM if name in cut.SLEEVES else TRUNK
    return run / run[:, -1:] * count, run[:, -1:] / count


def relief(surface):
    """Height of the outer face. The stuffing swells between the seams."""
    height = {}
    for k, name in enumerate(cut.NAMES):
        across, width = channels(surface, name)
        side = np.rint(across)
        off = np.abs(across - side) * width
        g, p = surface.flat[name], surface.point[name]
        swell = np.sqrt(np.clip(1.0 - (1.0 - 2.0 * off / width) ** 2, 0.0, 1.0)) ** 0.85
        lump = marks.field(p.reshape(-1, 3), 31.0, 41).reshape(off.shape)
        # The seam draws the linen into short cross folds on both sides.
        beside = np.where(across > side, 0.37, 0.0)
        q = np.stack((7.3 * side + beside, g[..., 1] / 9.0, np.full(off.shape, 11.0 * k)), -1)
        pucker = marks.field(q.reshape(-1, 3), 1.0, 42).reshape(off.shape)
        up = (CREST - SEAM) * swell * (1.0 + 0.12 * lump) + 0.55 * pucker * np.exp(-off / 6.0)
        d = surface.edge[name]
        flat = np.ones(off.shape)
        for piece, edge, _ in sewn.SEAMS:
            if piece == name:
                flat *= ramp(d[edge], 0.5, 10.0)
        if name not in cut.YOKES:
            flat *= ramp(d["bottom"], 3.0, 24.0)
        if name.startswith("front"):
            flat *= ramp(np.abs(g[..., 0]), 1.0, 9.0)
        if name in cut.YOKES:
            flat *= ramp(surface.neck[name], 1.0, 12.0)
        height[name] = SEAM + flat * up
    return surface.even(height)


def outside(surface):
    """The quilted face over the middle of the padding."""
    outer = copy(surface)
    outer.point = dict(surface.point)
    height = relief(surface)
    outer.raise_by({n: k * (0.12 + 0.88 * surface.pressed[n]) for n, k in height.items()})
    return outer


def stack(surface):
    """Both faces of the padding, so that neither passes through the other."""
    outer = outside(surface).point
    whole = {n: np.ones(p.shape[:2], bool) for n, p in outer.items()}
    return (outer,), (whole,)


def rows_of(surface, name, place):
    """Column at which each row crosses one channel seam, and which rows do."""
    across, _ = channels(surface, name)
    cols = np.arange(across.shape[1], dtype=float)
    at = np.array([np.interp(place, row, cols) for row in across])
    inside = (across.min(1) < place - 0.02) & (across.max(1) > place + 0.02)
    return np.column_stack((np.arange(len(at), dtype=float), at))[inside]


def stitching(panel, seed):
    """Running stitches down every channel seam and round the edges."""
    surface, name = panel.surface, panel.name
    count = ARM if name in cut.SLEEVES else TRUNK
    for place in range(1, count):
        if name in cut.YOKES and place == count // 2:
            continue
        chart = rows_of(surface, name, float(place))
        if len(chart) > 6:
            yield from panel.thread(chart, THREAD, 7.6, 0.36, seed + place)
    if name not in cut.YOKES:
        yield from panel.thread(panel.line("bottom", 6.0), THREAD, 5.2, 0.34, seed + 40)
        yield from panel.thread(panel.line("bottom", 15.0), THREAD, 5.2, 0.34, seed + 41)
    for piece, side, felled in sewn.SEAMS:
        if piece == name and felled:
            yield from panel.thread(panel.line(side, 3.2), THREAD, 5.6, 0.32, seed + 50)


class Neck:
    """The open edge of the coat round the neck, from the left front to the right."""

    def __init__(self, surface):
        top = surface.layout.slit()[1]
        self.runs = []
        for name, back in (
            ("front-left", False),
            ("back-left", True),
            ("back-right", False),
            ("front-right", True),
        ):
            rows = np.arange(top, surface.point[name].shape[0], dtype=float)
            col = 0.0 if sewn.OPENING[name] == "left" else surface.point[name].shape[1] - 1.0
            self.runs.append((name, rows[::-1] if back else rows, col))
        self.surface = surface

    def line(self, field, steps):
        """A value along the whole edge, with so many steps in each quarter."""
        parts = []
        for k, (name, rows, col) in enumerate(self.runs):
            v = field[name][rows.astype(int), int(col)]
            v = refine(v, steps, 0)
            parts.append(v if k == 0 else v[1:])
        return np.concatenate(parts)

    def charts(self, steps):
        """The piece and the place in it of every step along the edge."""
        out = []
        for k, (name, rows, col) in enumerate(self.runs):
            r = refine(rows[:, None], steps, 0)[:, 0]
            r = r if k == 0 else r[1:]
            out.append((name, np.column_stack((r, np.full(len(r), col)))))
        return out


def standing(surface, neck, h):
    """The collar, stiff enough to keep its shape when he turns. Its rows go
    up from the edge of the neck."""
    edge = Neck(surface)
    base = edge.line(surface.point, STEPS)
    run = np.r_[0.0, np.cumsum(length(np.diff(base, axis=0)))]
    centre = np.array([0.0, 28.0])
    out = base[:, :2] - centre
    angle = np.arctan2(out[:, 1], out[:, 0])
    low = 1380.0 + h
    skin = tube(neck, low, 1560.0 + h, sectors=96, centre=tuple(centre))
    grid = np.arange(97) / 96 * 2 * np.pi
    # In front it stands against his throat. The jaw above that reaches out.
    ahead = ramp(-np.sin(grid[:-1]), 0.1, 0.6)
    skin += ahead * (np.minimum.accumulate(skin, axis=0) - skin)
    ring = np.column_stack((skin, skin[:, :1]))
    at = np.mod(angle, 2 * np.pi)

    def clear(z):
        """Distance of the neck from the line through its middle."""
        k = np.clip((z - low) / 6.0, 0.0, len(ring) - 1.001)
        i, t = k.astype(int), k % 1.0
        rows = np.arange(len(z))
        near = np.stack([np.interp(at, grid, row) for row in ring])
        return near[i, rows] * (1 - t) + near[i + 1, rows] * t

    tall = COLLAR - THROAT * (0.5 - 0.5 * np.sin(angle)) ** 2
    t = np.linspace(0.0, 1.0, 25)
    radius = length(out)
    way = out / radius[:, None]
    z = base[:, 2] + t[:, None] * tall
    lean = np.stack([clear(k) for k in z]) + GAP + 3.0
    most = radius - (radius - lean[-1]) * (1.0 - (1.0 - t[:, None]) ** 1.7)
    r = np.maximum(most, lean)
    r[0] = radius
    middle = np.dstack((centre + r[..., None] * way, z))
    # Channels run upwards here too.
    count = round(run[-1] / 21.0)
    share = run / run[-1] * count
    off = np.abs(share - np.rint(share)) * run[-1] / count
    swell = np.sqrt(np.clip(1.0 - (1.0 - 2.0 * off * count / run[-1]) ** 2, 0.0, 1.0)) ** 0.85
    ends = ramp(np.minimum(run, run[-1] - run), 1.0, 9.0)
    swell = swell * ends * ramp(t, 0.0, 0.2)[:, None] * ramp(t, 1.0, 0.86)[:, None]
    normal = finish.normal_at(middle, loop=False)
    normal *= np.sign((normal[..., :2] * way).sum(-1, keepdims=True).mean())
    outer = middle + normal * (SEAM + 3.4 * swell)[..., None]
    return edge, run, way, middle, normal, outer, share, off, count


def collar(surface, neck, h):
    """The mesh of the collar with its stitching."""
    edge, run, way, middle, normal, outer, share, off, count = standing(surface, neck, h)
    n = len(run)
    # Over the top edge and a finger down the inside.
    turn = np.linspace(0.0, np.pi, 9)[1:, None, None]
    top, lip = outer[-1], 0.5 * (SEAM + 4.0)
    up = unit(middle[-1] - middle[-2])
    roll = top + lip * (np.sin(turn) * up - (1.0 - np.cos(turn)) * normal[-1])
    inner = middle[-2:9:-1] - 4.0 * normal[-2:9:-1]
    face = np.concatenate((outer, roll, inner))
    down = np.r_[0.0, np.cumsum(np.median(length(np.diff(face, axis=0)), axis=1))]
    flat = np.stack(np.broadcast_arrays(run, down[:, None]), -1)
    shade = np.ones(face.shape[:2])
    shade[len(outer) + 4 :] = 0.7
    shade[: len(outer)] -= 0.10 * np.exp(-off / 2.0)
    n_face = finish.normal_at(face, loop=False)
    flip = (n_face[: len(outer), :, :2] * way).sum(-1).mean() < 0
    n_face = -n_face if flip else n_face
    grain = textile.grain(flat, textile.LINEN)
    layer, v, tri = textile.cloth(
        studio(face).reshape(-1, 3),
        studio(n_face).reshape(-1, 3),
        (FLAX * shade[..., None]).reshape(-1, 3),
        triangles(np.arange(face.shape[0] * n).reshape(face.shape[:2]), flip),
        grain.reshape(-1, 2),
    )
    charts = edge.charts(STEPS)
    column = np.concatenate([np.full(len(c), k) for k, (_, c) in enumerate(charts)])
    place = np.concatenate([c for _, c in charts])
    yield from split((layer, v, tri), np.tile(np.arange(n), len(face)), column, place, charts)
    # Thread down the channels and along the top.
    lines = [np.argmin(np.abs(share - k)) for k in range(1, count)]
    for k in lines:
        yield from strand(outer[1:-1, k], normal[1:-1, k], np.full(len(outer) - 2, k), column, place, charts, 60 + k)
    for row, tone in ((2, 90), (-3, 91)):
        yield from strand(outer[row], normal[row], np.arange(n), column, place, charts, tone)


def split(draw, owner, column, place, charts):
    """Give each vertex the coat it stands on. `owner` is its step on the edge."""
    layer, v, tri = draw
    side = column[owner]
    # A face across two pieces goes with the first of them.
    part = side[tri].min(1)
    for k, (name, _) in enumerate(charts):
        faces = tri[part == k]
        if not len(faces):
            continue
        used, faces = np.unique(faces, return_inverse=True)
        at = place[np.where(side[used] == k, owner[used], np.flatnonzero(column == k)[-1])]
        yield name, at, (layer, v[used], faces.reshape(-1, 3))


def strand(points, normals, owner, column, place, charts, seed):
    chart = np.column_stack((owner, np.zeros(len(owner)))).astype(float)
    draw, at = running(studio(points), studio(normals), THREAD, 5.4, 0.33, seed, chart=chart)
    yield from split(draw, np.rint(at[:, 0]).astype(int), column, place, charts)


def front(surface):
    """Finds a place near the middle of the front by its flat distance from
    there: the piece, row and column, the point and its direction."""
    panel = {n: Panel(surface, None, n) for n in ("front", "front-left", "front-right")}

    def spot(x, y):
        name = "front" if y < 0 else ("front-left" if x >= 0 else "front-right")
        g = surface.flat[name]
        middle = g[:, 0 if name == "front-left" else -1 if name == "front-right" else g.shape[1] // 2, 1]
        row = float(np.interp(y, middle, np.arange(len(g))))
        k = int(np.clip(round(row), 0, len(g) - 1))
        chart = np.array([[row, float(np.interp(x, g[k, :, 0], np.arange(g.shape[1])))]])
        p = panel[name].take(surface.point[name], chart)[0]
        n = unit(panel[name].take(surface.normal[name], chart))[0]
        return name, chart[0], p, n

    return spot


def facing(surface):
    """A strip of linen behind the slit. It is sewn to his left side and lies
    loose behind the right one."""
    spot = front(surface)
    low, top = surface.layout.slit()
    height = surface.flat["front-left"][low - 3 : top + 1, 0, 1]
    across = np.array([-15.0, -9.0, -3.0, 3.0, 9.0])
    place = [[spot(x, y) for x in across] for y in height]
    points, normals = (np.array([[p[k] for p in row] for row in place]) for k in (2, 3))
    left = np.array([[spot(max(x, 0.0), y)[1] for x in across] for y in height])
    points = points - (EDGE + 1.0) * normals
    count = points.size // 3
    yield (
        "front-left",
        left.reshape(-1, 2),
        textile.cloth(
            studio(points).reshape(-1, 3),
            studio(normals).reshape(-1, 3),
            np.full((count, 3), 0.8) * FLAX,
            triangles(np.arange(count).reshape(points.shape[:2]), False),
            textile.grain(np.stack(np.meshgrid(across, height), -1), textile.LINEN).reshape(-1, 2),
        ),
    )


def lacing(surface, low):
    """One cord, laced in a spiral through sewn eyelets down the breast."""
    spot = front(surface)
    step = 25.0
    top = surface.flat["front-left"][surface.layout.slit()[1], 0, 1] - 9.0
    for k, y in enumerate(np.arange(top, low, -step)):
        name, chart, p, n = spot(0.0, y)
        ends = [spot(x, y + d) for x, d in ((-12.0, -4.5), (12.0, 4.5))]
        line = [ends[0][2] - 1.4 * ends[0][3], ends[0][2] + 1.5 * ends[0][3]]
        line += [p + 2.6 * n, ends[1][2] + 1.5 * ends[1][3], ends[1][2] - 1.4 * ends[1][3]]
        yield name, chart, cord.line(studio(np.array(line)), 1.15, CORD * (1.0 + 0.05 * np.sin(2.3 * k)))
        for _, _, q, m in ends:
            side = unit(np.cross(m, [0.0, 0.0, 1.0]))
            rise = np.cross(side, m)
            a = np.linspace(0.0, 2 * np.pi, 13)[:, None]
            ring = q + 0.35 * m + 2.5 * (np.cos(a) * side + np.sin(a) * rise)
            yield name, chart, cord.line(studio(ring), 0.62, THREAD * 0.9, False)


def soiled(v, delta, arm):
    """Sweat inside, oil and iron from the mail outside. Never washed."""
    marks.shirt(v, delta, arm)
    p = v[:, :3].astype(float) * 1000.0
    z = p[:, 2] * 1500.0 / (1500.0 + delta)
    cloud, broken, fine = marks.field(p, 85.0, 23), marks.field(p, 19.0, 24), marks.field(p, 5.5, 25)
    under = np.where(arm > 0.5, ramp(z, 1010.0, 1070.0), ramp(z, 690.0, 730.0))
    # The mail hangs from the shoulders and the girdle grips it. There it rubs.
    press = 0.45 + 0.55 * ramp(z, 1290.0, 1420.0)
    press += 0.35 * (1.0 - arm) * np.exp(-(((z - 1001.0) / 34.0) ** 2))
    grey = under * press * np.clip(1.0 + 0.22 * cloud + 0.12 * broken + 0.14 * fine, 0.2, 1.8)
    v[:, 8:11] *= np.exp(-0.30 * grey[:, None] * np.array([0.90, 1.0, 1.10]))
    # Rust comes off at single links.
    rust = under * press * ramp(fine + 0.5 * broken + 0.4 * cloud, 1.2, 3.2)
    v[:, 8:11] *= np.exp(-0.34 * rust[:, None] * np.array([0.25, 1.0, 1.75]))


def make(folder, man, neck, between=0.0):
    """The fitted coat, its outer face with the collar, the middle of the
    padding under that and the motion that the mail rides on."""
    surface, wear, waist = fit(man, between)
    surface.ease(stack)
    outer = outside(surface)
    _, _, _, _, way, face, *_ = standing(surface, neck, man.h)
    outer.collar = face.reshape(-1, 3), way.reshape(-1, 3)
    sag = looseness(surface, man, waist=waist, share=0.62)
    motion = Motion(surface, man, sag, wear.gap + 1.0)

    def piece(name):
        panel = Panel(outer, motion, name)
        across, width = channels(surface, name)
        off = np.abs(across - np.rint(across)) * width
        shade = panel.take(1.0 - 0.13 * np.exp(-off / 1.8))
        grain = textile.grain(panel.flat, textile.LINEN)
        yield from panel.face(FLAX * shade[..., None], grain)
        if name in cut.YOKES:
            span = slice(sewn.opened(name, outer.layout), None)
            yield from panel.hem(FLAX, grain, EDGE, side=sewn.OPENING[name], span=span, depth=14.0)
        else:
            yield from panel.hem(FLAX, grain, EDGE, depth=70.0)
        yield from stitching(panel, 100 * cut.NAMES.index(name))

    def attached(parts):
        for name, chart, draw in parts:
            count = len(draw[1])
            motion.attach(name, np.broadcast_to(chart, (count, 2)) / DETAIL)
            yield draw

    def whole():
        for name in cut.NAMES:
            arm = float(name in cut.SLEEVES)
            yield from marks.marked(piece(name), soiled, man.h, arm)
        yield from marks.marked(attached(collar(surface, neck, man.h)), soiled, man.h, 0.0)
        yield from marks.marked(attached(facing(outer)), soiled, man.h, 0.0)
        low = waist - pit(man.h) + 34.0
        yield from marks.marked(attached(lacing(outer, low)), soiled, man.h, 0.0)

    item = write_item(folder, "aketon", NAME, whole())
    sims = copy(motion)
    motion.write(folder / (NAME + ".cloth"), item["vertices"], cloth=wear.cloth, slit=wear.slit)
    sims.maps = []
    return dict(item, fabric="linen", swatch="short-linen"), outer, surface, sims
