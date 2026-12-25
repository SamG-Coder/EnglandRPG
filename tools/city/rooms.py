"""What stands in the rooms of York that one can enter.

Each function furnishes one house from the library in furniture.py and wares.py.
Things stand where people would have put them: a table where there is light, the
settle with its back to the draught, wet cloaks near the door, food in the smoke,
wood dry against the wall. docs/history/rooms.md has the inventories behind it.
A house gives its mesh, its floor and its random numbers. It gets back what the
game asks: seats, beds, lanterns, and what blocks the floor."""
import numpy as np

import furniture as made
import kit
import market
import street
import wares
from furniture import X, Y, board, leg, stain, tube
from kit import UP, Mesh, unit
from weather import noise, smooth

SIT = .375                       # from where he sits to where his feet stand


def facing(front):
    """The direction of the length of a piece whose front looks that way."""
    return np.array([-front[1], front[0]], float)


class Room:
    """Puts pieces into a house, in its own axes, and notes what the game asks."""

    def __init__(self, h, name, floor, part):
        self.h, self.name, self.floor, self.part = h, name, floor, part
        self.mesh = Mesh()
        self.rng = h.rng

    def put(self, piece, at, front=(0., -1.), lift=0., half=None):
        """Stand a piece on the floor, or so high above it. half is what it
        takes of the floor to each side, along its length and across."""
        along = facing(front)
        at = np.array([*at[:2], self.floor+lift])
        self.mesh.join(piece.placed(at, along))
        if half is not None:
            wide = np.abs(np.array([along*half[0], np.array([-along[1], along[0]])*half[1]])).sum(0)
            self.h.shut.append((at[:2]-wide, at[:2]+wide))

    def place(self, name, at, front, high, edge=.14, side=1.):
        """Somewhere to sit. at lies below the middle between his hip joints."""
        front, p = np.array(front, float), np.array(at, float)
        along = facing(front)
        feet = p+front*SIT
        hilt = feet+along*.42*side-front*.22
        self.h.seats.append(dict(id=f'{self.name}-{name}', house=self.name, part=self.part, sort='stool',
                                 at=[*p, self.floor+high], front=front, edge=edge, feet=feet,
                                 sword=[hilt, hilt+along*.8*side]))

    def bench(self, name, piece, at, front, high, places, deep=.28, half=None):
        """A bench with its places, counted along it from its middle."""
        self.put(piece, at, front, half=half)
        front = np.array(front, float)
        for k, s in enumerate(places):
            self.place(f'{name}-{k+1}', np.array(at)+facing(front)*s+front*(.5*deep-.14), front, high,
                       side=1. if s >= 0. else -1.)

    def bed(self, name, at, front, **how):
        """A bed that somebody can sleep in. at lies below his hips."""
        piece = made.bed(self.rng, **how)
        self.put(piece, at, front)
        s = made.bed_seat(f'{self.name}-{name}', piece)
        along = facing(front)
        spin = np.stack([along, [-along[1], along[0]]], 1)
        there = lambda p: spin@np.array(p[:2], float)+at
        high = lambda z: z+self.floor
        bed = s['bed']
        s.update(house=self.name, part=self.part, at=[*there(s['at']), high(s['at'][2])], front=spin@np.array(s['front']),
                 feet=there(s['feet']), sword=[there(p) for p in s['sword']],
                 bed=dict(hips=[*there(bed['hips']), high(bed['hips'][2])], head=spin@np.array(bed['head']),
                          pillow=high(bed['pillow']), heels=[high(z) for z in bed['heels']]))
        self.h.seats.append(s)
        a, b = there((-1.12, -.36)), there((1.02, how.get('wide', 1.)-.52))
        self.h.shut.append((np.minimum(a, b), np.maximum(a, b)))

    def small(self, make, at, turn=0., lift=0., **how):
        """One of the small things, turned as it was put down."""
        piece = make(self.rng, **how)
        self.mesh.join(piece.placed([*at[:2], self.floor+lift], (np.cos(turn), np.sin(turn))))

    def lamp(self, at, front, up, lit=True):
        """A lantern whose grip is so high, on an iron from what is above it."""
        if lit:
            self.h.lamps.append((np.array(at, float), np.array(front, float)))
        else:
            for piece in street.lantern():
                self.mesh.join(piece.placed(at, front))
        wares.lantern_hook(self.mesh, at, up-at[2])

    def done(self):
        self.h.mesh.join(wares.righted(self.mesh))


