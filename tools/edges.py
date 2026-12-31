"""Where somebody is stopped by nothing that he can see.

    python tools/edges.py SCENE.json [ADDED.json ...] [--out PICTURE.png]

One walks from the first view over everything one can reach. Where that ends there
should be a wall, a hedge, a fence, water or a tree at the height of a man. The rest is
listed as stretches, the longest first, in world metres. ADDED are additions to a
prepared village as src/scene/annex.rs reads them."""
from argparse import ArgumentParser
import json
from pathlib import Path

import numpy as np
from scipy import ndimage

import together
import walkable

BODY = .22                       # half the width of him
LOW, HIGH = .30, 1.60            # what lies lower one steps over, what hangs higher one passes
REACH = .80                      # so far from where he is stopped the reason may stand
WALL, FAR = 3.0, 3.6             # and so far if it is higher than that, for one sees a wall sooner
STEEP = .60                      # the ground itself is a reason where it rises or falls so much on a metre
# Nobody is stopped by what grows on the ground, or by a beast.
SOFT = ('Weeds', 'Wayside', 'Pasture', 'Sward', 'Grazing', 'Cartway', 'Dale', 'Fields', 'Furrow', 'Heather', 'Kale', 'Leeks', 'Bed ', 'Water cress', 'Cow', 'Ewe')
BUSHES = {'sloe': 1.0, 'thorn': 1.2, 'thorn-open': 1.1, 'hazel': 1.1, 'thicket': 1.2, 'elder': 1.0, 'elder-old': 1.0, 'sallow': 1.0}


def stops(name):
    """Whether the name of a piece is that of something that stands in the way."""
    return not name.removeprefix('Wharram | ').startswith(SOFT)


