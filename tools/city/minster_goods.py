"""What stands and hangs in the Minster: the screen before the choir with the
rood over it, altars, tombs, a shrine, the font, candles, shields and the slabs
of graves.

Pieces have their back to a wall at y = 0 and the room on +y, as in minster.py,
or stand free round their origin. docs/history/york.md says which of them are
known and which are a guess."""
import numpy as np

import carve
import furniture as made
import gothic
import kit
import stone
import village_church as parish
import wares
from kit import UP
from minster import (ARM, BAY, CHOIR, EAST, END, FIRST, FLOOR, GOLD, NAVE, AISLE, PALE, PURBECK, SIDE, STEP, THICK, WALL, WEST, blind, door, niche, planks, shaft, string)

X, Y = np.array([1., 0., 0.]), np.array([0., 1., 0.])
RED, BLUE, GREEN = np.array([.30, .040, .028]), np.array([.035, .060, .165]), np.array([.045, .125, .055])
GILT = np.array([.46, .29, .075])
WAX, LATTEN, IRON = np.array([.52, .43, .25]), np.array([.34, .235, .085]), np.array([.075, .068, .06])
OLD = np.array(made.WOODS['old oak'], float)
SCREEN = 7.55                    # where the face of the screen stands, east of the crossing
SHRINE = np.array([-13.3, -2.9])
GRAY = np.array([10.7, -21.75])


def carved(make, size, coarse):
    """A figure of carve.py, larger than it was made for and seen from afar."""
    carve.coarse[0] = coarse
    try:
        mesh = make()
    finally:
        carve.coarse[0] = 1.
    v, _ = mesh.arrays()
    v[:, :3] *= size
    v[:, 10:12] *= size
    return mesh


def turned_round(mesh, at=(0., 0., 0.)):
    """What was made to look along -y looks along +y."""
    return mesh.placed(np.asarray(at, float), (-1., 0.))


def small_arch(m, at, along, out, half, high, foot, tone, rng, deep=.05, count=6):
    points = [(.055, -.01), (.055, deep), (.028, deep+.025), (.0, deep*.4), (.0, -.01)]
    gothic.arch(m, at, along, out, half, high, points, tone, rng, foot=foot, count=count)


def gable(m, at, along, out, half, high, tone, rng, wide=.05):
    """A steep little roof before an arch, with a flower on its top."""
    at, along, out = (np.asarray(q, float) for q in (at, along, out))
    top = at+UP*high
    for s in (-1., 1.):
        kit.beams(m, [at+along*s*half], [top], wide, wide*1.3, tone, rng, up=out, cuts=1, edge=.008, wander=0., kind='limestone')
        for t in (.25, .5, .75):                  # leaves that climb along its edge
            q = at+along*s*half*(1.-t)+UP*high*t
            kit.boxes(m, [q+UP*.03+along*s*.03], [.028, .024, .030], tone*1.05, rng, bevel=.012)
    kit.turned(m, top-UP*.02, [(.018, 0.), (.02, .06), (.055, .09), (.03, .12), (.05, .16), (0., .20)], tone, 'limestone', 7, .85)


def pinnacle(m, at, wide, high, tone, rng):
    at = np.asarray(at, float)
    kit.boxes(m, [at+UP*.25*high], [.5*wide, .5*wide, .25*high], tone, rng, bevel=.012)
    kit.turned(m, at+UP*.5*high, [(.80*wide, 0.), (.80*wide, .03), (.55*wide, .05), (.05*wide, .44*high), (.16*wide, .46*high), (0., .5*high)],
               tone, 'limestone', 4, .85, start=.25*np.pi)


# The screen and the rood

def screen(rng):
    """Before the choir of the clergy: a wall of stone with a door, saints in
    niches, and a loft over it for reading and singing."""
    m, h = kit.Mesh(), 4.95
    step = 1.12
    for k in range(9):                            # courses of its wall behind the niches
        kit.boxes(m, [[s*(1.35+.5*(h-1.35)), -.35, .28+k*.55] for s in (-1., 1.)], [.5*(h-1.35), .34, .272], stone.quarried(PALE*.96, rng, 2, .05),
                  rng, bevel=.006)
    kit.boxes(m, [[0., -.35, 4.55]], [1.36, .34, .42], PALE*.95, rng, bevel=.006)
    kit.flat(m, [[1.37, -.012, 2.3], [-1.37, -.012, 2.3], [-1.37, -.012, 4.2], [1.37, -.012, 4.2]], PALE*.9, 'limestone')
    door(m, 0., 1.02, 2.45, 1.35, rng, OLD*1.1)
    for s in (-1., 1.):
        for i in range(3):
            x = s*(1.35+(i+.55)*step+.05)
            niche(m, x, 1.95, rng, False)
            kit.flat(m, [[x+.36, .012, 1.96], [x-.36, .012, 1.96], [x-.36, .012, 3.80], [x+.36, .012, 3.80]], (BLUE, RED)[i % 2]*.8, 'plaster')
        blind(m, *sorted((s*1.42, s*(h-.02))), 6, rng, .30, .98, PALE*.95)
        shaft(m, (s*(h-.06), .06), .3, 4.3, .06, rng, PURBECK, .36, 10)
    for z, deep, high in ((.0, .22, .30), (1.42, .12, .16), (4.32, .22, .20), (5.62, .26, .16)):
        lo, hi = (1.42, h) if z < 2. else (0., h)
        for s in (-1., 1.):
            string(m, *(((s*lo, 0.), (s*hi, 0.)) if s > 0. else ((s*hi, 0.), (s*lo, 0.))), z+.5*high, rng, deep, high)
    # the breast of the loft, painted red and green with gilt arches
    n = 18
    for i in range(n):
        x = -h+(i+.5)*2.*h/n
        kit.flat(m, [[x+.24, .02, 4.55], [x-.24, .02, 4.55], [x-.24, .02, 5.55], [x+.24, .02, 5.55]], (RED, GREEN)[i % 2]*.8, 'plaster')
        small_arch(m, (x, .02, 5.14), X, Y, .215, .27, -.60, GILT*.85, rng, .05, 5)
    kit.boxes(m, [[0., -.32, 5.66]], [h, .42, .05], PALE*.9, rng, bevel=.02)
    for x in np.linspace(-h+.5, h-.5, 9):
        m.join(parish.taper(rng, float(rng.uniform(.16, .42)), .017).placed([x, -.05, 5.71], (1., 0.)))
    return m


