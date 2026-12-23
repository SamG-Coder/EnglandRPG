"""A carter's whip, and the pieces from which the program lays its cords.

    blender.exe tools/blender/whip.py fixtures/life

It writes whip.bin, cord.bin and cord-knot.bin. The origin of the whip is the
middle of the grip and +Z runs along the handle away from the wrist. The cords
begin at CORDS on the axis. A piece of cord reaches from the origin to PIECE
along +Z, and its round ends go half its thickness further, so that a row of
pieces with small bends between them looks like one cord.

E: "whyp corde" cost a penny in 1417 (Middle English Dictionary, under whip),
so the cord of a whip was bought by itself and could be renewed. R: a stick,
and hemp cord tied to a loop of leather at its end. C: all measures, the
binding of the grip, the number of strands and the knots.
"""
from pathlib import Path
import sys

import numpy as np

import hewn
import objects
from edge_tools import ease, mix, wood_chart
from scabbard import hide

TAU = 2 * np.pi
FOOT, END = -0.112, 0.404  # of the stick
CORDS = 0.420  # where the cords begin
PIECE, THICK = 0.045, 0.0065
STRANDS, TURNS = 3, 5 / 3  # of the strands in one piece, so that each strand goes on in another
FLAT = 0.22  # how deep the furrows between the strands are


def radius(z):
    """The stick from the hand to its end."""
    return np.interp(z, [FOOT, -0.06, 0.0, 0.10, 0.25, END], [0.0106, 0.0101, 0.0098, 0.0090, 0.0077, 0.0065])


def bent(z):
    """No stick is quite straight. The grip and the end lie on the axis."""
    return 0.0024 * np.sin(np.pi * np.clip(z / END, 0, 1)) ** 2


def stick():
    z = np.concatenate([[FOOT, FOOT + 0.0006, FOOT + 0.002, FOOT + 0.005], np.linspace(FOOT + 0.009, END - 0.003, 96),
                        [END - 0.001, END]])  # fmt: skip
    around = 24
    angle = np.arange(around) * TAU / around
    far = radius(z)
    far[:4] *= [0.72, 0.88, 0.97, 1.0]
    far[-2:] *= [0.95, 0.80]
    r = far[:, None] * (1 + 0.012 * objects.noise(171, len(z), around, (3, 9)))
    # Twigs were cut off here.
    for at, turn, high in ((0.135, 1.2, 0.0011), (0.232, 4.0, 0.0010), (0.318, 2.3, 0.0008)):
        off = np.hypot((angle - turn + np.pi) % TAU - np.pi, (z[:, None] - at) / 0.0075)
        r = r + high * np.exp(-(off**2))
    x, y = bent(z)[:, None] + r * np.cos(angle), r * np.sin(angle)
    ring = np.stack([x, y, np.broadcast_to(z[:, None], r.shape)], axis=2)
    uv = np.empty((len(z), around + 1, 2))
    uv[:, :, 0] = np.linspace(0, 1, around + 1)
    uv[:, :, 1] = (0.004 + 0.99 * (z - FOOT) / (END - FOOT))[:, None]
    # Years of hands and weather, and darker where the hand slides.
    grey = ease(0.10, 0.34, z)[:, None, None]
    tint = np.array([0.66, 0.58, 0.50]) * (1 - grey) + np.array([0.74, 0.71, 0.68]) * grey
    return objects.shell("Stick", ring, uv, 1.0, np.broadcast_to(tint, (len(z), around, 3)))


