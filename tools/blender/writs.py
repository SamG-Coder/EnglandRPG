"""Parchment and wax for the living village: a pardon with the great seal, open
and rolled up, a list, and two seals over the edge of a barn door.

    blender.exe -b --factory-startup -P tools/blender/writs.py -- [NAME ...] fixtures/life

  sheet        a pardon that hangs open. The origin is the middle of its upper
               edge, where it is held, the writing looks to -Y and the seal hangs
               below it
  sheet-roll   the same rolled up. The origin is the middle of the roll, +Z runs
               along it, and the seal hangs beside it at +X, towards -Z
  list         a narrow sheet with a few lines. The origin is the middle of its
               upper edge and the writing looks to -Y
  seal-king    a strip of parchment with red wax that lies on the plane Y = 0 and
               is seen from -Y. It runs along X, and the origin is its middle
  seal-church  the same in green wax with a pointed seal

All of them share one chart. The words are the usual ones of such letters, in
the order that they had, and too small to be read from where people stand.
Measures and sources stand in docs/history/story-things.md.
"""
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import farm_wood as wood  # noqa: E402
import objects  # noqa: E402
from farm_wood import TAU  # noqa: E402
from hewn import ease, mix  # noqa: E402

WIDE, HIGH = 1024, 512  # texels of the chart
#: Fields of the chart: first column and row, size, and metres of one texel.
FACE = (0, 0, 600, 304, 0.0005)
SKIN = (0, 312, 360, 200, 0.0005)
WAX = (368, 312, 232, 200, 0.0004)
GREAT = (608, 0, 232, 232, 0.0005)
LIST = (848, 0, 176, 344, 0.0006)
ROUND = (608, 240, 104, 104, 0.0004)
POINTED = (720, 240, 104, 136, 0.0004)
FINE = 3  # so many times finer the pen draws

FORMULA = (
    "Edwardus dei gratia Rex Anglie Dominus Hibernie et Aquitannie omnibus ballivis et fidelibus suis ad quos "
    "presentes littere pervenerint salutem Sciatis quod de gratia nostra speciali et pro bono servitio quod "
    "Stephanus de Dugelby sagittarius nobis in partibus Vasconie et Ispannie in comitiva carissimi primogeniti "
    "nostri Edwardi principis Aquitannie et Wallie impendit pardonavimus ei sectam pacis nostre que ad nos "
    "versus ipsum pertinet pro omnimodis homicidiis feloniis roberiis latrociniis raptibus mulierum et "
    "transgressionibus conspirationibus confederationibus manutenentiis et extorsionibus quibuscumque per ipsum in "
    "regno nostro Anglie ante vicesimum diem Septembris anno regni nostri Anglie "
    "quadragesimo factis sive perpetratis unde indictatus rettatus vel appellatus existit ac etiam utlagarias si "
    "que in ipsum hiis occasionibus fuerint promulgate et firmam pacem nostram ei inde concedimus Ita tamen quod "
    "stet recto in curia nostra si quis versus eum loqui voluerit de homicidiis feloniis et transgressionibus "
    "supradictis In cuius rei testimonium has litteras nostras fieri fecimus patentes Teste me ipso apud "
    "Westmonasterium octavo die Novembris anno regni nostri Anglie quadragesimo primo per breve de privato sigillo"
)
ENTRIES = (
    "Compotus bladi in grangia", "de frumento garbe xl xviij", "de ordeo garbe lx xij", "de avenis garbe xxx", "de pisis carectate iij",
    "de siligine garbe ix", "Summa garbarum clxvij", "", "de foeno carectate ij", "de stramine nichil", "Item furce ij", "Item una scala",
)  # fmt: skip

