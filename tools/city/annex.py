"""Rooms that are added to the finished village, in the form that
src/scene/annex.rs reads: meshes, what blocks the way, and lanterns. Its
materials are the village's own maps, named and not brought along."""
import json
from pathlib import Path

import numpy as np

import kit
import street
import wares


class Village:
    """What the prepared village says about itself."""

    def __init__(self, path):
        self.path = Path(path)
        text = self.path.with_suffix('.json').read_text()
        read = json.JSONDecoder().raw_decode
        after = lambda key, sign: read(text, text.index(sign, text.index(f'"{key}"')))[0]
        count = lambda key: int(text[text.index(f'"{key}"')+len(key)+2:].lstrip(' :').split(',')[0])
        self.count = count('vertices')
        self.rows, first = {}, 0
        for row in after('parts', '['):
            self.rows[row['name']] = first, row['triangles']
            first += row['triangles']
        self.maps = json.loads(self.path.with_suffix('.surfaces.json').read_text())['maps']

    def part(self, name):
        """The places and faces of a part."""
        first, n = self.rows[name]
        file = self.path.with_suffix('.bin')
        f = np.array(np.memmap(file, '<u4', 'r', offset=self.count*64+12*first, shape=(n, 3)))
        low = int(f.min())
        v = np.memmap(file, '<f4', 'r', offset=low*64, shape=(int(f.max())+1-low, 16))
        return np.array(v[:, :3], float), f-np.uint32(low)

    def surface(self, name):
        """The mean colour, the mean roughness and the size of a map."""
        row = self.maps[name]
        source = np.memmap(self.path.with_suffix('.maps'), '<u4', 'r')
        a = row['address']
        w, h = int(source[a]), int(source[a+1])
        colour = np.array(source[a+2:a+2+w*h]).view('u1').reshape(-1, 4)[::7, :3]/255.
        dull = np.array(source[a+2+2*w*h:a+2+3*w*h]).view('u1').reshape(-1, 4)[::7, 1].mean()/255.
        return (((colour+.055)/1.055)**2.4).mean(0), dull, row['metres']


class Annex:
    def __init__(self, village, limit=300_000):
        self.village, self.limit = village, limit
        self.parts, self.boxes, self.lamps, self.patches = [], [], [], {}

    def part(self, name, mesh, role='surface'):
        self.parts.append((name, wares.righted(mesh).arrays(), role))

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
        used = sorted({int(k) for _, (v, _), _ in self.parts for k in np.unique(v[:, 12])})
        names = [kit.KINDS[k] for k in used if kit.KINDS[k] != 'plain']
        rows, faces, first, header = [], [], 0, []
        looks = {kit.KIND[name]: (k, *self.village.surface(name)) for k, name in enumerate(names)}
        for name, (v, f), role in self.parts:
            full = np.zeros((len(v), 16), '<f4')
            full[:, :3], full[:, 4:7], full[:, 8:11] = v[:, :3], v[:, 3:6], v[:, 6:9]
            full[:, 3], full[:, 7], full[:, 14] = v[:, 9], .04, -1.
            for kind, (k, mean, dull, metres) in looks.items():
                ids = v[:, 12].astype(int) == kind
                full[ids, 8:11] = np.clip(v[ids, 6:9]/mean, .001, 2.)
                full[ids, 12:14], full[ids, 14] = v[ids, 10:12]/metres, k
                full[ids, 3] = np.clip(v[ids, 9]/dull, .05, 1.)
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
                    barriers=np.round(self.boxes, 3).tolist(), interiors=[], patches=self.patches, bare=[], lamps=self.lamps)
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.with_suffix('.bin').open('wb') as out:
            for chunk in rows+faces:
                out.write(chunk.tobytes())
        path.write_text(json.dumps(data, separators=(',', ':'), allow_nan=False)+'\n')
        print('ROOMS', first, 'corners', data['triangles'], 'triangles', len(self.boxes), 'boxes', names)
