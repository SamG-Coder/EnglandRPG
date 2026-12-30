"""What is drawn on the sheets: houses, churches, walls, trees, hills, water.

Buildings stand upright and show their long side and a gable, roofs are red where
there are tiles, and what lies nearer to the lower edge hides what is behind it.
Each drawing is made anew with its own small faults. docs/history/map.md says from
which maps of the time the forms come. x, y is the middle of the foot of a thing."""
import numpy as np

from pen import box_of, drift, even, smooth


class Spot:
    """Turns the measures of a drawing, up and to the right from its foot, into
    the sheet, with a hand that never hits the same place twice."""

    def __init__(self, sheet, x, y, size, shake=.018):
        self.s, self.x, self.y, self.k, self.shake = sheet, x, y, size, shake
        self.far = []

    def __call__(self, *points):
        p = np.array(points, float)+self.s.rng.normal(size=(len(points), 2))*self.shake
        q = np.stack([self.x+self.k*p[:, 0], self.y-self.k*p[:, 1]], 1)
        self.far.append(q)
        return q

    def line(self, *points, round_=False, **how):
        self.s.stroke(self(*points), round_=round_, **how)

    def wash(self, paint, *points, much=.8, off=1.):
        self.s.wash(self(*points), paint, much, off, 9.)

    def clear(self, *points):
        self.s.clear(self(*points))

    def box(self):
        return box_of(np.concatenate(self.far), 1.)


def arch(w, h, x=0., y=0., pointed=.35):
    """The outline of a door or a window from foot to foot."""
    r = w/2
    return [(x-r, y), (x-r, y+h-r*1.1), (x-r*.72, y+h-r*.42), (x, y+h+r*pointed), (x+r*.72, y+h-r*.42), (x+r, y+h-r*1.1), (x+r, y)]


def merlons(x0, x1, y, n, h):
    """A battlement from left to right as one line."""
    out, w = [], (x1-x0)/(2*n-1)
    for i in range(n):
        a = x0+2*i*w
        out += [(a, y), (a, y+h), (a+w, y+h), (a+w, y)]
    return out


def house(sheet, x, y, size=24., roof='red', flip=None, long=1.35, storeys=1, smoke=False, dark=1.):
    """A house as the Gough Map has them: a gable, a long side and a roof."""
    rng = sheet.rng
    flip = rng.random() < .5 if flip is None else flip
    m = -1. if flip else 1.
    g, w, e, h = .42, long+.12*rng.normal(), .40+.20*(storeys-1), .92+.20*(storeys-1)+.05*rng.normal()
    o = -.5*w
    spot = Spot(sheet, x, y, size, .020)
    q = [(m*(o+a), b) for a, b in ((0, 0), (0, e), (g*.5, h), (w-g*.30, h), (w, e), (w, 0))]
    spot.clear(*q)
    f = lambda a, b: (m*(o+a), b)
    if roof == 'red':
        spot.wash('red', f(g, e), f(w-.02, e), f(w-g*.30, h), f(g*.5, h), much=.86, off=.9)
    elif roof == 'thatch':
        spot.wash('ochre', f(g, e), f(w, e), f(w-g*.30, h), f(g*.5, h), much=.95, off=1.1)
    elif roof == 'lead':
        spot.wash('grey', f(g, e), f(w, e), f(w-g*.30, h), f(g*.5, h), much=.8, off=.9)
    elif roof == 'turf':
        spot.wash('umber', f(g, e), f(w, e), f(w-g*.30, h), f(g*.5, h), much=.62, off=1.1)
    if rng.random() < .55:
        spot.wash('ochre' if rng.random() < .5 else 'umber', f(0, 0), f(0, e), f(g*.5, h*.95), f(g, e), f(g, 0), much=.28, off=1.)
    how = dict(wide=1.35, dark=dark)
    spot.line(f(0, e+.01), f(g*.5, h), f(g, e-.01), **how)
    spot.line(f(g*.5, h), f(w-g*.30, h), **how)
    spot.line(f(w-g*.30, h), f(w, e), **how)
    spot.line(f(g, e), f(w+.02, e), **how)
    for a in (0, g, w):
        spot.line(f(a, e), f(a, 0), **how)
    spot.line(f(-.03, 0), f(w+.04, 0.), **how)
    if roof in ('thatch', 'turf'):
        for a in np.linspace(g+.10, w-.14, int(3+4*(w-g))):
            t = .25+.5*rng.random()
            spot.line(f(a, e+.05), f(a-.10*t, e+(h-e)*t), wide=.9, dark=.55)
    if storeys > 1:
        spot.line(f(g, e*.55), f(w, e*.55), wide=1., dark=.8)
    # a door in the gable and holes for the light
    if rng.random() < .6:
        spot.line(*[f(a, b) for a, b in arch(.15, .26, g*.5, 0.)], wide=1.1, dark=dark)
    n = max(1, int(round((w-g)/.26)))
    for a in g+(np.arange(n)+.5)/n*(w-g):
        if rng.random() < .88:
            for b in ((.16, .38) if storeys > 1 else (.17,)):
                spot.line(f(a, b), f(a+.005, b+.10), wide=1.5, wobble=0., dark=dark)
    if smoke:
        spot.line(f(w*.6, h+.04), f(w*.66, h+.16), f(w*.58, h+.30), f(w*.68, h+.46), round_=True, wide=.9, dark=.5)
    return spot.box()


def cross(spot, x, y, h=.16, **how):
    spot.line((x, y), (x, y+h), **how)
    spot.line((x-h*.32, y+h*.64), (x+h*.32, y+h*.66), **how)


