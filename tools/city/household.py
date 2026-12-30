"""Who lives in the houses of York, and what they have on the ground floor.

A house that one can enter has the walls, stairs and hearth of its front, see
within.py, and those are the same in every copy of it. What stands there belongs to
the household. It is made of copies as well, of the pieces in PIECES and of the
goods of the shops, so that a furnished house costs hardly more than an empty one.

A household is drawn for each house by itself: people of the trade whose shop it
is, a brewster under her bush, people with money, poor ones, or somebody who only
stores his goods there. Whatever would leave less than WAY between the street, the
hearth, the stairs, the shop and the yard is left out. docs/history/rooms.md has
the inventories behind it."""
from copy import copy

import numpy as np
from scipy import ndimage

import furniture as made
import kit
import market
import rooms
import shops
import street
import tackle
import wares
import within
from furniture import X, Y, board, leg
from kit import UP, Mesh, unit
from within import FLOOR, INNER

# what leans against a wall has its zero there, not in its own middle
LEAN = 'broom',
TIMBER = INNER-.140              # so far behind the timbers of the outer walls lies their plaster
CELL = .10                       # of the map on which the ways through a house are looked at
DYES = wares.DYES


class Stand:
    """As much of a house as the makers in rooms.py ask for."""

    def __init__(self, rng):
        self.rng, self.mesh, self.shut, self.seats, self.lamps = rng, Mesh(), [], [], []

    @classmethod
    def room(cls, rng):
        return rooms.Room(cls(rng), 'home', 0., 'Home')


def laid(rng, k):
    """A small table as it was left: bread, something to drink, a light."""
    r = Stand.room(rng)
    long = (1.10, 1.30, 1.18, 1.42)[k]
    r.put(made.table(rng, long, rng.uniform(.56, .66), .74, ('trestle', 'frame', 'boarded', 'trestle')[k], ('scrubbed', 'elm', 'smoked', 'oak')[k] if k != 3 else 'scrubbed'), (0., 0.))
    top = .7405
    if k % 2 == 0:
        market.loaf(r.mesh, np.array([-.22*long, .05, top]), rng, .092, np.array([.215, .115, .048]))
        r.small(wares.knife, (-.05*long, -.08), .4, top)
    else:
        r.small(wares.dish, (-.20*long, .02), 0., top, r=.12, tone=[.30, .225, .14], kind='timber')
        r.small(wares.wedge, (-.20*long, .01), 1., top+.008)
    street.pot(r.mesh, np.array([.12*long, .10, top]), rng.uniform(.078, .092), rng, 'jug')
    for s in (.24, .33):
        r.small(wares.cup, (s*long, rng.uniform(-.15, .10)), 0., top, kind=str(rng.choice(['timber', 'clay'])))
    market.bowl(r.mesh, np.array([.02*long, -.16, top]), rng, .074)
    r.small(wares.spoon, (.02*long, -.16), rng.uniform(0., 6.), top+.022)
    r.small(wares.pricket, (.40*long, .12), 0., top, high=.15, light=.05)
    wares.crumbs(r.mesh, [-.10*long, -.04, top+.001], rng, .2)
    return r.mesh


def dressed(rng, k):
    """The long table of a house with money, under its cloth and eaten at."""
    r = Stand.room(rng)
    long = (1.95, 2.15)[k]
    r.put(made.table(rng, long, .72), (0., 0.))
    r.put(wares.tablecloth(rng, long*.94, .72), (0., 0.), lift=.762)
    rooms.meal(r, (0., 0.), long*.86, .7665, [(-.55, 1.), (.15, 1.), (-.20, -1.), (.58, -1.)][k:])
    return r.mesh


def bench(rng, k):
    """A plank on legs."""
    r = Stand.room(rng)
    r.put(made.form(rng, (1.15, 1.30)[k], legs=('staked', 'boarded')[k], top=('elm', 'ash')[k]), (0., 0.))
    return r.mesh


def long_bench(rng, k):
    """That of a rich house has a cloth over it."""
    r = Stand.room(rng)
    long = (1.70, 1.85)[k]
    r.put(made.form(rng, long, legs=('staked', 'boarded')[k], top=('oak', 'old oak')[k]), (0., 0.))
    r.put(wares.banker(rng, long*.86, .27, tone=DYES[(1, 3)[k]]), (0., 0.), lift=.432)
    return r.mesh


def settle(rng, k):
    return made.settle(rng, (1.35, 1.5)[k])


def cupboard(rng, k):
    """An aumbry with what is used every day on its top."""
    r = Stand.room(rng)
    long, high = (.95, 1.08)[k], (1.24, 1.32)[k]
    r.put(made.aumbry(rng, long, .38, high), (0., 0.))
    top = high+.0005
    street.pot(r.mesh, np.array([.26*long, .02, top]), .095, rng, 'jug', ('green', 'olive')[k])
    r.small(wares.dish, (-.24*long, 0.), 0., top, r=.14)
    r.small(wares.dish, (-.24*long, 0.), 1., top+.014, r=.13)
    r.small(wares.pricket, (.02, .02), 0., top, high=.22, light=.07)
    return r.mesh


def crockery(rng, k):
    """A shelf on the wall with jugs, bowls and cups, no two alike."""
    r = Stand.room(rng)
    long = (.95, 1.15, 1.30)[k]
    r.put(made.shelf(rng, long, .24), (0., 0.))
    x = -.5*long+.12
    while x < .5*long-.10:
        kind = rng.random()
        at = np.array([x, -.125, .0005])
        if kind < .42:
            size = rng.uniform(.058, .082)
            street.pot(r.mesh, at, size, rng, 'jug' if kind < .25 else None)
        elif kind < .7:
            size = .085
            for i in range(int(rng.integers(1, 4))):
                market.bowl(r.mesh, at+UP*i*.020, rng, .083-.004*i)
        else:
            size = .045
            r.small(wares.cup, at, 0., .0005, kind=str(rng.choice(['timber', 'clay'])), high=.095, r=.040)
        x += 2.*size+rng.uniform(.05, .11)
    return r.mesh


def hooks(rng, k):
    """Pegs with what one takes when one goes out."""
    r = Stand.room(rng)
    long = (.85, 1.05, .95, 1.15)[k]
    cloak = lambda dye, long_, hood=True: wares.cloak(rng, long_, .44, DYES[dye], hood)
    sets = ((cloak(0, 1.10), None, wares.scrip(rng)), (cloak(4, 1.05), None, cloak(2, .98, False), wares.scrip(rng)),
            (wares.scrip(rng), cloak(7, 1.15), None), (cloak(3, 1.12), cloak(1, 1.0, False), None, cloak(6, .92, False)))[k]
    rooms.hang_up(r, made.pegs(rng, long, len(sets), ('oak', 'ash', 'old oak', 'oak')[k]), (0., 0.), (0., -1.), 0., sets)
    return r.mesh