def rood(rng):
    """Christ on the cross between his mother and John, on a beam across the arch."""
    m, h = kit.Mesh(), 5.05
    kit.beams(m, [[-h, 0., 0.]], [[h, 0., 0.]], .30, .34, OLD, rng, up=Y, cuts=8, edge=.02)
    for x in np.arange(-h+.35, h, .52):           # gilt flowers on its face
        kit.turned(m, [x, .0, .0], [(.075, .0), (.05, .03), (.02, .05), (0., .055)], GILT, 'plain', 8, .4)
        v = m.parts[-1]
        v[:, [1, 2]] = np.stack([v[:, 2]+.151, -v[:, 1]], 1)
        v[:, [4, 5]] = np.stack([v[:, 5], -v[:, 4]], 1)
    kit.boxes(m, [[0., 0., 1.85], [0., 0., 2.72]], [[.11, .055, 1.70], [1.22, .055, .11]], GREEN*.8, rng, bevel=.012, kind='timber')
    for x, z in ((0., 3.62), (-1.28, 2.72), (1.28, 2.72)):
        kit.boxes(m, [[x, .012, z]], [.19, .05, .19], GILT, rng, bevel=.05, kind='plain', rough=.4)
    m.join(turned_round(carved(lambda: carve.christ(rng, .94), 2.25, 2.1), (0., .06, 2.72)))
    for make, x in ((carve.mary, -1.95), (carve.john, 1.95)):
        kit.boxes(m, [[x, 0., .26]], [.30, .20, .09], OLD, rng, bevel=.02, kind='timber')
        m.join(turned_round(carved(lambda: make(rng, .80), 2.15, 2.1), (x, 0., .35)))
    return m


STATUES = carve.bishop, carve.mary, carve.john, carve.virgin


def statue(k):
    """One of the carved and painted saints, a metre tall. They stand in all
    the niches, large and small."""
    rng = np.random.default_rng([1368, 77, k])
    return turned_round(carved(lambda: STATUES[k](rng, 1.), 1., 1.75))


# Altars

def altar(rng, k):
    """A slab of stone with its cloths, candles, and a painted shelf of saints
    behind it."""
    m = kit.Mesh()
    ground = (RED*.9, BLUE*1.2, GREEN*1.1)[k]
    kit.boxes(m, [[0., .62, .06]], [1.55, .86, .06], stone.quarried(PALE*.8, rng, 1), rng, bevel=.02)
    kit.boxes(m, [[0., .46, .57]], [1.02, .36, .45], PALE*.9, rng, bevel=.01)
    kit.boxes(m, [[0., .47, 1.08]], [1.16, .45, .065], PALE*.95, rng, bevel=.02)
    m.join(turned_round(parish.altar_cloth(rng, 2.12, .86, tuple(ground), ('stars', 'birds', 'lozenges')[k], .034), (0., .925, 1.055)))
    kit.boxes(m, [[0., .47, 1.150]], [1.17, .40, .004], [.62, .58, .48], rng, kind='linen', bevel=.003)
    kit.boxes(m, [[0., 1.000, 1.085]], [1.16, .004, .070], [.62, .58, .48], rng, kind='linen', bevel=.003)
    kit.boxes(m, [[0., .93, 1.150]], [1.17, .074, .004], [.62, .58, .48], rng, kind='linen', bevel=.003)
    for s in (-1., 1.):                           # its ends hang down
        kit.boxes(m, [[s*1.172, .47, .86]], [.004, .39, .29], [.60, .56, .46], rng, kind='linen', bevel=.003)
        q = [s*.78, .40, 1.155]
        kit.turned(m, q, [(.075, 0.), (.078, .012), (.03, .03), (.018, .06), (.030, .10), (.016, .14), (.016, .20), (.050, .225), (.048, .235), (0., .235)],
                   LATTEN, 'latten', 14, .35)
        wares.candle(m, np.array(q)+[0., 0., .235], rng, float(rng.uniform(.14, .30)), .014, WAX)
    # the shelf behind
    kit.boxes(m, [[0., .075, 1.62]], [1.02, .055, .44], OLD, rng, bevel=.012, kind='timber')
    for i in range(5):
        x = (i-2)*.385
        kit.flat(m, [[x+.17, .134, 1.26], [x-.17, .134, 1.26], [x-.17, .134, 1.98], [x+.17, .134, 1.98]], (RED, BLUE)[(i+k) % 2]*.9, 'plain', .5)
        small_arch(m, (x, .134, 1.76), X, Y, .150, .19, -.50, GILT, rng, .03, 5)
    kit.boxes(m, [[0., .47, 1.166]], [.20, .15, .012], [.085, .035, .025], rng, bevel=.005, kind='hide')
    for s in (-1., 1.):
        m.join(parish.hassock(rng).placed([s*.42, 1.18, .12], (1., 0.)))
    return m


