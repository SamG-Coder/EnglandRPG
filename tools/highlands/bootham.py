"""The lane from the end of Bootham to the lock on the road north, for the finished
York: it is added to the city as src/scene/annex.rs does it, so that York itself
stays as it is.

    python tools/highlands/bootham.py FOLDER VILLAGE YORK.json

writes FOLDER/lane-n.json with its payload. The first piece of the road has the
same lane, corner for corner, see north_scene.py."""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parent/'city'), str(HERE.parent/'way')]
import build as city_build  # noqa: E402
import kit  # noqa: E402
import north  # noqa: E402
import north_scene  # noqa: E402
import tread  # noqa: E402
import wood  # noqa: E402
from weather import smooth  # noqa: E402

PITCH = north_scene.PITCH
# where the street ends, in the measures of York, and the metres of the lane that
# the city shows
END, SHOWS = np.array([-552., 105.5]), 292.
# half the width of the strip, and within which the older ground goes
HALF, INNER = 14.5, 9.
# Before the last houses of the street it is no wider than the road, and has its
# whole width after so many metres.
NARROW, HOUSES, OUT = 5.4, 15., 27.
LEVELS = [(.125, 0., 8., 0.), (.25, 7.8, 24., .008)]


def wide(s):
    """Half the width of the strip after so many metres."""
    return NARROW+(HALF-NARROW)*smooth((np.asarray(s, float)-HOUSES)/(OUT-HOUSES))


class York:
    """What the finished city says about itself."""

    def __init__(self, file):
        self.site = json.loads(file.read_text(encoding="utf8"))
        self.parts = {p['name'] for p in self.site['parts']}
        site = self.site = self.site['site']
        high = site.get('height_mm') or np.fromfile(file.with_suffix('.heights'), '<i2')
        self.high = np.asarray(high).reshape(site['shape'][::-1])*.001
        self.low = np.array(site['lower'])
        self.maps = json.loads(file.with_suffix('.surfaces.json').read_text(encoding="utf8"))['maps']
        self.words = np.memmap(file.with_suffix('.maps'), '<u4', 'r')
        self.trees = {q.stem for q in (file.parent/'trees').glob('*.treegen')}

    def height(self, x, y):
        from scipy import ndimage
        return ndimage.map_coordinates(self.high, [(y-self.low[1])/PITCH, (x-self.low[0])/PITCH], order=1, mode='nearest')

    def tone(self, name):
        """The mean colour of a map and how dull it is, for corners that stand on it."""
        a = self.maps[name]['address']
        w, h = int(self.words[a]), int(self.words[a+1])
        record = np.array(self.words[a+2:a+2+3*w*h])
        colour = record[:w*h].view('u1').reshape(-1, 4)[:, :3]/255.
        return (((colour+.055)/1.055)**2.4).mean(0), record[2*w*h:].view('u1').reshape(-1, 4)[:, 1].mean()/255.


