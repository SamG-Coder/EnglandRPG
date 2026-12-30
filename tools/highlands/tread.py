"""The map on which he walks against the earth that is drawn. The map has one
height for every quarter of a metre, and ruts, prints and small banks are finer.
What stands more than ten centimetres over the map is a wall to the game, so
along every way the map is lifted until nothing does."""
import numpy as np

# this much of the drawn earth may stand over the map
MOST = .075


def lifted(land, z, lower, pitch, reach=1.9, parts=4):
    """The heights z of a map, rows from south to north, lifted near the ways."""
    j, i = (v.ravel() for v in np.meshgrid(np.arange(z.shape[0]-1), np.arange(z.shape[1]-1), indexing='ij'))
    x, y = lower[0]+i*pitch, lower[1]+j*pitch
    on = np.zeros(len(x), bool)
    for way in land.ways:
        near, off, _ = way.near(x+.5*pitch, y+.5*pitch, way.half+reach)
        on[near] |= abs(off) < way.half+reach
    i, j, x, y = (v[on] for v in (i, j, x, y))
    # how far the earth of each cell stands over what lies between its four corners
    over = np.zeros(len(x))
    for a in np.arange(parts)/parts:
        for b in np.arange(parts)/parts:
            between = (z[j, i]*(1.-a)+z[j, i+1]*a)*(1.-b)+(z[j+1, i]*(1.-a)+z[j+1, i+1]*a)*b
            over = np.maximum(over, land.height(x+a*pitch, y+b*pitch)-between-MOST)
    more = np.zeros_like(z)
    for u in (0, 1):
        for v in (0, 1):
            np.maximum.at(more, (j+v, i+u), over)
    return z+more


__all__ = ['lifted']
