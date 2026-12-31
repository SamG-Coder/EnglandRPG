"""What carries a sword at his side: the scabbard that fits it, or a loop for a bare blade.

    blender.exe tools/blender/scabbard.py castile fixtures/life/scabbard.bin
    blender.exe tools/blender/scabbard.py durham fixtures/life/scabbard-durham.bin
    blender.exe tools/blender/scabbard.py forfeit fixtures/life/scabbard-forfeit.bin
    blender.exe tools/blender/scabbard.py long fixtures/life/scabbard-long.bin
    blender.exe tools/blender/scabbard.py loop fixtures/life/sword-loop.bin

R: two thin laths under a leather cover that is sewn up the middle of its back,
and the belt goes through the leather below the mouth. The shape follows the
finished blade, so any sword of fixtures/arms can have one. The iron chape, the
lines along the edges and the band where the belt runs are C, and so is the
whole loop. docs/history/sword-belt.md says what is known and from where.

Millimetres in the place of the sword as it hangs there: +Z to its point, +Y to
his body and nothing in the middle of the grip. The part of the loop that goes
over the belt has its own place: +X along the belt, +Y to his body, +Z up.
"""
import json
import sys
from pathlib import Path

import numpy as np

import objects

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "combat"))
from inertia import surfaces  # noqa: E402

ARMS = ROOT / "fixtures" / "arms"
TAU = np.pi * 2
AROUND = 64
MOUTH = 54.5  # just below the cross
BELT = 100.0  # the belt crosses here, as in src/combat/hang.rs
W, H = 256, 1024
PITCH = 0.36  # of the leather along the blade, for each texel
WOOD, LEATHER, IRON = 620, 900, 7800  # kilograms in a cubic metre


