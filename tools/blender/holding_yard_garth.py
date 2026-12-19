"""The possible H01 garden. Late-season cole, alliums, tired legume sticks and ground."""
import numpy as np

import holding_yard_surface as surface
from holding_yard_surface import YardGroup as Group
from aperture_craft import TAU, colour, cos, mix, noise, ramp, sin
from holding_yard_forms import PALE, RIND, STRAW, UP, X, Y, lump, rectangle, rod, stem, wrap

LOAM = np.array([.118, .072, .042])
GREEN = np.array([.074, .131, .043])
OCHRE = np.array([.218, .155, .039])


class Bed:
    """An irregular low crown. Roots and loose earth use this same surface."""

    def __init__(self, ground, x, y, length, width, key, cross=False):
        self.ground, self.key = ground, key
        self.grid = None
        self.origin = np.array([x, y])
        self.run = np.array([1., 0.]) if cross else np.array([0., 1.])
        self.side = np.array([self.run[1], -self.run[0]])
        self.length, self.width = length, width

    def at(self, t, w, bury=0.):
        t, w = np.broadcast_arrays(t, w)
        if self.grid is not None:
            # Place each root on the actual triangulated bed between stations.
            m, n = self.grid.shape[:2]
            a, b = t*(m-1), (w+1.)*.5*(n-1)
            i, j = np.minimum(a.astype(int), m-2), np.minimum(b.astype(int), n-2)
            u, v = (a-i)[..., None], (b-j)[..., None]
            p = ((1.-np.maximum(u, v))*self.grid[i, j]+np.minimum(u, v)*self.grid[i+1, j+1]+
                 np.maximum(0., u-v)*self.grid[i+1, j]+np.maximum(0., v-u)*self.grid[i, j+1])
            return p-bury*UP
        curve = .043*sin(t*8.+self.key)+.027*sin(t*17.+.25*self.key)
        spread = self.width*(1.+.051*cos(t*14.+self.key))
        p = (self.origin+self.run*(t*self.length)[..., None]+
             self.side*(w*.5*spread+curve)[..., None])
        x, y = p[..., 0], p[..., 1]
        edge = ramp(abs(w), 1., .69)*ramp(abs(t-.5), .5, .42)
        rough = noise(x*7.6, y*7.9, self.key)
        ridge = .118+.026*cos(w*15.+rough)+.024*rough+.032*noise(x*2., y*4., self.key+1)
        z = self.ground.height(x, y)-.032+ridge*edge-bury
        return np.stack((x, y, z), axis=-1)

    def mound(self, earth, rng):
        t = np.linspace(0., 1., 55)[:, None]
        w = np.linspace(-1., 1., 19)[None]
        p = self.at(t, w)
        self.grid = p
        crumb = noise(p[:, :, 0]*19., p[:, :, 1]*23., self.key+15)
        line = cos(w*16.+.72*crumb)
        light = .99+.23*crumb+.15*line+.16*sin(t*7.+self.key)
        earth.grid(p, colour(LOAM, light), .013+.004*line, .835+.038*crumb)
        # Harvested patches include old stalks and a few pieces of chalk.
        count = 66
        centres = self.at(rng.uniform(.067, .935, count), rng.uniform(-.81, .81, count), .002)
        for j, p in enumerate(centres):
            r = rng.uniform(.013, .047)
            tint = LOAM*rng.uniform(.76, 1.32) if j%9 else np.array([.319, .267, .197])
            lump(earth, p, r, r*.79, r*.72, tint, self.key+j, sides=5,
                 material=surface.EARTH if j%9 else surface.STONE)


