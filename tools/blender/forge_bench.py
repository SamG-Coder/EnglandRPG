"""A small bench of a smith with a board above it for finished shoes.

    blender.exe tools/blender/forge_bench.py fixtures/life/forge-bench.bin

The origin lies on the ground below the middle of the bench. +X runs along it
and the man who stands before it looks to +Y. Behind the bench a board with six
pegs stands up. The shoes on them are not in this model: they are `iron` at its
last stage, as many as have been made, and the script prints where each hangs.

E: the Saxon smithy at Wharram worked iron that came to it in bars, and most of
the unused nails of the village lay there (S. Wrathmell, A History of Wharram
Percy, 2012, pp. 155, 156 and 161, G. McDonnell, E. Blakelock and S. Rubinson).
C: the bench and the board, which tools lie here, their shapes and the size of
the bars.
"""
from pathlib import Path
import sys

import numpy as np

import hewn
import iron
import objects
import smith_tools
import smithy
from hewn import TAU, ease, lines, mix
from smithy import on_black, rough_lumps, timber, unit

LONG, DEEP, TOP, THICK = 1.16, 0.34, 0.72, 0.042  # the planks, and how high their upper side lies
STAND, BACK = 0.46, 0.196  # x of the two posts behind the planks, and y of their middle
BOARD = (0.1485, 1.085, 1.237, 1.12)  # y of its front, its lower and its upper edge, and its length
PEG, APART, STEEP = 1.193, 0.172, 0.13  # their height at the board, from one to the next, and how they rise
ROUND = 0.0068  # the radius of a peg where a shoe hangs
CLEAR = 0.0016  # between the board, which is not smooth, and a shoe
HANGS = (0.6, -1.6, 2.1, -0.7, 1.3, -2.3)  # degrees that each of the shoes hangs askew
DARK = (0.50, 0.425, 0.34)  # wood that has been near a forge for two years
BOWL, FILE = (0.375, 0.050), (0.150, 0.010)  # where they are on the planks


def on_iron(u, v):
    """The chart of the tongs in the upper half."""
    return on_black(u, v) * [1, 0.5]


def on_plain(u, v):
    """Iron from the bar in the lower half."""
    return on_iron(u, v) + [0, 0.5]


def iron_chart():
    """Two sheets of the same kind. On the first the reins and jaws of the
    tongs are rubbed bright."""
    u = np.linspace(0, smithy.BLACK * 1024, 1024)[None]
    rubbed = np.repeat(np.concatenate([0.45 * ease(0.21, 0.07, u), 0.45 * ease(0.30, 0.44, u)]), 128, axis=0)
    first, second = smithy.black_chart(311, rubbed), smithy.black_chart(321, 0.0, rust=0.9)
    return smithy.plainer(smithy.merged(1024, 512, (0, 0, first), (256, 0, second)), (10, 14, 30), 40)


def wood_chart():
    """That of all hewn things, without the iron in it, which this has its own of."""
    planes = hewn.atlas(470)
    for plane in planes:
        plane[800:-16, 224:] = plane[800, 224]
    return smithy.plainer(planes, (12, 15, 40))