#: Each letter as the pen goes, in heights of a small one, and how far it moves on.
LOOP = ((0.15, 1.5), (0.45, 1.75), (0.30, 2.0), (0.15, 1.75), (0.17, 0.9))
PEN = {
    "a": (0.80, ((0.62, 1.2), (0.22, 1.15), (0.10, 0.4), (0.22, 0.0), (0.60, 0.25), (0.62, 1.2), (0.64, 0.1), (0.80, 0.05)), ((0.12, 0.62), (0.60, 0.66))),
    "b": (0.80, (*LOOP, (0.17, 0.1), (0.50, 0.0), (0.70, 0.5), (0.45, 1.0), (0.18, 0.8))),
    "c": (0.62, ((0.58, 0.88), (0.35, 1.02), (0.12, 0.55), (0.28, 0.0), (0.62, 0.15))),
    "d": (0.78, ((0.45, 0.98), (0.12, 0.6), (0.26, 0.0), (0.62, 0.3), (0.58, 1.1), (0.22, 1.9), (0.55, 1.85), (0.62, 1.1))),
    "e": (0.62, ((0.14, 0.50), (0.52, 0.72), (0.32, 1.02), (0.10, 0.45), (0.30, 0.0), (0.62, 0.15))),
    "f": (0.60, ((0.05, -0.85), (0.25, 0.4), (0.34, 1.6), (0.60, 2.0), (0.80, 1.8)), ((0.05, 0.95), (0.62, 1.0))),
    "g": (0.76, ((0.60, 1.0), (0.18, 0.95), (0.14, 0.40), (0.56, 0.35), (0.60, 1.0), (0.66, -0.2), (0.35, -0.7), (0.05, -0.45), (0.50, -0.1))),
    "h": (0.80, (*LOOP, (0.18, 0.0)), ((0.18, 0.75), (0.50, 1.0), (0.66, 0.5), (0.45, -0.5))),
    "i": (0.42, ((0.08, 0.85), (0.20, 1.0), (0.20, 0.1), (0.42, 0.05))),
    "l": (0.44, (*LOOP, (0.18, 0.1), (0.44, 0.05))),
    "m": (1.30, ((0.06, 0.85), (0.18, 1.0), (0.18, 0.0)), ((0.18, 0.75), (0.56, 1.0), (0.58, 0.0)), ((0.58, 0.75), (0.98, 1.0), (1.00, 0.1), (1.30, 0.05))),
    "n": (0.90, ((0.06, 0.85), (0.18, 1.0), (0.18, 0.0)), ((0.18, 0.75), (0.56, 1.0), (0.60, 0.1), (0.90, 0.05))),
    "o": (0.72, ((0.35, 1.0), (0.10, 0.5), (0.35, 0.0), (0.62, 0.5), (0.35, 1.0))),
    "p": (0.80, ((0.08, 0.85), (0.20, 1.0), (0.16, -0.9)), ((0.18, 0.80), (0.52, 1.0), (0.70, 0.5), (0.45, 0.0), (0.18, 0.1))),
    "q": (0.78, ((0.60, 0.95), (0.25, 1.0), (0.10, 0.45), (0.28, 0.0), (0.60, 0.3)), ((0.62, 1.0), (0.60, -0.9))),
    "r": (0.58, ((0.06, 0.85), (0.20, 1.0), (0.12, -0.55)), ((0.18, 0.55), (0.42, 1.0), (0.58, 0.88))),
    "s": (0.52, ((0.02, -0.75), (0.20, 0.5), (0.28, 1.6), (0.52, 2.0), (0.70, 1.8))),
    "t": (0.52, ((0.24, 1.35), (0.20, 0.15), (0.48, 0.05)), ((0.02, 0.95), (0.52, 1.0))),
    "u": (0.88, ((0.06, 0.9), (0.18, 1.0), (0.20, 0.08), (0.55, 0.2)), ((0.56, 1.0), (0.58, 0.1), (0.88, 0.05))),
    "v": (0.76, ((0.02, 1.5), (0.18, 1.0), (0.26, 0.0), (0.62, 0.4), (0.50, 1.05), (0.24, 0.8))),
    "x": (0.70, ((0.10, 1.0), (0.60, 0.0)), ((0.62, 1.0), (0.30, 0.2), (0.02, -0.55))),
}
PEN["j"] = (0.46, ((0.08, 0.85), (0.22, 1.0), (0.20, 0.0), (0.02, -0.7)))
PEN["w"] = (1.25, (*PEN["v"][1],), tuple((x + 0.45, y) for x, y in PEN["v"][1]))
PEN["y"] = PEN["v"]
#: Capitals for the ring of a seal, one unit high.
CUT = {
    "A": (((0, 0), (0.35, 1), (0.7, 0)), ((0.15, 0.4), (0.55, 0.4)), ((0.2, 1), (0.5, 1))),
    "B": (((0, 0), (0, 1), (0.5, 0.9), (0.45, 0.55), (0, 0.5), (0.6, 0.4), (0.55, 0.05), (0, 0)),),
    "C": (((0.6, 0.85), (0.3, 1), (0, 0.5), (0.3, 0), (0.6, 0.15)),), "D": (((0, 0), (0, 1), (0.45, 0.9), (0.6, 0.5), (0.45, 0.1), (0, 0)),),
    "E": (((0.6, 0.9), (0.2, 1), (0, 0.5), (0.2, 0), (0.6, 0.1)), ((0, 0.5), (0.5, 0.5))), "G": (((0.6, 0.85), (0.3, 1), (0, 0.5), (0.3, 0), (0.6, 0.1), (0.6, 0.45)),),
    "H": (((0, 0), (0, 1)), ((0, 0.5), (0.5, 0.55), (0.55, 0))), "I": (((0.15, 0), (0.15, 1)),), "L": (((0, 1), (0, 0), (0.5, 0.05)),),
    "M": (((0, 0), (0.1, 1), (0.35, 0.2), (0.6, 1), (0.7, 0)),), "N": (((0, 0), (0, 1), (0.5, 0), (0.5, 1)),), "O": (((0.3, 1), (0, 0.5), (0.3, 0), (0.6, 0.5), (0.3, 1)),),
    "Q": (((0.3, 1), (0, 0.5), (0.3, 0), (0.6, 0.5), (0.3, 1)), ((0.35, 0.25), (0.65, -0.1))), "R": (((0, 0), (0, 1), (0.5, 0.85), (0.4, 0.55), (0, 0.5), (0.55, 0)),),
    "S": (((0.5, 0.9), (0.2, 1), (0.05, 0.7), (0.5, 0.35), (0.3, 0), (0, 0.1)),), "T": (((0, 1), (0.6, 1)), ((0.3, 1), (0.3, 0))), "V": (((0, 1), (0.3, 0), (0.6, 1)),),
    "W": (((0, 1), (0.2, 0), (0.4, 0.8), (0.6, 0), (0.8, 1)),), "X": (((0, 0), (0.6, 1)), ((0, 1), (0.6, 0))), "P": (((0, 0), (0, 1), (0.5, 0.85), (0.45, 0.5), (0, 0.45)),),
    "+": (((0.3, 0.1), (0.3, 0.9)), ((0, 0.5), (0.6, 0.5))), "F": (((0.6, 1), (0, 1), (0, 0)), ((0, 0.5), (0.4, 0.5))),
}  # fmt: skip


# What the pen and the graver leave


def soft(field, sigma):
    h, w = field.shape
    y, x = np.meshgrid(np.fft.fftfreq(h), np.fft.fftfreq(w), indexing="ij")
    return np.fft.ifft2(np.fft.fft2(field) * np.exp(-2 * (np.pi * sigma) ** 2 * (x**2 + y**2))).real


class Plate:
    """Lines on a field, in texels from its upper left corner, drawn finer than it is."""

    def __init__(self, w, h, times=FINE):
        self.times, self.field = times, np.zeros((h * times, w * times))

    def line(self, points, much=1.0):
        p = np.asarray(points, dtype=float) * self.times
        parts = []
        for a, b in zip(p[:-1], p[1:], strict=True):
            n = max(2, int(np.hypot(*(b - a)) / 0.35))
            parts.append(a + (b - a) * np.linspace(0, 1, n, endpoint=False)[:, None])
        p = np.concatenate(parts) - 0.5
        at = np.floor(p).astype(int)
        t = p - at
        h, w = self.field.shape
        for dx in (0, 1):
            for dy in (0, 1):
                x, y = at[:, 0] + dx, at[:, 1] + dy
                keep = (x >= 0) & (x < w) & (y >= 0) & (y < h)
                share = (t[:, 0] if dx else 1 - t[:, 0]) * (t[:, 1] if dy else 1 - t[:, 1])
                np.add.at(self.field, (y[keep], x[keep]), much * share[keep] * 0.35)

    def strength(self, sigma):
        """How dark it is at each texel, from 0 to 1. sigma is half a pen, in texels."""
        s = sigma * self.times
        wide = soft(self.field, s) * s * np.sqrt(TAU)
        t = self.times
        h, w = wide.shape
        return wide.reshape(h // t, t, w // t, t).mean(axis=(1, 3))


def smooth(points, n=4):
    """A bent line through a few places."""
    p = np.asarray(points, dtype=float)
    if len(p) < 3:
        return p
    q = np.concatenate([[2 * p[0] - p[1]], p, [2 * p[-1] - p[-2]]])
    t = np.linspace(0, 1, n, endpoint=False)[:, None]
    parts = [0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t**2 + (3 * b - a - 3 * c + d) * t**3)
             for a, b, c, d in zip(q[:-3], q[1:-2], q[2:-1], q[3:], strict=True)]  # fmt: skip
    return np.concatenate([*parts, p[-1:]])


def write(plate, rng, words, x, y, height, end=None, tall=1.0, wide=0.86):
    """One line of words from x on. It stops before end and gives back what is left."""
    words = list(words)
    base = y
    while words:
        word = words[0]
        letters = [(c, PEN.get(c.lower(), PEN["i"])) for c in word]
        # Most words are shortened, with a stroke above them.
        cut = len(word) > 6 and rng.random() < 0.40
        if cut:
            letters = letters[: max(4, len(letters) - rng.integers(2, 4))]
        long = sum(pen[0] for _, pen in letters) * height * wide
        if end is not None and x + long > end:
            break
        ink = rng.uniform(0.78, 1.12)
        start = x
        for k, (c, (go, *strokes)) in enumerate(letters):
            size = height * (1.55 if c.isupper() else 1.0)
            wobble = rng.normal(0, 0.05 * height, 2)
            for stroke in strokes:
                p = np.array(stroke) * [wide, 1.0]
                p[:, 1] = np.where(p[:, 1] > 1.25, 1.25 + (p[:, 1] - 1.25) * tall, p[:, 1])
                p = smooth(p) * size
                plate.line(np.stack([x + p[:, 0] + 0.10 * p[:, 1] + wobble[0], base - p[:, 1] + wobble[1]], axis=1), ink)
                if c.isupper():
                    plate.line(np.stack([x + p[:, 0] + 0.10 * p[:, 1] + 0.16 * size, base - p[:, 1]], axis=1), 0.7 * ink)
            x += go * wide * size * rng.uniform(0.95, 1.06)
            if cut and k == len(letters) - 1:
                t = np.linspace(0, 1, 5)
                plate.line(np.stack([start + (x - start) * (0.35 + 0.6 * t), base - height * (1.45 + 0.22 * np.sin(np.pi * t))], axis=1), 0.8 * ink)
        x += height * wide * rng.uniform(0.80, 1.05)
        base = y + rng.normal(0, 0.035 * height)
        words.pop(0)
    return words


