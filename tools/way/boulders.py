"""Stones of the river for the weir and the ford: a few, each made with care,
that lie there as copies of different size and turn."""

import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent/'city')]
from kit import Mesh, unit  # noqa: E402
from weather import noise, smooth  # noqa: E402

# what the ice has left in the clay of the vale: gritstone, limestone, sandstone,
# and a dark one from farther north
KINDS = np.array([[.215, .190, .150], [.300, .285, .240], [.235, .180, .120], [.120, .118, .110]])
MOSS = np.array([.058, .070, .024])
MANY = 14
# half its length in the model
SIZE = .25


def ball(times):
    """A ball of triangles that are all about alike."""
    g = (1.+5.**.5)/2.
    v = [[-1, g, 0], [1, g, 0], [-1, -g, 0], [1, -g, 0], [0, -1, g], [0, 1, g], [0, -1, -g], [0, 1, -g],
         [g, 0, -1], [g, 0, 1], [-g, 0, -1], [-g, 0, 1]]
    f = np.array([[0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11], [1, 5, 9], [5, 11, 4], [11, 10, 2],
                  [10, 7, 6], [7, 1, 8], [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9], [4, 9, 5],
                  [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1]])
    v = unit(np.array(v, float))
    for _ in range(times):
        edges = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1)
        edges, back = np.unique(edges, axis=0, return_inverse=True)
        a, b, c = (back.reshape(3, -1)+len(v))
        v = np.concatenate([v, unit(v[edges].mean(1))])
        f = np.concatenate([np.stack(q, 1) for q in ((f[:, 0], a, c), (f[:, 1], b, a), (f[:, 2], c, b), (a, b, c))])
    return v, f


def skin(v, f, rng, scale=1.4):
    """Corners, normals, places on the map and triangles of a lump. The grain is
    laid on each side from where that side looks, so that it is drawn out nowhere."""
    face = np.cross(v[f[:, 1]]-v[f[:, 0]], v[f[:, 2]]-v[f[:, 0]])
    n = np.zeros_like(v)
    for j in range(3):
        np.add.at(n, f[:, j], face)
    axis = np.abs(face).argmax(1)
    key, f = np.unique((f*3+axis[:, None]).ravel(), return_inverse=True)
    v, n, axis = v[key//3], unit(n)[key//3], key % 3
    uv = np.take_along_axis(v, np.array([[1, 2], [0, 2], [0, 1]])[axis], 1)*scale+rng.uniform(0., 3., 2)
    return v, n, uv, f.reshape(-1, 3)


def boulder(rng, k):
    """One stone. The ice has ground flat sides on it and the river has rounded
    their edges. Some have moss on top, and all are darker below."""
    d, f = ball(4)
    sides = unit(rng.normal(0., 1., (int(rng.integers(8, 13)), 3)))
    far = rng.uniform(.62, 1., len(sides))
    sharp = rng.uniform(7., 16.)
    r = (np.clip(d@sides.T, 1e-6, None)/far)**sharp
    v = d*np.minimum(r.sum(1)**(-1./sharp), 1.25)[:, None]
    v = v*np.array([1., rng.uniform(.62, .9), rng.uniform(.46, .70)])
    seed = 700+10*k
    v = v+d*(.10*(noise(v, .45, seed)-.5)+.035*(noise(v, .16, seed+1)-.5))[:, None]
    v = v*SIZE/np.abs(v[:, 0]).max()
    v, n, uv, f = skin(v, f, rng)
    tone = KINDS[rng.choice(4, p=[.42, .24, .24, .10])]*np.exp(rng.normal(0., .12))
    tone = tone*np.exp(.55*(noise(v, .12, seed+2)-.5)+.45*(noise(v, .028, seed+3)-.5))[:, None]
    high = (v[:, 2]-v[:, 2].min())/np.ptp(v[:, 2])
    # wet and slimy below, dry and pale above
    tone = tone*(.55+.55*smooth((high-.15)/.5))[:, None]
    if k % 3 == 1:
        much = smooth((n[:, 2]-.30+.9*(noise(v, .07, seed+4)-.5)+.5*(noise(v, .022, seed+7)-.5))/.6)*smooth((noise(v, .15, seed+5)-.25)/.4)
        tone = tone*(1.-.85*much[:, None])+MOSS*np.exp(.8*(noise(v, .02, seed+6)-.5))[:, None]*.85*much[:, None]
    m = Mesh()
    m.add(v, n, uv, tone, 'limestone', f, .80)
    return m


# half the length, depth and height of a stone at the corner of a footing
QUOIN = np.array([.165, .118, .078])


def quoin(rng, k):
    """A larger piece of chalk, roughly squared, for the corner of a footing."""
    d, f = ball(4)
    # six sides, none quite square to the next, and edges struck off
    square = np.concatenate([np.eye(3), -np.eye(3)])
    sides = unit(np.concatenate([square+rng.normal(0., .10, (6, 3)), rng.normal(0., 1., (7, 3))]))
    far = np.concatenate([rng.uniform(.93, 1.03, 6), rng.uniform(1.10, 1.36, 7)])
    sharp = rng.uniform(9., 14.)
    v = d*(((np.clip(d@sides.T, 1e-6, None)/far)**sharp).sum(1)**(-1./sharp))[:, None]*QUOIN
    seed = 1200+10*k
    v = v+unit(d/QUOIN)*(.016*(noise(v, .13, seed)-.5)+.011*(noise(v, .05, seed+1)-.5)+.006*(noise(v, .02, seed+2)-.5))[:, None]
    v, n, uv, f = skin(v, f, rng, 1.)
    tone = np.array([.290, .262, .210])*np.exp(rng.normal(0., .10)+.35*(noise(v, .10, seed+3)-.5)+.40*(noise(v, .03, seed+4)-.5))[:, None]
    # dirt that the rain has thrown up from the ground
    tone = tone*(.74+.26*smooth((v[:, 2]/QUOIN[2]+.7+.8*(noise(v, .06, seed+5)-.5))/.9))[:, None]
    m = Mesh()
    m.add(v, n, uv, tone, 'chalk', f, .80)
    return m


def clod(rng, k):
    """A lump of dug earth, as the spade leaves it."""
    d, f = ball(2)
    v = d*np.array([1., rng.uniform(.65, .95), rng.uniform(.5, .75)])*(1.+.8*(noise(d, .8, 1300+k)-.5)+.5*(noise(d, .35, 1310+k)-.5))[:, None]*.05
    v, n, uv, f = skin(v, f, rng)
    m = Mesh()
    m.add(v, n, uv, np.array([.120, .090, .062])*np.exp(.7*(noise(v, .03, 1320+k)-.5))[:, None], 'earth', f, .95)
    return m


def lay(city, at, size, slope=None, turn=None, dry=False):
    """Copies of the stones at these points, half of their length being size. turn
    says which way each lies, dry leaves out those with moss."""
    rng = city.own('boulders', *np.round(at[0], 1))
    last = -1
    for i, (q, s) in enumerate(zip(at, size)):
        k = int(rng.choice([k for k in range(MANY) if k != last and not (dry and k % 3 == 1)]))
        last = k
        rows = city.prototype(f'Boulder {k:02}', lambda k=k: boulder(city.own('boulder', k), k))
        dx, dy = (0., 0.) if slope is None else slope[i]
        rows.append([*q, rng.uniform(0., 2.*np.pi) if turn is None else turn[i], s/SIZE, dx, dy])