def planks():
    """Two of them, split and smoothed with an axe. Hot iron has left its marks."""
    rng = np.random.default_rng(41)
    marks = rng.uniform((-0.5, -0.15, 0, 0.02), (0.5, 0.12, np.pi, 0.07), (17, 4))
    out = []
    for k, (low, high) in enumerate(((-0.5 * DEEP, -0.004), (0.002, 0.5 * DEEP))):
        end = 0.5 * LONG
        x = lines((-end, 0.004 - end, 0.004), (0.004 - end, end - 0.004, 0.0125), (end - 0.004, end, 0.004))
        y = np.concatenate([[low, low + 0.004], np.linspace(low, high, 13)[1:-1], [high - 0.004, high]])
        stock = hewn.Stock(x, y, TOP - THICK + THICK * np.array([0, 0.08, 0.5, 0.92, 1]))
        p, first = stock.points, stock.lattice.copy()
        # The front edge follows the tree, and the ends are not cut square.
        front = ease(high, low, first[:, 1]) * (k == 0)
        p[:, 1] += front * (0.007 * np.sin(5.1 * first[:, 0] + 0.7) + 0.003 * np.sin(17 * first[:, 0]))
        askew = 0.012 * np.sin(9 * first[:, 1] + k) - 0.006
        p[:, 0] += np.sign(p[:, 0]) * ease(0.5, 0.58, np.abs(p[:, 0])) * askew
        p[:, 2] += 0.0022 * rough_lumps(p * [0.45, 1.3, 0], 0.06, 3 + k)
        p[:, 2] += 0.0010 * rough_lumps(p * [0.5, 1, 0], 0.022, 5)
        stock.grown = p - [0, 0.5 * (low + high), TOP - 0.5 * THICK]
        stock.wear(3, 0.9)
        n, m = rough_lumps(p * [0.5, 1, 1], 0.11, 7), rough_lumps(p * [0.4, 1, 1], 0.035, 8)
        tone = np.array(DARK) * (1 + 0.16 * n + 0.10 * m)[:, None]
        # Hands and iron keep the front edge pale. Farther back black dust stays.
        tone = mix(tone, np.array([0.22, 0.20, 0.18]), 0.55 * ease(-0.08, 0.14, p[:, 1] + 0.06 * n + 0.03 * m))
        tone = mix(tone, np.array([0.90, 0.75, 0.56]), 0.55 * ease(-0.10, -0.165, p[:, 1] + 0.02 * n))
        for cx, cy, a, size in marks:
            dx, dy = p[:, 0] - cx, p[:, 1] - cy
            u, v = dx * np.cos(a) + dy * np.sin(a), dy * np.cos(a) - dx * np.sin(a)
            burnt = np.exp(-((u / size) ** 4) - (v / 0.011) ** 2) * (first[:, 2] > TOP - 0.01)
            tone = mix(tone, np.array([0.09, 0.08, 0.075]), 0.85 * burnt)

        def place(q, way, start=0.37 * k):
            if way[1] == "x":
                return hewn.across(q[:, 1], q[:, 2])
            return hewn.along(q[:, 0], (q[:, 1] if way[1] == "z" else q[:, 2] + 0.05), start)

        out.append(stock.shell("Plank", place, 1.0, np.clip(tone, 0.03, 1.95)))
    return out


def frame():
    """Two legs in front, two posts that go on behind, and what holds them."""
    out, low = [], TOP - THICK

    def piece(name, a, b, wide, thick, start, up=(0, 0, 1.0), taper=1.0, tone=(0.86, 0.73, 0.56), wet=False):
        out.append(timber(name, a, b, wide, thick, start, up, taper, tone, wet, most=0.095))

    for k, side in enumerate((-1, 1)):
        x, out_ = side * STAND, 0.020 * side
        piece("Post", (x, BACK, 1.262), (x + 0.6 * out_, BACK + 0.010, -0.07), 0.055, 0.045, 0.11 + 0.4 * k,
              (0, 1.0, 0), 1.10, wet=True)  # fmt: skip
        piece("Leg", (x, -0.105, low + 0.002), (x + out_, -0.165, -0.07), 0.056, 0.052, 0.27 + 0.3 * k,
              (1.0, 0, 0), 0.86, wet=True)  # fmt: skip
        # The bearer lies beside the post and carries the planks.
        x -= side * 0.050
        piece("Bearer", (x, -0.150, low - 0.026), (x, 0.238, low - 0.026), 0.040, 0.052, 0.5 + 0.2 * k)
    y, bottom, top, long = BOARD
    behind, middle = BACK - 0.036, 0.5 * (bottom + top)
    piece("Rail", (-0.545, behind, 0.262), (0.545, behind, 0.262), 0.024, 0.058, 0.83)
    piece("Board", (-0.5 * long, y + 0.012, middle), (0.5 * long, y + 0.012, middle), 0.024, top - bottom, 0.62,
          tone=(0.72, 0.60, 0.46))  # fmt: skip
    return out


def pegs():
    """Whittled from ash. The iron has rubbed them smooth."""
    out = []
    t = np.array([-0.020, 0.0, 0.010, 0.020, 0.032, 0.044, 0.054, 0.0595, 0.062])
    r = np.array([1.05, 1.04, 1.0, 0.99, 1.0, 1.02, 0.98, 0.86, 0.55]) * ROUND
    around = 14
    q = np.arange(around) * TAU / around
    for k in range(6):
        x = (k - 2.5) * APART
        cut = 1 + 0.030 * objects.noise(51 + k, len(t), around, (2.2, 3.0))
        a, b = r[:, None] * np.cos(q) * cut, r[:, None] * np.sin(q) * cut
        ring = np.stack([x + a, np.broadcast_to(BOARD[0] - t[:, None], a.shape), PEG + STEEP * t[:, None] + b], axis=-1)
        uv = hewn.along(*np.meshgrid(t, np.linspace(0, TAU, around + 1) * ROUND, indexing="ij"), 0.1 + 0.2 * k)
        out.append(objects.shell("Peg", ring, uv, 0.75, np.array([0.86, 0.64, 0.44])))
    return out