def meal(r, at, long, top, guests):
    """A table where people eat: for each of them a trencher, something to
    drink and what he has left, and in the middle what they share. guests are
    places along the table and the side they sit on."""
    rng, m = r.rng, r.mesh
    at = np.array(at, float)
    z = r.floor+top
    for s, side in guests:
        y, turn = side*.21, rng.uniform(0., 6.28)
        o = np.array([at[0]+s, at[1]+y, z])
        r.small(wares.trencher, o, turn, top, bread=rng.random() < .7)
        if rng.random() < .6:
            r.small(wares.bones, o+X*.02, turn, top+.018, many=int(rng.integers(2, 4)))
        r.small(wares.cup, o+[.15*side, -.10*side, 0.], turn, top, kind=str(rng.choice(['timber', 'clay'])),
                high=rng.uniform(.07, .10))
        if rng.random() < .75:
            r.small(wares.knife, o-X*.13*side, .5*np.pi*side+np.pi+rng.normal(0., .25), top)
        if rng.random() < .75:
            market.bowl(m, o-[.20*side, .10*side, 0.], rng, rng.uniform(.062, .078))
            r.small(wares.spoon, o-[.20*side, .10*side, 0.], rng.uniform(0., 6.28), top+.022)
        wares.crumbs(m, o+[0., -.04*side, .001], rng, .16)
    x = np.linspace(-.27, .27, 4)*long+rng.normal(0., .02, 4)
    street.pot(m, np.array([at[0]+x[0], at[1]+.02, z]), .085, rng, 'jug', 'green')
    market.loaf(m, np.array([at[0]+x[1], at[1]+rng.normal(0., .03), z]), rng, .095, np.array([.215, .115, .048]))
    r.small(wares.dish, at+[x[2], .03], 0., top, r=.115, tone=[.30, .225, .14], kind='timber')
    r.small(wares.wedge, at+[x[2]-.04, .0], rng.uniform(0., 6.), top+.008)
    r.small(wares.pricket, at+[x[3], .01], 0., top, high=.21)
    r.small(wares.cup, at+[.5*(x[1]+x[2]), -.03], 0., top, high=.038, r=.034, tone=[.34, .26, .16])


def hang_up(r, row, at, front, lift, things):
    """A rail with pegs on the wall, and a thing made by each function on it."""
    rail, tips = row
    r.put(rail, at, front, lift)
    along = facing(front)
    for tip, make in zip(tips, things):
        if make is not None:
            r.put(make, np.array(at)+along*tip[0]+np.array([-along[1], along[0]])*tip[1], front, lift+tip[2])


def spear(rng, long=1.95, head='spear'):
    """A guest's weapon, left with the host. Upright, its foot at the origin."""
    mesh = Mesh()
    leg(mesh, [0., 0., 0.], [0., 0., long], .014, made.WOODS['ash'], rng, swell=.04, tip=.9)
    steel = np.array([.24, .24, .235])
    tube(mesh, [[0., 0., long-.10], [0., 0., long+.02], [0., 0., long+.05]], [.0165, .014, .009], steel, 'iron', 9, .45)
    if head == 'spear':
        w = np.array([[.0, .02], [.020, .07], [.016, .13], [0., .24], [-.016, .13], [-.020, .07]])
    else:
        # a bill: a hedger's hook with a spike
        w = np.array([[-.012, .02], [.014, .02], [.040, .14], [.085, .20], [.030, .21], [.012, .33], [-.004, .20], [-.030, .12]])
    p = np.stack([w[:, 0], 0*w[:, 0], long+w[:, 1]], 1)
    for s in (-1., 1.):
        ridge = np.array([0., s*.004, long+.12])
        for a, b in zip(p, np.roll(p, -1, 0)):
            t = np.array([ridge, a, b])
            kit.flat(mesh, t if np.cross(a-ridge, b-ridge)[1]*s > 0. else t[::-1], steel, 'iron', .38)
    return mesh


