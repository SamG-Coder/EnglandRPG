"""A winter wood on a spur above a broad river, after one photograph.
    python -X utf8 tools/bluff/make.py OUT VILLAGE [--sun | --bare]
VILLAGE is the finished village; the soil and turf of the scene come from it.
OUT/../trace/wood.npz holds the trees that trace.py read."""
import json
import shutil
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import build as city  # noqa: E402
import grain  # noqa: E402
import kit  # noqa: E402
import limbs  # noqa: E402
import spur  # noqa: E402
import loose  # noqa: E402
import shores  # noqa: E402
import maps  # noqa: E402
import trunks  # noqa: E402
import view  # noqa: E402
from weather import noise  # noqa: E402
from wood import dice  # noqa: E402

# How far away the disc of the sun is drawn, half its width, and how bright it is so low in winter.
# How large the lamp is sets the sun against the sky, whose light goes with GLARE.
FAR, HALF = 3278., 39.5
GLARE = (20600., 16800., 12200.)
# Which piece of the moving sky stands over the place, metres.
STANDS = (-8480., 2000., 0.)
# The air of a dry winter's day: hardly any haze over the river.
CLEAR = .90
# A telephone's lens scatters less than an eye.
LENS = .24
# How far he comes, on the land and in the river.
WALK = (-38., 38., -58., 118.)


def sun():
    d = view.SUN
    u = kit.unit(np.cross([0., 0., 1.], d))*HALF
    v = kit.unit(np.cross(u, d))*HALF                 # it shines to the side of u x v
    # The game asks for the very same corners, so nothing may be lost in adding.
    c, u, v = (np.round(q*64.)/64. for q in (d*FAR, u, v))
    p = np.array([c-u-v, c+u-v, c+u+v, c-u+v])
    n = kit.unit(np.cross(p[1]-p[0], p[2]-p[0]))
    f = np.array([[0, 1, 2], [0, 2, 3]])
    if n@d > 0.:
        n, f = -n, f[:, ::-1]
    full = np.zeros((4, 16), '<f4')
    full[:, :3], full[:, 3], full[:, 4:7] = p, .5, n
    full[:, 8:11], full[:, 11], full[:, 14] = GLARE, 1., -1.
    return [c.tolist(), u.tolist(), v.tolist(), list(GLARE)], full, f.astype('<u4')


def yielding(mesh, rows, small, wide=.62, tall=2.25):
    """Turns each tree beside the way until its limbs leave whoever walks there
    alone. What still hangs over it is as little as the tree allows. A small bush
    that would still be in the way has not been let grow there."""
    from scipy.spatial import cKDTree
    line = spur.WAY.points
    line = np.concatenate([a+(b-a)*np.linspace(0., 1., 6, endpoint=False)[:, None] for a, b in zip(line[:-1], line[1:])])
    middle = cKDTree(line[:, :2])
    p = np.concatenate([q[:, :3] for q in mesh.parts]).astype(float)
    reach = np.hypot(p[:, 0], p[:, 1]).max()
    rows = np.array(rows, float)
    stays = np.ones(len(rows), bool)
    for k in np.flatnonzero(middle.query(rows[:, :2])[0] < reach*rows[:, 4]+wide):
        x, y, z, first, size = rows[k, :5]
        q = p[p[:, 2]*size+z < line[middle.query([x, y])[1], 2]+9.]*size
        best = None
        for turn in np.arange(24)*np.pi/12.:
            c, s = np.cos(first+turn), np.sin(first+turn)
            far, at = middle.query(np.column_stack([x+c*q[:, 0]-s*q[:, 1], y+s*q[:, 0]+c*q[:, 1]]), distance_upper_bound=wide)
            near = np.isfinite(far)
            high = z+q[near, 2]-line[at[near], 2]
            much = int(((high > .25) & (high < tall)).sum())
            if best is None or much < best[0]:
                best = much, (first+turn) % (2.*np.pi)
            if not much:
                break
        rows[k, 3] = best[1]
        stays[k] = not (small and best[0])
    return rows[stays]