def bowl():
    """Turned from alder. Hands and nails have made it black, most of all inside."""
    line = np.array([(0.004, 0.0), (0.038, 0.0), (0.044, 0.004), (0.058, 0.014), (0.071, 0.030), (0.078, 0.047),
                     (0.0790, 0.0510), (0.0765, 0.0530), (0.0735, 0.0510), (0.066, 0.034), (0.053, 0.019),
                     (0.034, 0.0105), (0.004, 0.0090)])  # fmt: skip
    (x, y), high = BOWL, TOP + 0.0012
    k = np.linspace(0, len(line) - 1, 27)
    r, z = (smithy.smooth(k, np.arange(len(line)), line[:, i]) for i in (0, 1))
    around = 44
    q = np.arange(around) * TAU / around
    r = r[:, None] * (1 + 0.012 * np.cos(2 * q + 0.6))  # it has shrunk across the grain
    ring = np.stack([x + r * np.cos(q), y + r * np.sin(q), np.broadcast_to(high + z[:, None], r.shape)], axis=-1)
    loop = np.append(np.arange(around), 0)
    # Finer than the grain of a tree that gives planks.
    a, b = r[:, loop] * np.cos(q[loop]), r[:, loop] * np.sin(q[loop])
    uv = hewn.along(1.8 * a + 0.8 * z[:, None], np.clip(1.15 * b + 0.5 * z[:, None], -0.1, 0.1))
    n = rough_lumps(ring, 0.05, 31)
    tone = mix(np.array([0.60, 0.43, 0.29]), np.array([0.15, 0.13, 0.115]), 0.90 * ease(12.0, 14.5, k)[:, None])
    tone = mix(tone, np.array([0.17, 0.145, 0.125]), 0.55 * ease(-0.35, 0.5, n))
    return objects.shell("Bowl", ring, uv, 0.80, tone)


def forged(name, path, broad, deep, at, side=(1.0, 0, 0), around=16, corner=0.28, seed=0, tint=1.0):
    """A thing of that iron along a path. at is where on its sheet it begins."""
    return smithy.bar(name, path, side, broad, deep, lambda u, v: on_plain(u + at[0], v + at[1]), around, corner,
                      0.02, seed, tint)  # fmt: skip


def nail(rng, at, turn, lean, long):
    """For a shoe: a flat head and a square shank that is drawn out thin."""
    s = np.array([0, 0.0030, 0.0062, 0.012, 0.55 * long, long])
    broad = np.array([0.0072, 0.0086, 0.0050, 0.0042, 0.0034, 0.0008])
    way = np.array([np.cos(turn) * np.cos(lean), np.sin(turn) * np.cos(lean), np.sin(lean)])
    side = unit(np.cross(way, [0.1, 0.2, 1.0]))
    path = np.asarray(at) + s[:, None] * way + (rng.normal(0, 0.9) * s * s)[:, None] * side
    tone = rng.uniform(0.85, 1.25) * np.array([1.05, 0.96, 0.90])
    return forged("Nail", path, broad, 0.62 * broad, (0.31, 0.02), side, 6, 0.4, tint=tone)


def nails():
    """A heap in the bowl, and some that lie beside it."""
    rng = np.random.default_rng(42)
    (x, y), out = BOWL, []
    for k in range(52):
        a, far, high = rng.uniform(0, TAU), 0.045 * np.sqrt(rng.random()), 0.013 + 0.020 * k / 52
        at = [x + far * np.cos(a), y + far * np.sin(a), TOP + high + 0.10 * far]
        long = rng.uniform(0.036, 0.046)
        turn = a + np.pi + rng.normal(0, 0.9)  # they point inwards, so that none goes through the side
        out.append(nail(rng, at, turn, rng.normal(0, 0.16), long))
    for dx, dy, turn in ((-0.115, -0.050, 2.6), (-0.128, -0.020, 0.7), (0.020, -0.118, 1.2), (-0.060, -0.120, 4.0)):
        out.append(nail(rng, [x + dx, y + dy, TOP + 0.0036], turn, -0.02, 0.041))
    return out


