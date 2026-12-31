"""Full sacks of coarse hemp, tied at the neck, for the living village.

    blender.exe tools/blender/sack.py [NAME ...] fixtures/life

Each stands on the floor with its origin below its middle. There are four of
them, so that a row in a barn does not repeat: they are filled to other heights,
have settled in other ways and lean to other sides.

E: corn went to the mill by the sack, and cloth of hemp was cheaper than linen
(S. Wrathmell, A History of Wharram Percy, 2012, pp. 333 and 335). R: that a
sack was of such cloth in plain weave, sewn from one piece with a seam at the
side and tied with a cord. C: all measures, the folds and the stains.
"""
from dataclasses import dataclass
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import farm_wood as wood
import hewn
import objects
from farm_wood import TAU, unit
from hewn import ease, mix

HIGH, NECK = 0.850, 0.742
#: Half its thickness from the floor to the open end.
PROFILE_Z = (
    0.000, 0.004, 0.018, 0.050, 0.12, 0.22, 0.34, 0.46, 0.55, 0.62, 0.675, 0.715, 0.735, 0.742, 0.750, 0.770, 0.800,
    0.830, 0.850
)
PROFILE_R = (
    0.158, 0.172, 0.188, 0.199, 0.207, 0.211, 0.207, 0.196, 0.178, 0.150, 0.110, 0.068, 0.049, 0.045, 0.049, 0.062,
    0.076, 0.084, 0.086
)
OVAL = 0.92  # how thick it is along Y, as a share of X
ROWS, AROUND = 68, 144
SIDE = 512  # texels of the chart
THREAD = 0.0018  # from one thread to the next, on four texels


def weave():
    """Plain weave of hemp yarn that is thick in one place and thin in another."""
    count = SIDE // 4
    y, x = np.mgrid[0:SIDE, 0:SIDE]
    pitch = THREAD / 4
    planes = []
    for seed, along, across in ((601, y, x), (605, x, y)):
        thread = across // 4
        rng = np.random.default_rng(seed)
        size = objects.noise(seed + 1, SIDE, SIDE, (0.4, 26) if seed == 601 else (26, 0.4))
        tone = rng.normal(0, 0.075, count)[thread] + 0.05 * size
        middle = (across % 4 + 0.5) / 4 - 0.5
        body = np.sqrt(np.clip(1 - (middle / (0.50 + 0.05 * size)) ** 2, 0.05, 1))
        over = np.cos(np.pi * ((along + 0.5) / 4 - 0.5 + thread + (seed == 605)))
        planes.append((body * (0.62 + 0.38 * over), tone))
    (warp, warp_tone), (weft, weft_tone) = planes
    top = warp > weft
    high, tone = np.where(top, warp, weft), np.where(top, warp_tone, weft_tone)
    fine, cloud = objects.noise(611, SIDE, SIDE, (0.8, 0.8)), objects.noise(612, SIDE, SIDE, (40, 40))
    knot = np.clip(objects.noise(613, SIDE, SIDE, (1.6, 1.6)) - 2.4, 0, 1)
    light = (1 + tone + 0.05 * fine + 0.05 * cloud) * (0.56 + 0.46 * ease(0.15, 0.95, high))
    colour = np.array([163, 143, 108]) * light[..., None]
    colour = mix(colour, [196, 178, 140], 0.6 * knot)
    return hewn.coarse(objects.chart(colour, 0.88 + 0.03 * fine, 0.00042 * high, (pitch, pitch)), (10, 12, 32))


@dataclass(frozen=True)
class Look:
    """How one of them differs from the first."""

    seed: int = 621
    #: Its height and its thickness as shares of the first, and how much of its
    #: thickness is left along Y.
    high: float = 1.0
    wide: float = 1.0
    oval: float = OVAL
    #: How far its neck has gone to +X and +Y, and the free end above the cord.
    lean: tuple = (0.012, -0.010)
    flop: tuple = (0.050, 0.0)
    #: How much of it hangs over its foot, in metres.
    sag: float = 0.0
    tint: tuple = (1.0, 0.97, 0.91)
    #: Where the cloth is cut from the chart, as shares of it.
    cut: tuple = (0.0, 0.0)