def bed(rng, k):
    """A box of planks with straw, linen and a blanket."""
    how = (dict(wide=.94, head=.60, foot=.40, cover=DYES[5], tone='elm'), dict(wide=1.0, head=.64, foot=.42, cover=DYES[7], tone='ash', state='slept'),
           dict(wide=1.02, head=.62, foot=.42, cover=DYES[0], tone='oak'), dict(wide=1.30, head=.72, foot=.46, cover=DYES[1], tone='old oak'))[k]
    mesh = made.bed(rng, **how)
    v, _ = mesh.arrays()
    v[:, 0] += .06
    v[:, 1] += .5-.5*how['wide']
    return mesh


def wide_bed(rng, k):
    return bed(rng, 3)


def pallet(rng, k):
    return tackle.straw_bed(rng, 1.72, (.78, .86)[k], DYES[(5, 4)[k]], ('slept', 'made')[k])


def cradle(rng, k):
    """A box for a child on two rockers, with a blanket."""
    mesh = Mesh()
    tone = made.wood(('ash', 'old oak')[k], rng)
    long, wide = .82, .40
    for s in (-1., 1.):
        board(mesh, [-.5*long, s*.5*wide, .27], [.5*long, s*.5*wide, .27], .26, .020, tone*rng.uniform(.92, 1.06), rng, up=Y*s, worn=.6, soft=.009)
        x = s*.5*long
        high = .40 if s < 0. else .27
        board(mesh, [x, 0., .15], [x, 0., .15+high], wide, .022, tone, rng, up=X*s, worn=.6, soft=.010)
        t = np.linspace(-1., 1., 9)
        made.tube(mesh, np.stack([0.*t+x*.72, t*.30, .026+.085*t*t], 1), .022, tone*.85, 'timber', 8, .8)
    board(mesh, [-.5*long+.01, 0., .16], [.5*long-.01, 0., .16], wide-.02, .018, tone*.9, rng)
    s, t = np.meshgrid(np.linspace(-1., 1., 17), np.linspace(-1., 1., 13), indexing='ij')
    lump = made.noise(np.stack([s, t, 0*s], -1).reshape(-1, 3)*.4+rng.uniform(0., 90., 3), .16).reshape(s.shape)
    q = np.stack([.06+.32*s, .185*t, .315+.075*np.sqrt(np.clip(1.-.8*t*t, 0., 1.))+.05*(lump-.5)], -1)
    wares.cloth(mesh, q, DYES[(1, 6)[k]], back=0)
    wares.pillow(mesh, np.array([-.31, 0., .30]), np.array([.085, .15, .05]), np.array([.60, .56, .47]), rng)
    return mesh


def fire(rng, k):
    """What lies on a hearth by day: wood that smoulders in its ash, a pot beside it
    and what one uses. The wall is at x zero and the room beyond it."""
    r = Stand.room(rng)
    m = r.mesh
    n, a = 60, None
    p = rng.normal(0., 1., (n, 2))*[.13, .16]+[.40, 0.]
    tone = np.where(rng.random((n, 1)) < .55, [.26, .245, .23], [.032, .028, .026])
    street.lumps(m, np.column_stack([p, np.full(n, .045)]), rng.uniform(.010, .026, n), tone, rng, .5, 'plain')
    for i in range((3, 4, 2)[k]):
        way = unit([rng.normal(0., .5), 1., rng.uniform(-.03, .06)])
        made.billet(m, np.array([.40+.07*(i-1), rng.normal(0., .05), .075+.045*(i > 1)]), way, rng.uniform(.030, .042), rng.uniform(.40, .56), rng)
    v, _ = m.arrays()
    # the wood is burnt black in the middle and grey at its heart
    wood_ = (v[:, 12] == kit.KIND['bark']) | (v[:, 12] == kit.KIND['endgrain']) | (v[:, 12] == kit.KIND['timber'])
    near = np.exp(-(v[:, 1]/.17)**2)[:, None]
    v[wood_, 6:9] = v[wood_, 6:9]*(1.-near[wood_])+near[wood_]*np.array([.022, .019, .018])
    if k == 0:
        r.small(wares.trivet, (.42, .26), .3, .045)
        r.small(wares.skillet, (.42, .26), -.6, .165)
    elif k == 1:
        street.pot(m, np.array([.38, -.30, .05]), .115, rng, 'pan', 'red')
        street.pot(m, np.array([.60, -.26, .05]), .078, rng, 'pan', 'grey')
    else:
        street.pot(m, np.array([.40, .30, .05]), .125, rng, 'jar', 'red')
    r.small(wares.tongs, (.60, (-.44, .44, .44)[k]), .06)
    return m


def brazier(rng, k):
    """A pan of iron on three legs with coals under ash, for a room without a hearth."""
    mesh = Mesh()
    kit.turned(mesh, [0., 0., .26], [(.05, .0), (.16, .015), (.215, .07), (.235, .13), (.240, .135), (.225, .135), (.205, .08), (.15, .035), (0., .030)], made.IRON,
               'iron', 26, .6, soft=True)
    for a in np.arange(3)*2.*np.pi/3+.4:
        way = np.array([np.cos(a), np.sin(a), 0.])
        kit.rods(mesh, [way*.25], [way*.17+UP*.30], .011, made.IRON, 'iron', 8, .6)
    for s in (-1., 1.):
        t = np.linspace(0., np.pi, 9)
        made.tube(mesh, np.stack([s*(.235+.05*np.sin(t)), .06*np.cos(t), 0*t+.375], 1), .008, made.IRON, 'iron', 6, .6)
    n = 46
    a, far = rng.uniform(0., 6.28, n), .185*np.sqrt(rng.random(n))
    at = np.stack([far*np.cos(a), far*np.sin(a), .345+.035*(1.-(far/.19)**2)+rng.normal(0., .006, n)], 1)
    tone = np.where(rng.random((n, 1)) < .6, [.27, .255, .24], [.035, .030, .028])
    street.lumps(mesh, at, rng.uniform(.014, .034, n), tone, rng, .5, 'plain')
    return mesh


def kettle(rng, k):
    """The pot that hangs from the trammel, its rim at zero."""
    mesh = Mesh()
    size = (.135, .155)[k]
    street.pot(mesh, np.array([0., 0., -1.35*size]), size, rng, 'pan', ('grey', 'red')[k])
    v, _ = mesh.arrays()
    v[:, 6:9] *= .42
    t = np.linspace(0., np.pi, 13)
    made.tube(mesh, np.stack([.92*size*np.cos(t), 0*t, .16*np.sin(t)-.02], 1), .005, made.IRON, 'iron', 6, .6)
    return mesh


def sparks(rng, k):
    """Bellows, a cover for the night and dry sticks at the side of the hearth."""
    r = Stand.room(rng)
    r.small(wares.bellows, (0., -.10), (1.9, 1.2)[k])
    if k == 0:
        r.small(wares.curfew, (.05, .28), 0.)
    else:
        r.put(made.leaning(made.broom(rng, 1.25), [.0, .22, 0.], [.02, .34, 1.2]), (0., 0.))
    return r.mesh