# Tombs

def shrine(rng):
    """The tomb of Saint William of about 1330: under gables with leaves lie the
    hollows into which the sick put their heads and hands. Its stones shine from
    them."""
    m, tone = kit.Mesh(), PALE*1.04
    kit.boxes(m, [[0., 0., .09], [0., 0., .25]], [[2.15, 1.20, .09], [1.88, .93, .08]], stone.quarried(PALE*.82, rng, 2), rng, bevel=.03)
    kit.boxes(m, [[0., 0., .72]], [1.52, .34, .40], tone*.55, rng, bevel=.01)
    n, long, wide = 4, 1.60, .66
    w = 2.*long/n
    for s in (-1., 1.):
        for i in range(n):
            x = -long+(i+.5)*w
            small_arch(m, (x, s*wide, 1.02), X, Y*s, .5*w-.075, .36, -.70, tone, rng, .09, 8)
            gable(m, (x, s*(wide+.09), 1.10), X, Y*s, .5*w-.03, .62, GILT*.9 if i % 2 else tone, rng)
            kit.boxes(m, [[x, s*(wide-.02), 1.64]], [.5*w-.02, .06, .28], (RED, BLUE)[i % 2]*.75, rng, bevel=.006)
        for i in range(n+1):
            pinnacle(m, (-long+i*w, s*(wide+.05), .33), .115, 2.05, tone, rng)
    for s in (-1., 1.):
        for j in range(2):
            y = (j-.5)*wide
            small_arch(m, (s*long, y, 1.02), Y, X*s, .5*wide-.075, .33, -.70, tone, rng, .09, 7)
            gable(m, (s*(long+.09), y, 1.10), Y, X*s, .5*wide-.03, .55, tone, rng)
        kit.boxes(m, [[s*(long-.02), 0., 1.64]], [.06, wide-.02, .28], GREEN*.7, rng, bevel=.006)
    kit.boxes(m, [[0., 0., 1.27], [0., 0., 1.98]], [[long-.03, wide-.03, .10], [long+.10, wide+.10, .055]], tone, rng, bevel=.03)
    # the chest on top, of oak under gilt plates
    kit.boxes(m, [[0., 0., 2.32]], [1.18, .36, .29], GILT*.8, rng, bevel=.012, kind='latten', rough=.38)
    for s in (-1., 1.):
        q = [[-1.24*s, .43*s, 2.60], [1.24*s, .43*s, 2.60], [1.06*s, 0., 3.06], [-1.06*s, 0., 3.06]]
        kit.flat(m, q, GILT, 'latten', .36)
        kit.flat(m, [[1.24*s, -.43*s, 2.60], [1.24*s, .43*s, 2.60], [1.06*s, 0., 3.06]], GILT*.9, 'latten', .36)
        for i in range(6):
            x = (i-2.5)*.385
            small_arch(m, (x, s*.362, 2.40), X, Y*s, .150, .16, -.34, GILT*1.1, rng, .03, 5)
    kit.beams(m, [[-1.10, 0., 3.07]], [[1.10, 0., 3.07]], .05, .06, GILT, rng, cuts=1, edge=.01, wander=0., kind='plain', rough=.38)
    for x in np.linspace(-1.02, 1.02, 9):
        kit.turned(m, [x, 0., 3.09], [(.012, 0.), (.034, .035), (.012, .07), (.024, .095), (0., .125)], GILT, 'plain', 7, .4)
    for x in (-.95, .25):                         # what the healed have left
        m.join(turned_round(parish.offerings(rng), (x, wide+.23, 1.62)))
    m.join(parish.offerings(rng).placed([.6, -wide-.23, 1.62], (1., 0.)))
    for x, y, lean in ((-1.95, .62, .20), (-2.02, .46, .13)):       # crutches that nobody needs any more
        foot = np.array([x-.12, y+lean, .18])
        head = np.array([x+.22, y-.10, 1.42])
        kit.rods(m, [foot], [head], .017, made.WOODS['ash'], 'timber', 7)
        kit.rods(m, [head-Y*.13], [head+Y*.13], .019, made.WOODS['ash'], 'timber', 7)
    return m


