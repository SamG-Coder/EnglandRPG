"""The ground of le Stable: what lies there already and what feet, wheels and
the dung fork have laid over it. World metres, z up.

The terrain of the finished village stays as it is. This surface lies a few
centimetres on top of it and dips under it all round.
"""
import json

import numpy as np

from aperture_craft import noise, ramp, mix

PITCH = 1./64.
PERIOD = 6.144
LANE = 'Ground | West Row, lane and holding'

# U runs south along the ridge and V east, away from the lane. The wall
# between cottage and stable stands at U = 0.
CENTRE = np.array([6.677, -68.594])
SOUTH = np.array([-.1275, -.9918])/np.hypot(.1275, .9918)
EAST = np.array([-SOUTH[1], SOUTH[0]])
ANGLE = float(np.arctan2(SOUTH[1], SOUTH[0]))
COTTAGE, STABLE = -5.6, 7.4
HALF = 2.5
# Floor levels of the two ends, and the fall of the stable floor.
UPPER, LOWER, FALL = -6.55, -6.98, .042
# How far the stones of the floor stand out of the earth between them.
STONES = .009
# What hangs on the pegs, over the lower floor.
HUNG = 1.67
DOOR = (.62, 1.97)
STALLS = (2.40, 3.96, 5.52, 7.10)
DRAIN = -.62
GATE = np.array([[8.11, -77.09], [7.99, -79.49]])
# The cart beside the yard: the ground under its axle, the way its shafts
# point and how high the floor of its shelter lies.
AXLE = np.array([-.25, -81.05])
AHEAD = np.array([-.995, .0995])/np.hypot(.995, .0995)
TRACK = 1.50
SHED = -8.47


def xy(u, v):
    u, v = np.asarray(u, float), np.asarray(v, float)
    return CENTRE[0]+u*SOUTH[0]+v*EAST[0], CENTRE[1]+u*SOUTH[1]+v*EAST[1]


def uv(x, y):
    x, y = np.asarray(x, float)-CENTRE[0], np.asarray(y, float)-CENTRE[1]
    return x*SOUTH[0]+y*SOUTH[1], x*EAST[0]+y*EAST[1]


def berth(x, y):
    """Metres before the axle of the cart and to its left."""
    x, y = np.asarray(x, float)-AXLE[0], np.asarray(y, float)-AXLE[1]
    return x*AHEAD[0]+y*AHEAD[1], y*AHEAD[0]-x*AHEAD[1]


def beside(ahead, left):
    """The point that lies so before the axle and to its left."""
    ahead, left = np.asarray(ahead, float), np.asarray(left, float)
    return np.stack((AXLE[0]+ahead*AHEAD[0]-left*AHEAD[1], AXLE[1]+ahead*AHEAD[1]+left*AHEAD[0]), axis=-1)


def fall(u):
    """How far the floor of the stable has dropped. At the door it is level."""
    return FALL*np.maximum(np.asarray(u, float)-2., 0.)


def world(u, v, z):
    x, y = xy(u, v)
    return np.array([x, y, z], float)


# Trodden ground from the lane to the gate of the close and under the cart.
# Its edge runs well inside the building, so that it reaches the walls at its
# full height.
OUTLINE = np.array([
    [-1.35, -63.1], [1.1, -62.7], *np.transpose(xy([-5.35, 5.9, 5.9, 8.2], [-1.3, -1.3, 2.1, 2.7])),
    [9.0, -77.2], [9.0, -79.6], [7.7, -80.1], [5.6, -79.3], [3.9, -78.8], [2.4, -78.9],
    [2.35, -80.1], [2.3, -81.9], [1.5, -83.2], [-.2, -83.4], [-2., -83.2], [-3.2, -82.9],
    [-3.95, -82.3], [-3.9, -80.4], [-3.5, -78.9], [-2.95, -76.], [-2.35, -73.9],
    [-2.5, -72.1], [-1.75, -70.2], [-.95, -69.1], [-.65, -66.6], [-.5, -65.2], [-1.3, -64.1]])
# The village grows nothing here. The house stands within it as a whole.
BARE = np.array([
    [-1.1, -62.9], [1.1, -62.3], [3.3, -62.1], [10.4, -63.], [8.8, -76.7], [9.2, -79.4],
    [7.7, -80.], [5.6, -79.1], [3.9, -78.6], [2.4, -78.7], [2.1, -80.], [2., -81.8],
    [1.3, -82.9], [-.2, -83.1], [-2., -82.9], [-3.1, -82.6], [-3.6, -82.], [-3.5, -80.4],
    [-3.2, -78.7], [-2.7, -76.], [-2.1, -73.9], [-2.2, -72.1], [-1.5, -70.2],
    [-.8, -69.1], [-.5, -66.6], [-.35, -65.2], [-1., -64.]])


