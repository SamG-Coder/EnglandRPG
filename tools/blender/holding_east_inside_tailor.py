"""Small household sewing tools after the York comparators in the study notes."""
import numpy as np

from aperture_board import half_section
from aperture_craft import TAU, colour, cos, noise, ramp, section, sin
from holding_craft_maps import EDGE
from holding_east_inside_frame import Part
from holding_neighbours_forms import turn
from holding_yard_forms import UP, X, Y
from holding_yard_surface import METAL

LATTEN = 30
IRON = np.array([.073, .061, .052])
HONED = np.array([.214, .206, .188])
BRASS = np.array([.318, .174, .059])


def forged(g, origin, line, radius, key, *, closed=False, oval=.892):
    """Work a continuously rounded bow without a pair of coincident end caps."""
    a = TAU*np.arange(28)/28
    radius = np.broadcast_to(radius, (len(line),))[:, None]
    tangent = (np.roll(line, -1, 0)-np.roll(line, 1, 0)
               if closed else np.gradient(line, axis=0))
    tangent /= np.linalg.norm(tangent, axis=1)[:, None]
    out = np.cross(tangent, UP)
    out /= np.linalg.norm(out, axis=1)[:, None]
    up = np.cross(out, tangent)
    wave = np.linspace(.0, TAU, len(line), endpoint=not closed)[:, None]
    stroke = .019*cos(2.*a+cos(3.*wave))+.014*sin(3.*a+2.*wave+key)
    u = radius*cos(a)*(1.+stroke)
    v = radius*oval*sin(a)*(1.+stroke)
    xyz = line[:, None]+u[..., None]*up[:, None]+v[..., None]*out[:, None]
    marks = .062*cos(5.*wave+key)+.041*sin(9.*wave+2.*a)
    shine = ramp(cos(a), .3, 1.)
    rgb = colour(IRON, .861+marks+.19*shine)
    if closed:
        xyz[:, :, 2] -= xyz[:, :, 2].min()+.000028
        xyz = np.concatenate((xyz, xyz[:1]))
        rgb = np.concatenate((rgb, rgb[:1]))
    g.grid(origin+xyz, rgb, .071+.031*shine, .629-.128*shine,
           around=True, caps=not closed, cap_material=METAL)


def scissors(site):
    """Two small oval bows, expanding stems, offset bevels and one peened pin."""
    g = Part(site, "Two forged blades, oval bows and peened pivot", METAL)
    origin = np.array([.222, .136, site.h])
    u = X*cos(.264)-Y*sin(.264)
    v = Y*cos(.264)+X*sin(.264)
    for sign in (-1., 1.):
        key = 418+int(sign)
        blade_z = .00155 if sign > 0. else .00488
        a = TAU*np.arange(132)/132
        ring = (-.056+.0137*cos(a))[:, None]*u
        ring += (sign*(.0129+.01047*sin(a)-.00057*cos(a)))[:, None]*v
        ring += (.001812+.000069*cos(a)+.000092*sin(3.*a+.66))[:, None]*UP
        forged(g, origin, ring, .00155+.000156*cos(a+.45), key,
               closed=True, oval=1.137)
        # Soft swelling at the middle and the heavy heel near the joint.
        t = np.linspace(0., 1., 54)
        x = -.04268+.04478*t
        y = sign*(.01246*(1.-t)+.00324*sin(np.pi*t)-.0004)
        z = .00199+(blade_z-.00199)*ramp(t, .07, .81)
        r = .0015+.00063*sin(np.pi*t)+.00125*ramp(t, .81, 1.)
        r += .000312*ramp(t, .139, .0)
        z = np.maximum(z, 1.053*r-.000042)
        path = x[:, None]*u+y[:, None]*v+z[:, None]*UP
        forged(g, origin, path, r, key, oval=.871)
        # The cutting face thins to a different finish at its leading edge.
        cross = section(1., 1., .124, 9, 4, 6)
        cy, cz = cross.T
        t = np.r_[0., .015, .034, .065, np.linspace(.082, .977, 47), .992, 1.][:, None]
        width = np.interp(t, [0., .03, .108, .18, .87, 1.],
                         [.0037, .0066, .0092, .0103, .00324, .00061])
        x = -.0037+.067*t
        y = cy*width-sign*(.5*width-.0038*ramp(t, .147, .021)+.00247*t)
        bevel = ramp(sign*cy, .102, .49)
        z = blade_z+cz*(.00312-.0011*t)*(1.-.88*bevel)
        xyz = origin+x[:, :, None]*u+y[:, :, None]*v+z[:, :, None]*UP
        weather = noise(388.*y, 132.*x, key)
        shade = colour(IRON*1.343, 1.+.307*weather)
        shade = shade+(HONED-shade)*bevel[:, None]
        g.grid(xyz, shade, .124+.124*bevel, .537+.054*weather-.207*bevel,
               around=True, caps=True, material=EDGE, cap_material=EDGE)
    pivot = half_section([(1.88, .0), (2.37, .113), (2.49, .427), (2.29, .993),
                          (1.57, 1.61), (1.55, 2.84), (1.64, 5.64),
                          (1.91, 6.19), (2.47, 6.49), (3.07, 6.69),
                          (3.169, 7.03), (3.005, 7.448), (2.43, 7.917),
                          (1.58, 8.194), (.654, 8.212)], .32)*.001
    turn(g, origin, UP, pivot, IRON*1.32, METAL, 41, sides=52,
         gloss=.118, rough=.529, jitter=.021)
    return g.object()


