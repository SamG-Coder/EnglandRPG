"""The lower face, by measured lengths: the chin of a woman, and how long that of a man is.

The heads that MakeHuman lends have a chin that ends in a shelf: its edge hardly
rises from the middle to the corners of the jaw, and the lowest millimetres turn
back so sharply that the face looks cut off. Here the middle of the chin goes down
to the length that she should have and the sides stay, so the edge becomes a bow.
The pad in front gets round, the hollow below the lip as shallow as it is on living
women, and the underside loses its ridge. It is one smooth shift of space, so lips,
cheeks and neck keep their form.

Measured on 84 women of 20 to 65 (PMC11552454), in millimetres: from the base of the
nose to the line between the lips 21.9 (SD 2.6), to under the chin 66.4 (4.8), from
the line of the lips to the hollow 17.2 (2.5). The angle from lip to hollow to chin is
139 degrees (11), which makes the hollow about 4 deep. On another sample the hollow
lies 12.5 (1.6) above the foremost place of the chin (PMC5076491). From the nose to
under the chin 535 women of another survey have 66.4 (4.9) and 535 men 73.0 (5.3), and
66 men 24.3 (2.5) from the nose to the lips (doi 10.1055/s-0040-1712071).
*Estimate*: how the edge rises to the sides, and how much one woman differs from another
in that.
"""

import zlib
from dataclasses import dataclass

import numpy as np
from scipy.interpolate import LinearNDInterpolator
from scipy.ndimage import gaussian_filter1d
from skull import ramp
from weld import Skin

NOSE = 20.4, 1.7, 18.0, 24.5  # from the nose to the lips: mean, SD, least and most
CHIN = 46.1, 2.4, 42.0, 50.5  # from the lips to under the chin
HIS = (22.0, 1.8, 18.5, 26.5), (49.5, 2.8, 45.0, 56.0)  # the same for men
HOLLOW = 4.0
BASE, SLIT = 358.0, (309.0, 321.0)  # rows of the map: under the nose, between the lips
NECK = 1444.0  # below it nothing moves
#: How far the edge of the jaw has risen beside the middle. *Estimate* from the outline
#: of a round chin as broad as the mouth, whose jaw is 80 mm broad at its bend.
BESIDE = np.array((0.0, 8.0, 15.0, 20.0, 25.0, 30.0, 35.0, 40.0, 45.0, 50.0))
RISEN = np.array((0.0, 1.0, 3.8, 6.8, 10.5, 15.0, 20.0, 25.5, 31.0, 36.5))


def cut(p, t, axis, at, fine=12):
    """Places along the line in which the plane at this place cuts the faces."""
    far = p[t][:, :, axis] - at
    t, far = (k[(far.min(1) < 0) & (far.max(1) >= 0)] for k in (t, far))
    # One corner lies alone on its side of the plane.
    up = far >= 0
    alone = np.where(up.sum(1) == 1, up.argmax(1), (~up).argmax(1))
    row = np.arange(len(t))
    ends = []
    for k in (1, 2):
        i, j = alone, (alone + k) % 3
        s = far[row, i] / (far[row, i] - far[row, j])
        ends.append(p[t[row, i]] + s[:, None] * (p[t[row, j]] - p[t[row, i]]))
    share = np.linspace(0, 1, fine)[:, None, None]
    return (ends[0] + share * (ends[1] - ends[0])).reshape(-1, 3)


def outline(q, low=1430.0, high=1580.0, step=0.5):
    """The foremost place of a cut from front to back for each height."""
    z = np.arange(low, high, step)
    row = np.floor((q[:, 2] - low) / step).astype(int)
    y = np.full(len(z), np.inf)
    k = (row >= 0) & (row < len(z))
    np.minimum.at(y, row[k], q[k, 1])
    known = np.isfinite(y)
    return z, np.interp(z, z[known], y[known])


@dataclass(frozen=True)
class Marks:
    """Heights on the middle line, and how far forward: y goes down to the front."""

    base: float  # of the nose
    mouth: float
    hollow: float
    pad: float
    lowest: float
    lip: float
    deep: float  # how far the hollow lies behind the line from lip to chin
    front: float  # y of the pad


