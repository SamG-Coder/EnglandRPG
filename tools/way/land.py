"""The land that the way goes through: how high it lies, what the road, the
hedge banks and the river have done to it, and what covers it."""
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city')]
import kit  # noqa: E402
import relief  # noqa: E402
import way  # noqa: E402
from weather import noise, smooth  # noqa: E402

# Metres along the road, and there: half the width of the road, how deep it lies
# in the land, how high the banks beside it are, and how steep its sides.
A, B = way.A, way.B
PROFILE = np.array([
    (0., 2.3, .05, 0., .5), (14., 2.3, .25, .25, .6), (A[1]-8., 2., 1.15, .9, 1.1), (A[2]+6., 2., 1.3, .95, 1.1),
    (A[3]-24., 2.1, .8, .5, .9), (A[3]+4., 2.4, .12, 0., .5), (way.BROW-40., 2.6, .10, 0., .5),
    (way.BROW+10., 2.1, .7, 0., .9), (way.BROW+60., 1.9, 1.5, .1, 1.2), (way.BROW+150., 1.9, 1.2, 0., 1.1),
    (way.BROW+230., 1.8, 1.7, .1, 1.2), (way.FOOT-20., 1.9, .9, 0., 1.), (way.FOOT+50., 2., .35, 0., .8),
    (way.MEADOW-40., 2., .30, 0., .8), (way.MEADOW+10., 2.2, .06, 0., .5), (way.BRIDGE+40., 2.3, .06, 0., .5),
    (B[0]-20., 2.5, .10, 0., .5), (B[0]+30., 2.1, .7, .4, .9), (B[1]-6., 2., 1.35, .9, 1.1),
    (B[2]+18., 2., 1.35, .9, 1.1), (B[3]-8., 2.2, .6, .3, .7), (B[3]+30., 2.8, .15, 0., .5), (B[4], 4.4, .06, 0., .5)])


def least(a, b, k):
    """The smaller of two heights with a round corner."""
    t = np.clip(.5+.5*(b-a)/k, 0., 1.)
    return b+(a-b)*t-k*t*(1.-t)


