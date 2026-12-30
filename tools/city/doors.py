"""The doors of houses that one can enter.

A leaf is a copy of one of a few, hung so that it fits its opening: as wide as that
by its size, and one of HIGH that is nearest below the lintel. It hangs shut in the
scene. `site.doors` tells the game where each one is, and src/viewer/living/doors.rs
turns one of the same kind that can move while somebody goes through."""
import numpy as np

import furniture as made
import kit
from furniture import X, Y, board, nails, strap
from kit import UP

WIDE = .84                       # of a leaf at its own size
HIGH = np.round(np.arange(1.62, 2.36, .08), 3)
LOOKS = 3                        # of each height
MOVES = 2                        # so many of a kind can stand open at once


def leaf(rng, high, look):
    """Four or five planks of oak on ledges, with two straps, a ring and a bar
    behind. The hinge is at the origin, the leaf runs along x, and the street is at
    negative y."""
    mesh = kit.Mesh()
    tone = made.wood(('old oak', 'oak', 'grey')[look], rng)*(.62, .70, .80)[look]
    n = (4, 5, 4)[look]
    cut = np.append(0., np.cumsum(rng.uniform(.8, 1.2, n)))
    cut *= WIDE/cut[-1]
    for a, b in zip(cut[:-1], cut[1:]):
        x = .5*(a+b)
        kit.beams(mesh, [[x, rng.normal(0., .0015), .03]], [[x, rng.normal(0., .0015), high+rng.normal(0., .003)]], b-a-.004, .026,
                  tone*np.exp(rng.normal(0., .09)), rng, up=Y, cuts=5, edge=.0035, wander=.001, hewn=.002, checks=.8)
    # No light comes through between the planks.
    kit.flat(mesh, [[.01, .0085, .04], [WIDE-.01, .0085, .04], [WIDE-.01, .0085, high-.01], [.01, .0085, high-.01]], tone*.35, 'timber')
    for z in (.26, .52*high, high-.24):
        kit.beams(mesh, [[.03, .028, z]], [[WIDE-.03, .028, z]], .125, .030, tone*rng.uniform(.88, 1.02), rng, up=Y, cuts=3, edge=.007, hewn=.002)
        nails(mesh, [[x, -.0135, z+q] for x in .5*(cut[1:]+cut[:-1]) for q in (-.03, .03)], -Y, rng, .0055)
    for z in (.26, high-.24):
        strap(mesh, [[.0, -.0165, z], [.34, -.0165, z], [.60, -.0165, z]], .036, -Y, rng, .004)
        kit.rods(mesh, [[0., -.012, z-.05]], [[0., -.012, z+.05]], .011, made.IRON, 'iron', 9, .6)
    # a ring to pull at on either side
    for side in (-1., 1.):
        q = np.array([WIDE-.10, side*.018, 1.0])
        t = np.linspace(0., 2.*np.pi, 17)
        loop = q+np.stack([.036*np.cos(t), 0.*t+side*.010, .036*np.sin(t)-.036], 1)
        made.tube(mesh, loop, .0046, made.IRON, 'iron', 6, .5)
        kit.rods(mesh, [q-side*.02*Y], [q+side*.016*Y], .009, made.IRON, 'iron', 8, .6)
    return mesh


def title(k, look):
    return f'Door {k:02} {look+1}'


def hang(city, h, origin, along, size, house, barred=False, tended=False):
    """The leaves of one house. Those of one that nobody may enter stay shut, and
    one is tended where somebody sells by day."""
    a = kit.unit(np.asarray(along, float)[:2])
    turn = np.array([[a[0], -a[1]], [a[1], a[0]]])
    origin = np.asarray(origin, float)
    rng = city.lone('doors', *np.round(origin[:2], 2))
    look = int(rng.integers(LOOKS))
    for it in h.leaves:
        at, way, out = (np.asarray(it[key], float) for key in ('at', 'along', 'out'))
        # The lintel has sunk with the house, and the posts lean with it.
        head = np.array([[*(at[:2]+way[:2]*.5*it['wide']), at[2]+it['high']]])
        z = head[0, 2]
        h.sink(head)
        scale = it['wide']/WIDE
        room = it['high']-(z-head[0, 2])-.012
        k = int(np.clip(np.searchsorted(HIGH*scale, room, 'right')-1, 0, len(HIGH)-1))
        name = title(k, look)
        lean = np.array(h.tilt)*max(at[2]+.8-.2, 0.)
        spot = np.append(turn@(at[:2]+lean), at[2])*size+origin
        yaw = float(np.arctan2(*(turn@way[:2])[::-1]))
        rows = city.prototype(name, lambda: leaf(city.lone(name), HIGH[k], look))
        rows.append([*spot, yaw, scale*size, 0., 0.])
        city.hung.append(dict(leaf=name, copy=len(rows)-1, at=np.round(spot, 4).tolist(), yaw=round(yaw, 5), size=round(scale*size, 5),
                              wide=round(it['wide']*size, 4), high=round(HIGH[k]*scale*size, 4), house=house, barred=bool(barred or it['yard']), tended=bool(tended)))


def moving(city):
    """The leaves that turn: some of each kind that hangs anywhere."""
    for name in sorted({it['leaf'] for it in city.hung}):
        for n in range(MOVES):
            part = f'{name} turns {n+1}'
            city.roles[part] = 'leaf'
            city.parts.append((part, city.stock[name].arrays()))
