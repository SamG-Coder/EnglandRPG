"""A torch as a household could make it, for the living village.

    blender.exe tools/blender/torch.py new fixtures/life/torch-new.bin
    blender.exe tools/blender/torch.py used fixtures/life/torch.bin
    blender.exe tools/blender/torch.py spent fixtures/life/stump.bin

A whittled ash stick with old linen wound round its end, bound with hemp cord
and soaked in tallow and rosin (R). A used one has burned before: the crown is
charcoal, the shaft below is scorched, fat has run down and set. Of a spent
one the stick is left, with a charred rag at its end. The grip has the section
of the sword's grip in arming_sword.py, because the same fist closes round it.
The origin is the middle of the closed hand.
"""
from pathlib import Path
import sys

import numpy as np

import objects

TAU = 2 * np.pi
BUTT, HEM, CROWN = -0.155, 0.407, 0.557
END = 0.543  # of the wood, inside the burnt cloth
WOOD, CLOTH = 690, 880  # kg per cubic metre, ash and linen full of tallow

STATE = sys.argv[-2]
if STATE not in ("new", "used", "spent"):
    raise SystemExit(__doc__)
NEW, SPENT = STATE == "new", STATE == "spent"
if SPENT:
    CROWN, END = 0.488, 0.474
TALL = (CROWN - HEM) / 0.150  # of the cloth, against a used one


