"""What people have put on the land: the houses outside the ditch with what lies
before their doors, the boats in the bay and at the landing, and the things that
stand about in the two courts of the castle."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import boulders  # noqa: E402
import castle  # noqa: E402
import croft  # noqa: E402
import doorsteps  # noqa: E402
import furniture as made  # noqa: E402
import garden  # noqa: E402
import ground as city_ground  # noqa: E402
import indoors  # noqa: E402
import kit  # noqa: E402
import quay  # noqa: E402
import rubblework as rubble  # noqa: E402
import stones  # noqa: E402
import street  # noqa: E402
import strone  # noqa: E402
import tackle  # noqa: E402
import wares  # noqa: E402
from kit import OAK, unit  # noqa: E402
from rooms import Room, spear  # noqa: E402
from weather import smooth  # noqa: E402

# Boats: place, which way the stem looks, length, breadth, whether it floats
BOATS = [((-10.5, 88.5), (.62, .78), 6.2, 1.75, False), ((-14.2, 93.0), (.75, .66), 5.8, 1.7, False), ((33.4, -45.8), (.84, -.55), 9.4, 2.3, True),
         ((27.6, -44.6), (.70, -.71), 5.9, 1.7, False)]


def settle(place):
    """All of it. place is the builder, see urquhart.py."""
    for k, home in enumerate(place.land.homes):
        house(place, k, *home)
    boats(place)
    courts(place)
    smithy(place)
    stable(place)
    stones.shore(place)
    paths(place)


def house(place, k, at, d, level, long, deep, seed):
    rng = place.lone('house', k)
    side = np.array([-d[1], d[0]])
    there = lambda u, v: at+u*d+v*side
    high = rng.uniform(1.36, 1.52)
    h = croft.House(rng, long, deep, high, (4.3 if long < 10. else 4.6) if long < 15. else 5.3, rng.uniform(-.17, -.04)*long, seed, k in strone.ENTER)
    low = lambda u, v: float(place.land.height(*there(u, v)))-level
    mesh = h.build(low)
    place.part(f'House {k+1}', mesh.placed((*at, level), d))
    yaw = float(np.arctan2(d[1], d[0]))
    for x, y, z, turn, size in h.stones:
        n = int(rng.integers(boulders.MANY))
        place.prototype(f'Shore stone {n:02}', lambda n=n: stones.red(place.own('shore stone', n), n)).append([*there(x, y), level+z, yaw+turn, size, 0., 0.])
    place.smokes.append([*there(*h.smoke[:2]), level+float(h.smoke[2]), float(rng.uniform(.35, .8))])
    if h.enter:
        place.solid += [[tuple(there(*q)) for q in row] for row in h.solid()]
        who = strone.WHO[k]
        indoors.croft_room(place, h, who, f'{who.capitalize()} | goods', (*at, level), d, {'ewen': 'herds', 'adam': None}.get(who, who))
    else:
        place.solid.append([tuple(there(*q)) for q in h.outline(np.linspace(0., 2.*np.pi, 40), .06)])
    # peat, wood, a midden and a tub before the door, not at every house alike
    door, front = h.door, -.5*deep
    spots = [('Peat stack', lambda: croft.peats(place.own('peats')), (door+3.6, front-.75), (1., .06), (1.25, .5)),
             ('Logs', lambda: street.logs(place.own('logs')), (door-2.8, front-.55), (1., 0.), (.5, .5)),
             ('Cask', lambda: street.cask(place.own('cask')), (door+1.45, front-.42), (1., .2), (.33, .33)),
             ('Basket', lambda: street.basket(place.own('basket')), (door-1.35, front-.36), (.4, 1.), (.25, .25))]
    for i, (name, make, (u, v), way, half) in enumerate(spots):
        if (seed+i) % 4 == 3 or abs(u) > .5*long+1.:
            continue
        q, way = there(u, v), way[0]*d+way[1]*side
        place.put(name, make, q, way)
        place.solid.append(city_ground.rectangle(q, way, half))
    if long > 15.:
        workshop(place, there(-.5*long-3.6, -.6), d)
    # a plot with kale behind a dead hedge, where the ground lies easy
    if k in (0, 2, 4, 5):
        q = there(.5*long+5.4, front-1.2)
        for row in range(4):
            place.put(f'Kale {row % 2}', lambda row=row: garden.bed(place.own('kale', row % 2), 'kale', 5.4), q+(row*1.25-1.9)*side, d)
        plot(place, rng, q, d, side, 4.1, 3.6)


def shed(rng, long, deep, front, back, walls=(True, True, True), heather=True):
    """A shed of posts and wattle: x along it, its open side at -y. walls says which
    of left end, back and right end are shut."""
    m = kit.Mesh()
    grey = OAK*.62
    n = max(2, int(round(long/2.3))+1)
    xs = np.linspace(-.5*long+.1, .5*long-.1, n)
    for x in xs:
        for y, h in ((-.5*deep+.1, front), (.5*deep-.1, back)):
            kit.beams(m, [[x+rng.normal(0., .02), y, -.35]], [[x, y, h]], .17, .17, kit.paint(grey, rng, 1, .14, .01), rng, cuts=8, hewn=.012, checks=2.5, edge=.022)
        kit.beams(m, [[x, -.5*deep-.30, front-.02]], [[x, .5*deep+.05, back+.0]], .13, .15, kit.paint(grey, rng, 1, .14, .01), rng, cuts=6, hewn=.010)
    for y, h in ((-.5*deep+.1, front), (.5*deep-.1, back), (0., .5*(front+back))):
        for a, b in zip(xs[:-1], xs[1:]):
            kit.beams(m, [[a-.12, y, h+.13]], [[b+.12, y, h+.13]], .13, .14, kit.paint(grey, rng, 1, .14, .01), rng, cuts=6, hewn=.010)
    for on, at, way, size in ((walls[0], (-.5*long+.1, 0.), (0., 1.), deep-.2), (walls[2], (.5*long-.1, 0.), (0., 1.), deep-.2), (walls[1], (0., .5*deep-.1), (1., 0.), long-.2)):
        if on:
            m.join(indoors.wattle(rng, size, front-.25).placed((*at, 0.), way))
    lift = .24
    a, b = np.array([-.5*long-.3, -.5*deep-.35, front+lift-.10]), np.array([.5*long+.3, -.5*deep-.35, front+lift-.10])
    c, e = np.array([.5*long+.3, .5*deep+.1, back+lift]), np.array([-.5*long-.3, .5*deep+.1, back+lift])
    if heather:
        croft.lean(m, (a, b, c, e), rng)
    else:
        castle.Castle.slabs(None, m, (a, b, c, e), rng)
    return m


def stand(place, name, mesh, at, along, long, deep, walls=(True, True, True)):
    """Put a shed in its place, level on the lowest ground under it."""
    along = np.asarray(along, float)/np.hypot(*along)
    side = np.array([-along[1], along[0]])
    at = np.asarray(at, float)
    corner = np.array([at+u*.5*long*along+v*.5*deep*side for u in (-1., 0., 1.) for v in (-1., 0., 1.)])
    z = float(np.median(place.land.height(*corner.T)))
    place.part(name, mesh.placed((*at, z), along))
    there = lambda u, v: at+u*along+v*side
    for on, q, way, half in ((walls[0], (-.5*long+.1, 0.), side, .5*deep), (walls[2], (.5*long-.1, 0.), side, .5*deep), (walls[1], (0., .5*deep-.1), along, .5*long)):
        if on:
            place.solid.append(city_ground.rectangle(there(*q), way, (half, .12)))
    n = max(2, int(round(long/2.3))+1)
    for x in np.linspace(-.5*long+.1, .5*long-.1, n):
        place.solid.append(city_ground.rectangle(there(x, -.5*deep+.1), along, (.12, .12)))
    return there, z, along, side


def workshop(place, at, d):
    """The open shed beside the long house, where iron was worked."""
    rng = place.lone('workshop')
    there, z, along, side = stand(place, 'Workshop', shed(rng, 5.2, 4.0, 2.0, 2.3), at, d, 5.2, 4.0)
    for name, make, q, way, half in (('Logs', street.logs, (-1.6, 1.2), along, (.5, .5)), ('Trough', street.trough, (1.4, 1.3), along, (.95, .34)), ('Cask', street.cask, (.2, 1.35), along, (.33, .33))):
        place.put(name, lambda make=make, name=name: make(place.own(name)), there(*q), way)
        place.solid.append(city_ground.rectangle(there(*q), way, half))


def smithy(place):
    """The smithy in the upper court, against the wall over the landing."""
    rng = place.lone('smithy')
    walls = True, False, True
    there, z, along, side = stand(place, 'Smithy', shed(rng, 5.0, 3.7, 2.35, 3.0, walls, False), (2.9, -40.6), (.311, -.950), 5.0, 3.7, walls)
    d = indoors.Dwelling('smithy', rng, (*there(0., 0.), z), along)
    r = Room(d, 'smithy', 0., 'Smithy')
    m = r.mesh
    # the forge: a block of rubble with a bed of coals, a hood of stone, and the bellows
    for k in range(3):
        rubble.heads(m, (-1.55, 1.05), (-.25, 1.05), 1.0, .02+.235*k, rng, thick=(.21, .23), size=(.32, .55))
    rubble.heads(m, (-1.5, 1.62), (-.3, 1.62), .30, .74, rng, thick=(.5, .55), size=(.4, .6))
    d.fires.append([-.9, 1.0, .80, .24])
    k = 150
    a, q = rng.uniform(0., 6.28, k), np.sqrt(rng.uniform(0., 1., k))
    street.lumps(m, np.stack([-.9+.36*q*np.cos(a), 1.0+.28*q*np.sin(a), .75+.05*(1.-q)], 1), rng.uniform(.014, .034, k), np.array([.022, .020, .020])*np.exp(rng.normal(0., .3, (k, 1))), rng, .7, 'plain')
    r.small(wares.bellows, (-1.95, 1.0), 0., .74)
    r.put(doorsteps.anvil(rng), (.35, .05), half=(.25, .25))
    r.put(made.tub(rng, .46, .28, .32, water=[.05, .046, .042]), (1.35, .9), half=(.3, .3))
    r.put(made.billets(rng, .55, 1.0, .55), (1.75, -.3), (-1., 0.), half=(.5, .3))
    r.small(wares.tongs, (.0, 1.0), .5, .74)
    for s in range(4):
        m.join(made.leaning(spear(rng, 1.2+.2*s), [2.28, .3+.16*s, 0.], [2.38, .3+.16*s, 1.1]))
    d.shut.append(((-1.65, .5), (-.15, 1.75)))
    r.done()
    d.done(place, 'Smithy goods')
    place.smokes.append([*there(-.9, 1.4), z+3.3, .7])


def stable(place):
    """The stable against the south wall: a rack, a manger, and litter."""
    rng = place.lone('stable')
    walls = True, False, True
    there, z, along, side = stand(place, 'Stable', shed(rng, 9.6, 3.9, 2.2, 3.1, walls), (-14.0, -69.7), (-.994, .108), 9.6, 3.9, walls)
    d = indoors.Dwelling('stable', rng, (*there(0., 0.), z), along)
    r = Room(d, 'stable', 0., 'Stable')
    m = r.mesh
    # a rack of rungs along the back, full of hay, and the manger under it
    for x0, x1 in ((-4.5, -1.6), (-1.4, 1.6), (1.8, 4.5)):
        for y, h in ((1.72, 1.20), (1.30, 1.72)):
            kit.beams(m, [[x0, y, h]], [[x1, y, h]], .07, .07, OAK*.6, rng, cuts=4, hewn=.005)
        x = np.arange(x0+.1, x1, .17)
        kit.rods(m, np.stack([x, 0.*x+1.72, 0.*x+1.2], 1), np.stack([x, 0.*x+1.30, 0.*x+1.72], 1), .013, OAK*.7, 'timber', 6, .85)
        k = int(420*(x1-x0))
        p = np.stack([rng.uniform(x0, x1, k), rng.uniform(1.42, 1.78, k), rng.uniform(1.25, 1.72, k)], 1)
        way = unit(np.stack([rng.normal(0., .7, k), rng.normal(-.2, .5, k), rng.normal(-.1, .6, k)], 1))
        kit.rods(m, p, p+way*rng.uniform(.10, .26, (k, 1)), .0022, np.array([.27, .235, .115])*np.exp(rng.normal(0., .2, (k, 1))), 'straw', 3, .9)
        for a, b, w in (((x0, 1.05, .52), (x1, 1.05, .52), .34), ((x0, 1.6, .52), (x1, 1.6, .52), .30)):
            made.board(m, a, b, w, .035, made.WOODS['grey'], rng, up=np.array([0., -1. if a[1] < 1.3 else 1., .25]))
        made.board(m, (x0, 1.33, .38), (x1, 1.33, .38), .55, .03, made.WOODS['grey'], rng)
    d.shut.append(((-4.6, .85), (4.6, 1.9)))
    k = 9000
    p = np.stack([rng.uniform(-4.6, 4.6, k), rng.uniform(-2.2, 1.7, k)], 1)
    p = p[rng.random(k) < smooth((p[:, 1]+2.4)/1.4)]
    wares.rushes(m, p, rng, d.level, long=(.12, .38), fresh=0.)
    for x in (-1.5, 1.7):
        made.leg(m, [x, .9, 0.], [x, .9, 1.35], .05, made.WOODS['grey'], rng)
        made.leg(m, [x, -1.4, 0.], [x, -1.4, 1.2], .05, made.WOODS['grey'], rng)
        made.leg(m, [x, .95, 1.05], [x, -1.45, .92], .038, made.WOODS['ash'], rng)
    m.join(made.leaning(tackle.rake(rng), [4.2, -1.2, 0.], [4.45, -.9, 1.5]))
    r.done()
    d.done(place, 'Stable goods')


def plot(place, rng, at, d, side, half, deep):
    """Hurdles round a garden, with a gap to go in."""
    for along, across, long, off in ((d, side, half, deep), (side, d, deep, half)):
        n = int(round(2.*long/1.8))
        for s in (-1., 1.):
            for i in range(n):
                if s < 0. and along is d and i == 1:
                    continue
                q = at+s*off*across+along*(2*i+1-n)*long/n
                k = int(rng.integers(2))
                place.put(f'Hurdle {k}', lambda k=k: street.hurdle(place.own('hurdle', k)), q, along, 2.*long/n/1.85)
                place.solid.append(city_ground.rectangle(q, along, (long/n, .09)))


def boats(place):
    for k, (at, way, long, wide, afloat) in enumerate(BOATS):
        rng = place.lone('boat', k)
        mesh = quay.boat(rng, long, wide, .30*wide+.16, 5 if long < 8. else 7)
        way = np.asarray(way)/np.hypot(*way)
        if afloat:
            place.part(f'Boat {k+1}', mesh.placed((*at, 0.), way))
        else:
            # drawn up on the shingle, on its keel and one bilge
            stem, stern = (float(place.land.height(*(np.asarray(at)+s*.36*long*way))) for s in (1., -1.))
            v, f = mesh.arrays()
            v = v.copy()
            rise, heel = np.arctan2(stem-stern, .72*long), rng.choice([-1., 1.])*.20
            for k0 in (0, 3):
                x, y, z = v[:, k0].copy(), v[:, k0+1].copy(), v[:, k0+2].copy()
                y, z = y*np.cos(heel)-z*np.sin(heel), y*np.sin(heel)+z*np.cos(heel)
                x, z = x*np.cos(rise)-z*np.sin(rise), x*np.sin(rise)+z*np.cos(rise)
                v[:, k0], v[:, k0+1], v[:, k0+2] = x, y, z
            mesh.parts, mesh.faces = [v], [f]
            deep = .34*(.30*wide+.16)+.02
            place.part(f'Boat {k+1}', mesh.placed((*at, .5*(stem+stern)+deep), way))
        place.solid.append(city_ground.rectangle(at, way, (.5*long, .5*wide)))


def courts(place):
    """Casks, wood, a cart, hurdles and heaps in the lee of the walls."""
    rng = place.own('courts')
    rows = [('Logs', street.logs, (10.6, -21.6), (1., .05), (.5, .5)), ('Logs', street.logs, (11.7, -21.5), (1., .05), (.5, .5)), ('Cask', street.cask, (26.5, -10.6), (1., 0.), (.33, .33)),
            ('Cask', street.cask, (27.3, -10.7), (.5, 1.), (.33, .33)), ('Cask', street.cask, (31.2, -9.4), (.5, 1.), (.33, .33)), ('Basket', street.basket, (25.6, -10.7), (1., .3), (.25, .25)),
            ('Trough', street.trough, (-12.4, -14.8), (.6, .8), (.95, .34)), ('Cart', street.cart, (-7.4, -18.6), (.62, .78), (1.9, .85)), ('Logs', street.logs, (3.2, -52.6), (.67, .74), (.5, .5)),
            ('Logs', street.logs, (4.0, -51.8), (.67, .74), (.5, .5)), ('Cask', street.cask, (6.6, -54.0), (.67, .74), (.33, .33))]
    for name, make, at, way, half in rows:
        place.put(name, lambda: make(place.own(name)), np.asarray(at, float), way)
        place.solid.append(city_ground.rectangle(at, way, half))
    for k in range(5):
        at = np.array([-16.8+1.1*k, -40.+1.52*k])+rng.normal(0., .04, 2)
        place.put(f'Hurdle {k % 2}', lambda k=k: street.hurdle(place.own('hurdle', k % 2)), at, (.58, .81))
        place.solid.append(city_ground.rectangle(at, (.58, .81), (.92, .09)))


def paths(place):
    """Cobbles where carts and hooves would otherwise sink: through the gate, to the
    hall and the kitchen, and down to the water gate."""
    for line, half, share in (([(-3., 2.2), (3.5, -2.6), (9., -6.), (18., -8.6), (27., -4.5), (31.6, 2.)], 1.35, .85), ([(18., -8.6), (20.4, -11.2)], 1.1, .8),
                              ([(9., -6.), (4., -13.), (1., -20.), (2.4, -25.6)], .95, .55), ([(31.6, 2.), (33.4, 12.), (34.4, 24.)], .9, .5),
                              ([(1., -36.), (.6, -42.)], 1.2, .7), ([(-10., -66.6), (-18.4, -66.0)], .9, .6)):
        stones.pave(place, line, half, share)
