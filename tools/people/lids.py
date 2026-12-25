"""The lids of a woman over the balls of her eyes.

A head from elsewhere brings lids that were made for other eyes. Where one of
them lies inside the ball, the white shows through it. Here the skin round the
eye is brought clear of everything that turns with the eye, and an old woman
gets a heavier upper lid. Lengths are millimetres.
"""

import numpy as np
from front import EYE, opening, rims
from scipy.ndimage import gaussian_filter, map_coordinates, maximum_filter
from skull import ramp
from weld import Skin

CLEAR = 0.9  # that the skin stays outside of the ball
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
    """The places turned down about the line through both eyes."""
    d = q - middle
    y = d[:, 1] * np.cos(turn) - d[:, 2] * np.sin(turn)
    z = d[:, 2] * np.cos(turn) + d[:, 1] * np.sin(turn)
    down = z < d[:, 2]
    return middle + np.column_stack((d[:, 0], np.where(down, y, d[:, 1]), np.where(down, z, d[:, 2])))


def cleared(p, sections, t, skin, heavy=0.0):
    """The places with both lids clear of the balls. The upper lid hangs `heavy`
    millimetres lower than it did."""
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
        if heavy:
            share = near * (q[:, 2] > between) * ramp(11.0, 0.5, far) * ramp(15, 22, out) * ramp(48, 42, out)
            q = np.where(near[:, None], lowered(q, middle, share * heavy / radius), q)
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