def church(sheet, x, y, size=40., top='spire', roof='red', flip=False, cell=True):
    """A parish church: nave, lower chancel to the east, and a tower at the west."""
    rng = sheet.rng
    m = -1. if flip else 1.
    f = lambda a, b: (m*a, b)
    spot = Spot(sheet, x, y, size, .012)
    how = dict(wide=1.45)
    t0, t1, n1, c1 = -.62, -.34, .28, .64
    e, h, high = .30, .56, .74+.10*rng.random()
    if cell:                                            # the chancel
        spot.clear(f(n1, 0), f(n1, .42), f(c1-.05, .42), f(c1, .23), f(c1, 0))
        spot.wash('red' if roof == 'red' else 'grey', f(n1, .22), f(n1, .42), f(c1-.07, .42), f(c1, .22), much=.85, off=.8)
        spot.line(f(n1, .42), f(c1-.07, .42), f(c1, .22), f(c1, 0), **how)
        spot.line(f(n1, .22), f(c1, .22), **how)
        for a in (.40, .52):
            spot.line(f(a, .06), f(a, .16), wide=1.7, wobble=0.)
        cross(spot, m*(c1-.06), .43, .11, wide=1.1)
    spot.clear(f(t1, 0), f(t1, h), f(n1-.05, h), f(n1+.02, e), f(n1+.02, 0))
    spot.wash('red' if roof == 'red' else 'grey', f(t1, e), f(t1, h), f(n1-.06, h), f(n1+.01, e), much=.88, off=.9)
    if roof == 'lead':
        spot.wash('blue', f(t1, h-.09), f(t1, h), f(n1-.06, h), f(n1-.03, h-.09), much=.45, off=.8)
        for a in np.linspace(t1+.06, n1-.06, 8):
            spot.line(f(a, h-.01), f(a+.02, e+.02), wide=.9, dark=.7)
    spot.line(f(t1, h), f(n1-.06, h), f(n1+.02, e), f(n1+.02, 0), **how)
    spot.line(f(t1, e), f(n1+.03, e), **how)
    for a in np.linspace(t1+.12, n1-.09, 4):
        spot.line(*[f(p, q) for p, q in arch(.062, .15, a, .08, .8)], wide=1.1)
    # the tower
    spot.clear(f(t0, 0), f(t0, high), f(t1, high), f(t1, 0))
    spot.line(f(t0, 0), f(t0, high), **how)
    spot.line(f(t1, 0), f(t1, high), **how)
    spot.line(f(t0-.02, high*.62), f(t1+.02, high*.62), wide=1.1)
    mid = .5*(t0+t1)
    for a in (mid-.055, mid+.055):
        spot.line(f(a, high*.72), f(a, high*.86), wide=2., wobble=0.)
    spot.line(*[f(p, q) for p, q in arch(.11, .20, mid, 0.)], wide=1.2)
    if top == 'spire':
        s = high+.50+.12*rng.random()
        spot.clear(f(t0-.02, high), f(mid, s), f(t1+.02, high))
        spot.wash('red' if roof == 'red' else 'blue', f(t0-.01, high), f(mid, s), f(t1+.01, high), much=.9, off=.8)
        spot.line(f(t0-.03, high), f(mid, s), **how)
        spot.line(f(mid, s), f(t1+.03, high), **how)
        spot.line(f(t0-.04, high), f(t1+.04, high), **how)
        cross(spot, m*mid, s, .15, wide=1.2)
    else:
        spot.line(*[f(p, q) for p, q in merlons(t0-.02, t1+.02, high, 3, .07)], **how)
        spot.line(f(t0-.03, high), f(t1+.03, high), wide=1.1)
        cross(spot, m*mid, high+.07, .13, wide=1.1)
    spot.line(f(t0-.05, 0), f(c1+.05 if cell else n1+.06, 0), wide=1.7)
    return spot.box()


def minster(sheet, x, y, size=190., crane=True):
    """York Minster in 1368 from the south: a long nave, the transept with its
    gable and five lights, the tower over the crossing, an old low choir and the
    new east end that is still being built."""
    spot = Spot(sheet, x, y, size, .0035)
    L, C = spot.line, spot.clear
    how = dict(wide=1.7)
    # new east end behind scaffolds
    C((.27, 0), (.27, .30), (.50, .30), (.50, 0))
    L((.50, 0), (.50, .27), (.475, .27), (.475, .235), (.44, .235), (.44, .30), (.40, .30), (.40, .24), (.36, .24), (.36, .28), (.33, .28), **how)
    for a in (.36, .43):
        L(*arch(.042, .17, a, .035, .9), wide=1.3)
        L((a, .04), (a, .19), wide=1.)
    for a in (.325, .395, .465, .525):
        L((a, -.004), (a+.004, .345), wide=1.1, dark=.75)
    for b in (.10, .20, .29):
        L((.315, b), (.535, b+.004), wide=1.1, dark=.75)
    if crane:
        L((.47, .29), (.47, .41), wide=1.6)
        L((.41, .375), (.56, .42), wide=1.6)
        L((.41, .376), (.47, .33), wide=1.1)
        L((.56, .42), (.56, .315), wide=.9, dark=.8)
        spot.wash('umber', (.552, .315), (.568, .315), (.568, .295), (.552, .295), much=.9)
        L((.552, .315), (.568, .315), (.568, .295), (.552, .295), (.552, .315), wide=1.)
    # the old choir
    C((.07, 0), (.07, .24), (.30, .24), (.31, .17), (.31, 0))
    spot.wash('blue', (.07, .17), (.07, .235), (.295, .235), (.31, .17), much=.75)
    L((.09, .235), (.295, .235), (.31, .165), (.31, 0), **how)
    L((.09, .165), (.312, .165), **how)
    for a in np.linspace(.115, .285, 9):
        L((a, .23), (a+.005, .172), wide=.9, dark=.65)
    for a in (.14, .19, .24, .285):
        L(*arch(.026, .09, a, .035, .1), wide=1.3)
    # the nave
    C((-.50, 0), (-.50, .33), (-.06, .33), (-.06, 0))
    spot.wash('blue', (-.49, .245), (-.485, .315), (-.06, .315), (-.06, .245), much=.85)
    spot.wash('blue', (-.49, .115), (-.485, .145), (-.06, .145), (-.06, .115), much=.7)
    L((-.49, .32), (-.06, .32), **how)
    L((-.49, .245), (-.06, .245), **how)
    L((-.50, .148), (-.06, .148), **how)
    L((-.50, .112), (-.06, .112), wide=1.2)
    for a in np.linspace(-.475, -.075, 18):
        L((a, .312), (a+.004, .252), wide=.9, dark=.65)
    for a in np.linspace(-.468, -.085, 8):
        L(*arch(.030, .075, a, .016, .7), wide=1.3)
        L((a, .02), (a, .085), wide=.9)
        L(*arch(.026, .058, a, .165, .8), wide=1.2)
    for a in np.linspace(-.495, -.06, 9):
        L((a, 0), (a, .185), wide=1.6)
        L((a-.006, .185), (a, .215), (a+.006, .185), wide=1.1)
        spot.wash('ochre', (a, 0), (a, .15), (a+.012, .15), (a+.012, 0), much=.45, off=.6)
    # the west front, which had no towers yet
    C((-.545, 0), (-.545, .27), (-.52, .36), (-.495, .27), (-.495, 0))
    L((-.545, 0), (-.545, .27), (-.52, .37), (-.495, .27), (-.495, 0), **how)
    L(*arch(.026, .13, -.52, .09, .8), wide=1.2)
    L(*arch(.022, .055, -.52, 0., .8), wide=1.2)
    cross(spot, -.52, .37, .05, wide=1.2)
    # the south transept
    C((-.075, 0), (-.075, .30), (.005, .415), (.085, .30), (.085, 0))
    L((-.075, 0), (-.075, .30), (.005, .415), (.085, .30), (.085, 0), **how)
    L((-.075, .30), (.085, .30), wide=1.2)
    a = np.linspace(0, 2*np.pi, 13)
    spot.wash('blue', *zip(.005+.026*np.cos(a), .345+.026*np.sin(a)), much=.7, off=.5)
    L(*zip(.005+.027*np.cos(a), .343+.027*np.sin(a)), round_=True, wide=1.3)
    for b in np.arange(0, np.pi, np.pi/4):
        L((.005+.024*np.cos(b), .343+.024*np.sin(b)), (.005-.024*np.cos(b), .343-.024*np.sin(b)), wide=.9)
    for a in np.linspace(-.053, .063, 5):
        L(*arch(.017, .125, a, .145, 1.), wide=1.2)
    spot.wash('umber', *arch(.040, .085, .005, 0., .7), much=.9)
    L(*arch(.044, .09, .005, 0., .7), wide=1.6)
    L(*arch(.022, .06, -.047, .02, .7), wide=1.1)
    L(*arch(.022, .06, .057, .02, .7), wide=1.1)
    # the tower over the crossing with its wooden spire
    C((-.066, .37), (-.066, .575), (.076, .575), (.076, .37), (.005, .425))
    L((-.066, .33), (-.066, .575), **how)
    L((.076, .33), (.076, .575), **how)
    for a in (-.036, .005, .046):
        L(*arch(.022, .10, a, .44, .8), wide=1.3)
        L((a, .445), (a, .53), wide=1.2)
    L((-.072, .43), (-.02, .43), wide=1.1)
    L((.03, .43), (.082, .43), wide=1.1)
    L(*merlons(-.072, .082, .575, 5, .026), **how)
    L((-.074, .575), (.084, .575), **how)
    spot.wash('blue', (-.052, .602), (.005, .86), (.062, .602), much=.95)
    L((-.054, .60), (.005, .875), **how)
    L((.005, .875), (.064, .60), **how)
    L((.005, .84), (-.010, .605), wide=.9, dark=.8)
    L((.005, .84), (.028, .605), wide=.9, dark=.8)
    cross(spot, .005, .875, .075, wide=1.6)
    spot.s.dot(*spot((.005, .945))[0], 2.6, 'red')
    L((-.57, 0), (.58, 0.), wide=2.1)
    return spot.box()


