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
    face = np.cross(v[f[:, 1]]-v[f[:, 0]], v[f[:, 2]]-v[f[:, 0]])
    n = np.zeros_like(v)
    for j in range(3):
        np.add.at(n, f[:, j], face)
    n = unit(n)
    # The grain is laid on each side from where that side looks, so that it is
    # drawn out nowhere.
    axis = np.abs(face).argmax(1)
    key, f = np.unique((f*3+axis[:, None]).ravel(), return_inverse=True)
    v, n, axis = v[key//3], n[key//3], key % 3
    uv = np.take_along_axis(v, np.array([[1, 2], [0, 2], [0, 1]])[axis], 1)*1.4+rng.uniform(0., 3., 2)
    tone = KINDS[rng.choice(4, p=[.42, .24, .24, .10])]*np.exp(rng.normal(0., .12))
    tone = tone*np.exp(.55*(noise(v, .12, seed+2)-.5)+.45*(noise(v, .028, seed+3)-.5))[:, None]
    high = (v[:, 2]-v[:, 2].min())/np.ptp(v[:, 2])
    # wet and slimy below, dry and pale above
    tone = tone*(.55+.55*smooth((high-.15)/.5))[:, None]
    if k % 3 == 1:
        much = smooth((n[:, 2]-.30+.9*(noise(v, .07, seed+4)-.5)+.5*(noise(v, .022, seed+7)-.5))/.6)*smooth((noise(v, .15, seed+5)-.25)/.4)
        tone = tone*(1.-.85*much[:, None])+MOSS*np.exp(.8*(noise(v, .02, seed+6)-.5))[:, None]*.85*much[:, None]
    m = Mesh()
    m.add(v, n, uv, tone, 'limestone', f.reshape(-1, 3), .80)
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
