"""Deterministic initial conditions for relaxed seams and gathers."""

import numpy as np

from .panels import ramp


def gathers(arc, depth, spacing, seed, length):
    """Scattered folds in arc/depth coordinates (arc is one turn).

    Their ends can fan and close up. A trough with an off-centre shoulder
    makes a pressed return rather than a sinusoidal corrugation.
    """
    rng = np.random.default_rng(seed)
    count = round(1140 / spacing)
    positions = np.arange(count) + rng.uniform(-0.33, 0.33, count)
    spacing = 1140 / count
    result = np.zeros_like(arc)
    for start in positions:
        span = length * rng.uniform(0.46, 1.42)
        width = spacing * rng.uniform(0.085, 0.20) * (1 + 0.64 * depth)
        tilt = np.sin(start * 4 * np.pi / count) * 0.077 + rng.uniform(-0.03, 0.03)
        delta = arc - start / count - depth * tilt
        r = 1140 * (delta - np.rint(delta)) / width
        r += 0.52 * np.sin(rng.uniform(-np.pi, np.pi) + depth * rng.uniform(4.0, 15.0))
        shoulder = np.exp(-0.36 * (r - rng.choice([-1.0, 1.0]) * 1.32) ** 2)
        fold = 0.55 * shoulder - np.exp(-0.88 * r * r)
        result += fold * rng.uniform(0.71, 1.11) * ramp(depth, span, 0.08 * span)
    return result


def bias_creases(x, y, z):
    """Short drag folds radiating from the leg openings toward the hips."""
    rng = np.random.default_rng(1368)
    result = np.zeros_like(x)
    for side in (-1, 1):
        for front in (-1, 1):
            u = side * x + 0.24 * (133 - front * z)
            for _ in range(7):
                t = y - rng.uniform(686.0, 785.0) - u * rng.uniform(0.06, 0.46)
                t -= 7 * np.sin(u / rng.uniform(32.0, 56.0) + rng.uniform(0.0, 6.0))
                line = t / rng.uniform(3.0, 9.0)
                fold = np.exp(-0.89 * (line - 0.77) ** 2) - 0.85 * np.exp(
                    -0.65 * (line + 1.05) ** 2
                )
                span = (u - rng.uniform(64.0, 181.0)) / rng.uniform(40.0, 88.0)
                result += fold * np.exp(-span * span) * ramp(front * z, -10.0, 90.0)
    return result
