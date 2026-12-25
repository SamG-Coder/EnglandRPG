"""What stood and hung in the parish church of Wharram, as an annex to the
finished village.

    python tools/city/village_church.py [OUT.json] [VILLAGE]

The church itself, its altars, font, screen and chest are the village's. Here
come the paint on its walls, the rood, the images, what the parish had to find
for the service, the lights, and the traces of those who use them. Local axes:
x to the altar, y to its left hand, z up. docs/history/rooms.md says what is
evidence and what is a guess."""
import sys
from math import cos, radians, sin

import numpy as np

import annex
import carve
import fresco
import furniture as made
import kit
import mural
import scenes
import street
import wares
from furniture import X, Y, leg, tube
from kit import UP, Mesh, unit
from mural import BLACK, GREY, RED, WHITE, YELLOW
from weather import noise, smooth

ORIGIN, TURN = np.array([-47., -224.2, -13.10]), radians(-16.5)
FLOOR = .038                     # the flags over the zero of the church
WAX, LATTEN = np.array([.50, .41, .23]), np.array([.34, .235, .085])
STONE, LEAD = np.array([.40, .345, .265]), np.array([.13, .135, .14])


def facing(front):
    return np.array([-front[1], front[0]], float)


class Church:
    def __init__(self, village, seed=1368):
        self.village = village
        self.rng = np.random.default_rng([seed, 11, 11])
        self.site = annex.Annex(village)
        v, self.faces = village.part("St Martin's | Renders and reveals", True)
        c, s = cos(TURN), sin(TURN)
        here = lambda d: np.stack([c*d[:, 0]+s*d[:, 1], -s*d[:, 0]+c*d[:, 1], d[:, 2]], 1)
        self.plaster = here(v[:, :3]-ORIGIN)
        self.looks = np.concatenate([here(v[:, 4:7]), v[:, 12:14]*village.maps['limewash']['metres'], v[:, 8:11]], 1)
        self.along = np.array([c, s])
        self.mesh = Mesh()

    def there(self, p):
        """From the church into the world."""
        p = np.asarray(p, float)
        d = p[..., :1]*self.along+p[..., 1:2]*np.array([-self.along[1], self.along[0]])
        return np.concatenate([d+ORIGIN[:2], p[..., 2:]+ORIGIN[2]], -1) if p.shape[-1] == 3 else d+ORIGIN[:2]

    def close(self, name):
        """What has been made since the last call becomes a part of its own."""
        self.site.part(name, self.mesh.placed(ORIGIN, self.along))
        self.mesh = Mesh()

    def put(self, piece, at, front=(0., -1.), lift=0., half=None):
        along = facing(front)
        self.mesh.join(piece.placed([*at[:2], FLOOR+lift], along))
        if half is not None:
            a, b = along*half[0], np.array([-along[1], along[0]])*half[1]
            c = np.asarray(at[:2], float)
            self.site.block([self.there(p) for p in (c-a-b, c+a-b, c+a+b, c-a+b)])

    def small(self, make, at, turn=0., lift=0., **how):
        self.mesh.join(make(self.rng, **how).placed([*at[:2], FLOOR+lift], (np.cos(turn), np.sin(turn))))

    def painted(self, name, picture, wall):
        """A painted wall with its chart."""
        self.site.part(f'Church rooms | Painting, {name}', picture.sheet().placed(ORIGIN, self.along), chart=name)
        self.site.chart(name, picture.finish(self.village.plaster('limewash', wall, picture.texel)))

    def wall(self, origin, along, normal, size, **how):
        return mural.Wall(self.plaster, self.faces, origin, along, normal, size, looks=self.looks, **how)


def judgement(c):
    """The Doom over the arch of the chancel."""
    wall = c.wall((2.80, 3.54, 0.), -Y, -X, (7.08, 7.))
    m = fresco.Fresco(wall, c.rng, (-.02, 2.16), (7.10, 6.20), .004, .09)
    scenes.doom(m, 3.54, 3.31, 1.95, 5.26, (0., 7.08), 2.17, 6.18)
    return m, wall


def ford(c):
    """Saint Christopher, opposite the south door."""
    wall = c.wall((-12.2, 3.60, 0.), X, -Y, (15., 6.))
    m = fresco.Fresco(wall, c.rng, (1.42, .82), (3.42, 4.22), .003, .09)
    scenes.christopher(m.frame((2.42, .92), .90))
    return m, wall