class Lane(north_scene.Piece):
    """The first metres of the first piece."""

    def __init__(self, folder, york):
        super().__init__(folder, north.NAMES[0])
        self.york = york
        self.first, self.last = 0., SHOWS
        # The street goes on into it, so the earth is as bare at its first metre.
        for take in self.land.road().takes:
            take.metres = take.metres+50.
        p = self.land.road().points[0]
        self.zero = np.array([*np.round(p-END, 1), 0.])
        at = np.stack([np.interp(np.arange(0., 190., 2.), self.land.road().metres, self.land.road().points[:, k]) for k in (0, 1)])
        self.zero[2] = np.round(np.mean(self.land.height(*at)-york.height(*(at-self.zero[:2, None]))))

    def near(self, x, y):
        d, s = self.land.road().at(x, y)
        return super().near(x, y)+99.*((d > wide(s)) | (s < .4) & (self.ahead(x, y) < 0.) | (s > SHOWS))

    def ahead(self, x, y):
        """How far in front of the first point of the lane something lies."""
        p = self.land.road().points
        d = kit.unit(p[4]-p[0])
        return (x-p[0, 0])*d[0]+(y-p[0, 1])*d[1]

    def eased(self, x, y, under=0.):
        """How far the strip is lifted at its end and at its sides, to meet the ground of the city."""
        d, s = self.land.road().at(x, y)
        w = np.maximum(smooth((d-wide(s)+5.9)/3.6), smooth((8.-s)/6.4))
        there = self.york.height(x-self.zero[0], y-self.zero[1])+.012*(d < 8.)
        rim = np.maximum(.30*smooth((d-wide(s)+2.1)/1.6), .05*smooth((1.1-s)/.9))
        return w*(there-(self.land.height(x, y)-self.zero[2]))-under*rim

    def pieces(self):
        """The strip and what grows on it, in the measures of York."""
        x0, x1, y0, y1 = self.box(HALF+4., 0.)
        box = [np.floor(x0/64.)*64., np.ceil(x1/64.)*64., np.floor(y0/64.)*64., np.ceil(y1/64.)*64.]
        ground = self.land.sheets(LEVELS, box, self.near)
        v, f = ground.arrays()
        v = v.copy()
        v[:, 2] += self.eased(*v[:, :2].T.astype(float), 1.)
        v[:, :3] -= self.zero.astype('f4')
        self.growth()
        meshes, patches = {'Ground | lane N': (v, f)}, {}
        lost = 0
        for name, rows in self.patches.items():
            rows = np.array(rows, float).reshape(-1, 7)
            if not len(rows) or name in ('Woods beyond', ):
                continue
            d, s = self.land.road().at(*rows[:, :2].T)
            rows = rows[(d < wide(s)-1.2) & (s > 2.) & (s < SHOWS-1.)]
            if name not in self.york.parts and name not in self.stock:
                lost += len(rows)
                continue
            if not len(rows):
                continue
            rows[:, 2] += self.eased(*rows[:, :2].T)
            rows[:, :3] -= self.zero
            patches[name] = rows
            if name not in self.york.parts:
                meshes[name] = self.stock[name].arrays()
        print('copies of kinds that the city does not have:', lost)
        trees = []
        for t in self.plants:
            x, y, z = t['root']
            d, s = (float(q[0]) for q in self.land.road().at(np.array([x]), np.array([y])))
            if t['species'] in self.york.trees and s < SHOWS-1. and 2. < s and d < wide(s)-1.5:
                z += float(self.eased(np.array([x]), np.array([y]))[0])
                trees.append(dict(t, root=np.round(np.array([x, y, z])-self.zero, 3).tolist()))
        return meshes, patches, trees

    def grown(self):
        return self.hedges()

    def woods(self):
        """The city has a country round it already."""

    def outline(self, less, first, last):
        """A closed line round the strip, so many metres within its sides."""
        road = self.land.road()
        on = np.arange(first, last+.1, 2.)
        p = np.stack([np.interp(on, road.metres, road.points[:, k]) for k in (0, 1)], 1)
        d = kit.unit(np.gradient(p, axis=0))
        n = np.stack([-d[:, 1], d[:, 0]], 1)*(wide(on)-less)[:, None]
        return np.round(np.concatenate([p+n, (p-n)[::-1]])-self.zero[:2], 3).tolist()

    def floor(self):
        """The heights on which he walks, on the net of the city, and what is open."""
        road, lock = self.land.road(), north.LOCKS[0]+north_scene.WALKS
        p = road.points[road.metres < lock+4.]-self.zero[:2]
        lo = np.floor((p.min(0)-9.-self.york.low)/PITCH)*PITCH+self.york.low
        n = np.ceil((p.max(0)+9.-lo)/PITCH).astype(int)+1
        x, y = np.meshgrid(lo[0]+np.arange(n[0])*PITCH, lo[1]+np.arange(n[1])*PITCH)
        a, b = x.ravel()+self.zero[0], y.ravel()+self.zero[1]
        z = (self.land.height(a, b)+self.eased(a, b)-self.zero[2]).reshape(x.shape)
        z = tread.lifted(self.land, z+self.zero[2], lo+self.zero[:2], PITCH)-self.zero[2]
        d, s = (q.reshape(x.shape) for q in road.at(a, b))
        z[(d > np.minimum(8., wide(s)-1.)) | (s < .5) | (s > lock+3.)] = -400.
        i, j = np.where(((d < north_scene.LANE) & (s < lock-1.)).T[:-1, :-1])
        return dict(lower=lo.tolist(), shape=[int(v) for v in n], height_mm=np.rint(1000.*z).astype(int).ravel().tolist()), np.array(wood.merged(i, j, PITCH))+np.tile(lo, 2)


def main():
    folder, york = Path(sys.argv[1]), York(Path(sys.argv[3]))
    it = Lane(folder, york)
    meshes, patches, trees = it.pieces()
    used = sorted({kit.KINDS[int(k)] for v, _ in meshes.values() for k in np.unique(v[:, 12])}-{'plain', 'blades', 'pane'})
    names = ['ground', 'sward']+[k for k in used if k != 'ground']
    assert all(k in york.maps for k in names), [k for k in names if k not in york.maps]
    address, mean, dull, metres = {}, {}, {}, {}
    for i, name in enumerate(names):
        k = kit.KIND.get(name, name)
        address[k], metres[k] = i, york.maps[name]['metres'] if np.ndim(york.maps[name]['metres']) == 0 else np.array(york.maps[name]['metres'])
        mean[k], dull[k] = york.tone(name)
    clay = york.site['clay']

    def clayed(x, y):
        far = smooth((x*clay[0]+y*clay[1]-clay[2])/(clay[3]-clay[2]))
        return 1.+(1.-far)[:, None]*(np.array([.950, .938, .908])-1.)
    corners, faces, parts, start = [], [], [], 0
    for name, (v, f) in meshes.items():
        corners.append(city_build.dressed(v, address, mean, dull, metres, clayed))
        faces.append(f.astype('i8')+start)
        parts.append(dict(name=name, triangles=len(f), role='surface'))
        start += len(v)
    v, f = np.concatenate(corners), np.concatenate(faces)
    field, open_ = it.floor()
    bare = it.outline(1., 1., SHOWS)
    head = dict(version=1, vertices=len(v), triangles=len(f), maps=[[n, york.maps[n]['sha256']] for n in names], parts=parts, ground=field, barriers=[],
                interiors=[], patches={k: np.round(r, 4).tolist() for k, r in sorted(patches.items())}, bare=[bare], sunk=[it.outline(HALF-INNER, 16., SHOWS-4.)],
                plants=trees, open=np.round(open_, 3).tolist())
    (folder/'lane-n.json').write_text(json.dumps(head), encoding="utf8")
    with (folder/'lane-n.bin').open('wb') as out:
        out.write(v.astype('<f4').tobytes())
        out.write(f.astype('<u4').tobytes())
    (folder/'zero.json').write_text(json.dumps(it.zero.tolist()), encoding="utf8")
    print('lane N', len(v), 'corners', len(f), 'triangles', len(trees), 'plants', sum(map(len, patches.values())), 'copies', len(open_), 'openings', 'zero', it.zero.tolist())


if __name__ == '__main__':
    main()
