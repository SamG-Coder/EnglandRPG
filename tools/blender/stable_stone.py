"""Chalk for the yard of le Stable: worn blocks and dry walls. World metres, z up."""
from types import SimpleNamespace

import numpy as np

from aperture_craft import TAU, colour, cos, mix, noise, ramp, sin
from holding_build_parts import Piece
from holding_build_stone import courses, masonry, piece
from holding_rubble import PALE as CHALK
from holding_yard_forms import UP, lump
from holding_yard_surface import STONE

# Half the thickness of a wall, and how high its top lies over the ground.
HALF, TOP = .235, .585


def ring(a, b, count=72, power=5.):
    """A rectangle with rounded corners."""
    t = TAU*np.arange(count)/count
    c, s = cos(t), sin(t)
    return np.stack((a*np.sign(c)*abs(c)**(2./power), b*np.sign(s)*abs(s)**(2./power)), axis=1)


def block(g, p, along, size, key, tint=CHALK):
    """A hewn stone with worn and chipped edges. p is the middle of its foot."""
    w, d, h = size
    across = np.cross(UP, along)
    rows = np.array([(1., 0.), (1.015, .2), (1.01, .55), (1., .80), (.985, .91), (.955, .97), (.90, 1.),
                     (.62, 1.012), (.26, 1.006)])
    x, y = np.moveaxis(ring(.5*w, .5*d, 72, 7.)*rows[:, :1, None], 2, 0)
    z = h*rows[:, 1:]+0.*x
    broad = noise(x*3.1+key, y*3.3+z*2.7, key)
    fine = noise(x*11.+key, y*11.+z*9., key+1)
    chip = ramp(noise(x*5.7+key, y*5.9+z*4., key+2), .28, .75)*np.interp(rows[:, 1:], [.5, .97], [0., 1.])
    chip *= np.r_[np.ones(7), .3, 0.][:, None]
    swell = 1.+.03*broad+.012*fine-.05*chip
    x, y = x*swell, y*swell
    z = z+(.011*broad+.005*fine-.022*chip)*(rows[:, 1:] > 0.)
    dye = mix(colour(tint, 1.+.17*broad+.16*fine), [.205, .160, .108], .6*ramp(z+.03*broad, .13, .0))
    g.grid(p+x[..., None]*along+y[..., None]*across+z[..., None]*UP, dye, .013, .83, around=True, caps=True,
           material=STONE)


class Rubble:
    """What the masonry of the houses asks of its house."""

    def __init__(self, name, seed, spacing):
        self.spec = SimpleNamespace(name=name, stone_spacing=spacing)
        self.rng = np.random.default_rng(seed)
        self.groups = {}

    def key(self):
        return int(self.rng.integers(1, 10000))

    def group(self, label):
        if label not in self.groups:
            self.groups[label] = Piece(self.spec.name, label)
        return self.groups[label]


class Side:
    """A face, an end or the top of a dry wall: along it, into it and upwards
    as the masonry of the houses has it. It follows the ground."""

    def __init__(self, h, wall, origin, along, inward, up, length, long):
        self.h, self.wall, self.origin = h, wall, origin
        self.t, self.d, self.up = along, inward, up
        self.a, self.b, self.long = 0., length, long
        self.reverse = np.cross(along, inward) @ up < 0.

    def p(self, u, v, z):
        q = (self.origin+np.asarray(u)[..., None]*self.t+np.asarray(v)[..., None]*self.d
             + np.asarray(z)[..., None]*self.up)
        q[..., 2] += self.wall.bed(q)
        return q


class Wall:
    """A dry wall of chalk between two points of the yard."""

    def __init__(self, land, a, b):
        self.a = np.r_[np.asarray(a, float), 0.]
        self.length = float(np.linalg.norm(np.asarray(b, float)-a))
        self.along = (np.r_[np.asarray(b, float), 0.]-self.a)/self.length
        self.across = np.cross(UP, self.along)
        self.s = np.linspace(-.3, self.length+.3, round(self.length/.1)+7)
        line = self.a+self.s[:, None]*self.along
        feet = [land.height(*(line+t*self.across)[:, :2].T) for t in (-.3, 0., .3)]
        level = np.min(feet, axis=0)
        soft = np.convolve(np.pad(level, 4, mode='edge'), np.full(9, 1./9.), mode='valid')
        self.level = soft+.014*sin(self.s*1.9)+.009*sin(self.s*4.3+1.)

    def bed(self, q):
        return np.interp((q-self.a) @ self.along, self.s, self.level)

    def lay(self, h):
        d, e = self.along, self.across
        for sign in (-1., 1.):
            for lift in (-.115, .225):
                side = Side(h, self, self.a+sign*HALF*e+lift*UP, d, -sign*e, UP, self.length, True)
                masonry(side, 0., self.length)
        for start, inward in ((self.a, d), (self.a+self.length*d, -d)):
            for lift in (-.115, .225):
                end = Side(h, self, start-HALF*e+lift*UP, e, inward, UP, 2.*HALF, False)
                masonry(end, 0., 2.*HALF)
        # The flat way up, stones like those of a bed close the top.
        top = Side(h, self, self.a+TOP*UP-.151*1.13*e, d, -UP, 1.13*e, self.length, True)
        key = h.key()
        rng = np.random.default_rng(key)
        for rock in courses(.09, self.length-.09, rng, h.spec.stone_spacing):
            piece(top, h.group('Course work'), rock, rng, key)

    def spill(self, g, land, rng):
        """Bits that frost and hooves have knocked off."""
        for k in range(round(self.length*3.2)):
            p = self.a+rng.uniform(0., self.length)*self.along
            p = p+rng.choice((-1., 1.))*rng.uniform(.27, .52)*self.across
            r = rng.uniform(.018, .062)
            p[2] = land.height(*p[:2])+.18*r
            lump(g, p, r, r*.8, r*.62, CHALK*rng.uniform(.5, .95), 129+k, material=STONE)

    def holds(self, p):
        """Whether points lie so deep in the wall that nobody sees them."""
        q = p-self.a
        s, t = q @ self.along, q @ self.across
        z = q[:, 2]-self.bed(p)
        return (abs(t) < HALF-.115) & (s > .13) & (s < self.length-.13) & (z < TOP-.13)
