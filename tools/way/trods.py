"""Where the tracks of the prepared village end in the grass, they go on: to the
north over the hill, to the east along the floor of the dale, and at the pond down
to the water, where beasts drink. The path from the north gate of the churchyard
goes on to the lane. Each piece is the old ground once more in finer
cells, a finger above it, with worn wheel marks. So no edge of it can be seen.

    python tools/way/trods.py OUT_FOLDER VILLAGE"""
import json
import sys
from heapq import heappop, heappush
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent/'city')]
import way  # noqa: E402
from weather import noise, smooth  # noqa: E402

ABOVE = .012             # metres
# where each track of the village ends, and where one wants to go from there
NORTH = (-95.2, 152.), (-60., 330.)
EAST = (178.9, 74.6), (248., 285.)
POND = (-44.6, -283.6), (-46.8, -293.4)
CHURCH = (-54.1, -199.6), (-54.9, -196.4), (-58.4, -191.0), (-64.4, -186.0), (-71.6, -182.4)


class Old:
    """The ground of the village near some lines, with what each corner of it has."""

    def __init__(self, village, boxes):
        head = json.loads(village.with_suffix('.json').read_text(encoding='utf8'))
        n, m = head['vertices'], head['triangles']
        v = np.memmap(village.with_suffix('.bin'), '<f4', 'r', 0, (n, 16))
        f = np.memmap(village.with_suffix('.bin'), '<u4', 'r', n*64, (m, 3))
        at, own = 0, []
        for part in head['parts']:
            if part['name'].startswith('Ground |'):
                own.append(np.asarray(f[at:at+part['triangles']]))
            at += part['triangles']
        f = np.concatenate(own)
        p = np.asarray(v[f.min():f.max()+1, :2])
        middle = p[f-f.min()].mean(1)
        on = np.any([np.all((middle > lo) & (middle < hi), 1) for lo, hi in boxes], 0)
        ids, f = np.unique(f[on], return_inverse=True)
        self.v, self.f = np.asarray(v[ids]), f.reshape(-1, 3)
        # Walls of the ground lie beside each other seen from above.
        a, b, c = (self.v[self.f[:, k], :2].astype(float) for k in range(3))
        self.area = (b[:, 0]-a[:, 0])*(c[:, 1]-a[:, 1])-(b[:, 1]-a[:, 1])*(c[:, 0]-a[:, 0])
        keep = abs(self.area) > 1e-6
        self.f, self.area = self.f[keep], self.area[keep]
        self.a, self.b, self.c = a[keep], b[keep], c[keep]
        from scipy.spatial import cKDTree
        self.tree = cKDTree((self.a+self.b+self.c)/3.)

    def at(self, q, many=24, some=False):
        """All sixteen numbers of the ground under these points. If some is true
        a point may have none, and gets nan."""
        q = np.asarray(q, float)
        near = self.tree.query(q, many, workers=4)[1]
        a, b, c, area = (u[near] for u in (self.a, self.b, self.c, self.area))
        cross = lambda u, w: u[..., 0]*w[..., 1]-u[..., 1]*w[..., 0]
        p = q[:, None]
        w = np.stack([cross(b-p, c-p), cross(c-p, a-p), cross(a-p, b-p)], -1)/area[..., None]
        best = w.min(-1).argmax(1)
        rows = np.arange(len(q))
        none = w.min(-1)[rows, best] <= -.02
        assert some or not none.any(), 'a point without ground'
        out = (self.v[self.f[near[rows, best]]]*w[rows, best][..., None]).sum(1)
        out[none] = np.nan
        return out