def buckler(rng, r=.17):
    """A small round shield, hung by its grip. Its face looks along negative y."""
    mesh = Mesh()
    hide = kit.paint([.115, .062, .035], rng, 1, .1, .03)[0]
    kit.turned(mesh, [0., 0., 0.], [(r, 0.), (r, .012), (.055, .020)], hide, 'hide', 28, .6)
    kit.turned(mesh, [0., 0., 0.], [(r+.003, -.002), (r+.004, .015), (r-.012, .016)], street.IRON, 'iron', 28, .55)
    kit.turned(mesh, [0., 0., .018], [(.062, 0.), (.060, .006), (.045, .034), (.022, .048), (0., .052)], [.22, .22, .21],
               'iron', 20, .42, soft=True)
    a = np.arange(10)*2*np.pi/10
    made.nails(mesh, np.stack([.75*r*np.cos(a), .75*r*np.sin(a), 0*a+.0175], 1), UP, rng, .006)
    v, _ = mesh.arrays()
    for y, z in ((1, 2), (4, 5)):
        v[:, y], v[:, z] = -v[:, z].copy(), v[:, y].copy()
    return mesh


def worn(p, ways, wide=.42):
    """How much feet have gone over a point of the floor, up to one."""
    best = np.zeros(len(p))
    for line, much in ways:
        q = np.asarray(line, float)
        for a, b in zip(q[:-1], q[1:]):
            d = b-a
            t = np.clip((p-a)@d/(d@d), 0., 1.)
            far = np.hypot(*(p-a-t[:, None]*d).T)
            best = np.maximum(best, much*np.exp(-(far/wide)**2))
    return best


def inn(h):
    """The inn: ale and beds, a fire and a table. No inventory of an English
    inn of the time is known, so the hall follows the halls of two London
    traders and of York, and what is told of guests and their goods."""
    r = Room(h, 'inn', h.FLOOR, 'Inn')
    rng, d, f = h.rng, h.deep, h.fire
    m, z = r.mesh, h.FLOOR
    wall = d-.19

    # a short screen keeps the draught of the door from the nearest seats
    r.put(made.screen(rng, .62, 1.86), (2.63, .51), (1., 0.), half=(.32, .05))
    m.join(made.leaning(made.broom(rng), [2.86, .42, z], [2.70, .34, z+1.5]))
    tables(r, wall)
    hearth(r)
    ale(r)

    # water for the hands before one sits down
    for a, b, thick in (([.19, 4.72, 1.62], [.47, 4.72, 1.62], .008), ([.19, 4.72, 1.42], [.40, 4.72, 1.61], .006)):
        kit.rods(m, [np.array(a)+UP*z], [np.array(b)+UP*z], thick, made.IRON, 'iron', 8, .6)
    r.small(wares.laver, (.44, 4.72), .5*np.pi, 1.615)
    r.put(made.stand(rng, .74, .42, 'ash'), (.46, 4.72), half=(.22, .22))
    r.small(wares.basin, (.46, 4.72), 0., .741)
    r.put(made.rail(rng, .52), (.19, 5.42), (1., 0.), 1.36)
    r.put(wares.towel(rng, .34), (.29, 5.42), (1., 0.), 1.372)

    back_wall(r, wall)
    street_wall(r)

    # under the ties: food in the smoke, and light over the tables
    beam = h.eaves-.06-.135
    over = beam-z+.02
    for y, make, how in ((5.92, wares.flitch, {}), (5.60, wares.onions, {}), (5.32, wares.flitch, dict(long=.50, wide=.23)),
                         (4.98, wares.herbs, {}), (4.72, wares.herbs, {})):
        r.small(make, (h.posts[2]+rng.normal(0., .02), y), .5*np.pi+rng.normal(0., .3), over, **how)
    r.small(wares.stockfish, (h.posts[1], 1.35), .5*np.pi, over-.01)
    r.small(wares.herbs, (h.posts[1], 1.85), 0., over, tone=(.17, .14, .07))
    r.small(wares.branch, (h.posts[2], 1.62), 0., over, drop=.62)
    # nobody burns a candle beside such a fire, so this one waits for whoever goes out
    r.lamp((h.posts[1]-.02, 4.95, z+2.02), (0., 1.), beam+.02, lit=False)
    r.small(wares.sconce, (9.62, .21), np.pi, 1.55)
    r.small(wares.sconce, (.21, 6.02), .5*np.pi, 1.70)

    chamber(r)
    strew(r)
    r.done()
    use(h)