def grey(rng):
    """Walter de Gray, archbishop until 1255, cut in dark marble, under a
    canopy on ten slender shafts."""
    m, dark = kit.Mesh(), PURBECK*1.25
    polish = dict(kind='plain', rough=.42)
    kit.boxes(m, [[0., 0., .11]], [1.62, .82, .11], PALE*.82, rng, bevel=.02)
    kit.boxes(m, [[0., 0., .44], [0., 0., .72]], [[1.36, .52, .22], [1.44, .60, .065]], dark, rng, bevel=.022, **polish)
    him = carved(lambda: carve.bishop(rng, .98), 1.95, 1.35)
    v, _ = him.arrays()
    lum = v[:, 6:9].mean(1, keepdims=True)
    v[:, 6:9] = dark*(.62+1.5*lum)+(v[:, 6:9]-lum)*.10      # there are only traces of his colours
    v[:, 9] = .46
    p, n = v[:, :3].copy(), v[:, 3:6].copy()    # his feet to the east, his face up
    v[:, :3] = np.stack([.95-p[:, 2], p[:, 0], .90-p[:, 1]], 1)
    v[:, 3:6] = np.stack([-n[:, 2], n[:, 0], -n[:, 1]], 1)
    him.parts, him.faces, him.count = [v], [him.arrays()[1]], len(v)
    m.join(him)
    kit.boxes(m, [[-.90, 0., .84]], [.22, .27, .06], dark, rng, bevel=.045, **polish)
    x = np.linspace(-1.42, 1.42, 4)
    feet = [(q, s*.66) for q in x for s in (-1., 1.)]+[(s*1.42, 0.) for s in (-1., 1.)]
    for q in feet:
        shaft(m, q, .22, 2.36, .052, rng, dark, .40, 10)
    for s in (-1., 1.):
        for a, b in zip(x[:-1], x[1:]):
            c = .5*(a+b)
            small_arch(m, (c, s*.66, 2.36), X, Y*s, .5*(b-a)-.055, .42, 0., PALE*.9, rng, .07, 8)
            gable(m, (c, s*.72, 2.50), X, Y*s, .5*(b-a), .72, PALE*.92, rng, .075)
            q = [[c-.5*(b-a), s*.63, 2.46], [c+.5*(b-a), s*.63, 2.46], [c, s*.63, 3.20]]
            kit.flat(m, q if s < 0. else q[::-1], PALE*.86, 'limestone')
            for side in (-1., 1.):                # the little roof runs through to the other side
                q = np.array([[c+side*.5*(b-a), -.69, 2.47], [c+side*.5*(b-a), .69, 2.47], [c, .69, 3.21], [c, -.69, 3.21]])
                if s < 0.:
                    kit.flat(m, q if side > 0. else q[::-1], PALE*.80, 'limestone')
        small_arch(m, (s*1.42, 0., 2.36), Y, X*s, .60, .52, 0., PALE*.9, rng, .07, 9)
        gable(m, (s*1.48, 0., 2.50), Y, X*s, .68, .78, PALE*.92, rng, .075)
    kit.boxes(m, [[0., 0., 2.44]], [1.44, .68, .035], PALE*.7, rng, bevel=.01)
    for q in feet:
        if abs(q[0]) > 1. and q[1]:
            pinnacle(m, (q[0], q[1], 2.36), .13, 1.05, PALE*.92, rng)
    return m


def slab(rng, k):
    """The stone of a grave, level with the floor and worn: a cross, the figure
    of a priest in latten, or only the rim that had letters."""
    m = kit.Mesh()
    long, wide = (1.02, .42) if k % 2 else (.92, .36)
    tone = (PURBECK*1.55, PALE*.60, np.array([.26, .235, .19]))[k % 3]*np.exp(rng.normal(0., .06))
    kit.boxes(m, [[0., 0., 0.]], [long, wide, .012], tone, rng, bevel=.006, kind='flagstone' if k % 3 else 'plain', rough=.55)
    z = .0135
    line = tone*.55 if k % 3 else LATTEN
    how = dict(kind='latten' if not k % 3 else 'plain', rough=.38 if not k % 3 else .9)

    def bar(a, b, w):
        a, b = np.array(a, float), np.array(b, float)
        d = (b-a)/np.linalg.norm(b-a)
        e = np.array([-d[1], d[0]])*.5*w
        kit.flat(m, [[*(a-e), z], [*(b-e), z], [*(b+e), z], [*(a+e), z]], line, **how)
    if k % 3 != 2:
        bar((-long+.18, 0.), (long-.32, 0.), .034)
        bar((long-.42, -.17), (long-.42, .17), .034)
        a = np.linspace(0., 2.*np.pi, 13)
        q = np.stack([long-.42+.13*np.cos(a), .13*np.sin(a)], 1)
        for u, v in zip(q[:-1], q[1:]):
            bar(u, v, .022)
        for s in (-1., 0., 1.):
            bar((-long+.18, 0.), (-long+.08, s*.13), .03)
    r = [(-long+.06, -wide+.06), (long-.06, -wide+.06), (long-.06, wide-.06), (-long+.06, wide-.06)]
    for u, v in zip(r, r[1:]+r[:1]):
        bar(u, v, .012)
    return m


# What serves the people

