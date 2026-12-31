"""The real land: the survey of the Wolds round the village, and beyond it the
heights that the horizon needs."""
import json
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import wolds  # noqa: E402

# height of the village's origin above the sea, in metres
DATUM = wolds.DATUM_CM*.01


class Survey:
    """Metres above the village's origin at a point given from there, east and
    north. Up to four kilometres it is the survey of the Environment Agency."""

    def __init__(self):
        self.grids = [g.astype('f4')*.01-DATUM for g in wolds.load_detail()]
        far = json.loads((HERE/'far.json').read_text(encoding="utf8"))
        self.rings = np.array(far['rings'], float)
        z = np.array([[0. if v is None else v for v in row] for row in far['height']])
        self.far = np.concatenate([z, z[:, :1]], 1)-DATUM
        self.middle = np.array(far['centre'])-np.array([485876.5, 464434.5])

    def height(self, x, y):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        reach = np.maximum(abs(x), abs(y))
        out = np.empty(x.shape)
        todo = np.ones(x.shape, bool)
        for grid, (pitch, inner, outer) in zip(self.grids, wolds.TIERS):
            on = todo & (reach <= outer-2.*pitch)
            if on.any():
                half = .5*(grid.shape[0]-1)
                at = [y[on]/pitch+half, x[on]/pitch+half]
                out[on] = ndimage.map_coordinates(grid, at, order=1 if pitch > 2 else 3, mode='nearest')
                todo &= ~on
        if todo.any():
            out[todo] = self.beyond(x[todo], y[todo])
        return out

    def beyond(self, x, y):
        dx, dy = x-self.middle[0], y-self.middle[1]
        r = np.hypot(dx, dy)
        turn = np.degrees(np.arctan2(dx, dy)) % 360.
        ring = np.interp(np.log(np.maximum(r, 1.)), np.log(self.rings), np.arange(len(self.rings)))
        return ndimage.map_coordinates(self.far, [ring, turn/10.], order=1, mode='nearest')


def drop(r):
    """How far the round of the earth takes the land down, less what the air
    bends back."""
    return .87*np.square(r)/(2.*6371000.)