def stack(rng, k):
    return made.billets(rng, .45, (.75, .95)[k], (.48, .62)[k])


def water(rng, k):
    """A tub or a pail, and how one gets it out."""
    if k == 0:
        return made.tub(rng, .42, .20, .26, water=[.05, .046, .036])
    return tackle.pail(rng)


def wash(rng, k):
    """A jug that hangs over a basin, for the hands before one sits down."""
    r = Stand.room(rng)
    r.put(made.stand(rng, .74, .40, 'ash'), (0., 0.))
    r.small(wares.basin, (0., 0.), 0., .741)
    street.pot(r.mesh, np.array([.0, .02, .752]), .075, rng, 'jug', 'buff')
    return r.mesh


def spinning(rng, k):
    """A stool with a distaff at its side and washed wool in a basket."""
    r = Stand.room(rng)
    r.put(made.stool(rng, .40, ('square', 'round')[k]), (0., 0.))
    r.put(made.leaning(tackle.distaff(rng), [.27, .10, 0.], [.13, .02, .95]), (0., 0.))
    r.mesh.join(street.basket(rng, .28, .19).placed([-.42, .06, 0.], (1., 0.)))
    a = np.linspace(0., 2*np.pi, 25)
    far = np.linspace(0., 1., 7)[:, None]
    lump = made.noise(np.stack([far*np.cos(a), far*np.sin(a), 0*a+0*far], -1).reshape(-1, 3)*.3+rng.uniform(0., 90., 3), .07).reshape(7, 25)
    lump[:, -1] = lump[:, 0]
    q = np.stack([far*.175*np.cos(a), far*.175*np.sin(a), .30+.075*np.sqrt(1.-far**2)+.04*(lump-.5)], -1)+[-.42, .06, 0.]
    n = unit(np.cross(np.gradient(q, axis=0), np.gradient(q, axis=1))+1e-9)
    r.mesh.add(q, np.where(n[..., 2:] < 0., -n, n), np.stack([q[..., 0], q[..., 1]], -1), np.array([.56, .51, .42])*(.8+.4*lump)[..., None], 'wool', made.grid(7, 25), .95)
    r.small(tackle.spindle, (.02, -.04), .8, .402)
    return r.mesh


def casks(rng, k):
    """Two casks on their stand, with a bowl below the tap."""
    r = Stand.room(rng)
    dark = made.WOODS['old oak']
    for x, long, size in ((-.36, .70, .255), (.36, .74, .265)):
        at = np.array([x, 0., .16+size])
        market.lying(r.mesh, at, rng, long, size, -Y)
        o = at+[0., -.5*long+.02, -.62*size]
        kit.rods(r.mesh, [o], [o-Y*.10-UP*.012], .013, made.WOODS['ash'], 'timber', 9)
        kit.rods(r.mesh, [o+[0., -.072, -.01]], [o+[0., -.072, .052]], .0075, made.WOODS['ash'], 'timber', 8, tip=1.3)
        r.small(wares.basin, (x, -.5*long-.08), 0., .002, wide=.13, tone=np.array([.24, .15, .09]))
    for y in (-.20, .22):
        for x in (-.62, .62):
            board(r.mesh, [x, y, 0.], [x, y, .12], .09, .09, dark, rng, up=X)
        board(r.mesh, [-.72, y, .13], [.72, y, .13], .10, .09, dark, rng, worn=.2)
    return r.mesh


def sacks(rng, k):
    mesh = Mesh()
    for i in range((2, 3)[k]):
        street.sack(mesh, np.array([.44*(i-.5*(1+k)), rng.normal(0., .02), 0.]), rng, rng.uniform(.27, .31))
    return mesh


def bale(rng, k):
    """Wool or cloth sewn into canvas and corded for the road."""
    mesh = Mesh()
    a, b, c = (.46, .27, .26) if k == 0 else (.40, .30, .31)
    n = 15
    u, v = np.meshgrid(np.linspace(-1., 1., n), np.linspace(-1., 1., n), indexing='ij')
    seed = rng.uniform(0., 90., 3)
    for axis in range(3):
        for s in (-1., 1.):
            p = np.empty((n, n, 3))
            p[..., axis], p[..., (axis+1) % 3], p[..., (axis+2) % 3] = s, u, v
            # a box with round edges that swells between its cords
            p = p/(np.sum(abs(p)**7., -1, keepdims=True)**(1./7.))
            lump = made.noise(p.reshape(-1, 3)*.5+seed, .22).reshape(n, n, 1)
            p = p*(1.+.07*(lump-.5)-.045*np.cos(p[..., :1]*np.pi*2.5)**8)*[a, b, c]+[0., 0., c]
            q = p if s > 0. else p[:, ::-1]
            normal = unit(np.cross(np.gradient(q, axis=0), np.gradient(q, axis=1)))
            mesh.add(q, normal, np.stack([u*a, v*b], -1), np.array([.215, .175, .115])*(.80+.4*lump), 'linen', made.grid(n, n), .95)
    t = np.linspace(0., 2*np.pi, 25)
    for x in (-.4*a, .4*a):
        y, z = np.cos(t), np.sin(t)
        far = 1./(abs(y)**7+abs(z)**7)**(1./7.)
        made.tube(mesh, np.stack([0*t+x, y*far*b*.985, c+z*far*c*.985], 1), .007, [.33, .27, .17], 'cord', 6)
    return mesh


def hanging(rng, k):
    """Food in the smoke under the joists. It hangs down from zero."""
    r = Stand.room(rng)
    make = (wares.flitch, wares.onions, wares.herbs, wares.stockfish)[k]
    if k == 0:
        r.small(make, (0., 0.), 0., 0., long=.60, wide=.26)
    else:
        r.small(make, (0., 0.), rng.uniform(-.3, .3), 0.)
    return r.mesh


def branch(rng, k):
    return wares.branch(rng, drop=.55)


def painted(rng, k):
    """A stained cloth on the wall, hung by its loops from zero."""
    wide, high, ground, motif = ((1.45, 1.05, (.235, .062, .038), 'roses'), (1.30, 1.00, (.070, .100, .155), 'stars'), (1.60, 1.05, (.30, .215, .075), 'roses'))[k]
    return wares.wall_cloth(rng, wide, high, ground, motif, 7)


def rushes(rng, k):
    """Rushes and straw, thick in the middle of the patch and nothing at its edge."""
    mesh = Mesh()
    p = rng.normal(0., 1., (170, 2))*[.36, .27]
    wares.rushes(mesh, p, rng, lambda x, y: 0.*x, long=(.10, .28), fresh=.08)
    v, _ = mesh.arrays()
    v[:, 6:9] *= .62                 # trodden for a month
    q = rng.normal(0., 1., (70, 2))*[.40, .30]
    wares.chaff(mesh, np.column_stack([q, 0*q[:, 0]+.001]), rng.uniform(.0018, .0045, 70), kit.paint([.24, .185, .10], rng, 70, .35, .06), rng)
    return mesh


