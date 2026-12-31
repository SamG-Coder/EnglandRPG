"""What the tenants have made of the slope: a dyke of stones and turf round all of
it with a gate on the road, small fields in ridges, and the burns between them."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import boulders  # noqa: E402
import ground as city_ground  # noqa: E402
import kit  # noqa: E402
import rubblework as rubble  # noqa: E402
import strone  # noqa: E402
import weeds  # noqa: E402
import yard  # noqa: E402
from path import dice  # noqa: E402
from quick import blots, noise  # noqa: E402
from weather import smooth  # noqa: E402

LONG, KINDS = 2.3, 11                   # metres of a piece of the dyke, and how many there are


def dyke(rng, k):
    """A piece of the dyke: rough stones without lime, laid as they came, with sods
    on the top and grass on those. x runs along it."""
    m = kit.Mesh()
    d, f = boulders.ball(3)
    half, high = .52, 1.02
    rows = 5
    for side in (-1., 1.):
        z = -.12
        for row in range(rows):
            rise = (high+.12)/rows*rng.uniform(.9, 1.1)
            x = -.5*LONG-rng.uniform(0., .2)
            while x < .5*LONG-.05:
                w = rng.uniform(.26, .62)*(1.15-.08*row)
                r = np.array([.5*w, rng.uniform(.17, .26), .5*rise])*rng.uniform(1.02, 1.14)
                v = np.sign(d)*abs(d)**.62*r*(1.+.42*(noise(d+7.*k+row+x, .7, 1501)-.5)+.16*(noise(d+3.*x, .25, 1502)-.5))[:, None]
                a = rng.normal(0., .12, 2)
                v[:, 2] += v[:, 0]*a[0]
                v[:, 1] += v[:, 0]*a[1]
                v += [x+.5*w, side*(half-.06*row-.10), z+.5*rise]
                out = side*v[:, 1] > .10
                own = f[out[f].any(1)]
                use, own = np.unique(own, return_inverse=True)
                p, n, uv, own = boulders.skin(v[use], own.reshape(-1, 3), rng, 1.)
                tone = rubble.TONES[rng.choice(len(rubble.TONES), p=rubble.SHARE)]*np.exp(rng.normal(0., .14))*np.exp(.5*(noise(p, .09, 1503)-.5))[:, None]
                tone = tone+(np.array([.30, .29, .25])-tone)*(.45*smooth((noise(p, .14, 1504)-.62)/.1))[:, None]
                moss = smooth((n[:, 2]-.1+.9*(noise(p, .2, 1505)-.5))/.5)[:, None]
                m.add(p, n, uv, tone+(np.array([.066, .078, .026])-tone)*(.7*moss), 'crag', own, .9)
                x += w-.02
            z += rise
    # Where it ends one sees no way in: a stone lies across in every course.
    for end in (-1., 1.):
        for row in range(rows):
            rise = (high+.12)/rows
            v = np.sign(d)*abs(d)**.62*np.array([.20, rng.uniform(.26, .32), .54*rise])*(1.+.40*(noise(d+5.*k+row+end, .7, 1515)-.5))[:, None]
            v += [end*(.5*LONG-.19), rng.normal(0., .02), -.12+(row+.5)*rise]
            p, n, uv, own = boulders.skin(v, f, rng, 1.)
            tone = rubble.TONES[rng.choice(len(rubble.TONES), p=rubble.SHARE)]*np.exp(.5*(noise(p, .09, 1503)-.5))[:, None]
            m.add(p, n, uv, tone, 'crag', own, .9)
    sods(m, rng, k, high)
    return m


def sods(m, rng, k, high):
    """Sods on the top of a piece, each as long as a spade is wide and a hand thick. They lie
    close together, sag over the outer stones and are frayed where they were cut."""
    d, f = boulders.ball(4)
    long = rng.uniform(.8, 1.25, 5)
    ends = np.r_[0., np.cumsum(long)]/long.sum()*(LONG+.06)-.5*LONG-.03
    grass = []
    for j, (a, b) in enumerate(zip(ends[:-1], ends[1:])):
        half, wide, thick = .5*(b-a)+.030, rng.uniform(.47, .55), rng.uniform(.055, .072)
        v = np.sign(d)*abs(d)**.27*np.array([half, wide, thick])
        q = v+np.array([3.1*j, 7.*k, 0.])
        # The cut edge is torn, and roots hold some of it longer than the rest.
        edge = smooth((abs(v[:, 1])/wide-.72)/.28)
        v[:, 1] *= 1.+edge*(.20*(noise(q, .17, 1506)-.55)+.12*(noise(q, .06, 1507)-.5))
        v[:, 0] += .022*(noise(q, .11, 1508)-.5)*smooth((abs(v[:, 0])/half-.6)/.4)
        v[:, 2] += (.055*(noise(q, .24, 1509)-.5)+.020*(noise(q, .07, 1510)-.5))*(v[:, 2] > 0.)
        turn, lean = rng.normal(0., .05), rng.normal(0., .035, 2)
        x, y = v[:, 0]*np.cos(turn)-v[:, 1]*np.sin(turn), v[:, 0]*np.sin(turn)+v[:, 1]*np.cos(turn)
        sag = .17*(abs(y)/.52)**2.3
        p = np.stack([x+.5*(a+b), y+rng.normal(0., .018), high+.13-sag+lean[0]*x+lean[1]*y+v[:, 2]+rng.normal(0., .010)], 1)
        p, n, uv, g = boulders.skin(p, f, rng, 1.)
        green = smooth((n[:, 2]-.12+.55*(noise(p, .10, 1511)-.5))/.32)
        tone = np.array([.085, .064, .044])*np.exp(.7*(noise(p, .05, 1512)-.5))[:, None]
        turf = np.array([.105, .104, .038])*np.exp(.6*(noise(p+k, .3, 1513)-.5)+rng.normal(0., .10))[:, None]
        m.add(p, n, uv, tone+(turf-tone)*green[:, None], 'ground', g, .95, .9*green)
        grass.append(p[n[:, 2] > .30])
    # It has grown on up there, longest where no beast reaches it, and hangs over the edges.
    top = np.concatenate(grass)
    at = top[rng.integers(len(top), size=1500)]+rng.normal(0., .012, (1500, 3))*(1., 1., 0.)
    dry = rng.random(len(at))[:, None]**1.4
    tone = np.array([.105, .125, .034])*(1.-dry)+np.array([.23, .185, .085])*dry
    clump = noise(at+k, .16, 1514)
    weeds.blades(m, at-(0., 0., .010), rng.uniform(0., 6.28, len(at)), (.05+.20*clump**1.5)*rng.uniform(.7, 1.3, len(at)), rng.uniform(.0022, .0045, len(at)), rng.uniform(.3, 1., len(at)), tone*.8, tone*1.15)


def line(points, step):
    """Points at even distances along a bent line, and which way it runs there."""
    p = np.asarray(points, float)
    from scipy.interpolate import CubicSpline
    s = np.concatenate([[0.], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    fine = CubicSpline(s, p)(np.linspace(0., s[-1], 40*len(p)))
    s = np.concatenate([[0.], np.cumsum(np.linalg.norm(np.diff(fine, axis=0), axis=1))])
    at = np.arange(.5*step, s[-1], step)
    q = np.stack([np.interp(at, s, fine[:, k]) for k in (0, 1)], 1)
    return q, kit.unit(np.gradient(q, axis=0))


def march(place):
    """The dyke from the loch in the south to the mouth of the glen, and its gate."""
    rng = place.lone('march')
    at, way = line(strone.MARCH, LONG-.12)
    gate = np.asarray(strone.MARCH_GATE)
    # Two pieces that meet are equally high there, however uneven the ground is.
    seams = np.concatenate([at[:1]-way[:1]*.5*LONG, .5*(at[1:]+at[:-1]), at[-1:]+way[-1:]*.5*LONG])
    foot = np.array([np.mean([place.land.height(*(p+np.array([-d[1], d[0]])*u)) for u in (-.3, 0., .3)]) for p, d in zip(seams, np.concatenate([way[:1], way]))])
    last = []
    for i, (q, d) in enumerate(zip(at, way)):
        if np.hypot(*(q-gate)) < 2.1 or place.land.height(*q) < .15:
            continue
        k = int(rng.choice([v for v in range(KINDS) if v not in last[-5:]]))
        last.append(k)
        dx, dy = d*(foot[i+1]-foot[i])/np.hypot(*(seams[i+1]-seams[i]))
        yaw = float(np.arctan2(d[1], d[0]))+np.pi*int(rng.integers(2))
        place.prototype(f'Dyke {k}', lambda k=k: dyke(place.own('dyke', k), k)).append(
            [*q, float(.5*(foot[i]+foot[i+1]))-.08, yaw, rng.uniform(.985, 1.03), float(np.clip(dx, -1.35, 1.35)), float(np.clip(dy, -1.35, 1.35))])
        place.solid.append(city_ground.rectangle(q, d, (.5*LONG+.1, .42)))
    # Two hurdles shut the road at night and when beasts are about. By day they stand
    # back beside it, and a rider has room between them.
    k = int(np.argmin(np.hypot(*(at-gate).T)))
    d = way[k]
    within = np.array([d[1], -d[0]])
    for s in (-1., 1.):
        q, along = gate+d*s*1.82+within*1.05, within+d*s*.12
        place.hurdle(q, along, 1.05)
        place.solid.append(city_ground.rectangle(q, along, (1.05, .12)))


def fields(place):
    """Stooks on the ridges that are cut already."""
    if strone.WINTER:
        return
    from stones import seat
    from wildwood import spun
    for at, half, way, _ in strone.FIELDS:
        d = np.asarray(way, float)/np.hypot(*way)
        n = (np.asarray(half)/(1.78*yard.STUBBLE)).astype(int)+1
        i, j = (v.ravel() for v in np.meshgrid(np.arange(-n[0], n[0]+1), np.arange(-n[1], n[1]+1), indexing='ij'))
        u, v = ((q+.20*(dice(i, j, 1952+k)-.5))*1.78*yard.STUBBLE for k, q in enumerate((i, j)))
        x, y = at[0]+d[0]*u-d[1]*v, at[1]+d[1]*u+d[0]*v
        on = place.land.form(x, y)['plough'] > .55+.35*(noise(np.stack([x, y, 0.*x], 1), 1.3, 1951)-.5)
        x, y, i, j = (q[on] for q in (x, y, i, j))
        z, dx, dy, over = seat(place.land, x, y, .3)
        turn = float(np.arctan2(d[1], d[0]))
        for a, b, c, e, f, o, g, h in zip(x, y, z, dx, dy, over, i, j):
            k = int(spun(g, h, 5)*7)
            place.prototype(f'Stubble {k}', lambda k=k: yard.stubble(place.own('stubble', k))).append(
                [float(a), float(b), float(c-.5*o), turn+(np.pi if spun(h, g, 3) > .5 else 0.)+.12*(float(spun(g, h, 9))-.5), 1.02, float(np.clip(e, -1.2, 1.2)), float(np.clip(f, -1.2, 1.2))])
    rng = place.lone('stooks')
    for n, (at, half, way, _) in enumerate(strone.FIELDS):
        if n % 2:
            continue
        d = np.asarray(way, float)/np.hypot(*way)
        side = np.array([-d[1], d[0]])
        rows = np.arange(-half[1]+2.3, half[1]-1., 4.6)
        for v in rows:
            for u in np.arange(-half[0]+2., half[0]-1., 5.4):
                if rng.random() < .18:
                    continue
                q = np.asarray(at)+d*(u+rng.normal(0., .5))+side*(v+rng.normal(0., .25))
                k = int(rng.integers(4))
                place.put(f'Stook {k}', lambda k=k: yard.stook(place.own('stook', k), 3), q, (1., rng.normal(0., .3)), rng.uniform(.82, .96))
                place.solid.append(city_ground.rectangle(q, (1., 0.), (.6, .45)))


def tilled(x, y, z, look):
    """The ridges of the fields: soil that was turned to their middles for years."""
    for at, half, way, seed in strone.FIELDS:
        d = np.asarray(way, float)/np.hypot(*way)
        u, v = (x-at[0])*d[0]+(y-at[1])*d[1], (y-at[1])*d[0]-(x-at[0])*d[1]
        on = np.where((abs(u) < half[0]+3.) & (abs(v) < half[1]+3.))[0]
        if not len(on):
            continue
        p = np.stack([x[on], y[on], 0.*on], 1)
        inner = np.minimum(half[0]-abs(u[on]), half[1]-abs(v[on]))+1.6*(blots(p, 5., seed)-.5)
        w = smooth(inner/1.1)
        ridge = np.cos(2.*np.pi*(v[on]+.25*np.sin(u[on]/7.+seed))/4.6)
        z[on] += w*(.17*ridge+.05*(noise(p, .5, seed+1)-.5)+.03*(noise(p, .17, seed+2)-.5))
        look['plough'][on] = np.maximum(look['plough'][on], w)
        look['wet'][on] = np.maximum(look['wet'][on], w*smooth((-ridge-.55)/.4)*.7)
    return z


class Burn:
    """A small stream: its course, and how low it has cut itself."""

    def __init__(self, points, half, deep, seed):
        self.at, self.way = line(points, .5)
        from scipy.spatial import cKDTree
        self.tree = cKDTree(self.at)
        self.half, self.deep, self.seed = half, deep, seed
        self.level, self.ways = None, ()

    def near(self, x, y, reach):
        far, k = self.tree.query(np.stack([x, y], 1), distance_upper_bound=reach)
        on = np.where(np.isfinite(far))[0]
        k = k[on]
        d = np.stack([x[on], y[on]], 1)-self.at[k]
        return on, d[:, 1]*self.way[k, 0]-d[:, 0]*self.way[k, 1], k

    def settle(self, height):
        """The water always goes down, in small steps and pools."""
        from scipy import ndimage
        z = ndimage.gaussian_filter1d(height(*self.at.T), 3., mode='nearest')-self.deep
        level = np.minimum.accumulate(z)
        # Where a road goes through it wheels have made it level, with a small fall
        # above the ford and one below it.
        for way in self.ways:
            on = way.tree.query(self.at)[0] < way.half+.5
            if on.any():
                level[on] = np.median(level[on])
        level = np.minimum.accumulate(ndimage.gaussian_filter1d(level, .9, mode='nearest'))
        self.level = np.maximum(level, .0)

    def cut(self, x, y, z, look):
        if self.level is None:
            return z
        on, off, k = self.near(x, y, 4.5)
        if not len(on):
            return z
        p = np.stack([x[on], y[on], 0.*off], 1)
        half = self.half*(1.+1.1*(blots(p, 2.6, self.seed)-.5))
        out = abs(off)-half
        bed = self.level[k]-.21+.10*(noise(p, .5, self.seed+1)-.5)+.05*(noise(p, .16, self.seed+2)-.5)
        bank = bed+.92*np.maximum(out, 0.)+.07*smooth(out/.25)
        new = np.minimum(z[on], bank+.12*(noise(p, .8, self.seed+3)-.5)*smooth(out/.4))
        z[on] = new
        look['stream'][on] = np.maximum(look['stream'][on], smooth((.35-out)/.4))
        look['wet'][on] = np.maximum(look['wet'][on], smooth((1.2-out)/1.))
        return z


def water(mesh, burns, takes):
    """The water of the burns, for the mesh of the loch."""
    for burn in burns:
        n = len(burn.at)
        u = np.linspace(-1., 1., 9)
        side = np.stack([-burn.way[:, 1], burn.way[:, 0]], 1)
        wide = 1.9*burn.half
        x = burn.at[:, None, 0]+side[:, None, 0]*u*wide
        y = burn.at[:, None, 1]+side[:, None, 1]*u*wide
        z = np.broadcast_to(burn.level[:, None]-.015, x.shape)
        fall = np.gradient(burn.level, .5)
        q = np.stack([x.ravel(), y.ravel(), 0.*x.ravel()], 1)
        wave = np.stack([.30*(noise(q, .42, burn.seed+5)-.5), .30*(noise(q, .42, burn.seed+6)-.5)], 1)
        normal = np.column_stack([-(burn.way[:, None, 0]*fall[:, None]*np.ones(9)).ravel()*.8+wave[:, 0], -(burn.way[:, None, 1]*fall[:, None]*np.ones(9)).ravel()*.8+wave[:, 1], np.ones(x.size)])
        i = np.add.outer(np.arange(n-1)*9, np.arange(8)).ravel()
        f = np.concatenate([np.stack([i, i+9, i+10], 1), np.stack([i, i+10, i+1], 1)])
        p = np.stack([x, y, z], -1).reshape(-1, 3)
        turned = np.cross(p[f[:, 1]]-p[f[:, 0]], p[f[:, 2]]-p[f[:, 0]])[:, 2] < 0.
        f[turned] = f[turned][:, ::-1]
        keep = burn.level[f[:, 0]//9] > .02
        mesh.add(p, kit.unit(normal), p[:, :2]*3., np.tile(2.2*np.asarray(takes), (len(p), 1)), 'ruffle', f[keep], .35, .8)


def stones_of(place, burns):
    """Stones in the beds of the burns and beside them."""
    import stones
    rng = place.lone('burn stones')
    for burn in burns:
        k = int(len(burn.at)*2.6)
        i = rng.integers(0, len(burn.at), k)
        off = rng.normal(0., burn.half*1.25, k)
        side = np.stack([-burn.way[i, 1], burn.way[i, 0]], 1)
        q = burn.at[i]+side*off[:, None]+rng.normal(0., .2, (k, 2))
        r = .045*(.32/.045)**(rng.random(k)**2.3)
        free = np.ones(k, bool)
        for way in place.land.ways:
            on, near, _ = way.near(*q.T, 3.)
            free[on[(abs(near) < way.half+.2) & (r[on] > .09)]] = False
        stones.lay(place, np.column_stack([q, r, rng.random((k, 2))])[free], .30)
        for a, s in zip(q[free], r[free]):
            if s > .22:
                place.solid.append(city_ground.rectangle(a, (1., 0.), (.75*s, .65*s)))
