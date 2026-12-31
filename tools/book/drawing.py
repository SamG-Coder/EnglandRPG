"""One small picture beside an entry, in the manner of the maps: a line of the quill,
flat washes, a little hatching on the side away from the light.

The measures run from -.5 to .5 across and from 0 to 1 upwards, so that the same
picture can be drawn small for a line and large for the page of the thing itself. The
quill does not grow with it. `fine` pictures get more of the small work."""
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter

from pen import P, even, smooth
from things import Spot


class Drawing(Spot):
    def __init__(self, sheet, x, y, size, pen=1.):
        super().__init__(sheet, x, y, size, .55/size)
        self.pen, self.fine = pen, size > 240
        self.body, self.holes = [], []                  # what the thing itself covers

    def line(self, *points, round_=True, wide=1., dark=1., inside=None, **how):
        """`inside` keeps the quill within what is covered there."""
        how = dict(wide=1.5*self.pen*wide, dark=dark, wobble=.3*self.pen, **how)
        if inside is None:
            self.s.stroke(self(*points), round_=round_ and len(points) > 2, **how)
            return
        q = self.path(points)
        i, j = np.clip((q*P).astype(int).T, 0, np.array(inside.shape)[::-1, None]-1)
        on = inside[j, i] > .5
        ends = np.nonzero(np.diff(np.concatenate([[False], on, [False]]).astype(int)))[0]
        for a, b in zip(ends[::2], ends[1::2]):
            if b-a > 3:
                self.s.stroke(q[a:b], round_=False, **how)

    def corners(self, *points, **how):
        self.line(*points, round_=False, **how)

    def path(self, points, round_=True):
        q = self(*points)
        return smooth(q, 1.5) if round_ and len(points) > 2 else even(q, 1.5)

    def area(self, paint, points, much=.8, round_=True, body=True):
        """A wash over a closed line. What lies below it is hidden."""
        q = self.path([*points, points[0]] if round_ else points, round_)
        self.s.clear(q)
        if body:
            self.body.append(q)
        if paint:
            self.s.wash(q, paint, much, .5*self.pen, 9.*self.pen)
        return q

    def hollow(self, points):
        """One sees through it there."""
        q = self.path([*points, points[0]])
        self.s.clear(q)
        self.holes.append(q)

    def hollow_only(self, points):
        """The same with corners, wherever it is."""
        q = np.stack([self.x+self.k*np.array(points)[:, 0], self.y-self.k*np.array(points)[:, 1]], 1)
        self.s.clear(q)
        self.holes.append(q)

    def tint(self, paint, points, much=.5, round_=True):
        """More paint on some part of it."""
        q = self.path([*points, points[0]] if round_ else points, round_)
        self.s.wash(q, paint, much, .5*self.pen, 8.*self.pen)

    def shape(self, paint, points, much=.8, round_=True, wide=1., dark=1., body=True):
        """A wash with a line round it."""
        self.area(paint, points, much, round_, body)
        self.line(*points, points[0], round_=round_, wide=wide, dark=dark, press=(1., .95))

    def hatch(self, a, b, n, dark=.6, wide=.62, much=1.):
        """Short lines from one edge towards another, as many as there is room for."""
        n = max(2, int(round(n*(1.7 if self.fine else 1.))))
        a, b = (even(np.array(q, float), .004) for q in (a, b))
        rng = self.s.rng
        for t in (np.arange(n)+.5)/n:
            t = np.clip(t+rng.normal()*.12/n, 0., 1.)
            p, q = (c[int(t*(len(c)-1))] for c in (a, b))
            self.line(tuple(p), tuple(p+(q-p)*much*(.72+.4*rng.random())), dark=dark, wide=wide, press=(1.1, .4))

    def dot(self, x, y, r=1.4, ink='brown', dark=1.):
        (q,) = self((x, y))
        self.s.dot(*q, r*self.pen, ink, dark)

    def ring(self, x, y, r, paint=None, much=.8, wide=1., tall=1., dark=1., **how):
        t = np.linspace(0, 2*np.pi, 17)[:-1]
        points = [(x+r*np.cos(k), y+r*tall*np.sin(k)) for k in t]
        if paint:
            self.area(paint, points, much)
        self.line(*points, points[0], wide=wide, dark=dark, press=(1., 1.), **how)

    def covers(self):
        """Where the thing itself lies, as large as the paint."""
        wide, high = self.s.size
        img = Image.new('L', (wide*P, high*P))
        draw = ImageDraw.Draw(img)
        for many, fill in ((self.body, 255), (self.holes, 0)):
            for q in many:
                draw.polygon([tuple(v) for v in (q*P).tolist()], fill=fill)
        return np.asarray(img, 'f4')/255.

    def shade(self, much=.34):
        """A thin wash along the edge that looks away from the light."""
        inside = self.covers()
        k = max(2, int(round(self.k*P*.030)))
        away = np.zeros_like(inside)
        away[k:, k:] = inside[:-k, :-k]
        there = np.zeros_like(inside)
        there[:-k, :-k] = inside[k:, k:]
        band = gaussian_filter(np.clip(inside-there, 0., 1.)*away, .22*k)*inside
        layer = self.s.paint['umber']
        dark = np.clip(np.asarray(layer, 'f4')+255*much*band, 0., 255.)
        layer.paste(Image.fromarray(dark.astype('u1')))

    def rod(self, a, b, half, paint='umber', much=.6, wide=1., ends=True, **how):
        """Something straight and thick from one point to another."""
        a, b = np.array(a, float), np.array(b, float)
        w = (b-a)/np.hypot(*(b-a))
        n = np.array([-w[1], w[0]])
        h0, h1 = half if isinstance(half, tuple) else (half, half)
        q = [tuple(v) for v in (a+n*h0, b+n*h1, b-n*h1, a-n*h0)]
        self.area(paint, q, much, False)
        self.line(q[0], q[1], wide=wide, **how)
        self.line(q[3], q[2], wide=wide, **how)
        if ends:
            self.line(q[1], q[2], wide=wide, **how)
            self.line(q[3], q[0], wide=wide, **how)


def turned(points, about, turn, size=1.):
    """The same points turned about one of them, in degrees against the clock."""
    c, s = np.cos(np.radians(turn))*size, np.sin(np.radians(turn))*size
    p = np.array(points, float)-about
    return [tuple(q) for q in np.stack([p[:, 0]*c-p[:, 1]*s, p[:, 0]*s+p[:, 1]*c], 1)+about]


def mirrored(points):
    return [(-x, y) for x, y in points]
