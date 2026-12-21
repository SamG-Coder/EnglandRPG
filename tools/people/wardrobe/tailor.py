"""A continuous shirt shell with two sewn sleeve tubes and an underarm gusset.

All construction uses millimetres in the Village frame. The four grids
are a simulation layout. The cut is continuous over the shoulder, with
no seam across the breast. Both sleeve joins must share solver nodes.
"""

from dataclasses import dataclass

import numpy as np

from . import fit
from .panels import Pattern, ramp, resample

BODY = 176
ARM = 80
HALF = 4
AROUND = ARM - 2 * HALF
CHEST = BODY + 2 * (ARM - 4 * HALF)
SIDES = (1, -1)
SLIT = 16


@dataclass(frozen=True)
class Cut:
    stature: float
    outer: bool = False

    @property
    def pit(self):
        return 1101.0 + self.stature * 0.674

    @property
    def wrist(self):
        return 850.0 + self.stature * 0.478

    @property
    def hem(self):
        return 628.0 + self.stature * 0.38

    def split(self, skin):
        # Measured separation in the fitted stance below the joined arm.
        x, _, z = skin.T
        limit = np.interp(
            z - self.stature * 0.478,
            [645, 730, 810, 890, 960, 1000, 1080, 1148],
            [191, 196, 197, 195, 188, 179, 173, 174],
        )
        return (np.abs(x) > limit) & (z > self.hem - 12)


def rays(angle):
    return np.stack((np.cos(angle), np.sin(angle)), -1)


def trunk(cut, core, under):
    levels = np.linspace(cut.hem, cut.pit, 84 + 1)
    angle = np.linspace(-np.pi / 2, 1.5 * np.pi, BODY, endpoint=False)
    dirs = rays(angle)
    pivot = np.stack((np.zeros_like(levels), 20.0 * ramp(levels, 960, cut.pit)), 1)
    gap = 8.3 + 4.2 * ramp(levels, 1010, 957)
    cloud = np.vstack([core, under])
    xy = fit.ring_field(cloud, levels, pivot, dirs, gap)
    # A free hanging skirt bridges the drawcord and both legs. Avoid
    # inflating the waist into the return stroke of the forearm.
    r = np.linalg.norm(xy - pivot[:, None], axis=-1)
    loose = np.minimum(ramp(levels, 1068, 968), 1.0)
    for i in range(len(r) - 2, -1, -1):
        r[i] = np.maximum(r[i], r[i + 1] - 2.8 + 2.94 * loose[i])
    xy = pivot[:, None] + fit.soften(r, 6)[..., None] * dirs
    # Let the linen touch the supporting hip and the point of the
    # elbow. Below the wrist it hangs freely.
    x, y = np.moveaxis(xy, -1, 0)
    space = np.interp(
        levels,
        [640, 742, 804, 883, 955, 1004, 1030, 1085, cut.pit],
        [230, 225, 223, 217, 201, 192, 184, 182, 182.5],
    )
    inner = space[:, None] + 0.003 * (y - pivot[:, None, 1]) ** 2
    x[:] = np.clip(x, -inner, inner)
    # The underarm turns back onto the sleeve. Bring that crease
    # outdoors on a rounded cross-section, without a zero-radius cusp.
    tuck = ramp(abs(y - 20.0), 96.0, 30.0) * ramp(abs(x), 105.0, 155.0)
    outward = np.maximum(0.0, 180.5 - 0.0016 * (y - 20.0) ** 2 - abs(x))
    turn = np.clip((levels - cut.pit + 60.0) / 60.0, 0.0, 1.0) ** 2.6
    x += np.sign(x) * tuck * outward * turn[:, None]
    hem = 6 * np.sin(angle * 3 + 0.76) + 3.4 * np.sin(angle * 7.0) + 2 * np.cos(angle * 13 + 1.9)
    z = levels[:, None] + ramp(levels[:, None], cut.hem + 95.0, cut.hem) * hem
    p = np.dstack((xy, z))
    return np.concatenate((p, p[:, :1]), axis=1)


def gusset(body, sign):
    """Index the two edges in the same order in a reflected arm frame."""
    mid = BODY // 4 if sign > 0 else 3 * BODY // 4
    return body[-1, mid + sign * np.arange(-HALF, HALF + 1)] * [sign, 1.0, 1.0]


