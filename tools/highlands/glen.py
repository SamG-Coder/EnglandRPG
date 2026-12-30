"""The land at Strone: the slope over the loch, its shore and its bed, the rock
on which the castle stands, and the mountains as far as one can see."""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import charts  # noqa: E402
import evenly  # noqa: E402
import farmland  # noqa: E402
import kit  # noqa: E402
import heights  # noqa: E402
import strone  # noqa: E402
import surfaces  # noqa: E402, F401
from floor import FINER  # noqa: E402
from path import dice  # noqa: E402
from quick import blots, noise  # noqa: E402
from weather import smooth  # noqa: E402

# The map of the shore: its corners, and metres to a cell.
LOWER, UPPER, CELL = np.array([-900., -900.]), np.array([900., 1200.]), 1.


def flat(x, y):
    return np.stack([np.ravel(x), np.ravel(y), 0.*np.ravel(x)], 1).astype(float)


def least(a, b, k):
    """The smaller of two heights with a round corner."""
    t = np.clip(.5+.5*(b-a)/k, 0., 1.)
    return b+(a-b)*t-k*t*(1.-t)


def snow(p, z, steep, rock):
    """How much of the ground is white: patches from 150 m up, and nearly all above 330,
    but not on rock and steep banks."""
    drift = .5*blots(p, 170., 71)+.3*blots(p, 46., 72)+.2*blots(p, 13., 73)
    return smooth((drift-.80+.62*smooth((z-120.)/260.))/.10)*(1.-.85*rock)*(1.-smooth((steep-.75)/.4))


def most(a, b, k):
    return -least(-a, -b, k)