def lying(shells, at, turn, high):
    """Lays a tool that was made along Z, with its broad side up, on the bench."""
    d = np.array([np.cos(turn), np.sin(turn), 0.0])
    m = np.column_stack([np.cross([0, 0, 1.0], d), [0, 0, 1.0], d])
    out = []
    for vertices, triangles in shells:
        v = vertices.copy()
        v[:, :3] = v[:, :3] @ m.T + [*at, TOP + high]
        v[:, 4:7] = v[:, 4:7] @ m.T
        out.append((v, triangles))
    return out


def tongs():
    """The second pair, like the first."""
    halves = [smith_tools.half(1), smith_tools.half(-1)]
    rivets = [smith_tools.rivet_head([0, way * 0.0088, smith_tools.RIVET], [0, way, 0]) for way in (1, -1)]
    for vertices, _ in (*halves, *rivets):
        vertices[:, 13] *= 0.5
    return lying([*halves, *rivets], (-0.375, -0.070), 0.10, 0.0145)


def small_tools():
    """Two punches for nail holes, a drift, a chisel for hot iron and a file."""
    z = np.array([0, 0.004, 0.010, 0.022, 0.070, 0.095, 0.120, 0.140, 0.148])
    out = []
    taper = ease(0.060, 0.148, z)
    burr = 1 + np.array([0.06, 0.20, 0.10, 0, 0, 0, 0, 0, 0])  # the hammer has spread the end that it strikes
    # The length over the first, breadth and thickness at both ends, where it lies and its turn.
    kinds = [(1.00, 0.0175, 0.0165, 0.0075, 0.0048, (0.060, -0.118), 0.05),
             (0.88, 0.0160, 0.0160, 0.0090, 0.0060, (0.052, -0.080), -0.12),
             (1.12, 0.0190, 0.0185, 0.0100, 0.0100, (0.068, -0.040), 0.16)]  # fmt: skip
    for k, (long, broad, deep, tip, thin, at, turn) in enumerate(kinds):
        path = np.column_stack([0 * z, 0 * z, long * z])
        broad, deep = (broad + (tip - broad) * taper) * burr, (deep + (thin - deep) * taper) * burr
        out += lying([forged("Punch", path, broad, deep, (0.11 * k, 0.03 * k), seed=k)], at, turn, 0.0095)
    path = np.column_stack([0 * z, 0 * z, 1.10 * z])
    broad = np.interp(z, [0, 0.004, 0.022, 0.075, 0.148], [0.021, 0.0255, 0.021, 0.022, 0.034])
    deep = np.interp(z, [0, 0.004, 0.022, 0.075, 0.148], [0.018, 0.0220, 0.018, 0.016, 0.0022])
    out += lying([forged("Chisel", path, broad, deep, (0.02, 0.06), seed=9)], (0.275, -0.125), 2.95, 0.0105)
    s = np.array([-0.055, -0.030, -0.004, 0.004, 0.012, 0.060, 0.120, 0.180, 0.215, 0.222])
    broad = np.array([0.003, 0.0060, 0.0080, 0.0200, 0.0225, 0.0230, 0.0225, 0.0195, 0.0160, 0.0145])
    deep = np.array([0.003, 0.0045, 0.0052, 0.0060, 0.0064, 0.0066, 0.0064, 0.0056, 0.0046, 0.0042])
    path = np.column_stack([0 * s, 0 * s, s])
    tool = smithy.bar("File", path, [1.0, 0, 0], broad, deep, lambda u, v: on_iron(u, v + 0.01), 16, 0.22, tint=1.5)
    return out + lying([tool], FILE, 0.33, 0.0122)


def handle():
    """Of the file."""
    s = np.array([-0.118, -0.1165, -0.112, -0.100, -0.080, -0.055, -0.030, -0.014, -0.010, -0.0095])
    r = np.array([0.0040, 0.0085, 0.0112, 0.0125, 0.0120, 0.0108, 0.0100, 0.0092, 0.0084, 0.0045])
    q = np.arange(18) * TAU / 18
    cut = 1 + 0.02 * objects.noise(77, len(s), 18, (1.5, 2.5))
    x, y = r[:, None] * np.cos(q) * cut, r[:, None] * np.sin(q) * cut
    ring = np.stack([x, y, np.broadcast_to(s[:, None], cut.shape)], axis=-1)
    uv = hewn.along(*np.meshgrid(s, np.linspace(0, TAU, 19) * 0.011, indexing="ij"), 0.44)
    tone = np.array([0.52, 0.37, 0.25]) * (1 + 0.25 * rough_lumps(ring, 0.03, 32))[..., None]
    return lying([objects.shell("Handle", ring, uv, 0.70, tone)], FILE, 0.33, 0.0126)


