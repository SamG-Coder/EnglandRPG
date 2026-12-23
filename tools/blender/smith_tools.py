"""What a smith and his helper hold: two hammers and tongs.

    blender.exe tools/blender/smith_tools.py fixtures/life

It writes sledge.bin, smith-hammer.bin and tongs.bin. The iron is in iron.py.

The hammers begin at the free end of the haft. +Z runs along it to the head and
the face that strikes looks to +X. The tongs begin in the middle of the grip
and their jaws open along X. Part 0 has its jaw on +X and part 1 on -X: turned
by B about the Y axis through the rivet the one opens, and by -B the other.

E: a smith of the Middle Ages held the iron with tongs and worked with a
sledgehammer, lighter hammers, punches and drifts (I. H. Goodall, The Medieval
Blacksmith and his Products, in Medieval Industry, CBA 40, 1981). I know this
from a short extract and have not seen pictures of the finds. C: all measures
and shapes.
"""
from pathlib import Path
import sys

import numpy as np

import hewn
import objects
import smithy
from hewn import TAU, ease, lines, mix
from smithy import black_chart, on_black, smooth, with_metal

IRON, ASH = 7850.0, 690.0  # kg in a cubic metre
SLEDGE = {"haft": 0.800, "wide": 0.036, "thick": 0.028, "head": 0.150, "side": 0.0555, "face": 0.0485, "bore": 0.7655}
HAMMER = {"haft": 0.330, "wide": 0.030, "thick": 0.022, "head": 0.114, "side": 0.0395, "face": 0.0370, "bore": 0.3055}
GRIP, RIVET, JAW, BACK = 0.0205, 0.240, 0.360, -0.140  # half the grip over all, and places along Z

FACE = 0.00036  # metres of a texel on the faces of the hammers
SIDE = 0.00045  # and on their sides


def hammer_chart(tool, seed):
    """Sides in the upper part, the two faces and an odd corner below."""
    w, h = 512, 344
    v = (np.arange(h)[:, None] + 0.5) * SIDE
    rim = np.maximum(ease(0.007, 0.001, v), ease(tool["head"] - 0.007, tool["head"] - 0.001, v))
    hand = 0.30 * ease(0.03, 0.0, np.minimum(v, tool["head"] - v))
    worn = np.broadcast_to(np.maximum(0.9 * rim, hand), (h, w))
    sides = objects.chart(*with_metal(smithy.scale(h, w, (SIDE, SIDE), seed, worn), SIDE))
    n = 168
    y, x = (np.mgrid[0:n, 0:n] + 0.5 - n / 2) * FACE
    faces = []
    for k in (0, 1):
        colour, rough, height, metal = smithy.scale(n, n, (FACE, FACE), seed + 10 + k, 1.0, 0.007)
        height = 0.5 * height
        rng = np.random.default_rng(seed + k)
        for _ in range(26):
            # Small dents from scale and from corners of the anvil.
            cx, cy = rng.normal(0, 0.016, 2)
            far = np.hypot(x - cx, y - cy)
            size = rng.uniform(0.0008, 0.0026)
            dent = np.exp(-((far / size) ** 2))
            height -= rng.uniform(0.00004, 0.00016) * dent
            colour = mix(colour, np.array([120, 116, 112]), 0.45 * dent)
        faces.append(objects.chart(colour, rough, height, (FACE, FACE), metal))
    black = smithy.scale(n, 512 - 2 * n, (SIDE, SIDE), seed + 20)
    return hewn.coarse(smithy.merged(512, 512, (0, 0, sides), (h, 0, faces[0]), (h, n, faces[1]),
                                     (h, 2 * n, objects.chart(*with_metal(black, SIDE)))))  # fmt: skip


