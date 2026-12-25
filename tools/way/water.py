"""Standing and running water of the way: the river with its weir, the stream,
the ponds, puddles and the ditch of the last lane. Each is a sheet that goes a
little under the ground round it, so that the ground draws the shore."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city')]
import path  # noqa: E402
import way  # noqa: E402
from weather import smooth  # noqa: E402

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
    """The stream, with a fold at every row of stones over which it falls."""
    long = land.stream.metres[-1]-1.
    a, b = land.cross-28., land.cross+34.
    s = np.concatenate([np.arange(0., a, .25), np.arange(a, b, .08), np.arange(b, long, .25)])
    half, bend, skew, through = land.running(s, 'half', 'bend', 'skew', 'through')
    wide = half+.55+1.6*through
    t = np.array([-1., -.72, -.48, -.24, 0., .24, .48, .72, 1.])
    along, off = np.repeat(s, len(t)), (bend[:, None]+wide[:, None]*t).ravel()
    level, speed = land.running(along+np.repeat(skew, len(t))*(off-np.repeat(bend, len(t))), 'level', 'speed')
    slow = 1.-.72*np.clip(np.abs(off-np.repeat(bend, len(t)))/np.repeat(half+.15, len(t)), 0., 1.)**2
    return beside(land.stream, along, off), level, grid(len(s), len(t)), BROOK, speed*slow, (along, off)


def pools(land):
    out = []
    for (px, py, reach, _, level), tint in zip(land.pools, (MUDDY, PEATY, BROOK)):
        u, v, f = disc(28)
        # the shore goes in and out by a sixth
        out.append((np.stack([px+1.08*reach*u, py+1.08*reach*v], 1), np.full(len(u), level), f, tint))
    return out


def puddles(land, low=0., high=1e9):
    """Those that lie in a stretch of the road."""
    out = []
    for s0, off, long, wide, _, level in land.puddles:
        if low < s0 < high:
            u, v, f = disc(14, (0., .7, 1., 1.2))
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
        deep = np.clip(z-land.height(*at.T), 0., .3)
        v = np.zeros((len(at), 16), '<f4')
        v[:, :2], v[:, 2], v[:, 6] = at-shift[:2], z-shift[2], 1.
        v[:, 7] = (.30-deep)/.40
        v[:, 8:11] = tint
        v[:, 12:14] = at/2.14
        if flow:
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