def cole(g, p, size, key, rng, cut=False):
    """Loose rosette, older leaves down, newer leaves folded around the bud."""
    height = .144*size
    rod(g, p-.025*UP, p+height*UP, .018*size, [.146, .195, .057],
        end=.012*size, sides=8, key=key, steps=5)
    if cut:
        for j in range(3):
            angle = key+j*2.4
            d = X*cos(angle)+Y*sin(angle)
            rod(g, p+height*.5*UP, p+height*.93*UP+.053*d, .008, [.215, .224, .095],
                sides=5, key=key+j, end=.004)
        return
    # A swept leaf with a proud, pale midrib and lobed, gently crimped margins.
    t = np.array([0., .147, .234, .343, .512, .65, .781, .91, .976, 1.])[:, None]
    s = np.array([-1., -.701, -.364, -.055, 0., .055, .364, .701, 1.])[None]
    for j in range(9):
        age = (8-j)/8.
        angle = key*4.33+j*2.397+rng.uniform(-.207, .207)
        d = X*cos(angle)+Y*sin(angle)
        lateral = Y*cos(angle)-X*sin(angle)
        length = size*(.114+.223*age)*rng.uniform(.84, 1.13)
        breadth = size*(.032+.093*age)*rng.uniform(.76, 1.1)
        shape = np.array([.032, .074, .224, .487, .907, 1., .924, .635, .325, .042])[:, None]
        bite = .0
        if j < 3 and key%2:
            bite = .26*np.exp(-((t-.645)/.066)**2)*ramp(s, .47, 1.)
        ruffle = sin(t*31.+angle+s*.85)
        half = breadth*shape*(1.+.139*ruffle*s*s-bite)
        w = s*half+.023*size*sin(4*t+angle)*t
        radial = length*(t*(.41+.73*age)-(.33-.205*age)*t*t)
        z = height*(.982-.595*age)+length*(t*(1.687-.37*age)-age*t*t*1.37)
        z = z+half*(s*s*(.475-.22*age)+.175*s**3*ruffle)
        z += half*(.054*np.exp(-(s/.094)**2)+.036*cos(t*29.-abs(s)*2.5))
        xyz = p+radial[:, :, None]*d+w[:, :, None]*lateral+z[:, :, None]*UP
        tint = np.array([.061, .133, .059])*rng.uniform(.77, 1.17)
        if j == 0 and key%3 == 1:
            tint = [.178, .157, .047]
        rib = np.exp(-(s/.052)**2)*(.85-.53*t)+.47*ramp(t, .3, 0.)
        rgb = mix(tint, [.206, .271, .114], np.minimum(rib, 1.))
        mottling = noise(t*5.+j, s*4., key)
        tip = ramp(t, .78, 1.)*age*ramp(abs(s), .44, 1.)
        rgb = mix(rgb, OCHRE, .31*tip)
        # Column tangent points laterally. Reverse it to face the sky.
        shade = 1.+.172*mottling+.085*ruffle+.045*cos(t*29.-abs(s)*2.5)
        g.grid(xyz[:, ::-1], colour(rgb, shade)[:, ::-1], .043, .483)


def allium(g, base, key, size, rng):
    c = base+.009*UP
    lump(g, c, .033*size, .029*size, .037*size, [.316, .19, .066], key, sides=7)
    t = np.linspace(0., 1., 8)
    for k in range(4):
        a = key*.77+k*2.41
        d = X*cos(a)+Y*sin(a)
        scale = size*rng.uniform(.213, .384)
        tired = 1.-k/4.
        x = t*t*scale*(.19+.65*tired)
        z = scale*(1.31*t-1.18*tired*t**2)
        xyz = c+(x+.007)[:, None]*d+UP*z[:, None]
        rgb = mix([.075, .143, .068], [.286, .209, .066], ramp(t, .43, .98)*tired)
        stem(g, xyz, .0074*size*(1.04-.92*t**3), rgb[:, None], sides=5,
             rough=.62, key=key+k, hint=np.cross(UP, d))