def parchment(seed, h, w, pitch, yellow=0.0):
    """Sheepskin that was scraped and has been carried about."""
    cloud, small = objects.noise(seed, h, w, (46, 40)), objects.noise(seed + 1, h, w, (9, 9))
    fine, pore = objects.noise(seed + 2, h, w, (0.8, 0.8)), np.clip(objects.noise(seed + 3, h, w, (0.9, 0.9)) - 1.9, 0, 1)
    vein = np.exp(-((np.abs(objects.noise(seed + 4, h, w, (26, 14))) / 0.045) ** 2))
    colour = mix([210, 191, 153], [194, 167, 120], np.full((h, w), yellow))
    colour = colour * (1 + 0.040 * cloud + 0.022 * small + 0.014 * fine - 0.05 * vein - 0.10 * pore)[..., None]
    colour = mix(colour, [168, 138, 96], 0.30 * ease(0.9, 2.4, cloud + 0.5 * small))
    height = 0.00016 * small + 0.00001 * fine + 0.00005 * vein
    return colour, 0.62 + 0.03 * fine + 0.03 * cloud, height


INK = np.array([52, 37, 28])


def inked(ground, dark):
    colour, rough, height = ground
    dark = np.clip(dark, 0, 1)
    # Old ink of oak galls goes brown where the pen was dry.
    line = mix(np.ones((*dark.shape, 3)) * [104, 74, 50], INK, ease(0.2, 0.8, dark))
    return mix(colour, line, np.clip(1.25 * dark, 0, 0.94)), rough - 0.06 * dark, height


def pardon_face():
    x, y, w, h, pitch = FACE
    rng, plate = np.random.default_rng(801), Plate(w, h)
    small = 0.0025 / pitch
    words = FORMULA.split()
    # A tall first letter and longer strokes in the first line.
    for dx in (0, 1.2, 2.4):
        plate.line(smooth([(40 + dx, 33), (27 + dx, 28), (24 + dx, 17), (33 + dx, 9), (45 + dx, 12)]), 1.0)
        plate.line([(26 + dx, 21 + 0.3 * dx), (42 + dx, 20 + 0.3 * dx)], 0.9)
    words = write(plate, rng, words, 47, 32, 1.12 * small, w - 26, 2.1, 1.05)
    row = 32 + 0.0094 / pitch
    while words and row < h - 52:
        words = write(plate, rng, words, 26 + rng.uniform(-1, 1), row, small, w - 24, wide=1.05)
        row += 0.0091 / pitch
    dark = plate.strength(0.30)
    if words:
        raise ValueError(f"{len(words)} words of the pardon are left over")
    return inked(parchment(811, h, w, pitch, 0.25), dark), pitch


def list_face():
    x, y, w, h, pitch = LIST
    rng, plate = np.random.default_rng(821), Plate(w, h)
    row = 30
    for k, line in enumerate(ENTRIES):
        # The number stands at the right edge, in a column of its own.
        head, _, number = line.rpartition(" ")
        if k in (0, 6):
            head, number = line, ""
        write(plate, rng, (head or line).split(), 14 + (0 if k in (0, 6) else 9), row, 0.0030 / pitch)
        if number and head:
            write(plate, rng, [number], 128, row, 0.0030 / pitch)
        row += (0.0122 if k else 0.0165) / pitch
    return inked(parchment(831, h, w, pitch, 0.35), plate.strength(0.30)), pitch


def plain():
    x, y, w, h, pitch = SKIN
    return parchment(841, h, w, pitch, 0.9), pitch


def wax_look(h, w, seed, relief, pitch):
    """Beeswax with resin. relief is in metres. Its colour is put on the shapes."""
    fine, cloud = objects.noise(seed, h, w, (1.2, 1.2)), objects.noise(seed + 1, h, w, (14, 14))
    grit = np.clip(objects.noise(seed + 2, h, w, (0.9, 0.9)) - 2.0, 0, 1)
    low = np.clip(-(relief - soft(relief, 4)) / 0.0006, -1, 1)
    # Dirt lies in what is deep, and what stands out is rubbed.
    tone = 1 + 0.035 * cloud + 0.015 * fine - 0.20 * grit - 0.20 * np.maximum(low, 0) + 0.09 * np.maximum(-low, 0)
    return np.array([205, 205, 205]) * tone[..., None], 0.52 + 0.05 * cloud + 0.10 * np.maximum(low, 0), relief + 0.00002 * fine


def wax():
    x, y, w, h, pitch = WAX
    lumps = 0.00022 * objects.noise(851, h, w, (12, 12)) + 0.00007 * objects.noise(852, h, w, (4, 4))
    # Whorls of the fingers that pressed it.
    v, u = np.mgrid[0:h, 0:w]
    for cx, cy, r in ((60, 60, 26), (150, 130, 30), (190, 40, 24), (70, 150, 28)):
        d = np.hypot(u - cx, 1.3 * (v - cy))
        lumps += 0.00002 * np.sin(1.15 * d + 0.6 * np.sin(0.2 * u)) * ease(r, 0.6 * r, d)
    return wax_look(h, w, 855, lumps, pitch), pitch


def ring_of(words, plate, radius, height, middle, start=0.5 * np.pi, share=1.0, tall=1.0):
    """Letters round the edge, read from outside with the first at the top."""
    count = len(words)
    for k, c in enumerate(words):
        if c not in CUT:
            continue
        turn = start - TAU * share * k / count
        out, ahead = np.array([np.cos(turn), np.sin(turn) * tall]), np.array([np.sin(turn), -np.cos(turn) * tall])
        for stroke in CUT[c]:
            p = np.array(stroke)
            at = np.outer(p[:, 0] - 0.3, ahead) * height * 0.95 + (radius + (p[:, 1] - 0.5) * height)[:, None] * out
            plate.line(np.stack([middle[0] + at[:, 0], middle[1] - at[:, 1]], axis=1))


def circle(radius, count=120, tall=1.0, start=0.0, end=TAU):
    a = np.linspace(start, end, count)
    return np.stack([radius * np.cos(a), tall * radius * np.sin(a)], axis=1)


