"""East Row. Work locally with the board facing +Y until final placement."""
import numpy as np
from mathutils import Matrix

from aperture_craft import colour, cos, noise, ramp, section, sin
from holding_neighbours_forms import ELM, plank, stock
from holding_yard_forms import OAK, PALE, UP, X, Y, rod
from holding_yard_surface import TIMBER, YardGroup


class Frame:
    def __init__(self, site, name, u, v, height, front):
        self.name = "E1 "+name
        self.site = site
        self.h = height
        self.base = np.array([u, v, .0])
        self.axes = np.array([np.cross(front, UP), front, UP])

    def world(self, p):
        local = self.base+np.asarray(p) @ self.axes
        x, y = self.site.xy(*local[..., :2].T)
        return np.stack((x, y, local[..., 2]+self.site.centre[2]), axis=-1)

    def pose(self):
        mat = np.eye(4)
        mat[:3, 3] = self.world([0., 0., 0.])
        mat[:3, :3] = (self.world(np.eye(3))-mat[:3, 3]).T
        return Matrix(mat.tolist())

    def box(self, walls, x, y, w, d):
        # Subdivide across the rotated plank. Avoid triangular dead ground
        # at both ends of a long seat and beside the passage through E1.
        a = np.linspace(x-.5*w, x+.5*w, 1+int(np.ceil(w/.265)))
        b = np.linspace(y-.5*d, y+.5*d, 1+int(np.ceil(d/.263)))
        aa, bb = np.meshgrid(a, b)
        uv = np.stack((aa.ravel(), bb.ravel(), np.zeros(aa.size)), axis=1)
        p = self.world(uv)[:, :2].reshape(*aa.shape, 2)
        corners = np.stack((p[:-1, :-1], p[1:, :-1], p[1:, 1:], p[:-1, 1:]))
        bounds = np.concatenate((corners.min(0)-.008, corners.max(0)+.008), axis=2)
        walls.extend(bounds.reshape(-1, 4).tolist())


class Part(YardGroup):
    def __init__(self, site, label, family=TIMBER):
        self.frame = site
        super().__init__(site.name+" | "+label, family)

    def object(self):
        obj = super().object()
        obj.matrix_world = self.frame.pose()
        obj["holding_plot"] = self.frame.site.key
        return obj


def board(site, walls, length, depth, key, narrow=False):
    """Two independent plank trestles fitted across a low work board."""
    g = Part(site, "Cleft board, pegged end frames and worn feet")
    h = site.h
    if narrow:
        plank(g, np.array([.0, .0, h-.025]), length, depth, .05, key, ELM*.802)
    else:
        for sign in (-1, 1):
            plank(g, np.array([.0, sign*depth*.25, h-.026]),
                  length, .5*depth-.00055, .052, key+sign, ELM*(.847+.076*sign))
    a = .5*length-.128
    b = .5*depth-.077
    for side in (-1, 1):
        x = a*side
        stock(g, [x, -b-.044, h-.088], [x, b+.044, h-.088],
              .079, .075, key+side, OAK*.718)
        for sign in (-1, 1):
            y = b*sign
            stock(g, [x+.037*side, y+.037*sign, -.011], [x, y, h-.086],
                  .069, .061, key+side*17+sign, OAK*.65, X)
            rod(g, [x, y, h-.154], [x, y, h-.00013], .0087,
                PALE*.541, end=.0079, key=key+17, steps=5, sides=18)
            rod(g, [x-.04, y, h-.107], [x+.04, y, h-.107], .0076,
                PALE*.461, key=key+sign, steps=4, sides=16)
        stock(g, [x+.026*side, -b-.047, .172], [x+.026*side, b+.047, .172],
              .048, .058, key+15*side, ELM*.581)
        stock(g, [x+.016*side, .0, .182], [x, .0, h-.112],
              .041, .052, key+54*side, OAK*.753, X)
        stock(g, [x, .0, h-.317], [x-.274*side, .0, h-.099],
              .059, .046, 45+side, ELM*.667, Y)
    stock(g, [-a-.078, .0, h-.11], [a+.078, .0, h-.11],
          .052, .079, key+88, OAK*.61)
    for side in (-1, 1):
        x = side*(a+.054)
        stock(g, [x-side*.004, .0, h-.169], [x+side*.002, .0, h-.057],
              .017, .029, key+side, PALE*.721, X)
    g.object()
    site.box(walls, 0., 0., length, depth)


def seat(site, walls):
    """Three bored sockets in a short shaped seat with two clipped corners."""
    g = Part(site, "Low seat and split pegs")
    # Shape the ends more heavily where a knee has worn down the front.
    profile = section(.286, .058, .0086, 14, 3, 4)
    v, w = profile.T
    x = np.r_[-.193, -.19, -.183, np.linspace(-.179, .179, 48), .183, .19, .193][:, None]
    bevel = ramp(abs(x), .13, .194)
    y = v*(1.-.273*bevel)+.0022*sin(22*x)+.0016*sin(63*x+v*3.)
    top = ramp(w, .017, .029)
    z = .379+w-.006*top*bevel-.004*top*cos(13*x)+.0014*noise(x*31., v*17., 55)
    xyz = np.stack((x+0.*y, y, z), axis=2)
    tint = .826+.158*noise(x*16., y*59., 513)-.19*top*(1.-bevel)
    g.grid(xyz, colour(ELM, tint), .025+.045*top, .696-.12*top,
           around=True, caps=True)
    for k, (u, v) in enumerate(((-.114, -.061), (.114, -.061), (.0, .086))):
        top = np.array([u, v, .401])
        base = np.array([1.31*u, 1.49*v, -.008])
        rod(g, base, top, .031, OAK*.73, sides=26, steps=11, key=41+k, end=.024)
        rod(g, top-.047*UP, top+.006*UP, .0089, PALE*.561, sides=20, key=k)
    g.object()
    site.box(walls, .0, .0, .393, .322)
