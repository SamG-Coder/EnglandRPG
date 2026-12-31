"""Where the tracks of the prepared village end in the grass, they go on: to the
north over the hill, to the east along the floor of the dale, and at the pond down
to the water, where beasts drink. The path from the north gate of the churchyard
goes on to the lane. Each piece is the old ground once more in finer
cells, a finger above it, with worn wheel marks. So no edge of it can be seen.
Where the lane to Malton meets the strip of the way (lane.py), one more piece
lies over both and lets the meadow, the wheel marks and the grass of the one run
out into those of the other. And rough grass grows round the herbs of the meadows.

    python tools/way/trods.py OUT_FOLDER VILLAGE [WAY_FOLDER]"""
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
        f = np.concatenate(own).astype('i8')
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


def joined(old, new, start, ahead, seed=941, back=19., on=5.5, half=25.2, cell=.2):
    """The ground where the strip of the way begins at start and goes on ahead.
    The strip begins on one straight line across meadow and road. This lies a
    finger above both sides of it. new is the ground of the strip."""
    start, ahead = np.array(start, float), np.array(ahead, float)
    side = np.array([-ahead[1], ahead[0]])
    a, b = np.arange(-back, on+.01, cell), np.arange(-half, half+.01, cell)
    n, m = len(a), len(b)
    a, b = (k.ravel() for k in np.meshgrid(a, b, indexing='ij'))
    q = start+a[:, None]*ahead+b[:, None]*side
    p = np.column_stack([q, 0.*a])
    # Behind its own first line each side goes on as it was there.
    here = old.at(start+np.minimum(a, 1.)[:, None]*ahead+b[:, None]*side)
    there = new.at(start+np.maximum(a, .5)[:, None]*ahead+b[:, None]*side, some=True)
    # Where the road bends the strip is a little narrower.
    none = np.isnan(there[:, 0])
    there[none] = here[none]
    wild = lambda size, salt: noise(p, size, seed+salt)-.5
    # The meadow: from the strip only what turf has, so that no wheel mark is
    # drawn out into a bar.
    green = new.at(start+np.random.default_rng(seed).uniform([1., -20.], [12., 20.], (900, 2))@np.stack([ahead, side]), some=True)
    green = green[green[:, 15] < -1.97][:, [3, 7, 8, 9, 10, 15]].mean(0)
    row, keep = here.copy(), [3, 7, 8, 9, 10, 15]
    # Place and map go on in even steps where the old ground was asked no more.
    row[:, :2] = q
    back_of = np.column_stack([here[:, :2], np.ones(len(here))])
    row[:, 12:14] = np.column_stack([q, np.ones(len(q))])@np.linalg.lstsq(back_of, here[:, 12:14], rcond=None)[0]
    far = smooth((a+back-3.+9.*wild(5.5, 1)+4.*wild(1.3, 2))/(back-4.))
    tone = green*np.column_stack([np.ones((len(a), 2)), *[np.exp(.5*wild(1.1, 3)+.35*wild(.3, 4))]*3, np.ones(len(a))])
    row[:, keep] += (tone-row[:, keep])*far[:, None]
    # The road: the lane of the village is brown and the way is chalk.
    chalk = np.array([.803, .021, .86, .78, .75, -1.02])
    earth = np.array([.80, .015, .74, .58, .47, -1.02])
    soil = earth+(chalk-earth)*smooth((a+11.+5.*wild(1.7, 5))/12.)[:, None]
    soil[:, 2:5] *= np.exp(.4*wild(.9, 6)+.4*wild(.22, 7))[:, None]
    middle = .25+.35*wild(6., 8)
    across = abs(b-middle)
    wide = 1.75+.9*wild(2.2, 9)+.5*wild(.6, 10)-.5*smooth((-a-13.)/5.)
    crown = np.exp(-(across/.34)**4)*smooth((wild(1.5, 11)+.06)/.16)*smooth((-a-1.)/4.)
    worn = smooth((wide-across)/.45)*(1.-.75*crown)*smooth((a+back-2.+5.*wild(1.2, 12))/5.)
    row[:, keep] += (soil-row[:, keep])*worn[:, None]
    # On the strip its own ground comes through.
    own = smooth((a-.6+2.6*wild(.8, 13))/2.6)
    row[:, keep] += (there[:, keep]-row[:, keep])*own[:, None]
    over = smooth((a-1.)/1.2)
    row[:, 2] = here[:, 2]+(there[:, 2]-here[:, 2])*over
    # The strip has finer ground of its own, so this one ends in a ragged line.
    rim = np.minimum(np.minimum(a+back, half-abs(b)), on-1.4-a+2.6*wild(.9, 14))
    rim[none] = -1.
    row[:, 2] += np.where(rim > .1, ABOVE, -.06)
    height = row[:, 2].reshape(n, m)
    du, dv = np.gradient(height, cell)
    up = np.stack([-du, -dv], -1).reshape(-1, 2)@np.stack([ahead, side])
    up = np.where(rim[:, None] > .5, up, here[:, 4:6]/np.maximum(here[:, 6:7], .2))
    row[:, 4:7] = np.column_stack([up, np.ones(len(up))])/np.sqrt(1.+(up**2).sum(1))[:, None]
    row[:, 14] = 0.
    i, j = (k.ravel() for k in np.meshgrid(np.arange(n-1), np.arange(m-1), indexing='ij'))
    k = i*m+j
    f = np.concatenate([np.stack([k, k+m, k+m+1], 1), np.stack([k, k+m+1, k+1], 1)])
    f = f[(rim[f] > -.8).any(1)]
    ids, f = np.unique(f, return_inverse=True)
    return row[ids].astype('f4'), f.reshape(-1, 3), worn[ids]