def road(old, start, goal, trees, step=4., steep=.075):
    """The way somebody with a cart would take over this ground."""
    start, goal = np.array(start), np.array(goal)
    lo, hi = np.minimum(start, goal)-60., np.maximum(start, goal)+60.
    n = ((hi-lo)/step).astype(int)
    grid = np.stack(np.meshgrid(*(lo[k]+np.arange(n[k])*step for k in (0, 1)), indexing='ij'), -1)
    z = old.at(grid.reshape(-1, 2))[:, 2].reshape(n)
    a, b = (tuple(np.rint((p-lo)/step).astype(int)) for p in (start, goal))
    from scipy.spatial import cKDTree
    room = cKDTree(trees).query(grid.reshape(-1, 2))[0].reshape(n)
    crowded = 6.*(1.-smooth((room-4.)/6.))
    ring = [(i, j) for i in range(-3, 4) for j in range(-3, 4) if np.gcd(i, j) == 1]
    cost, back, queue = {a: 0.}, {}, [(0., a)]
    while queue:
        so_far, p = heappop(queue)
        if p == b:
            break
        if so_far > cost[p]:
            continue
        for i, j in ring:
            q = p[0]+i, p[1]+j
            if not (0 <= q[0] < n[0] and 0 <= q[1] < n[1]):
                continue
            far = step*np.hypot(i, j)
            new = so_far+far*(1.+crowded[q]+((z[q]-z[p])/far/steep)**2)
            if new < cost.get(q, np.inf):
                cost[q], back[q] = new, p
                heappush(queue, (new, q))
    line = [b]
    while line[-1] != a:
        line.append(back[line[-1]])
    p = np.array([lo+np.array(q)*step for q in line[::-1]])
    p[0] = start
    # Wheels do not turn on the spot.
    for _ in range(40):
        p[1:-1] = .5*p[1:-1]+.25*(p[2:]+p[:-2])
    return way.spline(p[::3] if len(p) > 12 else p, .25)


def strip(old, line, wide, wear, seed):
    """The ground along a line. wear(s, across, p) says how much of the turf is gone."""
    d = np.gradient(line, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]
    s = np.arange(len(line))*.25
    u = np.linspace(-1., 1., 2*int(wide/.16)+1)
    half = np.interp(s, [0., s[-1]], np.broadcast_to(wide, 2)) if np.ndim(wide) == 0 else np.interp(s/s[-1], *wide)
    q = line[:, None]+np.stack([-d[:, 1], d[:, 0]], 1)[:, None]*(half[:, None]*u)[..., None]
    n, m = q.shape[:2]
    q = q.reshape(-1, 2)
    row = old.at(q)
    row[:, 4:7] /= np.linalg.norm(row[:, 4:7], axis=1)[:, None]
    far, across = np.repeat(s, m), (half[:, None]*u).ravel()
    p = np.column_stack([q, 0.*far])
    worn = np.clip(wear(far, across, p), 0., 1.)
    rim = np.minimum(1.-abs(np.tile(u, n)), np.minimum(far, s[-1]-far)/1.)
    worn *= smooth(rim/.25)
    soil = np.array([.80, .655, .53])*np.exp(.55*(noise(p, .9, seed+1)-.5)+.45*(noise(p, .22, seed+2)-.5)+.3*(noise(p, 4., seed+3)-.5))[:, None]
    row[:, 8:11] += (soil-row[:, 8:11])*worn[:, None]
    row[:, 15] += (-1.02-row[:, 15])*worn
    row[:, 3] += (.86-row[:, 3])*worn
    row[:, 7] += (.018-row[:, 7])*worn
    # The old turf stays below, so nothing can be cut into it.
    row[:, 2] += np.where(rim > .02, ABOVE+.010*(1.-worn)+.006*(noise(p, .35, seed+6)-.5), -.05)
    row[:, 14] = 0.
    i, j = (k.ravel() for k in np.meshgrid(np.arange(n-1), np.arange(m-1), indexing='ij'))
    k = i*m+j
    f = np.concatenate([np.stack([k, k+m+1, k+m], 1), np.stack([k, k+1, k+m+1], 1)])
    a, b, c = (row[f[:, k], :2] for k in range(3))
    turn = ((b-a)[:, 0]*(c-a)[:, 1]-(b-a)[:, 1]*(c-a)[:, 0]) < 0.
    f[turn] = f[turn][:, ::-1]
    return row.astype('f4'), f, worn.reshape(n, m), q.reshape(n, m, 2)