def tables(r, wall):
    """The long table, eaten at, and a small one in the light of the window
    for a game."""
    rng, m, z, d = r.rng, r.mesh, r.floor, r.h.deep
    r.put(made.table(rng, 2.7, .76), (2.35, d-1.42), half=(1.22, .19))
    r.put(wares.tablecloth(rng, 2.05, .76), (2.12, d-1.42), lift=.762)
    meal(r, (2.35, d-1.42), 2.3, .7665, [(-.75, 1.), (.05, 1.), (.62, -1.), (-.42, -1.)])
    # where it is bare somebody has spilled his ale
    stain(m, [3.42, d-1.30, z+.7605], .10, [.075, .042, .018], rng, .16)
    r.small(wares.cup, (3.40, d-1.55), 0., .7605)
    wares.mug_marks(m, [3.36, d-1.45, z+.760], rng, 4, .22)
    r.bench('table', made.form(rng, 2.45, legs='boarded', top='old oak'), (2.35, d-.40), (0., -1.), .432, (-.55, .55))
    r.put(wares.banker(rng, 2.0, .27, tone=wares.DYES[3]), (2.3, d-.40), lift=.432)
    r.put(wares.cushion(rng, tone=wares.DYES[1]), (1.32, d-.39), lift=.440)
    r.bench('table-front', made.form(rng, 2.2, top='ash'), (2.22, d-2.43), (0., 1.), .43, (-.5, .5))
    r.put(wares.wall_cloth(rng, 2.7, 1.30), (2.30, wall-.045), lift=2.10)
    # the chair of the host at its end
    r.put(made.chair(rng), (4.42, d-1.42), (-1., 0.))
    r.place('chair', (4.36, d-1.42), (-1., 0.), .435)
    r.put(wares.cushion(rng, .36, wares.DYES[2]), (4.42, d-1.42), (-1., 0.), .433)

    r.put(made.table(rng, 1.6, .68, legs='frame', top='elm', boards=3), (8.75, 1.0), half=(.66, .24))
    r.small(wares.tables, (8.62, 1.02), .07, .7605)
    street.pot(m, np.array([9.22, .92, z+.7605]), .072, rng, 'jug', 'olive')
    r.small(wares.cup, (9.10, 1.17), 0., .7605, kind='clay')
    r.small(wares.cup, (8.22, 1.20), 0., .7605)
    r.small(wares.pricket, (9.38, 1.10), 0., .7605, high=.16, light=.03)
    wares.merels(m, [8.12, .86, z+.7603], .085, rng, .1)
    wares.mug_marks(m, [8.9, 1.05, z+.760], rng, 6, .5)
    r.bench('window', made.form(rng, 1.45, top='oak'), (8.70, 1.98), (0., -1.), .43, (0.,))
    r.put(made.stool(rng, .41, 'log', 'elm'), (7.42, 1.0), (1., 0.))
    r.place('stool-window', (7.42, 1.0), (1., 0.), .408, edge=.115)


def hearth(r):
    """The settle, stools and what is used at the fire."""
    rng, m, z, f = r.rng, r.mesh, r.floor, r.h.fire
    r.bench('settle', made.settle(rng, 1.7), f+[1.87, .0], (-1., 0.), .43, (-.40, .40), deep=.40, half=(.88, .18))
    r.put(wares.banker(rng, 1.45, .37, .10, tone=wares.DYES[0], stripes=False), f+[1.87, 0.], (-1., 0.), .432)
    # somebody dries his blanket over its back
    r.put(wares.towel(rng, .78, (.62, .46), .052, dye=wares.DYES[7]), f+[2.12, -.32], (-1., 0.), 1.205)
    r.put(made.stand(rng, .47, .36), (7.42, 4.33), half=(.18, .18))
    street.pot(m, np.array([7.40, 4.36, z+.471]), .078, rng, 'jug', 'green')
    r.small(wares.cup, (7.47, 4.23), 0., .471)
    for k, (kind, at, front) in enumerate((('round', [-.35, -1.42], (0., 1.)), ('square', [.25, 1.40], (0., -1.)))):
        r.put(made.stool(rng, .40, kind), f+at, front)
        r.place(f'stool-{k+1}', f+at, front, .40, edge=.135)
    r.small(wares.trivet, f+[.34, -.24], .3, .055)
    r.small(wares.skillet, f+[.34, -.24], -.6, .175)
    r.small(wares.tongs, f+[-.55, -.92], .12)
    r.small(wares.bellows, f+[.95, .86], 2.3)
    r.put(wares.curfew(rng), f+[-.98, .93], half=(.2, .2))
    street.pot(m, np.array([*(f+[-.42, .40]), z+.05]), .070, rng, 'pan', 'red')
    for k in range(3):
        at = np.array([*(f+[-.98+rng.normal(0., .05), -.35+.13*k]), z+.045])
        made.billet(m, at, unit([1., rng.normal(0., .3), .03]), .045, .5, rng)