def paint(c):
    """The walls. What is oldest is faintest: lines of squared stones with
    flowers from the time of the aisles. The figures are of living memory. The
    church is in use and kept, so little has come off but by the damp floor."""
    m, rng = c.mesh, c.rng
    brush = lambda wall, age, low=0.: mural.Mural(m, wall, rng, age, low)
    old = .42

    # over the arch of the chancel, where all who stand in the nave look
    picture, wall = judgement(c)
    c.painted('doom', picture, wall)
    b = brush(wall, .34, 1.3)
    for x in ((.05, 1.85), (5.24, 7.03)):
        b.scroll(x, 1.92, .21)
        b.stones(x, (.95, 1.90), .44, .235)

    # opposite the south door and beside that to the north
    picture, north = ford(c)
    c.painted('christopher', picture, north)
    b = brush(north, old)
    b.stones((.12, 5.9), (4.46, 5.62), .52, .29, line=.009)
    b.cross((5.18, 2.35), .125)
    south = c.wall((2.77, -3.60, 0.), -X, Y, (15., 6.))
    b = brush(south, old)
    b.stones((.05, 14.8), (4.18, 5.60), .52, .29, line=.009)
    b.scroll((.05, 14.8), 3.92, .20)
    for x in (13.4,):
        b.cross((x, 2.30), .125)

    # the chancel is the parson's and has been painted later than the nave
    for origin, along, normal in (((3.80, 3.23, 0.), X, -Y), ((10.2, -3.23, 0.), -X, Y)):
        b = brush(c.wall(origin, along, normal, (6.4, 5.6)), .26, .9)
        b.stones((.08, 6.3), (3.70, 5.10), .46, .255)
        b.scroll((.08, 6.3), 1.26, .19, leaf=GREY*1.2)
        b.cross((3.05, 2.45), .12)
    apse = mural.Round(c.plaster, c.faces, (10.2, 0., 0.), 3.18, .5*np.pi, (3.18*np.pi, 5.4), reach=.12)
    b = brush(apse, .22, .7)
    b.stones((.15, 9.85), (1.62, 5.10), .46, .255)
    b.scroll((.15, 9.85), 1.38, .19)
    hangings(b, (.15, 9.85), .34, 1.36)

    # a cross where the bishop's thumb has been, in each aisle
    for origin, along, normal, size, x in (((2.8, -6.90, 0.), -X, Y, (15., 3.4), 3.0), ((-6.6, 7.40, 0.), X, -Y, (9.4, 3.6), 4.6)):
        b = brush(c.wall(origin, along, normal, size), .3)
        b.cross((x, 2.05), .12)
    east = c.wall((2.80, 7.36, 0.), -Y, -X, (3.8, 5.0))
    b = brush(east, .26, .8)
    b.stones((.12, 2.75), (2.86, 4.30), .44, .25)
    b.scroll((.12, 2.75), 1.02, .18, leaf=GREY*1.2)
    c.close("Church rooms | Paint on the walls")


def hangings(b, x, low, high):
    """Curtains painted on the lowest part of a wall, hung from loops."""
    wide = .62
    b.line([(x[0], high), (x[1], high)], RED, .016, soft=False)
    for k, q in enumerate(np.arange(x[0], x[1]-.5*wide, wide)):
        a = np.linspace(0., 1., 7)
        swag = np.stack([q+a*wide, high-.02-.19*np.sin(np.pi*a)], 1)
        for lift, rgb, w in ((0., YELLOW, .030), (-.045, RED, .012)):
            b.line(swag+[0., lift], rgb, w)
        for s in np.linspace(.12, .88, 5):
            top = high-.07-.19*np.sin(np.pi*s)
            sway = .03*np.sin(6.*s+k)
            b.line([(q+s*wide, top), (q+s*wide+sway, .5*(top+low)), (q+s*wide-.4*sway, low)], RED if k % 2 else GREY, .009, taper=True)
        b.line([(q, high-.03), (q+.01, .5*(low+high)), (q, low)], RED, .012)


def taper(rng, high=.16, r=.009, burnt=True):
    """A candle of wax on a spike, where the altars have theirs."""
    mesh = Mesh()
    kit.turned(mesh, (0., 0., 0.), [(.030, .004), (.032, .010), (.020, .008), (.005, .012), (.0035, .055)], made.IRON, 'iron', 12, .6)
    wares.candle(mesh, [0., 0., .030], rng, high, r, WAX, burnt)
    return mesh


def rood(c):
    """Christ between his mother and John on the beam, and the parish's
    candles at their feet. The cross itself is the village's."""
    rng = c.rng
    west, top = (-1., 0.), 2.955
    figure = carve.christ(rng, .80)
    c.mesh.join(figure.placed([3.098, 0., 3.722], facing(west)))
    for piece, y in ((carve.mary(rng, .77), .80), (carve.john(rng, .77), -.80)):
        c.mesh.join(piece.placed([3.165, y, top+.035], facing(west)))
        kit.boxes(c.mesh, [[3.165, y, top+.018]], [.098, .135, .018], made.WOODS['old oak'], rng, kind='timber')
    c.close('Church rooms | Rood')
    for y, high in ((-1.40, .13), (-.42, .07), (.38, .17), (1.34, .045), (-1.12, .10)):
        c.mesh.join(taper(rng, high).placed([3.10, y, top], (1., 0.)))