def font(rng):
    m = kit.Mesh()
    for k, (r, z) in enumerate(((1.42, .0), (1.02, .19))):
        kit.turned(m, (0., 0., z), [(r, -.05), (r, .175), (r-.02, .19), (0., .19)], PALE*(.80+.05*k), 'limestone', 8, .85, start=np.pi/8)
    kit.turned(m, (0., 0., .38), [(.40, 0.), (.40, .07), (.27, .13), (.25, .52), (.33, .62), (.53, .72), (.53, 1.02), (.50, 1.05), (.42, 1.05), (.38, .84), (0., .80)],
               PALE*.97, 'limestone', 8, .82, start=np.pi/8)
    a = np.arange(8)*np.pi/4.
    for q in a:
        shaft(m, (.335*np.cos(q), .335*np.sin(q)), .45, 1.06, .032, rng, PURBECK*1.1, .4, 8)
    # the water is under lock, for people carry it off as a charm
    kit.turned(m, (0., 0., 1.435), [(.47, 0.), (.48, .035), (.44, .06), (.40, .07), (.10, .72), (.13, .75), (.13, .80), (.05, .84), (.07, .90), (0., .96)], OLD, 'timber', 8,
               .8, start=np.pi/8)
    kit.boxes(m, [[0., .49, 1.42]], [.022, .012, .085], IRON, rng, kind='iron', bevel=.004, rough=.6)
    kit.boxes(m, [[0., .515, 1.36]], [.035, .016, .04], IRON, rng, kind='iron', bevel=.006, rough=.6)
    return m


def light(rng):
    """A tall candlestick of latten on three feet."""
    m = kit.Mesh()
    for a in np.arange(3)*2.*np.pi/3.:
        d = np.array([np.cos(a), np.sin(a), 0.])
        made.tube(m, [UP*.24, d*.13+UP*.20, d*.24+UP*.07, d*.31+UP*.022], np.array([.024, .026, .022, .030]), LATTEN, 'latten', 7, .38)
    kit.turned(m, (0., 0., .18), [(.05, 0.), (.065, .05), (.03, .10), (.022, .40), (.045, .45), (.05, .48), (.022, .53), (.02, 1.02), (.045, 1.08), (.02, 1.12),
                                  (.03, 1.16), (.15, 1.20), (.155, 1.225), (.02, 1.215), (0., 1.215)], LATTEN, 'latten', 14, .36)
    wares.candle(m, [0., 0., 1.40], rng, .62, .026, WAX)
    return m


def crown(rng):
    """A hoop of iron with candles that hangs from the vault on one chain. The
    origin lies in its middle."""
    m, r, n = kit.Mesh(), 1.18, 14
    a = np.linspace(0., 2.*np.pi, 29)
    p = np.stack([r*np.cos(a), r*np.sin(a), 0.*a], 1)
    kit.beams(m, p[:-1], p[1:], .012, .085, IRON, rng, cuts=1, edge=.002, wander=0., kind='iron', rough=.6, caps=False)
    for q in np.arange(n)*2.*np.pi/n+.1:
        c = np.array([r*np.cos(q), r*np.sin(q), .045])
        kit.turned(m, c, [(.05, 0.), (.052, .012), (.016, .016), (0., .016)], IRON, 'iron', 8, .6)
        wares.candle(m, c+UP*.016, rng, float(rng.uniform(.06, .17)), .013, WAX, False)
    top = UP*1.55
    for q in (0., 2.*np.pi/3., 4.*np.pi/3.):
        kit.rods(m, [[r*np.cos(q), r*np.sin(q), .04]], [top], .008, IRON, 'iron', 5, .6)
    return m


def chain(rng, long):
    m = kit.Mesh()
    kit.rods(m, [[0., 0., 0.]], [[0., 0., long]], .011, IRON, 'iron', 5, .6)
    return m


def stoup(rng):
    """Holy water by the door."""
    m = kit.Mesh()
    kit.turned(m, (0., 0., 0.), [(.21, 0.), (.21, .08), (.12, .14), (.10, .62), (.13, .70), (.235, .80), (.235, .95), (.21, .965), (.18, .955), (.15, .87), (0., .85)],
               PALE*.92, 'limestone', 12, .82)
    kit.turned(m, (0., 0., .925), [(.172, 0.), (0., 0.)], [.05, .055, .05], 'plain', 14, .04)
    return m


def poor_box(rng):
    m = kit.Mesh()
    kit.beams(m, [[0., 0., -.02]], [[0., 0., .98]], .30, .30, OLD, rng, up=Y, cuts=6, edge=.02, hewn=.004, checks=2)
    for z in (.30, .62, .90):
        kit.boxes(m, [[0., 0., z]], [.156, .156, .022], IRON, rng, kind='iron', bevel=.003, rough=.6)
    kit.boxes(m, [[0., 0., .985]], [.158, .158, .008], IRON, rng, kind='iron', bevel=.003, rough=.6)
    kit.boxes(m, [[0., 0., .994]], [.045, .008, .002], [.006, .006, .006], rng, kind='plain', bevel=.001)
    for s in (-1., 1.):
        kit.boxes(m, [[s*.06, .17, .80]], [.032, .018, .036], IRON, rng, kind='iron', bevel=.006, rough=.55)
    return m


