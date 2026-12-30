"""Boats of the loch: those of tools/city/quay.py with boards on the bottom, which
lie above the water, for a boat in which one sees the loch would sink."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import kit  # noqa: E402
import nets  # noqa: E402
import quay  # noqa: E402
from kit import OAK  # noqa: E402

LIES, WIDE = .062, .165                # how high the boards are over the water, and how wide


def inside(long, wide, deep, z, x):
    """Half the width of the hull at a height, by the lines of quay.boat."""
    t = np.clip(x/(.55*long), -1., 1.)
    draught = .34*deep
    rim = .5*wide*np.clip(1.-abs(t)**2.7, 0., 1.)**.62
    sheer, keel = deep-draught+.42*deep*abs(t)**2.4, -draught+.55*deep*abs(t)**6
    u = np.clip((z-keel)/np.maximum(sheer-keel, 1e-6), 0., 1.)**(1./1.45)
    return np.where(z > keel, rim*np.sin(.5*np.pi*u)**.62, 0.)-.035


def smoothed(m):
    """The planks bend round the hull and are no row of flat pieces, and their
    grain runs from stem to stern."""
    v, f = m.arrays()
    f = f.astype('i8')
    wood = v[:, 12] == kit.KIND['timber']
    # a plank is made of faces of four corners each
    _, own = nets.pieces(len(v), f)
    four = wood & (np.bincount(own)[own] == 4)
    x = v[:, 0]-(np.bincount(own, v[:, 0])/np.bincount(own))[own]
    follow = [abs(np.bincount(own, x*(v[:, c]-(np.bincount(own, v[:, c])/np.bincount(own))[own])))[own] for c in (10, 11)]
    turn = four & (follow[0] > follow[1])
    v[turn, 10:12] = v[turn][:, [11, 10]]
    at = np.where(four)[0]
    _, same = np.unique(np.round(v[at, :3]*2000.).astype('i8'), axis=0, return_inverse=True)
    same = same.ravel()
    n = v[at, 3:6].astype(float)
    # only faces that look about the same way belong together
    side = np.unique(np.column_stack([same, (n[:, 1] > 0.)*2+(n[:, 2] > 0.)]), axis=0, return_inverse=True)[1].ravel()
    mean = np.stack([np.bincount(side, n[:, c]) for c in range(3)], 1)[side]
    mean /= np.maximum(np.linalg.norm(mean, axis=1, keepdims=True), 1e-9)
    v[at, 3:6] = np.where((mean*n).sum(1, keepdims=True) > .7, mean, n)
    return m


def boat(rng, long, wide, deep, planks=6):
    m = smoothed(quay.boat(rng, long, wide, deep, planks))
    x = np.linspace(-.55*long, .55*long, 241)
    half = inside(long, wide, deep, LIES, x)
    n = int(np.ceil(half.max()/WIDE))
    for k in range(-n, n):
        a, b = k*WIDE+.004, (k+1)*WIDE-.004
        room = np.where(half > max(abs(a), abs(b))-.02)[0]
        if len(room) < 8:
            continue
        ends = np.linspace(x[room[0]], x[room[-1]], 3)+np.array([0., rng.uniform(-.3, .3), 0.])
        for p, q in zip(ends[:-1], ends[1:]):
            kit.beams(m, [[p+.004, .5*(a+b), LIES+rng.uniform(-.003, .003)]], [[q-.004, .5*(a+b), LIES+rng.uniform(-.003, .003)]], b-a, .024, kit.paint(OAK*.62, rng, 1, .16, .02), rng, cuts=9, hewn=.003,
                      checks=1.5, edge=.005)
    # what is left between them and the planks of the hull is dark
    y = np.maximum(half, 0.)
    ring = np.concatenate([np.stack([x, y], 1), np.stack([x[::-1], -y[::-1]], 1)])
    c = np.array([0., 0., LIES-.016])
    p = np.concatenate([[c], np.column_stack([ring, np.full(len(ring), c[2])])])
    i = np.arange(1, len(p))
    m.add(p, np.tile([0., 0., 1.], (len(p), 1)), p[:, :2], np.tile(OAK*.16, (len(p), 1)), 'timber', np.stack([0*i, np.roll(i, -1), i], 1), .95)
    return m
