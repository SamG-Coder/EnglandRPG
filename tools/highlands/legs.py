"""The heights of the land along the way north, a square of 24 km for each leg of
the journey, from Ordnance Survey's Terrain 50.

    python tools/highlands/legs.py TERRAIN.zip

writes legs.npz beside this file. Contains OS data (c) Crown copyright and
database right 2026, under the Open Government Licence v3.0."""
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE)]
import heights  # noqa: E402

# The national grid at the zero of each leg, on the old road or near it.
ZEROS = {'galtres': (457200., 461300.), 'border': (405900., 639600.), 'drumochter': (263250., 776300.),
         # for the one road: the Wear below Durham, the Tweed above Berwick, and the
         # Tay where it comes out of the hills
         'wear': (428870., 541400.), 'tweed': (399100., 648990.), 'tay': (304620., 743930.)}
WIDE, PITCH = 24000, 100


class Leg:
    """Metres above the zero of a leg, east and north of it."""

    def __init__(self, name):
        kept = np.load(HERE/'legs.npz')
        self.low = kept[f'{name}-corner']-np.array(ZEROS[name])
        self.grid = ndimage.spline_filter(kept[name]*.1, 3)
        self.sea = float(self.at(np.zeros(1), np.zeros(1))[0])
        self.grid = self.grid-self.sea

    def at(self, x, y):
        q = [(np.asarray(v, float)-lo)/PITCH-.5 for v, lo in ((y, self.low[1]), (x, self.low[0]))]
        return ndimage.map_coordinates(self.grid, q, order=3, mode='nearest', prefilter=False)


def main():
    out = {}
    heights.SQUARES.update({(4, 4): 'se', (4, 6): 'nu', (3, 6): 'nt', (4, 5): 'nz', (3, 5): 'ny', (3, 4): 'sd', (5, 4): 'ta', (5, 5): 'ov'})
    for name, (e, n) in ZEROS.items():
        corner = np.floor((np.array([e, n])-.5*WIDE)/PITCH)*PITCH
        z = heights.terrain(sys.argv[1], corner, WIDE, PITCH)
        out[name], out[f'{name}-corner'] = np.rint(10.*z).astype('i2'), corner
        print(name, z.min(), z.max())
    np.savez_compressed(HERE/'legs.npz', **out)


if __name__ == '__main__':
    main()
