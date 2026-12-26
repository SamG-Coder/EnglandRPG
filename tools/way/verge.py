"""Grass beside a trodden way, as it stands in Wharram Percy.

The pieces of the village were laid by hand and look right. MUCH and SORTS were
counted there round its cartway: how many tufts stand on a square metre at each
distance from the trodden ground, and which. The road to York and York itself
take the same, so that a way looks alike wherever he walks."""
import numpy as np
from scipy import ndimage

STEP = .25
REACH = 9.                                # so far from trodden ground it goes
# metres from trodden ground, and tufts on a square metre there
FAR = np.array([0., .25, .75, 1.5, 2.5, 4., 6.5, 9.])
MUCH = np.array([2.2, 3.0, 2.8, 2.8, 2.4, 1.75, 1.0, .75])
# name, how many there are, and how often each stands within one metre, from one
# to two, from two to four and from four to eight metres
SORTS = [('Cartway | Cropped blades', 24, 1605, 1528, 611, 27), ('Pasture | Rising', 5, 60, 424, 1178, 962), ('Pasture | Low sprays', 5, 168, 535, 899, 774),
         ('Wayside | Grazed', 3, 181, 561, 754, 216), ('Wayside | Short edge', 2, 368, 489, 323, 54), ('Pasture | Combed', 4, 170, 337, 784, 577),
         ('Pasture | Close bite', 5, 6, 109, 951, 1712), ('Wayside | Bent', 3, 19, 280, 598, 195), ('Pasture | Stubble', 4, 119, 209, 333, 356),
         ('Wayside | Ribwort', 2, 99, 225, 164, 60), ('Wayside | Rough pasture', 2, 1, 44, 272, 173), ('Wayside | Cropped tufts', 3, 22, 107, 182, 88),
         ('Grazing | Grazed fans', 4, 13, 83, 203, 225), ('Wayside | Bent tips', 2, 69, 120, 98, 24), ('Wayside | Short runners', 3, 29, 102, 152, 70),
         ('Wayside | Daisy', 2, 64, 101, 79, 35), ('Wayside | Wall', 2, 17, 53, 163, 98), ('Grazing | New growth', 3, 2, 37, 161, 444),
         ('Grazing | Flattened', 4, 44, 45, 74, 46), ('Grazing | Torn ends', 3, 20, 31, 35, 20), ('Grazing | Sheltered', 3, 21, 20, 20, 20)]
SHARE = np.cumsum(np.array([row[2:] for row in SORTS], float), 0)
SHARE = SHARE/SHARE[-1]
SIZE = .82, 1.16


def much(far):
    """Tufts on a square metre so far from trodden ground."""
    return np.interp(far, FAR, MUCH, right=0.)


def pick(far, r, which):
    """The name of a piece for each place: r and which are numbers from zero to one."""
    band = np.digitize(far, (1., 2., 4.))
    # Between two bands the one goes over into the other.
    k = (r[None] > SHARE[:, band]).sum(0)
    k = np.minimum(k, len(SORTS)-1)
    out = np.empty(len(far), object)
    for i in np.unique(k):
        name, count = SORTS[i][:2]
        on = k == i
        n = np.minimum((which[on]*count).astype(int), count-1)
        out[on] = [f'{name} {v+1:02}' for v in n]
    return out


class Trodden:
    """How far it is to the next trodden ground. on(x, y) tells where it is
    trodden, near(x, y) where one has to look."""

    def __init__(self, lower, upper, near, on, step=STEP):
        self.step = step
        self.lower = np.floor(np.asarray(lower, float)/step)*step
        n = np.ceil((np.asarray(upper, float)-self.lower)/step).astype(int)+1
        some = np.zeros(n, bool)
        full = np.zeros(n, bool)
        for i in range(0, n[0], 400):
            x, y = np.meshgrid(self.lower[0]+(np.arange(i, min(i+400, n[0]))+.5)*step, self.lower[1]+(np.arange(n[1])+.5)*step, indexing='ij')
            ok = near(x.ravel(), y.ravel())
            some[i:i+400] = ok.reshape(x.shape)
            row = np.zeros(x.size, bool)
            if ok.any():
                row[ok] = on(x.ravel()[ok], y.ravel()[ok])
            full[i:i+400] = row.reshape(x.shape)
        # A single worn spot in the turf is no way.
        full = ndimage.binary_opening(full, np.ones((3, 3)))
        self.full = full
        self.far = (ndimage.distance_transform_edt(~full)*step-.5*step).clip(0.) if full.any() else np.full(n, 1e3)

    def at(self, x, y):
        i, j = (np.clip(np.floor((np.asarray(v)-lo)/self.step).astype(int), 0, n-1) for v, lo, n in zip((x, y), self.lower, self.far.shape))
        return self.far[i, j]
