"""Blocks that broke out of the cliff and lie at its foot. Each is cut by the
joints of the rock, chipped at its edges, and the longer it has lain in the waves
the rounder it is."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import boulders  # noqa: E402
import crags  # noqa: E402
import kit  # noqa: E402
import nets  # noqa: E402
from quick import noise  # noqa: E402
from weather import smooth  # noqa: E402

SIZE = .50                                # half the length of a block in the model
CELL = .017                               # metres to a side of the cells it is made of
# How each of them lies: high and dry, in the white belt, or in the waves.
LIES = dict(dry=(8, 5.), white=(8, 1.05), wet=(6, -.10))


class Block:
    """One of them as a function of the place."""

    def __init__(self, rng, k, worn):
        self.half = SIZE*np.array([1., rng.uniform(.58, .86), rng.uniform(.40, .66)])
        # three pairs of sides along the joints, and some that broke across them
        square = np.concatenate([np.eye(3), -np.eye(3)])
        way = np.concatenate([square+rng.normal(0., .13, (6, 3)), rng.normal(0., 1., (8, 3))])
        self.way = kit.unit(way)
        reach = (abs(self.way)*self.half).sum(1)
        self.far = np.concatenate([(self.half*[1., 1., 1.])[[0, 1, 2, 0, 1, 2]]*rng.uniform(.88, 1., 6), reach[6:]*rng.uniform(.62, .86, 8)])
        self.turn = np.linalg.qr(rng.normal(0., 1., (3, 3)))[0]
        self.at, self.worn, self.seed = rng.uniform(-60., 60., 3), worn, 3300+10*k

    def __call__(self, p):
        p = np.asarray(p, float)
        side = p@self.way.T-self.far
        r = .006+.055*self.worn
        most = side.max(1)
        f = most+r*np.log(np.exp((side-most[:, None])/r).sum(1))
        f += (.05+.06*self.worn)*(noise(p+self.at, .42, self.seed)-.5)
        near = abs(f) < .16
        f[near] += crags.Cliff.worn(p[near]@self.turn+self.at, np.full(near.sum(), .95*self.worn))
        return f


def block(rng, k, lies):
    """One block as a mesh, half its length being SIZE."""
    worn = dict(dry=rng.uniform(0., .12), white=rng.uniform(.12, .55), wet=rng.uniform(.6, 1.))[lies]
    it = Block(rng, k, worn)
    wide = nets.WIDE*2**(crags.SIZES-1)*CELL
    n = int(np.ceil((SIZE*1.15)/wide))
    at = np.stack(np.meshgrid(*[np.arange(-n, n)]*3, indexing='ij'), -1).reshape(-1, 3)
    with nets.Hands(it, 1) as hands:
        v, size, f = nets.skin(hands, at, np.zeros(len(at), int), CELL, crags.SIZES)
        v, n = nets.pulled(hands, v, size)
    # whatever has come off it is not part of it
    _, own = nets.pieces(len(v), f)
    f = f[own[f[:, 0]] == np.bincount(own).argmax()]
    use, f = np.unique(f, return_inverse=True)
    v, n, f = v[use], n[use], f.reshape(-1, 3)
    hollow = np.clip(.5*(it(v+.05*n)/.05+it(v+.15*n)/.15), 0., 1.)
    low = v[:, 2].min()
    tone, rough = crags.coat(v@it.turn+it.at, n, hollow, np.full(len(v), 1.), high=LIES[lies][1]+v[:, 2]*(1. if lies == 'dry' else .8))
    # It stands in earth or in gravel, which has crept up its sides.
    tone *= (.62+.38*smooth((v[:, 2]-low-.10+.10*(noise(v, .12, it.seed+1)-.5))/.16))[:, None]
    # the grain is laid on each side from where that side looks
    q = n.copy()
    for _ in range(8):
        mean = q[f].mean(1)
        q = kit.unit(np.stack([sum(np.bincount(f[:, j], mean[:, i], len(q)) for j in range(3)) for i in range(3)], 1))
    axis = abs(q[f].sum(1)).argmax(1)
    key, f = np.unique((f*3+axis[:, None]).ravel(), return_inverse=True)
    corner, axis = key//3, key % 3
    uv = np.take_along_axis(v[corner], np.array([[1, 2], [0, 2], [0, 1]])[axis], 1)+rng.uniform(0., 3., (3, 2))[axis]
    mesh = kit.Mesh()
    mesh.add(v[corner], n[corner], uv, tone[corner], 'crag', f.reshape(-1, 3), rough[corner])
    return mesh


# What the waves have thrown up: half the width of a piece of beach, and how many there are.
WIDE, BEACHES = .62, 8
PINK = np.array([[.300, .205, .165], [.255, .180, .150], [.240, .215, .190], [.345, .275, .225], [.175, .150, .138], [.330, .245, .215], [.290, .270, .250], [.205, .135, .110]])


def beach(rng, k):
    """Shingle of one to four centimetres, stone beside stone, as much as two arms
    can reach. Some pieces are finer than others, as the waves sort them."""
    m = kit.Mesh()
    balls = [boulders.ball(q) for q in (1, 2)]
    coarse = (k % 4)/3.
    least, most = .0052+.002*coarse, .0125+.011*coarse
    # the large ones first, and the small ones lie in what is left
    want = int(5200*(1.-.45*coarse))
    q = rng.uniform(-WIDE, WIDE, (want*3, 2))
    r = least+(most-least)*np.sort(rng.uniform(0., 1., len(q))**2.1)[::-1]
    bend = 1.+.12*np.sin(3.*np.arctan2(q[:, 1], q[:, 0])+k)+.07*np.sin(7.*np.arctan2(q[:, 1], q[:, 0])+2.*k)
    on = np.hypot(*q.T) < .92*WIDE*bend
    q, r = q[on], r[on]
    from scipy.spatial import cKDTree
    tree = cKDTree(q)
    pairs = tree.query_pairs(2.*most*.86, output_type='ndarray')
    close = np.linalg.norm(q[pairs[:, 0]]-q[pairs[:, 1]], axis=1) < .80*(r[pairs[:, 0]]+r[pairs[:, 1]])
    pairs = np.sort(pairs[close], 1)
    keep = np.ones(len(q), bool)
    order = np.argsort(pairs[:, 0], kind='stable')
    for a, b in pairs[order]:
        if keep[a]:
            keep[b] = False
    q, r = q[keep], r[keep]
    for (x, y), s in zip(q, r):
        d, f = balls[int(s > .0125)]
        long, flat, turn = rng.uniform(1., 1.45), rng.uniform(.42, .78), rng.uniform(0., 6.28)
        lean = rng.normal(0., .22, 2)
        v = d*np.array([s*long, s*rng.uniform(.8, 1.), s*flat])*(1.+.30*(noise(d*1.+k+x*40., .9, 1431)-.5))[:, None]
        c, t = np.cos(turn), np.sin(turn)
        v = np.column_stack([v[:, 0]*c-v[:, 1]*t, v[:, 0]*t+v[:, 1]*c, v[:, 2]+lean[0]*v[:, 0]+lean[1]*v[:, 1]])
        face = np.cross(v[f[:, 1]]-v[f[:, 0]], v[f[:, 2]]-v[f[:, 0]])
        n = kit.unit(np.stack([sum(np.bincount(f[:, j], face[:, i], len(v)) for j in range(3)) for i in range(3)], 1))
        rim = max(np.hypot(x, y)/WIDE-.62, 0.)
        v += [x, y, .34*s*flat+rng.uniform(0., .30)*s-.055*rim]
        tone = PINK[rng.integers(len(PINK))]*np.exp(rng.normal(0., .20))*np.ones((len(v), 1))
        tone = tone*(.52+.48*smooth((n[:, 2]+.75)/.9))[:, None]
        m.add(v, n, v[:, :2]*1.6+rng.uniform(0., 3., 2), .92*tone, 'crag', f, .80)
    return m