def depth_within(polygon, x, y):
    """Metres from the outline, positive inside."""
    x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
    best = np.full(x.shape, np.inf)
    inside = np.zeros(x.shape, bool)
    for (ax, ay), (bx, by) in zip(polygon, np.roll(polygon, -1, axis=0)):
        t = np.clip(((x-ax)*(bx-ax)+(y-ay)*(by-ay))/((bx-ax)**2+(by-ay)**2), 0., 1.)
        best = np.minimum(best, np.hypot(x-ax-t*(bx-ax), y-ay-t*(by-ay)))
        if ay != by:
            inside ^= ((ay > y) != (by > y)) & (x < ax+(y-ay)/(by-ay)*(bx-ax))
    return np.where(inside, best, -best)


def along(path, x, y):
    """Distance from a line of points."""
    best = np.full(np.broadcast(x, y).shape, np.inf)
    for (ax, ay), (bx, by) in zip(path[:-1], path[1:]):
        t = np.clip(((x-ax)*(bx-ax)+(y-ay)*(by-ay))/((bx-ax)**2+(by-ay)**2), 0., 1.)
        best = np.minimum(best, np.hypot(x-ax-t*(bx-ax), y-ay-t*(by-ay)))
    return best


def beside_way(path, x, y, far=1.4):
    """The same for a whole lattice. It does not look further than `far`."""
    d = np.full((y.size, x.size), far)
    for a, b in zip(path[:-1], path[1:]):
        lo, hi = np.minimum(a, b)-far, np.maximum(a, b)+far
        i0, i1 = np.searchsorted(x[0], (lo[0], hi[0]))
        j0, j1 = np.searchsorted(y[:, 0], (lo[1], hi[1]))
        box = np.s_[j0:j1, i0:i1]
        d[box] = np.minimum(d[box], along(np.stack((a, b)), x[:, i0:i1], y[j0:j1]))
    return d


def curve(points):
    """Round off the corners of a way."""
    points = np.array(points, float)
    for _ in range(4):
        a, b = points[:-1], points[1:]
        points = np.vstack((points[:1], np.stack((.75*a+.25*b, .25*a+.75*b), axis=1).reshape(-1, 2), points[-1:]))
    return points


def wheels(points):
    """What the two wheels of a cart leave behind on its way."""
    way = curve(points)
    d = np.gradient(way, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]
    side = .5*TRACK*np.stack((-d[:, 1], d[:, 0]), axis=1)
    return [way+side, way-side]


# Where they walk: man and horse from the lane to the stable, on to the rail,
# the trough and the close, to the door of the cottage and to the cart.
WAYS = [curve(p) for p in (
    [[-2.6, -71.6], [-.2, -71.7], [2.4, -70.2], [4., -69.6]],
    [[2.9, -70.0], [1.2, -72.2], [.1, -74.6], [0., -76.], [0., -77.]],
    [[0., -73.8], [-1.1, -75.2]],
    [[0., -76.4], [2.6, -77.5], [5.6, -78.], [8.6, -78.35]],
    [[-1.4, -63.8], [1.6, -64.], [4.3, -64.5]],
    [[3.2, -64.9], [3.3, -67.2], [3.1, -69.5]],
    [beside(3.9, 0.), beside(1.2, .05)])]
DOORSTEP = WAYS[4]
# A cart comes in for the dung. The other one goes to its shelter.
RUTS = wheels([[-3.6, -69.6], [-2.6, -71.2], [-.9, -72.3], [.9, -73.3], [2.3, -74.7], [3.2, -76.2]])
RUTS += wheels([beside(4.4, .1), beside(2., 0.), beside(-.15, 0.)])
# Shallow pools: the middle, half the length and the width, the turn and how
# deep they are.
POOLS = ((-.62, -76.36, .74, .27, -.10, .034), (-.55, -75.42, .42, .17, -.18, .026))


def pool(k, x, y):
    """Distance from the middle of a pool, 1 at the edge of its water."""
    cx, cy, a, b, turn, _ = POOLS[k]
    c, s = np.cos(turn), np.sin(turn)
    p, q = ((x-cx)*c+(y-cy)*s)/a, ((y-cy)*c-(x-cx)*s)/b
    return np.hypot(p, q)*(1.+.20*noise(1.7*p+3.*k, 1.9*q, 60)+.09*noise(5.*p, 4.*q+k, 61))


