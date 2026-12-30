"""A quill, a brush and the layers that they leave on the skin.

Everything is in pixels of the finished sheet, x to the right and y down. Ink is
drawn S times as large and made smaller at the end. A layer of ink or paint holds
how much of it lies there, from 0 to 255; skin.py turns that into colour."""
import numpy as np
from PIL import Image, ImageDraw

S = 3                                # how much larger the ink is drawn
P = 2                                # the same for paint
NIB = np.radians(40.)                # the angle at which the edge of the nib is held
INKS = 'brown', 'red', 'blue', 'lead'
PAINTS = 'green', 'red', 'blue', 'white', 'ochre', 'umber', 'grey', 'pink', 'lime'


def smooth(points, step=1.):
    """A round line through points (Catmull and Rom), with even steps."""
    p = np.asarray(points, float)
    if len(p) > 2:
        q = np.concatenate([[2*p[0]-p[1]], p, [2*p[-1]-p[-2]]])
        t = np.linspace(0., 1., 9)[:-1, None]
        a, b, c, d = (q[i:len(q)-3+i, None] for i in range(4))
        p = .5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t**2+(3*b-a-3*c+d)*t**3)
        p = np.concatenate([p.reshape(-1, 2), q[-2:-1]])
    return even(p, step)


def even(points, step=1.):
    """The same line with corners an even step apart."""
    p = np.asarray(points, float)
    s = np.concatenate([[0.], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
    t = np.linspace(0., s[-1], max(2, int(np.ceil(s[-1]/step))+1))
    return np.stack([np.interp(t, s, p[:, i]) for i in (0, 1)], 1)


def drift(rng, n, long):
    """A slow wander about nothing, n numbers, one hill in about `long` of them."""
    k = max(3, int(n/max(long, 1.))+3)
    v = rng.normal(size=k)
    t = np.linspace(0., k-2.001, n)+rng.random()
    i = np.minimum(t.astype(int), k-2)
    f = t-i
    f = f*f*(3-2*f)
    return v[i]*(1-f)+v[i+1]*f


class Sheet:
    """The layers of one sheet, and the pen that writes on it."""

    def __init__(self, wide, high, seed):
        self.size = wide, high
        self.rng = np.random.default_rng(seed)
        self.ink = {k: Image.new('L', (wide*S, high*S)) for k in INKS}
        self.paint = {k: Image.new('L', (wide*P, high*P)) for k in PAINTS}
        self.inks = {k: ImageDraw.Draw(v) for k, v in self.ink.items()}
        self.paints = {k: ImageDraw.Draw(v) for k, v in self.paint.items()}
        self.left = 1.               # ink in the quill, 1 when it comes from the horn
        self.names, self.drawings = [], []

    def dip(self, long):
        """How dark the pen writes now, after `long` more pixels."""
        self.left -= long/2600.
        if self.left < .30+.25*self.rng.random():
            self.left = 1.
        return self.left

    def stroke(self, points, wide=1.5, ink='brown', wobble=.45, round_=True, press=(1.12, .72), thin=.42, dark=1., nib=NIB):
        """One stroke of the quill. `wide` is the edge of the nib, `thin` how thick
        it is beside that, `press` the weight at the beginning and at the end."""
        rng = self.rng
        p = smooth(points, .34) if round_ else even(points, .34)
        n = len(p)
        if wobble and n > 6:
            d = np.gradient(p, axis=0)
            d /= np.maximum(np.hypot(*d.T), 1e-6)[:, None]
            off = wobble*(drift(rng, n, 60.)*.7+drift(rng, n, 17.)*.3)
            p = p+off[:, None]*np.stack([-d[:, 1], d[:, 0]], 1)
        t = np.linspace(0., 1., n)
        weight = press[0]+(press[1]-press[0])*t+.13*drift(rng, n, 45.)
        weight *= np.minimum(1., .55+n*.34/9.)
        load = self.dip(n*.34)
        # wet where the pen is set down and where it stops, drier in between
        far = n*.34
        pool = .30*np.exp(-t*far/2.2)+.26*np.exp(-(1.-t)*far/1.8)
        ink_ = np.clip((.50+.34*load+pool+.09*drift(rng, n, 70.))*dark, .16, 1.)
        a = np.array([np.cos(nib), -np.sin(nib)])*.5*wide
        b = np.array([np.sin(nib), np.cos(nib)])*.5*wide*thin
        corner = np.array([a+b, a-b, -a-b, -a+b])
        quad = (p[:, None]+corner[None]*np.clip(weight, .3, 1.7)[:, None, None])*S
        fill = (255*ink_).astype(int).tolist()
        draw = self.inks[ink].polygon
        for q, f in zip(quad.reshape(n, 8).tolist(), fill):
            draw(q, fill=f)
        return p

    def lines(self, *many, **how):
        for one in many:
            self.stroke(one, round_=False, **how)

    def dot(self, x, y, r=1.4, ink='brown', dark=1.):
        rng = self.rng
        a = np.linspace(0., 2*np.pi, 9)[:-1]+rng.random()
        r = r*(1.+.22*rng.normal(size=8))
        self.inks[ink].polygon([(float((x+q*np.cos(k))*S), float((y+q*np.sin(k))*S)) for q, k in zip(r, a)],
                               fill=int(255*np.clip(dark*(.75+.25*self.left), 0., 1.)))

    def ragged(self, points, off=1., long=14.):
        """The edge of a wash: it follows the line, but not closely."""
        p = np.asarray(points, float)
        p = even(np.concatenate([p, p[:1]]), 2.5)[:-1]
        d = np.gradient(p, axis=0)
        d /= np.maximum(np.hypot(*d.T), 1e-6)[:, None]
        w = off*drift(self.rng, len(p), long/2.5)
        return p+w[:, None]*np.stack([-d[:, 1], d[:, 0]], 1)+self.rng.normal(size=2)*.6*off

    def wash(self, points, paint, much=.8, off=1.1, long=14.):
        """A patch of paint inside of a line."""
        q = self.ragged(points, off, long)*P
        self.paints[paint].polygon([tuple(v) for v in q.tolist()], fill=int(255*np.clip(much*(1.+.10*self.rng.normal()), .04, 1.)))

    def clear(self, points, paint=True):
        """What stands in front hides what is behind: nothing is drawn there."""
        p = np.asarray(points, float)
        for d in self.inks.values():
            d.polygon([tuple(v) for v in (p*S).tolist()], fill=0)
        if paint:
            for d in self.paints.values():
                d.polygon([tuple(v) for v in (p*P).tolist()], fill=0)

    def drawn(self, what, box, **more):
        """Remember where a drawing lies, for the game."""
        self.drawings.append(dict(id=what, box=[int(round(float(v))) for v in box], **more))


def box_of(points, grow=0.):
    p = np.asarray(points, float).reshape(-1, 2)
    return [*(p.min(0)-grow), *(p.max(0)+grow)]


def meets(a, b, gap=0.):
    return a[0] < b[2]+gap and b[0] < a[2]+gap and a[1] < b[3]+gap and b[1] < a[3]+gap