def binding():
    """A strip of leather wound round the grip, each turn over the edge of the
    one before."""
    low, high, wide = -0.088, 0.082, 0.0125
    around = 30
    z = np.concatenate([[low, low + 0.0004], np.arange(low + 0.0012, high - 0.0008, 0.00125), [high - 0.0004, high]])
    angle = np.arange(around) * TAU / around
    turn = ((z[:, None] - low) / wide - angle / TAU) % 1
    lift = 0.0008 * turn ** 0.7 * ease(1.0, 0.90, turn)
    body = 0.0016 * ease(0, 0.0012, z - low) * ease(0, 0.0012, high - z)
    r = radius(z)[:, None] - 0.0003 + body[:, None] * (1 + lift / 0.0016)
    x, y = bent(z)[:, None] + r * np.cos(angle), r * np.sin(angle)
    ring = np.stack([x, y, np.broadcast_to(z[:, None], r.shape)], axis=2)
    uv = np.empty((len(z), around + 1, 2))
    # The hide lies along the strip, not along the stick.
    uv[:, :, 0] = np.linspace(0, 1, around + 1) * 0.55 + 0.1
    uv[:, :, 1] = (z[:, None] - low) / 0.184 - np.linspace(0, 1, around + 1) * wide / 0.184
    dark = 1 - 0.55 * np.exp(-(((turn - 0.985) / 0.05) ** 2)) - 0.18 * np.exp(-((z[:, None] / 0.05) ** 4))
    tint = dark[:, :, None] * np.array([1.12, 0.96, 0.80])
    rough = 1 - 0.22 * np.exp(-((z[:, None] / 0.06) ** 4)) * np.ones(around)
    return objects.shell("Binding", ring, uv, rough, tint)


def loop():
    """A strap that is bound to both sides of the end and leaves an eye."""
    wide, thick, top = 0.0092, 0.0022, CORDS + 0.0011
    side = radius(END) + thick / 2 - 0.0002
    straight = np.linspace(0.352, 0.4125, 16)
    turn = np.linspace(0, np.pi, 17)[1:-1]
    x = np.concatenate([np.full(16, side), side * np.cos(turn), np.full(16, -side)])
    z = np.concatenate([straight, 0.4125 + (top - 0.4125) * np.sin(turn) ** 0.9, straight[::-1]])
    # The ends are pared thin.
    thin = np.interp(np.minimum(np.arange(len(x)), len(x) - 1 - np.arange(len(x))), [0, 2, 4], [0.35, 0.75, 1.0])
    path = np.column_stack([x + bent(np.minimum(z, END)), np.zeros(len(x)), z])
    return strap("Loop", path, [0.0, 1.0, 0.0], wide * (0.85 + 0.15 * thin), thick * thin)


def strap(name, path, side, wide, thick):
    path = np.asarray(path, float)
    step = np.gradient(path, axis=0)
    step /= np.linalg.norm(step, axis=1, keepdims=True)
    side = np.broadcast_to(np.asarray(side, float), path.shape)
    out = np.cross(step, side)
    q = (np.arange(16) + 0.5) * TAU / 16
    a, b = (np.sign(v) * np.abs(v) ** 0.4 for v in (np.cos(q), np.sin(q)))
    ring = path[:, None] + (0.5 * wide[:, None] * a)[..., None] * side[:, None]
    ring = ring + (0.5 * thick[:, None] * b)[..., None] * out[:, None]
    run = np.append(0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1)))
    uv = np.stack(np.broadcast_arrays(np.linspace(0, 0.21, 17)[None], run[:, None] / 0.184), axis=-1)
    edge = 1 + 0.25 * (np.abs(a) > 0.95)
    tint = np.broadcast_to(edge, (len(path), 16))[:, :, None] * np.array([1.12, 0.96, 0.80])
    return objects.shell(name, ring, uv, 1.0, tint)


def laid(z, around=4 * STRANDS):
    """The outside of the twisted cord: angles, and how far it reaches. The
    columns go round with the strands."""
    share = np.arange(around) / around
    off = np.abs((share * STRANDS + 0.5) % 1 - 0.5) * 2
    r = THICK / 2 * (1 - FLAT * off**2.2)
    return share * TAU + np.asarray(z)[:, None] / PIECE * TURNS * TAU, r