def great_relief():
    """The king on his throne under a canopy with a shield on either side. Only the
    general form of such a seal, drawn anew."""
    x, y, w, h, pitch = GREAT
    size = 0.5 * w - 2
    middle = np.array([0.5 * w, 0.5 * h])
    put = lambda plate, p, much=1.0: plate.line(middle + np.array(p) * [size, -size], much)
    v, u = (np.mgrid[0:h, 0:w] + 0.5)
    u, v = (u - middle[0]) / size, -(v - middle[1]) / size
    far = np.hypot(u, v)
    relief = np.zeros((h, w))
    bump = lambda cx, cy, a, b, power=2.0: np.sqrt(np.clip(1 - (np.abs((u - cx) / a) ** power + np.abs((v - cy) / b) ** power), 0, 1))
    # A net of small flowers behind him.
    net = np.cos(26 * (u + v)) * np.cos(26 * (u - v))
    relief += 0.00010 * ease(0.2, 0.9, net) * (far < 0.79)
    # The throne, his robe, his body and his head.
    throne = ease(0.35, 0.33, np.abs(u)) * ease(0.17, 0.15, v) * ease(-0.62, -0.60, v)
    relief += 0.0007 * throne
    robe = np.clip(1 - (np.abs(u) / (0.13 + 0.16 * ease(0.05, -0.62, v))) ** 2, 0, 1) * ease(-0.64, -0.60, v) * ease(0.30, 0.10, v)
    folds = 1 + 0.35 * np.cos(38 * u + 5 * v) * ease(0.0, -0.35, v)
    relief = np.maximum(relief, 0.0024 * np.sqrt(robe) * folds)
    relief = np.maximum(relief, 0.0026 * bump(0, 0.16, 0.135, 0.20))
    for way in (-1, 1):
        relief = np.maximum(relief, 0.0027 * bump(way * 0.105, -0.17, 0.075, 0.075))  # knees
        relief = np.maximum(relief, 0.0020 * bump(way * 0.17, 0.12, 0.060, 0.13))  # arms
        relief = np.maximum(relief, 0.0016 * bump(way * 0.075, -0.66, 0.055, 0.045))  # feet
        # Shields hang in the tracery on both sides.
        sx, sy = way * 0.565, 0.02
        shield = (np.abs(u - sx) < 0.115 * np.sqrt(np.clip(1 - np.clip((sy + 0.02 - v) / 0.19, 0, 1) ** 2.2, 0, 1))) & (v < sy + 0.13) & (v > sy - 0.17)
        relief = np.maximum(relief, 0.0013 * np.clip(soft(shield.astype(float), 1.0), 0, 1))
        for ex, ey in ((-0.055, 0.075), (0.055, 0.075), (-0.05, -0.02), (0.05, -0.02)):
            relief += 0.0004 * bump(sx + ex, sy + ey, 0.030, 0.026) * (1 if ex * ey > 0 else 0.6)
        # Beasts that sit at his feet.
        relief = np.maximum(relief, 0.0015 * bump(way * 0.30, -0.66, 0.11, 0.050))
        relief = np.maximum(relief, 0.0018 * bump(way * 0.385, -0.615, 0.040, 0.042))
    relief = np.maximum(relief, 0.0032 * bump(0, 0.435, 0.066, 0.082))
    relief = np.maximum(relief, 0.0020 * bump(0, 0.355, 0.050, 0.050))
    # Orb and sceptre, crown, canopy and the lines round it.
    relief = np.maximum(relief, 0.0026 * bump(0.245, 0.185, 0.045, 0.045))
    lines, thin = Plate(w, h, 2), Plate(w, h, 2)
    put(lines, [(-0.235, 0.00), (-0.245, 0.50)])
    put(lines, [(0.245, 0.22), (0.245, 0.33)])
    put(lines, [(0.215, 0.29), (0.275, 0.29)])
    put(lines, [(-0.075, 0.50), (0.075, 0.50)])
    for k in (-0.07, 0.0, 0.07):
        put(lines, [(k, 0.50), (k * 1.15, 0.585)])
    for way in (-1, 1):
        for a in (0.40, 0.73):
            put(lines, [(way * a, -0.44 if a > 0.6 else -0.62), (way * a, 0.36 if a > 0.6 else 0.60)])
            put(lines, [(way * a - 0.025, 0.42 if a < 0.6 else 0.26), (way * a, 0.70 if a < 0.6 else 0.40), (way * a + 0.025, 0.42 if a < 0.6 else 0.26)])
        put(lines, smooth([(way * 0.40, 0.18), (way * 0.44, 0.27), (way * 0.565, 0.38), (way * 0.69, 0.27), (way * 0.73, 0.18)], 8))
        put(lines, [(way * 0.40, -0.19), (way * 0.73, -0.19)])
        put(thin, [(way * 0.42, -0.24), (way * 0.70, -0.40)])
        put(thin, [(way * 0.70, -0.24), (way * 0.42, -0.40)])
        put(thin, smooth([(way * 0.11, 0.05), (way * 0.02, -0.08), (way * 0.10, -0.24), (way * 0.03, -0.45), (way * 0.09, -0.60)], 6))
    put(lines, smooth([(-0.40, 0.40), (-0.30, 0.57), (0.0, 0.73), (0.30, 0.57), (0.40, 0.40)], 10))
    put(lines, smooth([(-0.26, 0.55), (-0.15, 0.62), (0.0, 0.79)], 6))
    put(lines, smooth([(0.26, 0.55), (0.15, 0.62), (0.0, 0.79)], 6))
    put(lines, [(-0.46, -0.72), (0.46, -0.72)])
    put(lines, circle(0.80, 200))
    put(lines, circle(0.955, 200))
    ring_of("+EDWARDVS:DEI:GRACIA:REX:ANGLIE:DOMINVS:HIBERNIE:ET:AQVITANNIE:", thin, 0.878 * size, 0.098 * size, middle)
    relief += 0.0011 * np.clip(lines.strength(0.9), 0, 1.2) + 0.0010 * np.clip(thin.strength(0.62), 0, 1.2)
    # Much handled, so that the highest is worn flat.
    relief = 0.0029 * np.tanh(relief / 0.0029)
    return relief * ease(1.0, 0.985, far), pitch


def round_relief():
    """A clerk's own seal: a bird above a branch and his name round it."""
    x, y, w, h, pitch = ROUND
    size, middle = 0.5 * w - 6, np.array([0.5 * w, 0.5 * h])
    v, u = (np.mgrid[0:h, 0:w] + 0.5)
    u, v = (u - middle[0]) / size, -(v - middle[1]) / size
    bump = lambda cx, cy, a, b: np.sqrt(np.clip(1 - (((u - cx) / a) ** 2 + ((v - cy) / b) ** 2), 0, 1))
    relief = 0.0009 * bump(-0.02, 0.02, 0.30, 0.20) + 0.0009 * bump(0.24, 0.24, 0.12, 0.11)
    lines = Plate(w, h)
    put = lambda p: lines.line(middle + np.array(p) * [size, -size])
    put([(-0.28, -0.02), (-0.52, -0.16)])
    put([(-0.26, 0.04), (-0.54, -0.06)])
    put([(0.33, 0.24), (0.48, 0.18)])
    put(smooth([(-0.22, 0.10), (0.0, -0.06), (0.14, 0.06)], 6))
    put([(-0.02, -0.17), (-0.02, -0.34)])
    put([(0.08, -0.17), (0.10, -0.34)])
    put(smooth([(-0.44, -0.44), (-0.1, -0.34), (0.42, -0.40)], 6))
    put(circle(0.66))
    put(circle(1.0))
    ring_of("+S:PETRI:DE:STAYNTON:CLERICI:".replace("Y", "I"), lines, 0.83 * size, 0.20 * size, middle)
    return 0.00085 * np.tanh((relief + 0.0008 * np.clip(lines.strength(0.62), 0, 1.2)) / 0.00085), pitch


