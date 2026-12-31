"""Rooms that are added to the finished village, in the form that
src/scene/annex.rs reads: meshes, what blocks the way, seats, and lanterns. Its
materials are the village's own maps, named and not brought along, and the
charts of its painted walls, which lie beside it."""
import json
from pathlib import Path

import numpy as np
from scipy import ndimage

import kit
import street
import wares

LIMEWASH = .012                  # how much a limed wall reflects, as the village has it


class Village:
    """What the prepared village says about itself."""

    def __init__(self, path):
        self.path = Path(path)
        text = self.path.with_suffix('.json').read_text(encoding="utf8")
        read = json.JSONDecoder().raw_decode
        after = lambda key, sign: read(text, text.index(sign, text.index(f'"{key}"')))[0]
        count = lambda key: int(text[text.index(f'"{key}"')+len(key)+2:].lstrip(' :').split(',')[0])
        self.count = count('vertices')
        self.rows, first = {}, 0
        for row in after('parts', '['):
            self.rows[row['name']] = first, row['triangles']
            first += row['triangles']
        self.maps = json.loads(self.path.with_suffix('.surfaces.json').read_text(encoding="utf8"))['maps']

    def part(self, name, whole=False):
        """The places and faces of a part, or all that its corners say."""
        first, n = self.rows[name]
        file = self.path.with_suffix('.bin')
        f = np.array(np.memmap(file, '<u4', 'r', offset=self.count*64+12*first, shape=(n, 3)))
        low = int(f.min())
        v = np.memmap(file, '<f4', 'r', offset=low*64, shape=(int(f.max())+1-low, 16))
        return np.array(v if whole else v[:, :3], float), f-np.uint32(low)

    def surface(self, name):
        """The mean colour, the mean roughness and the size of a map."""
        row = self.maps[name]
        source = np.memmap(self.path.with_suffix('.maps'), '<u4', 'r')
        a = row['address']
        w, h = int(source[a]), int(source[a+1])
        colour = np.array(source[a+2:a+2+w*h]).view('u1').reshape(-1, 4)[::7, :3]/255.
        dull = np.array(source[a+2+2*w*h:a+2+3*w*h]).view('u1').reshape(-1, 4)[::7, 1].mean()/255.
        return (((colour+.055)/1.055)**2.4).mean(0), dull, row['metres']


    def plaster(self, name, wall, texel):
        """What a wall with this map looks like at places in metres of it:
        colour, slope and roughness, averaged over so wide a texel."""
        row = self.maps[name]
        source = np.memmap(self.path.with_suffix('.maps'), '<u4', 'r')
        a = row['address']
        w, h = int(source[a]), int(source[a+1])
        k = max(1, int(round(texel*w/row['metres'][0])))
        colour, slope, dull = (np.array(source[a+2+n*w*h:a+2+(n+1)*w*h]).view('u1').reshape(h, w, 4)[..., :3]/255. for n in range(3))
        colour = ((colour+.055)/1.055)**2.4
        small = np.concatenate([colour, slope*2.-1., dull[..., 1:2]], -1)[:h//k*k, :w//k*k].reshape(h//k, k, w//k, k, 7).mean((1, 3))

        def at(x, y):
            u = wall.metres(np.stack([x, y], -1))/row['metres']*[w//k, h//k]-.5
            p = [u[..., 1], u[..., 0]]
            v = np.stack([ndimage.map_coordinates(small[..., c], p, order=1, mode='grid-wrap') for c in range(7)], -1)
            lie = wall.slopes(v[..., 3:5])
            return v[..., :3]*wall.tint, np.concatenate([lie, v[..., 5:6]], -1), v[..., 6]
        return at


def kept(o):
    """The same without arrays, to the millimetre."""
    if isinstance(o, dict):
        return {k: kept(v) for k, v in o.items()}
    if isinstance(o, (list, tuple, np.ndarray)):
        return [kept(v) for v in o]
    return round(float(o), 4) if isinstance(o, (float, np.floating)) else o


class Annex:
    def __init__(self, village, limit=600_000):
        self.village, self.limit = village, limit
        self.parts, self.boxes, self.lamps, self.fires, self.patches = [], [], [], [], {}
        self.charts = {}
        self.seats = []

    def part(self, name, mesh, role='surface', chart=None):
        """chart names a map of its own that covers the whole part."""
        self.parts.append((name, wares.righted(mesh).arrays(), role, chart))

    def chart(self, name, record):
        self.charts[name] = record

    def block(self, corners):
        """Shuts a turned rectangle of the floor with upright boxes that keep
        within it, but for their tips."""
        a, b, c, d = (np.asarray(p, float) for p in corners)
        long, wide = np.linalg.norm(b-a), np.linalg.norm(d-a)
        n, m = max(1, int(round(long/.22))), max(1, int(round(wide/.22)))
        lean = abs((b-a)/long)
        half = np.array([lean[0]*long/n+lean[1]*wide/m, lean[1]*long/n+lean[0]*wide/m])*.5-.02
        for i in range(n):
            for j in range(m):
                p = a+(b-a)*(i+.5)/n+(d-a)*(j+.5)/m
                self.boxes.append([*(p-half), *(p+half)])

    def hang(self, at, along):
        """A lantern whose grip is there. It burns from dusk to dawn."""
        row = [*map(float, at), float(np.arctan2(along[1], along[0]))]
        if not self.lamps:
            frame, horn = street.lantern()
            self.part('Lantern', frame)
            self.part('Lantern horn', horn, 'lamp_horn')
        self.lamps.append(row)
        for name in ('Lantern', 'Lantern horn'):
            self.patches.setdefault(name, []).append([*row, 1., 0., 0.])

    def write(self, path):
        used = sorted({int(k) for _, (v, _), _, chart in self.parts if chart is None for k in np.unique(v[:, 12])})
        names = [kit.KINDS[k] for k in used if kit.KINDS[k] != 'plain']
        rows, faces, first, header = [], [], 0, []
        looks = {kit.KIND[name]: (k, *self.village.surface(name)) for k, name in enumerate(names)}
        charts = list(self.charts)
        for name, (v, f), role, chart in self.parts:
            full = np.zeros((len(v), 16), '<f4')
            full[:, :3], full[:, 4:7], full[:, 8:11] = v[:, :3], v[:, 3:6], v[:, 6:9]
            full[:, 3], full[:, 7], full[:, 14] = v[:, 9], .04, -1.
            for kind, (k, mean, dull, metres) in looks.items():
                ids = v[:, 12].astype(int) == kind
                full[ids, 8:11] = np.clip(v[ids, 6:9]/mean, .001, 2.)
                full[ids, 12:14], full[ids, 14] = v[ids, 10:12]/metres, k
                full[ids, 3] = np.clip(v[ids, 9]/dull, .05, 1.)
                if kit.KINDS[kind] == 'limewash':
                    full[ids, 7] = LIMEWASH
            if chart is not None:
                full[:, 12:14], full[:, 14], full[:, 7] = v[:, 10:12], len(names)+charts.index(chart), LIMEWASH
            rows.append(full)
            faces.append(f.astype('<u4')+np.uint32(first))
            first += len(v)
            header.append(dict(name=name, triangles=len(f), role=role))
            print(f'{len(v):8} {name}')
        if first > self.limit:
            raise ValueError(f'{first} corners, and {self.limit} are allowed')
        maps = [[name, self.village.maps[name]['sha256']] for name in names]
        site = dict(lower=[-201., -327.], shape=[1, 1], height_mm=[-60000])
        data = dict(version=1, vertices=first, triangles=sum(map(len, faces)), parts=header, maps=maps, ground=site,
                    barriers=np.round(self.boxes, 3).tolist(), interiors=[], patches=self.patches, bare=[], lamps=self.lamps, seats=kept(self.seats), fires=self.fires)
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        data['charts'] = [f'{path.stem}-{name}' for name in charts]
        for name, record in self.charts.items():
            record.tofile(path.with_name(f'{path.stem}-{name}.maps'))
        with path.with_suffix('.bin').open('wb') as out:
            for chunk in rows+faces:
                out.write(chunk.tobytes())
        path.write_text(json.dumps(data, separators=(',', ':'), allow_nan=False)+'\n', encoding="utf8")
        print('ROOMS', first, 'corners', data['triangles'], 'triangles', len(self.boxes), 'boxes', names)