def straw_mat(rng, k):
    mesh = Mesh()
    rooms.mat(mesh, [0., 0., 0.], 1.0, .42, rng)
    return mesh


def boots(rng, k):
    return wares.boots(rng, ((.075, .046, .028), (.13, .085, .050))[k], (.25, .13)[k])


# how many there are of it, half its width along the wall, half its depth, how high
# it reaches, and what makes one
PIECES = {
    'laid table': (4, .72, .34, .95, laid), 'long table': (2, 1.12, .38, 1.0, dressed), 'form': (2, .66, .17, .45, bench), 'long form': (2, .94, .17, .45, long_bench),
    'settle': (2, .76, .25, 1.2, settle), 'cupboard': (2, .57, .22, 1.6, cupboard), 'crockery': (3, .66, .14, .5, crockery),
    'hooks': (4, .74, .16, .3, hooks), 'bed': (3, 1.09, .60, .75, bed), 'wide bed': (1, 1.09, .77, .75, wide_bed),
    'pallet': (2, 1.12, .58, .32, pallet),
    'cradle': (2, .44, .31, .60, cradle), 'fire': (3, .48, .50, .60, fire), 'kettle': (2, .16, .16, .2, kettle), 'brazier': (1, .29, .27, .4, brazier), 'sparks': (2, .22, .40, .5, sparks),
    'stack': (2, .49, .25, .65, stack), 'water': (2, .29, .29, .45, water), 'wash stand': (1, .24, .24, .95, wash),
    'spinning': (2, .62, .24, 1.0, spinning), 'casks': (2, .76, .42, .75, casks), 'sacks': (2, .70, .27, .60, sacks), 'bale': (2, .48, .32, .62, bale),
    'hanging': (4, .2, .2, .8, hanging), 'branch': (1, .3, .3, .6, branch), 'painted cloth': (3, .88, .05, .1, painted),
    'rushes': (4, 0., 0., 0., rushes), 'mat': (1, 0., 0., 0., straw_mat), 'boots': (2, .16, .16, .3, boots),
}
HEARTHS = 4

# what a trade keeps in the house behind its shop, of the pieces in shops.STOCK
KEEPS = dict(butcher=('brine tub', 'chopping block', 'tub'), baker=('flour', 'dough trough', 'flour'), cordwainer=('rolled hides', 'lasts', 'rolled hides'),
             draper=('bale', 'chest', 'bale'), tailor=('chest', 'bale', 'basket'), lorimer=('anvil', 'cask', 'block'), girdler=('rolled hides', 'chest'),
             chandler=('tallow vat', 'cask', 'crate'), potter=('crate', 'big crock', 'big crock'), turner=('roughouts', 'block', 'roughouts'),
             cutler=('grindstone', 'block', 'chest'))


def holds(corners, at, more=0.):
    """Whether points lie in a polygon that goes round against the clock, or so near
    to it."""
    on = np.ones(np.shape(at)[:-1], bool)
    for a, b in zip(corners, np.roll(corners, -1, 0)):
        d = b-a
        on &= (d[0]*(at[..., 1]-a[1])-d[1]*(at[..., 0]-a[0]))/max(np.hypot(*d), 1e-9) > -more
    return on


def steps(corners, room, more=.10, size=.16):
    """Upright boxes that fill such a polygon as far as it lies in a room."""
    out = []
    lo, hi = np.maximum(corners.min(0)-more, room[:2]), np.minimum(corners.max(0)+more, room[2:])
    for y in np.arange(lo[1], hi[1], size):
        x = np.arange(lo[0], hi[0], .04)
        if not len(x):
            continue
        on = holds(corners, np.stack([x, 0*x+min(y+.5*size, hi[1])], 1), more)
        if on.any():
            out.append((float(x[on].min()), float(y), float(x[on].max())+.04, float(min(y+size, hi[1]))))
    return [q for q in out if q[2]-q[0] > .01 and q[3]-q[1] > .01]


def common(a, b):
    """The ground that two convex polygons share."""
    out = [np.asarray(p, float) for p in a]
    for p, q in zip(b, np.roll(b, -1, 0)):
        d, new = q-p, []
        side = [d[0]*(v[1]-p[1])-d[1]*(v[0]-p[0]) for v in out]
        for i, v in enumerate(out):
            w, s, t = out[i-1], side[i], side[i-1]
            if s*t < 0.:
                new.append(w+(v-w)*t/(t-s))
            if s >= 0.:
                new.append(v)
        out = new
        if len(out) < 3:
            return None
    return np.array(out)


def out_of_reach(homes, boxes, body=.2205, cell=.03125):
    """Which parts of which houses somebody of the player's width cannot come to on
    the finished map of what is solid, from before the street door on. The first part
    is just behind that. The squares of the map are some cells wide."""
    boxes, bad = np.asarray(boxes, float), []
    for n, home in enumerate(homes):
        must = np.array([home.there(q) for q in home.must])
        out = home.there((home.must[0][0], -.85))
        lo, hi = np.floor(must.min(0)-3.), np.ceil(must.max(0)+3.)
        near = boxes[(boxes[:, :2] < hi).all(1) & (boxes[:, 2:] > lo).all(1)]
        on = np.ones(np.round((hi-lo)/cell).astype(int), bool)
        for a, b, c, d in near:
            i, j = (max(int(round(q)), 0) for q in ((a-lo[0])/cell, (b-lo[1])/cell))
            on[i:max(int(round((c-lo[0])/cell)), 0), j:max(int(round((d-lo[1])/cell)), 0)] = False
        # from the middle of a cell to the edge of the next one that is shut
        ways, _ = ndimage.label(ndimage.distance_transform_edt(on)*cell-.55*cell >= body)

        def at(p, far=8):
            i, j = ((p-lo)/cell).astype(int)
            here = ways[max(i-far, 0):i+far+1, max(j-far, 0):j+far+1]
            return set(here[here > 0].tolist())
        first = at(must[0]) & at(out, 14)
        miss = [k for k, p in enumerate(must) if not first & at(p)]
        if miss:
            bad.append((n, miss))
    return bad


def titled(name, k):
    """What a piece is called in the scene."""
    return f'Home {name} {k+1}' if name in PIECES else f'Shop {name} {k+1}'


def measures(name):
    """How many of it there are, half its length, half its depth and its height."""
    if name in PIECES:
        return PIECES[name][:4]
    many, half, deep, _ = shops.STOCK[name]
    return many, half, deep, {'hide': 2.}.get(name, .9)


