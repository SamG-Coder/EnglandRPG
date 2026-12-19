"""Small fitted forms for the H01 yard. Dimensions in metres, linear reflectance."""
import numpy as np

import holding_yard_surface as surface
from aperture_craft import TAU, basis, colour, noise, ramp, sin, cos

UP = np.array([0., 0., 1.])
X = np.array([1., 0., 0.])
Y = np.array([0., 1., 0.])
OAK = np.array([.204, .118, .054])
PALE = np.array([.414, .265, .124])
RIND = np.array([.105, .065, .038])
RUST = np.array([.068, .043, .031])
IRON = np.array([.037, .033, .031])
STRAW = np.array([.46, .287, .098])


def foot(ground, x, y, bury=0.):
    return np.array([x, y, ground.height(x, y)-bury], float)


def rectangle(points, margin):
    xy = np.asarray(points)[:, :2]
    return np.r_[xy.min(0)-margin, xy.max(0)+margin].tolist()


def stem(g, path, radius, rgb, sides=6, rough=.78, gloss=.015, key=0, oval=1., hint=None, material=None):
    """Follow the centreline of a bent rod or a stem using an elliptical section."""
    path = np.asarray(path, float)
    direction = np.empty_like(path)
    direction[0], direction[-1] = path[1]-path[0], path[-1]-path[-2]
    direction[1:-1] = path[2:]-path[:-2]
    direction /= np.linalg.norm(direction, axis=1)[:, None]
    if hint is None:
        hint = np.eye(3)[np.abs(direction).max(0).argmin()]
    v = np.cross(direction, hint)
    v /= np.linalg.norm(v, axis=1)[:, None]
    u = np.cross(v, direction)
    extent = np.max(radius)
    sides = max(sides, 18 if extent > .038 else 14 if extent > .012 else
                10 if extent > .006 else 8)
    theta = np.arange(sides)*TAU/sides+.84*key
    r = np.broadcast_to(radius, (len(path),))
    sweep = u[:, None]*cos(theta)[:, None]+v[:, None]*sin(theta)[:, None]*oval
    station = np.linspace(0., 1., len(path))[:, None]
    stripe = sin(theta*3.+key*4.9+station*2.)
    scar = cos(theta*2.+station*9.+key*.43)
    xyz = path[:, None]+(r[:, None]*(1.+.042*stripe+.023*scar))[:, :, None]*sweep
    albedo = colour(rgb, .965+.138*stripe+.071*scar)
    g.grid(xyz, albedo, gloss, rough+.03*stripe, around=True, caps=True, material=material)


def rod(g, p, q, radius, rgb, sides=6, end=None, key=0, bow=0., steps=3, **kwargs):
    t = np.linspace(0., 1., steps)
    p, q = np.asarray(p), np.asarray(q)
    line = p+t[:, None]*(q-p)+sin(t*np.pi)[:, None]*bow
    stem(g, line, radius+(end-radius)*t if end is not None else radius,
         rgb, sides=sides, key=key, **kwargs)


def wrap(g, centre, axis, u, v, turns, width, length, tint, key, ends=False, material=surface.CORD):
    """Binding on a round or slightly elliptical bundle with crossed-off ends."""
    _, axis, x, y = basis(axis)
    t = np.linspace(-.5, .5, 1+int(turns*24))
    a = t*turns*TAU+key*.7
    line = (centre+u*cos(a)[:, None]*x+v*sin(a)[:, None]*y+
            length*(t+.06*sin(2*a+key))[:, None]*axis)
    stem(g, line, width, tint, sides=6, key=key, hint=axis, material=material)
    if ends:
        for j, p in enumerate((line[-1], line[0])):
            d = (p-centre)*.088
            stem(g, [p, p+d-.017*UP, p+d*1.4-.071*UP+.018*(-1)**j*x],
                 [width, width*.89, width*.51], tint, key=key+j, material=material)


def lump(g, c, rx, ry, rz, tint, key, sides=6, rough=.86, gloss=.012, axis=UP, material=None):
    """A small chipped stone, earth crumb, bulb or forged head."""
    _, z, x, y = basis(axis)
    sides = max(sides, 10 if axis is not UP else 7)
    a = np.arange(sides)*TAU/sides+key*.91
    b = np.array([-.81, -.16, .51, .89])[:, None]
    k = (1.+.161*sin(2*a+key)+.183*cos(3*a+b*2.-key))
    outline = rx*cos(a)[:, None]*x+ry*sin(a)[:, None]*y
    points = (np.asarray(c)+(np.sqrt(1.-b*b)*k)[:, :, None]*outline+
              z*rz*(b+.1*sin(a*2+key))[:, :, None])
    g.grid(points, colour(tint, k), gloss, rough, around=True, caps=True, material=material)


def cut_pole(g, p, q, r, key, bark=RIND, sap=PALE, sides=12, oval=1., split=False, material=surface.BARK):
    """Dark peeled bark, a thin cambium, fresh growth rings and radial end checks."""
    length, axis, u, v = basis(np.asarray(q)-p)
    sides = max(sides, 26 if r >= .06 else 20)
    a = TAU*np.arange(sides)/sides+.44*key
    t = np.array([0., .012, .15, .51, .8, .983, 1.])[:, None]
    radius = np.array([.21, .47, .61, .76, .9, 1.])
    annuli = np.r_[radius[:-1], np.ones(len(t)), radius[-2::-1]][:, None]
    t = np.pad(t, ((5, 5), (0, 0)), 'edge')
    furrow = noise(sin(a)*4.+t*.55, cos(a)*4.-t*.71, key)
    grain = .065*cos(3*a+key)+.031*sin(5*a+key*3.)+.1*furrow
    size = r*annuli*(1.+grain-.067*t)
    xx, yy = size*cos(a), size*sin(a)*oval
    if split:
        yy = np.where(yy < 0., yy*.12, yy)
    face = annuli < 1.
    depth = r*(.029*sin(2*a+key)+.047*cos(a*3+key))*annuli
    xyz = (np.asarray(p)+(t*length+depth)[:, :, None]*axis+
           xx[:, :, None]*u+yy[:, :, None]*v)
    shade = .81+.28*furrow+.18*sin(a*4.+key*.4+t*.9)
    rings = 1.+.125*cos(annuli*31.+.8*grain+key)
    checks = 1.-.66*(np.maximum(0., cos(a-1.36*key))**65)*ramp(annuli, .25, .75)
    end_colour = colour(sap, rings*checks)
    end_colour = np.where((annuli > .82)[:, :, None], end_colour*.75, end_colour)
    cut = face | ((sin(a) < -.09) & split)
    g.grid(xyz, np.where(cut[:, :, None], end_colour, colour(bark, shade)),
           .017, np.where(cut, .70, .84), around=True, caps=True,
           material=material, end_rows=(5, 5))
