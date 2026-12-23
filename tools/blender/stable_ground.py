"""The ground of le Stable: what lies there already and what feet, wheels and
the dung fork have laid over it. World metres, z up.

The terrain of the finished village stays as it is. This surface lies a few
centimetres on top of it and dips under it all round.
"""
import json

import numpy as np

from aperture_craft import noise, ramp, mix

PITCH = 1./32.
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


def xy(u, v):
    u, v = np.asarray(u, float), np.asarray(v, float)
    return CENTRE[0]+u*SOUTH[0]+v*EAST[0], CENTRE[1]+u*SOUTH[1]+v*EAST[1]


def uv(x, y):
    x, y = np.asarray(x, float)-CENTRE[0], np.asarray(y, float)-CENTRE[1]
    return x*SOUTH[0]+y*SOUTH[1], x*EAST[0]+y*EAST[1]


def fall(u):
    """How far the floor of the stable has dropped. At the door it is level."""
    return FALL*np.maximum(np.asarray(u, float)-2., 0.)


def world(u, v, z):
    x, y = xy(u, v)
    return np.array([x, y, z], float)


# Trodden ground from the lane to the gate of the close. Its edge runs well
# inside the building, so that it reaches the walls at its full height.
OUTLINE = np.array([
    [-1.35, -63.1], [1.1, -62.7], *np.transpose(xy([-5.35, 5.9, 5.9, 8.2], [-1.3, -1.3, 2.1, 2.7])),
    [9.0, -77.2], [9.0, -79.6], [7.7, -80.1], [5.6, -79.3], [3.9, -78.8], [2.4, -78.9],
    [1.2, -79.5], [-.4, -79.9], [-2.3, -79.7], [-3.5, -78.9], [-2.95, -76.], [-2.35, -73.9],
    [-2.5, -72.1], [-1.75, -70.2], [-.95, -69.1], [-.65, -66.6], [-.5, -65.2], [-1.3, -64.1]])