def ale(r):
    """Two casks on their stand, what is drawn from them, and who owes for it.
    Behind the open door stand oats for the horses."""
    rng, m, z, h = r.rng, r.mesh, r.floor, r.h
    for y, long, size in ((2.50, .82, .285), (3.38, .70, .265)):
        at = np.array([.66, y, z+.16+size])
        market.lying(m, at, rng, long, size, X)
        o = at+[.5*long-.02, 0., -.62*size]
        kit.rods(m, [o], [o+X*.10-UP*.012], .013, made.WOODS['ash'], 'timber', 9)
        kit.rods(m, [o+[.072, 0., -.01]], [o+[.072, 0., .052]], .0075, made.WOODS['ash'], 'timber', 8, tip=1.3)
        r.small(wares.basin, (at[0]+.5*long+.10, y), 0., .002, wide=.13, tone=np.array([.24, .15, .09]))
        stain(m, [at[0]+.5*long+.16, y+.05, z+.012], .20, [.050, .036, .024], rng, .42)
    dark = made.WOODS['old oak']
    for s in (.40, .98):
        for y in (2.2, 3.7):
            board(m, [s, y, z], [s, y, z+.12], .09, .09, dark, rng, up=X)
        board(m, [s, 1.95, z+.13], [s, 3.92, z+.13], .10, .09, dark, rng, worn=.2)
    h.shut.append(((.15, 1.95), (1.14, 3.92)))
    r.put(made.shelf(rng, 2.0, .25), (.19, 2.95), (1., 0.), 1.47)
    for k, y in enumerate(np.linspace(2.08, 3.84, 9)+rng.normal(0., .02, 9)):
        at = np.array([.315+rng.normal(0., .012), y, z+1.4705])
        if k in (0, 1, 5, 7):
            street.pot(m, at, rng.uniform(.062, .085), rng, 'jug')
        elif k in (3, 8):
            for i in range(3):
                market.bowl(m, at+UP*i*.020, rng, .083-.004*i)
        else:
            r.small(wares.cup, at, 0., 1.4705, kind='clay' if k == 6 else 'timber', high=.095, r=.040)
    r.small(wares.tallies, (.215, 1.80), .5*np.pi, 1.62)
    kit.rods(m, [[.19, 4.0, z+1.50]], [[.26, 4.0, z+1.51]], .005, made.IRON, 'iron', 6, .6)
    r.put(wares.towel(rng, .30, (.42, .36), .008), (.245, 4.0), (1., 0.), 1.505)
    r.put(made.tub(rng, .34, .20, .24, water=[.05, .046, .036]), (.47, 4.18), half=(.22, .22))
    street.sack(m, np.array([.55, .55, z]), rng, .30)
    street.sack(m, np.array([.52, 1.12, z]), rng, .27)
    h.shut.append(((.2, .2), (.88, 1.45)))