def upon(z, top, soft):
    """Lay another surface over one. They run into each other."""
    gap = np.clip(.5+.5*(top-z)/soft, 0., 1.)
    return z+(top-z)*gap+soft*gap*(1.-gap)*.5, gap


class Land:
    """The old terrain with the new layer upon it."""

    def __init__(self, village):
        site = village['site']
        self.lower = np.array(site['lower'])
        self.pitch = site['pitch']
        w, h = site['shape']
        self.old = np.array(site['height_mm'], float).reshape(h, w)*.001
        # Work on the piece around the yard.
        x0, y0 = -4.5, -84.
        self.origin = np.array([x0, y0])
        self.nx, self.ny = round(14.5/PITCH)+1, round(23./PITCH)+1
        self.x = x0+PITCH*np.arange(self.nx)[None, :]
        self.y = y0+PITCH*np.arange(self.ny)[:, None]
        self.build()

    def terrain(self, x, y):
        """Read the old ground across the same diagonal as its triangles."""
        s = (np.asarray(x, float)-self.lower[0])/self.pitch
        t = (np.asarray(y, float)-self.lower[1])/self.pitch
        i, j = np.floor(s).astype(int), np.floor(t).astype(int)
        s, t = s-i, t-j
        a, b = self.old[j, i], self.old[j, i+1]
        c, d = self.old[j+1, i+1], self.old[j+1, i]
        return np.where(s >= t, a*(1.-s)+b*(s-t)+c*t, a*(1.-t)+d*(t-s)+c*s)

    def height(self, x, y):
        """The ground one stands on, with the layer where there is one."""
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        z = self.terrain(x, y)
        s, t = (x-self.origin[0])/PITCH, (y-self.origin[1])/PITCH
        ok = (s >= 0.) & (t >= 0.) & (s < self.nx-1) & (t < self.ny-1)
        i, j = np.where(ok, s, 0.).astype(int), np.where(ok, t, 0.).astype(int)
        s, t = s-i, t-j
        a, b = self.z[j, i], self.z[j, i+1]
        d, c = self.z[j+1, i], self.z[j+1, i+1]
        top = np.where(s >= t, a*(1.-s)+b*(s-t)+c*t, a*(1.-t)+d*(t-s)+c*s)
        result = np.where(ok, np.maximum(z, top), z)
        return result if result.ndim else float(result)

    def floor(self, u, v):
        """The stable floor falls to the south and is hollowed for the drain.
        A boot and a hoof have to find a hold in it."""
        u, v = np.asarray(u, float), np.asarray(v, float)
        z = LOWER+.010-fall(u)
        z = z+.030*ramp(v, DRAIN, 2.2)*ramp(u, 2.3, 2.6)
        channel = ramp(abs(v-DRAIN), .30, .0)*ramp(u, 2.1, 3.3)
        return z-.034*channel

    def build(self):
        x, y = self.x, self.y
        old = self.terrain(x, y)
        inside = depth_within(OUTLINE, x, y)
        u, v = uv(x, y)
        ahead, left = berth(x, y)
        room = (u > .14) & (u < 7.26) & (abs(v) < 2.36)
        self.edge = ramp(inside+.09*noise(x*1.9, y*1.9, 5)+.05*noise(x*5.1, y*5.1, 6), .02, .85)
        self.edge[u > 0.] = np.where((abs(v) < 2.55) & (u < 7.45) & (inside > 0.), 1., self.edge)[u > 0.]
        lumps = noise(x*.9, y*.9, 7)+.45*noise(x*2.7, y*2.7, 8)
        z = old+.062+.016*lumps
        # Rammed chalk carries the horses up over the threshold.
        away = np.maximum(0., -v-2.5)
        side = np.maximum(0., abs(u-1.3)-.8)
        slope = LOWER+.022-.135*away-.19*side+.008*lumps
        z, sill = upon(z, np.where(v < -2.3, slope, -99.), .11)
        # It also levels the place of the cart, down to the lane.
        ragged = .13*noise(x*1.6, y*1.6, 28)+.06*noise(x*4.7, y*4.7, 29)
        slope = SHED-.17*np.maximum(ahead-.3, 0.)-.012*left+.010*lumps
        slope -= .42*np.maximum(abs(left)+ragged-1.55, 0.)+.4*np.maximum(-ahead+ragged-1.75, 0.)
        z, self.shed = upon(z, slope, .09)
        self.shed *= ramp(abs(left), 1.75, 1.35)*ramp(abs(ahead-.2), 2.3, 1.7)
        z += .006*noise(x*8.3, y*8.3, 9)+.0035*noise(x*17., y*17., 10)
        self.trodden, self.worn = np.zeros_like(old), np.zeros_like(old)
        wander = .09*noise(x*1.3, y*1.3, 26)+.05*noise(x*3.9, y*3.9, 27)
        for path in WAYS:
            d = beside_way(path, x, y)
            self.trodden = np.maximum(self.trodden, ramp(d, 1.25, .15))
            self.worn = np.maximum(self.worn, ramp(d+wander, .46, .20))
        z -= (.012*self.trodden+.017*self.worn)*(1.-ramp(sill, .2, .9))
        self.rut = np.zeros_like(old)
        for k, path in enumerate(RUTS):
            wide = .078+.022*noise(x*1.7, y*1.7, 20+k)
            d = beside_way(path, x, y)
            cut = ramp(d, wide*1.8, wide*.35)
            lip = np.exp(-((d-wide*2.2)/.060)**2)
            fade = np.clip(.55+.75*noise(x*.9, y*.9, 23+k), .06, 1.)
            z += (-.034*cut+.010*lip)*fade
            self.rut = np.maximum(self.rut, cut*fade)
        # The ground stays wet before the trough and where the drain runs out.
        self.wet = np.maximum(.75*ramp(np.hypot(x+1.1, (y+75.8)*.7), 1.45, .25),
                              ramp(np.hypot(x-5.3, y+76.45), .95, .15))
        self.wet = np.maximum(self.wet, .6*ramp(np.hypot((x+1.7)*.8, y+77.4), 1.2, .3))
        z -= .014*self.wet
        # A pool lies level in a hollow, however the yard falls.
        firm, calm, levels = np.ones_like(old), np.zeros_like(old), []
        for k, (cx, cy, _, _, _, deep) in enumerate(POOLS):
            r = pool(k, x, y)
            level = float(self.terrain(cx, cy))+.052
            z += (level+deep*(np.minimum(r, 1.25)**2-1.)-z)*ramp(r, 1.80, 1.35)
            self.wet = np.maximum(self.wet, .8*ramp(r, 2.1, 1.2))
            # So soft a mud runs together again behind the hoof.
            firm -= .7*ramp(r, 1.9, 1.4)
            calm = np.maximum(calm, ramp(r, 1.05, .70))
            levels.append(level)
        # Where they stand all day no print is left whole.
        self.stand = np.maximum(ramp(np.hypot((x-.2)/1.9, (y+76.8)/1.1)+.3*ragged, 1.15, .45),
                                ramp(np.hypot((x+.75)/.9, (y+75.5)/1.3)+.3*ragged, 1.15, .45))
        churned = 1.-2.*abs(noise(x*5.1, y*5.1, 62))-.5*abs(noise(x*11., y*11., 63))
        z += .026*self.stand*(churned-.35)*(1.-.6*self.worn)*(1.-.9*calm)
        z = self.hooves(x, y, z, room, firm)
        # The old ground is hard. It too is trodden rough.
        z = np.maximum(z, old+.012+.006*noise(x*6.1, y*6.1, 64)+.004*noise(x*15., y*15., 65))
        z = old-.03+self.edge*(z-old+.03)
        self.z = np.where(room, self.floor(u, v)+.004*lumps+.004*noise(x*21., y*21., 31), z)
        self.room = room
        self.pools = [self.brim(k, level) for k, level in enumerate(levels)]
        for k, (level, _) in enumerate(self.pools):
            self.wet = np.maximum(self.wet, ramp(self.z-level, .055, .012)*ramp(pool(k, x, y), 2.1, 1.6))

    def brim(self, k, level):
        """How high a pool can stand before it runs off, and what it covers."""
        r = pool(k, self.x, self.y)
        rows, columns = np.nonzero(r < 1.6)
        box = np.s_[rows.min()-1:rows.max()+2, columns.min()-1:columns.max()+2]
        z, r = self.z[box], r[box]
        while True:
            under, old = r <= r.min(), None
            while old is None or (under != old).any():
                old = under.copy()
                for side in (np.s_[1:], np.s_[:-1]):
                    back = np.s_[:-1] if side == np.s_[1:] else np.s_[1:]
                    under[side] |= old[back]
                    under[:, side] |= old[:, back]
                under &= z < level
            if not (under & (r > 1.45)).any():
                break
            level -= .001
        whole = np.zeros(self.z.shape, bool)
        whole[box] = under
        return level, whole

    def hooves(self, x, y, z, room, firm):
        """Prints of shod horses, close together where they stand and turn."""
        rng = np.random.default_rng(1368)
        self.prints, deep, rims = np.zeros_like(z), np.zeros_like(z), np.zeros_like(z)
        spots = []
        for path, count in zip(WAYS, (150, 190, 110, 150, 0, 30, 55)):
            leg = np.linalg.norm(np.diff(path, axis=0), axis=1)
            at = np.r_[0., np.cumsum(leg)]
            for s in rng.uniform(0., at[-1], count):
                k = min(np.searchsorted(at, s, 'right')-1, len(leg)-1)
                d = (path[k+1]-path[k])/leg[k]
                p = path[k]+d*(s-at[k])+rng.normal(0., .36)*np.array([-d[1], d[0]])
                spots.append((*p, np.arctan2(d[1], d[0])+rng.normal(0., .35)+np.pi*(rng.random() < .4)))
        # Before the trough and behind the rail they stamp on one place.
        for centre, spread, count in (((-.75, -75.5), (.55, .85), 230), ((.3, -76.7), (1.25, .75), 290),
                                      ((2.7, -69.9), (.8, .8), 110), ((3.6, -76.9), (.9, .5), 70)):
            for _ in range(count):
                spots.append((*rng.normal(centre, spread), rng.uniform(-np.pi, np.pi)))
        reach = round(.17/PITCH)
        for px, py, turn in spots:
            i = int(round((px-self.origin[0])/PITCH))
            j = int(round((py-self.origin[1])/PITCH))
            if not (reach < i < self.nx-reach-1 and reach < j < self.ny-reach-1) or room[j, i]:
                continue
            box = np.s_[j-reach:j+reach+1, i-reach:i+reach+1]
            dx, dy = x[0, box[1]][None]-px, y[box[0], 0][:, None]-py
            c, s = np.cos(turn), np.sin(turn)
            a, b = (dx*c+dy*s)/.067, (dy*c-dx*s)/.060
            # Some slip as they put the foot down. None is quite round.
            if rng.random() < .3:
                a = a/rng.uniform(1.1, 1.7)
            round_ = np.arctan2(b, a)
            one, two, three = rng.uniform(-np.pi, np.pi, 3)
            r = np.hypot(np.where(a < 0., a*1.22, a), b)/rng.uniform(.86, 1.08)
            r = r*(1.+.09*np.cos(2.*round_+one)+.07*np.cos(3.*round_+two))
            soft = .40+.62*self.wet[j, i]+.18*self.edge[j, i]-.20*self.worn[j, i]
            soft *= rng.uniform(.3, 1.2)*firm[j, i]
            press = ramp(r, 1.30, .64)
            # The toe goes in deepest, the shoe a little more than the sole.
            shoe = ramp(abs(r-.80), .22, .08)*ramp(a, -.75, -.35)
            depth = soft*(.020*(1.+.42*np.clip(a, -1., 1.))+.006*shoe)
            # The mud is squeezed out to one side, and the next hoof treads
            # upon what the last one left.
            rim = np.exp(-((r-1.30)/.20)**2)*np.clip(.3+.8*np.cos(round_-three), 0., 1.)
            deep[box] += (depth-deep[box])*press
            rims[box] = np.maximum(rims[box]*(1.-press), .013*soft*rim)
            self.prints[box] = np.maximum(self.prints[box], press*min(soft, 1.))
        return z-deep+rims

    def field(self):
        """What boots and hooves stand on, at the points of the village's own
        field. A stiff sole bridges prints and the joints between stones, so
        this is smoother than what is seen."""
        step, reach = round(self.pitch/PITCH), round(.25/PITCH)
        w = np.exp(-.5*(PITCH*np.arange(-reach, reach+1)/.07)**2)
        u, v = uv(self.x, self.y)
        sill = (u > DOOR[0]) & (u < DOOR[1]) & (abs(v+2.42) < .15)
        smooth = self.z+STONES*(self.room | sill)
        for axis in (0, 1):
            wide = np.pad(smooth, [(reach, reach) if k == axis else (0, 0) for k in (0, 1)], 'edge')
            rows = np.lib.stride_tricks.sliding_window_view(wide, 2*reach+1, axis=axis)
            smooth = rows@(w/w.sum())
        i0 = (-self.origin+self.lower)/self.pitch
        assert np.allclose(i0, np.round(i0))
        z = np.maximum(smooth[::step, ::step], self.terrain(self.x[:, ::step], self.y[::step]))
        return dict(lower=self.origin.tolist(), shape=[z.shape[1], z.shape[0]],
                    height_mm=np.rint(1000.*z).astype(int).ravel().tolist())