class Home:
    """One house, in its own axes as in within.Plan, and what stands in it."""

    base = FLOOR                 # what it stands on
    south = 0.                   # where its map of the floor begins
    boxed = False                # whether its stairs are boarded in
    nook = None                  # the corners of a hearth that a wall hides

    def __init__(self, city, h, origin, along, size=1., lost=()):
        self.city, self.h, self.plan, self.size = city, h, h.plan, size
        # corners of its ground that belong to the houses beside and behind it
        self.lost = [np.asarray(q, float) for q in lost]
        a = unit(np.asarray(along, float)[:2])
        self.turn = np.array([[a[0], -a[1]], [a[1], a[0]]])
        self.yaw, self.origin = float(np.arctan2(a[1], a[0])), np.asarray(origin, float)
        self.rng = city.lone(type(self).__name__.lower(), *np.round(self.origin[:2], 2))
        self.last, self.shut, self.hung, self.placed = {}, [], [], []
        self.top = within.SILL+h.high[0]
        self.map()

    # places

    def there(self, p):
        """A point of the house in the city."""
        p = np.asarray(p, float)
        flat = self.turn@p[:2]*self.size+self.origin[:2]
        return np.append(flat, p[2]*self.size+self.origin[2]) if len(p) > 2 else flat

    def map(self):
        """What of the floor is free, in cells of CELL."""
        p = self.plan
        self.shape = int(np.ceil(p.wide/CELL)), int(np.ceil(p.deep/CELL))
        self.free = np.zeros(self.shape, bool)
        self.free[self.cells((p.x0, p.y0, p.x1, p.y1), .35)] = True
        for q in p.shut():
            self.free[self.cells(q)] = False
        for l, r in p.rooms:                    # a shop has goods of its own
            self.free[self.cells((l, 0., r, within.SHOP))] = False
        self.lose()
        # where the leaves of its doors swing, nothing stands
        self.kept = [(q['a']-.02, 0., q['b'], p.y0+.86) for q in p.doors]+[(p.yard['a'], p.y1-.80, p.yard['b']+.02, p.deep)]
        if p.stairs:
            a, b, c, e = p.stairs
            self.kept.append((a-.85, b, a, e) if p.side > 0 else (c, b, c+.85, e))
        # from where to where one has to come
        self.must = [(.5*(q['a']+q['b']), p.y0+.35) for q in p.doors[:1]]
        self.must.append((.5*(p.yard['a']+p.yard['b']), p.y1-.35))
        if p.stairs:
            self.must.append((p.stairs[0]-.35 if p.side > 0 else p.stairs[2]+.35, .5*(p.stairs[1]+p.stairs[3])))
        if p.fire:
            self.must.append((p.fire[0]-.42 if p.fire_end > 0 else p.fire[2]+.42, .5*(p.fire[1]+p.fire[3])))
        for (l, r), side in zip(p.rooms, p.ways):
            self.must.append((l+.53, p.back+.35) if not side else (r+.35, .81) if side > 0 else (l-.35, .81))

    def lose(self, more=.16):
        """Nothing stands where a neighbour's house begins, and nobody walks there."""
        i, j = np.meshgrid(*(np.arange(n) for n in self.shape), indexing='ij')
        at = np.stack([(i+.5)*CELL, (j+.5)*CELL+self.south], -1)
        for q in [*self.lost, *([] if self.nook is None else [self.nook])]:
            self.free &= ~holds(q, at, more)

    def cold(self):
        """Do without the hearth, for a neighbour's house reaches into it. A wall
        hides what is left of it."""
        a, b, c, e = self.plan.fire
        self.plan = copy(self.plan)
        self.plan.fire = None
        box = (a-.08, b-.08, c+.08, min(e+.08, self.plan.deep))
        self.nook = np.array([(box[0], box[1]), (box[2], box[1]), (box[2], box[3]), (box[0], box[3])])
        self.map()
        self.shut.append(box)

    def box(self):
        """Board the stairs in, for a neighbour's house reaches into them."""
        self.boxed = True
        p = self.plan
        a, b, c, e = p.stairs
        self.map()
        self.must.pop(2)
        self.kept.pop()
        self.free[self.cells((a-.10, b-.10, c+.10, e))] = False
        self.shut.append((a-.08 if p.side > 0 else a, b-.08, c if p.side > 0 else c+.08, e))

    def whole(self):
        """Whether the neighbours leave the doors, the stairs and the hearth alone."""
        p = self.plan
        # A tread or the kerb may go a little way into the wall.
        parts = {'door': [((q['a']+q['b'])/2., y) for q in p.doors for y in (.3, .9)], 'way': list(map(tuple, self.must[:1]+self.must[2:]))}
        for name, q, less in (('stairs', None if self.boxed else p.stairs, .13), ('hearth', p.fire, .20)):
            if q:
                x, y = np.meshgrid(np.linspace(q[0]+less, q[2]-less, 7), np.linspace(q[1]+less, q[3]-less, 5))
                parts[name] = list(zip(x.ravel(), y.ravel()))
        self.why = next((k for k, v in parts.items() if any(holds(q, np.array(v), .06).any() for q in self.lost)), None)
        if self.why is None and p.stairs and not self.boxed:
            # Above he has to get off the landing with his shoulders, and below he comes
            # straight to the first step.
            a, b, c, e = p.stairs
            head, foot = (c-.5*within.LANDING, a-.40) if p.side > 0 else (a+.5*within.LANDING, c+.40)
            off = np.array([(head, b-far) for far in (.1, .3, .5, .7)]+[(foot, .5*(b+e))])
            if any(holds(q, off, .25).any() for q in self.lost):
                self.why = 'stairs'
        if self.why is None:
            # The door to the yard is barred, so it does not matter if that one is lost.
            yard = .5*(p.yard['a']+p.yard['b']), p.y1-.35
            if any(holds(q, np.array([yard]), .30).any() for q in self.lost):
                self.must = [q for q in self.must if q != yard]
            if not self.joined(self.free):
                self.why = 'narrow'
        return self.why is None

    def cells(self, box, less=0.):
        """The cells that a rectangle touches, or only those of which it takes more
        than that share."""
        zero = np.array([0., self.south])
        lo = np.maximum(np.floor((np.array(box[:2])-zero)/CELL+less+1e-6).astype(int), 0)
        hi = np.ceil((np.array(box[2:])-zero)/CELL-less-1e-6).astype(int)
        return slice(lo[0], max(hi[0], lo[0]+1)), slice(lo[1], max(hi[1], lo[1]+1))

    def joined(self, free):
        """Whether one still comes from everywhere to everywhere."""
        wide = ndimage.distance_transform_edt(np.pad(free, 1))[1:-1, 1:-1]*CELL >= .5*within.WAY-.5*CELL
        ways, _ = ndimage.label(wide, np.ones((3, 3)))
        on = set()
        for p in self.must:
            i, j = (int(np.clip((q-o)/CELL, 0, n-1)) for q, o, n in zip(p, (0., self.south), self.shape))
            near = ways[max(i-2, 0):i+3, max(j-2, 0):j+3]
            here = set(near[near > 0].tolist())
            on = here if not on else on & here
            if not on:
                return False
        return True

    def room(self):
        p = self.plan
        return p.x0, p.y0, p.x1, p.y1

    def room_for(self, box):
        a, b, c, e = self.room()
        if box[0] < a-.03 or box[1] < b-.03 or box[2] > c+.03 or box[3] > e+.03:
            return False
        if any(q[0] < box[2] and q[2] > box[0] and q[1] < box[3] and q[3] > box[1] for q in self.kept):
            return False
        part = self.free[self.cells(box, .35)]
        return part.size > 0 and part.all()

    def takes(self, box, block=True):
        """Keep this part of the floor, if one still gets past it."""
        if not self.room_for(box):
            return False
        if block:
            free = self.free.copy()
            free[self.cells(box)] = False
            if not self.joined(free):
                return False
            self.free = free
            self.shut.append(tuple(box))
        return True

    # things

    def put(self, name, at, z=0., front=(0., -1.), scale=1., turn=0.):
        """A copy of a piece that looks towards front, so high over the floor."""
        many = measures(name)[0]
        k = int(self.rng.integers(many))
        if many > 1 and k == self.last.get(name):
            k = (k+1) % many
        self.last[name] = k
        title = titled(name, k)
        make = PIECES[name][4] if name in PIECES else shops.STOCK[name][3]
        spot = self.there([*at, self.base+z])
        row = [*spot, self.yaw+float(np.arctan2(front[0], -front[1]))+turn, scale*self.size, 0., 0.]
        self.city.prototype(title, lambda: wares.righted(make(self.city.lone(title), k))).append(row)
        return title, row

    def sides(self):
        """The walls of the hall, each from its left to its right as one looks at it
        from the room, with what looks into the room, where low things only may stand
        and where nothing may."""
        p, back = self.plan, self.plan.back
        doors = [(q['a']-.08, q['b']+.08) for q in p.doors]
        lights = [(q['a']-.03, q['b']+.03) for q in p.row if q['type'] == 'window']
        # Beside the shops the room goes on to the street.
        left = back if any(l < .3 for l, _ in p.rooms) else p.y0
        right = back if any(r > p.wide-.3 for _, r in p.rooms) else p.y0
        out = [((p.x0, p.y1), (p.x1, p.y1), (0., -1.), [(p.yard['a']-.10, p.yard['b']+.10)], [(q['a'], q['b']) for q in p.windows], TIMBER),
               ((p.x0, left), (p.x0, p.y1), (1., 0.), [], [], TIMBER), ((p.x1, p.y1), (p.x1, right), (-1., 0.), [], [], TIMBER)]
        ways = [(l+.02, l+1.04) for (l, _), side in zip(p.rooms, p.ways) if not side]
        for l, r in p.rooms:
            out.append(((r, back), (l, back), (0., 1.), ways, [], 0.))
        at = p.x0
        for l, r in [*sorted(p.rooms), (p.x1+within.THICK, p.x1)]:
            if l-within.THICK-at > .7:
                out.append(((l-within.THICK, p.y0), (at, p.y0), (0., 1.), doors, lights, TIMBER))
            at = max(at, r+within.THICK)
        return out

    def high_ones(self):
        return self.plan.stairs, self.plan.fire

    def against(self, name, high=0., where=None, tries=14, deep=None, block=True, gap=.02):
        """A thing with its back to a wall of the hall, where there is room for it.
        Says where it stands and which way it looks."""
        _, half, thick, tall = measures(name)
        thick = deep or thick
        sides = self.sides()
        for _ in range(tries):
            a, b, front, none, low, off = sides[int(self.rng.integers(len(sides)))] if where is None else sides[where]
            a, b, front = (np.array(q, float) for q in (a, b, front))
            long = np.linalg.norm(b-a)
            if long < 2.*half+.04:
                continue
            u = (b-a)/long
            c = a+u*self.rng.uniform(half+.02, long-half-.02)
            s = c[0] if abs(u[0]) > .5 else c[1]
            if any(l < s+half and r > s-half for l, r in none):
                continue
            if (high+tall > 1.02 if not high else True) and any(l < s+half and r > s-half for l, r in low):
                continue
            mid = c+front*(thick+gap)
            size = abs(u)*half+abs(front)*thick
            box = (*(mid-size), *(mid+size))
            if high:
                # it hangs over whatever stands below it, but over nothing that is high
                if any(q[0] < box[2] and q[2] > box[0] and q[1] < box[3] and q[3] > box[1] for q in self.hung):
                    continue
                if any(q and q[0]-.1 < box[2] and q[2]+.1 > box[0] and q[1]-.1 < box[3] and q[3]+.1 > box[1] for q in self.high_ones()):
                    continue
                self.hung.append(box)
                self.put(name, c-front*off, high, front)
                return c, front
            if any(q[0] < box[2] and q[2] > box[0] and q[1] < box[3] and q[3] > box[1] for q in self.hung) and tall > 1.2:
                continue
            if self.takes(box, block):
                self.placed.append((box, *self.put(name, c if name in LEAN else mid, 0., front)))
                return mid, front
        return None

    def middle(self, name, along=None, tries=24):
        """A thing that stands free in the hall, clear of the walls."""
        _, half, thick, _ = measures(name)
        p = self.plan
        for _ in range(tries):
            flat = self.rng.random() < .6 if along is None else along
            size = np.array([half, thick] if flat else [thick, half])
            lo, hi = np.array([p.x0, p.back])+size+.05, np.array([p.x1, p.y1])-size-.05
            if (hi < lo).any():
                continue
            c = self.rng.uniform(lo, hi)
            if self.takes((*(c-size), *(c+size))):
                front = (0., -1.) if flat else (1., 0.)
                self.placed.append(((*(c-size), *(c+size)), *self.put(name, c, 0., front, turn=self.rng.normal(0., .03))))
                return c, np.array(front)
        return None

    def seats_at(self, at, front, half, deep, many, name='stool'):
        """Stools and forms along a table. They are drawn up, so nobody walks there."""
        along = np.array([-front[1], front[0]])
        for side in (1., -1.):
            for s in self.rng.permutation([-.5, .5])[:many]:
                _, w, t, _ = measures(name)
                c = np.asarray(at)+front*side*(deep+t+.03)+along*s*half
                size = np.array([w, w]) if name == 'stool' else abs(along)*w+abs(front)*t
                if self.room_for((*(c-size), *(c+size))):
                    free = self.free.copy()
                    free[self.cells((*(c-size), *(c+size)))] = False
                    if self.joined(free):
                        self.free = free
                        self.put(name, c, 0., -front*side, turn=self.rng.normal(0., .12))

    def hang(self, many):
        """Food and herbs from the joists, near the hearth and out of the way of heads."""
        p, z = self.plan, self.top-.15-self.base
        for _ in range(many):
            x, y = self.rng.uniform(p.x0+.3, p.x1-.3), self.rng.uniform(p.back+.3, p.y1-.3)
            if p.stairs and p.stairs[0]-.4 < x < p.stairs[2]+.4 and y > p.stairs[1]-.4:
                continue
            if p.fire and p.fire[0]-.1 < x < p.fire[2]+.1 and p.fire[1]-.1 < y < p.fire[3]+.1:
                continue
            i, j = int(x/CELL), int(y/CELL)
            wall = min(x-p.x0, p.x1-x, y-p.back, p.y1-y) < .75
            if wall or not self.free[i, j]:
                self.put('hanging', (x, y), z, (0., -1.), turn=self.rng.uniform(0., 6.28))

    def hearth(self):
        """The hearth itself, its fire and what is used at it."""
        p, rng = self.plan, self.rng
        if not p.fire:
            self.middle('brazier')
            return
        a, b, c, e = p.fire
        wall, mid, end = (c if p.fire_end > 0 else a), .5*(b+e), p.fire_end
        # its own x axis leads from the wall into the room
        turn = np.pi if end > 0 else 0.
        k = int(rng.integers(HEARTHS))
        title = f'Hearth of a house {k+1}'
        spot = self.there([wall+end*.10, mid, FLOOR])
        self.city.prototype(title, lambda: wares.righted(within.hearthstone(self.city.lone(title)))).append(
            [*spot, self.yaw+turn, self.size, 0., 0.])
        at = (wall-end*0.+(-end)*0., mid)
        self.put('fire', at, .03, (0., -1.), turn=turn)
        if rng.random() < .75:
            self.put('kettle', (wall-end*.40, mid), .92, (0., -1.), turn=rng.uniform(0., 3.))
        # stools before it, which are not in the way
        for s in rng.permutation([-1., 1.])[:int(rng.integers(1, 3))]:
            q = np.array([wall-end*rng.uniform(1.12, 1.26), mid+s*rng.uniform(.30, .48)])
            box = (*(q-.18), *(q+.18))
            if self.room_for(box):
                free = self.free.copy()
                free[self.cells(box)] = False
                if self.joined(free):
                    self.free = free
                    self.put('stool', q, 0., (0., -1.), turn=rng.uniform(0., 6.28))

    def strew(self, many):
        """Rushes on the floor of the hall, thicker by the walls."""
        p = self.plan
        for _ in range(many):
            x, y = self.rng.uniform(p.x0+.35, p.x1-.35), self.rng.uniform(p.back+.3, p.y1-.3)
            if p.fire and np.hypot(max(p.fire[0]-x, x-p.fire[2], 0.), max(p.fire[1]-y, y-p.fire[3], 0.)) < .55:
                continue
            self.put('rushes', (x, y), .004, (0., -1.), turn=self.rng.uniform(0., 6.28))

    # households

    def furnish(self, trade=None, ale=False):
        """What this house has. trade is that of its shop, if it has one."""
        rng, p = self.rng, self.plan
        roomy = (p.x1-p.x0)*(p.y1-p.back)
        if ale:
            kind = 'ale'
        elif trade:
            kind = 'rich' if rng.random() < (.34 if trade in ('draper', 'lorimer', 'girdler') else .12) and roomy > 11. else 'trade'
        else:
            kind = str(rng.choice(['poor', 'spinner', 'plain', 'rich', 'store'], p=[.26, .26, .28, .12, .08]))
            if kind == 'rich' and roomy < 12.:
                kind = 'plain'
        self.kind = kind
        self.hearth()
        getattr(self, '_'+kind)(trade)
        self.against('hooks', 1.62)
        if kind != 'store':
            self.against('water')
            if rng.random() < .7:
                self.against('stack')
            if rng.random() < .6:
                self.against('broom', deep=.17)
            self.hang(int(rng.integers(2, 5)))
            self.strew(int(rng.integers(5, 9)))
        return self

    def table(self, name='laid table', many=1, seat='stool'):
        half, deep = measures(name)[1:3]
        for flat in self.rng.permutation([True, False]):
            it = self.middle(name, bool(flat))
            if it:
                self.seats_at(*it, half, deep, many, seat)
                return True
        it = self.against(name)
        if it:
            self.seats_at(*it, half, deep, many, seat)
        return bool(it)

    def _trade(self, trade):
        for name in KEEPS.get(trade, ('chest', 'cask')):
            self.against(name)
        self.table()
        self.against('chest')
        self.against('crockery', 1.45)
        if self.rng.random() < .35:
            self.against('cradle')
        elif self.rng.random() < .5:
            self.against('cupboard')
        # what was a second shop behind shut boards is full of his stuff
        for _ in range(int(self.free.sum()*CELL**2/3.4)):
            self.against(str(self.rng.choice(['cask', 'chest', 'sacks', 'form', 'basket', 'tub', 'bench', *KEEPS.get(trade, ('chest', ))])))

    def _rich(self, trade):
        if not self.table('long table', 1, 'long form'):
            self.table()
        self.against('cupboard')
        self.against('painted cloth', 2.02)
        self.against('settle')
        self.against('chest')
        self.against('wash stand')
        for name in KEEPS.get(trade, ('chest',))[:1]:
            self.against(name)
        p = self.plan
        self.put('branch', (.5*(p.x0+p.x1), .5*(p.back+p.y1)-.3), self.top-.15-FLOOR)

    def _plain(self, trade):
        self.table()
        self.against('cupboard' if self.rng.random() < .5 else 'chest')
        self.against('crockery', 1.45)
        self.against('bed' if not self.plan.stairs or self.rng.random() < .3 else 'chest')
        self.against('basket')
        if self.rng.random() < .4:
            self.against('cradle')
        self.against('tub')

    def _poor(self, trade):
        self.against('pallet')
        self.against('laid table') or self.against('stool')
        self.against('chest')
        self.against('basket')
        self.against('crockery', 1.45)
        if self.rng.random() < .5:
            self.against('cradle')

    def _spinner(self, trade):
        self.against('spinning') or self.middle('spinning')
        self.table()
        self.against('chest')
        self.against('bale') if self.rng.random() < .4 else self.against('basket')
        self.against('crockery', 1.45)
        if self.rng.random() < .5:
            self.against('cradle')
        elif not self.plan.stairs:
            self.against('bed')
        if self.rng.random() < .5:
            self.against('spinning')

    def _ale(self, trade):
        self.against('casks')
        self.table()
        self.table() if self.rng.random() < .7 else None
        self.against('form')
        self.against('tub')
        self.against('crockery', 1.45)
        self.against('sacks')
        self.against('cask')

    def _store(self, trade):
        for name in self.rng.permutation(['sacks', 'bale', 'cask', 'bale', 'crate', 'sacks', 'cask', 'chest', 'bale', 'basket']):
            self.against(str(name))
        self.strew(3)

    def clears(self, k):
        """Carry out whatever stands nearest to the way to a part that nobody reaches.
        Says whether anything was left to carry."""
        if not self.placed:
            return False
        a, b = (np.array(self.must[n], float) for n in (0, k))
        line = a+(b-a)*np.linspace(0., 1., 25)[:, None]
        far = [min(np.hypot(np.maximum(np.maximum(q[0]-x, x-q[2]), 0.), np.maximum(np.maximum(q[1]-y, y-q[3]), 0.)) for x, y in line)
               for q, *_ in self.placed]
        box, title, row = self.placed.pop(int(np.argmin(far)))
        rows = self.city.patches[title]
        rows[:] = [r for r in rows if r is not row]
        shape = self.shapes([box])[0]
        self.city.taken[:] = [q for q in self.city.taken if not (isinstance(q, list) and q == shape)]
        self.shut = [q for q in self.shut if tuple(q) != tuple(box)]
        return True

    # what the game asks

    def places(self, apart=.75, room=.42):
        """Where those who live there stand and sit about in the hall, the ones by the
        fire and the table first, each with the way he looks. room is how far the next
        thing is at least."""
        p = self.plan
        far = ndimage.distance_transform_edt(np.pad(self.free, 1))[1:-1, 1:-1]*CELL
        # Only where one can walk from the door, with elbow room.
        ways, _ = ndimage.label(far >= .30, np.ones((3, 3)))
        near = np.argwhere(ways > 0)
        door = near[np.hypot(*((near+.5)*CELL-np.array(self.must[0])).T).argmin()]
        i, j = np.where((far >= room) & (ways == ways[tuple(door)]))
        at = np.stack([(i+.5)*CELL, (j+.5)*CELL], 1)
        at = at[at[:, 1] > p.back+.2]
        doors = np.array(self.must[:2])
        at = at[np.min(np.linalg.norm(at[:, None]-doors[None], axis=2), 1) > .7]
        goal = np.array([.5*(p.fire[0]+p.fire[2]), .5*(p.fire[1]+p.fire[3])]) if p.fire else np.array([.5*p.wide, .5*(p.back+p.y1)])
        out = []
        for q in at[np.argsort(np.linalg.norm(at-goal, axis=1))]:
            if all(np.hypot(*(q-o)) > apart for o, _ in out):
                out.append((q, unit(goal-q+1e-6)))
        return [(self.there(q), self.turn@way) for q, way in out]

    def shapes(self, boxes):
        """Rectangles of the house as corners in the city."""
        return [[tuple(self.there(q)) for q in ((a, b), (c, b), (c, e), (a, e))] for a, b, c, e in boxes]

    def interior(self):
        """How dark it is for the eye, and where its light comes from."""
        p = self.plan
        level = lambda v: (self.turn@np.array(v, float)*self.size).tolist()
        holes = [[*self.there(q[:3]).tolist(), *level(q[3:5]), q[5]*self.size] for q in p.openings()]
        high = .5*(self.top-FLOOR)
        return dict(center=self.there([.5*p.wide, .5*p.deep, FLOOR+high]).tolist(), angle=self.yaw, stops=3.7, openings=holes,
                    half=[(.5*p.wide-.14)*self.size, (.5*p.deep-.14)*self.size, high*self.size])


