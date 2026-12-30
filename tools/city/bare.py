"""Where a place has nothing but ground: a heat map, and a list of the worst spots.

    python tools/city/bare.py SCENE.json OUT.png [X0,Y0,X1,Y1]

Whatever stands or lies on the ground is drawn on a sheet of half a metre: things
that are there once by their triangles, copies by the cells that one of them
covers. Without a box it looks at the whole height field of the site. What is left
is only ground. The colour says how far it is from there to
the next thing, from dark blue for nothing to look at within a hand's breadth to
white for six metres and more of plain ground. Water, roofs and paving count as
something. Turf that is bitten short counts as well, but to the eye it is a lawn:
the last lines say how far it is to whatever is taller than a hand, and OUT-lawn.png
shows that."""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

STEP = .5
FAR = 6.                         # metres to the next thing that show as white
HAND = .12                       # metres that a thing has to stand high to break up a lawn
STILL = 'Loch', 'Water', 'Brook', 'Pond', 'Burn', 'Ouse', 'Foss', 'River', 'Beck', 'Shingle'     # and what needs no height
HEAT = np.array([[6, 8, 40], [30, 40, 130], [120, 30, 140], [215, 60, 60], [250, 170, 40], [255, 255, 235]], float)


def spread(p, f, step):
    """Points on every triangle, no two neighbours farther apart than a step."""
    a, b, c = p[f[:, 0]], p[f[:, 1]], p[f[:, 2]]
    long = np.maximum(np.maximum(np.linalg.norm(b-a, axis=1), np.linalg.norm(c-a, axis=1)), np.linalg.norm(c-b, axis=1))
    out = [a, b, c]
    n = np.ceil(long/step).astype(int)
    for k in np.unique(n[n > 1]):
        some = n == k
        k = min(int(k), 400)
        i, j = np.meshgrid(np.arange(k+1)/k, np.arange(k+1)/k, indexing='ij')
        on = i+j <= 1.
        for s in np.array_split(np.flatnonzero(some), max(1, some.sum()*on.sum()//4_000_000)):
            out.append((a[s, None]+i[on][None, :, None]*(b[s]-a[s])[:, None]+j[on][None, :, None]*(c[s]-a[s])[:, None]).reshape(-1, 2))
    return np.concatenate(out)


class Scan:
    def __init__(self, scene, box=None):
        scene = Path(scene)
        s = json.loads(scene.read_text(encoding='utf8'))
        site, v = s['site'], s['vertices']
        corners = np.memmap(scene.with_suffix('.bin'), '<f4', 'r', shape=(v, 16))
        faces = np.memmap(scene.with_suffix('.bin'), '<u4', 'r', offset=v*64, shape=(s['triangles'], 3))
        self.xy = np.array(corners[:, :2])
        self.parts, start = [], 0
        for part in s['parts']:
            self.parts.append((part['name'], part['role'], faces[start:start+part['triangles']]))
            start += part['triangles']
        self.patches, self.plants, self.corners = site['patches'], site.get('plants', []), corners
        ground = [f for name, _, f in self.parts if name.startswith('Ground |') and name not in self.patches]
        # Without a box: all that he can reach, not the land up to the horizon.
        lower = np.array(site['lower'], float)
        box = np.array(box if box is not None else [*lower, *(lower+(np.array(site['shape'])-1)*site['pitch'])], float)
        self.lower, self.size = box[:2], np.ceil((box[2:]-box[:2])/STEP).astype(int)
        self.full = np.zeros(self.size, bool)
        self.high, self.low = np.zeros(self.size, bool), np.zeros(self.size, bool)
        self.soil = np.zeros((*self.size, 3))
        self.land = np.zeros(self.size, bool)
        for f in ground:
            self.earth(f)
        self.things()

    def cells(self, p):
        c = np.floor((p-self.lower)/STEP).astype(int)
        return c[((c >= 0) & (c < self.size)).all(1)]

    def upon(self, at):
        """The triangles that lie on the sheet. Large ones are cut in four until
        none of them is longer than forty metres, and what is off it goes."""
        done = []
        while len(at):
            at = at[((at.max(1) > self.lower) & (at.min(1) < self.lower+self.size*STEP)).all(1)]
            wide = np.linalg.norm(at-np.roll(at, 1, axis=1), axis=2).max(1) > 40.
            done.append(at[~wide])
            a, b, c = at[wide].transpose(1, 0, 2)
            d, e, g = (a+b)/2., (b+c)/2., (c+a)/2.
            at = np.concatenate([np.stack(q, 1) for q in ((a, d, g), (d, b, e), (g, e, c), (d, e, g))])
        return np.concatenate(done) if done else at

    def earth(self, f):
        """The colour of the ground, from the corners of its faces."""
        ids = np.unique(f)
        p, rgb = self.xy[ids], np.array(self.corners[ids, 8:11])
        c = np.floor((p-self.lower)/STEP).astype(int)
        on = ((c >= 0) & (c < self.size)).all(1)
        self.soil[tuple(c[on].T)] = rgb[on]
        self.land[tuple(c[on].T)] = True

    def things(self):
        for name, role, f in self.parts:
            if role == 'emitter' or name.startswith(('Ground |', 'Horizon', 'Wolds')) or not len(f):
                continue
            ids, back = np.unique(f, return_inverse=True)
            sheet = np.zeros(self.size, bool)
            self.draw(sheet, name, self.xy[ids], back.reshape(-1, 3))
            self.full |= sheet
            # one long blade does not make a tuft tall
            z = self.corners[ids, 2]
            high = np.percentile(z, 95)-z.min() > HAND
            if high or name.startswith(STILL):
                self.high |= sheet
            elif name in self.patches:
                self.low |= sheet
        ring = np.array([[a*np.cos(t), a*np.sin(t)] for a in (0., .5, 1.) for t in np.arange(8)*np.pi/4.])
        if self.plants:
            at = np.array([t['root'][:2] for t in self.plants])
            on = tuple(self.cells((at[:, None]+ring[None]).reshape(-1, 2)).T)
            self.full[on] = self.high[on] = True

    def draw(self, sheet, name, p, f):
        """Marks where one of them lies."""
        def lay(at):
            at = self.upon(at)
            if len(at):
                sheet[tuple(self.cells(spread(at.reshape(-1, 2), np.arange(3*len(at)).reshape(-1, 3), .4)).T)] = True
        if name not in self.patches:
            if (p.max(0) >= self.lower).all() and (p.min(0) <= self.lower+self.size*STEP).all():
                lay(p[f])
            return
        q = np.array(self.patches[name], float)
        q = q[((q[:, :2] > self.lower-20.) & (q[:, :2] < self.lower+self.size*STEP+20.)).all(1)] if abs(q[:, :2]).sum() else q
        if not len(q):
            return
        if np.ptp(p, 0).max() > 60.:
            # A stretch of country rather than a thing: only what lies on the sheet.
            for x, y, _, yaw, size, *_ in q:
                lay((p@(size*np.array([[np.cos(yaw), np.sin(yaw)], [-np.sin(yaw), np.cos(yaw)]]))+[x, y])[f])
            return
        # one point for every quarter of a metre that a copy covers
        own = spread(p, f, .3) if np.ptp(p, 0).max() > .6 else p
        own = np.unique(np.round(own/.25), axis=0)*.25
        for r in np.array_split(q, max(1, len(q)*len(own)//6_000_000)):
            cs, sn = np.cos(r[:, 3])*r[:, 4], np.sin(r[:, 3])*r[:, 4]
            x = r[:, 0, None]+cs[:, None]*own[:, 0]-sn[:, None]*own[:, 1]
            y = r[:, 1, None]+sn[:, None]*own[:, 0]+cs[:, None]*own[:, 1]
            sheet[tuple(self.cells(np.stack([x.ravel(), y.ravel()], 1)).T)] = True

    def lawn(self):
        """How far it is on green ground to anything taller than a hand."""
        green = (self.tone[..., 1] > self.tone[..., 0]*1.02) | self.low
        far = ndimage.distance_transform_edt(~self.high)*STEP
        return np.where(self.near & green, far, 0.)

    def bare(self):
        """How far it is to the next thing, in metres. Nothing outside the land."""
        near = ndimage.distance_transform_edt(~self.land, return_indices=True)
        self.tone = self.soil[tuple(near[1])]
        self.near = near[0]*STEP < 9.
        far = ndimage.distance_transform_edt(~self.full)*STEP
        return np.where(self.near, far, 0.)

    def worst(self, far, count=40, apart=12.):
        """The middles of the largest empty places."""
        out, left = [], far.copy()
        for _ in range(count):
            i, j = np.unravel_index(left.argmax(), left.shape)
            if left[i, j] < 1.5:
                break
            out.append((*(self.lower+STEP*(np.array([i, j])+.5)), float(far[i, j]), self.tone[i, j]))
            r = int(max(apart, 1.5*far[i, j])/STEP)
            left[max(0, i-r):i+r+1, max(0, j-r):j+r+1] = 0.
        return out


def picture(far):
    t = np.clip(far/FAR, 0., 1.)*(len(HEAT)-1)
    k = np.minimum(t.astype(int), len(HEAT)-2)
    rgb = HEAT[k]+(t-k)[..., None]*(HEAT[k+1]-HEAT[k])
    return Image.fromarray(rgb.astype(np.uint8).transpose(1, 0, 2)[::-1])


def show(scan, far, to):
    """The map with the worst places numbered, and their list."""
    im = picture(far)
    pen = ImageDraw.Draw(im)
    for n, (x, y, r, tone) in enumerate(scan.worst(far), 1):
        i, j = (x-scan.lower[0])/STEP, scan.size[1]-(y-scan.lower[1])/STEP
        pen.ellipse([i-r/STEP, j-r/STEP, i+r/STEP, j+r/STEP], outline=(120, 255, 120))
        pen.text((i+3, j+3), str(n), fill=(120, 255, 120))
        print(f'{n:3d} {x:8.1f} {y:8.1f}  {r:4.1f} m  {"grass" if tone[1] > tone[0]*1.02 else "earth"} {np.round(tone, 3).tolist()}')
    im.save(to)


def main():
    scan = Scan(sys.argv[1], [float(q) for q in sys.argv[3].split(',')] if len(sys.argv) > 3 else None)
    far, to = scan.bare(), Path(sys.argv[2])
    green = scan.tone[..., 1] > scan.tone[..., 0]*1.02
    for name, on in (('grass', green), ('earth', ~green)):
        some = (far > 0.) & on
        print(f'{name}: {some.sum()*STEP**2/1e4:.1f} ha of plain ground,', ', '.join(f'{(far[some] > d).sum()*STEP**2/1e4:.2f} ha more than {d} m' for d in (.5, 1., 2., 3., 5.)))
    print('all land', scan.near.sum()*STEP**2/1e4, 'ha')
    show(scan, far, to)
    lawn = scan.lawn()
    print('\nlawn:', ', '.join(f'{(lawn > d).sum()*STEP**2/1e4:.2f} ha more than {d} m' for d in (1., 2., 3., 5.)), 'from anything taller than a hand')
    show(scan, lawn, to.with_name(to.stem+'-lawn.png'))


if __name__ == '__main__':
    main()