class Land:
    def __init__(self, york=None):
        """york is the ground of the city, whose fields the road joins."""
        if york is None:
            import ground
            york = ground.Ground(np.random.default_rng(1368))
        self.york = york
        self.survey = relief.Survey()
        self.lane = way.Line(way.spline(np.array(way.LANE)+way.VILLAGE[:2], 2.), 2.)
        self.wood = way.Line(way.spline(np.array(way.WOOD)+way.YORK[:2], 2.), 2.)
        self.river = way.Line(way.spline(way.RIVER, 1.))
        # The road follows the land, less its smaller bumps.
        s = way.ROAD.metres
        z = self.base(*way.ROAD.points.T)
        z = ndimage.gaussian_filter1d(z, 11., mode='nearest')
        deck = way.WATER+3.1
        near = abs(s-way.BRIDGE)
        ramp = smooth((46.-near)/30.)
        self.level = z-np.interp(s, PROFILE[:, 0], PROFILE[:, 2])
        self.level = self.level+(deck-self.level)*ramp
        self.deck = deck

    def base(self, x, y):
        """The land before anybody walked there."""
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        shape, x, y = x.shape, x.ravel(), y.ravel()
        z = self.survey.height(x-way.SURVEY[0], y-way.SURVEY[1])
        # The vale lies flat. It is not so low as in truth, because the way to it
        # is not so long.
        p = np.stack([x, y, 0.*x], 1)
        r = np.hypot(x+500., y-150.)
        near = 1.-smooth((r-900.)/1500.)
        flat = smooth((-150.-x)/190.)*smooth((y+370.+170.*(noise(p, 260., 60)-.5))/210.)*near
        some = flat > 0.
        vale = way.VALE+1.3*(noise(p[some], 170., 61)-.5)+.5*(noise(p[some], 38., 62)-.5)
        z[some] += flat[some]*(vale-z[some])
        # and nothing before it lies lower
        z += near*smooth((60.-x)/120.)*(-least(-z, -(way.VALE+.4), 4.)-z)
        # Close to the village and close to York the land is theirs.
        for line, own in ((self.lane, self._village), (self.wood, self._york)):
            box = (x > line.points[:, 0].min()-170.) & (x < line.points[:, 0].max()+170.)
            box &= (y > line.points[:, 1].min()-170.) & (y < line.points[:, 1].max()+170.)
            ids = np.where(box)[0]
            far = abs(line.near(x[ids], y[ids])[0])
            ids, far = ids[far < 160.], far[far < 160.]
            w = smooth((160.-far)/115.)
            z[ids] += w*(own(x[ids], y[ids])-z[ids])
        r = np.hypot(x, y)
        z = np.where(r > 2500., z-relief.drop(r), z)
        return z.reshape(shape)

    def _village(self, x, y):
        return self.survey.height(x-way.VILLAGE[0], y-way.VILLAGE[1])+way.VILLAGE[2]

    def _york(self, x, y):
        return self.york.fields(x-way.YORK[0], y-way.YORK[1])+way.YORK[2]

    def height(self, x, y):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        shape, x, y = x.shape, x.ravel(), y.ravel()
        z = self.base(x, y)
        far, s = way.ROAD.near(x, y)
        on = np.where(abs(far) < 26.)[0]
        if len(on):
            z[on] = self.trodden(x[on], y[on], z[on], far[on], s[on])
        far, run = self.river.near(x, y)
        on = np.where(abs(far) < 30.)[0]
        if len(on):
            low = self.washed(x[on], y[on], z[on], far[on])
            # The road stands on a causeway as far as the bridge begins.
            d, s = way.ROAD.near(x[on], y[on])
            dam = smooth((4.6-abs(d))/2.4)*(abs(s-way.BRIDGE) > 14.2)
            z[on] = low+(z[on]-low)*dam
        return z.reshape(shape)

    def trodden(self, x, y, z, far, s):
        """What carts, feet and rain have made of the road, and people of its
        sides."""
        half, deep, bank, steep = (np.interp(s, PROFILE[:, 0], PROFILE[:, i]) for i in (1, 2, 3, 4))
        p = np.stack([x, y, 0.*x], 1)
        slow, mid, fine = noise(p, 4.7, 71)-.5, noise(p, 1.15, 72)-.5, noise(p, .37, 73)-.5
        # Earth has slipped from the steep sides here and there, and roots hold
        # it in between.
        worn = smooth((deep-.35)/.5)
        slip = worn*(1.1*(noise(p, 7.5, 76)-.45)+.55*(noise(p, 2.1, 77)-.5)+.3*(noise(p, .8, 79)-.5))
        steep = steep*(1.+.6*worn*(noise(p, 4.2, 78)-.45))
        road = np.interp(s, way.ROAD.metres, self.level)
        over = np.maximum(abs(far)-half-.35*slow-np.maximum(slip, -.25), 0.)
        up = road+steep*over*(1.+.5*slow)
        down = road-.55*over
        cut = np.where(over > 0., least(z, up, .28), np.minimum(z, up))
        cut = -least(-cut, -down, .28)
        # the hedge bank stands on the shoulder of the lane
        top = (deep+.35)/np.maximum(steep, .1)+1.1
        cut = cut+bank*np.exp(-((over-top-.5*slow)/1.15)**2)*(1.+.5*mid)*smooth(over/.8)
        w = smooth((25.-abs(far))/6.)
        inside = smooth((half+.4-abs(far))/.9)
        near = abs(s-way.BRIDGE)
        earth = smooth((near-15.)/3.)
        ruts = np.zeros(len(x))
        for wheel in (-.72, .72):
            wander = wheel+.55*slow
            ruts = np.maximum(ruts, np.exp(-((far-wander)/.19)**2))
        rough = -(.075+.03*worn)*ruts*(.5+.65*np.clip(mid+.5, 0., 1.))+.05*mid+.022*fine+.03*slow
        # Rain has cut runnels into the highest sides.
        high = smooth((np.minimum(z, up)-road-2.)/2.5)*smooth((over-.8)/1.5)
        fall = np.stack([s+.8*slow, .15*over, 0.*s], 1)
        runs = high*(.9*(noise(fall, 2.9, 83)-.5)+.45*(noise(fall, 1.2, 84)-.5)+.8*slow)
        side = .05*mid+.012*fine+worn*(.14*mid+.05*fine)*smooth(over/.5)+runs
        rough = inside*rough*earth+(1.-inside)*side*w
        return z+w*(cut-z)+rough

    def washed(self, x, y, z, far):
        """The bed and the banks of the river."""
        p = np.stack([x, y, 0.*x], 1)
        slow, mid = noise(p, 6.5, 74)-.5, noise(p, 1.3, 75)-.5
        d = abs(far)+2.4*slow+.6*mid
        bed = way.WATER+np.interp(d, [0., 6., 11.2, 12.6, 13.3, 15.5, 19., 26.], [-1.9, -1.5, -.55, -.05, .35, 1.25, 2.1, 5.])
        return least(z, bed, .3)

    def slope(self, x, y, e=.4):
        x, y = np.asarray(x, float), np.asarray(y, float)
        return ((self.height(x+e, y)-self.height(x-e, y))/(2*e), (self.height(x, y+e)-self.height(x, y-e))/(2*e))

    # what covers it

    def wooded(self, x, y):
        """Where trees shade the ground, from none to all."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        p = np.stack([x, y, 0.*x], 1)
        edge = 26.*(noise(p, 55., 81)-.5)+9.*(noise(p, 14., 82)-.5)
        far, s = way.ROAD.near(x, y)
        # The slope and what lies at its foot, as far as the meadows of the river.
        z = self.base(x, y)
        hang = smooth((way.BROW_LINE(y)-x+edge)/7.)
        shore = abs(self.river.near(x, y)[0])
        wood = hang*smooth((shore-58.+1.2*edge)/9.)*smooth((x+262.+edge)/9.)
        # the last wood, round the sunk lane
        q = self.wood.near(x, y)
        on = q[1] > 0.
        middle = np.hypot(x-way.WOOD_AT[0], y-way.WOOD_AT[1])
        last = smooth((way.WOOD_REACH-middle+edge)/8.)*on
        glade = np.hypot((x-way.GLADE[0])/way.GLADE[2], (y-way.GLADE[1])/way.GLADE[3])
        wood = wood*smooth((glade-1.+.02*edge)/.18)
        return np.maximum(wood, last)*(z < 60.)

    def light(self, x, y):
        """Gaps in the wood, from none to all. There are more of them by the
        road, where people keep the trees apart."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        p = np.stack([x, y, 0.*x], 1)
        a = abs(way.ROAD.near(x, y)[0])
        return smooth((noise(p, 19., 93)*.75+noise(p, 6., 94)*.25+.10*smooth((26.-a)/18.)-.56)/.10)

    def cover(self, x, y, falls=None):
        """Tone, share of grass, roughness and kind of the ground: 0 for soil and
        turf, 1 for fallen leaves, 2 for the dark earth of the wood. falls is how
        steep it is there, for whoever knows that already."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        p = np.stack([x, y, 0.*x], 1)
        slow, mid, fine = noise(p, 5.6, 83), noise(p, .9, 84), noise(p, .27, 85)
        broad = noise(p, 60., 86)
        far, s = way.ROAD.near(x, y)
        half, bank = np.interp(s, PROFILE[:, 0], PROFILE[:, 1]), np.interp(s, PROFILE[:, 0], PROFILE[:, 3])
        trees = self.wooded(x, y)
        wood = trees*(1.-.75*self.light(x, y))
        a = abs(far)
        # how much feet and wheels have kept bare
        trod = smooth((half+.25-a+.9*(mid-.5)+.8*(slow-.5))/.7)
        mane = np.exp(-(far/.34)**2)*smooth((slow-.38)/.2)
        ruts = np.exp(-((a-.72)/.30)**2)
        chalk = smooth((x-150.)/60.)
        dry = np.array([.205, .165, .115])*(1.-chalk[:, None])+np.array([.30, .262, .20])*chalk[:, None]
        damp = np.array([.098, .073, .049])*(1.-chalk[:, None])+np.array([.165, .135, .092])*chalk[:, None]
        soil = dry+(damp-dry)*np.clip(.40+.45*ruts*trod+.7*(slow-.5)+.5*(mid-.5), 0., 1.)[:, None]
        spent = np.clip(.36+.9*(slow-.5)+.7*(mid-.5)+.8*(broad-.5), 0., 1.)[:, None]
        grass = np.array([.112, .122, .040])*(1.-spent)+np.array([.205, .172, .080])*spent
        # heath on the common
        heath = self.heath(x, y)
        grass = grass+(np.array([.098, .078, .046])-grass)*(.75*heath)[:, None]
        share = np.clip((1.-.97*trod*(1.-.75*mane*(1.-wood)))*(1.-.5*smooth((mid*.6+slow*.6-.72)/.12)), 0., 1.)
        # far fields, each with a tone of its own
        away = smooth((a-160.)/80.)*(1.-wood)
        band = np.floor((x*.83-y*.56)/95.)+np.floor((x*.5+y*.86)/190.)*3.
        field = np.array([.140, .125, .056])*np.exp(.22*np.sin(band*1.7)[:, None]+.07*np.sin(band*2.9)[:, None]*[1., 0., -1.])
        grass = grass+(field-grass)*away[:, None]
        tone = soil*(1.-share[:, None])+grass*share[:, None]
        rough = .8+.2*share
        # in the wood
        path = smooth((half+.05-a+1.1*(mid-.5)+.7*(fine-.5))/.45)
        leaves = np.array([.190, .134, .080])*np.exp(.55*(slow-.5)+.35*(mid-.5))[:, None]
        moss = smooth((mid*.55+slow*.6-.66)/.10)*.55
        leaves = leaves+(np.array([.105, .122, .040])-leaves)*moss[:, None]
        earth = np.array([.205, .158, .108])*np.exp(.6*(slow-.5)+.4*(mid-.5)-.45*ruts)[:, None]
        # No leaf stays on a steep bank. There one sees the earth, with moss.
        fall = np.zeros(len(x))
        bank = np.where((a < 13.) & (trees > .05))[0]
        if len(bank):
            falls = np.hypot(*self.slope(x[bank], y[bank], .3)) if falls is None else falls[bank]
            fall[bank] = smooth((falls-.52+.35*(fine[bank]-.5))/.22)*(1.-path[bank])
        green = smooth((mid*.5+slow*.6-.50)/.14)*.75
        side = np.array([.150, .108, .068])*np.exp(.7*(slow-.5)+.6*(mid-.5)+.3*(fine-.5))[:, None]
        side = side+(np.array([.082, .104, .030])-side)*green[:, None]
        blend = np.clip(path+.18*(fine-.5), 0., 1.)[:, None]
        floor_ = leaves+(earth-leaves)*blend
        floor_ = floor_+(side-floor_)*fall[:, None]
        # The road is the same dark earth all through the wood, the grass of the
        # gaps only stands beside it.
        rest = np.maximum(wood, trees*np.maximum(path, fall))-.5-.5*(mid-.5)-.3*(fine-.5)
        inside = rest > 0.
        # Towards the trees the open ground takes on the colour of their floor.
        under = np.maximum(smooth((rest+.40)/.36), smooth(trees/.4)*trod)[:, None]
        tone = tone+(floor_-tone)*under
        share = share*(1.-.9*smooth((rest+.28)/.26))
        kind = np.where(inside, np.where((path > .5) | (fall > .5), 2, 1), 0)
        # some grass holds on where there is moss
        share = np.where(kind == 2, .55*fall*smooth((green-.3)/.4)*(path < .3), share*(kind == 0))
        tone = np.where(inside[:, None], floor_, tone)
        rough = np.where(inside, .93-.12*path*ruts, rough)
        return tone, share, rough, kind

    def heath(self, x, y):
        """Heather and ling on the common, from none to all."""
        p = np.stack([x, y, 0.*np.asarray(x)], 1)
        west = smooth((-352.-x)/12.)*(1.-self.wooded(x, y))
        return west*smooth((noise(p, 13., 87)*.6+noise(p, 4., 88)*.4-.42)/.10)

    # the earth as a mesh

    def sheets(self, levels, box, keep, rng):
        """Sheets of earth, finer the nearer the road. A level is the length of a
        cell, from where to where from the road, and how far the sheet lies
        under the finer one."""
        meshes = kit.Mesh()
        x0, x1, y0, y1 = box
        for step, near, far, drop in levels:
            block = max(4., 8.*step)
            bx, by = np.meshgrid(np.arange(x0, x1, block)+.5*block, np.arange(y0, y1, block)+.5*block, indexing='ij')
            d = abs(way.ROAD.near(bx.ravel(), by.ravel())[0])
            on = (d < far+block) & (d > near-block)
            bx, by = bx.ravel()[on], by.ravel()[on]
            n = int(round(block/step))
            c = (np.arange(n)+.5)*step-.5*block
            cx = (bx[:, None, None]+c[None, :, None]+0.*c[None, None]).ravel()
            cy = (by[:, None, None]+c[None, None, :]+0.*c[None, :, None]).ravel()
            d = abs(way.ROAD.near(cx, cy)[0])
            on = (d < far) & (d >= near) & (cx > x0) & (cx < x1) & (cy > y0) & (cy < y1)
            on[on] = keep(cx[on], cy[on])
            if not on.any():
                continue
            i = np.rint((cx[on]-x0)/step-.5).astype('i8')
            j = np.rint((cy[on]-y0)/step-.5).astype('i8')
            m = int(np.ceil((y1-y0)/step))+3
            corner = np.concatenate([i*m+j, (i+1)*m+j, (i+1)*m+j+1, i*m+j+1])
            ids, back = np.unique(corner, return_inverse=True)
            x, y = x0+ids//m*step, y0+ids % m*step
            z = self.height(x, y)
            e = max(.1, .5*step)
            dx, dy = self.slope(x, y, e)
            falls = np.hypot(dx, dy)
            if step < .5:
                z = z+rng.normal(0., .0025, len(z))
                dx, dy = dx+rng.normal(0., .025, len(z)), dy+rng.normal(0., .025, len(z))
            rim = np.bincount(back, minlength=len(ids)) < 4
            z = z-drop-rim*{.125: .03, .25: .05, .5: .10, 1.: .18}.get(step, .05*step)
            n = kit.unit(np.stack([-dx, -dy, np.ones_like(dx)], 1))
            tone, share, rough, kind = self.cover(x, y, falls)
            tone = tone*np.exp(rng.normal(0., .05, (len(x), 1)))
            a, b, c, d = back.reshape(4, -1)
            f = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
            # no stretch of it is like another
            p = np.stack([x, y, 0.*x], 1)
            uv = np.stack([x+.9*noise(p, 3.1, 89)+3.*noise(p, 17., 90), y+.9*noise(p, 3.1, 91)+3.*noise(p, 17., 92)], 1)
            if step < 1.:
                # On a steep bank it would be drawn out from top to bottom.
                far, s = way.ROAD.near(x, y)
                d = way.ROAD.at(s)[1]
                side = np.stack([-d[:, 1], d[:, 0]], 1)*np.sign(far)[:, None]
                high = np.clip(z-np.interp(s, way.ROAD.metres, self.level), 0., 4.)
                uv += side*(.42*high*smooth((14.-abs(far))/6.))[:, None]
            pick = np.median(kind[f], 1).astype(int)
            for k, name in enumerate(('ground', 'litter', 'loam')):
                own = f[pick == k]
                if len(own):
                    q, own = np.unique(own, return_inverse=True)
                    meshes.add(np.stack([x, y, z], 1)[q], n[q], uv[q], tone[q], name, own.reshape(-1, 3), rough[q],
                               share[q] if k == 0 else 0.)
        return meshes

    def horizon(self):
        """The country beyond, as far as one can see."""
        turn = np.linspace(0., 2.*np.pi, 181)
        ring = np.array([2150., 2600., 3300., 4300., 5600., 7300., 9500., 12500., 16500., 22000., 29000., 39500.])
        a, r = np.meshgrid(turn, ring, indexing='ij')
        x, y = r*np.cos(a), r*np.sin(a)
        z = self.height(x, y)-np.where(r < 2700., 9., 0.)
        e = .25*r
        dx = (self.height(x+e, y)-self.height(x-e, y))/(2*e)
        dy = (self.height(x, y+e)-self.height(x, y-e))/(2*e)
        n = kit.unit(np.stack([-dx, -dy, np.ones_like(dx)], -1))
        i, j = np.meshgrid(np.arange(len(turn)-1), np.arange(len(ring)-1), indexing='ij')
        m = len(ring)
        q = (i*m+j).ravel()
        f = np.concatenate([np.stack([q, q+m, q+m+1], 1), np.stack([q, q+m+1, q+1], 1)])
        rng = np.random.default_rng(5)
        tone = np.array([.105, .104, .050])*np.exp(rng.normal(0., .22, x.shape))[..., None]
        mesh = kit.Mesh()
        mesh.add(np.stack([x, y, z], -1), n, np.stack([x, y], -1), tone, 'ground', f, 1., 1.)
        return mesh
