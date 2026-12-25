"""The other great gates of York as they may have stood in 1368. Each had a
barbican like that of Monk Bar. The upper half of Micklegate Bar is of the
fourteenth century. Bootham Bar and Walmgate Bar are lower. How they looked in
detail then is not known. docs/history/york.md

The axes are those of gate.py: y points out of the city."""
import numpy as np

import gate
import kit
import stone
from gate import DEEP, HALF, SPRING, WALK, WAY, X, Y
from kit import UP
from stone import LIME, Opening


def below(mesh, rng):
    """What all of them share: the passage, the barbican and the ends of the
    walls beside it."""
    for part in (gate.passage, gate.barbican, gate.ends):
        part(mesh, rng)
    kit.rods(mesh, [[0., -2., 3.408]], [[0., -2., 4.26]], .008, gate.IRON, 'iron', 8, .6)


def turret(mesh, rng, s, w, d, low, high):
    """A turret at a corner, on corbels."""
    c = np.array([s*(w-.25), d-.25, 0.])
    gate.corbel(mesh, c, (.62, .92, 1.2), low, .32, rng)
    gate.drum(mesh, c, 1.13, low+.96, high, rng)
    gate.crown(mesh, c, 1.13, high, .8, 6, rng)
    for z in (low+1.9, ):
        for q in (.25, .5, .75):
            a = np.pi/2+s*(q-.5)*-2.2
            r = np.array([np.cos(a), np.sin(a), 0.])
            ax = np.stack([np.cross(UP, r), r, UP], 1)
            kit.boxes(mesh, [c+r*1.158+UP*z, c+r*1.158+UP*(z+.05)], [[.03, .015, .42], [.14, .015, .03]], [.02, .02, .02], rng, ax, .002,
                      'plain')


def walls(mesh, rng, w, d, low, top, front, back, beds=None, side=()):
    """Four faces of a tower with their battlement and a roof of lead."""
    cut = dict(start=low, course=(.2, .34) if beds is None else beds, cell=.2)
    for o, u, n, a, holes, orders in ((np.array([w, d, 0.]), -X, Y, w, front, 2), (np.array([-w, -d, 0.]), X, -Y, w, back, 2),
                                      (np.array([w, -d, 0.]), Y, X, d, side, 1), (np.array([-w, d, 0.]), -Y, -X, d, side, 1)):
        stone.pierced(mesh, o, u, n, 2*a, top, rng, list(holes), orders, quoin=(0, 0) if u[1] == 0. else (1, 1), **cut)
        p, q = o[:2]+n[:2]*0., (o+u*2*a)[:2]
        stone.coping(mesh, (*p, top-.12), (*q, top-.12), .22, .16, rng)
        stone.battlement(mesh, p+u[:2]*.1, q-u[:2]*.1, rng, n, top, breast=.85, merlon=.8, wide=1.1, gap=.62)
    kit.flat(mesh, [[-w, -d, top+.05], [w, -d, top+.05], [w, d, top+.05], [-w, d, top+.05]], stone.LEAD, 'slate')


def low(mesh, rng, top=10.4):
    """Two storeys over the passage, with a turret at both outer corners."""
    w, d = HALF, DEEP
    slit = dict(rise=None, ring=.14, reveal=.35, kind='dark')
    front = [Opening(w, -.4, WAY, SPRING, 1., .62, 1.1), Opening(w, 6.9, .50, 7.9, 1.5, .2, .4, 'glass', 2),
             Opening(w-2.5, 7., .055, 8.2, **slit), Opening(w+2.5, 7., .055, 8.2, **slit)]
    back = [Opening(w, -.4, WAY, SPRING, 1., .95, 2.1), Opening(w-1.3, 6.9, .34, 8.1, 1.4, .16, .4, 'dark'),
            Opening(w+1.3, 6.9, .34, 8.1, 1.4, .16, .4, 'glass', 1)]
    side = [Opening(d, WALK+.02, .42, WALK+1.55, 1.4, .18, .35, 'dark')]
    walls(mesh, rng, w, d, -.6, top, front, back, stone.level_courses(-.6, top+.4, rng), side)
    stone.coping(mesh, (w, d, 6.1), (-w, d, 6.1), .2, .16, rng)
    for s in (-1., 1.):
        turret(mesh, rng, s, w, d, 7.0, 11.4)


def tall(mesh, rng):
    """The tower of Monk Bar and one storey more, a little narrower."""
    gate.tower(mesh, rng)
    gate.gallery(mesh, rng)
    w, d, z = HALF-1.15, DEEP-1.0, gate.FLOORS[2]
    front = [Opening(w-1.5, z+.95, .3, z+1.75, 1.5, .16, .35, 'glass', 1), Opening(w+1.5, z+.95, .3, z+1.75, 1.5, .16, .35, 'glass', 1)]
    walls(mesh, rng, w, d, z, z+3.1, front, [Opening(w, z+.95, .5, z+1.7, 1.4, .18, .35, 'glass', 2)])
    # men of stone on the battlement, as they stand there now
    for x in (-3.1, 0., 3.1):
        p = np.array([x, DEEP-.2, z+1.6])
        kit.turned(mesh, p, [(.17, 0.), (.19, .34), (.15, .62), (.22, .84), (.19, 1.02), (.08, 1.10), (.075, 1.16), (.115, 1.22), (.12, 1.33),
                             (.06, 1.43), (.0, 1.45)], LIME*.9)