def head(tool, stations, seed):
    """Forged along X. stations are (x, half along Y, half along Z, how square)
    from the back to the face. The faces are a little round and burred."""
    x, y, z, square = np.array(stations, dtype=float).T
    t = np.concatenate([lines((a, b, 0.0045)) for a, b in zip(x[:-1], x[1:])])
    t = np.unique(np.round(t, 6))
    y, z, square = (np.interp(t, x, v) for v in (y, z, square))
    around = 44
    q = (np.arange(around) + 0.5) * TAU / around
    a, b = (np.sign(v) * np.abs(v)[None] ** square[:, None] for v in (np.cos(q), np.sin(q)))
    blow = 1 + 0.008 * objects.noise(seed, len(t), around, (2.5, 3.0))
    ring = np.stack([np.broadcast_to(t[:, None], a.shape), y[:, None] * a * blow, z[:, None] * b * blow], axis=-1)
    far = np.linalg.norm(np.diff(ring, axis=1, append=ring[:, :1]), axis=2).max(axis=0)
    round_ = np.append(0, np.cumsum(far))
    uv = np.empty((len(t), around + 1, 2))
    uv[:, :, 0] = round_ / (SIDE * 512) * min(1, 0.98 * SIDE * 512 / round_[-1])
    uv[:, :, 1] = ((t - t[0]) / SIDE / 512)[:, None]

    def face(edge, way, middle):
        """From the rim of a face to its middle, on the chart of the face."""
        rows = [(1.0, 0.0)] if way > 0 else []
        steps = [(0.90, 0.0010), (0.70, 0.0017), (0.45, 0.0022), (0.20, 0.0024), (0.02, 0.0024)]
        rows += steps if way > 0 else [*steps[::-1], (1.0, 0.0)]
        rings = [np.column_stack([edge[:, 0] + way * out, edge[:, 1:] * k]) for k, out in rows]
        loop = np.append(np.arange(around), 0)
        maps = [np.stack([middle + r[loop, 1] / FACE, 344 + 84 + r[loop, 2] / FACE], axis=-1) / 512 for r in rings]
        return rings, maps

    front, front_uv = face(ring[-1], 1, 84)
    back, back_uv = face(ring[0], -1, 84 + 168)
    rings = np.concatenate([back, ring, front])
    rings[:, :, 2] += tool["bore"]
    return hewn.packed(*objects.shell("Head", rings, np.concatenate([back_uv, uv, front_uv])))


def haft(tool, swell):
    """An oval stick of ash that is thicker at its free end."""
    long = tool["haft"]
    rows = np.linspace(0.011, long - 0.004, max(40, int(long / 0.0062)))
    z = np.concatenate([[0, 0.0010, 0.0030, 0.0065], rows, [long - 0.0012, long]])
    t = z / long
    wide = 0.5 * tool["wide"] * (1 + swell * np.exp(-((t / 0.10) ** 2)) - 0.04 * np.sin(np.pi * t))
    thick = 0.5 * tool["thick"] * (1 + 1.2 * swell * np.exp(-((t / 0.10) ** 2)) - 0.04 * np.sin(np.pi * t))
    inset = np.ones(len(z))
    inset[:4], inset[-2:] = [0.80, 0.92, 0.975, 0.995], [0.97, 0.90]
    around = 36
    q = np.arange(around) * TAU / around
    cut = 1 + 0.010 * objects.noise(151, len(z), around, (3.5, 16))
    bow = 0.0022 * long / 0.8 * np.sin(np.pi * t)
    x, y = (wide * inset)[:, None] * np.cos(q) * cut + bow[:, None], (thick * inset)[:, None] * np.sin(q) * cut
    ring = np.stack([x, y, np.broadcast_to(z[:, None], cut.shape)], axis=2)
    uv = np.empty((len(z), around + 1, 2))
    uv[:, :, 0], uv[:, :, 1] = np.linspace(0, 1, around + 1), (0.004 + 0.992 * t)[:, None]
    return hewn.packed(*objects.shell("Haft", ring, uv))