def fence(rng, wide=5.5, gap=1.1):
    """A screen of oak bars that shuts off a chapel, with an open way in it."""
    m, high = kit.Mesh(), 2.25
    half = .5*wide
    for a, b in ((-half, -.5*gap), (.5*gap, half)):
        n = max(3, int(round((b-a)/.205)))
        x = np.linspace(a, b, n+1)
        kit.beams(m, [[a, 0., .16], [a, 0., 1.02], [a, 0., high]], [[b, 0., .16], [b, 0., 1.02], [b, 0., high]], .10, [.14, .11, .15], OLD, rng, cuts=3, edge=.012)
        inner = x[1:-1]
        kit.beams(m, np.stack([inner, 0*inner, 0*inner+1.06], 1), np.stack([inner, 0*inner, 0*inner+high-.05], 1), .038, .05, OLD, rng, up=Y, cuts=1, edge=.008,
                  wander=0., caps=False)
        for u, v in zip(x[:-1], x[1:]):
            small_arch(m, (.5*(u+v), .022, 1.90), X, Y, .5*(v-u)-.022, .15, 0., OLD, rng, .012, 4)
        k = max(2, int(round((b-a)/.42)))
        for i in range(k):                        # boards below, each with a painted flower
            u, v = a+(b-a)*i/k, a+(b-a)*(i+1)/k
            kit.boxes(m, [[.5*(u+v), 0., .60]], [.5*(v-u)-.004, .014, .37], OLD*np.exp(rng.normal(.0, .10)), rng, kind='timber', bevel=.003)
            c = (RED, GREEN)[i % 2]*.9
            for s in (-1., 1.):
                r = np.arange(9)*np.pi/4.
                kit.flat(m, np.stack([.5*(u+v)+.075*np.cos(r[:8]*s), np.full(8, s*.0155), .66+.075*np.sin(r[:8]*s)], 1)[::-1], c, 'plain')
    for x in (-half, -.5*gap, .5*gap, half):
        kit.beams(m, [[x, 0., 0.]], [[x, 0., high+.12]], .13, .13, OLD, rng, up=Y, cuts=3, edge=.014)
    return m


SHIELDS = 8


def shield(rng, k):
    """Carved and painted arms high on the walls of the nave. Those here belong
    to nobody. The middle of its upper edge is the origin."""
    m, high, half = kit.Mesh(), 1.0, .40
    a, b = ((RED, GILT), (BLUE, GILT), (PALE, RED), (GILT, BLUE), (GREEN, PALE), (RED, PALE), (BLUE, PALE), (GILT, RED))[k]
    z = np.linspace(0., 1., 11)
    wide = half*np.where(z < .35, 1., np.sqrt(1.-(np.maximum(z-.35, 0.)/.65)**2.2))
    t = np.linspace(-1., 1., 9)
    x = wide[:, None]*t
    p = np.stack([x, .09+.05*np.cos(.5*np.pi*t)*np.ones_like(x), -high*np.broadcast_to(z[:, None], x.shape)], -1)
    u, w = x/half, np.broadcast_to(z[:, None], x.shape)
    where = [abs(w-.42-.35*u*.5) < .13, abs(u) < .22, abs(w-.40+.55*abs(u)-.1) < .12, (abs(u) < .16) | (abs(w-.36) < .11), w < .27,
             (np.floor(w*5.) % 2 == 1), (u*(w-.42) > 0.), abs(w-.42+.35*u*.5) < .13][k]
    rgb = np.where(where[..., None], b, a)
    n, c = p.shape[:2]
    i, j = (q.ravel() for q in np.meshgrid(np.arange(n-1), np.arange(c-1), indexing='ij'))
    q = p[np.stack([i, i+1, i+1, i], 1), np.stack([j, j, j+1, j+1], 1)]
    tone = rgb[i, j]*np.exp(rng.normal(0., .05, (len(i), 1)))
    kit.flat(m, q[:, ::-1] if np.cross(q[0, 1]-q[0, 0], q[0, 2]-q[0, 0])[1] < 0. else q, tone, 'plain', .55)
    edge = np.concatenate([p[:, 0], p[::-1, -1]])
    foot = edge*[1., 0., 1.]
    kit.flat(m, np.stack([edge[:-1], foot[:-1], foot[1:], edge[1:]], 1), PALE*.8, 'limestone')
    kit.boxes(m, [[0., .06, .03]], [half+.04, .08, .04], PALE*.95, rng, bevel=.015)
    return m


def cloth(rng, k):
    """A long painted cloth that hangs from a pole by a pier."""
    return turned_round(wares.wall_cloth(rng, 1.25, 3.4, ((.20, .035, .028), (.035, .055, .14))[k], ('lozenges', 'stars')[k], 7, .045, worn=.35, back=0))