def bars():
    """Iron as it comes to the smith, three bars that lean on the end of the bench."""
    out = []
    edge = np.array([0.5 * LONG + 0.004, 0, TOP - 0.004])
    kinds = (-0.075, 0.27, 1.06, 0.03), (-0.030, 0.23, 0.94, -0.02), (0.040, 0.30, 1.12, 0.01)
    for k, (y, foot, long, askew) in enumerate(kinds):
        a = np.array([edge[0] + foot, y + askew, -0.012])
        way = unit(edge + [0, y, 0] - a)
        above = np.array([-way[2], 0, way[0]])
        above *= np.sign(above[2])
        t = np.linspace(0, long, 26)
        path = a + t[:, None] * way + (0.0056 + 0.003 * np.sin(np.pi * t / long))[:, None] * above
        broad, tint = 0.026 - 0.002 * k, np.array([1.05, 0.90, 0.78]) * (0.9 + 0.1 * k)
        out.append(forged("Bar", path, broad, 0.011, (0.17 * k, 0.04 * k), (0, 1.0, 0), 12, 0.24, 60 + k, tint))
    return out


def studs():
    """Heads of the nails that hold the planks and the board."""
    at = [(x, y, TOP + 0.0008) for x in (-STAND + 0.05, STAND - 0.05) for y in (-0.125, -0.045, 0.050, 0.130)]
    front = [(side * STAND, BOARD[0] - 0.0008, z) for side in (-1, 1) for z in (BOARD[1] + 0.035, BOARD[2] - 0.030)]
    out = [[0, 0, 1.0]] * len(at) + [[0, -1.0, 0]] * len(front)
    u, v = on_plain(np.array(0.25), np.array(0.05))
    rusty = np.array([1.0, 0.86, 0.74])
    return smithy.studs(at + front, out, 0.013, lambda k: (u + 0.02 * (k % 5), v, 2.0, 2.0), rusty)


def places():
    """Where the shoes hang: the origin and the turn of `iron` at its last stage
    for each peg. Its calkins look away from the board and its toe up."""
    shoe = iron.piece(iron.STAGES - 1, 1.0)[0][:, :3].astype(float)
    (y, z, _), _ = iron.curve(1.0, np.array([0.0, 0.5, 1.0]))
    heels, toe = np.array([0.5 * (y[0] + y[2]), 0.5 * (z[0] + z[2])]), np.array([y[1], z[1]])
    up = unit(toe - heels)
    beside = np.array([up[1], -up[0]])
    on = (shoe[:, 1:] - heels) @ np.column_stack([beside, up])
    inner = on[(np.abs(on[:, 0]) < 0.004), 1].min()  # the peg bears it there
    rests = heels + up * inner
    out = []
    for k, askew in enumerate(np.radians(HANGS)):
        turn = askew + np.arctan2(up[0], up[1])
        c, s = np.cos(turn), np.sin(turn)
        # Columns: where +X, +Y and +Z of the iron look.
        m = np.column_stack([[0, -1.0, 0], [c, 0, s], [-s, 0, c]])
        top = np.array([(k - 2.5) * APART, BOARD[0] - CLEAR + shoe[:, 0].min(), PEG + ROUND + STEEP * 0.006])
        out.append((top - m @ np.array([0.0, *rests]), m))
    return out


def main():
    wood = [*planks(), *frame(), *pegs(), bowl(), *handle()]
    black = [*tongs(), *small_tools(), *nails(), *bars(), studs()]
    parts = [("wood", wood_chart(), [hewn.packed(*it) for it in wood]),
             ("metal", iron_chart(), [hewn.packed(*it) for it in black])]  # fmt: skip
    objects.write(Path(sys.argv[-1]), parts)
    print("The shoes hang there: the origin, and where +X, +Y and +Z of `iron` look")
    for at, m in places():
        print("  ", at.round(4).tolist(), *(m[:, k].round(4).tolist() for k in range(3)))


if __name__ == "__main__":
    main()