class Chamber(Home):
    """The room over the hall, where they sleep and keep what they do not need every
    day. It reaches out over the street as far as its storey does."""

    def __init__(self, below):
        self.below, self.base, self.south = below, below.plan.level, -below.plan.jetty
        super().__init__(below.city, below.h, below.origin, below.turn[:, 0], below.size, below.lost)
        self.top = within.SILL+sum(below.h.high[:2])

    def room(self):
        return self.plan.chamber()

    def map(self):
        p = self.plan
        a, b, c, e = p.stairs
        self.shape = int(np.ceil(p.wide/CELL)), int(np.ceil((p.deep-self.south)/CELL))
        self.free = np.zeros(self.shape, bool)
        self.free[self.cells(p.chamber(), .35)] = True
        shaft = p.shaft()
        for q in ((a-.05, b-.05, c+.05, e), shaft):
            if q:
                self.free[self.cells(q)] = False
        if shaft:
            self.shut.append(shaft)
        self.lose()
        for q in self.lost:
            self.shut += steps(q, p.chamber())
        # off the landing, and to the windows over the street
        head = c-.5*within.LANDING if p.side > 0 else a+.5*within.LANDING
        self.kept = [(head-.42, b-.72, head+.42, b)]
        self.must = [(head, b-.40), (.5*p.wide, self.south+.62), (.5*p.wide, b-.45)]

    def high_ones(self):
        return self.plan.stairs, self.plan.shaft()

    def sides(self):
        p = self.plan
        x0, y0, x1, y1 = p.chamber()
        lights = [(q['a']-.03, q['b']+.03) for q in p.above]
        back = [(p.stairs[0]-.05, p.stairs[2]+.05)]
        return [((x0, y1), (x1, y1), (0., -1.), back, [], TIMBER), ((x0, y0), (x0, y1), (1., 0.), [], [], TIMBER),
                ((x1, y1), (x1, y0), (-1., 0.), [], [], TIMBER), ((x1, y0), (x0, y0), (0., 1.), [], lights, TIMBER)]

    def furnish(self, kind):
        """Beds first, for as many as live there, then what stands round them."""
        rng = self.rng
        self.kind = kind
        beds = dict(rich=['wide bed', 'bed'], poor=['pallet', 'pallet'], ale=['bed', 'bed', 'pallet'], store=[]).get(kind, ['bed', 'bed'] if rng.random() < .55 else ['bed', 'pallet'])
        for name in beds:
            self.against(name, tries=30)
        if kind == 'store':
            for name in ('bale', 'sacks', 'bale', 'chest', 'cask', 'basket'):
                self.against(name)
        self.against('chest')
        if kind == 'rich':
            self.against('chest')
            self.against('wash stand')
        if rng.random() < .30:
            self.against('cradle')
        self.against('stool')
        self.against('hooks', 1.50)
        self.against('basket') if rng.random() < .5 else self.against('spinning')
        for _ in range(int(rng.integers(1, 3))):
            self.against('boots', block=False)
        return self

    def loft(self):
        """What the game has to know of the stairs and of this room."""
        p, s = self.plan, self.size
        scaled = lambda q: [round(float(v)*s, 4) for v in q]
        return dict(at=np.round(self.origin[:2], 4).tolist(), yaw=round(self.yaw, 5), foot=round(float(self.origin[2]+FLOOR*s), 4),
                    level=round(float(self.origin[2]+p.level*s), 4), room=scaled(p.chamber()), stairs=scaled(p.stairs), east=p.side > 0,
                    steps=p.steps, landing=round(within.LANDING*s, 4), solids=[scaled(q) for q in self.shut])

    def interior(self):
        p = self.plan
        level = lambda v: (self.turn@np.array(v, float)*self.size).tolist()
        holes = [[*self.there(q[:3]).tolist(), *level(q[3:5]), q[5]*self.size] for q in p.openings_above()]
        a, b, c, e = p.chamber()
        high = .5*(self.top-self.base)
        return dict(center=self.there([.5*(a+c), .5*(b+e), self.base+high]).tolist(), angle=self.yaw, stops=3.7, openings=holes,
                    half=[(.5*(c-a)+.08)*self.size, (.5*(e-b)+.08)*self.size, (high+.5)*self.size])