def shape(look):
    """The cloth from the middle of the bottom to the open end above the cord."""
    rng = np.random.default_rng(look.seed)
    z = np.interp(
        np.linspace(0, 1, ROWS), [0, 0.05, 0.16, 0.42, 0.66, 0.80, 0.88, 1.0],
        [0.0, 0.010, 0.060, 0.30, 0.58, NECK - 0.020, NECK + 0.012, HIGH]
    )
    a = np.arange(AROUND) * TAU / AROUND
    r = np.interp(z, PROFILE_Z, PROFILE_R)
    # Softer than the line through those few places.
    for _ in range(6):
        r[1:-1] = 0.25 * r[:-2] + 0.5 * r[1:-1] + 0.25 * r[2:]
    r = look.wide * r + look.sag * np.exp(-(((z - 0.15) / 0.11) ** 2)) - 0.5 * look.sag * np.exp(-(((z - 0.50) / 0.12) ** 2))
    grid_z, grid_a = np.meshgrid(z, a, indexing="ij")
    r = r[:, None] * np.ones(AROUND)
    phase = rng.uniform(0, TAU, 12)
    # What lies in it presses here and there.
    belly = ease(0.0, 0.08, grid_z) * ease(0.66, 0.42, grid_z)
    r += belly * (
        0.0065 * np.cos(2 * grid_a + phase[0] + 5 * grid_z) + 0.0050 * np.cos(3 * grid_a + phase[1] - 9 * grid_z)
        + 0.0032 * np.cos(5 * grid_a + phase[2] + 16 * grid_z)
    )
    # It has sunk together: the cloth lies in soft rolls above the foot.
    for k, (at, middle, wide, deep) in enumerate(
        (
            (0.085, 0.6, 0.9, 0.0085), (0.125, 3.4, 1.1, 0.0075), (0.24, 5.1, 0.8, 0.0055), (0.33, 1.9, 0.7, 0.0045),
            (0.42, 4.2, 0.9, 0.0045)
        )
    ):
        off = (grid_a - middle - 0.9 * (look.seed - 621) + np.pi) % TAU - np.pi
        line = at + 0.020 * np.sin(1.7 * off + k) + 0.012 * off
        near = np.exp(-((off / wide) ** 4))
        d = (grid_z - line) / 0.013
        r += near * deep * (
            0.55 * np.exp(-((d - 1.2) ** 2) / 1.6) + 0.45 * np.exp(-((d + 1.3) ** 2) / 1.6) - np.exp(-(d**2) * 1.4)
        )
    # Folds run from the cord down over its shoulders and grow fewer.
    wander = 0.10 * np.cos(2 * grid_a + phase[3]) + 0.07 * np.cos(3 * grid_a + phase[4] + 6 * grid_z)
    strong = 1 + 0.35 * np.cos(3 * grid_a + phase[5]) + 0.25 * np.cos(5 * grid_a + phase[6])
    for number, start, end, deep in ((17, 0.600, 0.735, 0.0125), (9, 0.500, 0.700, 0.0070), (6, 0.420, 0.640, 0.0042)):
        wave = np.cos(number * (grid_a + wander) + phase[7] * number)
        if number == 17:
            reach = ease(start, end, grid_z) * np.interp(
                grid_z, [NECK - 0.03, NECK, NECK + 0.02, HIGH], [1.0, 0.62, 0.90, 0.42]
            )
            r += reach * deep * strong * np.where(wave > 0, wave, 1.35 * wave)
        else:
            r += ease(start, end, grid_z) * ease(NECK, 0.68, grid_z) * deep * strong * wave
    # Above the cord they open into fewer and wider ones, of which some hang over.
    free = np.clip((grid_z - NECK) / (HIGH - NECK), 0, 1)
    loose = (
        np.cos(7 * (grid_a + 1.6 * wander) + phase[10]) + 0.55 * np.cos(4 * grid_a + phase[11])
        + 0.35 * np.cos(11 * grid_a + phase[2])
    )
    r += 0.0165 * free**1.3 * loose
    # Small creases where the cloth is slack.
    crease = objects.noise(look.seed + 1, ROWS, AROUND, (3.2, 2.2))
    r += 0.0016 * crease * ease(0.05, 0.12, grid_z) * ease(NECK, 0.62, grid_z)
    # The two corners of the bottom stand out.
    for corner in (0.0, np.pi):
        off = (grid_a - corner + np.pi) % TAU - np.pi
        r += 0.020 * np.exp(-((off / 0.20) ** 2)) * ease(0.075, 0.010, grid_z)
    # The seam is a ridge.
    r[:, 0] += 0.0035 * ease(0.0, 0.03, z) * ease(0.72, 0.66, z)
    x = r * np.cos(grid_a)
    y = look.oval * r * np.sin(grid_a)
    up = grid_z + ease(NECK + 0.02, HIGH, grid_z) * (
        0.012 * np.cos(2 * grid_a + phase[8]) + 0.006 * np.cos(5 * grid_a + phase[9]) - 0.008
    ) - 0.016 * free**2 * np.maximum(loose, 0)
    # It leans a little, and so does what stands above the cord.
    over = np.maximum(grid_z - NECK, 0)
    x += look.lean[0] * ease(0.30, NECK, grid_z) + look.flop[0] * over
    y += look.lean[1] * ease(0.30, NECK, grid_z) + (0.030 * np.cos(3 * grid_a) + look.flop[1]) * over
    up -= 0.9 * np.hypot(*look.flop) ** 2 * over * free
    # The neck stays as thick as the cord wants it, however high the sack is.
    rings = np.stack([x, y, up * look.high], axis=-1)
    # The bottom, flat on the floor.
    under = [
        np.stack(
            [share * rings[0, :, 0], share * rings[0, :, 1], np.full(AROUND, 0.0012 * (1 - share))], axis=-1
        ) for share in (0.0004, 0.35, 0.70, 0.93)
    ]
    # The rim is turned in and sewn down.
    edge = rings[-1]
    down = unit(rings[-3] - edge)
    inside = unit(np.cross(down, np.roll(edge, -1, axis=0) - np.roll(edge, 1, axis=0)))
    hem = [
        edge + 0.0014 * inside - 0.0010 * down, edge + 0.0030 * inside, edge + 0.0032 * inside + 0.012 * down,
        edge + 0.0006 * inside + 0.014 * down
    ]
    return np.concatenate([np.array(under), rings, np.array(hem)])