class Glen:
    wet = True                      # it has a shore on which waves run up
    lush = .56                      # how much of the short turf is green
    bed = -6.                       # land that lies lower than this is under the water
    lens = 10.                      # how high whoever looks at the hills stands, about
    close, broad = .86, (11., 24.)  # how close the grass stands, and how far out

    def __init__(self):
        self.relief = heights.Relief()
        self.shore()
        self.rock = strone.Rock()
        self.ways = [strone.Way(*row) for row in strone.WAYS]
        self.burns = [farmland.Burn(*row) for row in strone.BURNS]
        for way in self.ways:
            way.burns = self.burns
        for burn in self.burns:
            burn.ways = self.ways
        self.steads = []
        self.steads = [self.home(*row) for row in strone.HOMES]
        for at, long, deep, seed in strone.HUTS:
            self.steads.append(self.home(at, long, deep, seed))
        at, along, *more = strone.HUT
        self.steads.append((np.asarray(at), np.asarray(along)/np.hypot(*along), *more))

    wooded, bracken = staticmethod(strone.wooded), staticmethod(strone.bracken)

    # the shore

    def shore(self):
        """How far every spot is from the loch as the map has it, less than nought
        in the water, and how much too high the survey is there."""
        size = tuple(((UPPER-LOWER)/CELL).astype(int))
        image = Image.new('L', size)
        pen = ImageDraw.Draw(image)
        for k, ring in enumerate(sorted(self.relief.shores, key=lambda q: -np.ptp(q, 0).max())):
            pen.polygon([tuple(p) for p in ((ring-LOWER)/CELL-.5)], fill=1)
        wet = np.asarray(image).T > 0
        far, near = ndimage.distance_transform_edt(~wet, return_indices=True)
        far = far*CELL-ndimage.distance_transform_edt(wet)*CELL
        self.off = ndimage.gaussian_filter(far, 2.2/CELL).astype('f4')
        x, y = (LOWER[k]+(near[k]+.5)*CELL for k in (0, 1))
        self.over = ndimage.gaussian_filter(self.relief.height(x, y), 9./CELL).astype('f4')

    def at(self, grid, x, y):
        q = [(np.ravel(v)-lo)/CELL-.5 for v, lo in zip((x, y), LOWER)]
        return ndimage.map_coordinates(grid, q, order=1, mode='nearest').reshape(np.shape(x))

    def near_shore(self, x, y):
        out = np.maximum(np.maximum(LOWER[0]-x, x-UPPER[0]), np.maximum(LOWER[1]-y, y-UPPER[1]))
        return out < -4.

    def dry(self, x, y):
        """Where grass can stand at all."""
        return self.at(self.off, x, y) > -14.

    # heights above the loch as it stood then

    def lying(self, x, y):
        """The heights of the survey."""
        return self.relief.height(x, y)

    def survey(self, x, y):
        """The land without what people have done to it, and the bed of the loch."""
        z = self.relief.height(x, y)
        near = self.near_shore(x, y)
        # Far away the loch is what lies as low as its level.
        out = np.where(z < .35, -9., z)
        if near.any():
            a, b, h = x[near], y[near], z[near]
            s = self.at(self.off, a, b)
            land = h-self.at(self.over, a, b)*np.exp(-np.maximum(s, 0.)/24.)
            land = np.maximum(land, np.minimum(.085*s, .8+.03*s))
            # The shore of today lay dry then: land and bed meet on it without a step.
            land = np.where(s > 0., .13*s+(land-.13*s)*smooth(s/7.), land)
            bed = np.where(s > -11., .13*s, -1.43+.44*(s+11.))
            out[near] = np.where(s > 0., land, np.maximum(bed, -45.))
        return out+strone.LOWERED

    def rough(self, x, y, z):
        """What a survey of fifty metres to a cell does not see: hollows, knolls,
        steps in the turf and rock that comes near the surface."""
        p = flat(x, y)
        near = smooth((1500.-np.hypot(x, y))/900.)
        dry = smooth((z-.5)/5.)*near
        broad = 5.2*(noise(p, 74., 11)-.5)+2.6*(noise(p, 33., 12)-.5)
        small = .75*(noise(p, 12., 13)-.5)+.34*(noise(p, 4.6, 14)-.5)
        fine = .11*(noise(p, 1.7, 15)-.5)+.045*(noise(p, .6, 16)-.5)
        return dry*(broad*smooth(z/14.)+small)+near*fine*smooth((z+1.2)/1.6)

    def base(self, x, y):
        z = self.survey(x, y)
        return z+self.rough(x, y, z)

    def home(self, at, long, deep, seed):
        """How a house lies: its middle, the way it runs along the slope with its door
        downhill, and the height of its floor."""
        x, y = at
        u, v = (q.ravel() for q in np.meshgrid(np.linspace(-9., 9., 7), np.linspace(-9., 9., 7)))
        z = self.base(x+u, y+v)
        fall = np.array([(u*z).sum()/(u*u).sum(), (v*z).sum()/(v*v).sum()])
        along = np.array([-fall[1], fall[0]])/np.hypot(*fall)
        # Uphill lies to the left of it, and no two are quite parallel.
        turn = .30*np.sin(2.7*seed)
        c, s = np.cos(turn), np.sin(turn)
        along = np.array([along[0]*c-along[1]*s, along[0]*s+along[1]*c])
        return np.asarray(at), -along if along[0]*fall[1]-along[1]*fall[0] < 0. else along, float(np.percentile(z, 42)), long, deep, seed

    def levelled(self, x, y, z, look):
        """Level ground for the houses, dug into the slope behind and thrown up in
        front of them, and worn before the door."""
        for at, d, level, long, deep, seed in self.steads:
            u, v = (x-at[0])*d[0]+(y-at[1])*d[1], (y-at[1])*d[0]-(x-at[0])*d[1]
            on = np.where((abs(u) < .5*long+7.) & (abs(v) < .5*deep+7.))[0]
            if not len(on):
                continue
            p = np.stack([x[on], y[on], 0.*on], 1)
            out = np.maximum(abs(u[on])-.5*long-.9, np.where(v[on] < 0., -v[on]-.5*deep-2.6, v[on]-.5*deep-.7))+.8*(noise(p, 2.4, 61)-.5)
            w = smooth(1.-out/3.4)
            z[on] += w*(level-.05+.10*(noise(p, 1.6, 62)-.5)+.04*(noise(p, .5, 63)-.5)-z[on])
            under = (abs(u[on]) < .5*long-.6) & (abs(v[on]) < .5*deep-.6)
            z[on[under]] = level-.18
            yard = np.hypot(np.maximum(abs(u[on]+.10*long)-1.6, 0.)*.8, v[on]+.5*deep+.9)
            worn = smooth((3.1-yard+1.8*(noise(p, 1.5, 64)-.5)+.8*(noise(p, .4, 65)-.5))/1.6)*(v[on] < 0.)
            look['bare'][on] = np.maximum(look['bare'][on], .95*worn)
            look['wet'][on] = np.maximum(look['wet'][on], worn*smooth((blots(p, 1.9, 66)-.48)/.2))
            inner = (abs(u[on]) < .5*long-.2) & (abs(v[on]) < .5*deep-.2)
            look['bare'][on[inner]] = 1.
        return z

    def form(self, x, y):
        """The height, and what one has to know of the place to cover it."""
        x, y = (np.asarray(v, float).ravel() for v in np.broadcast_arrays(x, y))
        look = dict(bare=np.zeros(len(x)), rock=np.zeros(len(x)), way=np.full(len(x), 99.), wet=np.zeros(len(x)),
                    court=np.zeros(len(x)), plough=np.zeros(len(x)), stream=np.zeros(len(x)))
        z = self.base(x, y)
        z = self.rock.shape(x, y, z, look)
        z = self.levelled(x, y, z, look)
        z = farmland.tilled(x, y, z, look)
        for burn in self.burns:
            z = burn.cut(x, y, z, look)
        for way in self.ways:
            z = way.cut(x, y, z, look)
        r = np.hypot(x, y)
        look['z'] = np.where(r > 2500., z-heights.drop(r), z)
        return look

    def height(self, x, y):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        return self.form(x, y)['z'].reshape(x.shape)

    def slope(self, x, y, e=.4):
        return ((self.height(np.asarray(x)+e, y)-self.height(np.asarray(x)-e, y))/(2*e),
                (self.height(x, np.asarray(y)+e)-self.height(x, np.asarray(y)-e))/(2*e))

    # what covers it

    def ling(self, x, y, z):
        """Where heather closes over the ground, for its colour and for the plants."""
        p = flat(x, y)
        much = smooth((.6*blots(p, 17., 743)+.4*blots(p, 5., 744)-.555)/.06)*smooth((np.asarray(z)-6.)/6.)
        return much*(1.-self.bracken(x, y, z))*(1.-.7*self.wooded(x, y, z))

    def cover(self, x, y, look, steep):
        """Tone, share of grass and roughness of the ground, and by how much it is
        stones of the water and fallen leaves, less than nought where it is not."""
        z = look['z']
        p = np.stack([x, y, z], 1)
        slow, mid, fine = blots(p, 5.6, 83), noise(p, .9, 84), noise(p, .27, 85)
        p[:, 2] = 0.
        broad, wide = blots(p, 38., 86), blots(p, 140., 87)
        far = np.hypot(x, y)
        damp = np.clip(.45+.8*(slow-.5)+.5*(mid-.5)+.6*look['wet'], 0., 1.)[:, None]
        if strone.WINTER:
            damp = np.clip(damp+.22, 0., 1.)
        soil = np.array([.205, .150, .108])*(1.-damp)+np.array([.088, .064, .046])*damp
        spent = np.clip(.62+.9*(slow-.5)+.6*(mid-.5)+.9*(broad-.5), 0., 1.)[:, None]
        grass = (np.array([.102, .092, .038])*(1.-spent)+np.array([.176, .142, .074])*spent) if strone.WINTER else (np.array([.088, .100, .028])*(1.-spent)+np.array([.158, .124, .046])*spent)
        # Bracken has turned on the slopes, heather and moor grass above them.
        fern = self.bracken(x, y, z)[:, None]
        grass += (np.array([.150, .078, .034])*np.exp(.6*(mid-.5))[:, None]-grass)*((.92 if strone.WINTER else .45)*fern)
        # Under heather the earth is dark, and no grass is seen.
        grass += (np.array([.056, .046, .031])-grass)*(.88*self.ling(x, y, z))[:, None]
        moor = smooth((z-190.-90.*(broad-.5))/120.)[:, None]
        ling = smooth((.6*broad+.4*slow-.42)/.18)[:, None]
        heath = np.array([.088, .058, .040])*ling+np.array([.170, .126, .060])*(1.-ling)
        grass += (heath*np.exp(.7*(slow-.5))[:, None]-grass)*moor
        wood = self.wooded(x, y, z)[:, None]
        grass += (np.array([.058, .048, .022])-grass)*(.75*wood)
        share = 1.-look['bare']
        # washed stones at the water, and brown slime below it
        beach = smooth((1.40+.6*(slow-.5)+.35*(mid-.5)-z)/.40)*(far < 2600.)
        stones = np.array([.225, .180, .152])*np.exp(.5*(mid-.5)+.5*(fine-.5))[:, None]
        stones *= (1.-.50*smooth((.10-z)/.10))[:, None]
        stones += (np.array([.080, .066, .038])-stones)*(.7*smooth((-.35-z)/1.2))[:, None]
        # bare rock where it is too steep for soil
        crag = smooth((steep-1.05+.5*(slow-.5)+.4*(mid-.5))/.35)*(far < 2600.)
        # Round the castle the rock itself stands out, see crags.py, and in its clefts is dark earth.
        crag *= (1.-smooth(look['rock']*3.))*(1.-.85*look['court'])
        cleft = look['rock'][:, None]
        soil = soil*(1.-.45*cleft)
        share = share*(1.-.45*look['rock']*smooth((.62-mid)/.2))
        crag = np.maximum(crag, smooth((z-420.-170.*(wide-.5))/160.)*smooth((steep-.50)/.3)*.8)
        grey = np.array([.215, .180, .152])*np.exp(.9*(noise(p*[1., 1., 0.]+[0., 0., 7.], 2.3, 88)-.5)+.7*(mid-.5))[:, None]
        share = share*(1.-beach)*(1.-crag)
        # stubble in rows, with weeds between them
        straw = look['plough']*smooth((.70+.9*(fine-.5)+.6*(mid-.5)+.5*(slow-.5)-.42)/.3)
        soil = soil+(np.array([.300, .235, .125])*np.exp(.5*(fine-.5))[:, None]-soil)*(.78*straw)[:, None]
        share *= 1.-.74*look['plough']
        bed = np.clip(look['stream'], 0., 1.)
        share *= 1.-bed
        # fallen leaves and needles under the trees, with moss between them
        fallen = np.array([.132, .084, .046])*np.exp(.9*(mid-.5)+.7*(fine-.5))[:, None]
        under = (wood[:, 0]*smooth((slow+.5*mid-.52)/.2))[:, None]
        share = share*(1.-.62*under[:, 0])
        tone = soil*(1.-share[:, None])+grass*share[:, None]
        tone += (fallen-tone)*(.80*under)
        tone += (grey-tone)*crag[:, None]
        tone += (stones-tone)*beach[:, None]
        tone += (stones*np.array([.72, .66, .56])-tone)*(.85*bed)[:, None]
        if strone.WINTER:
            white = snow(np.column_stack([x, y, 0.*x]), z, steep, crag)[:, None]
            tone += (np.array([.76, .78, .81])*np.exp(.10*(mid-.5))[:, None]-tone)*white
            share = share*(1.-white[:, 0])
        kind = np.stack([np.maximum(beach-.5, bed-.55), np.minimum(under[:, 0]-.42, .5-look['bare'])], 1)
        rough = (.8+.2*share)*(1.-.4*smooth((.08-z)/.08)*beach)
        return tone, share, rough, kind

    # the earth as a mesh

    def sheets(self, levels, box, fine):
        """Sheets of earth, finer where fine() says that somebody comes near. A
        level is the length of a cell, from where to where in the measure of
        fine(), and how far the sheet lies under the finer one."""
        out = kit.Mesh()
        x0, x1, y0, y1 = box
        for step, near, far, drop in levels:
            block = max(4., 8.*step)
            bx, by = (v.ravel() for v in np.meshgrid(np.arange(x0, x1, block)+.5*block, np.arange(y0, y1, block)+.5*block, indexing='ij'))
            all_ = np.array([fine(bx+u*block, by+v*block) for u, v in ((0., 0.), (-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5))])
            on = (all_.min(0) < far+block) & (all_.max(0) > near-block)
            n = int(round(block/step))
            c = (np.arange(n)+.5)*step-.5*block
            cx = (bx[on][:, None, None]+c[None, :, None]+0.*c[None, None]).ravel()
            cy = (by[on][:, None, None]+c[None, None, :]+0.*c[None, :, None]).ravel()
            corners = np.array([fine(cx+u*step, cy+v*step) for u, v in ((-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5))])
            on = (corners.min(0) < far) & (corners.max(0) >= near)
            if not on.any():
                continue
            i, j = (np.rint((v[on]-lo)/step-.5).astype('i8') for v, lo in ((cx, x0), (cy, y0)))
            m = int(np.ceil((y1-y0)/step))+3
            ids, back = np.unique(np.concatenate([i*m+j, (i+1)*m+j, (i+1)*m+j+1, i*m+j+1]), return_inverse=True)
            x, y = x0+ids//m*step, y0+ids % m*step
            look = self.form(x, y)
            z, cells = look['z'], back.reshape(4, -1)
            a, b, c_, d = z[cells]
            count = np.maximum(np.bincount(cells.ravel(), minlength=len(z)), 1)
            mean = lambda v: np.bincount(cells.ravel(), np.tile(v, 4), len(z))/count
            dx, dy = mean((b+c_-a-d)/(2.*step)), mean((c_+d-a-b)/(2.*step))
            tone, share, rough, kind = self.cover(x, y, look, np.hypot(dx, dy))
            if .2 < step < 9.:
                # A corner has the mean of what is round it, for an edge that is
                # sharper than the net would run along the net.
                for u, w in ((.62, .24), (-.24, .62), (-.62, -.24), (.24, -.62)):
                    more = self.cover(x+u*step, y+w*step, self.form(x+u*step, y+w*step), np.hypot(dx, dy))
                    tone, share, rough, kind = (p+q for p, q in zip((tone, share, rough, kind), more))
                tone, share, rough, kind = (q/5. for q in (tone, share, rough, kind))
            tone = tone*np.exp(.17*(dice(*(np.rint(v/step).astype('i8') for v in (x, y)), 92)-.5))[:, None]
            # The rim of each sheet dips under the next one.
            rim = count < 4
            z = z-drop-rim*{.0625: .04, .125: .07, .25: .17, .5: .34, 1.: .5}.get(step, .05*step)
            normal = kit.unit(np.stack([-dx, -dy, np.ones_like(dx)], 1))
            p = flat(x, y)
            uv = np.stack([x+.12*noise(p, 2.3, 89)+1.8*noise(p, 31., 90), y+.12*noise(p, 2.3, 91)+1.8*noise(p, 31., 92)], 1)
            size = FINER if step < 1. else 1.
            uv = size*uv
            a, b, c_, d = cells
            f = np.concatenate([np.stack([a, b, c_], 1), np.stack([a, c_, d], 1)])
            at = np.stack([x, y, z], 1)
            # Where one kind ends the triangles are cut along the line.
            more = np.column_stack([at, normal, tone, rough, share, uv, kind])
            pick = np.zeros(len(f), int)
            for k in (1, 0):
                more, f, pick = evenly.parted(more, f, pick, 13+k, k+1)
            at, normal, tone, rough, share, uv = more[:, :3], kit.unit(more[:, 3:6]), more[:, 6:9], more[:, 9], more[:, 10], more[:, 11:13]
            if step < 4.:
                f, same, uv = charts.turned(at, uv, f, size)
                at, normal, tone, rough, share = (np.concatenate([v, v[same]]) for v in (at, normal, tone, rough, share))
            for k, name in enumerate(('ground', 'gravel', 'litter')):
                own = f[pick == k]
                if len(own):
                    q, own = np.unique(own, return_inverse=True)
                    out.add(at[q], normal[q], uv[q], tone[q], name, own.reshape(-1, 3), rough[q], share[q] if k == 0 else 0.)
        return out

    def mountains(self, first=1900., last=34000.):
        """All that lies beyond, on rings round the castle, with the colours that
        woods, moor and rock have from afar: burns that have cut themselves into the
        slopes, heather burnt off in strips, scree, crags, and green ground low down."""
        turn = np.linspace(0., 2.*np.pi, 2401)
        ring = np.geomspace(first, last, 460)
        a, r = np.meshgrid(turn, ring, indexing='ij')
        x, y = (r*np.sin(a)).ravel(), (r*np.cos(a)).ravel()
        look = self.form(x, y)
        far = r.ravel()
        q = flat(x, y)
        # how the slope falls, for water runs down it
        e = 60.
        height = self.lying
        gx, gy = (height(x+e, y)-height(x-e, y))/(2.*e), (height(x, y+e)-height(x, y-e))/(2.*e)
        fall = np.hypot(gx, gy)
        d = np.stack([gx, gy], 1)/np.maximum(fall, 1e-6)[:, None]
        # Across the slope the burns lie close, along it they are long.
        broad = np.stack([ndimage.gaussian_filter(v.reshape(a.shape), (3., 1.2), mode=('wrap', 'nearest')).ravel() for v in d.T], 1)
        broad /= np.maximum(np.linalg.norm(broad, axis=1, keepdims=True), 1e-6)
        s = np.stack([(-x*broad[:, 1]+y*broad[:, 0]), .16*(x*broad[:, 0]+y*broad[:, 1]), 0.*x], 1)
        bend = 46.*(noise(q, 260., 25)-.5)
        s[:, 0] += bend
        gully = 1.-abs(2.*noise(s, 210., 23)-1.)
        small = 1.-abs(2.*noise(s, 84., 24)-1.)
        cut = smooth((gully-.80)/.16)*smooth((fall-.10)/.14)
        cut2 = smooth((small-.82)/.15)*smooth((fall-.14)/.14)
        z = look['z']-np.where(far < first*1.05, 14., 0.)-(13.*cut+5.*cut2)*smooth((look['z']-25.)/50.)*smooth((9000.-far)/4000.)
        z += (5.*(noise(q, 120., 26)-.5)+2.6*(noise(q, 47., 27)-.5))*smooth((look['z']-20.)/30.)*smooth((12000.-far)/6000.)
        p = np.stack([x, y, z], 1).reshape(*a.shape, 3)
        n = kit.unit(np.cross(np.gradient(p, axis=1), np.gradient(p, axis=0)).reshape(-1, 3))
        n = np.where(n[:, 2:] < 0., -n, n)
        steep = np.hypot(n[:, 0], n[:, 1])/np.maximum(n[:, 2], .1)
        big, mid, fine = blots(q, 420., 21), blots(q, 90., 22), blots(q, 34., 28)
        wood = self.wooded(x, y, z)
        ling = smooth((.42*big+.33*mid+.25*fine-.44)/.10)[:, None]
        tone = np.array([.070, .047, .040])*ling+np.array([.158, .122, .056])*(1.-ling)
        # strips that herdsmen have burnt, some black and some green again
        burnt = smooth((blots(q*[1., 2.2, 0.], 150., 29)-.70)/.05)[:, None]*ling
        tone += (np.array([.105, .108, .044])-tone)*(.75*burnt)
        green = smooth((150.-z+160.*(big-.5)+90.*(mid-.5))/60.)[:, None]
        tone += (np.array([.092, .100, .036])*np.exp(.5*(fine-.5))[:, None]-tone)*(.75*green)
        fern = (smooth((.6*mid+.4*fine-.52)/.09)*smooth((330.-z)/120.)*smooth((fall-.12)/.1))[:, None]
        tone += (np.array([.150, .084, .036])-tone)*(.7*fern)
        wet = np.maximum(cut, .7*cut2)[:, None]
        tone += (np.array([.062, .068, .028])-tone)*(.72*wet)
        rock = np.maximum(smooth((z-430.-150.*(big-.5))/170.)*smooth((steep-.35)/.3), smooth((steep-.70+.35*(fine-.5))/.42))
        tone += (np.array([.128, .114, .098])*np.exp(.6*(fine-.5))[:, None]-tone)*(.62*rock)[:, None]
        if strone.WINTER:
            tone += (np.array([.74, .765, .80])-tone)*snow(q, z, steep, rock)[:, None]
        tone += ((np.array([.060, .046, .038]) if strone.WINTER else np.array([.040, .042, .020]))-tone)*wood[:, None]
        tone = tone*np.exp(.40*(mid-.5)+.35*(fine-.5)+.30*(noise(q, 15., 30)-.5))[:, None]
        # Only what is seen from somewhere on the land or on the walls is kept.
        m, k = a.shape
        lift = np.arctan2(z-self.lens, far).reshape(a.shape)
        top = np.maximum.accumulate(lift-.020, 1)
        seen = lift >= np.concatenate([top[:, :1]-1., top[:, :-1]], 1)
        i, j = np.meshgrid(np.arange(m-1), np.arange(k-1), indexing='ij')
        s = (i*k+j).ravel()
        f = np.concatenate([np.stack([s, s+k, s+k+1], 1), np.stack([s, s+k+1, s+1], 1)])
        f = f[seen.ravel()[f].any(1)]
        q = p.reshape(-1, 3)
        # The bed of the loch out there is under its water.
        f = f[(q[f][:, :, 2]+heights.drop(np.hypot(q[f][:, :, 0], q[f][:, :, 1])) > self.bed).any(1)]
        turned = np.cross(q[f[:, 1]]-q[f[:, 0]], q[f[:, 2]]-q[f[:, 0]])[:, 2] < 0.
        f[turned] = f[turned][:, ::-1]
        use, f = np.unique(f, return_inverse=True)
        out = kit.Mesh()
        out.add(q[use], n[use], q[use, :2], tone[use], 'ground', f.reshape(-1, 3), 1., 1.)
        return out