def marks(body):
    p, t = body.p, body.skin
    rows, columns = body.at()
    near = (rows > 270) & (rows < 390) & (abs(columns) < 60)
    at = LinearNDInterpolator(np.column_stack((rows, columns))[near], p[body.mapped][near])
    base = float(at((BASE, 0.0))[2])
    low, high = (float(at((r, 0.0))[2]) for r in SLIT)
    found = []
    for x in (-12.0, -9.0, -6.0, 6.0, 9.0, 12.0):
        q = cut(p, t, 0, x)
        z, y = outline(q[q[:, 1] < -60])
        inside = np.flatnonzero((z > low - 7) & (z < high + 1.5))
        # A groove is as deep as the lips above and below it stand out.
        deep = [y[i] - 0.5 * (y[i + 4 : i + 19].min() + y[i - 18 : i - 3].min()) for i in inside]
        found.append(z[inside[int(np.argmax(deep))]])
    mouth = float(np.median(found))
    q = cut(p, t, 0, 0.4)
    z, y = outline(q[q[:, 1] < -20])
    y = gaussian_filter1d(y, 1.0)
    under = (z > mouth - 32) & (z < mouth - 11)
    chin = (z > mouth - 62) & (z < mouth - 22)
    pad = z[chin][np.argmin(y[chin])]
    front = y[chin].min()
    # Under the chin the outline goes back fast.
    lowest = z[chin][np.flatnonzero(y[chin] < front + 14.0)[0]]
    red = (z > mouth - 12) & (z < mouth - 1)
    lip, lipz = y[red].min(), z[red][np.argmin(y[red])]
    k = under & (z < lipz) & (z > pad)
    line = np.interp(z, (pad, lipz), (front, lip))
    i = np.flatnonzero(k)[np.argmax((y - line)[k])] if k.any() else np.flatnonzero(under)[0]
    return Marks(base, mouth, float(z[i]), float(pad), float(lowest), float(lipz), float((y - line)[i]), float(front))


@dataclass(frozen=True)
class Wanted:
    nose: float
    chin: float
    #: Pointed is 1 and square is -1.
    point: float


def wanted(name, age, **own):
    """The lower face that belongs to a name. Years make the upper lip longer and the
    jaw softer. `own` holds what is known of her."""
    r = np.random.default_rng(zlib.crc32(name.encode()) + 7)
    years = float(np.clip((age - 40) / 30, 0, 1))
    nose, chin = (float(np.clip(r.normal(mean, sd), low, high)) for mean, sd, low, high in (NOSE, CHIN))
    drawn = dict(nose=nose + 0.8 * years, chin=chin, point=float(np.clip(r.normal(-0.05, 0.35), -0.6, 0.5)) - 0.3 * years)
    return Wanted(**drawn | own)


def his(name):
    """The lengths that belong to a man of this name."""
    r = np.random.default_rng(zlib.crc32(name.encode()) + 7)
    return tuple(float(np.clip(r.normal(mean, sd), low, high)) for mean, sd, low, high in HIS)


def bell(x, wide):
    return np.exp(-0.5 * (x / wide) ** 2)


def lowered(p, m, by):
    """The mouth and all below it go down as one piece. Only the skin between the nose
    and the red of the lip gets longer."""
    x, y, z = abs(p[:, 0]), p[:, 1], p[:, 2]
    down = np.where(z > m.lowest, ramp(m.base - 1.5, m.mouth + 7.5, z), ramp(NECK, m.lowest - 4.0, z))
    return p - np.column_stack((0 * x, 0 * x, by * down * ramp(62.0, 30.0, x) * ramp(-6.0, -40.0, y)))


def lengthened(p, m, want):
    """The middle of the chin goes down to where it should be, from the hollow on more
    and more, and the neck gives way."""
    x, y, z = abs(p[:, 0]), p[:, 1], p[:, 2]
    more = want.chin - (m.mouth - m.lowest)
    wide = 21.0 - 4.0 * want.point
    front = ramp(-6.0, -34.0, y)
    down = np.where(z > m.lowest, ramp(m.hollow + 3.0, m.lowest + 4.0, z), ramp(NECK, m.lowest - 4.0, z))
    return p - np.column_stack((0 * x, 0 * x, more * down * bell(x, wide) * front))


def edge(body, x, top=1528.0):
    """The height at which the outline beside the middle has gone back by 12 mm from
    the front of the jaw there. Above `top` are the lips, and behind them it goes back too."""
    out = []
    for side in (1, -1):
        q = cut(body.p * [side, 1, 1], body.skin, 0, x + 0.3)
        z, y = outline(q[q[:, 1] < -5], 1445.0, 1550.0)
        k = np.flatnonzero((z > 1465) & (z < top))
        front = np.minimum.accumulate(y[k][::-1])[::-1]
        back = np.flatnonzero(y[k] > front + 12.0)
        out.append(z[k][back[-1]] if len(back) else np.nan)
    return float(np.nanmean(out)) if np.isfinite(out).any() else np.nan


def edges(body):
    """The course of the edge of the jaw from the middle to the side. Where the neck
    lies close behind the jaw it is easily taken for it, so a place that has risen by
    more than any jaw does counts as unknown."""
    top = marks(body).hollow
    z = np.array([edge(body, x, top) for x in BESIDE])
    known = np.isfinite(z) & (z - z[0] < 1.15 * RISEN + 3.0) & (z - z[0] > -3.0)
    z = np.interp(BESIDE, BESIDE[known], (z - 0.45 * RISEN)[known]) + 0.45 * RISEN
    return np.maximum.accumulate(gaussian_filter1d(z, 0.8))


