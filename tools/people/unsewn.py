"""Clothes without their stitches, for the light form of a woman.

Every stitch at a hem or a seam is a little tube of its own. From where a light
woman is seen nobody makes them out, but they take a quarter of the faces of her
gown, and thinned to a face or two each they stand off the cloth as shards.
"""

import numpy as np

#: A piece of cloth no longer than this many metres is a stitch.
STITCH = 0.012


def pieces(t, count):
    """For each corner the first corner of the piece it belongs to."""
    name = np.arange(count)
    while True:
        new = name.copy()
        np.minimum.at(new, t, name[t].min(1, keepdims=True))
        new = new[new]
        if (new == name).all():
            return name
        name = new


def unsewn(v, t):
    """The faces that are not part of a stitch."""
    name = pieces(t, len(v))
    low, high = np.full((len(v), 3), np.inf), np.full((len(v), 3), -np.inf)
    np.minimum.at(low, name, v[:, :3])
    np.maximum.at(high, name, v[:, :3])
    return t[((high - low).max(1) > STITCH)[name[t[:, 0]]]]