def grass(strip, village, old, start, ahead, seed=961, reach=30., half=25.):
    """What stands on the first metres of the strip stands before it as well, less
    and less of it. Only meshes that the village has."""
    start, ahead = np.array(start, float), np.array(ahead, float)
    side = np.array([-ahead[1], ahead[0]])
    rng, out = np.random.default_rng(seed), {}
    for name, rows in sorted(strip.items()):
        if name not in village or name.startswith(('Dale', 'Banks')):
            continue
        rows = np.array(rows, float).reshape(-1, 7)
        q = rows[:, :2]-start
        a, b = q@ahead, q@side
        rows, b = rows[(a > 1.) & (a < 13.) & (abs(b) < 25.)], b[(a > 1.) & (a < 13.) & (abs(b) < 25.)]
        if not len(rows):
            continue
        # one row stands for so many metres along the lane
        turn = np.repeat(np.arange(len(rows)), int(np.ceil(reach/12.)))
        a = 1.-rng.uniform(0., 12.*np.ceil(reach/12.), len(turn))
        b = b[turn]+rng.normal(0., .35, len(turn))
        q = start+a[:, None]*ahead+b[:, None]*side
        clump = noise(np.column_stack([q, 0.*a]), 2.6, seed+1)
        stays = (rng.random(len(a)) < (1.-smooth(-a/reach))*np.clip(.35+1.6*(clump-.25), 0., 1.)) & (abs(b) < half)
        stays &= abs(b-.25) > 1.55
        if stays.any():
            under = old.at(q[stays])
            new = rows[turn[stays]].copy()
            new[:, :2], new[:, 2] = q[stays], under[:, 2]+ABOVE
            new[:, 3] = rng.uniform(0., 2.*np.pi, len(new))
            new[:, 5:7] = -under[:, 4:6]/np.maximum(under[:, 6:7], .2)
            out[name] = np.round(new, 4).tolist()
    return out


# What stands round the herbs of the dry grassland: what, how many kinds of it the
# village has, its share in the middle of a colony and at its rim.
AROUND = (('Pasture | Rising', 5, .34, .16), ('Pasture | Combed', 4, .20, .10), ('Dale | Rough chalk', 4, .12, .0),
          ('Pasture | Low sprays', 5, .20, .34), ('Pasture | Close bite', 5, .14, .40))


def herbs(patches):
    """Where quaking grass and harebells stand, and the colony of each of them."""
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    at = np.concatenate([np.array(rows, float)[:, :2] for name, rows in sorted(patches.items()) if name.startswith('Chalk grassland |') and rows])
    return at, connected_components(cKDTree(at).sparse_distance_matrix(cKDTree(at), 2.5) > 0., directed=False)[1]