def pointed_relief():
    """A saint under a canopy, below him a clerk on his knees."""
    x, y, w, h, pitch = POINTED
    size, middle = 0.5 * h - 6, np.array([0.5 * w, 0.5 * h])
    v, u = (np.mgrid[0:h, 0:w] + 0.5)
    u, v = (u - middle[0]) / size, -(v - middle[1]) / size
    bump = lambda cx, cy, a, b: np.sqrt(np.clip(1 - (((u - cx) / a) ** 2 + ((v - cy) / b) ** 2), 0, 1))
    relief = 0.0010 * np.maximum.reduce([bump(0, 0.10, 0.12, 0.34), bump(0, 0.44, 0.065, 0.085), bump(-0.03, -0.56, 0.09, 0.11), bump(-0.01, -0.43, 0.045, 0.05)])
    lines = Plate(w, h)
    put = lambda p: lines.line(middle + np.array(p) * [size, -size])
    put([(0.17, -0.18), (0.17, 0.55)])
    put(smooth([(0.17, 0.55), (0.24, 0.62), (0.21, 0.52)], 4))
    put([(-0.05, 0.53), (0.0, 0.66), (0.05, 0.53)])
    put([(-0.30, -0.28), (0.30, -0.28)])
    for way in (-1, 1):
        put([(way * 0.27, -0.28), (way * 0.27, 0.40)])
        put(smooth([(way * 0.27, 0.40), (way * 0.18, 0.62), (0.0, 0.76)], 6))
    a = np.linspace(-1, 1, 60)
    for share in (0.70, 1.0):
        for way in (-1, 1):
            put(np.stack([way * share * 0.62 * (1 - np.abs(a) ** 1.8), share * a], axis=1))
    # The letters follow the pointed edge.
    words = "S:OFFICIALIS:CVRIE:EBORACENSIS:"
    for k, c in enumerate(words):
        t = 1 - 2 * ((k + 0.7) / len(words) * 2 % 1)
        way = 1 if k < len(words) / 2 else -1
        t = t if way > 0 else -t
        at = np.array([way * 0.85 * 0.62 * (1 - abs(t * 0.96) ** 1.8), 0.85 * t])
        out = wood.unit(np.array([way * 1.0, 1.1 * t]))
        ahead = np.array([out[1], -out[0]])
        for stroke in CUT.get(c, ()):
            p = np.array(stroke)
            put(at + np.outer(p[:, 0] - 0.3, ahead) * 0.115 + np.outer(p[:, 1] - 0.5, out) * 0.125)
    return 0.00095 * np.tanh((relief + 0.0008 * np.clip(lines.strength(0.58), 0, 1.2)) / 0.00095), pitch


def atlas(reliefs):
    planes = [np.full((HIGH, WIDE, 4), 255, dtype=np.uint8) for _ in range(3)]
    fields = {FACE: pardon_face(), SKIN: plain(), WAX: wax(), LIST: list_face()}
    for k, (field, (relief, pitch)) in enumerate(reliefs.items()):
        fields[field] = wax_look(field[3], field[2], 861 + 5 * k, relief, pitch), pitch
    for (x, y, w, h, _), ((colour, rough, height), pitch) in fields.items():
        # Nothing comes round from the other edge into the slope of the first line.
        edged = objects.chart(np.pad(colour, ((4, 4), (4, 4), (0, 0)), mode="edge"), np.pad(rough, 4, mode="edge"), np.pad(height, 4, mode="edge"), (pitch, pitch))
        left, up = min(4, x), min(4, y)
        right, down = min(4, WIDE - x - w), min(4, HIGH - y - h)
        for plane, part in zip(planes, edged, strict=True):
            plane[y - up : y + h + down, x - left : x + w + right] = part[4 - up : 4 + h + down, 4 - left : 4 + w + right]
    for plane, step in zip(planes, (3, 4, 8), strict=True):
        plane[:, :, :3] = np.clip(np.round(plane[:, :, :3] / step) * step, 0, 255)
    return planes


def on(field, u, v):
    """The chart for metres from the upper left corner of a field."""
    x, y, w, h, pitch = field
    u, v = np.broadcast_arrays(np.asarray(u, dtype=float) / pitch, np.asarray(v, dtype=float) / pitch)
    if u.min() < -0.6 or v.min() < -0.6 or u.max() > w + 0.6 or v.max() > h + 0.6:
        raise ValueError(f"{u.min():.0f} to {u.max():.0f} by {v.min():.0f} to {v.max():.0f} is not in {w} by {h}")
    return np.stack([(x + np.clip(u, 0.5, w - 0.5)) / WIDE, (y + np.clip(v, 0.5, h - 0.5)) / HIGH], axis=-1)


def over(field, u, v, at=(0.0, 0.0)):
    """Metres on a field that is too small: it goes there and back."""
    _, _, w, h, pitch = field
    fold = lambda value, size: size * (1 - np.abs((np.asarray(value, dtype=float) / size) % 2 - 1))
    return on(field, *np.broadcast_arrays(fold(np.asarray(u) + at[0], w * pitch), fold(np.asarray(v) + at[1], h * pitch)))


# Shapes


def skinned(rows, front_uv, back_uv, thick=0.00036, tint=(1.0, 1.0, 1.0), back_tint=(1.0, 1.0, 1.0)):
    """A sheet of parchment. rows (n, m, 3) are the places on its face, seen with the
    first column at the left and the first row at the top."""
    p = np.asarray(rows, dtype=float)
    out = wood.unit(np.cross(np.gradient(p, axis=1), -np.gradient(p, axis=0)))
    front, back = p + 0.5 * thick * out, p - 0.5 * thick * out
    ring = np.concatenate([front, back[:, ::-1]], axis=1)
    uv = np.concatenate([front_uv, back_uv[:, ::-1]], axis=1)
    ring, uv = np.concatenate([ring, ring[:, :1]], axis=1), np.concatenate([uv, uv[:, :1]], axis=1)
    shells = wood.skin(ring, uv, 1.0, 1.0, (False, False), closed=False)
    m = p.shape[1]
    colours = np.ones((*ring.shape[:2], 3))
    colours[:, :m] = np.broadcast_to(tint, p.shape)
    colours[:, m : 2 * m] = np.broadcast_to(back_tint, p.shape)[:, ::-1]
    colours[:, -1] = colours[:, 0]
    shells[0][0][:, 8:11] = colours.reshape(-1, 3)
    # Upper and lower edge, one strip each.
    for row, way in ((0, 1), (-1, -1)):
        edge = np.stack([front[row], back[row]][::way])
        strip = wood.skin(edge, np.repeat(back_uv[row][None], 2, axis=0), 1.0, 0.8, (False, False), closed=False)
        shells += strip
    return shells


def profile(points, step):
    """A soft line of (y, z) with its length."""
    p = smooth(points, 24)
    run = np.append(0, np.cumsum(np.hypot(*np.diff(p, axis=0).T)))
    at = np.linspace(0, run[-1], int(run[-1] / step) + 1)
    return np.stack([np.interp(at, run, p[:, i]) for i in range(2)], axis=1), at