def cloth(look):
    rings = shape(look)
    closed = np.concatenate([rings, rings[:, :1]], axis=1)
    run = np.append(0, np.cumsum(np.linalg.norm(np.diff(rings, axis=0), axis=2).mean(axis=1)))
    tile = SIDE / 4 * THREAD
    uv = np.stack(np.broadcast_arrays(look.cut[0] + np.linspace(0, 1.33, AROUND + 1) / tile, look.cut[1] + run[:, None] / tile), axis=-1)
    z = closed[..., 2] / look.high
    # Earth and damp below, and the grease of hands at the neck.
    stain = np.resize(objects.noise(look.seed + 10, len(z), 128, (7, 5)), z.shape)
    stain[:, -1] = stain[:, 0]
    dirt = np.clip(
        0.62 * ease(0.16, 0.0, z + 0.022 * stain) + 0.13 * np.maximum(stain - 0.9, 0)
        + 0.22 * np.exp(-(((z - NECK) / 0.045) ** 2)), 0, 0.8
    )
    tint = mix(np.ones((*z.shape, 3)) * look.tint, [0.40, 0.32, 0.22], dirt) * (1 + 0.045 * stain)[..., None]
    shells = wood.skin(rings, uv, 1.0, 1.0, (False, False))
    shells[0][0][:, 8:11] = tint.reshape(-1, 3)
    return wood.outward(shells), rings


def cord(path, radius, start=0.0, tint=(0.86, 0.80, 0.68), around=7):
    """Braided hemp. The weave lies askew on it."""
    path = np.asarray(path, dtype=float)
    _, side, up = wood.frame(path, (0.31, 0.17, 0.93))
    a = np.arange(around) * TAU / around
    rings = path[:, None] + radius * (np.cos(a)[:, None] * side[:, None] + np.sin(a)[:, None] * up[:, None])
    run = start + np.append(0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1)))[:, None]
    turn = np.arange(around + 1) / around * 4 * THREAD * 2
    tile = SIDE / 4 * THREAD
    uv = np.stack([(run + turn) / tile, (run - turn) / tile], axis=-1)
    return wood.outward(wood.skin(
        rings, uv, 1.0, np.broadcast_to(tint, (3,)), end_uv=np.repeat(uv[:1, :1].reshape(1, 2), around + 1, axis=0)
    ))