def bowed(p, course, want, most):
    """The edge of the jaw rises to the sides as it should. What lies up to 42 mm above
    it gives way, and so does the neck below. No place goes farther than `most`."""
    x, y, z = abs(p[:, 0]), p[:, 1], p[:, 2]
    # A pointed chin rises sooner, a square one later.
    goal = course[0] + np.interp(BESIDE / (1.0 - 0.16 * want.point), BESIDE, RISEN)
    lift = np.interp(x, BESIDE, most * np.tanh((goal - course) / most)) * ramp(58.0, 44.0, x)
    now = np.interp(x, BESIDE, course)
    fade = np.where(z > now, ramp(now + 42.0, now + 1.0, z), ramp(now - 40.0, now - 1.0, z))
    # Towards the ear the jaw has an edge of its own.
    return p + np.column_stack((0 * x, 0 * x, lift * fade * ramp(-18.0, -64.0, y)))


def padded(p, m):
    """A round pad in front, and a hollow above it that is no notch."""
    x, y, z = abs(p[:, 0]), p[:, 1], p[:, 2]
    pad = m.lowest + 0.40 * (m.hollow - m.lowest)
    dy = -2.2 * bell(x, 11.0) * bell(z - pad, 7.0)
    dy -= max(m.deep - HOLLOW, 0.0) * bell(x, 19.0) * bell(z - m.hollow, 5.5) * ramp(-80, -95, y)
    return p + np.column_stack((0 * x, dy * ramp(-60, -85, y), 0 * x))


def rounded(p, t, m, want, rounds=18):
    """The ridge between the pad and the underside gets soft."""
    mesh = Skin(p, t)
    q = mesh.p
    low = m.mouth - want.chin
    x = abs(q[:, 0])
    here = low + np.interp(x, BESIDE, RISEN)
    share = ramp(here - 14, here - 5, q[:, 2]) * ramp(here + 20, here + 8, q[:, 2]) * ramp(54, 40, x) * ramp(-30, -48, q[:, 1])
    for _ in range(rounds):
        q = q + (0.6 * share)[:, None] * (mesh.mean(q) - q)
    return mesh.moved(p, q)


def all_go(bodies, cloths, change):
    """Skin and cloth go by a change in space, and the hair of the head stays."""
    for one in (*bodies, *cloths):
        strand = np.zeros(len(one.p), bool)
        for t in getattr(one, "hair", ()) if one in bodies else ():
            strand[t] = True
        one.p = np.where(strand[:, None], one.p, change(one.p))


def soft(bodies, cloths, want, most=2.5):
    """For a head that has its lengths: only the course of the edge and its roundness."""
    m = marks(bodies[0])
    want = Wanted(m.base - m.mouth, m.mouth - m.lowest, want.point)
    course = edges(bodies[0])
    all_go(bodies, cloths, lambda p: bowed(p, course, want, most))
    m = marks(bodies[0])
    for body in bodies:
        body.p = rounded(body.p, body.skin, m, want, 10)


def give(bodies, cloths, want):
    """The near and the far form get the same lower face, and so does a cloth that
    lies below the chin."""
    m = marks(bodies[0])
    by = want.nose - (m.base - m.mouth)
    all_go(bodies, cloths, lambda p: lowered(p, m, by))
    m = marks(bodies[0])
    all_go(bodies, cloths, lambda p: lengthened(p, m, want))
    for most in (6.5, 2.5):
        course = edges(bodies[0])
        all_go(bodies, cloths, lambda p, course=course, most=most: bowed(p, course, want, most))
    m = marks(bodies[0])
    all_go(bodies, cloths, lambda p: padded(p, m))
    for body in bodies:
        body.p = rounded(body.p, body.skin, m, want)
    # Rounding takes a little away.
    m = marks(bodies[0])
    all_go(bodies, cloths, lambda p: lengthened(p, m, want))
    return marks(bodies[0])


def lengthen(bodies, cloths, nose, chin):
    """A man whose lower face is too short gets the lengths that he should have. The
    form of his chin stays. Each hair of his beard goes along as it is, and so do the
    ties of a coif."""

    def all_go(change):
        for body in bodies:
            old, body.p = body.p, change(body.p)
            for t in body.hair:
                lo, hi = _hairs(t)
                own = np.concatenate([np.arange(a, b + 1) for a, b in zip(lo, hi, strict=True)])
                who = np.repeat(np.arange(len(lo)), hi - lo + 1)
                body.p[own] = old[own] + (change(old[lo]) - old[lo])[who]
        for cloth in cloths:
            cloth.p = change(cloth.p)

    m = marks(bodies[0])
    by = nose - (m.base - m.mouth)
    if by > 0:
        all_go(lambda p: lowered(p, m, by))
    m = marks(bodies[0])
    if chin > m.mouth - m.lowest:
        # The whole width of his chin goes down, for it is broader than hers.
        all_go(lambda p: lengthened(p, m, Wanted(nose, chin, -1.0)))


def _hairs(t):
    from heads import hairs

    return hairs(t)
