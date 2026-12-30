"""The real heights round Urquhart: Ordnance Survey's Terrain 50, 12 km wide with
50 m to a cell, and 72 km wide with 200 m for the mountains on the horizon. The
shore of the loch comes from OS OpenMap Local.

    python tools/highlands/heights.py TERRAIN.zip OPENMAP.zip

writes heights.npz beside this file out of the two downloads, which the build
itself does not need. Contains OS data (c) Crown copyright and database right
2026, under the Open Government Licence v3.0."""
import io
import struct
import sys
import zipfile
from pathlib import Path

import numpy as np
from scipy import ndimage

HERE = Path(__file__).parent
# The national grid at the zero of the place, the middle of the gate passage, and
# how high the loch stands above the sea in the survey, in metres.
ZERO, LOCH = np.array([253050., 828608.]), 15.6
# the south west corner of each square of the survey, how wide it is, and its cells
SQUARES_KEPT = {'near': (np.array([247050., 822600.]), 12000, 50), 'far': (np.array([217000., 792600.]), 72000, 200)}
SQUARES = {(1, 8): 'ng', (2, 8): 'nh', (3, 8): 'nj', (1, 7): 'nm', (2, 7): 'nn', (3, 7): 'no'}


class Relief:
    """Metres above the loch at a point given from the zero, east and north."""

    def __init__(self):
        kept = np.load(HERE/'heights.npz')
        self.shores = [kept['shores'][a:b] for a, b in zip(kept['parts'][:-1], kept['parts'][1:])]
        self.fine = [(ndimage.spline_filter(kept[name]*.1-LOCH, 3), corner-ZERO, wide, pitch)
                     for name, (corner, wide, pitch) in SQUARES_KEPT.items()]

    def height(self, x, y):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        out, todo = np.empty(x.shape), np.ones(x.shape, bool)
        for grid, (west, south), wide, pitch in self.fine:
            room = np.minimum(np.minimum(x-west, west+wide-x), np.minimum(y-south, south+wide-y))
            on = todo & (room > 2*pitch)
            at = [(q[on]-lo)/pitch-.5 for q, lo in ((y, south), (x, west))]
            out[on] = ndimage.map_coordinates(grid, at, order=3, mode='nearest', prefilter=False)
            todo &= ~on
        out[todo] = 0.
        return out


def drop(r):
    """How far the round of the earth takes the land down, less what the air
    bends back."""
    return .87*np.square(r)/(2.*6371000.)


def terrain(path, corner, wide, pitch):
    """A square of the survey, as means of its cells."""
    z = zipfile.ZipFile(path)
    names = {n.split('/')[-1][:4].lower(): n for n in z.namelist() if n.endswith('.zip')}
    count = wide//50
    out = np.zeros((count, count), 'f4')
    first, last = np.floor(corner/10000.).astype(int), np.floor((corner+wide)/10000.).astype(int)
    for e in range(first[0], last[0]+1):
        for n in range(first[1], last[1]+1):
            name = f"{SQUARES.get((e//10, n//10), '')}{e % 10}{n % 10}"
            if name not in names:
                continue
            q = zipfile.ZipFile(io.BytesIO(z.read(names[name])))
            rows = q.read(next(m for m in q.namelist() if m.endswith('.asc'))).decode().splitlines()
            tile = np.array([row.split() for row in rows[5:205]], 'f4')[::-1]
            x, y = ((v*10000-int(lo))//50+np.arange(200) for v, lo in ((e, corner[0]), (n, corner[1])))
            i, j = (y >= 0) & (y < count), (x >= 0) & (x < count)
            out[np.ix_(y[i], x[j])] = tile[np.ix_(i, j)]
    by = pitch//50
    return out.reshape(count//by, by, count//by, by).mean((1, 3))


def polygons(path, name, box):
    """The rings of a layer of the open map that touch a box."""
    z = zipfile.ZipFile(path)
    b = z.read(next(n for n in z.namelist() if n.endswith(name+'.shp')))
    at = 100
    while at < len(b):
        size = 2*struct.unpack('>I', b[at+4:at+8])[0]
        row = b[at+8:at+8+size]
        at += 8+size
        west, south, east, north = struct.unpack('<4d', row[4:36])
        if west > box[2] or east < box[0] or south > box[3] or north < box[1]:
            continue
        parts, points = struct.unpack('<2I', row[36:44])
        cut = [*struct.unpack(f'<{parts}I', row[44:44+4*parts]), points]
        p = np.frombuffer(row, '<f8', 2*points, 44+4*parts).reshape(-1, 2)
        yield from (p[a:b] for a, b in zip(cut[:-1], cut[1:]))


def main():
    near, far = (terrain(sys.argv[1], *q) for q in SQUARES_KEPT.values())
    corner, wide, _ = SQUARES_KEPT['near']
    rings = [p-ZERO for p in polygons(sys.argv[2], 'SurfaceWater_Area', (*corner, *(corner+wide)))]
    # Only the loch itself, and of it what lies near.
    rings = [p for p in rings if len(p) > 1000]
    np.savez_compressed(HERE/'heights.npz', near=np.rint(10.*near).astype('i2'), far=np.rint(10.*far).astype('i2'),
                        shores=np.concatenate(rings).astype('f4'), parts=np.cumsum([0]+[len(p) for p in rings]))
    print(near.shape, near.max(), far.shape, far.max(), [len(p) for p in rings])


if __name__ == '__main__':
    main()