def tower(sheet, x, y, wide=22., high=44., n=3, roof=None, door=False, slits=2, wash=None):
    """A square tower with a battlement."""
    spot = Spot(sheet, x, y, 1., .35)
    w = wide/2
    spot.clear((-w, 0), (-w, high), (w, high), (w, 0))
    if wash:
        spot.wash(wash, (w*.35, 0), (w*.35, high), (w, high), (w, 0), much=.4)
    m = max(3.5, high*.10)
    spot.line((-w, 0), (-w, high), wide=1.5)
    spot.line((w, 0), (w, high), wide=1.5)
    spot.line(*merlons(-w-1.2, w+1.2, high, n, m), wide=1.5)
    spot.line((-w-1.6, high), (w+1.6, high), wide=1.2)
    for i in range(slits):
        a = (i-(slits-1)/2)*wide/(slits+.4)
        spot.line((a, high*.62), (a, high*.78), wide=1.8, wobble=0.)
    if door:
        spot.line(*arch(wide*.36, high*.32, 0., 0.), wide=1.4)
    if roof:
        spot.wash(roof, (-w*.8, high+m*.4), (0, high+w*1.5), (w*.8, high+m*.4), much=.9)
        spot.line((-w*.85, high+m), (0, high+w*1.55), wide=1.4)
        spot.line((0, high+w*1.55), (w*.85, high+m), wide=1.4)
    spot.line((-w-1, 0), (w+1, 0), wide=1.5)
    return spot.box()


def bar(sheet, x, y, size=62., banner=True):
    """A great gate: a passage between two round turrets with a battlement."""
    spot = Spot(sheet, x, y, size, .008)
    L = spot.line
    how = dict(wide=1.7)
    C = [(-.40, 0), (-.40, 1.0), (-.36, 1.12), (.36, 1.12), (.40, 1.0), (.40, 0)]
    spot.clear(*C)
    spot.wash('ochre', (-.28, .02), (-.28, .82), (.28, .82), (.28, .02), much=.40)
    for s in (-1, 1):
        spot.wash('grey', (s*.29, 0), (s*.29, .98), (s*.40, .98), (s*.40, 0), much=.38)
        L((s*.40, 0), (s*.40, .62), (s*.43, .70), (s*.43, 1.0), **how)
        L((s*.24, .70), (s*.24, 1.0), **how)
        L((s*.24, .70), (s*.27, .62), (s*.28, 0), wide=1.4)
        L((s*.23, .70), (s*.44, .70), wide=1.3)
        L(*merlons(s*.335-.12, s*.335+.12, 1.0, 3, .075), wide=1.5)
        L((s*.335-.125, 1.0), (s*.335+.125, 1.0), wide=1.2)
        L((s*.335, .78), (s*.335, .90), wide=1.8, wobble=0.)
        L((s*.335-.03, .84), (s*.335+.03, .84), wide=1.4, wobble=0.)
        L((s*.335, .22), (s*.335, .36), wide=1.7, wobble=0.)
    L(*merlons(-.22, .22, .86, 4, .07), **how)
    L((-.24, .86), (.24, .86), wide=1.2)
    for a in (-.10, .10):
        L(*arch(.07, .15, a, .60), wide=1.3)
    # the passage and its portcullis
    spot.wash('umber', *arch(.30, .42, 0., 0., .2), much=1.)
    L(*arch(.30, .42, 0., 0., .2), wide=2.1)
    for a in (-.085, 0., .085):
        L((a, .02), (a, .40-abs(a)*.6), wide=1.1)
    for b in (.13, .25):
        L((-.14, b), (.14, b), wide=1.1)
    L((-.46, 0), (.46, 0), wide=2.)
    if banner:
        L((.0, .93), (.0, 1.30), wide=1.3)
        spot.wash('red', (.01, 1.29), (.24, 1.25), (.16, 1.19), (.23, 1.13), (.01, 1.12), much=.95, off=.6)
        L((.0, 1.29), (.25, 1.25), (.17, 1.19), (.24, 1.13), (.0, 1.12), wide=1.1)
    return spot.box()


def wall(sheet, line, thick=11., out=1., merlon=6.2, wash='ochre', courses=2):
    """A city wall as one sees it on plans of the time: its foot on the inner side
    and the battlement standing outwards all the way round. `out` is 1 when the
    outer side lies to the left of the line."""
    rng = sheet.rng
    p = even(line, 1.)
    d = np.gradient(np.stack([np.convolve(np.pad(p[:, i], 4, 'edge'), np.ones(9)/9, 'valid') for i in (0, 1)], 1), axis=0)
    d /= np.maximum(np.hypot(*d.T), 1e-6)[:, None]
    n = out*np.stack([d[:, 1], -d[:, 0]], 1)
    top = p+n*thick
    crest = p+n*(thick+max(5., merlon*.85))
    sheet.clear(np.concatenate([p, crest[::-1]]))
    sheet.wash(np.concatenate([p, top[::-1]]), wash, .38, .9)
    sheet.stroke(p[::6], wide=1.7, press=(1., 1.))
    sheet.stroke(top[::6], wide=1.2, press=(1., 1.))
    at, up, path = 0., True, []
    while at < len(p)-1:
        step_ = merlon*(1.+.13*rng.normal())
        a, b = int(at), min(int(at+step_), len(p)-1)
        q = crest if up else top
        path += [q[a], q[b]]
        at += step_
        up = not up
    path = np.array(path)
    for k in range(0, len(path)-1, 16):
        sheet.stroke(path[k:k+17], round_=False, wide=1.35, wobble=.25, press=(1.05, .95))
    # a few joints of the stones
    for c in range(courses):
        for a in np.arange(5., len(p)-6., 7.5 if courses < 3 else 17.):
            if rng.random() < (.30 if courses < 3 else .62):
                i = int(a+2.*rng.normal()+8.*(c % 2)) % len(p)
                sheet.stroke([p[i]+n[i]*thick*(c+.12)/courses, p[i]+n[i]*thick*(c+.88)/courses], round_=False, wide=.95, dark=.6, wobble=0.)
        if c:
            mid = p+n*thick*c/courses
            for a in np.arange(3., len(p)-30., 24. if courses < 3 else 34.):
                if rng.random() < .75:
                    i = int(a+4.*rng.random())
                    sheet.stroke(mid[i:i+int(9+(13 if courses < 3 else 25)*rng.random()):3], wide=.9, dark=.55, wobble=.2)
    return box_of(np.concatenate([p, crest]))


