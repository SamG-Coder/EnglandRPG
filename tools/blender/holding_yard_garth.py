"""The possible H01 garden. Late-season cole, alliums, tired legume sticks and ground."""
import numpy as np

import holding_yard_surface as surface
from holding_yard_surface import YardGroup as Group
from holding_yard_crops import allium, cole, pea
from aperture_craft import colour, cos, noise, ramp, sin
from holding_yard_forms import PALE, RIND, STRAW, UP, X, Y, lump, rectangle, rod, stem, wrap

LOAM = np.array([.091, .053, .031])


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
        ridge = (.117+.022*cos(w*15.+rough)+.016*rough+.029*noise(x*2., y*4., self.key+1)+
                 .019*noise(x*19., y*21., self.key+2)+.007*noise(x*42., y*29., self.key+3))
        if self.key in (704, 706):
            ridge += .023*sin(t*112.+4.*w+rough)*ramp(abs(w), .73, .4)
        z = self.ground.height(x, y)-.032+ridge*edge-bury
        return np.stack((x, y, z), axis=-1)

    def mound(self, earth, rng):
        t = np.linspace(0., 1., 103)[:, None]
        w = np.linspace(-1., 1., 32)[None]
        p = self.at(t, w)
        self.grid = p
        crumb = noise(p[:, :, 0]*19., p[:, :, 1]*23., self.key+15)
        line = cos(w*16.+.72*crumb)
        moisture = noise(p[:, :, 0]*3., p[:, :, 1]*4., self.key+14)
        light = .98+.31*crumb+.156*line+.112*sin(t*7.+self.key)+.26*moisture
        earth.grid(p, colour(LOAM, light), .017+.005*line, .801+.052*crumb+.049*moisture)
        # Lock the diagonal used in at(). Blender may otherwise flip a bent quad.
        quads = earth.faces.pop()
        earth.faces.extend([quads[:, (0, 1, 2)], quads[:, (0, 2, 3)]])
        self.litter(earth)
        # Harvested patches include old stalks and a few pieces of chalk.
        count = 66
        centres = self.at(rng.uniform(.067, .935, count), rng.uniform(-.81, .81, count), .002)
        for j, p in enumerate(centres):
            r = rng.uniform(.013, .047)
            tint = LOAM*rng.uniform(.76, 1.32) if j%9 else np.array([.319, .267, .197])
            lump(earth, p, r, r*(.716+.213*sin(j)), r*(.562+.248*cos(j)), tint,
                 self.key+j, sides=10, material=surface.EARTH if j%9 else surface.STONE)

    def litter(self, g):
        """Crumbled clots, loose chalk, short pieces of fibre in the worked strips."""
        rng = np.random.default_rng(self.key+713)
        patches = 32 if self.key in (704, 706) else 22
        anchors = np.column_stack([rng.uniform(.083, .92, patches), rng.uniform(-.79, .79, patches)])
        offsets = rng.normal(size=(patches, 6, 2))*[.014, .073]
        local = np.clip(anchors[:, None]+offsets, [.055, -.88], [.947, .88])
        points = self.at(*local.reshape(-1, 2).T, .0017)
        for j, p in enumerate(points):
            r = rng.uniform(.008, .023)
            chalk = rng.random() < .074
            tint = (np.array([.286, .232, .173]) if chalk else LOAM)*rng.uniform(.63, 1.61)
            lump(g, p, r, r*rng.uniform(.46, 1.23), r*rng.uniform(.48, .91),
                 tint, self.key+j+179, sides=7, material=surface.STONE if chalk else surface.EARTH)
        for t, w in anchors[::2]:
            for j in range(1+int(rng.random() > .54)):
                start = t+rng.uniform(-.007, .007)
                xy = np.array([start, w])
                end = xy+rng.uniform([-.027, -.116], [.029, .11])
                end[1] = np.clip(end[1], -.855, .855)
                line = self.at(*np.linspace(xy, end, 6).T)
                line[:, 2] += [-.004, .002, .005, .004, .002, -.002]
                stem(g, line, rng.uniform(.0018, .0031), STRAW*rng.uniform(.22, .56),
                     key=self.key+j, material=surface.STRAW)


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
            bow = Y*rng.uniform(-.033, .039)
            rod(g, base, tip, .0173 if j in (0, 6) else .014, RIND*rng.uniform(.87, 1.54),
                sides=7, key=k, end=.009, steps=6, material=surface.BARK, bow=bow)
            wrap(g, top+.013*sign*Y, UP, .039, .038, 2., .004, .017, STRAW*.672, k)
            if (k*7+j)%5 == 0:
                continue
            pea(g, base, tip, bow, sign, 870+j*10+sign, rng.uniform(.67, .953))
    stem(g, tops, .019, PALE*.53, 8, key=bed.key, material=surface.BARK)
    boxes.append(rectangle(contacts, .093))


def garden(ground, boxes):
    earth = Group("Garth earth | six worked strips and two shorter beds", surface.EARTH)
    greens = Group("Loose cole | broad ribbed leaves and cut stalks", surface.BLADE)
    bulbs = Group("Alliums | drying tips and exposed shoulders", surface.BLADE)
    sticks = Group("Spent legumes | tied sticks, yellowing vines and pods", surface.BLADE)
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
                size = (.61 if (k+j*17)%6 == 0 else .918)*rng.uniform(.894, 1.169)
                cole(greens, bed.at(t, w, .023), size, j*137+k, bare)
        elif j in (2, 6):
            for k in range(59):
                if (j == 6 and k > 41) or rng.random() < .084:
                    continue
                t = .083+.839*(k//3)/19+rng.uniform(-.011, .011)
                w = (k%3-1)*.524+rng.uniform(-.092, .091)
                maturity = np.clip(.405+.37*t+rng.uniform(-.343, .398), 0., 1.)
                allium(bulbs, bed.at(t, w, .004), j*89+k, rng.uniform(.69, 1.08), maturity)
        elif j == 4:
            runners(sticks, bed, boxes, rng)
        else:
            # A dug strip left in open tilth and a nearly cleared crop.
            for k in range(27 if j == 5 else 8):
                t = rng.uniform(.076, .91)
                p = bed.at(t, rng.uniform(-.61, .61), .018)
                d = .033*Y*sin(6.995*k)+.044*X*sin(k)
                u = np.linspace(0., 1., 7)
                line = p+(.059+.022*cos(k*4.3))*u[:, None]*UP+u[:, None]**2*d
                stem(sticks, line, .0053-.0028*u, STRAW*(.334+.147*sin(k)), sides=8,
                     key=501+k, material=surface.STRAW)
    return [g.object() for g in (earth, greens, bulbs, sticks)]
