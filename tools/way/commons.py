"""The land between the houses of the village, by what it was used for.

On the greens beasts bit the turf short, but for what they leave: thistles, docks,
nettles and the ranker grass round old dung, with molehills between them. The steep
sides of the dale carry long grass gone to straw and the domes of old ant hills. Behind
each toft its croft goes on, in low ridges: hay that was mown, stubble, or idle ground
with fat hen and mayweed. Where nobody has lived since the pestilence the grass stands
high, with nettles on the old dung. In the west the strips of the open field begin, and
round the church lie the graves of the parish. docs/history/place.md says what is known of each.

The old ground of these parts is one smooth sheet with large cells. Here it gets a cover
a finger above it with the shape and the colours of all that, and on the cover turf in
mats and single weeds, the same that grow round York (weeds.py) and beside every trodden
way (verge.py)."""
import numpy as np
from scipy import ndimage
from scipy.spatial import ConvexHull

import hem
import rubble
import verge
import weeds
from growth import faded, rank
from kit import unit
from weather import noise, smooth

STEP = .5                        # metres from corner to corner of the cover
LIFT = .016                      # so far it lies over the old ground
NONE, GREEN, SLOPE, HAY, STUBBLE, FALLOW, LEFT, WET, TOFT = range(9)
NAMES = 'nothing', 'green', 'slope', 'hay', 'stubble', 'fallow', 'left', 'wet', 'toft'
STEEP = .23                      # from this fall on nobody ploughs or mows
CROFT = dict(west=62., north=52., east=34., south=26., church=22.)      # how far a croft goes on behind its toft
RIDGE = 5.2                      # metres from ridge to ridge
# For each use: metres between mats of turf, and the shares of short, rough and faded ones.
TURF = {GREEN: (2.5, .80, .20, .16), SLOPE: (2.4, .44, .56, .40), HAY: (2.2, .50, .50, .24), FALLOW: (2.6, .60, .30, .16),
        LEFT: (1.8, .0, 1., .48), WET: (1.9, .10, .90, .12)}
# Single tufts between the mats on a square metre, a third as many of them long, and clods of earth.
TUFTS = {GREEN: .55, HAY: .55, FALLOW: 1.1, STUBBLE: .35, SLOPE: .20}
CLODS = {FALLOW: 1.5, STUBBLE: .8}
# The close sward itself lies in small mats so many metres apart.
SWARD = {GREEN: 1.45, HAY: 1.55, SLOPE: 1.5, FALLOW: 2.7, LEFT: 1.8, WET: 1.8, TOFT: 1.55}
STRIP, BALK = 6.6, .8            # metres across a strip of the western field, and of the grass between two
# And what stands in them on a place of 1.7 m by 1.7 m, one in so many.
WEEDS = {GREEN: dict(Ragwort=.007, Thistle=.020, Dock=.012, Dung=.010, Clover=.050, Waybread=.018, Mayweed=.004), SLOPE: dict(Ragwort=.010, Thistle=.024, Dock=.004, Clover=.024),
         HAY: dict(Dock=.022, Clover=.060, Thistle=.010), STUBBLE: {'Fat hen': .055, 'Mayweed': .075, 'Thistle': .024, 'Dock': .010},
         FALLOW: {'Fat hen': .20, 'Mayweed': .26, 'Thistle': .15, 'Dock': .06, 'Mugwort': .03, 'Waybread': .08}, LEFT: dict(Nettle=.085, Dock=.045, Thistle=.050, Mugwort=.026, Burdock=.010, Ragwort=.020),
         WET: dict(Dock=.05, Nettle=.03, Clover=.03)}


# The road to York and the yard of the stable bring ground of their own.
OTHERS = (-210., 95., -170., 149.), (-6., -86., 17., -58.)


def dice(*seeds):
    return np.random.default_rng([1368, 41, *seeds])


def grain(p):
    """What is left of a fine grain when the colours of neighbouring corners flow together."""
    return .16*(noise(p, 1.05, 658)-.5)