def back_wall(r, wall):
    """Cups and bread behind doors, dry wood with its block and hatchet, and
    the ladder to the hay over the chamber."""
    rng, m, z, h = r.rng, r.mesh, r.floor, r.h
    r.put(made.aumbry(rng), (5.62, wall-.24), half=(.56, .24))
    high = 1.3205
    r.small(wares.dish, (5.36, wall-.24), 0., high, r=.15)
    r.small(wares.dish, (5.36, wall-.24), 1., high+.014, r=.14)
    street.pot(m, np.array([5.72, wall-.20, z+high]), .105, rng, 'jug', 'green')
    r.small(wares.pricket, (5.97, wall-.27), 0., high, high=.26, light=.09)

    r.put(made.billets(rng, .60, 1.05, .62), (8.35, wall-.33), half=(.53, .32))
    at = np.array([7.42, wall-.32, z])
    kit.turned(m, at, [(.19, 0.), (.185, .20), (.178, .30), (.170, .315)], [.150, .118, .085], 'bark', 24, .9, wobble=.03)
    kit.turned(m, at+UP*.315, [(.172, 0.), (0., 0.)], [.33, .24, .15], 'endgrain', 24, .85, wobble=.03)
    hatchet = Mesh()
    leg(hatchet, [0., 0., 0.], [0., 0., .46], .014, made.WOODS['ash'], rng, tip=1.05)
    kit.beams(hatchet, [[-.03, 0., .02]], [[.115, 0., .015]], .012, .075, [.17, .168, .162], rng, cuts=2, edge=.003, kind='iron',
              rough=.5)
    m.join(made.leaning(hatchet, at+[0., .02, .33], at+[.30, -.10, .62]))
    at = np.array([9.08, wall-.27, z])
    m.join(street.basket(rng, .30, .22).placed(at, (1., 0.)))
    a = rng.uniform(0., 6.28, 26)
    way = np.stack([np.cos(a), np.sin(a), 0*a], 1)
    foot = at+UP*.12+way*rng.uniform(0., .13, (26, 1))
    kit.rods(m, foot, foot+way*.10+UP*rng.uniform(.18, .36, (26, 1)), rng.uniform(.003, .007, 26), [.19, .135, .085], 'bark', 5)
    h.shut.append(((7.22, wall-.53), (9.32, wall)))
    m.join(made.ladder(rng, [9.50, 5.05, z], [h.across-.14, 5.05, z+2.95]))
    h.shut.append(((9.42, 4.82), (h.across, 5.28)))


def street_wall(r):
    """What guests have hung up and put down near the door, and between the
    windows the weapons that the host keeps for them."""
    rng, m, z = r.rng, r.mesh, r.floor
    cloak = lambda *how, **more: wares.cloak(rng, *how, **more)
    hang_up(r, made.pegs(rng, 1.32, 4), (3.42, .19), (0., 1.), 1.62,
            (cloak(rng.uniform(1.0, 1.2), .46), wares.scrip(rng), cloak(rng.uniform(1.0, 1.2), .48), None))
    r.put(made.chest(rng, 1.15, .44, .50, 'boarded', 'elm'), (3.52, .46), (0., 1.), half=(.6, .25))
    r.small(wares.bundle, (3.30, .45), .2, .502)
    r.small(wares.hat, (3.80, .47), .4, .500)
    r.small(wares.boots, (4.28, .52), 2.8)

    r.put(made.chest(rng, 1.05, .50, .56, 'bound'), (6.62, .49), (0., 1.), half=(.55, .27))
    r.put(wares.saddlebags(rng), (6.86, .60), (1., 0.), .588)
    hang_up(r, made.pegs(rng, 1.05, 3, 'old oak'), (6.55, .19), (0., 1.), 1.58,
            (None, buckler(rng), cloak(.92, .40, wares.DYES[4], hood=False)))
    for k, (long, head) in enumerate(((1.98, 'bill'), (2.10, 'spear'))):
        m.join(made.leaning(spear(rng, long, head), [7.28+.10*k, .42+.05*k, z], [7.20+.12*k, .22, z+1.9]))