def cord():
    rows = np.linspace(0, PIECE, 12)
    cap = THICK / 2 * np.sin([0.75, 1.32])
    z = np.concatenate([-cap[::-1], rows, PIECE + cap])
    size = np.concatenate([np.cos([1.32, 0.75]), np.ones(len(rows)), np.cos([0.75, 1.32])])
    angle, r = laid(z)
    r = r * size[:, None]
    ring = np.stack([r * np.cos(angle), r * np.sin(angle), np.broadcast_to(z[:, None], r.shape)], axis=2)
    around = r.shape[1]
    uv = np.empty((len(z), around + 1, 2))
    uv[:, :, 0] = np.linspace(0, STRANDS, around + 1)
    uv[:, :, 1] = (z / PIECE)[:, None]
    return objects.shell("Cord", ring, uv)


def hemp(colour_of, h, w, yarn, seed):
    """Twisted hemp, used and dirty. yarn is the phase of the yarns at each
    place and colour_of darkens it where the strands meet."""
    fibre = objects.noise(seed, h, w, (1.0, 5.0))
    fine = objects.noise(seed + 1, h, w, (0.8, 0.8))
    cloud = objects.noise(seed + 2, h, w, (14, 30))
    ridge = np.abs(np.sin(np.pi * yarn))
    shade = (0.74 + 0.30 * ridge**0.7 + 0.09 * fibre + 0.05 * fine + 0.05 * cloud) * colour_of
    colour = np.array([143, 126, 100]) * np.clip(shade, 0.15, 1.4)[:, :, None]
    colour = mix(colour, [92, 78, 60], np.clip(0.22 * cloud - 0.05, 0, 0.5))
    height = 0.00016 * ridge**0.7 + 0.000018 * fibre + 0.000010 * fine
    return colour, 0.88 + 0.03 * fine, height


def cord_chart(w=128, h=256):
    """One strand of one piece. Both sides of it meet the next one."""
    u, v = np.meshgrid((np.arange(w) + 0.5) / w, (np.arange(h) + 0.5) / h)
    # The yarns lie nearly along the cord, so they cross the strand.
    colour, rough, height = hemp(1 - 0.45 * np.abs(2 * u - 1) ** 5, h, w, 4 * u + 20 * v, 181)
    return hewn.coarse(objects.chart(colour, rough, height, (THICK * np.pi / STRANDS / w, 0.056 / h)))


def way_through():
    """The middle of a cord that lies once round itself in a small tight knot."""
    t = np.linspace(0, 1, 260)
    turn = 2.75 * np.pi * ease(0.17, 0.83, t)
    out = 0.0033 * ease(0.16, 0.30, t) * ease(0.84, 0.70, t)
    # It goes up, comes back down round itself, and leaves at the top.
    z = np.interp(t, [0, 0.17, 0.30, 0.50, 0.70, 0.83, 1.0], [0, 0.0190, 0.0262, 0.0225, 0.0188, 0.0260, PIECE])
    kernel = np.hanning(31) / np.hanning(31).sum()
    z = np.convolve(np.pad(z, 15, mode="edge"), kernel, mode="valid")
    z[:20], z[-20:] = np.linspace(-0.004, z[20], 20), np.linspace(z[-21], PIECE + 0.004, 20)
    return np.column_stack([out * np.cos(turn), out * np.sin(turn), z])