def corbel(rng, deep=.24, wide=.30, high=.30):
    """A bracket of stone, its flat top at zero and the wall at y zero."""
    mesh = Mesh()
    kit.boxes(mesh, [[0., -.5*deep, -.035]], [.5*wide, .5*deep, .035], STONE, rng, kind='ashlar', bevel=.008)
    n = 7
    for k in range(n):
        t = (k+.5)/n
        f = np.cos(t*.5*np.pi)**.8
        kit.boxes(mesh, [[0., -.42*deep*f, -.07-t*(high-.07)]], [.42*wide*f+.02, .42*deep*f+.005, .5*(high-.07)/n+.003],
                  STONE*(.95+.05*t), rng, kind='ashlar', bevel=.006)
    return mesh


def herse(rng, wide=.62, high=.92, many=7):
    """An iron stand with a row of spikes for the candles that people bring."""
    mesh = Mesh()
    leg_ = lambda a, b, r: kit.rods(mesh, [a], [b], r, made.IRON, 'iron', 7, .6)
    for s in (-1., 1.):
        leg_([s*.5*wide, 0., high], [s*.44*wide, 0., .28], .009)
        for y in (-1., 1.):
            tube(mesh, [[s*.44*wide, 0., .30], [s*.45*wide, y*.10, .12], [s*.46*wide, y*.17, .008]], .008, made.IRON, 'iron', 7, .6)
    leg_([-.44*wide, 0., .34], [.44*wide, 0., .34], .007)
    kit.boxes(mesh, [[0., 0., high]], [.5*wide+.02, .045, .004], made.IRON, rng, kind='iron', bevel=.002, rough=.6)
    kit.boxes(mesh, [[0., s*.045, high+.008] for s in (-1., 1.)], [.5*wide+.02, .002, .010], made.IRON, rng, kind='iron', bevel=.001,
              rough=.6)
    for k in range(many):
        x = (k-.5*(many-1))/many*wide
        kit.rods(mesh, [[x, 0., high]], [[x, 0., high+.045]], .0035, made.IRON, 'iron', 6, .6, tip=.3)
        if rng.random() < .75:
            wares.candle(mesh, [x, 0., high+.012], rng, float(rng.choice([.03, .05, .09, .14])), .0075, WAX*rng.uniform(.85, 1.05))
        street.lumps(mesh, [[x+rng.normal(0., .012), rng.normal(0., .015), high+.006]], np.array([.011]), WAX*.9, rng, .35, 'plain')
    return mesh


def offerings(rng):
    """Small limbs of wax and a string of beads that people have hung up,
    who were healed or hoped to be. The cord runs along x at zero."""
    mesh = Mesh()
    x = np.linspace(-.30, .30, 13)
    cord = np.stack([x, 0*x-.02, -.055*(1.-(x/.30)**2)], 1)
    kit.rods(mesh, cord[:-1], cord[1:], .0022, [.34, .28, .17], 'cord', 5)
    for q in (cord[0], cord[-1]):
        kit.rods(mesh, [q+Y*.03], [q-Y*.006], .004, made.IRON, 'iron', 6, .6)

    def limb(at, kind):
        down = lambda a, b, r, s: kit.rods(mesh, [a], [b], r, WAX*rng.uniform(.8, 1.), 'plain', 9, .45, tip=s)
        at = np.asarray(at, float)
        kit.rods(mesh, [at], [at-UP*.035], .0012, [.34, .28, .17], 'cord', 4)
        o = at-UP*.034
        if kind == 'leg':
            down(o, o-UP*.055, .011, .8)
            down(o-UP*.050, o-UP*.105, .0095, .62)
            down(o-UP*.103+Y*.004, o-UP*.108-Y*.026, .0065, .7)
        elif kind == 'arm':
            down(o, o-UP*.062, .0085, .75)
            down(o-UP*.060, o-UP*.080, .0070, 1.)
            for k in range(4):
                a = o-UP*.079+X*(k-1.5)*.0036
                down(a, a-UP*.020, .0020, .8)
        else:
            street.lumps(mesh, [o-UP*.024], np.array([.017]), WAX*.92, rng, 1.2, 'plain')
    for k, kind in ((2, 'leg'), (4, 'arm'), (6, 'leg'), (9, 'heart'), (10, 'arm')):
        limb(cord[k], kind)
    a = np.linspace(-.5*np.pi, 1.5*np.pi, 32)
    ring = np.stack([.045*np.cos(a)+cord[8][0], 0*a-.026, .075*np.sin(a)-.115], 1)
    big = np.where(np.arange(len(a)) % 10 == 5, .0062, .0042)
    street.lumps(mesh, ring, big, [.055, .038, .026], rng, .9, 'plain')
    return mesh