def wedge(tool):
    """Iron that spreads the haft in the eye."""
    z = tool["haft"] + np.array([-0.02, 0.0010, 0.0022])
    corner = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]]) * [0.30 * tool["wide"], 0.0018]
    ring = np.stack([np.column_stack([corner * k, np.full(4, at)]) for at, k in zip(z, (1, 1, 0.9), strict=True)])
    uv = np.empty((3, 5, 2))
    uv[:, :, 0], uv[:, :, 1] = np.linspace(0.70, 0.76, 5), np.linspace(0.75, 0.80, 3)[:, None]
    return hewn.packed(*objects.shell("Wedge", ring, uv, 1.0, 1.3))


def weigh(name, tool, iron, wood):
    """The haft fills the eye, so that much of the head is wood."""
    deep = 2 * tool["side"] / 2
    bore = np.pi / 4 * tool["wide"] * tool["thick"] * deep * 0.97
    middle = np.array([0.0, 0.0, tool["bore"]])
    (full, at), (stick, there) = smithy.heart([iron]), smithy.heart([wood])
    steel, ash = (full - bore) * IRON, stick * ASH
    centre = (full * at - bore * middle) / (full - bore)
    whole = (steel * centre + ash * there) / (steel + ash)
    face = iron[0][:, 0].max()
    print(f"{name}: head {steel:.2f} kg, haft {ash:.2f} kg, together {steel + ash:.2f} kg")
    print(f"{name}: centre of mass at ({whole[0]:.4f}, {whole[1]:.4f}, {whole[2]:.4f}), "
          f"middle of the face at ({face:.4f}, 0, {tool['bore']:.4f})")  # fmt: skip


def hammer(name, folder, tool, stations, swell, palms, seed):
    iron, wood = head(tool, stations, seed), haft(tool, swell)
    weigh(name, tool, iron, wood)
    round_ = 0.5 * np.pi * (tool["wide"] + tool["thick"])
    ash = smithy.ash(256, 1024, round_, tool["haft"], palms, seed)
    parts = [("metal", hammer_chart(tool, seed), [iron, wedge(tool)]), ("wood", ash, [wood])]
    objects.write(folder / f"{name}.bin", parts)


def hammers(folder):
    s, f, a = 0.5 * SLEDGE["side"], 0.5 * SLEDGE["face"], 0.5 * SLEDGE["head"] - 0.0024
    # A plain block, with its corners taken off, that has spread at both faces.
    hammer("sledge", folder, SLEDGE,
           [(-a, f, f, 0.42), (-a + 0.003, f + 0.0024, f + 0.0024, 0.40), (-a + 0.012, f + 0.0010, f + 0.0010, 0.34),
            (-0.040, s, s, 0.24), (-0.024, s + 0.001, s, 0.20), (0.024, s + 0.001, s, 0.20), (0.040, s, s, 0.24),
            (a - 0.012, f + 0.0010, f + 0.0010, 0.34), (a - 0.003, f + 0.0024, f + 0.0024, 0.40), (a, f, f, 0.42)],
           0.10, ((0.13, 0.12, 0.9), (0.52, 0.15, 0.8)), 201)  # fmt: skip
    s, f, a = 0.5 * HAMMER["side"], 0.5 * HAMMER["face"], 0.5 * HAMMER["head"] - 0.0024
    hammer("smith-hammer", folder, HAMMER,
           [(-a - 0.004, 0.0165, 0.0040, 0.60), (-a, 0.0178, 0.0056, 0.45), (-a + 0.012, 0.0180, 0.0090, 0.36),
            (-0.020, s, s, 0.26), (-0.014, s + 0.001, s, 0.22), (0.016, s + 0.001, s, 0.22),
            (0.026, s - 0.001, s - 0.001, 0.28), (0.036, f - 0.001, f - 0.001, 0.32), (a - 0.009, f, f, 0.32),
            (a - 0.0025, f + 0.0016, f + 0.0016, 0.38), (a, f, f, 0.42)],
           0.08, ((0.10, 0.09, 1.0),), 241)  # fmt: skip