def leaf(rng):
    """One half of the south door, as it stands open. Its hinge is at the origin
    and it reaches along +y. Outside is on +x."""
    m, half, spring, high = kit.Mesh(), 1.58, 3.95, 1.55
    n = 8
    s = (np.arange(n)+.5)*half/n
    r = .5*(half*half+high*high)/half
    top = spring+np.sqrt(np.maximum(r*r-(half-s+r-half)**2, 0.))       # it is highest where both meet
    foot = np.stack([0.*s, s, 0.*s+.03], 1)
    tone = OLD*1.05
    kit.beams(m, foot, foot*[1., 1., 0.]+top[:, None]*UP, half/n-.003, .055, kit.paint(tone, rng, n, .12, .012), rng, up=X, cuts=4, edge=.006)
    for z in (.42, 1.55, 2.75, 3.85):
        kit.beams(m, [[-.06, .04, z]], [[-.06, half-.05, z+.0]], .06, .15, tone*.95, rng, cuts=3, edge=.012)
        kit.boxes(m, [[.032, .5*half, z]], [.006, .5*half-.07, .034], IRON, rng, kind='iron', bevel=.002, rough=.6)
        for t in (.45, .95):                      # the iron ends in curls
            for q in (-1., 1.):
                a = np.linspace(0., 1.45*np.pi, 9)
                p = np.stack([0.*a+.032, t+.13*np.sin(a), z+q*(.03+.12*(1.-np.cos(a))*.5)], 1)
                kit.rods(m, p[:-1], p[1:], .010, IRON, 'iron', 5, .6)
    kit.rods(m, [[.035, half-.24, 1.18]], [[.085, half-.24, 1.18]], .016, IRON, 'iron', 7, .6)
    a = np.linspace(0., 2.*np.pi, 13)
    p = np.stack([0.*a+.075, half-.24+.075*np.sin(a), 1.10+.075*np.cos(a)], 1)
    kit.rods(m, p[:-1], p[1:], .009, IRON, 'iron', 6, .6)
    return m


def furnish(inside):
    """Sets it all up, and says where one cannot walk for it."""
    put, own, up = inside.put, inside.own, .5*np.pi
    shut = []

    def block(x, y, a, b=None, turn=0.):
        c, s = np.cos(turn), np.sin(turn)
        b = a if b is None else b
        shut.append([(x+c*p*a-s*q*b, y+s*p*a+c*q*b) for p, q in ((-1, -1), (1, -1), (1, 1), (-1, 1))])

    def round_(x, y, r):
        shut.append([(x+r*np.cos(q), y+r*np.sin(q)) for q in np.arange(12)*np.pi/6.])
    put('screen', lambda: screen(own('screen')), SCREEN, 0., up, FLOOR)
    put('rood', lambda: rood(own('rood')), SCREEN+.55, 0., up, 8.9)
    block(10.9, 0., 3.35, 7.95)
    put('shrine', lambda: shrine(own('shrine')), *SHRINE, 0., FLOOR)
    block(*SHRINE, 2.0, 1.08)
    put('tomb of Gray', lambda: grey(own('Gray')), *GRAY, 0., FLOOR)
    block(*GRAY, 1.62, .82)

    def saint(k, x, y, z, size, turn):
        put(f'statue {k}', lambda: statue(k), x, y, turn, z+FLOOR, size)
    for s in (-1., 1.):                           # on the screen, and round the chest of the shrine
        for i in range(3):
            saint((i+2*(s > 0.)) % 4, SCREEN-.13, s*(1.40+(i+.55)*1.12), 1.95, 1.5, up)
        for i in range(6):
            saint((i*3+(s > 0.)) % 4, SHRINE[0]+(i-2.5)*.385, SHRINE[1]+s*.375, 2.06, .42, 0. if s > 0. else np.pi)
    k = 0
    for s in (-1., 1.):
        for i in range(3):
            y = s*(FIRST+(i+.5)*STEP)
            for j in range(5):
                saint((j*3+k) % 4 if j != 2 else 3, SIDE-.185, y+(j-2)*.385, 1.25, .54 if j != 2 else .60, up)
            put(f'altar {k % 3}', lambda: altar(own('altar', k % 3), k % 3), SIDE-.02, y, up, FLOOR)
            block(SIDE-.75, y, .85, 1.5)
            if i:
                put('chapel fence', lambda: fence(own('fence')), ARM+.5*WALL, y, up, FLOOR)
                for e in (-1., 1.):
                    block(ARM+.5*WALL, y+e*1.65, .08, 1.12)
            k += 1
    # by the shrine, before the screen and along the nave
    for x, y in ((-10.6, -1.4), (-16.1, -1.4), (-10.6, -4.4), (5.9, -2.2), (5.9, 2.2), (-73.4, 1.7), (-73.4, -1.7)):
        put('candlestick', lambda: light(own('light')), x, y, .7*x, FLOOR)
        round_(x, y, .22)
    for x, y, turn in ((-13.3, -5.05, 0.), (-13.3, -.85, np.pi), (11.9, -19.3, 0.), (12.4, 11.0, up)):
        put('candles of the people', lambda: parish.herse(own('herse')), x, y, turn, FLOOR)
        block(x, y, .34, .18, turn)
    put('font', lambda: font(own('font')), -71.5, 0., 0., FLOOR)
    round_(-71.5, 0., 1.36)
    put('stoup', lambda: stoup(own('stoup')), 2.75, -END+.55, 0., FLOOR)
    round_(2.75, -END+.55, .24)
    put('poor box', lambda: poor_box(own('poor box')), -2.85, -END+.62, 0., FLOOR)
    round_(-2.85, -END+.62, .22)
    for x, z in ((-58.5, 7.4), (-31.5, 7.4)):
        put('crown of lights', lambda: crown(own('crown')), x, 0., .3*x, z)
        put('chain', lambda: chain(own('chain'), 20.6), x, 0., 0., z+1.55)
    put('crown of lights', None, 0., -21.7, 0., 7.6)
    put('chain long', lambda: chain(own('chain'), 23.6), 0., -21.7, 0., 9.15)
    for i in range(8):
        for s in (-1., 1.):
            for e in (-1., 1.):
                n = (i*3+int(e+s*2.)) % SHIELDS
                put(f'arms {n}', lambda: shield(own('arms', n), n), WEST+(i+.5)*BAY+e*2.95, s*(NAVE-.03), 0. if s < 0. else np.pi, 15.9)
    for x, s, n in ((EAST-BAY, 1., 0), (EAST-BAY, -1., 1), (EAST-2.*BAY, 1., 1), (EAST-2.*BAY, -1., 0)):
        put(f'cloth {n}', lambda: cloth(own('cloth', n), n), x, s*(NAVE-.36), 0. if s < 0. else np.pi, 7.6)
    # the stones of the graves lie among the flags
    rng = own('graves')
    for i in range(34):
        n = int(rng.integers(6))
        if i < 20:
            x, y = rng.uniform(-68., -18.), rng.uniform(-5., 5.)+(0. if i < 13 else 11.9*(1. if i % 2 else -1.)-.4)
        else:
            x, y = rng.uniform(-5., 5.), rng.uniform(11., 31.)*(1. if i % 2 else -1.)
        if min(np.hypot(*(np.array([x, y])-SHRINE)), abs(x+71.5)) > 3.2:
            put(f'grave {n}', lambda: slab(own('grave', n), n), x, y, rng.normal(0., .02), FLOOR+.006)
    # benches, what carries the dead to their graves, and chests
    for x, y, turn in ((-22., 3.9, .02), (-23.9, 3.8, -.03), (-22.1, 2.1, .0), (-24.1, 2.0, .03), (3.4, 26.8, up), (-3.5, 25., up)):
        put('form', lambda: made.form(own('form'), 2.2), x, y, turn, FLOOR)
        block(x, y, 1.12, .17, turn)

    class Bier:
        rng, made = own('bier'), None

        def put(self, mesh, *_, **__):
            self.made = mesh
    b = Bier()
    parish.bier(b, None, None)
    put('bier', lambda: b.made, -11.2, 29.7, up+.04, FLOOR)
    block(-11.2, 29.7, 1.36, .32, up)
    for n, (x, y, turn) in enumerate(((-12.9, 20.6, -up), (-12.9, 23.4, -up))):
        put(f'chest {n}', lambda: made.chest(own('chest', n), 1.5, .56, .66), x, y, turn, FLOOR)
        block(x, y, .80, .34, turn)
    # the south door stands open by day and by night
    put('door leaf', lambda: leaf(own('leaf')), 1.72, -END-.06, -.10, FLOOR)
    put('door leaf left', lambda: _other(leaf(own('leaf left'))), -1.72, -END-.06, .10, FLOOR)
    for s in (-1., 1.):
        block(s*1.76, -END+.76, .09, .82, -s*.10)
    lamps(inside)
    return shut