def images(c):
    """Saint Martin beside the high altar, the Virgin by the altar of the
    aisle, and what people have brought to them."""
    rng = c.rng
    a = radians(33.)
    front = -np.array([np.cos(a), np.sin(a)])
    foot = np.array([10.2, 0.])-front*3.165
    c.put(corbel(rng, .30, .34, .36), foot, front, 1.30)
    c.put(carve.bishop(rng, .98), foot+front*.155, front, 1.30)
    c.close('Church rooms | Saint Martin')
    side = facing(front)
    c.put(corbel(rng, .16, .13, .14), foot+side*.40, front, 1.28)
    c.mesh.join(taper(rng, .11, .011).placed([*(foot+side*.40+front*.085), FLOOR+1.28], (1., 0.)))

    at, west = np.array([2.765, 4.98]), (-1., 0.)
    c.put(corbel(rng, .25, .30, .30), at, west, 1.42)
    c.put(carve.virgin(rng, .74), at+[-.125, 0.], west, 1.42)
    c.close('Church rooms | Virgin')
    c.put(offerings(rng), at, west, 1.06)
    c.put(herse(rng), at+[-.33, .06], west, half=(.30, .13))
    # the last flowers of the year and some ears of the harvest in a jug
    jug = np.array([2.60, 4.70, FLOOR])
    street.pot(c.mesh, jug, .075, rng, 'jug', 'green')
    k = 26
    turn, far = rng.uniform(0., 6.28, k), rng.uniform(.02, .13, k)
    foot_ = jug+UP*.13+np.stack([.02*np.cos(turn), .02*np.sin(turn), 0*turn], 1)
    head = foot_+np.stack([far*np.cos(turn), far*np.sin(turn), rng.uniform(.13, .27, k)], 1)
    kit.rods(c.mesh, foot_, head, .0014, kit.paint([.12, .125, .045], rng, k, .3, .1), 'plain', 4)
    kinds = np.array([[.36, .27, .10], [.28, .07, .10], [.42, .39, .30], [.13, .08, .22]])[rng.integers(0, 4, k)]
    street.lumps(c.mesh, head, rng.uniform(.007, .014, k), kinds, rng, .8, 'plain')


def altar_cloth(rng, wide, high, ground, motif, step=.013):
    """A frontal of painted linen under a narrow band with a fringe. Nobody
    sees it from behind."""
    mesh = wares.wall_cloth(rng, wide, high, ground, motif, 7, step, rod=False, worn=.25, back=0)
    v, _ = mesh.arrays()
    v[:, 1] = (v[:, 1]+.045)*.45
    band = wares.wall_cloth(rng, wide+.02, .13, np.array([.30, .20, .075]), 'lozenges', 7, step, rod=False, worn=.25, back=0)
    b, _ = band.arrays()
    b[:, 1] = (b[:, 1]+.045)*.3-.020
    b[:, 2] += .012
    mesh.join(band)
    x = np.arange(-.5*wide, .5*wide, .011)
    p = np.stack([x, 0*x-.028, 0*x-.112], 1)
    kit.rods(mesh, p, p-UP*.032+np.stack([rng.normal(0., .002, len(x)), 0*x, 0*x], 1), .0022,
             np.where(np.arange(len(x))[:, None] % 6 < 3, carve.RED, carve.GOLD), 'plain', 4)
    return mesh


def altars(c):
    """Cloths before both altars, the pyx over the high one and what the
    priest has left on them."""
    rng, west = c.rng, (-1., 0.)
    c.put(altar_cloth(rng, 2.22, .90, (.050, .085, .060), 'stars'), (11.485, 0.), west, 1.035)
    c.put(altar_cloth(rng, 1.66, .80, (.255, .070, .045), 'birds'), (1.745, 5.94), west, .985)
    # the host hangs in a covered cup, let down on a cord
    at = np.array([11.80, 0., 2.52])
    kit.turned(c.mesh, at, [(0., .0), (.030, .004), (.034, .012), (.012, .022), (.014, .040), (.046, .062), (.050, .085), (.050, .090),
                            (.030, .118), (.008, .138), (.010, .148), (0., .156)], LATTEN, 'latten', 22, .35)
    kit.rods(c.mesh, [at+UP*.156], [at+UP*3.30], .0035, [.34, .28, .17], 'cord', 6)
    veil(c.mesh, at+UP*.150, rng)
    kit.beams(c.mesh, [[11.80, -2.75, 5.86]], [[11.80, 2.75, 5.86]], .09, .10, made.WOODS['old oak'], rng)
    # the cruets, the pax and a folded cloth at the south end
    z = 1.087-FLOOR
    c.small(wares.cup, (12.02, -.66), 0., z, high=.095, r=.026, tone=LEAD*1.5, kind='plain')
    c.small(wares.cup, (12.05, -.75), .4, z, high=.085, r=.026, tone=LEAD*1.4, kind='plain')
    c.small(wares.dish, (12.03, -.70), 0., z-.002, r=.085, tone=LEAD*1.6)
    kit.boxes(c.mesh, [[11.93, .62, 1.098]], [.055, .10, .009], [.61, .57, .47], rng, kind='linen', bevel=.006)
    kit.boxes(c.mesh, [[11.76, -.50, 1.094]], [.05, .036, .006], LATTEN, rng, kind='latten', bevel=.003, rough=.4)
    c.close('Church rooms | Altars')


