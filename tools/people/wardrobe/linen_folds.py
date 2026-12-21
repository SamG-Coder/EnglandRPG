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


def back(x, z, front):
    """Tuck excess across each shoulder blade towards the gusset."""
    side = np.sign(x)
    width = abs(x)
    back = ramp(-front, 43.0, 101.0)
    # A convex section bridges the hollow where the arm meets the ribs.
    # Take the slack out of that bridge and roll the fabric to either side.
    across = width - 163.0 - 0.056 * (z - 1200.0) + 4.0 * side
    trough = np.exp(-((across / 30.0) ** 2))
    tuck = (1.9 + 5.7 * ramp(z, 1330.0, 1170.0)) * trough
    tuck *= ramp(z, 1097.0, 1176.0) * ramp(z, 1405.0, 1286.0)
    fall = ramp(z, 1070.0, 1164.0) * ramp(z, 1458.0, 1340.0)
    gather = 3.2 * np.exp(-(((across + 32.0) / 12.0) ** 2))
    gather += 3.9 * np.exp(-(((across - 26.0) / 13.0) ** 2))
    centre = 5.0 * np.exp(-((x / 28.0) ** 2))
    # Long pulls fan out on the bias. Let the two sleeves settle differently.
    along = z - 1120.0 - 0.67 * width + 13.0 * side
    along += 3.8 * np.sin(width * 0.045 + side)
    fold = 7.2 * np.exp(-((along / 14.0) ** 2)) - 2.4 * np.exp(-(((along - 19.0) / 12.0) ** 2))
    fold += 5.5 * np.exp(-(((along - 61.0 + 0.11 * x) / 17.0) ** 2))
    pull = ramp(width, 11.0, 83.0) * ramp(width, 179.0, 129.0)
    return back * (pull * fold + fall * (gather - centre) - tuck)


def _pleats(x, height):
    # Crests fall from the neck, breaking at different heights around the
    # shoulder blades. The two halves have different bias and ease.
    drape = np.zeros_like(height)
    for centre, start, end, bias, breadth, rise in [
        (-126, 1110, 1360, 0.17, 10, 6.2),
        (-88, 1170, 1456, 0.11, 9, 6.8),
        (-46, 1090, 1460, 0.16, 8, 5.4),
        (-20, 1220, 1505, 0.05, 11, 4.6),
        (30, 1140, 1478, -0.07, 10, 5.1),
        (66, 1075, 1422, -0.19, 9, 7.0),
        (116, 1170, 1402, -0.12, 8, 6.3),
        (-113, 592, 910, -0.14, 16, 10.0),
        (-38, 595, 820, 0.21, 14, 8.7),
        (34, 584, 939, -0.12, 12, 7.6),
        (92, 591, 798, 0.11, 16, 9.0),
    ]:
        span = ramp(height, start - 50.0, start + 48.0) * ramp(height, end + 37.0, end - 51.0)
        path = centre + bias * (height - 0.5 * (start + end))
        path += 4.2 * np.sin(0.028 * height + 0.05 * centre)
        d = (x - path) / (1.02 * breadth)
        crest = np.exp(-(d * d))
        turned = 0.48 * np.exp(-(((d - 1.08) / 0.70) ** 2))
        drape += 1.42 * rise * span * (crest - turned)
    return drape


def _elbow(width, height, front, side):
    # Work gathers on the free side of the elbow and over the outside seam.
    # Keep the narrow sleeve-to-torso gap and the rolled cuff clear.
    clear = ramp(width, 193.0, 244.0) * ramp(height, 886.0, 1004.0)
    elbow = np.arctan2(-front - 18.0, width - 234.0)
    folds = bank(
        elbow,
        height + side * 7.2 * np.sin(0.023 * height + elbow),
        [
            (999.0, 1.12, 0.94, -31.0, 12.0, 6.1),
            (1053.0, 0.86, 1.13, 19.0, 9.0, 8.1),
            (1078.0, 0.51, 1.20, 13.0, 11.0, 5.3),
            (1122.0, 1.15, 0.96, -14.0, 9.0, 7.0),
            (1161.0, 0.51, 1.21, 19.0, 10.0, 7.2),
            (1192.0, 0.74, 0.74, 23.0, 13.0, 5.1),
            (1257.0, 0.73, 1.09, 23.0, 14.0, 6.8),
            (1311.0, 0.46, 1.21, -20.0, 12.0, 4.8),
        ],
    )
    return clear * folds


def relief(points, sleeve):
    """Small folds carried by the moving weave, below its contact spacing."""
    x, height, front = points.T
    side = np.sign(x)
    width = abs(x)
    rear = ramp(-front, 42.0, 109.0)
    torso = (1.0 - sleeve) * ramp(width, 171.0, 128.0)
    drape = _pleats(x, height)
    angle = np.arctan2(-front, x)
    pinch = bank(
        angle,
        height,
        [
            (928.0, 0.71, 0.64, -59.0, 13.0, 5.3),
            (967.0, 1.12, 0.77, -37.0, 9.0, 6.6),
            (1007.0, 2.32, 0.48, 83.0, 10.0, 6.9),
            (1079.0, 2.11, 0.57, 18.0, 12.0, 6.0),
            (1122.0, 0.98, 0.44, -72.0, 9.0, 6.8),
            (1186.0, 2.27, 0.51, 85.0, 9.0, 6.2),
        ],
    )
    folds = _elbow(width, height, front, side)
    # The thin linen curls up against its side seam as the armhole lifts.
    hem = ramp(height, 802.0, 704.0)
    flutes = np.cos(15.0 * angle + 0.003 * height + 0.59 * np.sin(angle * 4.0))
    edge = 8.5 * hem * (1.0 + flutes) * ramp(width, 208.0, 142.0)
    breast = bank(
        angle,
        height,
        [
            (983.0, -0.92, 0.96, -43.0, 16.0, 6.2),
            (1077.0, -1.84, 0.83, 29.0, 14.0, 4.9),
            (1131.0, -1.14, 0.52, -71.0, 12.0, 4.3),
            (1145.0, -2.23, 0.62, 65.0, 8.0, 7.8),
            (1196.0, -2.09, 0.67, 98.0, 12.0, 4.5),
        ],
    )
    face = ramp(front, 55.0, 111.0) * (1.0 - sleeve)
    hips = ramp(width, 129.0, 191.0) * ramp(height, 928.0, 692.0)
    tuck = (5.8 + 2.7 * np.cos(29.0 * angle)) * (1.0 + np.cos(13.0 * angle - 0.003 * height))
    swing = (0.43 + 0.09 * side) * drape * ramp(height, 1197.0, 1354.0)
    front_folds = breast * 0.69 + swing * ramp(height, 1440.0, 1310.0)
    # Fan vertical folds into the diagonal tension at the waist. The
    # valleys stay inside the clearance reserved for the simulation grid.
    waist = 1.0 - 0.74 * ramp(height, 1040.0, 1163.0) * ramp(height, 1330.0, 1204.0)
    back_folds = torso * rear * (drape * waist + 0.80 * pinch)
    return np.maximum(-0.65, back_folds + folds + edge + face * front_folds + hips * tuck)