NATURAL, RED, GREEN = np.array([0.74, 0.43, 0.150]), np.array([0.31, 0.040, 0.027]), np.array([0.056, 0.108, 0.045])


def seal_disc(relief, field, radius, thick, colour, middle, turn=0.0, rows=46, around=132, back=0.0055, seed=871):
    """A cake of wax with a print on its face, which looks to -Y."""
    height, pitch = relief
    h, w = height.shape
    q = np.arange(around) * TAU / around
    far = radius * np.sqrt(np.linspace(0, 1, rows)) ** 1.15
    far[0] = 1e-5
    u, v = far[:, None] * np.cos(q), far[:, None] * np.sin(q)
    at = lambda f, a, b: f[np.clip((0.5 * h - b / pitch).astype(int), 0, h - 1), np.clip((0.5 * w + a / pitch).astype(int), 0, w - 1)]
    wide = soft(height, 1.6)
    face = -(0.5 * thick + at(wide, u, v) * ease(radius, 0.97 * radius, far)[:, None])
    c, s = np.cos(turn), np.sin(turn)
    place = lambda a, y, b: np.stack([middle[0] + c * a - s * b, middle[1] + y, middle[2] + s * a + c * b], axis=-1)
    ring = np.append(q, TAU)
    uv = on(field, 0.5 * w * pitch + far[:, None] * np.cos(ring), 0.5 * h * pitch - far[:, None] * np.sin(ring))
    shells = wood.skin(place(u, face, v), uv, 1.0, 1.0, (False, False))
    # The rim swells over the print, and the back is as the hands left it.
    line = np.array([(1.0, -0.5), (1.004, -0.62), (1.02, -0.74), (1.05, -0.74), (1.085, -0.55), (1.098, -0.2), (1.09, 0.15), (1.05, 0.45), (0.95, 0.62), (0.75, 0.80), (0.45, 0.95), (0.18, 1.0), (0.0, 1.0)])
    line = smooth(line, 3)
    lump = objects.noise(seed, max(len(line), 16), around, (9, 3.5))[: len(line)]
    r = np.maximum(line[:, :1], 1e-4) * radius * (1 + 0.012 * lump * ease(1.0, 1.05, line[:, :1]))
    y = np.where(line[:, 1:] < 0, line[:, 1:] * thick, 0.5 * thick + (line[:, 1:] - 0.5) * (back + 0.0) * 2) + 0.0007 * lump * (line[:, 1:] > 0.4)
    rings = place(r * np.cos(q), y + 0 * q, r * np.sin(q))
    run = np.append(0, np.cumsum(np.linalg.norm(np.diff(line * [radius, thick], axis=0), axis=1)))
    uv = np.where(line[:, None, 1:] > 0.5, over(WAX, 0.045 + r[:, :1] * np.cos(ring), 0.04 + r[:, :1] * np.sin(ring)), over(WAX, radius * ring, run[:, None] + 0.004))
    # Where the chart goes on in another way the row is given twice.
    cut = int(np.argmax(line[:, 1] > 0.5))
    first = over(WAX, radius * ring, run[: cut + 1, None] + 0.004)
    rims = wood.skin(rings[: cut + 1], first, 1.0, 1.0, (False, False))
    rear = wood.skin(rings[cut:], uv[cut:], 1.0, 1.0, (False, False))
    for part in (shells, rims, rear):
        part[0][0][:, 8:11] = colour
    # Lighter where it is thin and rubbed.
    v = rims[0][0]
    v[:, 8:11] = colour * (1.0 + 0.10 * np.repeat(ease(0.98, 1.06, line[: cut + 1, 0]), around + 1))[:, None]
    # All three run the same way round.
    return [*shells, *rims, *rear]


def facing(shells, way):
    """Turns each skin whose face does not look where way says for its middle."""
    done = []
    for v, t in shells:
        a, b, c = (v[t[:, i], :3].astype(float) for i in range(3))
        flat, at = np.cross(b - a, c - a), (a + b + c) / 3
        if (flat * way(at)).sum() < 0:
            v[:, 4:7] *= -1
            t = t[:, ::-1]
        done.append((v, t))
    return done


def pendant(reliefs, middle, turn=0.0):
    """The great seal in natural wax."""
    middle = np.asarray(middle, dtype=float)
    return facing(seal_disc(reliefs[GREAT], GREAT, 0.0545, 0.0100, NATURAL, middle, turn), lambda at: at - middle)


def tag(points, wide=0.017, at=(0.02, 0.01)):
    """A strip of parchment along a line of (x, y, z)."""
    p = np.asarray(points, dtype=float)
    side = np.array([1.0, 0, 0])
    rows = p[:, None] + np.outer(np.linspace(-0.5, 0.5, 4) * wide, side)
    run = np.append(0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1)))
    uv = over(SKIN, np.linspace(0, wide, 4)[None], run[:, None], at)
    return skinned(rows, uv, uv, tint=(0.94, 0.90, 0.83), back_tint=(0.94, 0.90, 0.83))


SHEET_WIDE, SHEET_LONG, FOLD = 0.300, 0.152, 0.024


def sheet(reliefs):
    """The weight of the seal pulls it straight, but it has been rolled up for so
    long that it still bends, and its sides want to come forward."""
    line, run = profile([(0.0, 0.0), (0.004, -0.012), (0.0100, -0.045), (0.0115, -0.085), (0.0065, -0.125), (0.0, -SHEET_LONG + 0.001),
                         (-0.0014, -SHEET_LONG), (-0.0026, -SHEET_LONG + 0.0012), (-0.0012, -SHEET_LONG + 0.008), (0.0020, -SHEET_LONG + FOLD)], 0.0024)  # fmt: skip
    u = np.linspace(0, 1, 61)
    x = (u - 0.5) * SHEET_WIDE
    # The two ways of bending add up, and the corners have been creased.
    curl = -0.012 * np.abs(2 * u - 1) ** 3.2
    wave = 0.0011 * np.sin(9 * u + 0.6) + 0.0007 * np.sin(21 * u + 1.0)
    level = np.clip(-line[:, 1] / SHEET_LONG, 0, 1)
    p = np.empty((len(run), len(u), 3))
    p[..., 0] = x * (1 - 0.004 * np.abs(2 * u - 1) ** 2)
    p[..., 1] = line[:, :1] + curl * (0.35 + 0.65 * level[:, None]) + wave * (0.4 + level[:, None])
    p[..., 2] = line[:, 1:] - 0.0016 * np.cos(5 * u) * (1 - level[:, None])
    turned = np.interp(run, [SHEET_LONG + 0.0015, SHEET_LONG + 0.0040], [0, 1])
    face = on(FACE, (u * SHEET_WIDE)[None], np.minimum(run, SHEET_LONG)[:, None])
    back = over(SKIN, (u * SHEET_WIDE)[None], run[:, None], (0.03, 0.0))
    # It was folded twice across, and dirt has stayed in the folds.
    crease = sum(np.exp(-(((u - at) / 0.0035) ** 2)) for at in (0.335, 0.668))
    edge = np.maximum(np.exp(-((np.minimum(u, 1 - u) / 0.018) ** 2)) * np.ones((len(run), 1)), np.exp(-((run / 0.006) ** 2))[:, None])
    thumbs = np.exp(-(((run[:, None] - 0.012) / 0.020) ** 2) - ((x / 0.030) ** 2))
    dirt = np.clip(0.35 * crease + 0.40 * edge + 0.40 * thumbs, 0, 0.8)
    tint = mix(np.ones((*dirt.shape, 3)), [0.62, 0.50, 0.34], dirt)
    # The slit that the tag goes through.
    slit = np.exp(-((np.maximum(np.abs(x) - 0.010, 0) / 0.0015) ** 2)) * np.exp(-(((run[:, None] - SHEET_LONG - 0.0135) / 0.0016) ** 2)) * turned[:, None]
    behind = tint * (1 - 0.6 * slit)[..., None]
    shells = skinned(p, face, back, tint=tint, back_tint=behind)
    low = -SHEET_LONG
    seal = low - 0.034 - 0.0545
    for y, sway in ((-0.0035, -0.0020), (0.0010, 0.0024)):
        t = np.linspace(0, 1, 16)
        z = np.interp(t, [0, 1], [low + 0.0105 if y < 0 else low + 0.002, seal + 0.030])
        shells += tag(np.stack([0.0015 * np.sin(3 * t) + sway * 0.3, y * (1 - t) + 0.002 * t + sway * np.sin(np.pi * t), z], axis=1))
        t = np.linspace(0, 1, 8)
        shells += tag(np.stack([0.001 + sway * t, 0.002 + sway * t * 1.6, seal - 0.046 - (0.040 if y < 0 else 0.031) * t], axis=1), 0.0165)
    return shells + pendant(reliefs, (0.0, 0.002, seal), np.radians(-3.0))


