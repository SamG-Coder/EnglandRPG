"""Reproducible still cameras. Source metres, positive Z towards the lens."""

import json
import math
from pathlib import Path


def camera(person, aim, angle, distance, lift, fov):
    yaw = person["yaw"]
    c, s = math.cos(yaw), math.sin(yaw)
    x, y, z = aim
    ox, oy, oz = person["origin"]
    at = [ox + x * c + z * s, oy + x * s - z * c, oz + y]
    a = yaw + math.radians(angle)
    eye = [at[0] + distance * math.sin(a), at[1] - distance * math.cos(a), at[2] + lift]
    return dict(eye=eye, aim=at, fov=fov, weather="fair", time={"wind": 15.0})


def write(folder: Path, person, delta, duration=80):
    """Front, two profiles, back and three hand, foot and portrait pairs."""
    height = 0.862 + 0.5 * (delta - 0.01460815)
    waist = 0.82 + 0.63 * (delta - 0.01460815)
    wrist = 0.74 + 110 / 230 * (delta - 0.01460815)
    head = 1.60 + delta - 0.01460815
    fit = max(1.0, (1.7334 + delta) / 1.748)
    views = {
        "standing": [
            camera(person, (0.0, height, 0.0), a, 2.38 * fit, 0.0, 31.7) for a in (0, 90, 180, -90)
        ],
        "linen": [
            camera(person, (0.0, waist, 0.0), a, 1.43 * fit, 0.0, 32.0)
            for a in (0, 90, 180, -90, 42, -143)
        ],
        "detail": [camera(person, (0.0, head, 0.0), a, 1.0, 0.01, 35.0) for a in (0, 45, -45)]
        + [
            camera(person, (0.245 * side, wrist, 0.03), side * 98, 0.60, 0.04, 42.0)
            for side in (-1, 1)
        ]
        + [
            camera(person, (0.073 * side, 0.065, 0.064), side * 33, 0.70, 0.28, 43.0)
            for side in (-1, 1)
        ],
    }
    for key, frames in views.items():
        route = [dict(frame, cut=j == 0) for frame in frames for j in range(duration)]
        keys = ",".join(str(index - 1) for index in range(duration, len(route) + 1, duration))
        (folder / f"{key}-route.json").write_text(json.dumps(route, separators=(",", ":")))
        (folder / f"{key}-keys.txt").write_text(keys)