def veil(mesh, at, rng):
    """A square of thin silk with weights at its corners, over the pyx."""
    n, m = 40, 14
    a, t = np.meshgrid(np.linspace(0., 2*np.pi, n), np.linspace(0., 1., m), indexing='ij')
    corner = .5+.5*np.cos(4.*a)
    far = .012+.075*smooth(t*1.6)+.018*t*np.sin(8.*a+.6)
    drop = .20*t*(.72+.42*corner)
    q = np.stack([far*np.cos(a), far*np.sin(a), .012-drop], -1)+at
    tone = np.broadcast_to(carve.RED*1.1, q.shape).copy()
    tone[t > .90] = carve.GOLD
    wares.cloth(mesh, q[:, ::-1], tone[:, ::-1], 'linen', .0012, .6)
    for k in range(4):
        b = k*.5*np.pi
        p = at+np.array([.095*np.cos(b), .095*np.sin(b), -.222])
        street.lumps(mesh, [p], np.array([.009]), LATTEN, rng, .8, 'latten')


def pole_cross(rng, high=2.05):
    """The cross that goes before a procession: latten on an ash staff."""
    mesh = Mesh()
    leg(mesh, [0., 0., 0.], [0., 0., high], .0155, made.WOODS['ash'], rng, swell=.03, tip=.9)
    top = np.array([0., 0., high])
    kit.turned(mesh, top-UP*.02, [(.020, 0.), (.024, .02), (.036, .045), (.038, .060), (.024, .080), (.014, .095), (.012, .12)], LATTEN,
               'latten', 16, .35)
    o = top+UP*.30
    kit.boxes(mesh, [o, o+UP*.035], [[.013, .006, .20], [.145, .006, .013]], LATTEN, rng, kind='latten', bevel=.003, rough=.35)
    for p in ([0., 0., .20], [.145, 0., .035], [-.145, 0., .035]):
        c = o+np.array(p)
        for d in ([.020, 0., 0.], [-.020, 0., 0.], [0., 0., .020], [0., 0., -.020]):
            kit.turned(mesh, c+np.array(d)-Y*.0, [(0., -.008), (.013, -.006), (.015, 0.), (.013, .006), (0., .008)], LATTEN*1.05, 'latten',
                       10, .35)
    street.lumps(mesh, [o+[0., -.012, .035]], np.array([.013]), [.16, .02, .02], rng, .7, 'glaze')
    return mesh


def banner(rng, ground, motif, high=2.45, wide=.58, drop=.92):
    """A painted cloth on a cross bar, carried round the fields in spring."""
    mesh = Mesh()
    leg(mesh, [0., 0., 0.], [0., 0., high], .015, made.wood('ash', rng), rng, swell=.03, tip=.9)
    leg(mesh, [-.5*wide-.03, -.022, high-.06], [.5*wide+.03, -.022, high-.06], .009, made.wood('ash', rng), rng, swell=.02, tip=1.)
    cloth = wares.wall_cloth(rng, wide, drop, ground, motif, 5, .017, rod=False)
    v, _ = cloth.arrays()
    x, z = v[:, 0], v[:, 2]
    # hung by its upper edge it gathers, and its lower end is cut into tails
    v[:, 1] = v[:, 1]*1.0+.020
    v[:, 2] = z+np.where(z < -.66*drop, (z+.66*drop)*(-.75*np.abs(np.cos(np.pi*x/wide*1.5))), 0.)
    mesh.join(cloth.placed([0., 0., high-.075], (1., 0.)))
    return mesh


def bier(c, at, front):
    """Poles with slats on low legs, on which everybody was carried out who
    died here, and its black cloth thrown over one end."""
    rng, mesh = c.rng, Mesh()
    tone = made.wood('old oak', rng)
    for s in (-1., 1.):
        made.board(mesh, [-1.32, s*.27, .47], [1.32, s*.27, .47], .055, .062, tone, rng, worn=.35)
        for x in (-.86, .86):
            made.board(mesh, [x, s*.27, 0.], [x*.985, s*.27, .45], .058, .050, tone, rng, up=Y, worn=.2)
        tube(mesh, [[-1.32, s*.27, .47], [-1.36, s*.27, .47]], .022, tone*.9, 'endgrain', 9)
    for x in (-.86, .86):
        made.board(mesh, [x, -.26, .20], [x, .26, .20], .045, .030, tone, rng, up=UP)
    for x in np.linspace(-.90, .90, 9):
        made.board(mesh, [x, -.27, .513], [x, .27, .513], rng.uniform(.085, .11), .018, made.wood('elm', rng), rng, worn=.5, soiled=.4)
    pall = wares.tablecloth(rng, .62, .60, (.27, .24), (.034, .030, .034))
    v, _ = pall.arrays()
    white = (np.abs(v[:, 0]-.03) < .032) | (np.abs(v[:, 1]+.04) < .032)
    v[white, 6:9] = np.array([.42, .38, .30])
    mesh.join(pall.placed([.56, 0., .524], (1., 0.)))
    c.put(mesh, at, front, half=(1.30, .27))


