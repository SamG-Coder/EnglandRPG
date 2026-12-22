"""Where the shirt and the cote are cut, and how the warp hangs in each panel.

Front and back run in one length from the hem to the shoulder. Both sleeves
include their caps. The grain breaks only under the side seams, the sleeve
seams, the armholes and along the top of each shoulder.
"""

import numpy as np

from . import chart, shoulders, tailor

FRONT, BACK, LEFT, RIGHT = range(4)


def cuts(pattern):
    trunk, left, right, upper = [
        np.empty((p.nodes.shape[0] - 1, p.nodes.shape[1] - 1), bool) for p in pattern.cloth
    ]
    side = np.arange(tailor.BODY)
    back = (side >= tailor.BODY // 4) & (side < 3 * tailor.BODY // 4)
    trunk[:] = back
    sewn = tailor.AROUND + tailor.HALF
    flap = np.arange(tailor.ARM) >= sewn
    # Follow the turned armhole. Cells under its strip go to either side.
    row, col = np.indices(upper.shape) + 0.5
    centre = tailor.CHEST / 4
    across = np.abs(col - tailor.CHEST / 2)
    cap = np.hypot((across - centre) / shoulders.HALF, row / shoulders.CAP) < 1.0
    rear = across < centre
    first = col < tailor.CHEST / 2
    sleeves = [
        [(panel, np.broadcast_to(part, cells.shape), sewn) for part in (~flap, flap)]
        for panel, cells in ((LEFT, left), (RIGHT, right))
    ]
    # Both edges of the seam need their own chart, and only one a new node.
    for parts in sleeves:
        panel, cells, _ = parts[0]
        parts[0] = (panel, cells, None)
    return [
        [(FRONT, ~trunk, None), (BACK, trunk, None)],
        *sleeves,
        [
            (FRONT, ~cap & ~rear, None),
            (BACK, ~cap & rear, None),
            (LEFT, cap & first, None),
            (RIGHT, cap & ~first, None),
        ],
    ]


def lay(pattern, detail):
    """Charts of every grid in millimetres of flat cloth, at render density."""
    sheets = chart.lay(pattern, cuts(pattern))
    return [[sheet.refine(detail) for sheet in grid] for grid in sheets]
