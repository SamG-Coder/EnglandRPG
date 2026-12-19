"""Shared local coordinates and fitted woodwork for the adjoining two interiors."""
import numpy as np

from aperture_craft import TAU, basis, colour, cos, mix, noise, ramp, section, sin, timber
import holding_yard_surface as surface
from holding_yard_forms import OAK, PALE, RIND, UP, X, Y, rectangle, rod

LAVA, FLEECE, FLAX, MEAL = 23, 24, 25, 26
ELM = np.array([.225, .134, .061])
RUBBED = np.array([.122, .067, .028])


class Site:
    """X runs along a board. Its working edge faces the room, towards +Y."""

    def __init__(self, ground, x, y, front, name, top):
        self.name, self.top = name, top
        self.origin = np.array([x, y, float(ground.height(x, y))])
        self.rotate = np.array([np.cross(front, UP), front, UP])

    def world(self, p):
        return self.origin+np.asarray(p) @ self.rotate

    def box(self, boxes, x0, y0, x1, y1):
        boxes.append(rectangle(self.world([[x0, y0, 0.], [x1, y1, 0.]]), .013))


class Group(surface.YardGroup):
    def __init__(self, site, part, family=surface.TIMBER):
        super().__init__(site.name+" | "+part, family)
        self.site = site

    def object(self):
        self.points = [self.site.world(p) for p in self.points]
        return super().object()


def plank(g, centre, length, breadth, thickness, key, tint=ELM):
    """Single cleft board, wear at the edges but a trued top for smaller objects."""
    profile = section(breadth, thickness, .0046, 10, 4, segments=4)
    y, z = profile.T
    t = np.r_[-.5, -.498, np.linspace(-.486, .485, 35), .496, .5][:, None]
    face = ramp(z, .21*thickness, .491*thickness)
    edge = ramp(abs(y), .376*breadth, .494*breadth)
    grain = noise(t*7.4, y*42., key)
    knock = np.maximum(0., -grain-.213)*edge
    tip = ramp(abs(t), .479, .50)
    x = t*length+.0021*tip*sin(72*y+key)-.0024*tip*knock
    dy = edge*(.0016*grain+.0008*cos(t*29.+key))
    dz = -.0011*knock-.0022*tip*face
    xyz = np.stack((x, y+dy, z+dz), axis=-1)+centre
    stain = (.843+.156*grain+.088*cos(y*308.+23*grain+key)-.228*tip-.209*knock)
    stain *= .83+.172*face
    g.grid(xyz, colour(tint, stain), .017+.011*face, .748-.105*face+.083*grain,
           around=True, caps=True)


def stock(g, p, q, w, h, key, tint=OAK, hint=UP):
    timber(g, p, q, w, h, key, udir=hint, cuts=(16, 3, 3), bevel=min(.005, .11*h),
           tint=tint, weather=.268, outside=False, wander=.00066,
           knot=np.linalg.norm(np.asarray(q)-p) > .715)


def bench(site, boxes, length, depth, thick, key):
    """Pegged end frames, front and back rails and a stretcher under the boards."""
    g = Group(site, "Pegged workboard with a through stretcher")
    x, y = length*.5-.115, depth*.5-.092
    h = site.top-thick
    for side in (-1, 1):
        plank(g, np.array([0., .25*depth*side, site.top-.5*thick]), length,
              depth*.5-.0007, thick, key+side, ELM*(.953+.119*side))
        for sign in (-1, 1):
            u, v = x*side, y*sign
            stock(g, [u+.037*side, v+.046*sign, -.007], [u, v, h+.006], .082, .074,
                  key+7*side+sign, OAK*.713, X)
            rod(g, [u, v, h-.047], [u, v, site.top+.0004],
                .0104, PALE*.483, end=.0091, steps=5, key=key+sign, sides=18)
            rod(g, [u, v-.041, h-.076], [u, v+.048, h-.076],
                .0084, PALE*.429, key=key+sign, sides=16)
        stock(g, [x*side, -y-.041, h-.043], [x*side, y+.041, h-.043],
              .091, .076, key+side*25, OAK*.81)
        stock(g, [-x, y*side, h-.052], [x, y*side, h-.052],
              .104, .057, key+side*15, OAK*.854)
        stock(g, [side*(x+.025), -y-.031, .206], [side*(x+.025), y+.031, .206],
              .078, .061, key+side*36, OAK*.64)
    stock(g, [-x-.111, 0., .212], [x+.111, 0., .212], .065, .056, key+116, OAK*.733)
    for side in (-1, 1):
        u = (x+.072)*side
        stock(g, [u, -.009, .147], [u+.004, .005, .283],
              .024, .037, key+side*169, PALE*.438, X)
    site.box(boxes, -length*.5, -depth*.5, length*.5, depth*.5)
    return g.object()


def turn(g, pivot, axis, shape, tint, family, key, *, gloss=.019, rough=.684,
         hint=None, jitter=.006, sides=72, bore=False, uv=None):
    """A solid turned profile or a ring with an open bore, dimensions in metres."""
    _, d, x, y = basis(np.array(axis, float), hint)
    a = TAU*np.arange(sides)/sides
    r, h = np.asarray(shape).T[:, :, None]
    direction = x*cos(a)[:, None]+y*sin(a)[:, None]
    line = .667*sin(5*a+key)+.43*cos(3*a+1.36*key)+.24*cos(9.*a+31.*h)
    size = r*(1.+jitter*line)
    xyz = np.asarray(pivot)+h[:, :, None]*d+size[:, :, None]*direction
    grain = .926+.082*line+.064*sin(811.*h+line+key)
    if bore:
        xyz, grain = np.concatenate((xyz, xyz[:1])), np.vstack((grain, grain[:1]))
    if uv is not None:
        chart = (xyz-pivot) @ np.array(uv).T
    else:
        chart = None
    blank = xyz-pivot if family == surface.CARVED and uv is not None else None
    g.grid(xyz, colour(tint, grain), gloss, rough, around=True, caps=not bore,
           material=family, cap_material=family, uv=chart, blank=blank)
