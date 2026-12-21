"""Ease in a straight-cut linen shirt, in millimetres before simulation."""

import numpy as np

from .creases import bank
from .panels import ramp


def hanging(a, z, x, front):
    # Weight hangs from the shoulders. Fold lines die into the chest and
    # rise at the front of the armhole rather than ringing the whole trunk.
    long = np.zeros_like(a)
    for centre, start, end, shear, width, depth in [
        (-142, 1140, 1407, -0.10, 11, 4.3),
        (-102, 1220, 1450, -0.18, 10, 4.4),
        (-68, 1312, 1470, 0.08, 6, 2.0),
        (52, 1230, 1460, 0.16, 8, 3.3),
        (126, 1090, 1397, 0.13, 12, 5.6),
        (154, 1160, 1410, 0.21, 8, 4.4),
        (-107, 613, 945, -0.14, 14, 6.3),
        (77, 617, 873, 0.17, 14, 7.3),
        (137, 614, 810, -0.13, 12, 5.4),
    ]:
        along = ramp(z, start - 54.0, start + 47.0) * ramp(z, end + 21.0, end - 57.0)
        path = centre + (z - 0.5 * (start + end)) * shear + 4.0 * np.sin(0.030 * z + 0.1 * centre)
        u = (x - path) / width
        long += depth * along * (np.exp(-(u**2)) - 0.41 * np.exp(-(((u - 1.34) / 0.64) ** 2)))
    folds = bank(
        a,
        z,
        [
            (807, -0.74, 0.53, 138.0, 15.0, 8.5),
            (844, -0.60, 0.65, 94.0, 11.0, 7.1),
            (899, -0.48, 0.62, 60.0, 17.0, 6.3),
            (774, -2.67, 0.61, -74.0, 17.0, 5.8),
            (843, -2.86, 0.52, -45.0, 13.0, 4.7),
            (928, -2.55, 0.42, 67.0, 17.0, 4.8),
            (982, -0.41, 0.51, 14.0, 10.0, 4.5),
            (1014, -0.45, 0.75, -20.0, 12.0, 4.1),
            (1063, -2.72, 0.56, -35.0, 15.0, 4.3),
            (1117, -0.81, 0.40, -60.0, 15.0, 4.4),
            (1200, -0.81, 0.43, -97.0, 13.0, 6.4),
            (1192, -2.52, 0.35, 74.0, 14.0, 5.2),
            (1228, -2.38, 0.57, 112.0, 13.0, 4.5),
            (725, 0.89, 0.71, -103.0, 21.0, 6.1),
            (861, 2.36, 0.63, 79.0, 15.0, 6.7),
            (996, 0.67, 0.64, 42.0, 16.0, 5.3),
            (1027, 2.36, 0.43, -34.0, 12.0, 6.7),
            (1156, 0.75, 0.74, -89.0, 16.0, 5.3),
            (1221, 2.38, 0.69, 97.0, 13.0, 5.9),
            (1335, 2.10, 0.43, -121.0, 10.0, 4.1),
        ],
    )
    return long * ramp(abs(front), 55.0, 121.0) + folds


def arms(x, front, z):
    sign = np.sign(x)
    along = np.abs(x) - np.interp(
        z, [850.0, 980.0, 1106.0, 1280.0, 1404.0], [287.0, 264.0, 243.0, 221.0, 204.0]
    )
    depth = front - np.interp(z, [850.0, 980.0, 1106.0, 1280.0], [30.0, -5.0, -24.0, -19.0])
    a = np.arctan2(-depth, along)
    return bank(
        a,
        z + sign * 5.0,
        [
            (893.0, -0.8, 1.0, 10.0, 7.0, 3.2),
            (916.0, -2.1, 0.8, 10.0, 8.0, 4.4),
            (960.0, 0.1, 1.0, -19.0, 9.0, 3.4),
            (984.0, -1.4, 0.84, -17.0, 7.0, 4.4),
            (1008.0, -0.6, 1.2, 17.0, 7.0, 6.1),
            (1021.0, -1.7, 1.1, -9.0, 7.0, 4.6),
            (1049.0, -1.4, 1.56, 5.2, 10.0, 6.8),
            (1078.0, -1.0, 1.44, 18.0, 9.0, 6.2),
            (1097.0, -1.66, 1.3, 10.0, 10.0, 4.9),
            (1124.0, -0.55, 1.15, 29.0, 8.0, 5.2),
            (1174.0, -1.38, 1.2, -16.0, 10.0, 4.3),
            (1197.0, 0.52, 1.2, -11.0, 12.0, 4.9),
            (1258.0, -0.63, 1.22, 59.0, 14.0, 4.3),
        ],
    )


def form(pattern, sleeve, h):
    """Shape shared nodes once so the fine and coarse seams agree."""
    points = pattern.base
    x, height, front = points.T
    z = height - ramp(height, 0.0, 1720.0) * h
    angle = np.arctan2(-front, x)
    width = np.abs(x)
    field = (1.0 - sleeve) * hanging(angle, z, x, front) + sleeve * arms(x, front, z)
    # Fine pleats along the line of fall. Use the slower of the two
    # curvatures near the neck and through the underarm seam.
    phase = (x + 0.34 * front) * 0.16 + 0.037 * z + 0.8 * np.sin(z * 0.055 + 0.013 * x)
    drape = 0.86 * np.sin(phase) + 0.51 * np.sin(phase * 1.6 - 0.08 * z)
    tight = ramp(width, 142.0, 178.0) * ramp(width, 234.0, 186.0) * ramp(abs(front), 104.0, 44.0)
    waist = ramp(z, 960.0, 1120.0) * ramp(z, 1280.0, 1155.0)
    clear = 1.0 - 0.94 * tight * waist
    fold = (field + drape) * clear * ramp(z, 1503.0, 1428.0)
    return points + (1.25 + fold)[:, None] * pattern.normal
