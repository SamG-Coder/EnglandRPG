"""The houses of Stamford Bridge.

62 people paid the tax of 1377 here and in the next hamlet, and in 1368 the
common oven stood on the west side of the street. How the houses looked is not
known. They follow those that were dug at Wharram Percy, half a day away: crucks
on stones, daub, straw. One of two storeys by the green stands for a man who had
a name in the rolls. In one ale is sold."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent/'city'))
import cottage  # noqa: E402
import furniture as made  # noqa: E402
import inn  # noqa: E402
import kit  # noqa: E402
import market  # noqa: E402
import rooms  # noqa: E402
import stone  # noqa: E402
import street  # noqa: E402
import tackle  # noqa: E402
import village_rooms  # noqa: E402
import wares  # noqa: E402
from floor import FINER  # noqa: E402
from furniture import board, leaning, stain  # noqa: E402
from kit import UP, Mesh  # noqa: E402
from weather import noise, smooth  # noqa: E402

X, Y = np.array([1., 0., 0.]), np.array([0., 1., 0.])


def plan(name, long, deep, seed, holes, frames, **more):
    """A house about its middle, its front at negative y."""
    return cottage.Building(name, (-.5*long, -.5*deep, .5*long, .5*deep), 0., (-.5*long+.34, *frames, .5*long-.34), holes, seed, **more)


# Their shutters are closed, for nobody can go in and they have no inside.
# No two have the same length, height, slope, clay, straw or age.
CLOSED = {
    'Smith': plan('Smith', 11., 7., 4101, {
        'S': [('shut', -1.75, -.70, 0., 1.96), ('shut', 2.3, 3.1, 1.02, 1.74), ('shut', -4.3, -3.7, 1.10, 1.70)],
        'N': [('shut', -3.1, -2.4, 1.06, 1.70)], 'E': [('shut', -.5, .1, 1.15, 1.70)]}, (-1.95, 1.8),
        spring=2.36, pitch=1.06, drip=.40, wash=(.470, .385, .275), straw=(.290, .200, .112), vent=-.4, ageing=.62, liggers=1,
        patch=('S', .7, 1.3, .9, .7)),
    'Ferryman': plan('Ferryman', 10., 6.4, 4102, {
        'S': [('shut', .55, 1.55, 0., 1.88), ('shut', -2.9, -2.2, 1.0, 1.66)], 'W': [('shut', -.3, .35, 1.05, 1.60)],
        'N': [('shut', 2.2, 2.8, 1.05, 1.62)]}, (-1.5, 1.95),
        spring=2.24, pitch=1.13, drip=.35, wash=(.395, .300, .205), straw=(.245, .172, .102), vent=2.4, ageing=.82, liggers=2),
    'Reeve': plan('Reeve', 11.4, 6.6, 4103, {
        'S': [('shut', -.9, .2, 0., 2.0), ('shut', 2.4, 3.15, 1.05, 1.80), ('shut', -3.9, -3.2, 1.05, 1.76)],
        'E': [('shut', -.35, .35, 1.1, 1.72)], 'N': [('shut', 1.2, 2.2, 0., 1.9)]}, (-2.1, 2.05),
        spring=2.48, pitch=1.00, drip=.38, wash=(.560, .500, .400), straw=(.340, .236, .130), vent=.9, ageing=.18, liggers=1),
    'Widow': plan('Widow', 9., 6., 4104, {
        'S': [('shut', 1.2, 2.15, 0., 1.84), ('shut', -2.3, -1.7, 1.0, 1.58)], 'E': [('shut', -.3, .2, 1.05, 1.55)]}, (-.1, ),
        spring=2.14, pitch=1.18, drip=.33, wash=(.420, .335, .240), straw=(.225, .165, .105), vent=-1.6, ageing=.95, liggers=2, patch=('S', 3.2, 1.5, .8, .6)),
}
LONG, DEEP = 12., 6.6
ALE_DOOR = -2.35, -1.25
ALE = plan('Ale house', LONG, DEEP, 4110, {
    'S': [('door', *ALE_DOOR, 0., 2.0), ('open', 1.55, 2.45, 1.02, 1.78), ('half', 3.75, 4.45, 1.02, 1.72), ('open', -4.75, -4.05, 1.06, 1.70)],
    'N': [('half', -.6, .1, 1.10, 1.74)], 'E': [('open', -.5, .3, 1.12, 1.74)]}, (-2.75, 1.05),
    spring=2.46, pitch=1.04, drip=.37, wash=(.520, .440, .330), straw=(.305, .215, .120), vent=-.25, ageing=.40, liggers=1)
WALL = .20                       # half the thickness of the daub, about
FIRE = np.array([-.15, .55])


def closed(name, coarse=7.):
    return cottage.cottage(CLOSED[name], coarse)


def ale_shell():
    """The ale house with its inside, black under the roof from the fire."""
    mesh, boxes = cottage.cottage(ALE, 5., True)
    v, f = mesh.arrays()
    p = v[:, :3]
    within = (abs(p[:, 0]) < .5*LONG-.10) & (abs(p[:, 1]) < .5*DEEP-.08) & (p[:, 2] < ALE.spring+ALE.pitch*(.5*DEEP-abs(p[:, 1]))+.16)
    q = p[within]
    dark = smooth((q[:, 2]+.9*(noise(q, .9, 64)-.5)-1.35)/2.1)
    v[within, 6:9] *= (1.-dark[:, None]*[.70, .74, .78]).astype('f4')
    out = Mesh()
    out.parts, out.faces, out.count = [v], [f], len(v)
    return out, boxes


WAYS = [([(-1.8, -3.0), (-1.75, -1.2), (-2.9, .2), (-3.6, 1.2)], 1.), ([(-1.75, -1.2), (0., -1.2), (2.2, -.6), (3.3, .4)], .9),
        ([(2.2, -.6), (3.4, -1.0), (4.8, -.7)], .6), ([(-2.9, .2), (-1.5, 1.7), (.6, 2.0), (3.2, 1.9)], .6)]


def level(x, y):
    """The floor, hollow where people go."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    q = np.stack([x, y, 0.*x], -1).reshape(-1, 3)
    slow, mid = (noise(q+3.1, size, seed).reshape(x.shape) for size, seed in ((1.6, 61), (.5, 62)))
    trod = rooms.worn(q[:, :2], WAYS).reshape(x.shape)
    return (.016*(slow-.5)+.010*(mid-.5))*(1.-.4*trod)-.006*trod