def village_paint(path, data, x, y):
    """Colour, gloss, roughness and share of turf of the old ground, at the
    points of a lattice. Its own points lie between a metre and 125 mm apart."""
    first = 0
    for part in data['parts']:
        if part['name'] == LANE:
            break
        first += part['triangles']
    n, count = data['vertices'], part['triangles']
    mesh = path.with_suffix('.bin')
    ids = np.memmap(mesh, '<u4', 'r', offset=n*64+first*12, shape=(count*3,))
    lo, hi = int(ids.min()), int(ids.max())+1
    v = np.memmap(mesh, '<f4', 'r', offset=lo*64, shape=(hi-lo, 16))
    x0, y0 = np.floor([x.min()-1., y.min()-1.])
    x1, y1 = np.ceil([x.max()+1., y.max()+1.])
    near = (v[:, 0] >= x0) & (v[:, 0] <= x1) & (v[:, 1] >= y0) & (v[:, 1] <= y1)
    v = np.array(v[near])
    grid = np.full((round((y1-y0)*8)+1, round((x1-x0)*8)+1, 6), np.nan)
    i, j = np.rint((v[:, 0]-x0)*8).astype(int), np.rint((v[:, 1]-y0)*8).astype(int)
    grid[j, i] = np.column_stack((v[:, 8:11], v[:, 7], v[:, 3], -1.-v[:, 15]))
    for step in (4, 2, 1):
        # Halve the spacing. Points that the village has itself stay.
        for dj, di in ((0, 1), (1, 0), (1, 1)):
            node = grid[dj*step::2*step, di*step::2*step]
            around = [grid[a*2*step::2*step, b*2*step::2*step][:node.shape[0], :node.shape[1]]
                      for a in range(dj+1) for b in range(di+1)]
            mean = np.mean(around, axis=0)
            np.copyto(node, mean, where=np.isnan(node))
    s, t = (x-x0)*8., (y-y0)*8.
    i, j = np.floor(s).astype(int), np.floor(t).astype(int)
    s, t = (s-i)[..., None], (t-j)[..., None]
    paint = ((grid[j, i]*(1.-s)+grid[j, i+1]*s)*(1.-t)+(grid[j+1, i]*(1.-s)+grid[j+1, i+1]*s)*t)
    if not np.isfinite(paint).all():
        raise ValueError('a hole in the ground of the village')
    return paint