def sleeve(cut, cloud, edge, sign):
    levels = np.linspace(cut.wrist, cut.pit, 49)
    pivot = np.array(
        [
            np.interp(levels - cut.stature * 0.5, [835, 904, 979, 1040, 1110], a)
            for a in ([287, 281, 264, 251, 243], [-30, -14, 5, 16, 25])
        ]
    ).T
    # Keep the inner strip of the gusset the same width as on the body.
    vec = edge[[0, -1], :2] - pivot[-1]
    a0, a1 = np.arctan2(vec[:, 1], vec[:, 0])
    angle = np.r_[
        np.linspace(a0, a1, AROUND + 1), np.linspace(a1, a0 + 2 * np.pi, 2 * HALF + 1)[1:-1]
    ]
    dirs = rays(angle)
    gap = 9.5 + 5.5 * ramp(levels, cut.pit, cut.wrist + 70)
    xy = fit.ring_field(cloud, levels, pivot, dirs, gap)
    x, y = np.moveaxis(xy, -1, 0)
    near = np.interp(
        levels, [835, 890, 950, 1005, 1040, 1080, cut.pit], [241, 239, 223, 210, 197, 195, 191]
    )
    x[:] = np.maximum(x, near[:, None] - 0.005 * (y - pivot[:, None, 1]) ** 2)
    g = np.dstack((xy, np.broadcast_to(levels[:, None], x.shape)))
    g = np.concatenate((g, g[:, :1]), axis=1)
    u = np.arange(ARM + 1)
    opposite = edge[::-1]
    # Carry both ends of the gusset smoothly into the two underarm seams.
    offset = np.zeros((ARM + 1, 3))
    offset[AROUND:] = opposite - g[-1, AROUND:]
    offset[:AROUND] = (
        ramp(u[:AROUND, None], 8.0, 0.0) * offset[-1]
        + ramp(u[:AROUND, None], AROUND - 8.0, AROUND) * offset[AROUND]
    )
    turn = np.clip((levels - cut.pit + 54.0) / 54.0, 0.0, 1.0) ** 2.1
    g += turn[:, None, None] * offset[None]
    g[-1, AROUND:] = opposite
    g[:, 0] = g[:, -1]
    return g * [sign, 1.0, 1.0]


def circumference(body, left, right):
    a, b = BODY // 4, 3 * BODY // 4
    rim = np.concatenate(
        (
            body[-1, : a - HALF],
            left[-1, :AROUND],
            body[-1, a + HALF : b - HALF],
            right[-1, AROUND:0:-1],
            body[-1, b + HALF :],
        )
    )
    assert len(rim) == CHEST + 1
    return rim


def shoulders(cut, skin, rim):
    # Follow the shoulders over their highest points. Stop the shirt at
    # the base of the neck, below the chin. Exclude the jaw from the cut.
    levels = np.linspace(cut.pit, 1510.0 + cut.stature, 95)
    angle = np.linspace(-np.pi / 2, 1.5 * np.pi, CHEST, endpoint=False)
    dirs = rays(angle)
    face = (skin[:, 2] > 1470.0 + cut.stature) & (skin[:, 1] < -79.0)
    pivot = np.column_stack((np.zeros_like(levels), np.full_like(levels, 11.0)))
    margin = 10.8 - 5.8 * ramp(levels, 1360.0, 1490.0)
    xy = fit.ring_field(skin[~face], levels, pivot, dirs, margin)
    # A deeper front than back. Walk each meridian at equal distances
    # to keep small triangles from stretching over the shoulder.
    collar = 1498.0 + cut.stature - (1.0 - ramp(dirs[:, 1], -1.0, -0.05)) * 81.0
    collar += 6.0 * np.cos(angle) ** 4 + 5.0 * ramp(dirs[:, 1], 0.0, 0.95)
    zs = levels[0] + np.linspace(0.0, 1.0, 121)[:, None] * (collar - levels[0])
    upper = np.dstack((fit.interpolate(xy, levels, zs), zs))
    p = resample(upper.transpose(1, 0, 2), 88).transpose(1, 0, 2)
    p = np.concatenate((p, p[:, :1]), axis=1)
    # The armpit has a re-entrant angle. Fair towards the chest, leaving
    # the first course welded to each sleeve and the skirt.
    join = ramp(p[:, :, 2], cut.pit + 86.0, cut.pit)
    guarded = ramp(abs(p[:, :, 0]), 101.0, 154.0) * ramp(abs(p[:, :, 0]), 258.0, 217.0)
    p[:, :, :2] += join[..., None] * (rim - p[0])[None, :, :2]
    p[:, :, 0] += (
        np.sign(p[:, :, 0]) * guarded * 23.0 * ramp(p[:, :, 2], cut.pit, cut.pit + 36.0) * join
    )
    # Keep the front of the gusset clear of the ribs where the
    # side seam turns up into the sleeve, including during arm swing.
    front = ramp(-p[:, :, 1], 25.0, 95.0) * ramp(abs(p[:, :, 0]), 52.0, 132.0)
    p[:, :, 1] -= (
        32.0
        * front
        * ramp(p[:, :, 2], cut.pit, cut.pit + 38.0)
        * ramp(p[:, :, 2], cut.pit + 110.0, cut.pit + 54.0)
    )
    # Round the change of direction above each gusset before putting
    # the neck opening in. The bottom course is shared exactly.
    section = p[:, :-1]
    smooth = fit.soften(fit.soften(section, 16), 14, axis=1, loop=True)
    w = ramp(section[:, :, 2], 1260.0, 1170.0) * ramp(np.arange(len(p))[:, None], 0.0, 5.0)
    section += w[..., None] * (smooth - section)
    p[:, -1] = p[:, 0]
    # A short centre cut opens into the front neckline. Keep the
    # bottom on a shared row in both the fine and coarse patterns.
    col = np.arange(CHEST + 1)
    d = np.minimum(col, CHEST - col)
    spread = ramp(d, 21.0, 0.0) * np.sign(CHEST / 2 - col)
    t = np.linspace(0.0, 1.0, SLIT + 1)[:, None]
    p[-SLIT - 1 :, :, 0] += (10.4 * t + 1.45 * np.sin(2.2 * t)) * spread
    p[0] = rim
    return p