class Scene:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.lines = self.folder.parent/'trace'/'wood.npz'
        self.parts, self.stock, self.patches, self.stops, self.plants = [], {}, {}, [], []
        self.clock = time.time()

    def part(self, name, mesh):
        self.parts.append((name, mesh.arrays()))
        print(f'{name:24} {len(self.parts[-1][1][1]):9} triangles {time.time()-self.clock:6.1f} s', flush=True)

    def copies(self, name, mesh, rows):
        self.stock[name] = mesh.arrays()
        self.patches[name] = np.asarray(rows, float)

    def ground(self):
        for k in range(len(spur.SHEETS)):
            self.part(f'Floor | {k}', spur.floor_mesh(k))
        self.part('River', spur.river_mesh())
        self.part('River bed', spur.bed_mesh())
        self.part('Far wood', spur.ridge_mesh())

    def trees(self):
        folder = self.folder.parent/'trees'
        trunks.grow(folder)
        for own, name in trunks.BARE.items():
            tree = trunks.Tree(folder/f'stem-{own}.treegen')
            maps.register(name, lambda t=tree: maps.bark_of(t), 1.)
        near, rest, self.stops, self.kept, self.forms = limbs.everything(self.lines)
        self.part('Trunks', near)
        self.part('Crowns', rest)

    def forest(self):
        folder = self.folder.parent/'trees'
        rows = {}
        # In sight of the photograph nothing stands on the crown that is not in it.
        shown = lambda x, y: (y > -1.) & (abs(x) < 7.5) & (spur.beyond(x, y) < .9)
        around = np.array([q[:3] for q in limbs.AROUND])

        def hides(x, y, high, row=470.):
            """Would its top stand before the sky of the photograph? There every tree is known."""
            p = view.seen(np.stack([x, np.maximum(y, .3), spur.height(x, y)+high], -1))
            return (y > .3) & (p[..., 0] > -40.) & (p[..., 0] < view.WIDE+40.) & (p[..., 1] < row)

        def plant(names, cell, box, salt, want, low, high):
            x, y, i, j = loose.spots(cell, box, salt, want)
            z = spur.height(x, y)
            which = (dice(i, j, salt+5)*len(names)).astype(int)
            size = low+(high-low)*dice(i, j, salt+6)
            for k, name in enumerate(names):
                on = which == k
                rows.setdefault(name, []).append(np.stack([x, y, z, 2.*np.pi*dice(i, j, salt+7), size, 0.*x, 0.*x], 1)[on])
            return x, y, size

        dry = lambda x, y: spur.height(x, y) > spur.LEVEL+1.1
        aside = lambda x, y, r: spur.WAY.lies(x, y)[2] > r
        clear = lambda x, y: ((spur.path(x, y) < .02) & (np.hypot(x, y) > 2.6) & ~shown(x, y)
                              & (np.hypot(x[:, None]-around[:, 0], y[:, None]-around[:, 1]).min(1) > 1.5))
        young, brush, old = list(trunks.YOUNG), list(trunks.BRUSH), [f'oak-{k:02}' for k in range(12)]

        def slope(x, y):
            d = spur.beyond(x, y)
            return np.where((d > .9) & dry(x, y) & (abs(x) < 190.) & ~hides(x, y, 8.) & aside(x, y, 1.1), np.where(d < 6., .50, .66), 0.)

        def solid(x, y, size, thick):
            self.stops += [(a, b, thick*s) for a, b, s in zip(x, y, size) if WALK[0]-2. < a < WALK[1]+2. and b > WALK[2]-2.]
        x, y, size = plant(young, 2.3, (-190., 190., -120., 66.), 6100, slope, .62, 1.05)
        solid(x, y, size, .07)
        plant(brush, .80, (-40., 40., -30., 52.), 6200, lambda x, y: np.where((spur.beyond(x, y) > .7) & dry(x, y) & aside(x, y, .95), .36-.18*np.exp(-((x-.2)/(1.2+.12*abs(y)))**2)*(y > 4.), 0.), .7, 1.5)
        x, y, size = plant(old, 7.5, (-280., 280., -200., 66.), 6300,
              lambda x, y: np.where((spur.beyond(x, y) > 11.) & dry(x, y) & ~hides(x, y, 13.) & aside(x, y, 1.7), .55, 0.), .7, 1.)
        solid(x, y, size, .26)

        def crown(x, y):
            return np.where((spur.beyond(x, y) < -.8) & clear(x, y), 1., 0.)
        for names, cell, salt, much, low, high in ((old, 5.6, 6400, .62, .8, 1.1), (young, 3.4, 6500, .5, .7, 1.15), (brush, 2.6, 6600, .42, .7, 1.4)):
            x, y, size = plant(names, cell, (-280., 280., -230., 6.) if names is old else (-90., 90., -110., 6.), salt, lambda x, y: much*crown(x, y), low, high)
            if names is not brush:
                solid(x, y, size, .26 if names is old else .09)
        for name, many in rows.items():
            many = np.concatenate(many)
            mesh = limbs.far_tree(self.forms, int(name[4:])) if name in old else trunks.lone(folder, name, {**trunks.YOUNG, **trunks.BRUSH}[name][0], .9)
            self.copies('Tree '+name, mesh, yielding(mesh, many, name in brush))
        # Junipers on the slope beside the way, where the photograph has something dark and green.
        self.plants = []
        for k, (px, deep, size) in enumerate(((555, 11.5, .75), (1132, 12.5, .8), (1285, 11., .7), (300, 14., .8), (1500, 17.6, .9))):
            x = float(view.rays(px, 800.)[0]*deep)
            self.plants.append(dict(species=f'cedar-{k % 2}', root=[round(x, 3), deep, round(float(spur.height(x, deep))-.05, 3)], angle=round(1.7*k % 6.2-3.1, 3), scale=size))
        print('trees', {k: len(np.concatenate(v)) for k, v in rows.items()})

    def floor(self):
        for name, rows in loose.all_of_it().items():
            self.copies(name, loose.form(name), rows)
        mesh = kit.Mesh()
        loose.branch(mesh)
        self.part('Fallen branch', mesh)
        mesh = kit.Mesh()
        loose.driftwood(mesh)
        self.part('Driftwood', mesh)
        # A few leaves have not let go.
        rng = np.random.default_rng(4720)
        mesh = kit.Mesh()
        for at, sp in self.kept:
            for _ in range(int(rng.integers(0, 5))):
                q, n, rgb, f = loose.leaf(rng, float(rng.uniform(.08, .14)))
                q, n = loose.turned(q, n, rng.uniform(0., 6.28), rng.normal(1.1, .4), rng.normal(0., .9))
                mesh.add(q+at, n, np.zeros((len(q), 2)), rgb, 'blades', f, .74, .30)
        # On the right a low shrub still has all of its red ones.
        shrub = trunks.Tree(self.folder.parent/'trees'/'brush-1.treegen')
        twigs = kit.Mesh()
        for (px, py), size, turn in (((1650, 925), .42, .3), ((1700, 915), .52, 1.9), ((1745, 930), .40, 4.), ((1560, 905), .30, 2.6)):
            x, y = view.ground(px, py)[:2]*1.16
            line = np.array([0., 0., 1.])*shrub.z[:, None]*size+np.column_stack([size*shrub.mid, 0.*shrub.z])+[x, y, float(spur.height(x, y))-.03]
            for at in trunks.grown(twigs, shrub, 'bark maple', line, shrub.rad*size, True, turn, seed=int(px), crook=.35):
                if rng.random() < .55:
                    q, n, rgb, f = loose.leaf(rng, float(rng.uniform(.035, .065)), 9, 5, (.230, .066, .034))
                    q, n = loose.turned(q, n, rng.uniform(0., 6.28), rng.normal(.7, .5), rng.normal(0., .7))
                    mesh.add(q+at, n, np.zeros((len(q), 2)), rgb, 'blades', f, .72, .30)
        self.part('Red shrub', twigs)
        self.part('Last leaves', mesh)

    def barriers(self):
        """Stems stop him, and four long boxes all round before he has walked out
        of the wood or swum out of the near water."""
        x0, x1, y0, y1 = WALK
        boxes = [np.array([(x0-3., y0-3., x0, y1+3.), (x1, y0-3., x1+3., y1+3.), (x0, y0-3., x1, y0), (x0, y1, x1, y1+3.)])]
        s = np.array(self.stops)
        if len(s):
            boxes.append(np.stack([s[:, 0]-.8*s[:, 2], s[:, 1]-.8*s[:, 2], s[:, 0]+.8*s[:, 2], s[:, 1]+.8*s[:, 2]], 1))
        return np.concatenate(boxes)

    def waters(self):
        """The shore of the river as far as anybody can come, and its level."""
        lo = np.array([WALK[0]-14., 24.])
        x, y, n = shores.spread(lo, [WALK[1]+14., WALK[3]+14.], .25)
        wet = (spur.height(x, y) < spur.LEVEL).reshape(n)
        ring = shores.outline(wet, lo, .25, (0., 90.))
        return [dict(outline=np.round(ring, 3).tolist(), levels=[[0., 90., spur.LEVEL]])]

    def write(self):
        table = json.loads(city.VILLAGE.with_suffix('.surfaces.json').read_text())['maps']
        source = np.memmap(city.VILLAGE.with_suffix('.maps'), '<u4', 'r')
        jobs = self.parts+sorted(self.stock.items())
        used = {int(k) for _, (v, _) in jobs for k in np.unique(v[:, 12])}
        order = ['ground', 'sward']+sorted({kit.KINDS[k] for k in used}-{'plain', 'ground', 'blades'})
        address, mean, dull, metres, registry, cursor = {}, {}, {}, {}, {}, 0
        with (self.folder/'bluff.maps').open('wb') as out:
            for name in order:
                if name in grain.OWN:
                    record, row = grain.OWN[name]()
                    w, h = row['texels']
                else:
                    row = table[name]
                    a = row['address']
                    w, h = int(source[a]), int(source[a+1])
                    record = np.array(source[a:a+2+3*w*h])
                if name != 'sward':
                    cursor = (cursor+15)//16*16
                out.write(bytes(4*cursor-out.tell()))
                out.write(record.tobytes())
                colour = record[2:2+w*h].view('u1').reshape(-1, 4)[:, :3]/255.
                k = kit.KIND.get(name, name)
                address[k], metres[k] = cursor, np.array(row['metres'])
                mean[k] = (((colour+.055)/1.055)**2.4).mean(0)
                dull[k] = record[2+2*w*h:].view('u1').reshape(-1, 4)[:, 1].mean()/255.
                registry[name] = dict(row, address=cursor)
                cursor += len(record)
        print('maps', order, round(cursor*4/2**20), 'MiB')
        (self.folder/'bluff.surfaces.json').write_text(json.dumps(dict(maps=registry, parts={}), indent=1))
        light, lamp, lampf = sun()
        parts, vertices, triangles = [], 0, 0
        with (self.folder/'bluff.bin').open('wb') as out:
            for name, (v, f) in jobs:
                full = city.dressed(v, address, mean, dull, metres)
                kinds = v[:, 12].astype(int)
                on = kinds == kit.KIND['ruffle']
                full[kinds == kit.KIND['gravel'], 7] = .020
                full[kinds == kit.KIND['blades'], 7] = .035
                # One looks into the water: what it takes, how deep it is, how much it bends.
                full[on, 8:11], full[on, 7], full[on, 15] = v[on, 6:9], v[on, 13], spur.BENDS
                out.write(full.tobytes())
                parts.append(dict(name=name, triangles=len(f), role='water' if on.any() else 'surface'))
                vertices += len(v)
                triangles += len(f)
            out.write(lamp.tobytes())
            start = 0
            for name, (v, f) in jobs:
                out.write((f+np.uint32(start)).astype('<u4').tobytes())
                start += len(v)
            out.write((lampf+np.uint32(start)).astype('<u4').tobytes())
        parts.append(dict(name='Emitter', triangles=2, role='emitter'))
        vertices, triangles = vertices+4, triangles+2
        pitch = .125
        x0, x1, y0, y1 = WALK[0]-4., WALK[1]+4., WALK[2]-4., WALK[3]+4.
        nx, ny = int(round((x1-x0)/pitch))+1, int(round((y1-y0)/pitch))+1
        x, y = np.meshgrid(x0+pitch*np.arange(nx), y0+pitch*np.arange(ny))
        high = np.rint(1000.*(spur.height(x, y)+.006)).astype(int)
        boxes = self.barriers()
        site = dict(lower=[x0, y0], pitch=pitch, shape=[nx, ny], height_mm=high.ravel().tolist(), barriers=np.round(boxes, 3).tolist(),
                    stands=list(STANDS), clear=CLEAR, glare=LENS, plants=self.plants, waters=self.waters(), open=True,
                    patches={k: np.round(v, 4).tolist() for k, v in sorted(self.patches.items())})
        (self.folder/'trees').mkdir(exist_ok=True)
        for name in {p['species'] for p in self.plants}:
            shutil.copyfile(self.folder.parent/'trees'/f'{name}.treegen', self.folder/'trees'/f'{name}.treegen')
        eye = [0., 0., view.EYE]
        aim = [0., 10.*float(np.cos(view.PITCH)), view.EYE-10.*float(np.sin(view.PITCH))]
        data = dict(version=1, eye=eye, aim=aim, fov=78., light=light, vertices=vertices, triangles=triangles, parts=parts, maps=True, site=site)
        (self.folder/'bluff.json').write_text(json.dumps(data))
        copies = {k: len(v) for k, v in self.patches.items()}
        print('triangles', triangles, 'corners', vertices, 'parts', len(parts), 'copies', sum(copies.values()), 'barriers', len(boxes))
        print('triangles in sight, copies counted', sum(len(p[1][1]) for p in self.parts)+sum(len(self.stock[k][1])*n for k, n in copies.items()))


def relight(folder):
    data = json.loads((folder/'bluff.json').read_text())
    data['light'], lamp, lampf = sun()
    data['site'].update(stands=list(STANDS), clear=CLEAR, glare=LENS)
    with (folder/'bluff.bin').open('r+b') as out:
        out.seek(64*(data['vertices']-4))
        out.write(lamp.tobytes())
        out.seek(-24, 2)
        out.write((lampf+np.uint32(data['vertices']-4)).astype('<u4').tobytes())
    (folder/'bluff.json').write_text(json.dumps(data))


def main():
    if sys.argv[3:] == ['--sun']:                    # only a new light in a finished scene
        relight(Path(sys.argv[1]))
        return
    scene = Scene(sys.argv[1])
    scene.folder.mkdir(parents=True, exist_ok=True)
    # Without its trees and leaves it is quick to look at the sky and the water.
    for step in ('ground', 'write') if sys.argv[3:] == ['--bare'] else ('ground', 'trees', 'forest', 'floor', 'write'):
        getattr(scene, step)()
        print(f'{step:8} {time.time()-scene.clock:6.1f} s', flush=True)
    return scene


if __name__ == '__main__':
    main()