def service(c):
    """What the parish had to find for the service, where it is kept."""
    rng, m = c.rng, c.mesh
    # in the chancel: the cross in its foot, and the priest's linen on pegs
    foot = np.array([9.28, -2.62])
    kit.boxes(m, [[*foot, FLOOR+.055]], [.15, .15, .055], made.WOODS['old oak'], rng, kind='timber', bevel=.012)
    c.put(pole_cross(rng), foot, (-.35, .94))
    c.site.block([c.there(foot+d) for d in ([-.15, -.15], [.15, -.15], [.15, .15], [-.15, .15])])
    rail, tips = made.pegs(rng, 1.15, 4, 'old oak')
    at = np.array([4.62, 3.172])
    c.put(rail, at, (0., -1.), 1.66)
    robes = (wares.cloak(rng, 1.22, .50, np.array([.56, .53, .45]), hood=False), wares.cloak(rng, .92, .44, np.array([.52, .49, .41]), hood=False),
             None, wares.cloak(rng, 1.16, .46, carve.RED*.8, hood=False))
    for tip, robe in zip(tips, robes):
        if robe is not None:
            c.put(robe, at+np.array([-tip[0], tip[1]])*[-1., 1.], (0., -1.), 1.66+tip[2])
    c.put(made.chest(rng, 1.02, .42, .47, 'boarded', 'old oak'), (4.62, 2.90), (0., -1.), half=(.51, .21))
    c.small(censer, (4.30, 2.88), .4, .472)
    c.small(hand_bell, (4.86, 2.84), 0., .472)
    kit.boxes(m, [[4.62, 2.92, FLOOR+.486]], [.15, .11, .014], [.60, .555, .455], rng, kind='linen', bevel=.010)

    # the banners stand in the corner by the north door till Rogation week
    for at, lean, ground, motif in (([-6.32, 6.92], [-.12, .32], (.215, .060, .036), 'birds'), ([-5.98, 7.02], [.05, .25], (.060, .085, .130), 'stars')):
        piece = banner(rng, ground, motif)
        v, _ = piece.arrays()
        turn = np.array([.6, -.8])
        o = np.array([*at, FLOOR])
        high = v[:, 2].copy()
        p = v[:, :3]@np.array([[-turn[1], turn[0], 0.], [-turn[0], -turn[1], 0.], [0., 0., 1.]])
        v[:, 3:6] = v[:, 3:6]@np.array([[-turn[1], turn[0], 0.], [-turn[0], -turn[1], 0.], [0., 0., 1.]])
        p[:, :2] += (high/2.45)[:, None]*np.array(lean)
        v[:, :3] = p+o
        m.join(piece)

    # water at the door, with which one crosses oneself, and its sprinkler
    south = np.array([-7.62, -6.846])
    c.put(corbel(rng, .26, .30, .26), south, (0., 1.), .92)
    kit.turned(m, [south[0], south[1]+.145, FLOOR+.92], [(.095, 0.), (.115, .03), (.122, .115), (.110, .122), (.100, .112), (.094, .060)], STONE,
               'ashlar', 26, .8)
    kit.turned(m, [south[0], south[1]+.145, FLOOR+.92], [(.098, .085), (0., .085)], [.035, .040, .034], 'plain', 26, .05)
    a = np.array([south[0]-.06, south[1]+.10, FLOOR+1.02])
    b = np.array([south[0]+.16, south[1]+.24, FLOOR+1.13])
    leg(m, a, b, .008, made.WOODS['ash'], rng)
    bristle = a+unit(a-b)*rng.uniform(.03, .08, (40, 1))+rng.normal(0., .012, (40, 3))
    kit.rods(m, np.repeat(a[None], 40, 0), bristle, .0013, [.20, .15, .09], 'plain', 4)

    bier(c, (-10.72, -5.98), (0., 1.))
    c.close('Church rooms | For the service')


def censer(rng):
    """A pierced cup of latten with its cover pushed up on three chains."""
    mesh = Mesh()
    kit.turned(mesh, (0., 0., 0.), [(.032, 0.), (.036, .008), (.018, .020), (.040, .042), (.052, .070), (.050, .088)], LATTEN, 'latten', 18, .4)
    kit.turned(mesh, (.0, 0., .082), [(.053, 0.), (.050, .020), (.034, .050), (.014, .072), (.012, .088), (0., .096)], LATTEN*.95, 'latten', 18, .4)
    a = np.linspace(0., 1., 26)[:, None]
    for k in range(3):
        w = k*2.1+.3
        p = np.array([.05*np.cos(w), .05*np.sin(w), .088])
        q = p+a*np.array([.17+.02*k, .05*np.cos(w), -.080])
        q[:, 2] = np.maximum(q[:, 2]-.05*np.sin(np.pi*a[:, 0]), .003)
        kit.rods(mesh, q[:-1], q[1:], .0018, LATTEN*.8, 'latten', 4, .4)
    return mesh