def crown(sheet, x, y, r, lobes=6, paint='green', much=.5, dark=.9):
    """The leaves of a tree: a ring of small bows with some curls inside."""
    rng = sheet.rng
    a = np.sort(np.linspace(0, 2*np.pi, lobes+1)[:-1]+rng.normal(size=lobes)*.16)+rng.random()
    rr = r*(1.+.10*rng.normal(size=lobes))
    p = np.stack([x+rr*np.cos(a)*.98, y+rr*np.sin(a)*.86], 1)
    hull = []
    bows = []
    for i in range(lobes):
        q, w = p[i], p[(i+1) % lobes]
        m = .5*(q+w)
        o = m-np.array([x, y])
        o /= max(np.hypot(*o), 1e-6)
        s = w-q
        k = np.hypot(*s)*(.42+.10*rng.random())
        bow = np.array([q-o*.02*r, q+.16*s+o*k*.75, m+o*k, w-.16*s+o*k*.75, w-o*r*.10*rng.random()])
        bows.append(bow)
        hull.append(smooth(bow, 2.))
    hull = np.concatenate(hull)
    sheet.clear(hull)
    if paint:
        sheet.wash(hull, paint, much*(1.+.2*rng.normal()), 1.3)
    for bow in bows:
        sheet.stroke(bow, wide=1.25, dark=dark)
    for _ in range(max(1, int(lobes*.6*rng.random()+.8))):
        b, c = rng.random()*2*np.pi, .55*r*rng.random()
        u, v, k = x+c*np.cos(b), y+c*np.sin(b)*.8, .24*r*(1+.3*rng.random())
        sheet.stroke([(u-k, v+k*.3), (u-k*.6, v-k*.6), (u+k*.3, v-k*.7), (u+k*.8, v+k*.1)], wide=1., dark=.75*dark)
    return box_of(hull)


def tree(sheet, x, y, size=22., kind='oak', paint='green', dark=.9):
    """A tree with a trunk of two lines."""
    rng = sheet.rng
    lean, h = .10*size*rng.normal(), size*(.55+.08*rng.normal())
    if kind == 'fir':
        t = np.array([x+lean, y-size*1.25])
        sheet.clear([(x-size*.34, y-size*.18), t, (x+size*.34, y-size*.18)])
        sheet.wash([(x-size*.32, y-size*.18), t, (x+size*.32, y-size*.18)], paint, .62, 1.3)
        sheet.lines([(x, y), t], wide=1.3, dark=dark)
        for f in np.linspace(.22, .90, 6):
            w = size*.36*(1.08-f)
            c = np.array([x, y])+(t-np.array([x, y]))*f
            sheet.stroke([c+(-w, w*.55), c+(-w*.4, w*.05), c], wide=1.2, dark=dark)
            sheet.stroke([c, c+(w*.4, w*.05), c+(w, w*.55)], wide=1.2, dark=dark)
        return [x-size*.36, y-size*1.3, x+size*.36, y]
    w = size*(.055 if kind == 'birch' else .085)
    sheet.lines([(x-w*1.5, y), (x-w*.8, y-h*.5), (x-w*.7+lean*.6, y-h)], wide=1.2, dark=dark)
    sheet.lines([(x+w*1.6, y+.5), (x+w*.8, y-h*.45), (x+w*.8+lean*.6, y-h)], wide=1.2, dark=dark)
    r = size*(.30 if kind == 'birch' else .40)
    box = crown(sheet, x+lean, y-h-r*.62, r, int(5+3*rng.random()), paint, .55, dark)
    return [box[0], box[1], box[2], max(box[3], y)]


def great_tree(sheet, x, y, size=70., paint='green'):
    """A tree of the kind that stands for a whole forest on the Gough Map: a twisted
    trunk with round leaves as large as a house."""
    rng = sheet.rng
    k = size
    m = 1. if rng.random() < .5 else -1.
    f = lambda a, b: (x+m*a*k, y-b*k)
    sheet.wash([f(-.07, 0), f(-.04, .45), f(.05, .45), f(.08, 0)], 'umber', .5, 1.)
    sheet.stroke([f(-.13, 0), f(-.05, .10), f(-.03, .28), f(-.09, .45), f(-.20, .54)], wide=1.6)
    sheet.stroke([f(.14, 0), f(.05, .10), f(.06, .28), f(.11, .42), f(.22, .52)], wide=1.6)
    sheet.stroke([f(-.03, .50), f(.01, .38), f(.05, .50)], wide=1.3)
    sheet.stroke([f(-.01, .02), f(.02, .16), f(-.005, .30)], wide=1.1, dark=.7)
    out = []
    for a, b, r in ((-.27, .66, .21), (.27, .64, .21), (.0, .84, .23)):
        a, b, r = a+.02*rng.normal(), b+.02*rng.normal(), r*(1.+.07*rng.normal())
        t = np.linspace(0, 2*np.pi, 15)
        ring = np.array([f(a+r*np.cos(q), b+r*np.sin(q)*1.02) for q in t])
        sheet.clear(ring)
        sheet.wash(ring, paint, .62, 1.6)
        sheet.stroke(ring, wide=1.5)
        for q in np.linspace(.25, np.pi-.25, 7)+.06*rng.normal(size=7):    # hatching, as if each leaf were round
            s = -1. if a < 0 else 1.
            e = r*(.72+.16*rng.random())
            sheet.stroke([f(a, b-r*.86), f(a+s*.35*e*np.cos(q), b+.20*e*np.sin(q)), f(a+e*np.cos(q), b+e*np.sin(q)*.86)], wide=.95, dark=.7)
        out.append(ring)
    sheet.stroke([f(-.2, 0), f(0, .012), f(.22, 0)], wide=1.4)
    return box_of(np.concatenate(out+[np.array([f(-.2, 0), f(.22, 0)])]))


def hill(sheet, x, y, wide=60., high=40., paint='green', much=.4, rock=False):
    """One hill like a loaf or a tooth, dark on its right side."""
    rng = sheet.rng
    w, lean = wide/2, .08*wide*rng.normal()
    if rock:
        p = [(x-w, y), (x-w*.72, y-high*.42), (x-w*.45, y-high*.50), (x-w*.20+lean, y-high*.90), (x+lean, y-high),
             (x+w*.22+lean, y-high*.80), (x+w*.45, y-high*.55), (x+w*.74, y-high*.34), (x+w, y)]
    else:
        p = [(x-w, y), (x-w*.86, y-high*.52), (x-w*.45+lean, y-high*.93), (x+lean, y-high), (x+w*.48+lean, y-high*.90), (x+w*.86, y-high*.50), (x+w, y)]
    p = np.array(p)+rng.normal(size=(len(p), 2))*.02*wide
    line = smooth(p, 2.)
    sheet.clear(line)
    sheet.wash(line, paint, much, 1.8)
    sheet.stroke(p, wide=1.6)
    n = max(3, int(wide/7))
    for i in range(n):                                  # shade
        f = .52+.40*i/n+.02*rng.normal()
        a = line[int(np.clip(f, 0, .97)*(len(line)-1))]
        long = high*(.22+.30*rng.random())*(1.-.4*i/n)
        sheet.stroke([a+(-1.5, 2.), a+(-long*.18, long*.5), a+(-long*.42, long)], wide=1., dark=.62, press=(1., .5))
    return box_of(line)