def runners(g, bed, boxes, rng):
    """Paired sticks carry a ridge, with reused short pea sticks in between."""
    contacts, tops = [], []
    ts = np.linspace(.086, .918, 7)
    for j, t in enumerate(ts):
        centre = bed.at(t, 0.)
        top = centre+UP*(1.143+.051*sin(t*16.+bed.key))
        tops.append(top)
        for sign in (-1, 1):
            k = bed.key+2*j+sign
            base = bed.at(t, .632*sign, .089)
            contacts.append(base)
            tip = top+UP*rng.uniform(.067, .195)-sign*.046*X+sign*.021*Y
            rod(g, base, tip, .0173 if j in (0, 6) else .014, RIND*rng.uniform(.87, 1.54),
                sides=7, key=k, end=.009, steps=6, material=surface.BARK, bow=Y*rng.uniform(-.033, .039))
            wrap(g, top+.013*sign*Y, UP, .039, .038, 2., .004, .017, STRAW*.672, k)
            if (k*7+j)%5 == 0:
                continue
            h = np.linspace(.095, rng.uniform(.68, .942), 10)
            around = TAU*2.1*h+sign
            shoot = base+(tip-base)*h[:, None]+.035*(cos(around)[:, None]*X+sin(around)[:, None]*Y)
            shoot[0] = base+.031*UP
            col = mix([.174, .131, .037], GREEN, .13+.61*h)
            stem(g, shoot, .0049-.0025*h, col[:, None], 5, key=k)
            for m in (2, 3, 5, 6, 7, 8):
                start = shoot[m]
                d = .91*X*sign+Y*sin(k+m)
                end = start+.111*d+UP*rng.uniform(.022, .104)
                rod(g, start, end+.09*(end-start), .0036, col[m], sides=4, key=m)
                for leaf in (-1, 1):
                    u = np.linspace(0., 1., 6)[:, None]
                    w = np.array([-.97, -.26, 0., .26, .97])[None]
                    width = .042*(.055+sin(u*np.pi)**.78)
                    xyz = (end+.091*u[:, :, None]*(leaf*Y+.46*d)+
                           width[:, :, None]*w[:, :, None]*X+
                           UP*(.043*sin(u*np.pi)-.038*u+.013*w*w)[:, :, None])
                    rgb = colour(col[m], 1.+.147*cos(w*4.)+.073*sin(u*10.+k))
                    g.grid(xyz, rgb, .018, .694)
                if m == 6 and j%2 == 0:
                    pod = [end, end+.021*X-.021*UP, end+.018*X-.066*UP, end-.085*UP]
                    stem(g, pod, [.002, .013, .011, .0016], OCHRE, 6, key=k)
    stem(g, tops, .019, PALE*.53, 8, key=bed.key, material=surface.BARK)
    boxes.append(rectangle(contacts, .093))


def garden(ground, boxes):
    earth = Group("Garth earth | six worked strips and two shorter beds", surface.EARTH)
    greens = Group("Loose cole | broad ribbed leaves and cut stalks", surface.LEAF)
    bulbs = Group("Alliums | drying tips and exposed shoulders", surface.LEAF)
    sticks = Group("Spent legumes | tied sticks, yellowing vines and pods", surface.LEAF)
    rng = np.random.default_rng(13680903)
    beds = []
    for j, x in enumerate((-24.428, -26.287, -28.187, -30.062, -31.82, -33.612)):
        beds.append(Bed(ground, x, 3.818+rng.uniform(-.106, .101),
                        rng.uniform(4.731, 4.947), rng.uniform(1.265, 1.409), 701+j))
    beds.extend([Bed(ground, -28.997, 11.62, 5.114, 1.301, 729, True),
                 Bed(ground, -34.28, 11.64, 4.671, 1.399, 730, True)])
    for j, bed in enumerate(beds):
        bed.mound(earth, rng)
        if j in (0, 1, 7):
            for k in range(15):
                t = .088+.843*k/14+rng.uniform(-.013, .013)
                w = .423*(-1)**k+rng.uniform(-.115, .097)
                bare = (j == 1 and k < 7) or (j == 7 and k in (4, 5, 6, 9, 11))
                cole(greens, bed.at(t, w, .023), rng.uniform(.72, 1.13), j*137+k, rng, bare)
        elif j in (2, 6):
            for k in range(59):
                if (j == 6 and k > 41) or rng.random() < .084:
                    continue
                t = .083+.839*(k//3)/19+rng.uniform(-.011, .011)
                w = (k%3-1)*.524+rng.uniform(-.092, .091)
                allium(bulbs, bed.at(t, w, .01), j*89+k, rng.uniform(.68, 1.14), rng)
        elif j == 4:
            runners(sticks, bed, boxes, rng)
        else:
            # A dug strip left in open tilth and a nearly cleared crop.
            for k in range(27 if j == 5 else 8):
                t = rng.uniform(.076, .91)
                p = bed.at(t, rng.uniform(-.61, .61), .018)
                d = .037*Y+.039*X*sin(k)
                stem(sticks, [p, p+.078*UP, p+.119*UP+d], [.005, .003, .002],
                     STRAW*.616, sides=5, key=501+k)
    return [g.object() for g in (earth, greens, bulbs, sticks)]