def _other(mesh):
    v, f = mesh.arrays()
    v = v.copy()
    v[:, [0, 3]] *= -1.
    out = kit.Mesh()
    out.parts, out.faces, out.count = [v], [f[:, ::-1]], len(v)
    return out


LAMPS = [(-13.3, -2.9, 4.3), (5.2, -4.2, 4.4), (5.2, 4.2, 4.4), (0., -28., 5.2), (0., 17., 5.2), (-24., 0., 5.4), (-42., 0., 5.4), (-60., 0., 5.4), (10.7, -21.75, 4.4),
         (10.7, 21.75, 4.4)]


def lamps(inside):
    """Lanterns on long cords, for the hours before day and after dusk."""
    for i, (x, y, z) in enumerate(LAMPS):
        at = inside.o+[x, y, z+FLOOR]
        inside.city.hang(tuple(at), (1., 0.))
        top = 8.8 if abs(x) > 8. and abs(y) > 8. else 29. if x < -8. else 32.
        put = f'cord {top:.0f} {z:.1f}'
        inside.put(put, lambda: _cord(top-z), x, y, 0., z+FLOOR)


def _cord(long):
    m = kit.Mesh()
    kit.rods(m, [[0., 0., 0.]], [[0., 0., long]], .009, [.20, .16, .10], 'cord', 5)
    return m


def floors():
    """The rooms one can walk in, from the crossing."""
    return [[(WEST+2.05, -AISLE+.42), (-8., -AISLE+.42), (-8., AISLE-.42), (WEST+2.05, AISLE-.42)],
            [(-SIDE+.42, -END+.30), (SIDE-.1, -END+.30), (SIDE-.1, END-.45), (-SIDE+.42, END-.45)],
            [(-1.62, -END-3.6), (1.62, -END-3.6), (1.62, -END+.6), (-1.62, -END+.6)]]


def piers():
    """Where stone stands on them."""
    out = []

    def add(x, y, r):
        out.append([(x+r*np.cos(q), y+r*np.sin(q)) for q in np.arange(12)*np.pi/6.])
    for s in (-1., 1.):
        for i in range(9):
            add(WEST+i*BAY+(i == 0), s*(NAVE+.5*THICK), 1.38)
        for e in (-1., 1.):
            add(e*7.75, s*7.75, 2.10)
            for k in range(4):
                add(e*(ARM+.5*WALL), s*(FIRST+k*STEP), 1.10)
    return out
