"""Sparse refuges on rough dale grazing, with the high ground kept open.

Reconstruction and creative positions. See docs/engineering/holding/dale.md.
Each row gives a TreeGen stock ID, east/north metres, turn in radians and scale.
Separate groups by a blank line. The two surfaces have disjoint height queries.
"""
import json

import numpy as np

import holding_litter
from holding_routes import _shore_distance


NORTH = (
    ('thorn-open', 108.71, 145.45, -1.282, 1.09),
    ('sloe', 106.10, 143.82, 1.577, 0.72),
    ('thicket', 113.85, 150.78, 2.979, 0.85),

    ('thorn', 156.09, 174.97, 0.203, 1.00),
    ('thicket', 159.61, 173.47, 0.286, 0.87),
    ('sloe', 153.88, 171.84, -1.873, 0.66),
    ('sloe', 162.36, 173.69, 1.736, 0.64),
)

EAST = (
    ('sloe', 66.11, -33.89, -1.841, 1.11),
    ('thorn-open', 67.54, -28.07, 0.484, 0.98),
    ('thicket', 62.49, -34.22, -0.231, 0.77),

    ('thicket', 87.00, -75.99, 1.629, 1.05),

    ('thorn', 125.34, -91.13, -1.943, 0.84),
    ('sloe', 123.57, -94.30, 1.440, 0.97),
    ('thorn-open', 127.22, -95.60, 2.545, 0.75),
    ('thicket', 121.41, -95.76, 2.595, 0.76),

    ('elm-young', 207.65, 16.43, -0.364, 0.83),
    ('thorn-open', 207.38, 11.53, 0.049, 0.81),
    ('thicket', 212.37, 15.97, 0.394, 0.68),

    ('sloe', 216.45, -105.34, -1.244, 1.10),
    ('thicket', 215.97, -102.60, 1.817, 0.66),

    ('thorn', 190.96, -92.67, 0.166, 1.01),
    ('thicket', 188.76, -90.15, -1.233, 0.66),
    ('sloe', 187.27, -93.26, 0.369, 0.75),
    ('sloe', 189.43, -87.33, -2.976, 0.94),

    ('thorn', 262.93, 60.89, 1.712, 0.99),
    ('sloe', 259.53, 61.67, -1.104, 0.81),

    ('thorn-open', 272.05, -146.52, 1.536, 0.81),
    ('sloe', 269.80, -147.51, -1.678, 0.68),
    ('thicket', 273.75, -143.03, 2.159, 0.98),
)

CHALK = (
    ('thorn', 31.54, -122.34, 2.239, 0.86),
    ('sloe', 32.23, -119.01, 2.274, 0.93),
    ('thicket', 26.67, -119.52, -1.931, 0.79),

    ('thicket', 74.99, -152.01, -1.931, 0.89),

    ('thorn-open', 85.53, -186.77, 2.703, 0.77),
    ('thicket', 84.64, -189.55, -2.833, 0.78),
    ('sloe', 89.52, -188.89, -1.452, 0.64),
    ('thicket', 91.23, -186.65, 0.122, 0.68),
    ('sloe', 92.19, -190.97, 2.419, 0.94),

    ('thorn', 62.14, -214.36, -1.602, 0.81),
    ('thicket', 65.54, -215.70, -2.095, 0.92),
    ('sloe', 62.52, -217.87, 3.249, 0.83),

    ('thorn-open', 57.15, -248.97, -0.204, 0.81),
)

POOL = (
    ('sloe', -23.63, -297.02, 0.522, 1.09),
    ('thorn-open', -26.63, -302.92, -1.069, 0.94),

    ('thorn-open', -19.88, -287.98, -1.039, 1.04),
    ('thicket', -23.69, -290.83, 3.127, 0.93),

    ('sloe', 9.17, -322.15, -2.998, 1.08),
    ('thicket', 3.34, -331.39, -0.750, 0.88),

    ('salix', -49.18, -335.59, 1.216, 0.81),
    ('sallow', -50.77, -339.69, 1.010, 0.83),
    ('sloe', -46.13, -336.68, 2.027, 0.85),

    ('sallow', -56.68, -354.13, -1.719, 0.77),

    ('thorn-open', -48.85, -361.49, -2.609, 0.81),
    ('thicket', -51.92, -360.42, -2.619, 0.86),
    ('sloe', -52.26, -363.12, 2.461, 0.66),
    ('sloe', -54.53, -361.67, 2.234, 0.74),

    ('thorn', 0.59, -390.19, 2.482, 1.03),
    ('sloe', 0.41, -393.84, 0.102, 0.98),
)

FAR = (
    ('thorn', 350.80, 565.05, 1.361, 1.10),
    ('thicket', 354.37, 563.44, -2.534, 0.82),
    ('sloe', 348.10, 562.18, -2.623, 0.86),
    ('thicket', 350.81, 559.48, 0.108, 0.64),

    ('thorn-open', 364.99, 532.03, 2.333, 1.12),
    ('thicket', 362.26, 534.39, -1.468, 0.76),

    ('elm-young', 386.08, 361.02, 2.565, 0.94),
    ('thorn', 384.51, 366.76, -0.207, 0.86),
    ('sloe', 383.06, 356.83, 2.204, 0.95),
    ('thorn-open', 388.69, 365.80, 2.714, 0.85),
    ('thicket', 384.79, 353.95, -0.255, 0.84),

    ('thorn-open', 392.97, 252.02, -2.647, 1.06),
    ('sloe', 389.75, 251.81, 1.257, 0.90),
    ('thicket', 395.28, 255.22, 1.529, 0.79),
    ('sloe', 393.60, 257.38, 0.014, 0.82),
)

NEAR = NORTH + EAST + CHALK + POOL


def _place(surface, rows, radii, directory):
    # The twelve samples give the same initial bearing as the yard trees.
    # Some thorn stools have several basal rings across the slope. Settle
    # them against *all* the bark feet before exporting either list.
    a = np.arange(12)*np.pi/6.
    local, trunks = [], []
    for key, x, y, turn, size in rows:
        r = radii[key]*size
        z = float(surface.height(x+r*np.cos(a), y+r*np.sin(a)).min())-.035
        local.append(dict(species=key, root=[x, y, z], angle=turn, scale=size))
        trunks.append([x-r, y-r, x+r, y+r])
    holding_litter.seat(surface, local, directory)
    return local, trunks


def add(ground, hills, directory, walls, plants):
    """Append the existing seven recipes without touching earlier placements."""
    stock = json.loads((directory/'trees/species.json').read_bytes())
    radii = {row['id']: row['recipe']['radius'] for row in stock['plants']}
    x, y = np.array([(x, y) for _, x, y, _, _ in NEAR]).T
    if np.any(ground.arable(x, y) > .001) or np.any(_shore_distance(x, y) < 5.8):
        raise ValueError('Dale tree in a field or too close to the pond planting')
    near, local = _place(ground, NEAR, radii, directory)
    far, beyond = _place(hills, FAR, radii, directory)
    plants.extend(near+far)
    walls.extend(local+beyond)
    print('DALE', len(near), 'on village terrain,', len(far), 'on outer hills', flush=True)