def cells(z, needed, flaw=.003):
    """Triangles over the needed cells of a lattice, and the points that they
    use. Four cells become one, and four of those again, where the ground
    hardly differs from it. The smallest are parted along the diagonal that
    follows the edge of a print."""
    ny, nx = z.shape
    node = np.arange(ny*nx).reshape(ny, nx)
    whole, large = [needed], needed
    for size in (2, 4):
        corner = [z[j:ny-size+j+1:size, i:nx-size+i+1:size] for j, i in ((0, 0), (0, size), (size, size), (size, 0))]
        worst = np.zeros(corner[0].shape)
        for j in range(size+1):
            for i in range(size+1):
                s, t = i/size, j/size
                a, b, c, d = corner
                flat = a*(1.-s)+b*(s-t)+c*t if s >= t else a*(1.-t)+d*(t-s)+c*s
                worst = np.maximum(worst, abs(z[j:ny-size+j+1:size, i:nx-size+i+1:size]-flat))
        four = large[::2, ::2] & large[::2, 1::2] & large[1::2, ::2] & large[1::2, 1::2]
        large = four & (worst < flaw)
        if size == 4:
            # A cell borders on its own kind and on the next smaller one.
            small = np.pad(needed & ~grown(whole[1], 2), 1)
            beside = small[:-2, 1:-1] | small[2:, 1:-1] | small[1:-1, :-2] | small[1:-1, 2:]
            large &= ~beside.reshape(ny//4, 4, nx//4, 4).any(axis=(1, 3))
        whole.append(large)
    faces, seen = [], np.zeros((ny, nx), bool)
    for k, (kind, larger) in enumerate(zip(whole, whole[1:]+[None])):
        size = 2**k
        j, i = np.nonzero(kind if larger is None else kind & ~grown(larger, 2))
        corner = [node[size*(j+dj), size*(i+di)] for dj, di in ((0, 0), (0, 1), (1, 1), (1, 0))]
        half = size//2
        # It takes in the points of finer neighbours on its four sides.
        middle = [node[size*j+dj, size*i+di] for dj, di in ((0, half), (half, size), (size, half), (half, 0))]
        split = [seen.ravel()[m] & (k > 0) for m in middle]
        if not k:
            steep = [abs(z.ravel()[corner[q]]-z.ravel()[corner[q+2]]) for q in (0, 1)]
            turned = steep[1] < steep[0]
            corner = [np.where(turned, corner[(q+1) % 4], corner[q]) for q in range(4)]
        for sort in range(16):
            sides = [q for q in range(4) if sort >> q & 1]
            rows = np.logical_and.reduce([split[q] == (q in sides) for q in range(4)])
            ring = [p for q in range(4) for p in ((corner[q], middle[q]) if q in sides else (corner[q],))]
            start = sides[0]+1 if sides else 0
            ring = [p[rows] for p in ring[start:]+ring[:start]]
            faces += [np.stack((ring[0], p, q), axis=1) for p, q in zip(ring[1:-1], ring[2:])]
        for p in corner:
            seen.ravel()[p] = True
    faces = np.concatenate(faces)
    used = np.zeros(ny*nx, bool)
    used[faces] = True
    return faces, used.reshape(ny, nx)


def grown(cells, size):
    return np.repeat(np.repeat(cells, size, axis=0), size, axis=1)


def mesh(land, path, data):
    """Corners in the layout of the native export, and their triangles."""
    keep = land.z > land.terrain(land.x, land.y)-.028
    # Nobody sees the ground within the closed cottage.
    u, v = uv(land.x, land.y)
    keep &= ~((u > COTTAGE+.3) & (u < -.2) & (abs(v) < HALF-.3))
    # A cell is needed if one of its corners shows.
    faces, used = cells(land.z, keep[:-1, :-1] | keep[1:, :-1] | keep[:-1, 1:] | keep[1:, 1:])
    faces = (np.cumsum(used.ravel())-1)[faces]
    x, y = (np.broadcast_to(q, used.shape) for q in (land.x, land.y))
    dy, dx = np.gradient(land.z, PITCH)
    # The engine takes corners that lie just on its lattice for the ground
    # under the boots. These lie beside it, for that ground is `Land.field`.
    px, py, z = x[used]+.0005, y[used], land.z[used]
    normal = np.stack((-dx[used], -dy[used], np.ones(len(z))), axis=1)
    normal /= np.linalg.norm(normal, axis=1)[:, None]

    old = village_paint(path, data, px, py)
    edge, wet, room = land.edge[used], land.wet[used], land.room[used]
    trodden, prints, rut = land.trodden[used], land.prints[used], land.rut[used]
    worn, shed = land.worn[used], land.shed[used]
    broad = noise(px*.7, py*.7, 40)
    patch = noise(px*2.3, py*2.3, 41)
    fine = noise(px*9., py*9., 42)
    speck = noise(px*31., py*31., 43)
    u, v = uv(px, py)
    # Pale chalk comes through where most feet pass. Between lies brown earth
    # with old dung in it, most of it where the horses stand.
    chalk = np.clip(.26+.38*trodden+.50*worn+.30*patch+.2*broad-.55*wet, 0., 1.)
    soil = mix([.352, .252, .170], [.665, .548, .425], chalk)
    dung = ramp(np.hypot((u-5.1)/2.1, (v+3.3)/1.5)+.2*patch, 1.25, .55)
    old_dung = ramp(noise(px*1.9, py*1.9, 44)+.4*noise(px*6., py*6., 45)+.75*land.stand[used]-.6*worn, .25, .75)
    soil = mix(soil, [.205, .139, .086], np.maximum(.82*dung, .55*old_dung))
    soil = mix(soil, [.168, .119, .078], .88*wet)
    soil = mix(soil, [.222, .158, .104], np.clip(.55*prints+.3*rut, 0., .75)*(1.-.8*wet))
    # It is dry under the roof of the cart, and dusty with chaff.
    soil = mix(soil, mix([.50, .395, .285], [.62, .50, .335], ramp(speck+.5*patch, .1, .6)), .75*shed)
    stalls = ramp(u, 2.2, 2.7)*ramp(v, -.75, -.3)
    floor = mix([.43, .345, .262], [.221, .158, .104], np.clip(.35+.55*stalls+.4*patch, 0., 1.))
    soil = np.where(room[:, None], floor, soil)*(1.+.10*fine+.07*patch+.05*speck)[:, None]
    # Grass comes back at the edge and along the foot of the walls.
    wall = ramp(abs(abs(v)-2.6), .3, .05)*(u > -5.6)*(u < 7.4)*(1.-trodden)
    turf = np.clip((1.-ramp(edge, .55, .97))*.8+.3*wall+.45*patch-.32-.6*trodden-.6*shed, 0., .85)*(~room)
    blend = ramp(edge, .42, .9)*(~room)+room
    turf = old[:, 5]*(1.-blend)+turf*blend
    green = mix(soil, [.267, .291, .106], turf)
    rgb = old[:, :3]+(green-old[:, :3])*blend[:, None]
    gloss = old[:, 3]+(.015+.017*wet-old[:, 3])*blend
    rough = np.clip(.9+.05*patch-.25*wet*(1.-turf)-.05*worn, .26, 1.)
    rough = old[:, 4]+(rough-old[:, 4])*blend

    out = np.zeros((len(z), 16), '<f4')
    out[:, 0], out[:, 1], out[:, 2] = px, py, z
    out[:, 3] = np.clip(rough, 0., 1.)
    out[:, 4:7] = normal
    out[:, 7] = np.clip(gloss, 0., 1.)
    out[:, 8:11] = np.clip(rgb, .02, 1.95)
    out[:, 12], out[:, 13] = chart(px, py)
    out[:, 15] = -1.-np.clip(turf, 0., 1.)
    return out, faces.astype('<u4')


def chart(x, y):
    """The lay of the ground maps in the village, from holding_ground_detail."""
    sin, cos = np.sin, np.cos
    return ((.8*x+.6*y+.061*sin(.87*x+.42*y)+.074*sin(.36*y)
             +.316*sin(.202*x-.134*y)+.029*cos(.945*x+1.77*y))/PERIOD,
            (.8*y-.6*x+.054*sin(.99*y-.35*x)+.082*cos(.43*x)
             +.293*cos(.167*x+.221*y)+.023*sin(2.04*x-.51*y))/PERIOD)


def water(land):
    """The sheets of water in the pools, and the mud that hooves keep afloat
    in it: a second sheet, so close under the first that no ground shows
    through. Both go on into the ground a little."""
    clear, silt, triangles, first = [], [], [], 0
    for level, near in land.pools:
        need = near[:-1, :-1] | near[1:, :-1] | near[:-1, 1:] | near[1:, 1:]
        need[1:] |= need[:-1].copy()
        need[:-1] |= need[1:].copy()
        need[:, 1:] |= need[:, :-1].copy()
        need[:, :-1] |= need[:, 1:].copy()
        faces, used = cells(land.z, need, np.inf)
        x, y = (np.broadcast_to(q, used.shape)[used] for q in (land.x, land.y))
        v = np.zeros((len(x), 16), '<f4')
        v[:, 0], v[:, 1], v[:, 2], v[:, 6] = x, y, level, 1.
        # The depth as the engine reads it from the pond. Water that is less
        # deep hardly shines there, and in deeper water the waves are higher.
        v[:, 7] = (.30-.085*ramp(level-land.z[used], .0, .003))/.40
        v[:, 8:11] = [6., 8., 12.]
        v[:, 12], v[:, 13], v[:, 15] = x/2.14, y/2.14, 1.333
        clear.append(v)
        mud = v.copy()
        mud[:, 2], mud[:, 3], mud[:, 7], mud[:, 12:14], mud[:, 15] = level-.0035, .9, 0., 0., 0.
        cloud = noise(2.3*x, 2.9*y, 66)+.5*noise(7.*x, 8.*y, 67)
        mud[:, 8:11] = np.array([.116, .087, .056])*(1.+.13*cloud)[:, None]
        silt.append(mud)
        triangles.append((np.cumsum(used.ravel())-1)[faces]+first)
        first += len(v)
    triangles = np.concatenate(triangles).astype('<u4')
    return (np.concatenate(clear), triangles), (np.concatenate(silt), triangles)


def read(path):
    return json.loads(path.read_text(encoding='utf8'))