def knot_field(w=128, h=256):
    """How far the knotted cord reaches from the axis, seen from all round,
    and how deep between its strands each place is."""
    line = way_through()
    step = np.gradient(line, axis=0)
    step /= np.linalg.norm(step, axis=1, keepdims=True)
    side = np.cross(step, [0.31, 0.95, 0.0])
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    up = np.cross(step, side)
    run = np.append(0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1)))
    squeezed = THICK / 2 * (1 - 0.14 * np.hypot(line[:, 0], line[:, 1]) / 0.0033)
    angle = (np.arange(w) + 0.5) / w * TAU
    z = LOW + (np.arange(h) + 0.5) / h * (HIGH - LOW)
    reach, furrow = np.zeros((h, w)), np.zeros((h, w))
    out = np.linspace(0.0072, 0.0012, 61)
    for j, height in enumerate(z):
        near = np.abs(line[:, 2] - height) < 0.0042
        c, s, n, b, o, size = line[near], run[near], side[near], up[near], step[near], squeezed[near]
        at = np.stack([out[:, None] * np.cos(angle), out[:, None] * np.sin(angle), np.full((61, w), height)], axis=-1)
        d = at[:, :, None] - c
        far = np.linalg.norm(d - (d * o).sum(-1, keepdims=True) * o, axis=-1)
        far = np.where(np.abs((d * o).sum(-1)) < 0.0006, far, 9)
        phase = np.arctan2((d * b).sum(-1), (d * n).sum(-1)) / TAU * STRANDS - s / PIECE * TURNS * STRANDS
        off = np.abs((phase + 0.5) % 1 - 0.5) * 2
        inside = far < size * (1 - FLAT * off**2.2)
        hit = inside.any(axis=2)
        first = np.where(hit.any(axis=0), hit.argmax(axis=0), 60)
        reach[j] = out[first]
        k = inside[first, np.arange(w)].argmax(axis=1)
        furrow[j] = off[first, np.arange(w), k]
    return reach, furrow


LOW, HIGH = -THICK / 2, PIECE + THICK / 2  # what the chart of the knot covers


def knot():
    """The same piece with a knot in its middle, as few faces with the rest of
    the shape in the normals of its own chart."""
    reach, furrow = knot_field()
    h, w = reach.shape
    y, x = np.meshgrid(np.fft.fftfreq(h), np.fft.fftfreq(w), indexing="ij")

    def soft(field, size):
        return np.fft.ifft2(np.fft.fft2(field) * np.exp(-2 * (np.pi * size) ** 2 * (x * x + y * y))).real

    reach, furrow = soft(reach, 0.8), soft(furrow, 0.6)
    broad = soft(reach, 3.0)
    cap = THICK / 2 * np.sin([0.95])
    z = np.concatenate([-cap, [0, 0.0045, 0.0090, 0.0135, 0.0160, 0.0184, 0.0208, 0.0234, 0.0260, 0.0288, 0.0318, 0.0360,
                               0.0405, PIECE], PIECE + cap])  # fmt: skip
    # The faces go round with the strands, as those of the cord do.
    angle, plain = laid(z)
    around = angle.shape[1]
    row = ((z - LOW) / (HIGH - LOW) * h).astype(int)[:, None]
    column = np.floor(angle / TAU * w).astype(int) % w
    r = np.maximum(broad[row, column], 0.9 * plain)
    r[np.abs(z - PIECE / 2) > 0.0085] = plain
    r[[0, -1]] *= np.cos(0.95)
    ring = np.stack([r * np.cos(angle), r * np.sin(angle), np.broadcast_to(z[:, None], r.shape)], axis=2)
    uv = np.empty((len(z), around + 1, 2))
    uv[:, :-1, 0] = angle / TAU
    uv[:, -1, 0] = angle[:, 0] / TAU + 1
    uv[:, :, 1] = ((z - LOW) / (HIGH - LOW))[:, None]
    # What the faces do not show goes into the normals.
    high = LOW + (np.arange(h)[:, None] + 0.5) / h * (HIGH - LOW)
    place = (((np.arange(w) + 0.5) / w - high / PIECE * TURNS) * around) % around
    before = np.floor(place).astype(int)
    rows = np.array([np.interp(high[:, 0], z, r[:, k]) for k in range(around)]).T
    flat = np.take_along_axis(rows, before % around, 1) * (1 - place % 1)
    flat += np.take_along_axis(rows, (before + 1) % around, 1) * (place % 1)
    yarn = 13 * (np.arange(w)[None] + 0.5) / w + high * 40
    colour, rough, fibre = hemp(1 - 0.45 * np.clip(furrow, 0, 1) ** 5, h, w, yarn, 191)
    colour *= (1 - 0.40 * np.clip((broad - reach) / 0.0011, 0, 1))[:, :, None]
    chart = objects.chart(colour, rough, (reach - flat) + 0.6 * fibre, (0.0045 * TAU / w, (HIGH - LOW) / h))
    print(f"The knot is up to {2000 * reach[np.abs(high[:, 0] - PIECE / 2) < 0.009].max():.1f} mm thick")
    return objects.shell("Knot", ring, uv), hewn.coarse(chart)


