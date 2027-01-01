"""The lids of a woman over the balls of her eyes.

A head from elsewhere brings lids that were made for other eyes. Where one of
them lies inside the ball, the white shows through it. Here the skin round the
eye is brought clear of everything that turns with the eye, and an old woman
gets a heavier upper lid. Lengths are millimetres.
"""

import numpy as np
from front import EYE, opening, rims
from scipy.ndimage import gaussian_filter, map_coordinates, maximum_filter
from scipy.spatial import cKDTree
from skull import ramp
from weld import Skin

CLEAR = 0.15  # that the skin stays outside of the ball
#: How far the lids lie above and below the middle of the eye, in millimetres.
#: MRD 1 of grown women is 4 to 4.5 and MRD 2 about 5. *Estimate* for the old.
OPEN = 4.2, 5.0
SIDE, UP = 86.0, 58.0  # degrees round the ball in which a lid can lie


def ball(p, sections, t, side):
    """The middle and the radius of the white, and how far all that turns with
    this eye reaches, by whole degrees up from -60 and outward from -90."""
    turning, first = [], 0
    for section in sections:
        k = t[first : first + section["triangles"]]
        first += section["triangles"]
        if section.get("binding") == "gaze":
            turning.append(np.unique(k[p[k[:, 0], 0] * side > 0]))
    white = p[turning[0]]
    white = white[white[:, 1] < white[:, 1].min() + 9.0]
    fit = np.linalg.lstsq(np.column_stack((2 * white, np.ones(len(white)))), (white**2).sum(1), rcond=None)[0]
    middle, radius = fit[:3], np.sqrt(fit[3] + fit[:3] @ fit[:3])
    out, up, far = seen(p[np.concatenate(turning)], middle, side)
    reach = np.zeros((121, 181))
    near = (abs(out) < 90) & (abs(up) < 60)
    np.maximum.at(reach, (np.rint(up[near] + 60).astype(int), np.rint(out[near] + 90).astype(int)), far[near])
    reach = maximum_filter(reach, 5)
    return middle, radius, gaussian_filter(np.where(reach > 0, reach, radius), 1.0)


def seen(p, middle, side):
    """Degrees outward and up as the eye sees these places, and how far away."""
    q = p - middle
    far = np.linalg.norm(q, axis=1)
    return np.degrees(np.arctan2(q[:, 0] * side, -q[:, 1])), np.degrees(np.arcsin(np.clip(q[:, 2] / np.maximum(far, 1e-9), -1, 1))), far


def lowered(q, middle, turn):
    """The places turned down about the line through both eyes, or up where the
    turn is less than nothing."""
    d = q - middle
    y = d[:, 1] * np.cos(turn) - d[:, 2] * np.sin(turn)
    z = d[:, 2] * np.cos(turn) + d[:, 1] * np.sin(turn)
    right = (z - d[:, 2]) * turn <= 0
    return middle + np.column_stack((d[:, 0], np.where(right, y, d[:, 1]), np.where(right, z, d[:, 2])))


def cleared(p, sections, t, skin, heavy=0.0):
    """The places with both lids at rest and clear of the balls. A lid that shows
    the whole iris stares. That of a calm grown woman lies OPEN above and below the
    middle of the eye, and `heavy` millimetres lower on an old one."""
    mesh = Skin(p, skin)
    q = mesh.p
    edge = rims(p, skin)
    for side in (1, -1):
        middle, radius, reach = ball(p, sections, t, side)
        far = edge.query(q[:, [0, 2]])[0]
        x, low, high = opening(p, skin, side)
        out = q[:, 0] * side
        between = np.interp(out, x, (gaussian_filter(low, 3) + gaussian_filter(high, 3)) / 2)
        near = (out > 8) & (out < 60) & (q[:, 1] < middle[1] + 3) & (abs(q[:, 2] - EYE[1]) < 22)
        above = np.interp(middle[0] * side, x, gaussian_filter(high, 2)) - middle[2] - (OPEN[0] - heavy)
        under = middle[2] - np.interp(middle[0] * side, x, gaussian_filter(low, 2)) - OPEN[1]
        for wrong, own in ((max(above, 0.0), q[:, 2] > between), (-max(under, 0.0), q[:, 2] <= between)):
            share = near * own * ramp(11.0, 0.5, far) * ramp(14, 24, out) * ramp(50, 40, out)
            q = np.where((near & own)[:, None], lowered(q, middle, share * wrong / radius), q)
        right, up, away = seen(q, middle, side)
        over = near & (abs(right) < SIDE) & (abs(up) < UP) & (away < radius + 9) & (away > radius - 6)
        lack = np.zeros(len(q))
        want = map_coordinates(reach, (up[over] + 60, right[over] + 90), order=1)
        lack[over] = np.maximum(want + CLEAR * (0.4 + 0.6 * ramp(0, 1.5, far[over])) - away[over], 0)
        push = lack.copy()
        for _ in range(6):
            push = np.where(near, np.maximum(lack, mesh.mean(push)), 0)
        d = q - middle
        q = q + push[:, None] * d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
    return mesh.moved(p, q)


def evened(p, skin, rest):
    """The edges of the lids in one bow each. Few faces are left of them, and a
    corner that lies half a millimetre beside the others looks like a tear. What
    `rest` marks lies along the edges and goes with them."""
    mesh = Skin(p, skin)
    q = mesh.p
    edges = np.sort(np.concatenate((mesh.t[:, [0, 1]], mesh.t[:, [1, 2]], mesh.t[:, [2, 0]])), 1)
    edges, count = np.unique(edges, axis=0, return_counts=True)
    rim = np.unique(edges[count == 1])
    rim = rim[(abs(abs(q[rim, 0]) - EYE[0]) < 20) & (abs(q[rim, 2] - EYE[1]) < 17) & (q[rim, 1] < -60)]
    where, by = [], []
    for side in (1, -1):
        own = rim[q[rim, 0] * side > 0]
        out, z = q[own, 0] * side, q[own, 2]
        line = np.interp(out, (out.min(), out.max()), (z[out.argmin()], z[out.argmax()]))
        for some in (own[z > line], own[z <= line]):
            x = q[some, 0]
            inner = np.minimum(x * side - out.min(), out.max() - x * side)
            for i, k in enumerate(some):
                w = np.exp(-0.5 * ((x - x[i]) / 2.6) ** 2)
                if len(some) < 6 or inner[i] < 1.0:
                    continue
                a = np.column_stack((np.ones(len(x)), x - x[i], (x - x[i]) ** 2)) * np.sqrt(w)[:, None]
                bow = np.linalg.lstsq(a, q[some][:, 1:] * np.sqrt(w)[:, None], rcond=None)[0][0]
                where.append(q[k])
                by.append(np.r_[0.0, bow - q[k, 1:]] * ramp(1.0, 3.0, inner[i]))
    where, by = np.array(where), np.array(by)
    tree = cKDTree(where)

    def along(places, wide):
        far, who = tree.query(places, 3)
        w = 1.0 / (far + 0.05) ** 2
        return (by[who] * w[..., None]).sum(1) / w.sum(1, keepdims=True) * np.exp(-((far[:, :1] / wide) ** 2))

    new = p.copy()
    near = np.flatnonzero((p[:, 1] < -60) & (abs(p[:, 2] - EYE[1]) < 25) & (abs(p[:, 0]) < 60))
    face_, others = np.zeros(len(p), bool), np.zeros(len(p), bool)
    face_[mesh.own], others[rest] = True, True
    new[near[face_[near]]] += along(p[near[face_[near]]], 1.6)
    new[near[others[near]]] += along(p[near[others[near]]], 2.4)
    return new