def floor(m):
    """Beaten earth, grey with ash about the fire and wet by the tubs."""
    x, y = np.meshgrid(np.linspace(-.5*LONG+.08, .5*LONG-.08, 110), np.linspace(-.5*DEEP+.02, .5*DEEP-.08, 60), indexing='ij')
    p = np.stack([x, y, level(x, y)], -1)
    flat = p.reshape(-1, 3)*[1., 1., 0.]
    mid, fine = (noise(flat+3.1, size, seed).reshape(x.shape) for size, seed in ((.5, 62), (.17, 63)))
    trod = rooms.worn(flat[:, :2], WAYS).reshape(x.shape)
    fire = np.hypot(x-FIRE[0], y-FIRE[1])
    tone = np.array([.158, .122, .086])*(.72+.55*mid+.25*(fine-.5))[..., None]
    tone = tone*(1.-.30*trod*(.6+.8*fine))[..., None]
    ash = .80*np.exp(-(fire/(.95+.35*(mid-.5)))**2)+.16*trod*np.exp(-fire/2.2)
    tone = tone+(np.array([.125, .115, .105])-tone)*ash[..., None]
    wet = smooth(1.5-np.hypot((x+4.7)/.9, (y-.9)/1.3)-1.2*(fine-.5))
    tone = tone*(1.-.42*wet)[..., None]
    n = kit.unit(np.cross(np.gradient(p, axis=0), np.gradient(p, axis=1)))
    i, j = np.meshgrid(np.arange(x.shape[0]-1), np.arange(x.shape[1]-1), indexing='ij')
    a, k = (i*x.shape[1]+j).ravel(), x.shape[1]
    m.add(p, n, FINER*p[..., :2], tone, 'loam', np.concatenate([np.stack([a, a+k, a+k+1], 1), np.stack([a, a+k+1, a+1], 1)]),
          np.clip(.95-.20*trod-.35*wet, .45, .95))


class Shim:
    """What inn.Inn.kerb asks of a house."""

    def __init__(self, rng):
        self.mesh, self.rng = Mesh(), rng