def ring_of_cord(x, lean, turn):
    """One cord of the whip where it goes round the leather loop."""
    count, around = 30, 12
    t = np.linspace(0, TAU, count) + turn
    a, b = 0.0046 + 0.40 * THICK, 0.0011 + 0.40 * THICK
    path = np.column_stack([x + lean * np.sin(t), a * np.cos(t), CORDS + 0.0011 + b * np.sin(t)])
    step = np.gradient(path, axis=0)
    step /= np.linalg.norm(step, axis=1, keepdims=True)
    side = np.cross(step, [1.0, 0.0, 0.0])
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    up = np.cross(step, side)
    run = np.append(0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1)))
    angle, r = laid(run, around)
    r = 0.80 * r
    ring = path[:, None] + (r * np.cos(angle))[..., None] * side[:, None] + (r * np.sin(angle))[..., None] * up[:, None]
    uv = np.empty((count, around + 1, 2))
    uv[:, :, 0] = np.linspace(0, STRANDS, around + 1)
    uv[:, :, 1] = (run / PIECE)[:, None]
    return objects.shell("Hitch", ring, uv, 1.0, 0.85)


def thread():
    """Waxed thread binds the leather to the stick."""
    for low, high in ((0.3600, 0.3685), (0.3860, 0.3945)):
        many = int((high - low) / 0.0011)
        t = np.linspace(0, many * TAU, many * 26)
        z = low + (high - low) * t / t[-1]
        x, y = radius(z) + 0.0024, np.maximum(radius(z) + 0.0004, 0.0048)
        # It goes over the strap on two sides and lies on the wood between.
        path = np.column_stack([bent(z) + x * np.cos(t), y * np.sin(t), z])
        step = np.gradient(path, axis=0)
        step /= np.linalg.norm(step, axis=1, keepdims=True)
        out = np.column_stack([np.cos(t), np.sin(t), 0 * t])
        up = np.cross(step, out)
        q = np.arange(6)[None, :, None] * TAU / 6
        ring = path[:, None] + 0.00058 * (np.cos(q) * out[:, None] + np.sin(q) * up[:, None])
        uv = np.stack(np.broadcast_arrays(np.linspace(0, 0.5, 7)[None], t[:, None] / 40), axis=-1)
        yield objects.shell("Thread", ring, uv, 0.7, np.array([0.80, 0.74, 0.64]))


def handle_chart():
    planes = wood_chart(END - FOOT, 1024, 173)
    return hewn.coarse(planes)


def dull_hide():
    """The same calf as that of the scabbards, but nobody waxes a whip."""
    planes = hide(512, False, 175)
    planes[2][:, :, 1] = np.clip(1.38 * planes[2][:, :, 1], 0, 255)
    return hewn.coarse(planes)


def main():
    folder = Path(sys.argv[-1])
    twist = cord_chart()
    hitches = [ring_of_cord(*it) for it in ((-0.0046, 0.0006, 0.3), (0.0002, -0.0005, 2.0), (0.0049, 0.0007, 4.1))]
    objects.write(folder / "whip.bin", [
        ("wood", handle_chart(), [hewn.packed(*stick())]),
        ("leather", dull_hide(), [hewn.packed(*binding()), hewn.packed(*loop())]),
        ("other", twist, [hewn.packed(*it) for it in [*hitches, *thread()]]),
    ])  # fmt: skip
    objects.write(folder / "cord.bin", [("other", twist, [hewn.packed(*cord())])])
    knotted, chart = knot()
    objects.write(folder / "cord-knot.bin", [("other", chart, [hewn.packed(*knotted)])])
    print(f"The cords begin at (0, 0, {CORDS:.3f}), the stick reaches from z = {FOOT:.3f} to {END:.3f}")


if __name__ == "__main__":
    main()