def thimble(site):
    """A tapering sewing ring. Real pits leave a narrow incised line at each edge."""
    g = Part(site, "Open sewing ring with two incised lines", LATTEN)
    base = np.array([.117, .092, site.h])
    a = TAU*np.arange(182)/182
    z = np.r_[-.00004, .00011, .00025, .00049, .00061,
              np.linspace(.0008, .0164, 76), .01654, .01691, .0171, .0172][:, None]
    r = .01024-.00131*ramp(z, .0, .0172)
    r -= .00026*(ramp(z, .00032, -.00004)+ramp(z, .01685, .0172))
    # Seven rows with small individual departures from the punch centres.
    phase = np.remainder(a*26./TAU+.5, 1.)-.5
    cols = np.floor(a*26./TAU+.5)
    pits = 0.
    for k in range(7):
        dx = phase+.048*sin(2.39*cols+k)
        dy = (z-.00266-k*.00194-.00012*cos(cols*7.+k))/.00194
        pits += np.exp(-17.*dx**2-13.*dy**2)
    line = np.exp(-((z-.00119)/.00017)**2)+np.exp(-((z-.01579)/.00017)**2)
    r = r-.000457*pits-.000121*line+.0001*cos(4.*a+.3)
    h = z+.000054*cos(a*5.)*ramp(z, .001, .013)
    tarnish = noise(z*170., a*4., 818)
    colour_out = .836+.227*tarnish-.385*pits-.23*line
    # Return beneath the upper edge and down the bore, leaving both ends open.
    inner_r = np.array([.00788, .00762, .00752, .00786, .00837,
                        .00871, .00874, .00895])[:, None]+.0001*cos(a*4.+.3)
    inner_z = np.array([.0172, .01709, .01689, .013, .0081,
                        .0011, .00019, -.00004])[:, None]+0.*a
    rr = np.vstack((r, inner_r, r[:1]))
    zz = np.vstack((h, inner_z, h[:1]))
    shade = np.vstack((colour_out, .514+.079*cos(18.*a+inner_z*41.), colour_out[:1]))
    xyz = base+np.stack((rr*cos(a), rr*sin(a), zz), axis=2)
    g.grid(xyz, colour(BRASS, shade), .166, .527, around=True)
    return g.object()


def needle(g, point, direction):
    """Short iron needle. Return the eye and its normal to place the thread."""
    d = np.array(direction, float)
    d /= np.linalg.norm(d)
    e = np.cross(UP, d)
    e /= np.linalg.norm(e)
    n = np.cross(d, e)
    turn(g, point, d, [(.000068, .0), (.000201, .0012), (.000356, .0036),
                       (.000483, .0133), (.000477, .028), (.000414, .033),
                       (.00051, .0351), (.00046, .03571)],
         HONED, EDGE, 381, sides=16, gloss=.245, rough=.318, jitter=.013)
    eye = point+.03753*d
    a = TAU*np.arange(36)/36
    profile = np.array([[.00241, .00089, -.00033], [.00248, .001, -.00018],
                        [.00248, .001, .00018], [.00237, .00092, .00033],
                        [.00147, .000548, .00032], [.00129, .000438, .00021],
                        [.00129, .000438, -.00021], [.00147, .000548, -.00032],
                        [.00241, .00089, -.00033]])
    x, y, z = profile.T[:, :, None]
    xyz = eye+(x*cos(a))[:, :, None]*d+(y*sin(a))[:, :, None]*e+z[:, :, None]*n
    g.grid(xyz, HONED*.806, .216, .34, around=True, material=EDGE)
    return eye, n