def roll(reliefs):
    """The sheet rolled from its foot upwards, tied with a strip of itself."""
    long, turns = SHEET_WIDE, 2.7
    a = np.linspace(0, TAU * turns, 118)
    r = 0.0098 + 0.0032 * a / a[-1] + 0.0006 * np.sin(2 * a + 0.4) * a / a[-1]
    # The last edge stands off a little.
    r += 0.0022 * ease(TAU * (turns - 0.16), TAU * turns, a)
    z = np.concatenate([[-0.5], np.linspace(-0.49, 0.49, 15), [0.5]]) * long
    p = np.empty((len(a), len(z), 3))
    run = np.append(0, np.cumsum(np.hypot(np.diff(r * np.cos(a)), np.diff(r * np.sin(a)))))
    shape = 1 + 0.05 * np.sin(11 * z + 1)[None] * np.sin(a + 0.8)[:, None] - 0.05 * np.exp(-((z / 0.012) ** 2))[None]
    # Each turn has slipped along by a little.
    slip = 0.0035 * np.sin(1.3 * a)[:, None]
    p[..., 0], p[..., 1] = r[:, None] * np.cos(a)[:, None] * shape, r[:, None] * np.sin(a)[:, None] * shape
    p[..., 2] = z + slip
    uv = over(SKIN, (z + 0.5 * long)[None], run[:, None], (0.03, 0.0))
    face = on(FACE, (z + 0.5 * long)[None], np.linspace(0.150, 0.004, len(a))[:, None])
    edge = np.exp(-((np.minimum(z + 0.5 * long, 0.5 * long - z) / 0.006) ** 2)) + 0.6 * np.exp(-((z / 0.05) ** 2))
    tint = mix(np.ones((len(a), len(z), 3)), [0.62, 0.50, 0.34], np.clip(0.55 * edge + 0 * a[:, None], 0, 0.8))
    one = skinned(p, face, uv, tint=tint, back_tint=tint)
    v, t = one[0]
    # Its writing is inside.
    f = np.cross(v[t[:, 1], :3] - v[t[:, 0], :3], v[t[:, 2], :3] - v[t[:, 0], :3])
    column = np.arange(len(v)) % (2 * len(z) + 1)
    outside = (column[t] >= len(z)).all(axis=1) & (column[t] < 2 * len(z)).all(axis=1)
    if (f * v[t[:, 0], :3] * [1, 1, 0])[outside].sum() < 0:
        p = p[:, ::-1]
        one = skinned(p, face[:, ::-1], uv[:, ::-1], tint=tint[:, ::-1], back_tint=tint[:, ::-1])
    shells = one
    q = np.linspace(0, TAU * 1.12, 40)
    band = 0.0137 + 0.0008 * q / TAU
    ring = np.stack([band * np.cos(q + 0.4), band * np.sin(q + 0.4)], axis=1)
    side = np.linspace(-0.5, 0.5, 4) * 0.0075
    rows = np.stack([np.stack([np.full(4, x), np.full(4, y), side + 0.004 * np.sin(0.5 * w)], axis=1) for (x, y), w in zip(ring, q, strict=True)])
    strip = over(SKIN, (side + 0.02)[None], (0.0137 * q)[:, None], (0.05, 0.02))
    shells += skinned(rows, strip, strip, tint=(0.86, 0.78, 0.66), back_tint=(0.86, 0.78, 0.66))
    # The seal on its tag beside it.
    top, seal = np.array([0.0150, 0, -0.010]), np.array([0.0215, 0, -0.092])
    for sway in (-0.0012, 0.0014):
        t = np.linspace(0, 1, 14)
        line = np.stack([np.interp(t, [0, 0.12, 1], [0.0135, 0.0168, 0.0205]) + sway * np.sin(np.pi * t), 0 * t, top[2] + (seal[2] + 0.030 - top[2]) * t], axis=1)
        shells += turned_tag(line)
        t = np.linspace(0, 1, 7)
        shells += turned_tag(np.stack([0.0205 + sway * (1 + t), 0 * t, seal[2] - 0.046 - (0.036 if sway < 0 else 0.028) * t], axis=1))
    disc = pendant(reliefs, (0, 0, 0), np.radians(4))
    for v, _ in disc:
        for k in (0, 4):
            x, y = v[:, k].copy(), v[:, k + 1].copy()
            # What looked to -Y looks to +X, away from the roll.
            v[:, k], v[:, k + 1] = -y, x
        v[:, :3] += seal
    return shells + disc


def turned_tag(line, wide=0.0165):
    p = np.asarray(line, dtype=float)
    side = np.linspace(-0.5, 0.5, 4) * wide
    rows = p[:, None] + side[:, None] * np.array([0, 1.0, 0])
    run = np.append(0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1)))
    uv = over(SKIN, (side + 0.02)[None], run[:, None], (0.01, 0.03))
    return skinned(rows, uv, uv, tint=(0.94, 0.90, 0.83), back_tint=(0.94, 0.90, 0.83))