def ease(a, b, x):
    t = np.clip((np.asarray(x, dtype=float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Fit:
    """A finished blade, and everything that lies round it."""

    def __init__(self, name):
        listed = json.loads((ARMS / "swords.json").read_text(encoding="utf8"))
        model = next(it["model"] for it in listed if it["id"] == name)
        steel = next(p for layer, p, _ in surfaces(ARMS / f"{model}.bin") if layer == "metal")
        x, y, z = np.abs(steel[:, 0]) * 1000, np.abs(steel[:, 1]) * 1000, steel[:, 2] * 1000
        self.tip = z.max()
        self.end = self.tip + 10
        self.bend = self.tip - 26  # from here on the end is round
        rows = np.arange(62.0, self.tip - 4, 6)
        near = [np.abs(z - row) < 4.5 for row in rows]
        size = np.array([[x[k & (x < 40)].max(), y[k & (x < 40)].max()] for k in near])
        # What has room at one place has it at all that are nearer to the mouth.
        self.size = np.maximum.accumulate(size[::-1])[::-1]
        self.rows = rows

    def round_blade(self, z, wide, deep):
        """The hollow for the blade, with so much room beside and above it."""
        rows, size = np.append(self.rows, self.tip), np.vstack([self.size, [0.2, 0.2]])
        half, thick = (np.interp(z, rows, size[:, k]) for k in range(2))
        return oval(half + wide, thick + deep, z)

    def outside(self, z, more=0.0):
        """The skin of the leather, or so much farther out or in."""
        half, thick = (np.interp(np.minimum(z, self.bend), self.rows, self.size[:, k]) for k in range(2))
        t = np.clip((z - self.bend) / (self.end - self.bend), 0, 1)
        s = np.sqrt(np.maximum(1 - t * t, 0.004))
        return oval((half + 5.1 + more) * s, (thick + 4.2 + more) * (0.3 + 0.7 * s), z)

    def last(self, count):
        """Heights that follow the round end closely, from below."""
        q = np.linspace(0, TAU / 4, count)
        return self.bend + (self.end - self.bend) * np.cos(q)


def oval(a, b, z, power=2.3):
    """A ring that begins in the middle of the outer face."""
    q = np.arange(AROUND) * TAU / AROUND - TAU / 4
    c, s = np.cos(q), np.sin(q)
    x, y = a * np.sign(c) * np.abs(c) ** (2 / power), b * np.sign(s) * np.abs(s) ** (2 / power)
    return np.column_stack([x, y, np.broadcast_to(z, x.shape)])


def chart_of(rings):
    """Once round for the width of the chart, and in true length along it."""
    loop = np.concatenate([rings, rings[:, :1]], axis=1)
    step = np.linalg.norm(np.diff(loop[:, :, :2], axis=1), axis=2)
    run = np.concatenate([np.zeros((len(rings), 1)), np.cumsum(step, axis=1)], axis=1)
    return np.stack([run / run[:, -1:], loop[:, :, 2] / (PITCH * H)], axis=-1)


def shell(name, rings, uv=None, rough=1.0, tint=1.0):
    rings = np.asarray(rings, dtype=float)
    uv = chart_of(rings) if uv is None else uv
    return objects.shell(name, rings * 0.001, uv, rough, tint)


def cover(fit):
    """The leather, up the outside, over the edge of the mouth and down again
    behind the laths. A broader band goes round it where the belt runs."""
    low, high = BELT - 17.0, BELT + 17.0
    rows = [(z, 0) for z in [*fit.last(14), *np.arange(fit.bend - 4, high + 3, -5)]]
    rows += [(high + 0.02, 0), (high, 0.9), (high - 0.8, 1.55), (high - 2, 1.65), (BELT, 1.7),
             (low + 2, 1.65), (low + 0.8, 1.55), (low, 0.9), (low - 0.02, 0)]  # fmt: skip
    rows += [(z, 0) for z in np.arange(low - 4, MOUTH + 3, -4)]
    rows += [(MOUTH + 2, 0), (MOUTH + 0.7, -0.05), (MOUTH + 0.2, -0.3), (MOUTH, -0.7),
             (MOUTH + 0.2, -1.2), (MOUTH + 0.8, -1.5), (MOUTH + 20, -1.5)]  # fmt: skip
    rows += [(z, -1.5) for z in np.linspace(MOUTH + 60, fit.end - 4, 40)]
    rings, tint, rough = [], [], []
    for z, more in rows:
        points = fit.outside(z, more)
        rings.append(points)
        # Rubbed at the edges by his leg and his sleeve, black from hands at
        # the mouth and from mud at the other end.
        side = np.abs(points[:, 0]) / np.abs(points[:, 0]).max()
        worn = 1 + 0.42 * ease(0.86, 1.0, side) * (0.65 + 0.35 * np.sin(z / 31) * np.sin(z / 11 + 1))
        dark = 1 - 0.28 * ease(MOUTH + 45, MOUTH, z) - 0.30 * ease(fit.end - 150, fit.end - 40, z)
        dark *= 1 - 0.35 * (min(abs(z - low), abs(z - high)) < 0.5)
        shade = worn * dark
        tint.append(np.column_stack([shade, shade * 0.985, shade * 0.96]))
        rough.append(1 - 0.22 * ease(0.86, 1.0, side) - 0.10 * ease(MOUTH + 60, MOUTH, z))
    return shell("Cover", rings, None, np.array(rough), np.array(tint))


def laths(fit):
    """The wood round the blade, which shows at the mouth only."""
    top = MOUTH + 0.9
    rings = [fit.outside(z, -1.6) for z in [*(fit.last(10) - 2), *np.linspace(fit.bend - 8, MOUTH + 6, 26), top + 0.3]]
    rings += [fit.outside(top, -1.9), fit.round_blade(top, 1.6, 1.1)]
    rings += [fit.round_blade(z, 1.2, 0.7) for z in [top + 0.4, *np.linspace(MOUTH + 6, fit.tip, 60)]]
    return shell("Laths", rings + [oval(0.8, 0.5, fit.tip + 4)])


def chape(fit):
    """A folded cap of sheet iron. Its upper edge rises in the middle."""
    q = np.arange(AROUND) * TAU / AROUND - TAU / 4
    rim = fit.end - 50 - 9 * np.sin(q) ** 2
    rows = [(z, 0.95) for z in fit.last(12)]
    rows += [(rim + t * (fit.bend - rim), 0.95) for t in np.linspace(0.92, 0.04, 10)]
    rows += [(rim + 0.4, 0.9), (rim, 0.6), (rim, 0.3), (rim + 0.4, 0), (rim + 3, -0.4)]
    rows += [(rim + t * (fit.end - 3 - rim), -0.4) for t in (0.3, 0.6, 0.8, 0.92, 1)]
    rings = np.array([fit.outside(z, more) for z, more in rows])
    rings[:12, :, 2] += np.linspace(0.8, 0, 12)[:, None]
    side = np.abs(rings[:, :, 0]) / np.abs(rings[:, :, 0]).max(axis=1, keepdims=True)
    lip = np.array([abs(more - 0.45) < 0.4 and more != 0.95 for _, more in rows])[:, None]
    tint = 0.9 + 0.5 * ease(0.8, 1, side) + 0.5 * lip
    uv = chart_of(rings)
    uv[:, :, 1] = rings[:, np.append(np.arange(AROUND), 0), 2] / 64
    return shell("Chape", rings, uv, 1.0, np.repeat(tint[:, :, None], 3, axis=2))


def turned(name, profile, place, along, tint=1.0):
    """Something round: its radius by the height, from a place along a way."""
    along = np.asarray(along, dtype=float)
    side = np.cross(along, [0.0, 0.0, 1.0] if abs(along[2]) < 0.5 else [1.0, 0.0, 0.0])
    side /= np.linalg.norm(side)
    q = np.arange(20)[:, None] * TAU / 20
    round_ = np.cos(q) * side + np.sin(q) * np.cross(along, side)
    rings = np.array([place + h * along + r * round_ for h, r in profile])
    uv = np.stack(np.meshgrid(np.linspace(0, 0.4, 21), np.linspace(0, 0.3, len(profile))), axis=-1)
    return shell(name, rings, uv, 1.0, tint)


def fittings(fit):
    """The knob at the end and the pin that holds the cap."""
    knob = [(0, 1.9), (1.2, 1.9), (2.1, 2.7), (3.3, 3.2), (4.6, 3.0), (5.6, 2.2), (6.2, 1.1), (6.3, 0.2)]
    yield turned("Knob", knob, np.array([0, 0, fit.end - 0.4]), [0, 0, 1], 1.15)
    z = fit.end - 40
    face = fit.outside(z, 0.8)[0, 1]
    yield turned("Pin", [(-0.6, 1.5), (0.2, 1.5), (0.6, 1.2), (0.85, 0.6), (0.9, 0.1)],
                 np.array([0, face, z]), [0, -1, 0], 1.3)  # fmt: skip


def stitch(a, b, out):
    """One stitch of waxed thread from hole to hole."""
    a, b, out = (np.asarray(v, dtype=float) for v in (a, b, out))
    along = (b - a) / np.linalg.norm(b - a)
    side = np.cross(along, out)
    q = np.arange(8)[:, None] * TAU / 8
    rings = []
    for t in np.linspace(0, 1, 7):
        middle = a + t * (b - a) + out * (0.52 * np.sin(np.pi * t) ** 0.6 - 0.25)
        rings.append(middle + 0.40 * (np.cos(q) * side + np.sin(q) * out))
    uv = np.stack(np.meshgrid(np.linspace(0, 0.02, 9), np.linspace(0, 0.01, 7)), axis=-1)
    return shell("Stitch", rings, uv)


def sewn(fit):
    """The band is sewn on along both edges."""
    for z in (BELT - 14.2, BELT + 14.2):
        points = fit.outside(z, 1.68)
        run = np.append(0, np.cumsum(np.linalg.norm(np.diff(points, axis=0, append=points[:1]), axis=1)))
        many = int(run[-1] / 3.6)
        at = (np.arange(many) + 0.5) * run[-1] / many
        whole = np.vstack([points, points[:1]])

        def on(s):
            return np.array([np.interp(s % run[-1], run, whole[:, k]) for k in range(3)])

        for s in at:
            a, b = on(s - 1.15), on(s + 1.15)
            out = np.cross(b - a, [0, 0, 1.0])
            yield stitch(a, b, out / np.linalg.norm(out))


def hide(h, seam, seed):
    """Brown calf, waxed and worn. The chart goes once round, so its middle is
    the seam at the back and its edges are the middle of the outer face."""
    u = (np.arange(W) + 0.5) / W
    y = np.arange(h)[:, None]
    cloud = objects.noise(seed, h, W, (26, 60))
    patch = objects.noise(seed + 1, h, W, (7, 12))
    grain = objects.noise(seed + 2, h, W, (1.0, 1.1))
    crease = np.abs(objects.noise(seed + 3, h, W, (2.6, 3.4)))
    crease = np.clip(0.28 - crease, 0, 0.28) / 0.28
    colour = np.array([71, 48, 35]) * (1 + 0.075 * cloud + 0.06 * patch + 0.045 * grain)[:, :, None]
    colour = colour * (1 - 0.22 * crease[:, :, None])
    rough = 0.56 + 0.035 * cloud + 0.03 * patch + 0.07 * crease
    height = 1.3e-5 * grain - 4.0e-5 * crease + 3.0e-5 * patch
    # Years of thorns, buckles and door posts.
    rng = np.random.default_rng(seed)
    scratch = np.zeros((h, W))
    for _ in range(h // 30):
        x, z, lean, long = rng.uniform(0, W), rng.uniform(0, h), rng.normal(0, 0.5), rng.uniform(8, 90)
        steps = np.arange(0, long, 0.5)
        rows, columns = (z + steps * np.cos(lean)).astype(int) % h, (x + steps * np.sin(lean)).astype(int) % W
        scratch[rows, columns] = np.maximum(scratch[rows, columns], rng.uniform(0.2, 0.9))
    colour = colour + (np.array([118, 88, 62]) - colour) * 0.4 * scratch[:, :, None]
    height -= 3.5e-5 * scratch
    if seam:
        # Two lines pressed into the wet leather along each edge of the face.
        far = np.minimum(u, 1 - u)
        lines = sum(np.exp(-(((far - at) * W / 0.95) ** 2)) for at in (0.168, 0.186))
        edge = np.abs(u - 0.5) * W
        thread = np.exp(-(((edge - 0.9 * np.abs((y % 12) - 6)) / 1.0) ** 2)) * (edge < 6)
        slot = np.exp(-((edge / 1.2) ** 2))
        colour = colour * (1 - 0.42 * lines - 0.55 * slot)[..., None]
        colour = colour + (np.array([150, 132, 104]) - colour) * 0.8 * thread[:, :, None]
        height = height - 2.6e-4 * lines - 3.0e-4 * slot + 2.0e-4 * thread
        rough = rough + 0.05 * lines
    return objects.chart(colour, np.clip(rough, 0.25, 0.95), height, (0.00045, PITCH * 0.001))


def linen():
    """Waxed thread, no longer clean."""
    fibre = objects.noise(81, 16, 16, (0.8, 2.0))
    colour = np.array([136, 119, 92]) * (1 + 0.07 * fibre)[:, :, None]
    return objects.chart(colour, 0.6, 4e-6 * fibre, (0.0001, 0.0001))


def timber():
    ring_ = objects.noise(61, 128, 64, (1.4, 60))
    colour = np.array([171, 143, 104]) * (1 + 0.08 * ring_)[:, :, None]
    return objects.chart(colour, 0.72, 6e-6 * ring_, (0.0005, 0.0005))


def iron():
    cloud = objects.noise(71, 128, 128, (11, 14))
    pit = np.clip(objects.noise(72, 128, 128, (1.4, 1.5)) + 0.5 * cloud - 1.2, 0, 1.5)
    colour = np.array([98, 92, 86]) * (1 + 0.09 * cloud)[:, :, None]
    colour = colour + (np.array([84, 56, 39]) - colour) * np.clip(pit, 0, 1)[:, :, None] * 0.8
    rough = np.clip(0.46 + 0.05 * cloud + 0.25 * pit, 0.25, 0.95)
    return objects.chart(colour, rough, -3e-5 * pit, (0.0005, 0.0005), 0.9 - 0.6 * np.clip(pit, 0, 1))


def strap(name, path, out, across, edges, thick=2.4):
    """A strap bent along a path. out is its upper side at each point, across
    the way over it, and edges are its two borders there."""
    share = np.concatenate([[0.0, 0.004, 0.02], np.linspace(0.07, 0.93, 9), [0.98, 0.996, 1.0]])
    lift = np.array([0.5, 0.82, 0.97, *[1.0] * 9, 0.97, 0.82, 0.5])
    rings = []
    for p, n, w, (low, high) in zip(path, out, across, edges, strict=True):
        top = p + np.outer(low + share * (high - low), w) + np.outer(thick * lift, n)
        under = p + np.outer(low + share[1:-1][::-1] * (high - low), w) + np.outer(thick * (1 - lift[1:-1]), n)
        rings.append(np.vstack([top, under]))
    rings = np.array(rings)
    count = rings.shape[1]
    step = np.linalg.norm(np.diff(path, axis=0), axis=1)
    run = np.append(0, np.cumsum(step))
    round_ = np.linalg.norm(np.diff(rings, axis=1, append=rings[:, :1]), axis=2)
    around = np.concatenate([np.zeros((len(rings), 1)), np.cumsum(round_, axis=1)], axis=1)
    uv = np.stack([around / (0.45 * W), np.repeat(run[:, None], count + 1, axis=1) / (PITCH * 512)], axis=-1)
    border = np.ones(count)
    border[[0, 1, len(share) - 2, len(share) - 1]] = 1.35
    border[len(share):] = 0.7
    tint = np.repeat(np.tile(border, (len(rings), 1))[:, :, None], 3, axis=2)
    return shell(name, rings, uv, 1.0, tint)


def sleeve():
    """It goes round the blade below the cross and is sewn where its ends meet,
    against the belt."""
    q = np.linspace(0.0005, 1 - 0.0005, 73) * TAU + TAU / 4
    c, s = np.cos(q), np.sin(q)
    path, out, edges = [], [], []
    for cos, sin in zip(c, s, strict=True):
        a, b, p = 28.0, 5.0, 2 / 2.4
        place = np.array([a * np.sign(cos) * abs(cos) ** p, b * np.sign(sin) * abs(sin) ** p, 0.0])
        n = np.array([np.sign(cos) * abs(cos / a) ** (2 - p), np.sign(sin) * abs(sin / b) ** (2 - p), 0.0])
        path.append(place)
        out.append(n / np.linalg.norm(n))
        edges.append((MOUTH, MOUTH + 50 + 18 * (1 - (place[0] / a) ** 2)))
    up = np.tile([0.0, 0.0, 1.0], (len(path), 1))
    return strap("Sleeve", np.array(path), np.array(out), up, edges, 2.6)


def round_belt():
    """The strap of the loop that goes over the belt and holds the sleeve."""
    high, deep, r = 13.4, 1.9, 1.6
    corners = [(-deep + r, -high + r), (-deep + r, high - r), (deep - r, high - r), (deep - r, -high + r)]
    path, out = [], []
    for k, (y, z) in enumerate(corners):
        for t in np.linspace(0, 1, 7):
            turn = TAU * (0.75 - 0.25 * k - 0.25 * t)
            n = np.array([0.0, np.cos(turn), np.sin(turn)])
            path.append(np.array([0.0, y, z]) + r * n)
            out.append(n)
    path, out = np.array(path[3:] + path[:3]), np.array(out[3:] + out[:3])
    path[-1, 1] -= 0.2
    # The belt lies this far behind the middle of the sleeve.
    path[:, 1] += 9.0 + 1.1
    across = np.tile([1.0, 0.0, 0.0], (len(path), 1))
    return strap("Round the belt", path, out, across, [(-15.0, 15.0)] * len(path), 1.8)


def main():
    kind, dest = sys.argv[-2], Path(sys.argv[-1])
    if kind == "loop":
        sleeve_, belt = sleeve(), round_belt()
        weight = LEATHER * (objects.volume(*sleeve_) + objects.volume(*belt))
        objects.write(dest, [("leather", hide(512, False, 41), objects.tidy([sleeve_])),
                             ("leather", None, objects.tidy([belt]))])  # fmt: skip
    else:
        fit = Fit(kind)
        leather, wood, metal = [cover(fit)], [laths(fit)], [chape(fit), *fittings(fit)]
        weight = sum(rho * objects.volume(*it) for rho, all_ in ((LEATHER, leather), (WOOD, wood), (IRON, metal))
                     for it in all_)  # fmt: skip
        objects.write(dest, [("leather", hide(H, True, 31), objects.tidy(leather)),
                             ("linen", linen(), objects.tidy(sewn(fit))),
                             ("wood", timber(), objects.tidy(wood)),
                             ("metal", iron(), objects.tidy(metal))])  # fmt: skip
    print(f"{kind}: {weight:.3f} kg")


if __name__ == "__main__":
    main()