# The village grows nothing here. The house stands within it as a whole.
BARE = np.array([
    [-1.1, -62.9], [1.1, -62.3], [3.3, -62.1], [10.4, -63.], [8.8, -76.7], [9.2, -79.4],
    [7.7, -80.], [5.6, -79.1], [3.9, -78.6], [2.4, -78.7], [1.2, -79.3], [-.4, -79.7],
    [-2.3, -79.5], [-3.2, -78.7], [-2.7, -76.], [-2.1, -73.9], [-2.2, -72.1], [-1.5, -70.2],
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


# Where they walk: man and horse from the lane to the stable, on to the rail,
# the trough and the close, and to the door of the cottage.
WAYS = [np.array(p) for p in (
    [[-2.6, -71.6], [-.2, -71.7], [2.4, -70.2], [4., -69.6]],
    [[2.4, -70.2], [.7, -72.6], [0., -76.], [0., -77.]],
    [[0., -73.8], [-1.1, -75.2]],
    [[0., -76.4], [2.6, -77.5], [5.6, -78.], [8.6, -78.35]],
    [[-1.4, -63.8], [1.6, -64.], [4.3, -64.5]],
    [[3.2, -64.9], [3.3, -67.2], [3.1, -69.5]])]
RUTS = [np.array(p) for p in (
    [[-3.1, -70.9], [-1.4, -71.5], [-.3, -73.2], [-.2, -75.4]],
    [[-3.3, -72.3], [-2.1, -72.8], [-1.55, -73.9], [-1.5, -75.6]])]


class Land:
    """The old terrain with the new layer upon it."""

    def __init__(self, village):
        site = village['site']
        self.lower = np.array(site['lower'])
        self.pitch = site['pitch']
        w, h = site['shape']
        self.old = np.array(site['height_mm'], float).reshape(h, w)*.001
        # Work on the piece around the yard.
        x0, y0 = -4., -81.
        self.origin = np.array([x0, y0])
        self.nx, self.ny = round(14./PITCH)+1, round(20./PITCH)+1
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
        room = (u > .14) & (u < 7.26) & (abs(v) < 2.36)
        self.edge = ramp(inside+.09*noise(x*1.9, y*1.9, 5)+.05*noise(x*5.1, y*5.1, 6), .02, .85)
        self.edge[u > 0.] = np.where((abs(v) < 2.55) & (u < 7.45) & (inside > 0.), 1., self.edge)[u > 0.]
        lumps = noise(x*.9, y*.9, 7)+.45*noise(x*2.7, y*2.7, 8)
        z = old+.062+.016*lumps+.006*noise(x*8.3, y*8.3, 9)+.0035*noise(x*17., y*17., 10)
        # Rammed chalk carries the horses up over the threshold.
        away = np.maximum(0., -v-2.5)
        side = np.maximum(0., abs(u-1.3)-.8)
        slope = LOWER+.022-.135*away-.19*side+.008*lumps
        soft = .11
        gap = np.clip(.5+.5*(slope-z)/soft, 0., 1.)
        outside = v < -2.3
        z = np.where(outside, z+(slope-z)*gap+soft*gap*(1.-gap)*.5, z)
        self.trodden = np.zeros_like(old)
        for path in WAYS:
            self.trodden = np.maximum(self.trodden, ramp(along(path, x, y), 1.25, .15))
        z -= .014*self.trodden*(1.-ramp(gap, .2, .9))
        self.rut = np.zeros_like(old)
        for k, path in enumerate(RUTS):
            wide = .085+.018*noise(x*1.7, y*1.7, 20+k)
            d = along(path, x, y)
            cut = ramp(d, wide*1.7, wide*.35)
            lip = np.exp(-((d-wide*2.1)/.055)**2)
            fade = .55+.45*noise(x*1.1, y*1.1, 23+k)
            z += (-.034*cut+.012*lip)*fade
            self.rut = np.maximum(self.rut, cut*fade)
        # Water gathers in front of the trough and where the drain runs out.
        self.wet = np.maximum(ramp(np.hypot(x+1.25, (y+75.6)*.7), 1.35, .25),
                              ramp(np.hypot(x-5.3, y+76.45), .95, .15))
        self.wet = np.maximum(self.wet, .8*ramp(np.hypot((x+1.9)*.8, y+77.4), 1.2, .3))
        z -= .018*self.wet
        z = self.hooves(x, y, z, old, room)
        z = np.maximum(z, old+.012)
        z = old-.03+self.edge*(z-old+.03)
        self.z = np.where(room, self.floor(u, v)+.004*lumps+.004*noise(x*21., y*21., 31), z)
        self.room = room

    def hooves(self, x, y, z, old, room):
        """Prints of shod horses, close together where they stand and turn."""
        rng = np.random.default_rng(1368)
        self.prints, deep, rims = np.zeros_like(z), np.zeros_like(z), np.zeros_like(z)
        spots = []
        for path, count in zip(WAYS[:4], (120, 150, 70, 110)):
            leg = np.linalg.norm(np.diff(path, axis=0), axis=1)
            at = np.r_[0., np.cumsum(leg)]
            for s in rng.uniform(0., at[-1], count):
                k = min(np.searchsorted(at, s, 'right')-1, len(leg)-1)
                d = (path[k+1]-path[k])/leg[k]
                p = path[k]+d*(s-at[k])+rng.normal(0., .34)*np.array([-d[1], d[0]])
                spots.append((*p, np.arctan2(d[1], d[0])+rng.normal(0., .35)+np.pi*(rng.random() < .4)))
        # Before the trough and behind the rail they stamp on one place.
        for centre, spread, count in (((-.8, -75.3), (.5, .75), 120), ((.2, -76.5), (1.2, .8), 150),
                                      ((2.7, -69.9), (.8, .8), 70)):
            for _ in range(count):
                p = rng.normal(centre, spread)
                spots.append((*p, rng.uniform(-np.pi, np.pi)))
        for px, py, turn in spots:
            i = int(round((px-self.origin[0])/PITCH))
            j = int(round((py-self.origin[1])/PITCH))
            if not (7 < i < self.nx-8 and 7 < j < self.ny-8) or room[j, i]:
                continue
            box = np.s_[j-6:j+7, i-6:i+7]
            dx, dy = x[0, i-6:i+7][None]-px, y[j-6:j+7, 0][:, None]-py
            c, s = np.cos(turn), np.sin(turn)
            a, b = dx*c+dy*s, -dx*s+dy*c
            size = rng.uniform(.88, 1.08)
            r = np.hypot(a/.067, b/.060)/size
            soft = .55+.45*self.wet[j, i]+.2*self.edge[j, i]
            press = ramp(r, 1.12, .72)
            # The frog and the middle of the sole stay a little higher.
            frog = ramp(np.hypot((a+.018)/.034, b/.022), 1., .3)
            rim = np.exp(-((r-1.36)/.21)**2)*(.6+.4*(a < 0.))
            soft *= rng.uniform(.55, 1.15)
            # A print on another one is no deeper for it.
            deep[box] = np.maximum(deep[box], soft*(.023-.010*frog)*press)
            rims[box] = np.maximum(rims[box], .007*soft*rim)
            self.prints[box] = np.maximum(self.prints[box], press*soft)
        return z-deep+rims*ramp(deep, .008, 0.)

    def field(self):
        """What boots and hooves stand on, at the points of the village's own
        field. A stiff sole bridges prints and the joints between stones, so
        this is smoother than what is seen."""
        step = round(self.pitch/PITCH)
        d = PITCH*np.arange(-8, 9)
        w = np.exp(-.5*(d/.07)**2)
        u, v = uv(self.x, self.y)
        sill = (u > DOOR[0]) & (u < DOOR[1]) & (abs(v+2.42) < .15)
        smooth = self.z+STONES*(self.room | sill)
        for axis in (0, 1):
            wide = np.pad(smooth, [(8, 8) if k == axis else (0, 0) for k in (0, 1)], 'edge')
            rows = np.lib.stride_tricks.sliding_window_view(wide, 17, axis=axis)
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


def cells(z, needed):
    """Triangles over the needed cells of a lattice, and the points that they
    use. Four cells become one where the ground hardly differs from it."""
    ny, nx = z.shape
    node = np.arange(ny*nx).reshape(ny, nx)
    a, b, d, c = z[:-2:2, :-2:2], z[:-2:2, 2::2], z[2::2, :-2:2], z[2::2, 2::2]
    flaw = np.maximum.reduce([
        abs(z[:-2:2, 1::2]-.5*(a+b)), abs(z[1::2, 2::2]-.5*(b+c)), abs(z[2::2, 1::2]-.5*(c+d)),
        abs(z[1::2, :-2:2]-.5*(a+d)), abs(z[1::2, 1::2]-.5*(a+c))])
    four = np.stack((needed[::2, ::2], needed[::2, 1::2], needed[1::2, ::2], needed[1::2, 1::2]))
    wide = (flaw < .003) & four.all(axis=0)
    fine = needed & ~np.repeat(np.repeat(wide, 2, axis=0), 2, axis=1)
    p, q, s, r = node[:-1, :-1][fine], node[:-1, 1:][fine], node[1:, :-1][fine], node[1:, 1:][fine]
    faces = [np.stack((p, q, r, p, r, s), axis=1).reshape(-1, 3)]
    # A wide cell takes in the points of finer neighbours on its four sides.
    seen = np.zeros((ny, nx), bool)
    for dj, di in ((0, 0), (0, 1), (1, 0), (1, 1)):
        seen[dj:ny-1+dj, di:nx-1+di] |= fine
    j, i = np.nonzero(wide)
    corner = [node[2*j, 2*i], node[2*j, 2*i+2], node[2*j+2, 2*i+2], node[2*j+2, 2*i]]
    middle = [node[2*j, 2*i+1], node[2*j+1, 2*i+2], node[2*j+2, 2*i+1], node[2*j+1, 2*i]]
    split = [seen.ravel()[m] for m in middle]
    for kind in range(16):
        sides = [k for k in range(4) if kind >> k & 1]
        rows = np.logical_and.reduce([split[k] == (k in sides) for k in range(4)])
        ring = [p for k in range(4) for p in ((corner[k], middle[k]) if k in sides else (corner[k],))]
        start = sides[0]+1 if sides else 0
        ring = [p[rows] for p in ring[start:]+ring[:start]]
        faces += [np.stack((ring[0], p, q), axis=1) for p, q in zip(ring[1:-1], ring[2:])]
    faces = np.concatenate(faces)
    used = np.zeros(ny*nx, bool)
    used[faces] = True
    return faces, used.reshape(ny, nx)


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
    broad = noise(px*.7, py*.7, 40)
    patch = noise(px*2.3, py*2.3, 41)
    fine = noise(px*9., py*9., 42)
    u, v = uv(px, py)
    # Pale rammed chalk where most feet pass, brown earth and dung between.
    chalk = np.clip(.35+.55*trodden+.34*patch+.2*broad-.45*wet, 0., 1.)
    soil = mix([.392, .285, .196], [.655, .535, .418], chalk)
    dung = ramp(np.hypot((u-5.1)/2.1, (v+3.3)/1.5)+.2*patch, 1.25, .55)
    soil = mix(soil, [.205, .139, .086], .82*dung)
    soil = mix(soil, [.238, .172, .114], .72*wet)
    soil = mix(soil, [.262, .191, .128], np.clip(.42*prints+.3*rut, 0., .7))
    stalls = ramp(u, 2.2, 2.7)*ramp(v, -.75, -.3)
    floor = mix([.43, .345, .262], [.221, .158, .104], np.clip(.35+.55*stalls+.4*patch, 0., 1.))
    soil = np.where(room[:, None], floor, soil)*(1.+.1*fine+.07*patch)[:, None]
    # Grass comes back at the edge and along the foot of the walls.
    wall = ramp(abs(abs(v)-2.6), .3, .05)*(u > -5.6)*(u < 7.4)*(1.-trodden)
    turf = np.clip((1.-ramp(edge, .55, .97))*.8+.3*wall+.45*patch-.32-.6*trodden, 0., .85)*(~room)
    blend = ramp(edge, .42, .9)*(~room)+room
    turf = old[:, 5]*(1.-blend)+turf*blend
    green = mix(soil, [.267, .291, .106], turf)
    rgb = old[:, :3]+(green-old[:, :3])*blend[:, None]
    gloss = old[:, 3]+(.016+.05*wet-old[:, 3])*blend
    rough = old[:, 4]+(np.clip(.9+.05*patch-.42*wet*(1.-turf)-.06*trodden, .3, 1.)-old[:, 4])*blend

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


def read(path):
    return json.loads(path.read_text(encoding='utf8'))