def river(sheet, line, half, paint='green', waves=True, much=.80, quiet=()):
    """Water between two banks, with the lines of its waves. No waves run through the
    rings of `quiet`, where something will be written."""
    rng = sheet.rng
    p = smooth(line, 3.)
    h = np.interp(np.linspace(0, 1, len(p)), np.linspace(0, 1, len(np.atleast_1d(half))), np.atleast_1d(half)) if np.ndim(half) else np.full(len(p), float(half))
    d = np.gradient(p, axis=0)
    d /= np.maximum(np.hypot(*d.T), 1e-6)[:, None]
    n = np.stack([d[:, 1], -d[:, 0]], 1)
    a = p+n*(h+.6*drift(rng, len(p), 12.))[:, None]
    b = p-n*(h+.6*drift(rng, len(p), 12.))[:, None]
    body = np.concatenate([a, b[::-1]])
    sheet.clear(body)
    sheet.wash(body, paint, much, .8)
    for bank in (a, b):
        for k in range(0, len(bank)-3, 90):
            sheet.stroke(bank[k:k+92:4], wide=1.5, press=(1.05, .9))
    if waves and h.mean() > 5.:
        rows = max(1, int(h.mean()*2/7.5))
        for r in range(rows):
            f = (r+.5)/rows*2-1.
            k = int(20*rng.random())
            while k < len(p)-12:
                m = int(14+26*rng.random())
                q = p[k:k+m]+n[k:k+m]*(h[k:k+m]*f*.82+1.5*np.sin(np.arange(len(p[k:k+m]))*.85+rng.random()*6))[:, None]
                if len(q) > 5 and not any(inside(q[::4], r).any() for r in quiet):
                    sheet.stroke(q[::2], wide=1., dark=.62, wobble=.2)
                k += m+int(5+12*rng.random())
    return body


def inside(points, ring):
    """Which points lie within a ring of corners."""
    p, q = np.asarray(points, float), np.asarray(ring, float)
    a, b = q, np.roll(q, -1, 0)
    x, y = p[:, 0, None], p[:, 1, None]
    up = (a[:, 1] > y) != (b[:, 1] > y)
    with np.errstate(divide='ignore', invalid='ignore'):
        at = a[:, 0]+(y-a[:, 1])*(b[:, 0]-a[:, 0])/(b[:, 1]-a[:, 1])
    return (up & (x < at)).sum(1) % 2 == 1


def pool(sheet, outline, paint='green', much=.85, gap=9., reserve=True, quiet=()):
    """A pond or a loch: green with bands of waves through which the skin shines, as
    the Gough Map draws Loch Tay. No waves run through the boxes of `quiet`."""
    rng = sheet.rng
    p = smooth(np.concatenate([outline, outline[:1]]), 2.)
    sheet.clear(p)
    sheet.wash(p, paint, much, 1.)
    x0, y0, x1, y1 = box_of(p)
    for k, y in enumerate(np.arange(y0+gap*.8, y1-gap*.3, gap)):
        x = np.arange(x0, x1, 2.)
        q = np.stack([x, y+gap*.22*np.sin(x/7.+rng.random()*6)+gap*.10*drift(rng, len(x), 20.)], 1)
        ok = inside(q, p)
        for b in quiet:
            ok &= ~((q[:, 0] > b[0]) & (q[:, 0] < b[2]) & (q[:, 1] > b[1]) & (q[:, 1] < b[3]))
        for run in np.split(np.arange(len(x)), np.flatnonzero(np.diff(ok.astype(int)))+1):
            if ok[run[0]] and len(run) > 6:
                r = run[2:-2]
                if reserve and k % 2:
                    band = np.concatenate([q[r]-(0, gap*.20), q[r][::-1]+(0, gap*.20)])
                    sheet.wash(band, 'white', .55, .5)
                sheet.stroke(q[r][::3], wide=1.05, dark=.7)
    sheet.stroke(p[::4], wide=1.8, press=(1., 1.))
    return box_of(p)