def hand_bell(rng):
    mesh = Mesh()
    kit.turned(mesh, (0., 0., 0.), [(.050, 0.), (.049, .006), (.038, .030), (.030, .062), (.018, .076), (0., .080)], LATTEN*.8, 'latten', 20, .45)
    leg(mesh, [0., 0., .078], [0., 0., .165], .010, made.WOODS['old oak'], rng)
    return mesh


def hassock(rng, r=.19):
    """A coil of plaited straw to kneel on."""
    mesh = Mesh()
    a = np.linspace(0., 2*np.pi*4.6, 118)
    far = .02+(r-.02)*a/a[-1]
    p = np.stack([far*np.cos(a), far*np.sin(a), .024+.004*np.sin(a*13.)+.006*np.cos(3.*far/r)], 1)
    tube(mesh, p, .0225, kit.paint([.33, .255, .115], rng, 1, .12, .04)[0], 'straw', 7, .85, rng=rng)
    return mesh


def people(c):
    """There are no pews. Whoever is old sits by the wall, the others stand or
    kneel on what they have brought."""
    rng, m = c.rng, c.mesh
    c.put(made.form(rng, 2.15, .42, .27, legs='boarded', top='old oak'), (-1.55, -6.60), (0., 1.), half=(1.02, .12))
    c.put(made.form(rng, 1.55, .40, .25, legs='staked', top='elm'), (.95, -6.56), (.05, 1.), half=(.72, .11))
    c.put(made.form(rng, 1.70, .44, .28, legs='staked', top='ash'), (-1.05, 7.02), (0., -1.), half=(.80, .12))
    c.put(made.stool(rng, .40, 'boarded'), (2.30, -2.62), (-.2, 1.), half=(.15, .15))
    for at, turn in (((1.9, 1.15), .3), ((1.55, -.95), 1.9), ((.70, 6.35), .8), ((.62, 5.50), 2.2), ((-1.35, -6.10), 1.2), ((10.35, .42), .2)):
        c.small(hassock, at, turn, r=rng.uniform(.17, .215))
    # somebody has forgotten his stick
    m.join(made.leaning(walking_stick(rng), [.42, -6.42, FLOOR], [.36, -6.80, FLOOR+1.1]))
    # who keeps the church has put his things into the foot of the tower
    m.join(made.ladder(rng, [-13.85, 1.02, FLOOR], [-13.30, 1.34, FLOOR+3.6], .36))
    m.join(made.leaning(made.broom(rng), [-13.75, -.95, FLOOR], [-13.95, -1.25, FLOOR+1.5]))
    c.put(made.tub(rng, .32, .19, .23, water=[.05, .046, .036]), (-13.3, -1.05), half=(.16, .16))
    # with spade and mattock he digs the graves
    for tool, at, top in ((spade(rng), [-9.35, 3.33], [-9.42, 3.51]), (mattock(rng), [-9.62, 3.34], [-9.58, 3.51])):
        m.join(made.leaning(tool, [*at, FLOOR+.005], [*top, FLOOR+1.05]))
    c.close('Church rooms | Forms, mats and tools')


def walking_stick(rng):
    mesh = Mesh()
    leg(mesh, [0., 0., 0.], [.015, 0., 1.02], .012, made.WOODS['ash'], rng, swell=.05, tip=1.15)
    tube(mesh, [[.015, 0., 1.00], [.005, 0., 1.06], [-.035, 0., 1.085], [-.085, 0., 1.07]], .013, made.WOODS['ash'], 'timber', 9)
    return mesh


def spade(rng):
    """Of oak in one piece, its edge shod with iron, as they all were."""
    mesh = Mesh()
    leg(mesh, [0., 0., .28], [0., 0., 1.05], .017, made.WOODS['ash'], rng, swell=.05, tip=1.)
    leg(mesh, [-.075, 0., 1.05], [.075, 0., 1.05], .015, made.WOODS['ash'], rng, swell=.1, tip=1.)
    made.board(mesh, [0., 0., .05], [0., 0., .33], .17, .022, made.WOODS['oak'], rng, up=Y, worn=.6)
    kit.boxes(mesh, [[0., 0., .035]], [.092, .009, .035], made.IRON*1.4, rng, kind='iron', bevel=.007, rough=.55)
    clod = np.stack([rng.normal(0., .05, 16), rng.normal(-.012, .006, 16), rng.uniform(.03, .24, 16)], 1)
    street.lumps(mesh, clod, rng.uniform(.006, .016, 16), [.20, .165, .115], rng, .6, 'plain')
    return mesh


