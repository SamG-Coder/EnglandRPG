"""What stands in the Thursday Market, and the well."""
import numpy as np

import kit
import stone
import street
from house import OAK
from kit import UP


def stall(goods, rng):
    return street.stall(rng)


def well(rng):
    """A curb of worn stones, two posts and a windlass with its bucket."""
    mesh = kit.Mesh()
    n = 11
    for i, z in enumerate((-.12, .2, .48)):
        high = .32 if i == 0 else .28 if i == 1 else .2
        a = (np.arange(n)+.5*(i % 2))*2*np.pi/n
        r = np.stack([np.cos(a), np.sin(a), 0*a], 1)
        axes = np.stack([np.cross(UP, r), r, np.broadcast_to(UP, r.shape)], 2)
        kit.boxes(mesh, r*.66+UP*(z+.5*high), [.66*np.pi/n+.05, .14, .5*high-.004],
                  kit.paint(stone.LIME*.8, rng, n, .1, .015), rng, axes, .03)
    kit.turned(mesh, (0., 0., -.1), [(0., 0.), (.54, 0.)], [.012, .013, .012], 'plain', 20, .2)
    for s in (-1., 1.):
        kit.beams(mesh, [[s*.74, 0., -.1]], [[s*.74, 0., 1.72]], .13, .13, OAK, rng, cuts=4)
    kit.beams(mesh, [[-.92, 0., 1.75]], [[.92, 0., 1.75]], .13, .12, OAK, rng, cuts=4)
    kit.rods(mesh, [[-.86, 0., 1.28]], [[.86, 0., 1.28]], .065, OAK*1.1, 'timber', 12, rng=rng)
    for s in (-1., 1.):
        kit.rods(mesh, [[s*.86, 0., 1.28]], [[s*.86, .2, 1.1]], .018, street.IRON, 'iron', 8, .6)
        kit.rods(mesh, [[s*.86, .2, 1.1]], [[s*1.02, .2, 1.1]], .02, OAK, 'timber', 8)
    for x in np.linspace(-.16, .16, 9):
        a = np.linspace(0., 2*np.pi, 13)
        q = np.stack([np.full(13, x)+.02*a/(2*np.pi), .078*np.cos(a), 1.28+.078*np.sin(a)], 1)
        kit.rods(mesh, q[:-1], q[1:], .011, [.33, .27, .17], 'cord', 6)
    kit.rods(mesh, [[.16, -.078, 1.28]], [[.16, -.078, .98]], .011, [.33, .27, .17], 'cord', 6)
    pail(mesh, (.16, -.078, .60), rng)
    return mesh


def pail(mesh, at, rng, high=.26, wide=.14):
    at = np.asarray(at, float)
    n = 12
    a = (np.arange(n)+.5)*2*np.pi/n
    r = np.stack([np.cos(a), np.sin(a), 0*a], 1)
    kit.beams(mesh, at+r*wide*.86, at+r*wide+UP*high, 2*np.pi*wide/n-.002, .016,
              kit.paint(OAK*1.1, rng, n, .12, .01), rng, up=r, cuts=1, edge=.003, wander=0.)
    for z in (.03, high-.05):
        s = wide*(.86+.14*z/high)+.009
        kit.turned(mesh, at+UP*z, [(s, 0.), (s+.004, .002), (s+.004, .024), (s, .026)], OAK*.85, 'osier', 24)
    kit.turned(mesh, at+UP*.02, [(0., 0.), (wide*.86, 0.)], OAK*.6, 'timber', 16)
    t = np.linspace(0., np.pi, 11)
    q = at+np.stack([wide*np.cos(t), 0*t, high-.01+.13*np.sin(t)], 1)
    kit.rods(mesh, q[:-1], q[1:], .006, street.IRON, 'iron', 6, .6)