def ale_house(h):
    """What stands in it. She brews every ten days in the tubs at the west end,
    sells by the wooden quart, and sleeps behind the screen at the other end."""
    h.level = level
    r = rooms.Room(h, 'ale', 0., 'Ale house')
    rng, m = h.rng, r.mesh
    west, east, north, south = -.5*LONG+WALL, .5*LONG-WALL, .5*DEEP-WALL, -.5*DEEP+WALL
    floor(h.mesh)
    ring = Shim(rng)
    inn.Inn.kerb(ring, FIRE)
    h.mesh.join(ring.mesh.placed([0., 0., -inn.FLOOR], (1., 0.)))
    h.shut.append((FIRE-[.74, .64], FIRE+[.74, .64]))

    # where she brews: the mash in a tub, the wort in another, barm in a crock
    r.put(made.tub(rng, .62, .40, .47, 3, water=[.115, .075, .036]), (-5.05, 2.35), half=(.46, .46))
    r.put(made.tub(rng, .50, .33, .39, 2, water=[.055, .035, .017]), (-4.08, 2.55), half=(.38, .38))
    m.join(leaning(tackle.rake(rng, 1.30), [-4.98, 2.20, .30], [-5.62, 2.72, 1.42]))
    r.put(made.stand(rng, .44, .40), (-5.45, 1.50), half=(.20, .20))
    street.pot(m, np.array([-5.45, 1.50, .441]), .105, rng, 'jar', 'grey')
    r.small(wares.dish, (-5.43, 1.51), 0., .60, r=.10, tone=[.32, .24, .15], kind='timber')
    street.sack(m, np.array([-5.40, .85, 0.]), rng, .31)
    street.sack(m, np.array([-5.46, .28, 0.]), rng, .27)
    h.shut.append((np.array([west, .02]), np.array([-5.06, 1.20])))
    # two casks on a stand under the window, one of them running
    for x, long, size in ((-4.78, .72, .265), (-3.98, .66, .245)):
        at = np.array([x, -2.52, .17+size])
        market.lying(m, at, rng, long, size, Y)
        o = at+[0., .5*long-.02, -.62*size]
        kit.rods(m, [o], [o+Y*.10-UP*.012], .013, made.WOODS['ash'], 'timber', 9)
        kit.rods(m, [o+[0., .072, -.01]], [o+[0., .072, .052]], .0075, made.WOODS['ash'], 'timber', 8, tip=1.3)
        r.small(wares.basin, (x, at[1]+.5*long+.10), 0., .002, wide=.13, tone=np.array([.24, .15, .09]))
        stain(m, [x+.03, at[1]+.5*long+.17, .008], .18, [.050, .036, .024], rng, .42)
    for y in (-2.80, -2.26):
        board(m, [-5.22, y, .13], [-3.58, y, .13], .10, .10, made.WOODS['old oak'], rng, worn=.2)
        for x in (-5.05, -3.75):
            board(m, [x, y, 0.], [x, y, .10], .09, .09, made.WOODS['old oak'], rng, up=X)
    h.shut.append((np.array([-5.30, south]), np.array([-3.52, -2.02])))
    # her measures of ash wood, all different, and the tallies of who owes
    r.put(made.shelf(rng, 1.7, .24, 'elm'), (west, -.95), (1., 0.), 1.42)
    for k, y in enumerate(np.array([-1.66, -1.46, -1.25, -1.02, -.80, -.55, -.30])+rng.normal(0., .015, 7)):
        at = np.array([west+.125, y, 1.4205])
        if k in (0, 4):
            street.pot(m, at, (.082, .070)[k > 0], rng, 'jug', ('green', 'buff')[k > 0])
        elif k == 2:
            for i in range(3):
                market.bowl(m, at+UP*i*.020, rng, .084-.004*i)
        else:
            r.small(wares.cup, at, 0., 1.4205, high=(.15, .125, .10, .085)[k % 4], r=.045-.003*(k % 3))
    r.small(wares.tallies, (west+.02, -2.05), .5*np.pi, 1.50)
    r.put(wares.sconce(rng), (west, .42), (1., 0.), 1.60)

    # the fire with a pan of water, wood beside it
    f = FIRE
    r.small(wares.trivet, f+[.32, -.20], .3, .055)
    r.small(wares.skillet, f+[.32, -.20], -.6, .175)
    r.small(wares.tongs, f+[-.60, -.90], .2)
    r.put(made.stool(rng, .40, 'round'), f+[.35, 1.36], (0., -1.))
    r.place('stool-1', f+[.35, 1.36], (0., -1.), .40, edge=.135)
    r.put(made.stool(rng, .38, 'square'), f+[-.98, .95], (.8, -.6))
    r.place('stool-2', f+[-.98, .95], (.8, -.6), .38, edge=.13)
    r.put(made.billets(rng, .46, 1.1, .55), (-1.55, north-.26), (0., -1.), half=(.56, .25))
    r.put(tackle.block(rng, .40, .18), (-2.55, north-.42), half=(.19, .19))
    # somebody's settle by the fire, with a cushion
    r.bench('settle', made.settle(rng, 1.5), f+[1.72, -.05], (-1., 0.), .43, (-.36, .36), deep=.40, half=(.78, .18))
    r.put(wares.cushion(rng, .38, wares.DYES[1]), f+[1.70, .32], (-1., 0.), .432)

    # one long table at which strangers sit together, in the light of the window
    t = np.array([2.95, -1.72])
    r.put(made.table(rng, 2.3, .72, .75, 'trestle', 'scrubbed'), t, half=(1.02, .18))
    rooms.meal(r, t, 2.0, .7505, [(-.65, 1.), (.55, 1.), (.10, -1.)])
    stain(m, [t[0]+.92, t[1]+.10, .7506], .09, [.075, .042, .018], rng, .16)
    r.bench('table', made.form(rng, 2.0, legs='boarded', top='old oak'), t+[0., -.92], (0., 1.), .432, (-.5, .5), half=(.95, .13))
    r.bench('table-front', made.form(rng, 2.05, top='ash'), t+[-.05, .92], (0., -1.), .43, (-.55, .45), half=(.96, .13))
    # and a stool with a board for a game by the other window
    r.put(made.stand(rng, .60, .50, 'elm'), (5.08, -1.35), half=(.24, .24))
    wares.merels(m, [5.08, -1.35, .6015], .105, rng, .15)
    r.small(wares.cup, (5.24, -1.20), 0., .601, kind='clay')
    r.put(made.stool(rng, .41, 'log', 'elm'), (5.10, -.62), (0., -1.))
    r.place('stool-3', (5.10, -.62), (0., -1.), .408, edge=.115)

    # her own corner: a bed behind a screen of boards, a chest, her loom weights gone
    r.put(made.screen(rng, 1.9, 1.86), (3.42, .92), (0., -1.), half=(.95, .05))
    r.bed('bed', (4.72, north-.62), (0., -1.), wide=.98, head=.50, foot=.38, cover=wares.DYES[3], state='slept')
    r.put(made.chest(rng, .96, .42, .46, 'clamped'), (2.62, north-.30), (0., -1.), half=(.49, .22))
    r.small(wares.pricket, (2.36, north-.28), 0., .462, high=.14, light=.03)
    rooms.hang_up(r, made.pegs(rng, .96, 4), (1.55, north), (0., -1.), 1.56, (wares.cloak(rng, 1.02, .38, wares.DYES[0]), None, wares.scrip(rng), None))
    r.put(tackle.cross(rng), (.72, north), (0., -1.), 1.62)

    # food hangs in the smoke under the ties
    tie = 2.20
    for x, y, make, how in ((-2.75, .9, wares.flitch, dict(long=.56, wide=.26)), (-2.75, .5, wares.onions, dict(many=15)), (-2.75, 1.35, wares.herbs, {}),
                            (1.05, 1.9, wares.flitch, {}), (1.05, 2.3, wares.herbs, dict(tone=(.17, .14, .07))), (1.05, -1.9, wares.stockfish, {})):
        r.small(make, (x, y), .5*np.pi+rng.normal(0., .3), tie, **how)
    r.lamp((1.05, -.95, 1.96), (0., 1.), tie+.04, lit=False)
    m.join(leaning(made.broom(rng), [ALE_DOOR[1]+.42, south+.22, 0.], [ALE_DOOR[1]+.52, south+.02, 1.32]))
    r.small(tackle.pail, (-2.88, south+.30), .4)
    h.shut.append((np.array([-3.06, south]), np.array([-2.70, south+.48])))

    def much(p):
        wall = np.minimum(np.minimum(p[:, 0]-west, east-p[:, 0]), np.minimum(p[:, 1]-south, north-p[:, 1]))
        far = np.hypot(*(p-FIRE).T)
        return (.12+.60*np.exp(-wall/.32))*smooth((far-.95)/.5)*smooth((p[:, 0]+4.0)/1.2)
    village_rooms.strewn(r, (west+.05, south+.05), (east-.05, north-.05), 1700, much, .08, 800)
    r.done()
    # the bush on its pole says that there is ale. It hangs over the door
    pole = Shim(rng)
    inn.Inn.stake(pole)
    h.mesh.join(pole.mesh.placed([ALE_DOOR[0]-inn.ENTRY[0]-.28, -.5*DEEP-.02, -.58], (1., 0.)))


