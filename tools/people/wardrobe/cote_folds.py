"""Folds on a sleeved wool cote, before simulation."""

import numpy as np

from .creases import bank
from .panels import ramp


def fall(points, height):
    """Carry the diagonal pull from each armpit into the loose chest."""
    x, _, front = points.T
    width = np.abs(x)
    angle = np.arctan2(-front, x)
    wool = bank(
        angle,
        height,
        [
            (1134, -1.04, 0.54, -78.0, 14.0, 7.5),
            (1078, -0.84, 0.52, -46.0, 11.5, 6.8),
            (1164, -2.21, 0.54, 114.0, 14.3, 8.7),
            (1121, -2.50, 0.43, 87.0, 12.0, 7.5),
            (1204, 0.78, 0.42, -157.0, 15.0, 6.4),
            (1171, 2.26, 0.57, 124.0, 12.5, 9.1),
        ],
    )
    # Each side hangs a little differently. The crests fold back into
    # valleys, gradually spent by the time they reach a shoulder seam.
    rise = ramp(height, 1080.0, 1176.0) * ramp(height, 1442.0, 1352.0)
    pull = width - 148.0 + (height - 1245.0) * (0.22 + 0.06 * np.sign(x))
    pull += 4.5 * np.sin(0.031 * height + 0.006 * x)
    ridges = 9.7 * np.exp(-((pull / 14.0) ** 2))
    ridges += 6.8 * np.exp(-(((pull + 26.0) / 10.0) ** 2))
    ridges -= 2.5 * np.exp(-(((pull - 14.0) / 9.5) ** 2))
    neck = ramp(height, 1196.0, 1360.0) * ramp(height, 1450.0, 1412.0)
    fine = 5.9 * np.exp(-(((pull + 54.0) / 9.0) ** 2))
    free = ramp(abs(front), 57.0, 111.0) * ramp(width, 201.0, 151.0)
    return free * (wool + rise * ridges + neck * fine)


def sleeve(points, height):
    """Surplus length bunches at the elbow, with a long fall from the sleeve head."""
    x, _, front = points.T
    levels = [865, 968, 1110, 1265, 1410]
    across = abs(x) - np.interp(height, levels, [310, 285, 252, 231, 202])
    depth = front - np.interp(height, levels, [24, -4, -23, -16, -12])
    angle = np.arctan2(-depth, across)
    z = height + np.sign(x) * 5.8
    fold = bank(
        angle,
        z,
        [
            (931, -1.45, 1.35, -17.0, 9.0, 3.8),
            (964, -0.53, 1.09, -16.0, 9.2, 4.6),
            (1009, -0.15, 0.96, 27.0, 10.4, 6.4),
            (1046, -1.14, 1.21, 17.0, 10.2, 7.5),
            (1075, -0.83, 1.02, -8.0, 8.3, 5.8),
            (1110, -0.40, 1.25, 31.0, 12.0, 6.4),
            (1162, 0.49, 1.22, -10.0, 11.8, 5.1),
            (1223, -0.75, 1.28, -51.0, 15.0, 6.1),
            (1284, 1.04, 0.76, 58.0, 14.2, 5.5),
        ],
    )
    crown = ramp(height, 1190.0, 1306.0) * ramp(height, 1426.0, 1358.0)
    plait = across + 0.072 * (z - 1350) + 2.7 * np.sin(0.058 * z)
    fold += 6.3 * crown * np.exp(-(((plait + 9.0) / 12.6) ** 2))
    # Do not pull the wool back into the compressed linen at full flexion.
    return ramp(across, -54.0, -3.0) * np.maximum(fold, 0.15 * fold)