class Place:
    """A scene and what was added to it, on one grid."""

    def __init__(self, path, added=()):
        path = Path(path)
        self.head = json.loads(path.read_text(encoding='utf8'))
        site = self.head['site']
        self.z = np.array(walkable.millimetres(path, site), 'f8')/1000.
        self.lower, self.pitch, self.eye = np.array(site['lower']), site['pitch'], np.array(self.head['eye'][:2])
        self.boxes = [np.array(site['barriers'], float).reshape(-1, 4)]
        self.wet = [np.array(site.get('deep', []), float).reshape(-1, 4)]
        self.plants = list(site.get('plants', []))
        self.scenes = [(path, self.head, site['patches'])]
        lent = {}
        for more in added:
            head = json.loads(Path(more).read_text(encoding='utf8'))
            self.boxes = [together.opened(np.concatenate(self.boxes), head.get('open', [])), np.array(head['barriers'], float).reshape(-1, 4)]
            self.plants += head.get('plants', [])
            self.scenes.append((Path(more), head, head['patches']))
            for name, rows in head['patches'].items():
                lent.setdefault(name, []).extend(rows)
            for field in [head['ground'], *head.get('fields', [])]:
                self.lay(field, together.Outlines(head.get('sunk', [])))
        for name in site['patches']:
            site['patches'][name] = site['patches'][name]+lent.get(name, [])

    def lay(self, field, sunk):
        """Added ground, as far as it lies on this map. The old one stays where
        it is higher, but where it sinks or the new one is all there is."""
        i, j = np.rint((np.array(field['lower'])-self.lower)/self.pitch).astype(int)
        new = together.full(field)/1000.
        h, w = new.shape
        a, b, c, d = max(i, 0), max(j, 0), min(i+w, self.z.shape[1]), min(j+h, self.z.shape[0])
        if c > a and d > b:
            part, old = new[b-j:d-j, a-i:c-i], self.z[b:d, a:c]
            only = part > -300.
            if not field.get('only'):
                x, y = np.meshgrid(self.lower[0]+np.arange(a, c)*self.pitch, self.lower[1]+np.arange(b, d)*self.pitch)
                only &= sunk.hold(np.stack([x.ravel(), y.ravel()], 1)).reshape(part.shape)
            self.z[b:d, a:c] = np.where(only, part, np.maximum(part, old))

    def cells(self, p):
        i, j = np.floor((p-self.lower)/self.pitch).astype(int).T
        on = (i >= 0) & (j >= 0) & (i < self.z.shape[1]) & (j < self.z.shape[0])
        return i, j, on

    def shut(self, boxes, grow=0.):
        out = np.zeros(self.z.shape, bool)
        for a, b, c, d in np.concatenate(boxes):
            i0, j0 = np.floor((np.array([a, b])-grow-self.lower)/self.pitch).astype(int)
            i1, j1 = np.ceil((np.array([c, d])+grow-self.lower)/self.pitch).astype(int)
            out[max(j0, 0):max(j1, 0), max(i0, 0):max(i1, 0)] = True
        return out

    def reached(self):
        """Everything where he can stand, from the first view on."""
        free = ndimage.distance_transform_edt(~self.shut(self.boxes+self.wet))*self.pitch > BODY
        free[[0, -1]] = free[:, [0, -1]] = False
        ways, _ = ndimage.label(free)
        i, j, _ = self.cells(self.eye[None])
        here = ways[max(j[0]-4, 0):j[0]+5, max(i[0]-4, 0):i[0]+5]
        return ways == np.bincount(here[here > 0]).argmax()

    def seen(self):
        """The cells in which something stands at the height of a man, and those of
        them where it goes on far over his head."""
        out, self.tall = np.zeros(self.z.shape, bool), np.zeros(self.z.shape, bool)
        for path, head, patches in self.scenes:
            n, m = head['vertices'], head['triangles']
            v = np.memmap(path.with_suffix('.bin'), '<f4', 'r', 0, (n, 16))
            f = np.memmap(path.with_suffix('.bin'), '<u4', 'r', 64*n, (m, 3))
            at = 0
            for part in head['parts']:
                own = f[at:at+part['triangles']]
                at += part['triangles']
                name = part['name']
                if name.startswith(('Ground |', 'Horizon', 'Far ')) or not len(own) or ' turns ' in name:
                    continue
                p = np.asarray(v[own.min():own.max()+1, :3], float)
                if name in patches:
                    if np.ptp(p[:, 2]) < LOW or not stops(name):
                        continue
                    self.copies(out, p, own-own.min(), np.array(patches[name], float).reshape(-1, 7))
                else:
                    self.stands(out, sampled(p, own-own.min(), self.pitch))
        self.stems(out)
        return out, out & self.tall

    def stems(self, out):
        """The trees and bushes."""
        for q in self.plants:
            x, y, _ = q['root']
            r = BUSHES.get(q['species'], .45)*q['scale']
            i, j, on = self.cells(np.array([[x, y]]))
            if on[0]:
                k = int(np.ceil(r/self.pitch))
                a, b = np.ogrid[-k:k+1, -k:k+1]
                disc = a*a+b*b <= (r/self.pitch)**2
                j0, i0 = max(j[0]-k, 0), max(i[0]-k, 0)
                part = out[j0:j[0]+k+1, i0:i[0]+k+1]
                part |= disc[j0-j[0]+k:j0-j[0]+k+part.shape[0], i0-i[0]+k:i0-i[0]+k+part.shape[1]]

    def stands(self, out, p):
        i, j, on = self.cells(p[:, :2])
        i, j, z = i[on], j[on], p[on, 2]
        up = z-self.z[j, i]
        k = (up > LOW) & (up < HIGH)
        out[j[k], i[k]] = True
        k = (up > WALL) & (up < WALL+2.5)
        self.tall[j[k], i[k]] = True

    def copies(self, out, p, f, rows):
        p = sampled(p, f, self.pitch)
        # Of a mesh that reaches high only what is as high as he is matters.
        p = p[(p[:, 2] > -.5) & (p[:, 2]*rows[:, 4].max() < WALL+4.)]
        key = np.unique(np.floor(p/[.8*self.pitch, .8*self.pitch, .4]).astype(int), axis=0, return_index=True)[1]
        p = p[key]
        if not len(p):
            return
        for k in range(0, len(rows), max(1, 2_000_000//len(p))):
            r = rows[k:k+max(1, 2_000_000//len(p)), None]
            c, s = np.cos(r[..., 3])*r[..., 4], np.sin(r[..., 3])*r[..., 4]
            x, y = c*p[:, 0]-s*p[:, 1], s*p[:, 0]+c*p[:, 1]
            q = np.stack([r[..., 0]+x, r[..., 1]+y, r[..., 2]+p[:, 2]*r[..., 4]+r[..., 5]*x+r[..., 6]*y], -1)
            self.stands(out, q.reshape(-1, 3))


def sampled(p, f, step):
    """The corners, and points on faces that are larger than a cell."""
    a, b, c = (p[f[:, k]] for k in range(3))
    long = np.sqrt(np.maximum(np.maximum(((b-a)**2).sum(1), ((c-b)**2).sum(1)), ((a-c)**2).sum(1)))
    out, many = [p], np.minimum(np.ceil(long/step), 60).astype(int)
    for n in np.unique(many[long > 1.5*step]):
        k = np.flatnonzero((many == n) & (long > 1.5*step))
        i, j = np.meshgrid(np.arange(n+1), np.arange(n+1))
        on = i+j <= n
        u, w = (i[on]/n)[None, :, None], (j[on]/n)[None, :, None]
        for q in np.array_split(k, 1+len(k)*on.sum()//4_000_000):
            out.append((a[q, None]+(b-a)[q, None]*u+(c-a)[q, None]*w).reshape(-1, 3))
    return np.concatenate(out)


def stretches(place, least=1.5):
    """Where he is stopped by nothing that he sees: the middle of each stretch, and its
    length in metres."""
    on = place.reached()
    edge = on & ~ndimage.binary_erosion(on)
    why, high = place.seen()
    why |= place.shut(place.wet, .3)
    fall = np.gradient(ndimage.gaussian_filter(place.z, .5/place.pitch), place.pitch)
    why |= np.hypot(*fall) > STEEP
    # He stands half his width before what stops him.
    bare = edge & (ndimage.distance_transform_edt(~why)*place.pitch > REACH)
    if high.any():
        bare &= ndimage.distance_transform_edt(~high)*place.pitch > FAR
    ids, n = ndimage.label(bare, np.ones((3, 3)))
    size = ndimage.sum(bare, ids, np.arange(1, n+1))*place.pitch
    middle = np.array(ndimage.center_of_mass(bare, ids, np.arange(1, n+1))).reshape(-1, 2)
    order = [k for k in np.argsort(-size) if size[k] >= least]
    return on, bare, [(place.lower+place.pitch*(middle[k][::-1]+.5), size[k]) for k in order]


def main():
    ask = ArgumentParser()
    ask.add_argument('scene')
    ask.add_argument('added', nargs='*')
    ask.add_argument('--out')
    ask.add_argument('--gone', default='', help='x,y,half;x,y,half: squares where he has gone over to the next place')
    ask = ask.parse_args()
    place = Place(ask.scene, ask.added)
    gone = np.array([[float(v) for v in q.split(',')] for q in ask.gone.split(';') if q]).reshape(-1, 3)
    place.wet.append(np.column_stack([gone[:, :2]-gone[:, 2:], gone[:, :2]+gone[:, 2:]]))
    on, bare, all_ = stretches(place)
    print(f'{on.sum()*place.pitch**2:.0f} m2 within reach, {bare.sum()*place.pitch:.0f} m of its border end at nothing one sees, in {len(all_)} stretches')
    for at, long in all_[:60]:
        print(f'{long:7.1f} m  ({at[0]:.1f}, {at[1]:.1f})')
    if ask.out:
        from PIL import Image
        shade = np.clip(128+90*np.gradient(ndimage.gaussian_filter(place.z, 1.5), place.pitch)[1], 40, 230).astype('u1')
        picture = np.stack([shade//2]*3, -1)
        picture[on] = np.stack([shade*.8, shade, shade*.7], -1)[on].astype('u1')
        picture[ndimage.binary_dilation(bare, iterations=3)] = (255, 30, 0)
        k = max(1, int(np.ceil(max(on.shape)/1800)))
        Image.fromarray(picture[::-1]).resize((on.shape[1]//k, on.shape[0]//k), Image.BOX).save(ask.out)


if __name__ == '__main__':
    main()