def entries(reliefs):
    """A narrow strip of parchment, cut with a knife along no ruler."""
    del reliefs
    wide, long = 0.102, 0.202
    line, run = profile([(-0.010, -0.0005), (-0.0035, -0.014), (0.0, -0.045), (0.0005, -0.100), (0.0, -0.150), (-0.004, -0.185), (-0.012, -0.200)], 0.004)
    run = run * long / run[-1]
    u = np.linspace(0, 1, 21)
    x = (u - 0.5) * wide
    p = np.empty((len(run), len(u), 3))
    p[..., 0] = x * (1 + 0.012 * np.sin(3.1 * run / long + 0.5))[:, None] + 0.0012 * np.sin(20 * run)[:, None]
    p[..., 1] = line[:, :1] - 0.0022 * np.abs(2 * u - 1) ** 2.5 + 0.0005 * np.sin(11 * u + 14 * run[:, None])
    p[..., 2] = line[:, 1:] + 0.0010 * np.sin(4 * u)
    face = on(LIST, (0.0018 + u * wide)[None], (0.002 + run)[:, None])
    back = over(SKIN, (u * wide)[None], run[:, None], (0.06, 0.01))
    edge = np.maximum(np.exp(-((np.minimum(u, 1 - u) * wide / 0.004) ** 2)) * np.ones((len(run), 1)), np.exp(-((np.minimum(run, long - run) / 0.005) ** 2))[:, None])
    tint = mix(np.ones((*edge.shape, 3)), [0.66, 0.54, 0.38], 0.5 * edge)
    return skinned(p, face, back, tint=tint, back_tint=tint)


def over_the_door(relief, field, shape, colour, long, wide, seed, slack=0.0010):
    """A strip over the gap between a door and its post, wax in its middle and a
    dab of it over either end. shape says how far the print and the lump go."""
    rng = np.random.default_rng(seed)
    u = np.linspace(0, 1, 49)
    x = (u - 0.5) * long
    low = -0.0008 - 0.0018 * (np.exp(-(((np.abs(x) - 0.46 * long) / 0.011) ** 2)) + 1.15 * np.exp(-((x / 0.026) ** 4)))
    lift = low - slack * np.exp(-(((np.abs(x) - 0.27 * long) / 0.018) ** 2)) 
    v = np.linspace(0, 1, 5)
    rows = np.empty((5, len(u), 3))
    drift = 0.0016 * np.sin(4.2 * u + rng.uniform(0, 6))
    rows[..., 0], rows[..., 1] = x, lift - 0.0004 * np.sin(np.pi * v)[:, None]
    rows[..., 2] = (0.5 - v)[:, None] * wide * (1 + 0.05 * np.sin(7 * u + 1)) + drift
    uv = over(SKIN, (u * long)[None], (v * wide)[:, None], (rng.uniform(0, 0.1), rng.uniform(0, 0.06)))
    wet = np.exp(-((x / 0.034) ** 2)) + np.exp(-(((np.abs(x) - 0.46 * long) / 0.014) ** 2))
    tint = mix(np.ones((5, len(u), 3)) * [0.97, 0.94, 0.88], [0.62, 0.50, 0.32], np.broadcast_to(np.clip(0.45 * wet, 0, 0.6), (5, len(u))))
    shells = skinned(rows, uv, uv, tint=tint, back_tint=tint)
    around = 96
    q = np.arange(around) * TAU / around
    height, pitch = relief
    h, w = height.shape
    half, tall, lump = shape
    # The edge of the print, round or pointed.
    if field is POINTED:
        s = np.sin(q)
        edge = np.stack([np.sign(np.cos(q)) * half * (1 - np.abs(s) ** 1.8) + 1e-6 * np.cos(q), tall * s], axis=1)
    else:
        edge = np.stack([half * np.cos(q), tall * np.sin(q)], axis=1)
    share = np.linspace(0, 1, 24)
    share[0] = 1e-4
    a, b = share[:, None] * edge[:, 0], share[:, None] * edge[:, 1]
    wide_relief = soft(height, 1.3)
    near = wide_relief[np.clip((0.5 * h - b / pitch).astype(int), 0, h - 1), np.clip((0.5 * w + a / pitch).astype(int), 0, w - 1)]
    floor = -0.0066
    face = floor - near * ease(1.0, 0.96, share)[:, None] + 0.0005 * (a / half) - 0.0004 * (b / tall)
    ring = np.append(np.arange(around), 0)
    uv = on(field, 0.5 * w * pitch + a[:, ring], 0.5 * h * pitch - b[:, ring])
    shells += tinted(wood.skin(np.stack([a, face, b], axis=-1), uv, 1.0, 1.0, (False, False)), colour)
    # The lump round it, which ran a little before it was cold.
    grow = 1 + 0.10 * np.interp(q, np.linspace(0, TAU, 9), [*(e := rng.normal(0, 1, 8)), e[0]])
    out = wood.unit(edge + 1e-9)
    steps = np.array([(0.0, floor), (0.06, floor - 0.0010), (0.22, floor - 0.0016), (0.45, floor - 0.0006), (0.70, floor + 0.0020), (0.90, floor + 0.0045), (1.0, 0.0)])
    steps = smooth(steps, 3)
    far = steps[:, :1] * lump * grow
    rings = np.stack([edge[:, 0] + far * out[:, 0], np.broadcast_to(steps[:, 1:], far.shape) + 0.0003 * objects.noise(seed + 1, 32, around, (4, 6))[: len(steps)] * (steps[:, :1] > 0.1), edge[:, 1] + far * out[:, 1]], axis=-1)
    uv = over(WAX, 0.05 + np.take(rings[..., 0], ring, axis=1), 0.04 + np.take(rings[..., 2], ring, axis=1))
    shells += tinted(wood.skin(rings, uv, 1.0, 1.0, (False, False)), colour)
    for way in (-1, 1):
        r = 0.0125 * (1 + 0.14 * np.interp(q, np.linspace(0, TAU, 8), [*(e := rng.normal(0, 1, 7)), e[0]]))
        s = np.array([0.02, 0.35, 0.62, 0.80, 0.93, 1.0])[:, None]
        y = -0.0068 * np.sqrt(np.clip(1 - s**2.6, 0, 1)) + 0.0003
        y = y + 0.0005 * s * (1 - s) * (np.sin(3 * q + way) + 0.6 * np.sin(5 * q + seed))
        rings = np.stack([way * 0.487 * long + s * r * np.cos(q), y + 0 * q, 0.002 * way + 1.12 * s * r * np.sin(q)], axis=-1)
        uv = over(WAX, 0.05 + np.take(rings[..., 0], ring, axis=1), 0.05 + np.take(rings[..., 2], ring, axis=1))
        shells += tinted(wood.skin(rings, uv, 1.0, 1.0, (False, False)), colour * 0.94)
    count = 1 + 2  # the strip and its two edges come first
    return shells[:count] + facing(shells[count:], lambda at: at * 0 + [0, -1.0, 0])


def tinted(shells, colour):
    for v, _ in shells:
        v[:, 8:11] = colour
    return shells


def king(reliefs):
    return over_the_door(reliefs[ROUND], ROUND, (0.0184, 0.0184, 0.0085), RED, 0.236, 0.026, 881)


def church(reliefs):
    return over_the_door(reliefs[POINTED], POINTED, (0.0152, 0.0244, 0.0080), GREEN, 0.212, 0.021, 891)


MODELS = {"sheet": sheet, "sheet-roll": roll, "list": entries, "seal-king": king, "seal-church": church}


def main():
    folder = Path(sys.argv[-1])
    reliefs = {GREAT: great_relief(), ROUND: round_relief(), POINTED: pointed_relief()}
    chart = atlas(reliefs)
    for name in [name for name in MODELS if name in sys.argv] or MODELS:
        objects.write(folder / f"{name}.bin", [("leather", chart, wood.packed(MODELS[name](reliefs)))])


if __name__ == "__main__":
    main()