def chamber(r):
    """Beds for whoever pays: the good one for two by the door, with a cloth
    at its head, and two plain ones, one of which somebody has just left. Each
    has a metre of floor before it."""
    h, rng, m, z, d = r.h, r.rng, r.mesh, r.floor, r.h.deep
    x0, x1 = h.across+.12, h.wide-.19
    x = x1-1.17
    r.bed('bed-1', (x0+1.17, d-1.08), (0., -1.), wide=1.38, head=1.18, foot=.58, cover=wares.DYES[1], tone='old oak')
    r.bed('bed-2', (x, 2.84), (0., 1.), head=.78, foot=.44, cover=wares.DYES[5], tone='elm')
    r.bed('bed-3', (x, .80), (0., 1.), head=.86, foot=.42, cover=wares.DYES[7], tone='ash', state='slept')
    r.put(wares.wall_cloth(rng, 1.42, .92, (.070, .100, .155), 'stars', 6), (x0+.03, d-.92), (1., 0.), 2.12)
    # a chest that serves as a table, with water and a light
    r.put(made.chest(rng, .98, .44, .54, 'clamped'), (x0+.27, .74), (1., 0.), half=(.51, .24))
    r.small(wares.basin, (x0+.26, .97), 0., .5405, wide=.165, tone=[.24, .15, .09])
    street.pot(m, np.array([x0+.22, .62, z+.5405]), .088, rng, 'jug', 'buff')
    r.small(wares.pricket, (x0+.33, .40), 0., .5405, high=.15, light=.045)
    r.put(made.rail(rng, .50, tone='oak'), (x0, .76), (1., 0.), 1.32)
    r.put(wares.towel(rng, .33, (.40, .46)), (x0+.10, .76), (1., 0.), 1.332)
    # something beside each head
    r.put(made.stool(rng, .42, 'round', 'elm'), (x1-.22, 3.58), (-1., 0.), half=(.16, .16))
    r.small(wares.pricket, (x1-.25, 3.63), 0., .4205, high=.13, light=.07)
    r.small(wares.cup, (x1-.16, 3.50), 0., .4205)
    r.put(made.stand(rng, .40, .30, 'oak'), (x1-.20, 1.55), half=(.16, .16))
    r.small(wares.cup, (x1-.18, 1.53), 0., .401, kind='clay')
    # what the guests have with them
    cloak = lambda *how, **more: wares.cloak(rng, *how, **more)
    hang_up(r, made.pegs(rng, 1.30, 5, 'ash'), (x0, 2.45), (1., 0.), 1.60,
            (cloak(1.18, .42, wares.DYES[6], hood=False), None, wares.scrip(rng), cloak(1.05, .42, wares.DYES[0]), None))
    r.put(wares.saddlebags(rng, (.14, .085, .048)), (x+.98, 2.80), (1., 0.), .455)
    r.small(wares.boots, (x-.78, 3.56), 1.7)
    r.small(wares.boots, (x-.55, 1.52), 1.2, tone=(.13, .085, .050), high=.13)
    street.pot(m, np.array([x+.42, 1.44, z]), .115, rng, 'pan', 'grey')
    # the guest of the good bed has a chest to himself, and a mat for his feet
    r.put(made.chest(rng, .84, .42, .46, 'bound', 'oak'), (x1-.24, d-.72), (-1., 0.), half=(.44, .23))
    r.small(wares.bundle, (x1-.26, d-.80), 1.4, .462, size=(.36, .24, .17), tone=(.20, .13, .08))
    mat(m, [x0+1.15, d-1.92, z], 1.15, .42, rng)
    m.join(made.leaning(made.broom(rng, 1.3), [x1-.10, d-.30, z], [x1-.02, d-.24, z+1.4]))
    r.lamp((x0+.16, d-1.80, z+1.93), (0., 1.), h.eaves-.245)


def mat(mesh, at, long, wide, rng):
    """Plaits of straw sewn side by side."""
    n = int(wide/.045)
    t = np.linspace(-.5, .5, 22)
    for k in range(n):
        y = (k+.5)/n*wide-.5*wide
        p = np.stack([t*long+rng.normal(0., .006), y+.003*np.sin(t*9.+k), .010+.003*np.sin(t*60.+k*2.)], 1)
        tube(mesh, p+np.asarray(at), .0235, kit.paint([.34, .265, .125], rng, 1, .1, .03)[0], 'straw', 7, .8, squash=.42, rng=rng)