def colonies(village, site, seed=971, reach=3.6, many=3.4):
    """Such herbs grow in rough grass that the sheep have left. Where they stood on
    the bare turf one saw a ring of dark dots in the meadow from afar. So grass
    stands among them, dense in the middle and less and less at the rim."""
    from scipy.spatial import cKDTree
    patches = site['patches']
    at, own = herbs(patches)
    turf = np.concatenate([np.array(rows, float)[:, :2] for name, rows in sorted(patches.items()) if rows and name.startswith(('Pasture', 'Dale', 'Wayside', 'Grazing'))])
    grass = cKDTree(turf)
    # Of a large colony one side can lie in the grass by a road.
    lonely = np.array([len(p) for p in grass.query_ball_point(at, 2.)]) < 14
    alone = [q for q in (at[lonely & (own == k)] for k in range(own.max()+1)) if len(q)]
    rng, out = np.random.default_rng(seed), {}
    old = Old(village, [(q.min(0)-reach-2., q.max(0)+reach+2.) for q in alone])
    walls = np.array(site['barriers'], float)
    for q in alone:
        lo, hi = q.min(0)-reach, q.max(0)+reach
        p = rng.uniform(lo, hi, (int(many*np.prod(hi-lo)), 2))
        far = cKDTree(q).query(p)[0]
        rim = np.clip(far/reach, 0., 1.)
        clump = noise(np.column_stack([p, 0.*far]), 1.7, seed+1)
        stays = rng.random(len(p)) < (1.-smooth((rim-.12)/.88))*np.clip(.45+1.5*(clump-.3), .1, 1.)
        near = walls[np.all((walls[:, :2] < hi) & (walls[:, 2:] > lo), 1)]
        stays &= ~np.any(np.all((p[:, None] > near[None, :, :2]-.25) & (p[:, None] < near[None, :, 2:]+.25), 2), 1)
        p, rim = p[stays], rim[stays]
        under = old.at(p, some=True)
        # Only where the old ground is green.
        green = np.nan_to_num(-1.-under[:, 15], nan=0.) > .55
        p, rim, under = p[green], rim[green], under[green]
        share = np.array([[middle, edge] for *_, middle, edge in AROUND])
        share = share[:, 0]*(1.-rim[:, None])+share[:, 1]*rim[:, None]
        kind = (rng.random(len(p))[:, None]*share.sum(1)[:, None] > share.cumsum(1)).sum(1)
        for i in range(len(p)):
            name, count = AROUND[kind[i]][:2]
            name = f'{name} {rng.integers(count)+1:02}'
            n = under[i, 4:7]
            row = [*p[i], under[i, 2], rng.uniform(0., 2.*np.pi), rng.uniform(.85, 1.15)*(1.-.35*rim[i]), *(-n[:2]/max(n[2], .2))]
            out.setdefault(name, []).append(np.round(row, 4).tolist())
    print('colonies', len(alone), 'of', own.max()+1, 'plants', sum(map(len, out.values())))
    return out


def outline(line, half):
    p = line[::12]
    d = np.gradient(p, axis=0)
    side = half*np.stack([-d[:, 1], d[:, 0]], 1)/np.linalg.norm(d, axis=1)[:, None]
    return np.round(np.concatenate([p+side, (p-side)[::-1]]), 3).tolist()


def main(folder, village, strip_of=None):
    """strip_of is the folder with lane-a.json, if the way has been made."""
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
    plants, lane = {}, Path(strip_of or folder)/'lane-a.json'
    if lane.is_file():
        start, ahead = way.ROAD.points[0]-way.VILLAGE[:2], way.ROAD.way[0]
        box = [(start-65., start+65.)]
        before, new = Old(village, box), Old(lane, box)
        pieces.append(('join', *joined(before, new, start, ahead)[:2]))
        plants = grass(json.loads(lane.read_text(encoding="utf8"))['patches'], site['patches'], before, start, ahead)
        print('join', len(pieces[-1][1]), 'corners', sum(map(len, plants.values())), 'plants')
    for name, rows in colonies(village, site).items():
        plants[name] = plants.get(name, [])+rows
    v, f, at = [], [], 0
    for _, row, face in pieces:
        v.append(row)
        f.append(face+at)
        at += len(row)
    v, f = np.concatenate(v), np.concatenate(f)
    table = json.loads(village.with_suffix('.surfaces.json').read_text(encoding="utf8"))['maps']
    head = dict(version=1, vertices=len(v), triangles=len(f), maps=[['ground', table['ground']['sha256']]], charts=[],
                parts=[dict(name=f'Ground | trod {name}', triangles=len(face), role='surface') for name, _, face in pieces],
                # Feet stand on the old ground, a finger lower.
                ground=dict(lower=site['lower'], shape=[2, 2], height_mm=[-400000]*4),
                barriers=[], interiors=[], bare=bare, sunk=[], plants=[], patches=plants)
    (Path(folder)/'trods.json').write_text(json.dumps(head), encoding="utf8")
    with (Path(folder)/'trods.bin').open('wb') as out:
        out.write(v.astype('<f4').tobytes())
        out.write(f.astype('<u4').tobytes())
    print('trods', len(v), 'corners', len(f), 'triangles')
    return v, f


if __name__ == '__main__':
    main(sys.argv[1], Path(sys.argv[2]), *sys.argv[3:])
