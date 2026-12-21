"""Broken compression folds worn into a cut, before live secondary motion."""

import numpy as np


def bank(angle, level, creases):
    """Arch interrupted crests over a round section and turn the underside."""
    field = np.zeros_like(level)
    for height, centre, reach, slope, width, depth in creases:
        x = np.arctan2(np.sin(angle - centre), np.cos(angle - centre))
        path = height + slope * x + 4.5 * np.sin(3.1 * x + centre) + 3.5 * x * x
        wrap = np.exp(-((x / reach) ** 2))
        u = (level - path) / width
        field += depth * wrap * (np.exp(-(u * u)) - 0.29 * np.exp(-(((u - 1.41) / 0.72) ** 2)))
    return field


def hose(angle, z, side, h):
    """Leave the shin face quiet. Ease collects at the ankle and knee."""
    scale = z - h * np.minimum(0.5, 0.00085 * z)
    return bank(
        angle,
        scale,
        [
            (128.0, 3.44, 1.3, 3.0 * side, 5.4, 3.6),
            (144.0, 2.59, 1.26, -8.0 * side, 6.9, 5.1),
            (152.0, 4.43, 0.82, -8.0 * side, 7.0, 4.0),
            (172.0 + 4.0 * side, 3.62, 1.3, 16.0 * side, 6.0, 4.8),
            (192.0, 2.32, 1.16, -6.0, 5.5, 3.9),
            (221.0, 3.74, 1.2, 12.0 * side, 10.0, 2.8),
            (396.0 + 7.0 * side, 4.08, 0.95, 13.0, 10.0, 2.4),
            (417.0, 2.7, 0.91, -10.0, 8.0, 3.6),
            (435.0 + 6.0 * side, 3.78, 1.08, 12.0 * side, 7.0, 5.6),
            (450.0, 2.93, 1.61, -14.0 * side, 7.0, 5.5),
            (472.0 + 3.0 * side, 4.9, 0.66, 11.0, 5.6, 3.9),
            (496.0, 1.67, 0.74, 14.0, 7.0, 2.6),
            (510.0, 2.46, 0.88, 20.0, 9.0, 4.0),
            (544.0 - 4.0 * side, 3.78, 1.12, 12.0, 12.0, 3.4),
        ],
    )
