"""Standing and running water of the way: the river with its weir, the stream,
the ponds, puddles and the ditch of the last lane. Each is a sheet that goes a
little under the ground round it, so that the ground draws the shore."""
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city')]
import path  # noqa: E402
import rubble  # noqa: E402
import way  # noqa: E402
import wood  # noqa: E402
from weather import noise, smooth  # noqa: E402

RIPPLES = 'Pond | water over the southern bed'
# how much light the water takes away, against the clear pond under the chalk
RIVER, BROOK, MUDDY, PEATY = (1.75, 1.45, 2.3), (1., 1., 1.1), (2.4, 2.6, 4.2), (3.2, 4.4, 7.)


def grid(rows, across):
    """The triangles of a sheet with so many rows and points across."""
    i, j = np.meshgrid(np.arange(rows-1), np.arange(across-1), indexing='ij')
    q = (i*across+j).ravel()
    return np.concatenate([np.stack([q, q+across, q+across+1], 1), np.stack([q, q+across+1, q+1], 1)])


def beside(line, s, off):
    """Points beside a line."""
    p, d = line.at(s)
    return p+np.stack([-d[:, 1], d[:, 0]], 1)*np.asarray(off)[:, None]


def disc(around, rings=(0., .5, .8, 1., 1.22)):
    """A round sheet about nought, and its triangles."""
    a = np.linspace(0., 2.*np.pi, around+1)
    r = np.array(rings)
    return (r[:, None]*np.cos(a)).ravel(), (r[:, None]*np.sin(a)).ravel(), grid(len(r), around+1)


def river(land):
    """It goes slowly where the weir holds it back, and quicker below."""
    s = np.unique(np.concatenate([np.arange(0., land.river.metres[-1], 2.),
                                  land.bridge-way.WEIR+np.arange(-6., 6., .5)]))
    t = np.array([-18., -15.5, -14., -13., -12., -10., -6., 0., 6., 10., 12., 13., 14., 15.5, 18.])
    along, off = np.repeat(s, len(t)), np.tile(t, len(s))
    return beside(land.river, along, off), land.water(along), grid(len(s), len(t)), RIVER, *flow(land, along, off)


def flow(land, along, off):
    """How fast the river runs at each point of its sheet, and its chart."""
    slanted = getattr(land, 'slanted', lambda off, run: run)
    up = land.bridge-slanted(off, along)-way.WEIR
    speed = np.where(up > 0., .30, .75)+1.5*np.exp(-((up+1.2)/2.6)**2)
    # By the banks and in the shallows it is held back.
    return speed*(1.-.75*smooth((abs(off)-9.)/6.))+.02, (along, off)


def brook(land):
    """The stream, with a fold at every row of stones over which it falls. Near
    the road it is fine enough for the waves that stand behind single stones."""
    a, b, c, d = land.cross-28., land.cross-12., land.cross+12., land.cross+34.
    # It begins within the water of its spring and ends within the river's.
    m = np.arange(0., land.stream.metres[-1], .1)
    first = path.SPRING[2]-1.
    long = m[np.argmax(abs(land.river.near(*land.stream.at(m)[0].T)[0]) < 14.2)]
    few, many = np.linspace(-1., 1., 13), np.linspace(-1., 1., 161)
    out = []
    for s, t in ((np.concatenate([np.arange(first, a, .25), np.arange(a, b, .08), [b]]), few), (np.linspace(b, c, 686), many),
                 (np.concatenate([np.arange(c, d, .08), np.arange(d, long, .25), [long]]), few)):
        half, bend, skew = land.running(s, 'half', 'bend', 'skew')
        shore = [shores(land, s, side) for side in (-1., 1.)]
        n, side = len(t), np.where(t < 0., 0, 1)
        along, off = np.repeat(s, n), (bend[:, None]+t*np.stack(shore, 1)[:, side]).ravel()
        within = off-np.repeat(bend, n)
        level, reach = land.surface(along, within), np.repeat(half+.2, n)
        speed, = land.running(along+np.repeat(skew, n)*np.clip(within, -reach, reach), 'speed')
        slow = 1.-.72*np.clip(np.abs(within)/np.repeat(half+.15, n), 0., 1.)**2
        speed = speed*slow
        if n == len(many):
            level = level+wakes(land, along, off, speed)
        at = beside(land.stream, along, off)
        # Nobody sees where the sheet ends: its rim goes down into the ground, and
        # its two ends below other water.
        rim = np.tile(abs(t) == 1., len(s))
        level[rim] = np.minimum(level[rim], land.height(*at[rim].T)-.03)
        level = level-.06*np.maximum(along == first, along == long)
        # Where the bed bends or widens the water follows it.
        spread = (.5*(shore[0]+shore[1])/(half+.45))**.35
        out.append((at, level, grid(len(s), n), BROOK, speed, (along, within/np.repeat(spread, n))))
    return out