def half(way):
    """One half of the tongs, the one with its jaw on the side of way."""
    # Along the middle of the iron: z, x, breadth along Y, thickness, corner.
    # Behind the jaws they bow out, so that the calkin of a shoe has room there.
    line = np.array([(BACK, -GRIP + 0.0035, 0.0082, 0.0082, 0.9), (-0.100, -GRIP + 0.0040, 0.0100, 0.0094, 0.85),
                     (0.0, -GRIP + 0.0052, 0.0112, 0.0104, 0.75), (0.100, -GRIP + 0.0068, 0.0120, 0.0110, 0.65),
                     (0.175, -0.0126, 0.0128, 0.0118, 0.50), (0.212, -0.0072, 0.0100, 0.0180, 0.42),
                     (RIVET, 0.0, 0.0088, 0.0270, 0.45), (0.258, 0.0108, 0.0100, 0.0190, 0.42),
                     (0.277, 0.0208, 0.0140, 0.0116, 0.40), (0.297, 0.0248, 0.0175, 0.0092, 0.36),
                     (0.314, 0.0246, 0.0195, 0.0088, 0.34), (0.325, 0.0222, 0.0208, 0.0086, 0.32),
                     (0.3345, 0.0124, 0.0218, 0.0086, 0.31), (0.340, 0.0100, 0.0222, 0.0080, 0.30),
                     (0.348, 0.0098, 0.0224, 0.0076, 0.30), (JAW - 0.001, 0.0096, 0.0220, 0.0072, 0.32)])  # fmt: skip
    z = np.unique(np.concatenate([lines((BACK, 0.17, 0.010)), lines((0.17, JAW - 0.001, 0.0042))]))
    x, broad, thick, corner = (smooth(z, line[:, 0], line[:, k]) for k in (1, 2, 3, 4))
    # They lie side by side at the rivet, and the jaws come back to one line.
    beside = way * 0.0046 * np.exp(-(((z - RIVET) / 0.030) ** 4))
    path = np.column_stack([way * x, beside, z])
    if way > 0:
        path = path[::-1]
        broad, thick, corner = broad[::-1], thick[::-1], corner[::-1]
    path[:, 0] += 0.0004 * np.sin(z * 71 + way)
    around = 20
    return smithy.bar("Half", path, [0, 1, 0], broad, thick, lambda u, v: on_black(u, v, 0.064 * (way > 0)), around,
                      corner[:, None], dents=0.012, seed=61 + way)  # fmt: skip


def tongs(folder):
    rivet = [rivet_head([0, way * 0.0088, RIVET], [0, way, 0]) for way in (1, -1)]
    # Hands have rubbed the reins, and hot iron the jaws.
    u = np.linspace(0, smithy.BLACK * 1024, 1024)[None]
    rubbed = np.repeat(np.concatenate([0.50 * ease(0.21, 0.07, u), 0.50 * ease(0.30, 0.44, u)]), 128, axis=0)
    first = [hewn.packed(*it) for it in (half(1), *rivet)]
    parts = [("metal", black_chart(301, rubbed), first), ("metal", None, [hewn.packed(*half(-1))])]
    objects.write(folder / "tongs.bin", parts)
    print(f"tongs: the rivet lies at (0, 0, {RIVET:.3f}), the jaws are parallel from z = 0.340 to {JAW:.3f}")
    print(f"tongs: the grip is {2 * GRIP:.4f} m over all")


def rivet_head(place, out):
    line = [(-0.003, 0.0052), (0.0, 0.0078), (0.0016, 0.0074), (0.0034, 0.0050), (0.0042, 0.0015)]
    return hewn.turned("Rivet", place, out, line, 14, 0.03, chart=lambda u, v: on_black(u + 0.40, v + 0.10))


def main():
    folder = Path(sys.argv[-1])
    hammers(folder)
    tongs(folder)


if __name__ == "__main__":
    main()
