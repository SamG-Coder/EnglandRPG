"""How much of a light hood goes with the arms.

The cape of a hood lies on the shoulders and on the upper sleeves. A cape that
only follows the chest lets the sleeve through when the arm swings back. So
every corner takes its share from the coat below it.
"""

import numpy as np

#: The share changes from none to all over this distance, in metres.
SEAM = 0.05


def shares(points, coat, sleeve, distance):
    """The share of a sleeve for each point of a cape.

    `sleeve` holds the shares of the corners of the coat. `distance` gives how
    far each of some points is from the nearest of others.
    """
    arm = sleeve > 0.5
    if not arm.any() or arm.all():
        return np.zeros(len(points), "f4")
    lead = distance(points, coat[~arm]) - distance(points, coat[arm])
    return np.clip(0.5 + lead / SEAM, 0, 1).astype("f4")