def shores(land, s, side):
    """How far from the middle of its bed the sheet has to go on one side, so
    that it ends within the bank."""
    half, bend = land.running(s, 'half', 'bend')
    out = half[:, None]*.7+np.arange(0., 4., .06)
    along = np.repeat(s, out.shape[1])
    ground = land.height(*beside(land.stream, along, (bend[:, None]+side*out).ravel()).T)
    dry = (ground > land.surface(along, side*out.ravel())+.03).reshape(out.shape)
    # A single stone in the water is no shore.
    dry = dry & np.roll(dry, -1, 1) & np.roll(dry, -2, 1)
    dry[:, -3:] = True
    reach = out[np.arange(len(s)), dry.argmax(1)]+.12
    wide = int(np.ceil(.5/np.diff(s).mean()))
    return ndimage.gaussian_filter1d(ndimage.maximum_filter1d(reach, 2*wide+1), .5*wide)


def breaking(land):
    """The stones that stand out of the stream near the road: how far along it,
    how far off its middle, and half their width."""
    out = []
    for name, rows in rubble.lie(land, (path.SPLASH-14., path.SPLASH+14.)).items():
        if name[:-3] not in ('Rolled stones', 'Stepping stone', 'Brook stones'):
            continue
        v, f = rubble.make(name).arrays()
        p, same = np.unique(v[:, :3].round(5), axis=0, return_inverse=True)
        f = same.ravel()[f]
        count, stone = connected_components(coo_matrix((np.ones(2*len(f)), (f[:, :2].ravel(), f[:, 1:].ravel())), (len(p), len(p))), False)
        for x, y, z, turn, scale, *_ in rows:
            d, run = land.stream.near(np.array([x]), np.array([y]))
            if abs(run[0]-land.cross) > 11.5 or abs(d[0]) > 3.8:
                continue
            q = scale*p
            q = np.stack([x+q[:, 0]*np.cos(turn)-q[:, 1]*np.sin(turn), y+q[:, 0]*np.sin(turn)+q[:, 1]*np.cos(turn), z+q[:, 2]], 1)
            d, run = land.stream.near(q[:, 0], q[:, 1])
            over = q[:, 2]-land.surface(run, d-land.running(run, 'bend')[0])
            for k in range(count):
                own = (stone == k) & (over > -.012)
                # Of a whole row only a few stand out enough for waves of their own.
                row = name.startswith('Brook')
                if own.sum() > 3 and over[own].max() > .008+.017*row and wood.dice(*np.rint(40.*q[own].mean(0)[:2]).astype(int)[:, None], 752)[0] > .55*row:
                    out.append((run[own].mean(), d[own].mean(), .5*np.ptp(d[own])))
    return np.array(out).reshape(-1, 3)