def ale_rooms():
    """What the eye gets used to within, and where its light comes from."""
    hole = lambda a, b, lo, hi, y=-.5*DEEP: [.5*(a+b), y, .5*(lo+hi), .5*(b-a)-.04, 0., .5*(hi-lo)]
    return dict(center=[0., 0., 1.6], half=[.5*LONG-WALL, .5*DEEP-WALL, 2.2], stops=3.9,
                openings=[hole(*ALE_DOOR, 0., 1.98), hole(1.55, 2.45, 1.02, 1.78), hole(3.75, 4.45, 1.02, 1.72), hole(-4.75, -4.05, 1.06, 1.70),
                          hole(-.6, .1, 1.10, 1.74, .5*DEEP), [.5*LONG, -.1, 1.43, 0., .36, .31]])


def oven(rng):
    """The common oven: a dome of clay on a square of stone under a small roof on
    four posts, the peel, the ash rake and the wood for tomorrow. Its mouth looks
    along negative y."""
    m = Mesh()
    tone = np.array([.34, .30, .24])
    for o, d, n, long in (((-1.15, -1.0), X, -Y, 2.3), ((1.15, -1.0), Y, X, 2.1), ((1.15, 1.1), -X, Y, 2.3), ((-1.15, 1.1), -Y, -X, 2.1)):
        stone.wall(m, (*o, 0.), d, n, long, .78, rng, start=-.35, tone=tone, course=(.10, .30), block=(.16, .62), spread=.22, joint=(.008, .018))
    kit.flat(m, [[-1.16, -1.01, .775], [1.16, -1.01, .775], [1.16, 1.11, .775], [-1.16, 1.11, .775]], tone*.8, 'lime_mortar')
    # the dome, with the mouth cut in front and black round it
    a, b = np.meshgrid(np.linspace(0., 2.*np.pi, 57), np.linspace(0., .5*np.pi, 17), indexing='ij')
    way = np.stack([np.cos(b)*np.cos(a), np.cos(b)*np.sin(a), np.sin(b)], -1)
    q = way.reshape(-1, 3)
    size = np.array([1.02, 1.0, .82])*(1.+.07*(noise(q*1.0+7., .8)-.5)+.03*(noise(q+7., .2)-.5))[:, None]
    p = q*size+[0., .08, .77]
    mouth = np.maximum(abs(p[:, 0])/.30, (p[:, 2]-.77)/.42)
    front = p[:, 1] < -.55
    soot = np.exp(-np.maximum(mouth-1., 0.)*2.2)*front+.35*np.exp(-np.maximum(1.5-p[:, 2], 0.)*4.)*front
    crack = smooth((noise(q+3., .13)-.62)/.05)*.35
    colour = np.array([.40, .30, .20])*np.exp(.35*(noise(q+1., .4)-.5))[:, None]*(1.-.85*np.clip(soot, 0., 1.))[:, None]*(1.-crack)[:, None]
    n1, n2 = a.shape
    i, j = (v.ravel() for v in np.meshgrid(np.arange(n1-1), np.arange(n2-1), indexing='ij'))
    w = i*n2+j
    f = np.concatenate([np.stack([w, w+n2, w+n2+1], 1), np.stack([w, w+n2+1, w+1], 1)])
    f = f[~((mouth < 1.) & front)[f].all(1)]
    g = p.reshape(n1, n2, 3)
    m.add(p, kit.unit(np.cross(np.gradient(g, axis=0), np.gradient(g, axis=1))).reshape(-1, 3), np.stack([a.ravel(), b.ravel()], 1), colour, 'earth', f, .95)
    # the hole behind it, and the hearthstone with embers' ash
    k = 12
    t = np.linspace(0., np.pi, k)
    arch = np.stack([.29*np.cos(t), np.full(k, -.80), .78+.40*np.sin(t)], 1)
    back = arch*[1.6, 0., 1.05]+[0., .55, -.04]
    for q0, q1, r0, r1 in zip(arch[:-1], arch[1:], back[:-1], back[1:]):
        kit.flat(m, [q0, r0, r1, q1], [.035, .028, .023], 'earth', .97)
    kit.flat(m, back[::-1], [.012, .010, .009], 'earth', .97)
    kit.flat(m, [[-.45, -1.02, .782], [.45, -1.02, .782], [.46, .55, .782], [-.46, .55, .782]], [.17, .155, .14], 'limestone', .9)
    # its boards lean at the side until the bread comes out
    door = Mesh()
    kit.beams(door, [[-.10, 0., 0.], [.10, 0., 0.]], [[-.10, 0., .46], [.10, 0., .46]], .195, .04, made.WOODS['old oak'], rng, up=Y, cuts=2)
    kit.beams(door, [[-.18, -.035, .23]], [[.18, -.035, .23]], .05, .04, made.WOODS['old oak'], rng, cuts=1)
    m.join(door.placed([.62, -1.10, 0.], (1., .15)))
    # posts and a steep roof of boards, high enough that it does not burn
    posts = np.array([[-1.55, -1.65], [1.55, -1.65], [1.55, 1.5], [-1.55, 1.5]])
    kit.beams(m, np.c_[posts, np.full(4, -.4)], np.c_[posts, np.full(4, 2.15)], .15, .15, kit.paint(kit.OAK, rng, 4, .1, .01), rng, up=X, cuts=5, hewn=.007)
    for y in (-1.65, 1.5):
        kit.beams(m, [[-1.85, y, 2.20]], [[1.85, y, 2.20]], .14, .14, kit.OAK, rng, cuts=5, hewn=.006)
    mid = -.075
    kit.beams(m, [[-1.85, mid, 3.72]], [[1.85, mid, 3.72]], .12, .14, kit.OAK, rng, cuts=5, hewn=.006)
    x = np.linspace(-1.7, 1.7, 5)
    slope = (3.75-2.25)/(1.575)
    for s, y in ((-1., -1.65), (1., 1.5)):
        up = kit.unit(np.array([0., s*slope, 1.]))
        kit.beams(m, np.stack([x, np.full(5, y+s*.32), np.full(5, 2.27-.32*slope)], 1), np.stack([x, np.full(5, mid+s*.02), np.full(5, 3.80)], 1), .08, .09, kit.paint(kit.OAK, rng, 5, .1, .01),
                  rng, up=up, cuts=2)
        n = 12
        t = (np.arange(n)+.5)/n
        ys, zs = y+s*.36+(mid-y-s*.36)*t, 2.27-.36*slope+(3.83-2.27+.36*slope)*t
        for a_, b_ in ((-1.95, .2), (.2, 1.95)):
            kit.beams(m, np.stack([np.full(n, a_+.002), ys, zs+.07], 1), np.stack([np.full(n, b_-.002), ys, zs+.07+rng.normal(0., .005, n)], 1), .25, .024,
                      kit.paint([.215, .195, .165], rng, n, .16, .02), rng, up=kit.unit(up+[0., -.10*s, 0.]), cuts=3, hewn=.003)
    for s in (-1., 1.):
        kit.beams(m, [[-1.97, mid+s*.10, 3.90]], [[1.97, mid+s*.10, 3.90]], .24, .026, [.20, .18, .15], rng, up=kit.unit(np.array([0., s*.7, 1.])), cuts=3)
    # the peel, the rake, a mop in its bucket, and the wood
    peel = Mesh()
    made.leg(peel, [0., 0., 0.], [0., 0., 1.75], .016, made.WOODS['ash'], rng, swell=.03, tip=1.)
    kit.boxes(peel, [[0., 0., 1.97]], [.13, .009, .24], made.WOODS['ash'], rng, None, .006, 'timber', .8)
    m.join(leaning(peel, [-1.28, -1.42, 0.], [-1.55, -1.56, 1.65]))
    m.join(leaning(tackle.rake(rng, 1.7), [1.30, -1.40, 0.], [1.54, -1.52, 1.6]))
    m.join(tackle.pail(rng).placed([-.72, -1.32, 0.], (.6, .8)))
    m.join(made.billets(rng, .6, 1.9, .85).placed([1.42, .15, 0.], (0., 1.)))
    street.lumps(m, np.column_stack([rng.normal(0., .5, 140), rng.normal(-1.35, .22, 140), np.full(140, .004)]), rng.uniform(.005, .022, 140),
                 np.where(rng.random((140, 1)) < .6, [.03, .026, .024], [.22, .205, .185]), rng, .5, 'plain')
    return m