class Commons:
    def __init__(self, scene):
        self.scene, self.land, self.rng = scene, scene.land, dice(1)
        a, b = scene.line.min(0)-3., scene.line.max(0)+3.
        self.lower = np.floor(a/STEP)*STEP
        self.size = np.ceil((b-self.lower)/STEP).astype(int)+1
        x, y = np.meshgrid(*(self.lower[k]+STEP*np.arange(self.size[k]) for k in (0, 1)), indexing='ij')
        self.x, self.y = x, y
        self.q = np.stack([x.ravel(), y.ravel()], 1)
        self.p = np.column_stack([self.q, 0.*self.q[:, 0]])
        self.old = np.concatenate([self.land.old.at(q) for q in np.array_split(self.q, max(1, len(self.q)//60000))])
        self.grass = (-1.-self.old[:, 15]).reshape(x.shape)
        self.full, self.walls = self.stands()
        self.off = ndimage.distance_transform_edt(~self.full)*STEP
        self.wall = ndimage.distance_transform_edt(~self.walls)*STEP
        z = self.old[:, 2].reshape(x.shape)
        dx, dy = np.gradient(ndimage.gaussian_filter(z, 2.5), STEP)
        self.fall = np.hypot(dx, dy)
        self.divide()

    def cells(self, p):
        c = np.rint((np.asarray(p, float).reshape(-1, 2)-self.lower)/STEP).astype(int)
        return c[((c >= 0) & (c < self.size)).all(1)]

    def boxed(self, boxes, grow=0.):
        out = np.zeros(self.size, bool)
        for a, b, c, d in np.asarray(boxes, float).reshape(-1, 4):
            i0, j0 = np.floor((np.array([a, b])-grow-self.lower)/STEP).astype(int)
            i1, j1 = np.ceil((np.array([c, d])+grow-self.lower)/STEP).astype(int)
            out[max(i0, 0):max(i1+1, 0), max(j0, 0):max(j1+1, 0)] = True
        return out

    def stands(self):
        """Where something of the finished village stands or lies, and where of all that
        somebody is stopped by."""
        from bare import spread
        import stamford
        full = np.zeros(self.size, bool)
        for name, v, f in self.scene.village_parts():
            p = spread(v[:, :2].astype(float), f, .4)
            full[tuple(self.cells(p).T)] = True
        walls = self.boxed(np.concatenate([np.array(self.land.site['barriers'], float), stamford.stops(self.scene)]))
        water = np.zeros(self.size, bool)
        for name in ('Pond | water over the southern bed',):
            v, f = self.scene.village.part(name)
            water[tuple(self.cells(spread(v[:, :2].astype(float), f, .4)).T)] = True
        self.water = ndimage.distance_transform_edt(~water)*STEP if water.any() else np.full(self.size, 99.)
        return full | walls | water, walls

    # what the land is used for

    def divide(self):
        """One use for each corner of the grid, the way its furrows run, and how far it is
        from there to land of another kind."""
        s = self.scene
        inside = hem.inside(s.closed, self.x, self.y) & (hem.beside(s.line, self.x, self.y) > 1.3)
        use = np.full(self.size, GREEN)
        self.along = np.zeros((*self.size, 2))
        self.across = np.zeros(self.size)
        taken = np.zeros(self.size, bool)
        for h in s.held:
            t = h.toft
            u, v = t.own(self.x, self.y)
            taken |= (u > -.4) & (u < t.wide+.4) & (v > -1.2) & (v < t.deep+.4)
        for n, h in enumerate(s.held):
            t = h.toft
            row = t.name.split('-')[0]
            deep = CROFT.get(row, 0.)
            u, v = t.own(self.x, self.y)
            on = (u > 0.) & (u < t.wide) & (v > t.deep+.3) & (v < t.deep+deep) & ~taken
            if t.empty or t.kind == 'bare':
                kind = LEFT
            else:
                kind = (HAY, STUBBLE, FALLOW, STUBBLE, HAY)[int(dice(2, n).integers(5))]
            use[on] = kind
            self.along[on] = t.into
            self.across[on] = u[on]
            taken |= on
            if t.empty and not deep:
                on = (u > -3.) & (u < t.wide+3.) & (v > t.deep) & (v < t.deep+9.)
                use[on & (use == GREEN)] = LEFT
        # West of the crofts the open field begins: strips side by side, each as whoever holds
        # it has left it, with a balk of old grass between two.
        run = self.y+5.*np.sin(self.x/57.)+.03*self.x
        strip = np.floor(run/STRIP).astype(int)
        west = (self.x < -104.) & (self.y > -44.) & (self.y < 152.) & ~taken
        lies = np.array([(STUBBLE, STUBBLE, FALLOW, HAY, STUBBLE, FALLOW, HAY)[int(dice(3, n-strip.min()).integers(7))] for n in range(strip.min(), strip.max()+1)])[strip-strip.min()]
        balk = (run/STRIP % 1.)*STRIP < BALK
        head = abs(self.x+107.) < 3.                                    # where the plough turns
        use[west] = np.where(balk | head, SLOPE, lies)[west]
        self.along[west] = (1., -.03)
        self.across[west] = (run % STRIP)[west]+.5*RIDGE
        broad = noise(self.p, 14., 641).reshape(self.size)
        steep = self.fall+.10*(broad-.5) > STEEP
        use[steep & np.isin(use, (GREEN, STUBBLE, FALLOW, HAY))] = SLOPE
        use[(self.water < 7.+8.*(broad-.5)) & (self.water > 0.)] = WET
        self.toft = np.zeros(self.size, bool)
        for h in s.held:
            t = h.toft
            u, v = t.own(self.x, self.y)
            self.toft |= (u > -2.8) & (u < t.wide+2.8) & (v > -5.) & (v < t.deep+2.8)
        # How much of a yard is trodden, and how far it is from there to a door.
        self.worn, self.door = np.zeros(self.size), np.full(self.size, 99.)
        for h in s.held:
            t = h.toft
            u, v = t.own(self.x, self.y)
            near = (u > -3.5) & (u < t.wide+3.5) & (v > -6.) & (v < t.deep+3.5)
            self.worn[near] = np.maximum(self.worn[near], h.ground(self.x[near], self.y[near], np.zeros(near.sum()))[1])
            for f in h.frames:
                for q, _ in ([] if t.empty else f.doors()):
                    self.door = np.minimum(self.door, np.hypot(self.x-q[0], self.y-q[1]))
        # What people and beasts have trodden bare stays as it is, and so does all that lies close
        # to something that stands.
        ground = inside & (self.grass > .80) & (self.off > .9)
        ground &= ~ndimage.binary_dilation(self.grass < .55, iterations=1)
        for a, b, c, d in OTHERS:
            ground &= ~((self.x > a) & (self.x < c) & (self.y > b) & (self.y < d))
        self.use = np.where(ground, use, NONE)
        self.cover = (self.use > NONE) & ~self.toft
        # No scraps of it.
        ids, count = ndimage.label(self.cover)
        size = np.bincount(ids.ravel())
        self.cover &= size[ids] > 160
        self.rim = ndimage.distance_transform_edt(self.cover)*STEP
        self.lane = ndimage.distance_transform_edt(self.grass > .55)*STEP

    # the ground

    def ground(self):
        """The cover: heights, colours, and how much grass is on it."""
        n, m = self.size
        row, use, p = self.old, self.use.ravel(), self.p
        few, mid, fine = noise(p, 2.3, 651)-.5, noise(p, 1.05, 652)-.5, noise(p, 9., 653)-.5
        high = np.zeros(len(p))
        some = lambda *kinds: np.isin(use, kinds)
        high += np.where(some(GREEN, HAY, WET), .035+.075*few+.035*mid, 0.)
        # Old ant hills and tussocks.
        dome = smooth((noise(p, 1.35, 654)-.60)/.16)*smooth((noise(p, 13., 655)-.36)/.2)
        high += np.where(some(SLOPE), .04+.08*few+.15*dome, 0.)+np.where(some(LEFT), .06+.15*few+.07*mid, 0.)
        across = self.across.ravel()+.35*few
        ridge = .5-.5*np.cos(2.*np.pi*across/RIDGE)
        high += np.where(some(STUBBLE, FALLOW), .02+.17*ridge+.02*mid, 0.)+np.where(some(HAY), .11*ridge, 0.)
        high = np.maximum(high, 0.)*smooth(self.rim.ravel()/2.2)
        z = row[:, 2]+LIFT+high
        # The old sheet has larger cells. None of its corners may come through.
        z = self.over(z.reshape(n, m))
        # The colour of dry September turf: duller and browner than the old lawn, straw where it
        # has run to seed, and earth between the stalks of the crofts.
        tone = row[:, 8:11].astype(float)*[.76, .78, .84]
        broad = noise(p, 26., 656)-.5
        tone *= np.exp((.34*broad+.30*fine+.42*few+.30*mid)[:, None]*[1., .92, 1.])
        straw = faded(*self.q.T)*np.where(some(SLOPE, LEFT), 1., .62)
        nettle, dock, thistle = rank(*self.q.T)
        dark = np.maximum(nettle, .4*np.maximum(dock, thistle))
        tone *= 1.+(np.array([1.46, 1.24, 1.20])-1.)*straw[:, None]
        tone *= 1.+(np.array([.66, .80, .70])-1.)*(.8*dark)[:, None]
        tone = np.where(some(SLOPE, LEFT)[:, None], tone*[.97, .97, .92], tone)
        share = np.ones(len(p))
        soil = np.array([.70, .565, .44])*np.exp(.5*few+.45*mid+.2*broad)[:, None]
        open_ = np.where(some(STUBBLE), .80+.35*mid, np.where(some(FALLOW), .52+.9*few+.5*mid, 0.))
        # Bare spots where beasts lie, rub and pass, more of them near the lanes.
        lying = smooth((noise(p, 3.1, 657)-(.80-.10*smooth((9.-self.lane.ravel())/8.)))/.07)
        open_ = np.maximum(open_, np.where(some(GREEN), .85*lying, 0.))
        open_ = np.maximum(open_, np.where(some(SLOPE), .55*smooth((dome-.75)/.2)*(mid > .05), 0.))
        open_ = np.clip(open_, 0., 1.)*smooth(self.rim.ravel()/1.6)
        # Nothing ends along the edge of a cell.
        soft = lambda v: ndimage.gaussian_filter(v.reshape(n, m), .75).ravel()
        open_ = soft(open_)
        tone += (soil-tone)*open_[:, None]
        tone = np.stack([soft(tone[:, k]) for k in range(3)], 1)*np.exp(grain(p))[:, None]
        share -= open_
        self.bare = open_.reshape(n, m)
        self.z = z
        out = row.copy()
        rim = self.cover & ~ndimage.binary_erosion(self.cover)
        out[:, 2] = z.ravel()-np.where(rim.ravel(), .06, 0.)
        blend = smooth(self.rim.ravel()/3.)[:, None]
        out[:, 8:11] = np.clip(row[:, 8:11]+(tone-row[:, 8:11])*blend, .01, 1.6)
        out[:, 15] = -1.-share
        out[:, 7] = np.where(open_ > .4, .016, row[:, 7])
        dx, dy = np.gradient(z, STEP)
        out[:, 4:7] = unit(np.stack([-dx.ravel(), -dy.ravel(), np.ones(n*m)], 1))
        out[:, 14] = 0.
        # In pieces, so that the program has to look only at those near by.
        i, j = np.nonzero(self.cover[:-1, :-1] & self.cover[1:, :-1] & self.cover[:-1, 1:] & self.cover[1:, 1:])
        k = i*m+j
        block = 96
        which = (i//block)*1000+j//block
        for count, b in enumerate(np.unique(which), 1):
            c = k[which == b]
            f = np.concatenate([np.stack([c, c+m, c+m+1], 1), np.stack([c, c+m+1, c+1], 1)])
            ids, f = np.unique(f, return_inverse=True)
            self.scene.soil.append((f'Ground | Wharram | commons {count:02}', out[ids].astype('f4'), f.reshape(-1, 3)))
        # Feet walk on it as well, as far as the village has heights at all.
        said = ndimage.binary_erosion(self.cover)
        a = np.maximum(np.ceil((self.land.lower-self.lower)/STEP).astype(int), 0)
        b = np.minimum(np.floor((self.land.upper-self.lower)/STEP).astype(int)+1, self.size)
        high = np.where(said, np.rint(1000.*z), -400000).astype(int)[a[0]:b[0], a[1]:b[1]]
        self.scene.fields.append(dict(lower=(self.lower+a*STEP).tolist(), shape=list(high.shape), step=int(round(STEP/.125)), height_mm=high.T.ravel().tolist()))

    def over(self, z):
        """Lift the cover wherever a corner of the old ground would stand out of it."""
        v = self.land.old.v[:, :3].astype(float)
        c = (v[:, :2]-self.lower)/STEP
        on = ((c >= 0) & (c < self.size-1)).all(1)
        v, c = v[on], c[on]
        for _ in range(3):
            i, j = np.floor(c).astype(int).T
            a, b = c[:, 0]-i, c[:, 1]-j
            top = z[i, j]*(1-a)*(1-b)+z[i+1, j]*a*(1-b)+z[i, j+1]*(1-a)*b+z[i+1, j+1]*a*b
            low = v[:, 2]+.008-top
            bad = low > 0.
            if not bad.any():
                break
            for u in (0, 1):
                for w in (0, 1):
                    np.maximum.at(z, (i[bad]+u, j[bad]+w), z[i[bad]+u, j[bad]+w]+low[bad])
        return z

    def top(self, x, y):
        """Height of the ground that one sees, and its fall."""
        z = self.z if hasattr(self, 'z') else self.old[:, 2].reshape(self.size)
        c = np.stack([(np.asarray(x)-self.lower[0])/STEP, (np.asarray(y)-self.lower[1])/STEP])
        at = lambda a, b: ndimage.map_coordinates(z, [c[0]+a, c[1]+b], order=1, mode='nearest')
        return at(0, 0), (at(1, 0)-at(-1, 0))/(2*STEP), (at(0, 1)-at(0, -1))/(2*STEP)

    def at(self, grid, x, y):
        c = np.clip(np.rint(np.stack([(x-self.lower[0])/STEP, (y-self.lower[1])/STEP])).astype(int), 0, (self.size-1)[:, None])
        return grid[c[0], c[1]]

    # what grows

    def points(self, apart):
        lo, hi = self.lower+2., self.lower+STEP*(self.size-1)-2.
        x, y = np.meshgrid(np.arange(lo[0], hi[0], apart), np.arange(lo[1], hi[1], apart), indexing='ij')
        x = x+.5*apart*(np.arange(x.shape[1]) % 2)[None]
        off = self.rng.uniform(-.38, .38, (2, *x.shape))*apart
        x, y = (x+off[0]).ravel(), (y+off[1]).ravel()
        on = self.at(self.use, x, y) > NONE
        return x[on], y[on]

    def put(self, name, x, y, turn=None, tilt=1.):
        """Copies of one kind of weed or mat."""
        if not len(x):
            return
        group, kind = name.split(' | ')
        _, count, *_, size = (weeds.KINDS if group == 'Weeds' else weeds.MATS)[kind]
        z, dx, dy = self.top(x, y)
        turn = self.rng.uniform(0., 2.*np.pi, len(x)) if turn is None else turn
        rows = np.column_stack([x, y, z-.008, turn, self.rng.uniform(*size, len(x)), np.clip(tilt*dx, -1.2, 1.2), np.clip(tilt*dy, -1.2, 1.2)])
        which = self.rng.integers(count, size=len(x))
        # Nothing grows on the floor of a house, and close to the inside of its walls it is no
        # different from close to the outside.
        out = ~self.roofed(x, y)
        rows, which = rows[out], which[out]
        for i in range(count):
            if (which == i).any():
                full = f'{name} {i+1:02}'
                self.scene.prototype(full, lambda: weeds.make(full)).extend(np.round(rows[which == i], 4).tolist())

    def roofed(self, x, y):
        """Which points lie within the walls of a house or a barn that stands."""
        out = np.zeros(len(x), bool)
        for h in self.scene.held:
            for f in [] if h.toft.empty else h.frames:
                out |= f.outside(x, y) < .05
        return out

    def strays(self, x, y, reach=1.5):
        """How far the ground leaves a plane within reach of a point."""
        z, dx, dy = self.top(x, y)
        t = np.arange(6)*np.pi/3.
        return np.max([abs(self.top(x+reach*np.cos(a), y+reach*np.sin(a))[0]-z-reach*(dx*np.cos(a)+dy*np.sin(a))) for a in t], 0)

    def turf(self):
        rng = self.rng
        have = np.zeros(self.size)
        for name, rows in self.land.site['patches'].items():
            np.add.at(have, tuple(self.cells(np.array(rows, float)[:, :2]).T), 1.)
        self.have = ndimage.uniform_filter(have, 7)*49./12.25           # tufts of the village on a square metre
        for kind, (apart, short, rough, straw) in TURF.items():
            x, y = self.points(apart)
            on = (self.at(self.use, x, y) == kind) & (self.at(self.off, x, y) > 1.5) & (self.at(self.have, x, y) < 2.4) & (self.at(self.bare, x, y) < .45)
            on &= ~self.at(self.toft, x, y)
            x, y = x[on], y[on]
            flat = self.strays(x, y) < (.11 if kind in (SLOPE, LEFT, WET) else .08)
            pick, long = rng.random(len(x)), noise(np.column_stack([x, y, 0.*x]), 9., 661)+.35*noise(np.column_stack([x, y, 0.*x]), 26., 660)-.675
            # Beasts keep some places short and leave others alone.
            tall = pick < rough/(short+rough)+1.9*long
            for name, some in (('Rough', tall), ('Short', ~tall)):
                self.put(f'Sward | {name}', x[some & flat], y[some & flat])
                # Where a mat would hang over a bump two tufts have room.
                a, b = x[some & ~flat], y[some & ~flat]
                for _ in range(2):
                    self.put(f'Sward | {name} tuft', a+rng.uniform(-.9, .9, len(a)), b+rng.uniform(-.9, .9, len(a)))
            pale = faded(x, y)
            on = flat & (rng.random(len(x)) < straw*(.45+1.3*pale))
            self.put('Sward | Straw', x[on], y[on], .4+rng.normal(0., .5, on.sum())+np.pi*(rng.random(on.sum()) < .5))
        self.stubble()
        self.tufts()
        self.sward()
        self.wet()

    def sward(self):
        """What covers the ground between all that stands higher."""
        for kind, apart in SWARD.items():
            x, y = self.points(apart)
            yard = self.at(self.toft, x, y)
            on = (yard if kind == TOFT else ~yard & (self.at(self.use, x, y) == kind)) & (self.at(self.off, x, y) > .9)
            on &= (self.at(self.bare, x, y) < .35) & (self.at(self.worn, x, y) < .30) & (self.strays(x, y, .85) < .055)
            self.put('Sward | Close', x[on], y[on])

    def wet(self):
        """Rushes and sedge by the water, in clumps and not everywhere."""
        rng = self.rng
        x, y = self.points(.75)
        far = self.at(self.water, x, y)
        clump = noise(np.column_stack([x, y, 0.*x]), 2.4, 663)
        on = (self.at(self.use, x, y) == WET) & (far > .2) & (rng.random(len(x)) < np.clip(3.4*(clump-.46), 0., .9)*np.exp(-far/4.5)) & (self.at(self.off, x, y) > .25)
        x, y = x[on], y[on]
        z, dx, dy = self.top(x, y)
        for a, b, c, d, e in zip(x, y, z, dx, dy):
            name = f'Banks | Rush sprays {int(rng.integers(3))+1:02}' if rng.random() < .55 else f'Banks | Sedge {int(rng.integers(3))+1:02}'
            self.scene.lend(name, [a, b, c-.01, rng.uniform(0., 6.28), rng.uniform(.75, 1.25), .3*d, .3*e])

    def stones(self):
        """Chips of chalk in the lanes and at the gates, trodden in or loose."""
        rng = self.rng
        lo, hi = self.lower+2., self.lower+STEP*(self.size-1)-2.
        n = int(.75*np.prod(hi-lo))
        x, y = rng.uniform(lo[0], hi[0], n), rng.uniform(lo[1], hi[1], n)
        bare = np.maximum(self.at(1.-self.grass, x, y), .8*self.at(self.worn, x, y))
        heap = noise(np.column_stack([x, y, 0.*x]), 2.7, 664)
        on = (bare > .45) & (self.at(self.off, x, y) > .35) & (rng.random(n) < np.clip(.10+2.2*(heap-.40), .04, .9))
        for a, b, c in ((-6., -86., 12.),):                             # the yard of the stable has its own
            on &= ~((x > a) & (x < c) & (y > b) & (y < -59.))
        x, y = x[on], y[on]
        z, dx, dy = self.top(x, y)
        toft = self.at(self.toft, x, y)
        for a, b, c, d, e, own in zip(x, y, z, dx, dy, toft):
            name = f'Track chalk {int(rng.integers(6))+1:02}' if rng.random() < .8 else f'Chalk spill {int(rng.integers(4))+1:02}'
            self.scene.prototype('Wharram | '+name, lambda: rubble.make(name)).append(
                [round(float(a), 3), round(float(b), 3), round(float(c)+(.004 if own else 0.), 4), float(rng.uniform(0., 6.28)), float(rng.uniform(.7, 1.2)), float(d), float(e)])

    def tufts(self):
        """Single tufts between the mats, closer together here and there, and clods where the
        plough has gone."""
        rng = self.rng
        for table, clump in ((TUFTS, 3.4), (CLODS, 1.6)):
            most = 3.*max(table.values())
            n = int(most*STEP**2*(self.use > NONE).sum())
            i, j = np.nonzero(self.use > NONE)
            k = rng.integers(len(i), size=n)
            x, y = self.lower[0]+STEP*(i[k]+rng.uniform(-.5, .5, n)), self.lower[1]+STEP*(j[k]+rng.uniform(-.5, .5, n))
            much = np.zeros(NONE+TOFT+1)
            for kind, many in table.items():
                much[kind] = many
            heap = np.clip(.15+2.6*(noise(np.column_stack([x, y, 0.*x]), clump, 662)-.33), .05, 3.)
            on = (rng.random(n)*most < much[self.at(self.use, x, y)]*heap) & (self.at(self.off, x, y) > .35) & (self.at(self.have, x, y) < 4.)
            x, y = x[on], y[on]
            if table is TUFTS:
                long = rng.random(len(x)) < np.clip(.20+1.6*(noise(np.column_stack([x, y, 0.*x]), 9., 661)-.5), .04, .7)
                self.put('Sward | Rough tuft', x[long], y[long])
                self.put('Sward | Short tuft', x[~long], y[~long])
                continue
            z, dx, dy = self.top(x, y)
            for a, b, c, d, e, s in zip(x, y, z, dx, dy, rng.uniform(.16, .46, len(x))):
                k = int(rng.integers(3))
                self.scene.prototype(f'Wharram | Clod {k+1}', lambda: molehill(self.scene.own('clod', k), high=.17, rings=4, around=11)).append(
                    [round(float(a), 3), round(float(b), 3), round(float(c)-.01, 4), float(rng.uniform(0., 6.28)), float(s), .6*float(d), .6*float(e)])

    def stubble(self):
        """Rows of cut stalks along the ridges."""
        x, y = self.points(2.6)
        on = (self.at(self.use, x, y) == STUBBLE) & (self.at(self.off, x, y) > 1.6) & (self.at(self.rim, x, y) > 1.2) & (self.strays(x, y, 1.2) < .10)
        x, y = x[on], y[on]
        d = self.at(self.along, x, y)
        self.put('Sward | Stubble', x, y, np.arctan2(d[:, 1], d[:, 0]))

    def beyond(self, wide=75.):
        """Outside the hedge the same turf goes on, and stubble on the strips, for as far as one
        sees single ones from there. The ground itself is that of the village."""
        rng = self.rng
        lo, hi = self.scene.line.min(0)-wide, self.scene.line.max(0)+wide
        x, y = np.meshgrid(np.arange(lo[0], hi[0], 2.7), np.arange(lo[1], hi[1], 2.7), indexing='ij')
        x, y = ((q+rng.uniform(-1., 1., q.shape)).ravel() for q in (x, y))
        far = hem.beside(self.scene.line, x, y)
        on = (far < wide) & (far > 2.4) & ~hem.inside(self.scene.closed, x, y) & (rng.random(len(x)) < np.clip(1.25-far/wide, 0., 1.))
        for a, b, c, d in OTHERS[:1]:
            on &= ~((x < c) & (y > b-95.) & (y < d))
        x, y = x[on], y[on]
        row = self.land.old.at(np.stack([x, y], 1))
        grass, yellow = -1.-row[:, 15], row[:, 8]/np.maximum(row[:, 9], 1e-3)
        up = row[:, 4:7]
        lean = -up[:, :2]/np.maximum(up[:, 2:], .3)
        corn = (yellow > 1.45) & (grass > .1)
        green = (grass > .6) & ~corn
        pick, pale, long = rng.random(len(x)), faded(x, y), noise(np.column_stack([x, y, 0.*x]), 8., 661)
        for name, some, turn in (('Stubble', corn & (pick < .85), .2+rng.normal(0., .03, len(x))), ('Rough', green & (pick < .15+.9*long), None),
                                 ('Short', green & (pick >= .15+.9*long), None), ('Straw', green & (rng.random(len(x)) < .16+.6*pale), .4+rng.normal(0., .5, len(x)))):
            _, count, *_, size = weeds.MATS[name]
            for i in np.flatnonzero(some):
                full = f'Sward | {name} {int(rng.integers(count))+1:02}'
                self.scene.prototype(full, lambda: weeds.make(full)).append([round(float(x[i]), 3), round(float(y[i]), 3), round(float(row[i, 2])-.01, 4),
                    float(rng.uniform(0., 6.28) if turn is None else turn[i]), float(rng.uniform(*size)), *np.clip(lean[i], -1.2, 1.2).round(4).tolist()])

    def patchy(self, x, y, size, share, seed):
        value = noise(np.column_stack([x, y, 0.*x]), size, seed)
        return value > np.quantile(value, 1.-share) if len(value) else np.zeros(0, bool)

    def weeds(self):
        rng = self.rng
        x, y = self.points(1.7)
        use, off, lane = self.at(self.use, x, y), self.at(self.off, x, y), self.at(self.lane, x, y)
        nettle, dock, thistle = rank(x, y)
        colony = dict(Nettle=nettle, Dock=dock, Thistle=thistle)
        left = (off > .7) & ~self.at(self.toft, x, y) & (self.at(self.have, x, y) < 6.)
        for kind, table in WEEDS.items():
            for name, share in table.items():
                much = share*(.45+4.5*colony[name]) if name in colony else share
                on = left & (use == kind) & (rng.random(len(x)) < much) & ((name in ('Waybread', 'Dung', 'Clover', 'Mayweed')) | (lane > 1.2))
                left &= ~on
                self.put(f'Weeds | {name}', x[on], y[on], tilt=1. if name in ('Dung', 'Clover', 'Waybread') else .2)
        # Whoever does not walk there every day leaves the foot of a wall or a hedge to them.
        x, y = self.points(.80)
        off, lane = self.at(self.wall, x, y), self.at(self.lane, x, y)
        on = (off > .30) & (off < 1.5) & (rng.random(len(x)) < smooth((1.6-off)/1.1)) & (lane > .5) & (self.at(self.door, x, y) > 2.6)
        on &= rng.random(len(x)) > 1.6*(self.at(self.worn, x, y)-.35)
        x, y = x[on], y[on]
        left = np.ones(len(x), bool)
        for name, size, share, keep, seed in (('Nettle', 5.5, .30, .62, 1), ('Mugwort', 3.4, .08, .50, 2), ('Dock', 3.0, .13, .42, 3), ('Burdock', 4.5, .05, .20, 4),
                                              ('Mallow', 4.0, .08, .36, 5), ('Fat hen', 4.2, .09, .45, 6)):
            on = left & self.patchy(x, y, size, share, 670+seed) & (rng.random(len(x)) < keep)
            left &= ~on
            self.put(f'Weeds | {name}', x[on], y[on], tilt=.2)
        on = left & (rng.random(len(x)) < .34)
        self.put('Sward | Rough tuft', x[on], y[on])

    def verge(self):
        """Beside the yards and the new lane the grass of the village's own lanes."""
        s, rng, worn = self.scene, self.rng, self.worn
        trodden = worn > .5
        far = ndimage.distance_transform_edt(~trodden)*STEP
        i, j = np.nonzero((far > 0.) & (far < verge.REACH) & (self.use > NONE) & (self.off > .3))
        many = rng.poisson(STEP**2*verge.much(far[i, j])*np.clip(1.-self.have[i, j]/3., 0., 1.)*(.55+.9*smooth((noise(self.p.reshape(*self.size, 3)[i, j], 6., 332)-.3)/.36)))
        i, j = np.repeat(i, many), np.repeat(j, many)
        x, y = self.lower[0]+STEP*(i+rng.uniform(-.5, .5, len(i))), self.lower[1]+STEP*(j+rng.uniform(-.5, .5, len(i)))
        z, dx, dy = self.top(x, y)
        on = np.hypot(dx, dy) < 1.2
        names = verge.pick(self.at(far, x, y), rng.random(len(x)), rng.random(len(x)))
        rows = np.column_stack([x, y, z-.004, rng.uniform(0., 2.*np.pi, len(x)), rng.uniform(*verge.SIZE, len(x)), dx, dy])
        for name in sorted(set(names[on])):
            for row in rows[on & (names == name)]:
                s.lend(name, row)

    def graves(self):
        """The churchyard: low mounds in broken rows, heads to the west, old ones sunk into the turf
        and small ones for children."""
        s, rng = self.scene, self.rng
        v, _ = s.village.part('Churchyard | bowed stakes and split branches')
        hull = v[ConvexHull(v[:, :2]).vertices, :2]
        roof, _ = s.village.part("St Martin's | Slate beds")
        axis = np.linalg.eigh(np.cov(roof[:, :2].T))[1][:, 1]
        axis = axis*np.sign(axis[0])
        side = np.array([-axis[1], axis[0]])
        at = (roof[:, :2]@np.stack([axis, side], 1)).mean(0)
        parts, count = [], 0
        for i in range(-16, 17):
            for j in range(-13, 14):
                a, b = at[0]+2.75*i+rng.normal(0., .24), at[1]+1.42*j+rng.normal(0., .16)
                p = a*axis+b*side
                if rng.random() < .36 or not hem.inside(hull, *p[:, None])[0] or hem.beside(np.concatenate([hull, hull[:1]]), *p[:, None])[0] < 2.:
                    continue
                child = rng.random() < .28
                long, wide = (rng.uniform(.8, 1.15), rng.uniform(.38, .48)) if child else (rng.uniform(1.55, 1.95), rng.uniform(.50, .66))
                turn = rng.normal(0., .07)
                d = axis*np.cos(turn)+side*np.sin(turn)
                e = np.array([-d[1], d[0]])
                ends = np.array([p+d*u+e*w for u in (-.6*long, 0., .6*long) for w in (-.7*wide, .7*wide)])
                if self.at(self.wall, *ends.T).min() < .55 or self.at(self.grass, *ends.T).min() < .75 or np.hypot(*(self.land.trees-p).T).min() < 1.6:
                    continue
                age = rng.random()
                u, w = np.meshgrid(np.linspace(-.5*long-.28, .5*long+.28, 17), np.linspace(-.5*wide-.26, .5*wide+.26, 11), indexing='ij')
                q = (p+u[..., None]*d+w[..., None]*e).reshape(-1, 2)
                row = self.land.old.at(q)
                far = np.maximum(abs(u)-.5*long+.16, abs(w)-.5*wide+.16).ravel()
                f3 = np.column_stack([q, 0.*far])
                high = (.085+.20*(1.-age)**1.6)*(1.-smooth((far+.04)/.36))*(1.+.7*(noise(f3, .5, 665)-.5))
                rim = np.zeros(u.shape, bool)
                rim[[0, -1]] = rim[:, [0, -1]] = True
                z = row[:, 2]+high+np.where(rim.ravel(), -.03, .010)
                row[:, 8:11] *= np.exp(.5*(noise(f3, .4, 666)-.5))[:, None]*np.array([.86, .88, .90])
                if age < .05:                                          # this summer's
                    soil = 1.-smooth((far+.02)/.2)
                    row[:, 8:11] += (np.array([.62, .50, .39])*np.exp(.8*(noise(f3, .15, 667)-.5))[:, None]-row[:, 8:11])*soil[:, None]
                    row[:, 15] += (-1.05-row[:, 15])*soil
                dz = np.gradient(z.reshape(u.shape))
                du, dw = dz[0]/np.gradient(u, axis=0), dz[1]/np.gradient(w, axis=1)
                row[:, 4:7] = unit(np.column_stack([-(du.reshape(-1, 1)*d+dw.reshape(-1, 1)*e), np.ones(len(q))]))
                row[:, 2], row[:, 14] = z, 0.
                m = u.shape[1]
                k = (np.arange(u.shape[0]-1)[:, None]*m+np.arange(m-1)[None]).ravel()
                f = np.concatenate([np.stack([k, k+m, k+m+1], 1), np.stack([k, k+m+1, k+1], 1)])
                parts.append((row.astype('f4'), f+count))
                count += len(row)
        s.soil.append(('Ground | Wharram | graves', np.concatenate([v for v, _ in parts]), np.concatenate([f for _, f in parts])))
        return len(parts)

    def molehills(self):
        """Fresh earth in short chains, as a mole throws it up on its way."""
        rng, made = self.rng, 0
        x, y = self.points(24.)
        on = np.isin(self.at(self.use, x, y), (GREEN, HAY, WET)) & (rng.random(len(x)) < .42)
        for a, b in zip(x[on], y[on]):
            way = rng.uniform(0., 6.28)
            for _ in range(int(rng.integers(3, 12))):
                way += rng.normal(0., .7)
                step = rng.uniform(.6, 2.1)
                a, b = a+step*np.cos(way), b+step*np.sin(way)
                if self.at(self.use, np.array([a]), np.array([b]))[0] not in (GREEN, HAY, WET) or self.at(self.off, np.array([a]), np.array([b]))[0] < 1.5:
                    break
                k = int(rng.integers(3))
                z, dx, dy = (float(q[0]) for q in self.top(np.array([a]), np.array([b])))
                self.scene.prototype(f'Wharram | Molehill {k+1}', lambda: molehill(self.scene.own('molehill', k))).append(
                    [round(a, 3), round(b, 3), round(z-.015, 4), float(rng.uniform(0., 6.28)), float(rng.uniform(.65, 1.2)), .5*dx, .5*dy])
                made += 1
        return made

    def grow(self):
        self.ground()
        self.turf()
        self.weeds()
        self.verge()
        hills = self.molehills()
        self.beyond()
        self.stones()
        print('graves', self.graves())
        area = {NAMES[k]: round(float((self.use == k).sum()*STEP**2/1e4), 2) for k in range(1, TOFT)}
        print('commons, ha', area, 'cover', round(float(self.cover.sum()*STEP**2/1e4), 2), 'molehills', hills)


def molehill(rng, wide=.19, high=.135, rings=7, around=22):
    """A heap of crumbled earth."""
    import kit
    mesh = kit.Mesh()
    t = np.arange(around)*2.*np.pi/around
    r = np.linspace(0., 1.25, rings+1)[1:]
    shift = rng.uniform(0., 90., 3)
    a, b = np.meshgrid(r, t, indexing='ij')
    x, y = wide*a*np.cos(b)*(1.+.10*np.cos(b+1.)), wide*a*np.sin(b)
    z = high*np.exp(-1.7*a**2)-.035*(a > 1.2)
    p = np.stack([x, y, z], -1)
    crumb = noise(p.reshape(-1, 3)+shift, .035, 681).reshape(a.shape)-.5
    p = p+np.stack([.012*crumb*np.cos(b), .012*crumb*np.sin(b), .034*crumb*(a < 1.2)], -1)
    p = np.concatenate([[[0., 0., high+.01]], p.reshape(-1, 3)])
    f = [[0, 1+k, 1+(k+1) % around] for k in range(around)]
    for i in range(rings-1):
        for k in range(around):
            c, d = 1+i*around+k, 1+i*around+(k+1) % around
            f += [[c, c+around, d+around], [c, d+around, d]]
    f = np.array(f)
    n = np.zeros_like(p)
    face = np.cross(p[f[:, 1]]-p[f[:, 0]], p[f[:, 2]]-p[f[:, 0]])
    for k in range(3):
        np.add.at(n, f[:, k], face)
    dark = np.exp(.9*np.r_[0., crumb.ravel()])[:, None]
    mesh.add(p, unit(n), p[:, :2]+shift[:2], np.array([.150, .108, .072])*dark, 'earth', f, .96)
    return mesh