def mattock(rng):
    mesh = Mesh()
    leg(mesh, [0., 0., .06], [0., 0., .98], .0175, made.WOODS['ash'], rng, swell=.05, tip=.95)
    tube(mesh, [[-.20, 0., .010], [-.10, 0., .055], [0., 0., .070], [.11, 0., .055], [.21, 0., .008]], np.array([.009, .015, .021, .015, .010]),
         made.IRON*1.3, 'iron', 8, .55)
    return mesh


def traces(c):
    """Chalk and straw from boots near the doors, drops of wax, some leaves
    that the wind has brought in, and thin rushes from the last feast."""
    rng, m = c.rng, c.mesh
    way = [((-6.35, -6.7), (-5.6, -4.6), (-3.1, -1.5), (1.2, -.2), (3.1, 0.)), ((-8.3, 3.3), (-6.6, 1.0), (-3.1, -.6)),
           ((-3.1, -.6), (-1.2, 2.6), (1.0, 5.6))]

    def near(p, wide):
        far = np.full(len(p), 9.)
        for line in way:
            q = np.array(line)
            for a, b in zip(q[:-1], q[1:]):
                t = np.clip((p-a)@(b-a)/((b-a)@(b-a)), 0., 1.)
                far = np.minimum(far, np.hypot(*(p-a-t[:, None]*(b-a)).T))
        return np.exp(-(far/wide)**2)

    def inside(p):
        x, y = p.T
        nave = (x > -10.4) & (x < 2.6) & (abs(y) < 3.45)
        south = (x > -11.9) & (x < 2.6) & (y < -3.3) & (y > -6.75)
        north = (x > -6.35) & (x < 1.0) & (y > 3.3) & (y < 7.25)
        ok = nave | south | north
        for q in (-11.367, -8.102, -4.801, -1.596):
            ok &= np.hypot(x-q, y+4.) > .78
        for q in (-6.254, -2.087, 2.037):
            ok &= np.hypot(x-q, y-4.) > .78
        return ok & (np.hypot(x+9.38, y+1.77) > .8)
    k = 7000
    p = np.stack([rng.uniform(-12., 2.6, k), rng.uniform(-6.8, 7.3, k)], 1)
    door = np.maximum(np.exp(-(np.hypot(*(p-[-6.35, -6.6]).T)/1.5)**2), np.exp(-(np.hypot(*(p-[-8.3, 3.3]).T)/1.3)**2))
    much = .05+.30*near(p, .5)+.95*door
    p = p[inside(p) & (rng.random(k) < much)]
    q = np.concatenate([p, np.full((len(p), 1), FLOOR+.002)], 1)
    street.lumps(m, q, rng.uniform(.0015, .0060, len(q)), kit.paint([.33, .285, .20], rng, len(q), .3, .06), rng, .5, 'plain')
    k = 3600
    p = np.stack([rng.uniform(-12., 2.6, k), rng.uniform(-6.8, 7.3, k)], 1)
    patch = noise(np.concatenate([p, np.zeros((k, 1))], 1)+7., .8, 71)
    much = smooth((patch-.42)/.25)*(1.-.92*near(p, .55))
    p = p[inside(p) & (rng.random(k) < .55*much)]
    wares.rushes(m, p, rng, lambda x, y: 0*x+FLOOR+.004, fresh=.0)
    # wax below the lights
    for at, much, wide in (((3.0, 0.), 40, 1.2), ((2.42, 5.04), 34, .16), ((11.3, .8), 9, .1), ((11.3, -.8), 9, .1), ((1.62, 5.2), 7, .08)):
        p = np.stack([at[0]+rng.normal(-.05, .05, much), at[1]+rng.normal(0., wide, much)], 1)
        lift = FLOOR if at[0] < 11. and at[0] != 1.62 else FLOOR+.145
        street.lumps(m, np.concatenate([p, np.full((much, 1), lift+.002)], 1), rng.uniform(.0025, .0075, much), WAX*.9, rng, .28, 'plain')
    c.close('Church rooms | Rushes, dust and wax')


def lamp(c):
    """The light before the altar, which was not to go out. It hangs from the
    tie of the chancel."""
    at = np.array([8.22, .0, 2.62])
    kit.rods(c.mesh, [at+UP*.02], [[8.22, 0., 5.33]], .005, [.34, .28, .17], 'cord', 6)
    kit.rods(c.mesh, [at+UP*.0], [at+UP*.03], .004, made.IRON, 'iron', 6)
    c.site.hang(c.there(at), c.along)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else 'out/rooms/wharram.json'
    c = Church(annex.Village(sys.argv[2] if len(sys.argv) > 2 else 'out/holding/village'))
    for step in (paint, rood, images, altars, service, people, lamp, traces):
        step(c)
    c.site.write(out)
    return c


if __name__ == '__main__':
    main()