def wheels(fade, seed):
    """Two marks with grass between them, that grow over the farther one goes."""
    def wear(s, across, p):
        across = across+.16*(noise(p, 7., seed)-.5)
        mark = np.exp(-(abs(abs(across)-.71)/.21)**3)
        tread = .75*np.exp(-(abs(across)/1.05)**4)
        less = np.interp(s, *fade)
        broken = smooth((noise(p, 3.2, seed+4)*.6+noise(p, .7, seed+5)*.4-(.62-.5*less))/.16)
        return np.maximum(mark*(.25+.75*broken), tread*broken*smooth((less-.45)/.3))*smooth(less/.25)
    return wear


def trampled(s, across, p):
    """Mud where beasts go down to drink."""
    edge = 1.35+1.9*smooth(s/9.)+1.1*(noise(p, 1.6, 921)-.5)
    return smooth((edge-abs(across))/.55)*(.72+.5*(noise(p, .5, 922)-.3))


def footpath(s, across, p):
    """As wide as one who walks alone, a little more here and less there."""
    edge = .50+.34*(noise(p, 2.6, 931)-.5)+.22*(noise(p, .5, 932)-.5)
    return smooth((edge-abs(across))/.26)*np.clip(.62+.9*(noise(p, 1.3, 933)-.25), 0., 1.)


def outline(line, half):
    p = line[::12]
    d = np.gradient(p, axis=0)
    side = half*np.stack([-d[:, 1], d[:, 0]], 1)/np.linalg.norm(d, axis=1)[:, None]
    return np.round(np.concatenate([p+side, (p-side)[::-1]]), 3).tolist()


def main(folder, village):
    boxes = [(np.minimum(a, b)-np.array([75., 75.]), np.maximum(a, b)+np.array([75., 75.])) for a, b in (NORTH, EAST, POND, (CHURCH[0], CHURCH[-1]))]
    old = Old(village, boxes)
    site = json.loads(village.with_suffix('.json').read_text(encoding='utf8'))['site']
    trees = np.array([p['root'][:2] for p in site['plants']])
    pieces, bare = [], []
    for name, (a, b), seed in (('north', NORTH, 901), ('east', EAST, 911)):
        line = road(old, a, b, trees)
        print('nearest tree', round(float(np.min(np.linalg.norm(trees[:, None]-line[None, ::4], axis=-1))), 1), 'm')
        long = .25*len(line)
        z = old.at(line)[:, 2]
        print(name, round(long), 'm, steepest', round(float(abs(z[40:]-z[:-40]).max()/10.), 3), 'rises', round(float(z[-1]-z[0]), 1))
        pieces.append((name, *strip(old, line, 1.75, wheels(([0., 12., .5*long, long], [1., .85, .5, .0]), seed), seed)[:2]))
        bare += [outline(line[:int(2*long)], 1.0)]
    t = np.linspace(0., 1., 60)[:, None]
    line = np.array(POND[0])*(1.-t)+np.array(POND[1])*t
    line = way.spline(line[::12], .25)
    pieces.append(('pond', *strip(old, line, 3.9, trampled, 921)[:2]))
    bare.append(outline(line, 2.3))
    line = way.spline(np.array(CHURCH), .25)
    pieces.append(('church', *strip(old, line, 1.2, footpath, 931)[:2]))
    bare.append(outline(line, .45))
    v, f, at = [], [], 0
    for _, row, face in pieces:
        v.append(row)
        f.append(face+at)
        at += len(row)
    v, f = np.concatenate(v), np.concatenate(f)
    table = json.loads(village.with_suffix('.surfaces.json').read_text())['maps']
    head = dict(version=1, vertices=len(v), triangles=len(f), maps=[['ground', table['ground']['sha256']]], charts=[],
                parts=[dict(name=f'Ground | trod {name}', triangles=len(face), role='surface') for name, _, face in pieces],
                # Feet stand on the old ground, a finger lower.
                ground=dict(lower=site['lower'], shape=[2, 2], height_mm=[-400000]*4),
                barriers=[], interiors=[], bare=bare, sunk=[], plants=[], patches={})
    (Path(folder)/'trods.json').write_text(json.dumps(head))
    with (Path(folder)/'trods.bin').open('wb') as out:
        out.write(v.astype('<f4').tobytes())
        out.write(f.astype('<u4').tobytes())
    print('trods', len(v), 'corners', len(f), 'triangles')
    return v, f


if __name__ == '__main__':
    main(sys.argv[1], Path(sys.argv[2]))