def gusset_turn(cut, body, sleeve, sign):
    # Splay the three edges coming into each corner of the gusset.
    # A tight hairpin at this vertex will fold over when turned out.
    side = BODY // 4 if sign > 0 else 3 * BODY // 4
    k = np.arange(1, 18)
    width = 9.4 * (1.0 - np.exp(-k / 2.0)) * ramp(k, 17.0, 4.0)
    for d in (-1, 1):
        i = side + d * (HALF + k)
        j = k if d * sign < 0 else AROUND - k
        body[:, i, 0] -= sign * width * ramp(body[:, :1, 2], cut.pit - 77.0, cut.pit)
        sleeve[:, j, 0] += sign * width * ramp(sleeve[:, :1, 2], cut.pit - 77.0, cut.pit)


def shell(cut, skin, under):
    is_arm = cut.split(skin)
    body = trunk(cut, skin[~is_arm], under)
    sleeves = []
    for sign in SIDES:
        cloud = skin[is_arm & (skin[:, 0] * sign > 0)] * [sign, 1.0, 1.0]
        sleeves.append(sleeve(cut, cloud, gusset(body, sign), sign))
    for sign, arm in zip(SIDES, sleeves, strict=True):
        gusset_turn(cut, body, arm, sign)
    upper = shoulders(cut, skin, circumference(body, *sleeves))
    # Ease on both sides of the elbow. Spare length over the point
    # lets the cloth follow flexion without binding on the forearm.
    parts = [body, *sleeves, upper]
    for g in parts:
        x, y, z = np.moveaxis(g, -1, 0)
        elbow = ramp(z, cut.pit - 89.0, cut.pit - 9.0) * ramp(z, cut.pit + 126.0, cut.pit + 24.0)
        room = ramp(abs(x), 175.0, 214.0) * ramp(abs(x), 291.0, 260.0)
        y += room * elbow * (32.0 * ramp(y, -19.0, 66.0) - 12.0)
    return parts


def sew(grids):
    pattern = Pattern()
    for i, g in enumerate(grids):
        pattern.add(fit.studio(g), 1.0, 1.0, reverse=i == 2)
        pattern.cloth[-1].st = fit.grain(g)
    pattern.sew()
    # Preserve the identity of both tubes where they pass the waist.
    influence = np.zeros(len(pattern.base))
    for part in pattern.cloth[1:3]:
        influence[part.nodes] = 1.0
        influence[part.nodes[-1, AROUND:]] = 0.5
    neck = pattern.cloth[-1]
    root = pattern.base[neck.nodes]
    weight = ramp(abs(root[:, :, 0]), 144.0, 222.0)
    t = ramp(root[:, :, 1], root[0, :, 1], root[0, :, 1] + 52.0)
    influence[neck.nodes] = (1.0 - t) * influence[neck.nodes[0]] + t * weight
    return pattern, influence