def bridge(sheet, a, b, wide=14., arches=4, rise=.10, wash='ochre', wood=False):
    """A bridge from one bank to the other, seen from its side."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if a[0] > b[0]:
        a, b = b, a
    u = b-a
    long = np.hypot(*u)
    u = u/long
    up = np.array([u[1], -u[0]]) if u[0] > .35 else np.array([-1., 0.])*np.sign(u[1] or 1.)*-1.
    f = lambda s, h: a+u*s*long+up*h
    n = 13
    top = np.array([f(s, wide*.5+rise*long*np.sin(np.pi*s)) for s in np.linspace(0, 1, n)])
    low = np.array([f(s, -wide*.42+rise*long*np.sin(np.pi*s)*.85) for s in np.linspace(0, 1, n)])
    sheet.clear(np.concatenate([top, low[::-1]]))
    sheet.wash(np.concatenate([top, low[::-1]]), wash, .75, .8)
    mid = np.array([f(s, wide*.18+rise*long*np.sin(np.pi*s)) for s in np.linspace(0, 1, n)])
    for line, w in ((top, 1.6), (mid, 1.1), (low, 1.5)):
        sheet.stroke(line, wide=w)
    for i in range(arches):
        s0, s1 = (i+.14)/arches, (i+.86)/arches
        h = lambda s: rise*long*np.sin(np.pi*s)*.85-wide*.42
        if wood:
            for s in (s0, s1):
                sheet.lines([f(s, h(s)), f(s, h(s)-wide*.55)], wide=1.7)
            sheet.lines([f(s0, h(s0)-wide*.5), f(s1, h(s1))], wide=1.1)
        else:
            m = .5*(s0+s1)
            ring = [f(s0, h(s0)-wide*.30), f(s0+.06*(s1-s0), h(m)+wide*.02), f(m, h(m)+wide*.30), f(s1-.06*(s1-s0), h(m)+wide*.02), f(s1, h(s1)-wide*.30)]
            sheet.wash(smooth(ring, 2.), 'umber', .75, .5)
            sheet.stroke(ring, wide=1.6)
            if i:
                c = (i+0.)/arches
                sheet.lines([f(c-.016, h(c)-wide*.4), f(c, h(c)-wide*.72), f(c+.016, h(c)-wide*.4)], wide=1.3)
    return box_of(np.concatenate([top, low]), 2.)


def boat(sheet, x, y, size=30., sail=False, flip=False):
    """A boat with high ends, as Matthew Paris draws them."""
    m = -1. if flip else 1.
    spot = Spot(sheet, x, y, size, .012)
    f = lambda a, b: (m*a, b)
    hull = [f(-.60, .34), f(-.46, .10), f(-.20, 0), f(.20, 0), f(.46, .10), f(.60, .36), f(.40, .22), f(0, .16), f(-.40, .22)]
    if sail:
        s = [f(-.04, .92), f(.34, .82), f(.42, .52), f(.28, .30), f(-.04, .34)]
        spot.clear(*s)
        spot.wash('white', *s, much=.8)
        spot.wash('red', f(.06, .88), f(.14, .87), f(.18, .33), f(.10, .33), much=.75, off=.5)
        spot.line(f(-.04, .92), f(.34, .82), f(.42, .52), f(.28, .30), f(-.04, .34), round_=True, wide=1.4)
    spot.line(f(-.05, .18), f(-.05, 1.02), wide=1.7)
    spot.clear(*hull)
    spot.wash('umber', *hull, much=.55)
    spot.line(*hull[:6], round_=True, wide=1.7)
    spot.line(hull[5], *hull[6:], hull[0], round_=True, wide=1.4)
    spot.line(f(-.44, .16), f(-.18, .075), f(.20, .075), f(.46, .17), round_=True, wide=1., dark=.8)
    for a in (-.60, .60):
        b = .34 if a < 0 else .36
        spot.line(f(a, b), f(a*1.07, b+.08), f(a*1.0, b+.10), round_=True, wide=1.4)
    if not sail:
        spot.line(f(-.05, .98), f(-.50, .28), wide=.9, dark=.7)
        spot.line(f(-.05, .98), f(.52, .30), wide=.9, dark=.7)
    return spot.box()


def wheel(sheet, x, y, r=11.):
    """The wheel of a mill."""
    t = np.linspace(0, 2*np.pi, 15)
    ring = np.stack([x+r*np.cos(t), y+r*np.sin(t)], 1)
    sheet.clear(ring)
    sheet.stroke(ring, wide=1.7, press=(1., 1.))
    sheet.stroke(np.array([x, y])+(ring-(x, y))*.72, wide=1.1, press=(1., 1.))
    for a in np.linspace(0, 2*np.pi, 9)[:-1]+.2:
        sheet.lines([(x, y), (x+r*.98*np.cos(a), y+r*.98*np.sin(a))], wide=1.1)
        sheet.lines([(x+r*np.cos(a), y+r*np.sin(a)), (x+r*1.22*np.cos(a), y+r*1.22*np.sin(a))], wide=1.7)
    return box_of(ring, r*.25)


def deer(sheet, x, y, size=40., flip=False):
    """A stag on the run, for a forest where the king hunts."""
    m = -1. if flip else 1.
    spot = Spot(sheet, x, y, size, .006)
    f = lambda *p: [(m*a, b) for a, b in p]
    body = f((-.50, .62), (-.30, .70), (.02, .64), (.24, .70), (.36, .92), (.42, 1.08), (.52, 1.10), (.64, 1.00), (.62, .95), (.50, .94), (.44, .78),
             (.36, .54), (.22, .44), (-.08, .46), (-.30, .42), (-.46, .46), (-.53, .54))
    spot.clear(*body)
    spot.wash('umber', *body, much=.55)
    spot.line(*body, body[0], round_=True, wide=1.4)
    for leg in (((.30, .50), (.46, .34), (.62, .30), (.66, .24)), ((.22, .45), (.34, .24), (.50, .16), (.54, .10)),
                ((-.36, .46), (-.44, .26), (-.62, .14), (-.68, .05)), ((-.46, .48), (-.58, .30), (-.76, .24), (-.82, .16))):
        spot.line(*f(*leg), round_=True, wide=1.7, dark=.95)
    spot.line(*f((.42, 1.08), (.36, 1.26), (.20, 1.42), (.18, 1.54)), round_=True, wide=1.4)
    spot.line(*f((.44, 1.09), (.46, 1.28), (.38, 1.50), (.42, 1.62)), round_=True, wide=1.4)
    for p in (((.34, 1.29), (.42, 1.34)), ((.24, 1.38), (.12, 1.36)), ((.46, 1.28), (.56, 1.38)), ((.40, 1.46), (.50, 1.54))):
        spot.line(*f(*p), wide=1.2)
    spot.line(*f((-.50, .62), (-.58, .66), (-.56, .57)), round_=True, wide=1.3)
    spot.s.dot(*spot(*f((.53, 1.045)))[0], 1.1)
    return spot.box()


def sheep(sheet, x, y, size=17., flip=False):
    rng = sheet.rng
    m = -1. if flip else 1.
    f = lambda a, b: (x+m*a*size, y-b*size)
    for a in (-.30, -.18, .14, .27):
        sheet.lines([f(a, .30), f(a+.02*rng.normal(), 0)], wide=1.3)
    crown(sheet, x, y-size*.48, size*.40, 7, 'white', .7)
    head = [f(.34, .62), f(.48, .72), f(.64, .56), f(.60, .46), f(.44, .48)]
    sheet.clear(head)
    sheet.stroke(head+head[:1], wide=1.3)
    sheet.lines([f(.44, .70), f(.36, .60)], wide=1.4)
    return [x-size*.6, y-size, x+size*.7, y]


def mound(sheet, x, y, wide, high, paint='green', much=.55):
    """An earth mound for a castle or an old grave."""
    p = [(x-wide/2, y), (x-wide*.36, y-high*.62), (x-wide*.17, y-high), (x+wide*.17, y-high), (x+wide*.36, y-high*.62), (x+wide/2, y)]
    line = smooth(p, 2.)
    sheet.clear(line)
    sheet.wash(line, paint, much, 1.3)
    sheet.stroke(p, wide=1.6)
    for f in np.linspace(.10, .90, max(5, int(wide/9))):
        a = line[int(f*(len(line)-1))]
        c = np.array([x+(a[0]-x)*1.05, y])
        t = .30+.35*sheet.rng.random()
        if abs(f-.5) > .10:
            sheet.stroke([a+(c-a)*.12, a+(c-a)*(.12+t)], wide=1., dark=.65, press=(1., .5))
    return box_of(line)


def rock(sheet, x, y, wide, high, paint='umber', much=.45):
    """The rock below a castle: lumps before lumps with curls in them, as Matthew
    Paris puts them under Dover, and a flat top."""
    rng = sheet.rng
    top = [(x-wide*.48, y-high*.92), (x-wide*.2, y-high), (x+wide*.2, y-high*.98), (x+wide*.48, y-high*.92)]
    ring = np.concatenate([[(x-wide*.55, y), (x-wide*.52, y-high*.4)], smooth(top, 4.), [(x+wide*.53, y-high*.45), (x+wide*.56, y)]])
    sheet.clear(ring)
    sheet.wash(ring, paint, much, 1.6)
    sheet.wash([(x+wide*.16, y), (x+wide*.10, y-high*.9), (x+wide*.47, y-high*.90), (x+wide*.55, y)], 'grey', .35, 2.)
    sheet.stroke(top, wide=1.5)
    # three rows, the lowest last, and no two lumps alike
    for level, share in ((.44, 1.), (.20, 1.03), (0., 1.08)):
        c = x-wide*.5*share
        while c < x+wide*.5*share-high*.2:
            w = min(high*(.42+.55*rng.random()), x+wide*.5*share-c+4)
            h = high*(.36+.22*rng.random())
            f = y-high*level+2.*rng.normal()
            lean = w*.12*rng.normal()
            lump = [(c, f), (c+w*.06, f-h*.55), (c+w*.34+lean, f-h), (c+w*.70+lean, f-h*.86), (c+w*.97, f-h*.40), (c+w, f)]
            line = smooth(lump, 2.)
            sheet.clear(line, paint=False)
            sheet.stroke(lump, wide=1.5)
            n = int(2+3*rng.random())
            for k in range(n):
                a = line[int((.52+.38*k/n)*(len(line)-1))]
                sheet.stroke([a+(-1, 2), a+(-h*.12, h*.28), a+(-h*.26, h*(.38+.2*rng.random()))], wide=1., dark=.65, press=(1., .5))
            if rng.random() < .45:
                a, r = np.array([c+w*.36, f-h*.42]), h*.17
                sheet.stroke([a+(-r, r), a+(-r*1.1, -r*.4), a+(0, -r*1.1), a+(r, -r*.3), a+(r*.5, r*.5), a+(-r*.2, r*.2)], wide=1.1, dark=.8)
            c += w*(.72+.22*rng.random())
    sheet.stroke([(x-wide*.55, y-high*.02), (x-wide*.52, y-high*.45), (x-wide*.48, y-high*.92)], wide=1.6)
    sheet.stroke([(x+wide*.56, y-high*.02), (x+wide*.53, y-high*.45), (x+wide*.48, y-high*.92)], wide=1.6)
    return box_of(ring)


def grass(sheet, x, y, size=7., n=4):
    for a in np.linspace(-.5, .5, n):
        sheet.stroke([(x+a*size*.5, y), (x+a*size*.9, y-size*.6), (x+a*size*1.5, y-size*(1.-.3*abs(a)))], wide=1., dark=.6, press=(1.1, .5))


def pale(sheet, line, high=9., gap=5.5):
    """The fence of a park: cleft stakes with a rail."""
    p = even(line, gap)
    for q in p:
        h = high*(1+.12*sheet.rng.normal())
        sheet.lines([q, q+(.5*sheet.rng.normal(), -h)], wide=1.5, wobble=0.)
    sheet.stroke(p-(0, high*.62), wide=1.1)
    return box_of(np.concatenate([p, p-(0, high)]))


def scroll(sheet, box, ink='red'):
    """The frame of two rods with curled ends in which the Gough Map sets the names of
    counties and moors."""
    x0, y0, x1, y1 = box
    r = 5.
    for x, s in ((x0, -1.), (x1, 1.)):
        sheet.stroke([(x-s*r*.2, y0-r*.2), (x+s*r*.9, y0-r*1.2), (x+s*r*1.3, y0-r*.1), (x+s*.3, y0+r*.9), (x, y0+(y1-y0)*.5), (x-s*.3, y1-r*.9),
                      (x+s*r*1.3, y1+r*.1), (x+s*r*.9, y1+r*1.2), (x-s*r*.2, y1+r*.2)], ink=ink, wide=1.5)
    sheet.stroke([(x0-2, y0+1), (.5*(x0+x1), y0-1), (x1+3, y0+1)], ink=ink, wide=1.4)
    sheet.stroke([(x0-3, y1), (.5*(x0+x1), y1+1.5), (x1+2, y1-1)], ink=ink, wide=1.4)


def cathedral(sheet, x, y, size=110., towers=3, roof='lead', wash='ochre'):
    """A great church with two towers at its west end and one over the crossing."""
    spot = Spot(sheet, x, y, size, .005)
    L = spot.line
    how = dict(wide=1.6)
    paint = 'blue' if roof == 'lead' else 'red'

    def nave(x0, x1, h):
        spot.clear((x0, 0), (x0, h), (x1, h), (x1, 0))
        spot.wash(paint, (x0, h*.70), (x0, h*.98), (x1, h*.98), (x1, h*.70), much=.8, off=.9)
        L((x0, h), (x1, h), (x1+.015, h*.70), (x1+.01, 0), **how)
        L((x0, h*.70), (x1+.015, h*.70), **how)
        for a in np.arange(x0+.03, x1-.01, .035):
            L((a, h*.98), (a+.004, h*.73), wide=.9, dark=.65)
        for a in np.arange(x0+.045, x1-.02, .065):
            L(*arch(.030, h*.40, a, h*.12, .1), wide=1.3)

    def one(c, w, h, spike=False):
        spot.clear((c-w, 0), (c-w, h), (c+w, h), (c+w, 0))
        spot.wash(wash, (c+w*.3, 0), (c+w*.3, h), (c+w, h), (c+w, 0), much=.35, off=.8)
        L((c-w, 0), (c-w, h), **how)
        L((c+w, 0), (c+w, h), **how)
        for b in (.36, .66):
            L((c-w, h*b), (c+w, h*b), wide=1.1)
        for a in (c-w*.42, c+w*.42):
            L(*arch(w*.42, h*.18, a, h*.72, .1), wide=1.3)
        L(*merlons(c-w-.008, c+w+.008, h, 3, .035), **how)
        if spike:
            spot.clear((c-w, h+.03), (c, h+.30), (c+w, h+.03))
            spot.wash(paint, (c-w*.9, h+.03), (c, h+.30), (c+w*.9, h+.03), much=.9, off=.8)
            L((c-w, h+.03), (c, h+.31), (c+w, h+.03), **how)
            cross(spot, c, h+.31, .06, wide=1.4)
    nave(.10, .47, .30)
    nave(-.40, .02, .33)
    one(.05, .075, .62 if towers > 1 else .52, towers == 1)
    spot.clear((-.01, 0), (-.01, .30), (.05, .40), (.11, .30), (.11, 0))
    L((-.01, 0), (-.01, .30), (.05, .40), (.11, .30), (.11, 0), **how)
    L(*arch(.05, .17, .05, .08, .1), wide=1.4)
    if towers > 1:
        one(-.36, .055, .50, True)
        one(-.47, .055, .52, True)
    L((-.55, 0), (.52, 0), wide=1.9)
    return spot.box()


def wolf(sheet, x, y, size=40., flip=False):
    """A wolf with a long tail, as one stands beside the name of Sutherland."""
    m = -1. if flip else 1.
    spot = Spot(sheet, x, y, size, .006)
    f = lambda *p: [(m*a, b) for a, b in p]
    body = f((-.46, .52), (-.20, .58), (.10, .56), (.28, .62), (.38, .76), (.42, .86), (.48, .76), (.60, .72), (.76, .62), (.74, .56), (.56, .55), (.46, .44),
             (.34, .34), (.08, .36), (-.22, .38), (-.42, .34), (-.50, .42))
    spot.clear(*body)
    spot.wash('grey', *body, much=.75)
    spot.line(*body, body[0], round_=True, wide=1.4)
    for leg in (((.34, .38), (.40, .20), (.36, .06), (.46, .0)), ((.22, .38), (.20, .20), (.14, .06), (.24, .0)),
                ((-.32, .38), (-.40, .22), (-.34, .08), (-.24, .0)), ((-.44, .38), (-.56, .20), (-.52, .06), (-.42, .0))):
        spot.line(*f(*leg), round_=True, wide=1.7)
    spot.line(*f((-.48, .50), (-.66, .52), (-.80, .36), (-.86, .20)), round_=True, wide=2.4)
    spot.line(*f((.58, .60), (.70, .60)), wide=1.1)
    spot.s.dot(*spot(*f((.52, .70)))[0], 1.2)
    return spot.box()


def fish(sheet, x, y, size=26., flip=False):
    m = -1. if flip else 1.
    f = lambda *p: np.array([(x+m*a*size, y-b*size) for a, b in p])
    body = f((-.5, 0), (-.2, .16), (.2, .17), (.5, .02), (.2, -.13), (-.2, -.12), (-.5, 0))
    sheet.clear(smooth(body, 2.))
    sheet.wash(smooth(body, 2.), 'white', .7, .6)
    sheet.stroke(body, wide=1.3)
    sheet.stroke(f((-.48, 0), (-.70, .16), (-.64, 0), (-.72, -.14), (-.48, 0)), wide=1.3)
    sheet.stroke(f((.26, .12), (.20, 0), (.27, -.10)), wide=1.)
    sheet.dot(*f((.36, .05))[0], 1.1)
    for a in (-.2, -.06, .08):
        sheet.stroke(f((a, .08), (a-.05, 0), (a, -.07)), wide=.9, dark=.7)
    return box_of(body, 3.)


def cow(sheet, x, y, size=30., flip=False, paint='umber'):
    """A small black or brown cow with long horns, grazing."""
    m = -1. if flip else 1.
    spot = Spot(sheet, x, y, size, .008)
    f = lambda *p: [(m*a, b) for a, b in p]
    for leg in (-.40, -.28, .20, .32):
        spot.line(*f((leg, .30), (leg+.01, 0)), wide=1.7)
    body = f((-.52, .62), (-.30, .70), (.10, .66), (.34, .70), (.48, .56), (.58, .36), (.70, .16), (.78, .06), (.68, .03), (.56, .14), (.42, .28), (.10, .26), (-.30, .26), (-.50, .36))
    spot.clear(*body)
    spot.wash(paint, *body, much=.85)
    spot.line(*body, body[0], round_=True, wide=1.4)
    spot.line(*f((.58, .36), (.62, .50), (.74, .54)), round_=True, wide=1.4)
    spot.line(*f((.54, .40), (.50, .56), (.58, .66)), round_=True, wide=1.4)
    spot.line(*f((-.52, .62), (-.60, .44), (-.58, .18), (-.62, .12)), round_=True, wide=1.3)
    return spot.box()


def pony(sheet, x, y, size=32., flip=False):
    """A garron, short and sturdy, with a thick mane."""
    m = -1. if flip else 1.
    spot = Spot(sheet, x, y, size, .008)
    f = lambda *p: [(m*a, b) for a, b in p]
    for leg in ((-.36, .32, -.40), (-.24, .32, -.22), (.18, .32, .16), (.28, .32, .32)):
        spot.line(*f((leg[0], leg[1]), (leg[2], .16), (leg[2]+.01, 0)), wide=1.7)
    body = f((-.46, .58), (-.26, .68), (.02, .60), (.20, .68), (.36, .90), (.46, .96), (.56, .90), (.70, .70), (.66, .62), (.54, .68), (.44, .66), (.38, .46), (.24, .30),
             (-.06, .32), (-.34, .30), (-.46, .42))
    spot.clear(*body)
    spot.wash('ochre', *body, much=.95)
    spot.line(*body, body[0], round_=True, wide=1.4)
    for k in range(5):
        a = .20+.05*k
        spot.line(*f((a, .68+.05*k), (a-.07, .56+.05*k)), wide=1.2)
    spot.line(*f((-.46, .56), (-.58, .44), (-.56, .16)), round_=True, wide=2.2)
    spot.line(*f((.44, .96), (.46, 1.04)), wide=1.3)
    return spot.box()


def dyke(sheet, line, wide=8.):
    """A bank of turf and stones."""
    rng = sheet.rng
    p = smooth(line, 1.)
    d = np.gradient(p, axis=0)
    d /= np.maximum(np.hypot(*d.T), 1e-6)[:, None]
    n = np.stack([d[:, 1], -d[:, 0]], 1)*wide/2
    ring = np.concatenate([p+n, (p-n)[::-1]])
    sheet.clear(ring)
    sheet.wash(ring, 'umber', .30, .8)
    for q in (p+n, p-n):
        for k in range(0, len(q)-3, 70):
            sheet.stroke(q[k:k+72:4], wide=1.35, wobble=.9, press=(1.05, .9))
    for i in np.arange(4., len(p)-4., 6.5):
        i = int(i+2.*rng.normal())
        if 0 < i < len(p) and rng.random() < .75:
            a, b = (.9, -.1) if rng.random() < .5 else (.1, -.9)
            sheet.stroke([p[i]+n[i]*a, p[i]+n[i]*b+d[i]*2.*rng.normal()], round_=False, wide=1., dark=.7, wobble=0.)
    return box_of(ring)


def peats(sheet, x, y, size=26.):
    """A stack of cut peat and the black bank that it came from."""
    spot = Spot(sheet, x, y, size, .02)
    spot.clear((-.55, 0), (-.42, .52), (.42, .52), (.55, 0))
    spot.wash('umber', (-.55, 0), (-.42, .52), (.42, .52), (.55, 0), much=1.)
    spot.line((-.57, 0), (-.42, .53), (.42, .53), (.57, 0), (-.57, 0), wide=1.4)
    for k, b in enumerate((.13, .26, .39)):
        w = .54-.10*k
        spot.line((-w, b), (w, b), wide=1.1)
        for a in np.arange(-w+.10*(k % 2), w, .20):
            spot.line((a, b), (a, b-.12), wide=1.)
    return spot.box()


def lumps(sheet, line, size=20., paint='umber', much=.5, inner=None):
    """Broken rock along a shore: small upright lumps one beside the other."""
    rng = sheet.rng
    p = even(line, 1.)
    at, out = 0., []
    while at < len(p)-2:
        k = size*(.65+.75*rng.random())
        out.append((p[int(at)]+(1.5*rng.normal(), 2.5*rng.normal()), k))
        at += k*(.55+.25*rng.random())
    for (x, y), k in sorted(out, key=lambda q: q[0][1]):
        h = k*(.7+.5*rng.random())
        q = [(x-k*.5, y+k*.18), (x-k*.44, y-h*.45), (x-k*.12, y-h), (x+k*.26, y-h*.86), (x+k*.50, y-h*.30), (x+k*.52, y+k*.18)]
        ring = smooth(q, 2.)
        sheet.clear(ring)
        sheet.wash(ring, paint, much*(.8+.5*rng.random()), .9)
        sheet.stroke(q, wide=1.45)
        for f in (.58, .74):
            a = ring[int(f*(len(ring)-1))]
            sheet.stroke([a+(-1, 2), a+(-k*.12, h*.42)], wide=1., dark=.7, press=(1., .5))