def ease(a, b, x):
    t = np.clip((np.asarray(x, dtype=float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def bow(z):
    """No stick is quite straight. It leaves the line above the hand."""
    return 0.0050 * ease(0.03, 0.27, z) - 0.0040 * ease(0.25, 0.55, z)


def wood_radius(z, angle):
    """Half the width of the stick, thicker one way than the other."""
    z, angle = np.broadcast_arrays(np.asarray(z, dtype=float), angle)
    r = np.interp(z, [BUTT, -0.10, -0.045, 0.0, 0.045, 0.14, 0.30, CROWN],
                  [0.0128, 0.0121, 0.0114, 0.0117, 0.0119, 0.0125, 0.0121, 0.0112])  # fmt: skip
    # A knife leaves long flats that run out and begin again.
    flat = TAU / 9
    turn = angle + 0.35 * np.sin(9 * z)
    side = np.cos(flat / 2) / np.cos((turn % flat) - flat / 2)
    cut = 0.40 + 0.30 * np.sin(31 * z + 2.0 * np.round(turn / flat))
    held = 1 - 0.6 * np.exp(-((z / 0.055) ** 4))
    r = r * (1 + cut * held * (side / 0.985 - 1))
    for at, around, high, wide in ((0.150, 1.1, 0.0021, 0.0075), (-0.102, 4.1, 0.0014, 0.0055),
                                   (0.300, 3.0, 0.0015, 0.0060)):  # fmt: skip
        off = (angle - around + np.pi) % TAU - np.pi
        r = r + high * np.exp(-((z - at) ** 2 + (off * 0.012) ** 2) / (2 * wide**2 / 4))
    return r


def on_wood(z, angle, out=0.0):
    """A place on the stick, or so far above its skin."""
    r = wood_radius(z, angle) + out
    x = (1.22 - 0.16 * ease(0.06, 0.2, z)) * r * np.cos(angle)
    return np.stack([x + bow(z), r * np.sin(angle), np.broadcast_to(z, r.shape)], axis=-1)


def shaft():
    rows, around = 250, 48
    angle = np.arange(around) * TAU / around
    z = np.linspace(BUTT, END, rows)
    # Two blows of a hatchet took off the lower end.
    close = np.array([0.40, 0.80, 0.94, 0.94, 0.985])
    z = np.concatenate([np.full(5, BUTT), z, np.full(5, END)])
    inset = np.concatenate([close, np.ones(rows), close[::-1]])
    ring = on_wood(z[:, None], angle[None])
    middle = np.stack([bow(z), 0 * z, z], axis=-1)[:, None]
    ring = middle + (ring - middle) * inset[:, None, None]
    low = np.arange(len(z)) < 5
    x, y = ring[:, :, 0] / 0.014, ring[:, :, 1] / 0.012
    chop = np.where(x + 0.4 * y > 0.1, 0.0035 * (x + 0.4 * y - 0.1), -0.0016 * x)
    ring[:, :, 2] += chop * (1 - ease(BUTT, BUTT + 0.012, z))[:, None]
    ring[low, :, 2] += 0.0009 * (1 - inset[low, None])
    uv = np.empty((len(z), around + 1, 2))
    uv[:, :, 0] = np.linspace(0, 1, around + 1)
    uv[:, :, 1] = (0.9 * (z - BUTT) / (END - BUTT))[:, None]
    # Both ends show the rings of the wood, in a corner of the chart.
    loop = np.append(np.arange(around), 0)
    face = np.zeros(len(z), dtype=bool)
    face[:3] = face[-3:] = True
    uv[face, :, 0] = 0.5 + 0.030 / 0.028 * ring[face][:, loop, 0]
    uv[face, :, 1] = 0.955 + 0.030 / 0.024 * ring[face][:, loop, 1]
    # Years of hands above and below the place where he holds it, then soot.
    palm = np.exp(-(((z + 0.005) / 0.062) ** 4))[:, None]
    return objects.shell("Shaft", ring, uv, 1 - 0.40 * palm)


def shaft_chart():
    w, h = 256, 1024
    side = int(h * 0.9)
    z = BUTT + (np.arange(h) / side) * (END - BUTT)
    pitch = (TAU * 0.0125 / w, (END - BUTT) / side)
    fibre = objects.noise(21, h, w, (0.9, 40))
    streak = objects.noise(22, h, w, (2.6, 130))
    cloud = objects.noise(23, h, w, (40, 50))
    # The wide pores of ash make short dark lines in rows.
    pore = np.clip(objects.noise(24, h, w, (0.8, 6)) + 0.7 * streak - 1.4, 0, 1)
    ash = np.array([146, 114, 78])
    colour = ash * (1 + 0.09 * fibre + 0.10 * streak + 0.07 * cloud - 0.42 * pore)[:, :, None]
    grease = np.exp(-(((z + 0.005) / 0.070) ** 4))[:, None] * (0.80 + 0.10 * cloud)
    colour = mix(colour, np.array([92, 66, 43]) * (1 + 0.05 * fibre + 0.05 * streak)[:, :, None],
                 0.72 * np.clip(grease, 0, 1))  # fmt: skip
    dirt = (1 - ease(BUTT, BUTT + 0.05, z))[:, None] * np.clip(0.5 + 0.3 * cloud, 0, 1)
    colour = mix(colour, [96, 80, 60], 0.6 * dirt)
    fat = ease(HEM - 0.08, HEM, z)[:, None] * np.clip(0.75 + 0.35 * cloud, 0, 1)
    colour = mix(colour, [84, 58, 34], 0.8 * fat)
    reach = 0.13 if SPENT else 0.06
    scorch = ease(HEM - reach, HEM, z[:, None] + 0.012 * cloud + 0.006 * streak) * (not NEW)
    colour = mix(colour, np.array([30, 24, 20]) * (1 + 0.08 * fibre)[:, :, None], scorch)
    rough = 0.76 + 0.04 * fibre + 0.10 * pore - 0.26 * fat + 0.20 * scorch
    height = 0.000022 * fibre + 0.000018 * streak - 0.00007 * pore
    # The end of the stick: growth rings and the cracks of drying.
    y, x = np.meshgrid(np.arange(side, h) / h - 0.955, np.arange(w) / w - 0.5, indexing="ij")
    x, y = x * 0.028 / 0.030, y * 0.024 / 0.030
    out = np.hypot(x - 0.004, y + 0.003)
    ring = 0.5 + 0.5 * np.sin(out / 0.0021 * TAU + 2 * np.sin(3 * np.arctan2(y, x)))
    crack = np.exp(-((np.abs(np.sin(1.5 * np.arctan2(y, x) + 0.6)) * out / 0.0004) ** 2))
    tone = 0.80 + 0.16 * ring - 0.45 * crack
    colour[side:] = np.array([128, 100, 68]) * tone[:, :, None]
    rough[side:], height[side:] = 0.86, -0.00012 * crack
    return objects.chart(colour, np.round(40 * rough) / 40, height, pitch)


def mix(a, b, t):
    t = np.asarray(t)[..., None] if np.ndim(t) == 2 else t
    return a + (np.asarray(b, dtype=float) - a) * t


def wound(z, angle, seed=31):
    """How far the cloth reaches from the middle of the stick, and how far the
    fire has eaten it, up to one."""
    rows, around = len(z), len(angle)
    fold = objects.noise(seed, rows, around, (7, 2.2))
    lump = objects.noise(seed + 1, rows, around, (22, 26))
    fine = objects.noise(seed + 2, rows, around, (1.3, 1.3))
    high = [0, 0.006, 0.012, 0.019, 0.028, 0.053, 0.088, 0.123, 0.140, 0.150]
    base = np.interp((z - HEM) / TALL, high, [0.0170, 0.0205, 0.0202, 0.0205, 0.0240, 0.0272,
                                              0.0285, 0.0280, 0.0245, 0.0185])[:, None]  # fmt: skip
    if NEW:
        # Round and full, for nothing has burned away yet.
        base = base * (1 + 0.10 * ease(0.03, 0.08, z - HEM) + 0.10 * ease(0.12, 0.15, z - HEM))[:, None]
    if SPENT:
        base = np.interp(z - HEM, [0, 0.010, 0.030, 0.060, CROWN - HEM],
                         [0.0160, 0.0196, 0.0188, 0.0172, 0.0136])[:, None]  # fmt: skip
    # A strip as wide as three fingers goes up and round. Each turn covers a
    # part of the one before.
    turn = (z[:, None] / 0.0155 - angle[None] / TAU + 0.06 * lump) % 1
    strip = 0.0017 * (turn - ease(0.90, 1.0, turn))
    low, high = (HEM - 0.004, HEM + 0.020) if SPENT else (HEM + 0.056, HEM + 0.104)
    burnt = ease(low, high, z[:, None] + 0.010 * lump + 0.004 * fold) * (not NEW)
    # Charcoal shrinks and cracks across and along.
    a = objects.noise(seed + 3, rows, around, (6, 5))
    b = objects.noise(seed + 4, rows, around, (5, 7))
    crack = np.exp(-((a / 0.16) ** 2)) + 0.8 * np.exp(-((b / 0.13) ** 2))
    r = base + strip * (1 - 0.6 * burnt) + 0.0005 * fold * (1 - 0.5 * burnt) + 0.0009 * lump
    r += burnt * (0.0007 * fine - 0.0016 * np.clip(crack, 0, 1.2) + 0.0011 * a)
    return r, burnt, np.clip(crack, 0, 1) * burnt


def head():
    rows, around = 210, 132
    angle = np.arange(around) * TAU / around
    z = np.linspace(HEM, CROWN, rows)
    r, _, _ = wound(z, angle)
    # The crown has fallen in round the end of the stick. The hem closes on it.
    top = np.array([0.90, 0.74, 0.62, 0.50])
    dip = np.array([0.0010, 0.0002, -0.0040, -0.0090])
    foot = np.array([0.62, 0.78, 0.93])
    lift = np.array([0.0045, 0.0012, 0.0002])
    ragged = 0.0016 * objects.noise(41, 1, around, (6, 1)) + 0.0010 * objects.noise(42, 1, around, (2, 1))
    crown = 0.0022 * objects.noise(43, 1, around, (9, 1)) + 0.0012 * objects.noise(44, 1, around, (2, 1))
    crown = crown * (0.4 if NEW else 1.8 if SPENT else 1)
    height = np.concatenate([HEM + lift, z, CROWN + dip])
    radius = np.concatenate([foot[:, None] * r[:1], r, top[:, None] * r[-1:]])
    along = height[:, None] + ragged * (1 - ease(HEM, HEM + 0.012, height))[:, None]
    along = along + crown * ease(CROWN - 0.03, CROWN, height)[:, None]
    ring = np.stack([radius * np.cos(angle) + bow(height)[:, None], radius * np.sin(angle), along], axis=-1)
    uv = np.empty((len(height), around + 1, 2))
    uv[:, :, 0] = np.linspace(0, 1, around + 1)
    row = np.concatenate([[0.0, 0.004, 0.009], np.linspace(0.013, 0.955, rows), [0.965, 0.975, 0.985, 0.995]])
    uv[:, :, 1] = row[:, None]
    return objects.shell("Wound cloth", ring, uv)


def threads():
    """Loose ends of the cloth, most of them singed and curled."""
    rng = np.random.default_rng(1368)
    all_threads = []
    for k in range(110 if NEW else 70 if SPENT else 150):
        low = k < (20 if SPENT else 60)
        z = HEM + (0.002 + 0.006 * rng.random() if low else rng.uniform(0.006, 0.110) * TALL)
        angle = rng.random() * TAU
        r = np.interp(z - HEM, [0, 0.019, 0.053, 0.110],
                      [0.0160, 0.0188, 0.0174, 0.0130] if SPENT else [0.0168, 0.0200, 0.0272, 0.0285])  # fmt: skip
        out = np.array([np.cos(angle), np.sin(angle), 0.0])
        across = np.array([-out[1], out[0], 0.0])
        way = 0.55 * out + rng.uniform(-0.9, 0.9) * across + np.array([0, 0, rng.uniform(-1.0, 0.5)])
        way /= np.linalg.norm(way)
        curl = np.clip(rng.normal(size=3), -1.2, 1.2)
        length = rng.uniform(0.006, 0.021) * (0.6 if z > HEM + 0.068 else 1)
        thick = rng.uniform(0.00016, 0.00034)
        t = np.linspace(0, 1, 9)
        start = np.array([bow(z), 0, z]) + out * (r - 0.0012)
        path = start + length * (t[:, None] * way + 0.42 * t[:, None] ** 2 * curl
                                 + 0.10 * np.sin(5 * t)[:, None] * across)  # fmt: skip
        path[:, 2] -= 0.15 * length * t**2
        all_threads.append(tube(f"Thread {k}", path, thick * (1 - 0.55 * t), 5,
                                [angle / TAU, 0.013 + 0.942 * (z - HEM) / (CROWN - HEM)], 0.01))  # fmt: skip
    return all_threads


def tube(name, path, radius, around, at, reach):
    """A closed tube along a path. It takes its colour from one place of the
    chart and a little beyond."""
    step = np.gradient(path, axis=0)
    step /= np.linalg.norm(step, axis=1, keepdims=True)
    aside = np.cross(step, [0.31, 0.17, 0.93])
    aside /= np.linalg.norm(aside, axis=1, keepdims=True)
    up = np.cross(step, aside)
    q = np.arange(around) * TAU / around
    ring = path[:, None] + radius[:, None, None] * (np.cos(q)[None, :, None] * aside[:, None]
                                                    + np.sin(q)[None, :, None] * up[:, None])  # fmt: skip
    uv = np.empty((len(path), around + 1, 2))
    uv[:, :, 0] = at[0] + reach * np.linspace(0, 1, around + 1)
    uv[:, :, 1] = at[1] + reach * np.linspace(0, 1, len(path))[:, None]
    return objects.shell(name, ring, uv)


def cloth_chart():
    w, h = 256, 512
    z = HEM + (np.clip(np.arange(h) / h, 0.013, 0.955) - 0.013) / 0.942 * (CROWN - HEM)
    angle = np.arange(w) * TAU / w
    pitch = (TAU * 0.027 / w, (CROWN - HEM) / (0.942 * h))
    _, burnt, crack = wound(z, angle)
    fibre = objects.noise(51, h, w, (5, 0.8))
    cross = objects.noise(52, h, w, (0.8, 4))
    cloud = objects.noise(53, h, w, (22, 26))
    spot = np.clip(objects.noise(54, h, w, (2.2, 2.2)) - 0.9, 0, 1)
    linen = np.array([129, 101, 66]) * (1 + 0.10 * fibre + 0.08 * cross + 0.10 * cloud)[:, :, None]
    soaked = np.clip(0.62 + 0.30 * cloud, 0, 1)
    colour = mix(linen, [78, 54, 31], 0.75 * soaked)
    low, high = (HEM - 0.02, HEM + 0.01) if SPENT else (HEM + 0.022, HEM + 0.068)
    singed = ease(low, high, z[:, None] + 0.009 * cloud + 0.003 * fibre) * (not NEW)
    colour = mix(colour, [44, 32, 24], singed)
    coal = np.array([21, 19, 18]) * (1 + 0.14 * fibre + 0.10 * cross)[:, :, None]
    colour = mix(colour, coal, burnt)
    ash = (1.5 if SPENT else 1) * burnt * np.clip(0.75 * spot + 0.25 * np.clip(cross - 0.7, 0, 1) - 0.9 * crack, 0, 1)
    colour = mix(colour, [122, 117, 110], ash)
    rough = 0.62 - 0.24 * soaked * (1 - singed) + 0.30 * burnt + 0.05 * fibre
    height = (0.00007 * fibre + 0.00005 * cross) * (1 - 0.5 * burnt) - 0.00020 * crack
    return objects.chart(colour, np.round(40 * rough) / 40, height, pitch)


def cord():
    """Hemp cord, three times round and tied."""
    turns = np.linspace(0, 3.3, 230)
    angle = TAU * turns + 0.9
    z = HEM + 0.0085 + 0.0034 * turns + 0.0006 * np.sin(5 * angle)
    r = 0.0204 + 0.0008 * np.sin(2.3 * angle)
    path = np.stack([r * np.cos(angle) + bow(z), r * np.sin(angle), z], axis=-1)
    shells = [twisted("Cord", path, 0.00150)]
    knot = path[-1] * [1.03, 1.03, 1]
    out = knot * [1, 1, 0] / np.linalg.norm(knot[:2])
    across = np.array([-out[1], out[0], 0])
    t = np.linspace(0, 1, 60)[:, None]
    loop = knot + 0.0034 * (np.sin(TAU * t) * across + np.cos(TAU * t * 1.5) * [0, 0, 1]) + 0.0016 * out
    shells.append(twisted("Knot", loop, 0.00145))
    for way, length in ((0.8, 0.026), (-0.6, 0.017)):
        hang = knot + 0.0020 * out + length * (t * (0.35 * way * across + [0, 0, -0.85]) + 0.18 * np.sin(2.6 * t) * out)
        shells.append(twisted("End of the cord", hang, 0.00135))
    return shells


def twisted(name, path, radius):
    """Three strands show on its skin."""
    around = 12
    step = np.gradient(path, axis=0)
    far = np.append(0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1)))
    step /= np.linalg.norm(step, axis=1, keepdims=True)
    aside = np.cross(step, [0.05, 0.08, 1.0]) + 1e-6
    aside /= np.linalg.norm(aside, axis=1, keepdims=True)
    up = np.cross(step, aside)
    q = np.arange(around) * TAU / around
    strand = 1 + 0.16 * np.abs(np.cos(1.5 * (q[None] + far[:, None] / 0.0021)))
    r = radius * (strand - 0.06)[:, :, None]
    ring = path[:, None] + r * (np.cos(q)[None, :, None] * aside[:, None] + np.sin(q)[None, :, None] * up[:, None])
    uv = np.empty((len(path), around + 1, 2))
    uv[:, :, 0] = np.linspace(0, 1, around + 1)
    uv[:, :, 1] = (far / 0.012)[:, None]
    return objects.shell(name, ring, uv)


def cord_chart():
    w = h = 64
    fibre = objects.noise(61, h, w, (4, 0.8))
    colour = np.array([38, 32, 27] if SPENT else [94, 74, 47]) * (1 + 0.16 * fibre)[:, :, None]
    return objects.chart(colour, 0.70 + 0.05 * fibre, 0.00003 * fibre, (0.00015, 0.00019))


def drips():
    """Fat that ran down the stick and set."""
    rng = np.random.default_rng(9)
    shells = []
    for k, angle in enumerate(np.array([0.3, 0.9, 1.9, 2.4, 3.3, 4.0, 4.4, 5.2, 5.9])):
        length = [0.021, 0.052, 0.013, 0.034, 0.018, 0.063, 0.011, 0.027, 0.041][k]
        length *= 0.45 if NEW else 1
        t = np.linspace(0, 1, 34)
        z = HEM + 0.004 - (length + 0.004) * t
        side = angle + 0.10 * np.sin(3 * t + k)
        big = rng.uniform(0.0021, 0.0029)
        # A run gets thin behind the drop that made it.
        wide = big * (0.62 - 0.22 * ease(0.1, 0.6, t) + 0.60 * ease(0.62, 0.90, t))
        wide = wide * np.sqrt(np.clip(1 - ((t - 0.9) / 0.102).clip(0, 1) ** 2, 0.02, 1))
        path = np.stack([on_wood(a, np.array([b]), -0.30 * c)[0] for a, b, c in zip(z, side, wide)])
        shells.append(tube(f"Drip {k}", path, wide, 14, [0.07 * k, 0.1], 0.3))
    return shells


def drip_chart():
    w = h = 64
    cloud = objects.noise(71, h, w, (9, 9))
    colour = np.array([143, 104, 56]) * (1 + 0.10 * cloud)[:, :, None]
    return objects.chart(colour, 0.24 + 0.03 * cloud, 0.00001 * cloud, (0.0004, 0.0004))


if __name__ == "__main__":
    stick, cloth = shaft(), head()
    wood = objects.volume(*stick)
    wound_on = objects.volume(*cloth) - wood * (END - HEM) / (END - BUTT)
    print(f"{wood * WOOD:.3f} kg of wood and {wound_on * CLOTH:.3f} kg of cloth and fat")
    parts = [
        ("wood", shaft_chart(), objects.tidy([stick])),
        ("other", cloth_chart(), objects.tidy([cloth, *threads()])),
        ("straw", cord_chart(), objects.tidy(cord())),
    ]
    if not SPENT:
        parts.append(("ceramic", drip_chart(), objects.tidy(drips())))
    objects.write(Path(sys.argv[-1]), parts)