def strew(r):
    """Rushes over the floor: deep by the walls and under the tables, thin
    where people go, none near the fire."""
    h, rng = r.h, r.rng
    d, x = h.deep, h.across
    k = 21000
    p = np.stack([rng.uniform(.24, h.wide-.24, k), rng.uniform(.24, d-.24, k)], 1)
    q = np.concatenate([p, np.zeros((k, 1))], 1)+h.shift
    patch = noise(q, .75, 71)*.6+noise(q, .22, 72)*.4
    much = smooth((patch-.36)/.30)*(1.-.93*np.minimum(worn(p, h.ways(), .50), 1.))
    edge = np.minimum(np.minimum(p[:, 1], d-p[:, 1]), np.minimum(np.minimum(p[:, 0], h.wide-p[:, 0]), abs(p[:, 0]-x)))
    much = np.clip(much+.45*np.exp(-edge/.35), 0., 1.)
    far = np.hypot(*(p-h.fire).T)
    much *= smooth((far-1.05)/.7)
    # none in the wall between the rooms, nor where the door swings
    much *= abs(p[:, 0]-x) > .16
    much *= ~((p[:, 0] > 1.15) & (p[:, 0] < 2.55) & (p[:, 1] < 1.5))
    wares.rushes(r.mesh, p[rng.random(k) < .62*much], rng, h.level, fresh=.10)
    on = lambda p, up: np.concatenate([p, h.level(p[:, 0], p[:, 1])[:, None]+up], 1)
    # chaff and what is broken small
    k = 2600
    p = np.stack([rng.uniform(.3, h.wide-.3, k), rng.uniform(.3, d-.3, k)], 1)
    p = p[(np.hypot(*(p-h.fire).T) > .95) & (abs(p[:, 0]-x) > .2)]
    street.lumps(r.mesh, on(p, .0015), rng.uniform(.0015, .0045, len(p)), kit.paint([.24, .185, .10], rng, len(p), .35, .06), rng,
                 .4, 'plain')
    # ash that has been trodden out of the hearth, and cinders
    k = 260
    a, far = rng.uniform(0., 6.28, k), .85+np.abs(rng.normal(0., .28, k))
    p = h.fire+np.stack([far*np.cos(a), .92*far*np.sin(a)], 1)
    tone = np.where(rng.random((k, 1)) < .6, [.030, .026, .024], [.24, .225, .205])
    street.lumps(r.mesh, on(p, .002), rng.uniform(.003, .010, k), tone, rng, .55, 'plain')


def use(h):
    """What a generation of guests has done to walls and posts: grease where
    backs lean, a dark band where hands take hold, scuffs above the floor."""
    v, _ = h.mesh.arrays()
    kinds = [kit.KIND[k] for k in ('render', 'plaster', 'timber', 'limewash')]
    p = v[:, :3]
    d, x, z = h.deep, h.across, h.FLOOR
    near = lambda q: abs(q) < .13
    wall = near(p[:, 1]-.13) | near(p[:, 1]-d+.13) | near(p[:, 0]-.13) | near(p[:, 0]-h.wide+.13) | near(p[:, 0]-x)
    wall &= np.isin(v[:, 12].astype(int), kinds) & (p[:, 2] > z-.02) & (p[:, 2] < z+2.2)
    wall &= (p[:, 1] > .06) & (p[:, 1] < d-.06) & (p[:, 0] > .06) & (p[:, 0] < h.wide-.06)
    ids = np.where(wall)[0]
    q, rgb = p[ids].astype(float), v[ids, 6:9].astype(float)
    high, at = q[:, 2]-z, q+h.shift
    cloud, spot, run = noise(at, .55, 65), noise(at, .12, 66), noise(at*[1., 1., .12], .09, 67)
    scuff = smooth(1.15-high/(.16+.32*cloud))*(.35+.65*spot)
    rgb += (.62*scuff)[:, None]*(np.array([.105, .080, .055])-rgb)
    lean = np.exp(-((high-.98)/.26)**2)*smooth((cloud-.36)/.3)
    rgb *= 1.-lean[:, None]*[.34, .39, .46]
    for px, py in ((x, 3.45), (x, 4.45), (2.36, .13), (1.30, .13)):
        hand = np.exp(-((q[:, 0]-px)**2+(q[:, 1]-py)**2)/.17**2-((high-1.15)/.33)**2)
        rgb *= 1.-hand[:, None]*[.45, .50, .56]
    drips = smooth((run-.70)/.14)*smooth((2.1-high)/1.2)*smooth(high/.5)
    rgb *= (1.-.16*drips)[:, None]
    v[ids, 6:9] = np.clip(rgb, .004, .95)