def wakes(land, along, off, speed):
    """Waves that stand where they are: the water piles up before a stone and
    leaves it in two lines that open like a V."""
    out = np.zeros(len(along))
    rough = noise(np.stack([along, off, 0.*off], 1), .09, 751)
    tree = cKDTree(np.stack([along, off], 1))
    for s, d, r in breaking(land):
        if r < .03:
            continue
        near = np.array(tree.query_ball_point([s+.35, d], .75+r))
        if not len(near):
            continue
        x, y = along[near]-s, abs(off[near]-d)
        quick = np.clip(speed[near[np.argmin(abs(x+r+.05)+y)]], 0., 1.3)
        high = .0065*min(quick/.6, 1.5)*min(r/.07, 1.4)**.5
        # The slower the water, the longer and lower they are.
        w = .021+.015*smooth((.6-quick)/.3)
        arm = (y-(.85*r+.40*np.maximum(x, 0.))+.07*(rough[near]-.5)*smooth(x/.25))/w
        lines = np.exp(-arm**2)-.55*np.exp(-((arm-2.1)/1.2)**2)+.5*np.exp(-((arm+2.9)/.9)**2)*(y > .02)
        lines *= smooth((x+.4*r)/.06)*np.exp(-np.maximum(x, 0.)/(.12+.32*quick))*smooth((.95-x)/.4)
        front = np.exp(-((np.hypot(x, y)-r-w)/w)**2)*smooth(-x/(.5*r+.01))
        out[near] += high*(.45+1.1*rough[near])*(lines+1.1*front)
    # Where many of them meet they do not grow for ever.
    return .012*np.tanh(out/.012)*smooth((11.8-abs(along-land.cross))/.6)


def pools(land):
    out = []
    for k, ((px, py, reach, _, level), tint) in enumerate(zip(land.pools, (MUDDY, PEATY, BROOK))):
        u, v, f = disc(48)
        # the shore goes in and out by a sixth more than its bays do
        reach = reach*path.shore(k, u, v)
        out.append((np.stack([px+1.08*reach*u, py+1.08*reach*v], 1), np.full(len(u), level), f, tint))
    return out


def puddles(land, low=0., high=1e9):
    """Those that lie in a stretch of the road."""
    out = []
    for s0, off, long, wide, _, level in land.puddles:
        if low < s0 < high:
            u, v, f = disc(36, (0., .35, .55, .7, .82, .92, 1., 1.08, 1.18, 1.3, 1.45))
            tint = PEATY if path.M0 < s0 < path.M1 else MUDDY
            out.append((beside(way.ROAD, s0+long*u, off+wide*v), np.full(len(u), level), f, tint))
    return out


def lend(city, land, name, sheets, shift=(0., 0., 0.)):
    """Put sheets of water into a scene, made of the village's own water."""
    shift = np.array(shift)
    pond, _ = city.village.part(RIPPLES)
    vertices, faces, start = [], [], 0
    for at, z, f, tint, *flow in sheets:
        z = np.asarray(z, float)
        # Who knows its bed better than the map of the land says so.
        deep = flow[2] if len(flow) > 2 else np.clip(z-land.height(*at.T), 0., .3)
        v = np.zeros((len(at), 16), '<f4')
        v[:, :2], v[:, 2], v[:, 6] = at-shift[:2], z-shift[2], 1.
        v[:, 7] = (.30-deep)/.40
        v[:, 8:11] = tint
        v[:, 12:14] = at/2.14
        if flow and flow[0] is not None:
            # Where it runs the chart lies along it, and the roughness that no
            # water has says how fast: see flowSlopes in visibility.glsl.
            v[:, 3], v[:, 12:14] = np.clip(flow[0]/2.5, 0., 1.), np.stack(flow[1], 1)/2.14
            across = int(f[0][1]-f[0][0])
            p = np.column_stack([at, z]).reshape(-1, across, 3)
            n = np.cross(np.gradient(p, axis=0), np.gradient(p, axis=1)).reshape(-1, 3)
            v[:, 4:7] = n/np.linalg.norm(n, axis=1, keepdims=True)*np.where(n[:, 2:] < 0., -1., 1.)
        v[:, 14:16] = pond[0, 14:16]
        a, b, c = (v[f[:, k], :3] for k in range(3))
        turn = np.cross(b-a, c-a)[:, 2] < 0.
        f = f.copy()
        f[turn] = f[turn][:, ::-1]
        vertices.append(v)
        faces.append(f+start)
        start += len(v)
    city.lent[name] = np.concatenate(vertices), np.concatenate(faces).astype('<u4')
    city.patches[name] = [[0., 0., 0., 0., 1., 0., 0.]]