def tie(rings, high):
    """Three turns round the neck, a knot and two ends."""
    parts, thick = [], 0.0029
    row = np.abs(rings[:, :, 2].mean(axis=1) - NECK * high).argmin()
    middle = rings[row].mean(axis=0)
    way = rings[row] - middle
    far = np.hypot(way[:, 0], way[:, 1])
    # Pulled tight it touches the tops of the folds only.
    turns, count = 3.1, 100
    a = np.linspace(-0.4, TAU * turns - 0.4, count)
    r = np.percentile(far, 80) + 0.0022
    ring = np.stack(
        [
            middle[0] + r * np.cos(a), middle[1] + r * np.sin(a),
            middle[2] - 0.0062 + 0.0124 * (a - a[0]) / (a[-1] - a[0]) + 0.0008 * np.sin(2 * a)
        ], axis=1
    )
    parts += cord(ring, thick)
    # The knot and its ends lie at the front.
    front = np.array([middle[0] + (r + 0.004) * np.cos(-0.4), middle[1] + (r + 0.004) * np.sin(-0.4), middle[2]])
    out = unit(front - middle)
    side = np.cross([0, 0, 1.0], out)
    q = np.linspace(0, TAU * 1.25, 18)
    knot = np.stack([0.0062 * np.cos(q), 0.0024 * np.sin(2 * q), 0.0066 * np.sin(q)], axis=1)
    parts += cord(front + 0.0050 * out + knot @ np.stack([side, out, [0, 0, 1.0]]), thick, 0.3)
    for sign, long in ((-1, 0.115), (1, 0.082)):
        t = np.linspace(0, 1, 14)[:, None]
        down = np.stack(
            [
                0.010 * np.sin(2.4 * t[:, 0]) + 0.018 * t[:, 0], 0.0065 + 0.030 * t[:, 0] ** 0.8 + 0.055 * t[:, 0] ** 2,
                -long * t[:, 0] ** 1.15 * 0.92
            ], axis=1
        )
        path = front + down[:, :1] * sign * side + down[:, 1:2] * out + down[:, 2:] * [0, 0, 1.0]
        parts += cord(path, thick * 0.92, 0.5 + sign * 0.1)
    return parts


def stitches(rings):
    """Coarse yarn over the seam at the side."""
    parts = []
    line = rings[4:, 0]
    run = np.append(0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1)))
    for k, at in enumerate(np.arange(0.035, 0.66, 0.0125)):
        here, low = (np.array([np.interp(at + d, run, line[:, i]) for i in range(3)]) for d in (0.0, -0.006))
        t = np.linspace(-1, 1, 3)
        path = (
            here + np.stack([0.0012 * (1 - t**2) - 0.0012, 0.0052 * t, 0 * t], axis=1)
            + (low - here) * (t[:, None] + 1) / 2
        )
        parts += cord(path, 0.0010, 0.01 * k, (1.15, 1.08, 0.95), 5)
    return parts


LOOKS = {
    "sack": Look(),
    "sack-2": Look(624, 1.09, 0.93, 0.97, (-0.030, 0.016), (-0.55, 0.35), -0.004, (0.92, 0.86, 0.76), (0.31, 0.12)),
    "sack-3": Look(627, 0.87, 1.10, 0.86, (0.020, 0.028), (0.30, 0.75), 0.016, (1.04, 1.00, 0.93), (0.62, 0.47)),
    "sack-4": Look(633, 0.97, 1.02, 0.94, (0.034, -0.030), (0.80, -0.45), 0.009, (0.84, 0.80, 0.73), (0.13, 0.78)),
}


def main():
    folder, chart = Path(sys.argv[-1]), weave()
    for name in [name for name in LOOKS if name in sys.argv] or LOOKS:
        shells, rings = cloth(LOOKS[name])
        shells += tie(rings, LOOKS[name].high) + stitches(rings)
        objects.write(folder / f"{name}.bin", [("linen", chart, wood.packed(shells))])


if __name__ == "__main__":
    main()
