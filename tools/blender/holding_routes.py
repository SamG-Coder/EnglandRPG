"""West Row, churchyard and pond-bank route study. Local metres east/north/up.

Modern elevations © Environment Agency 2022, OGL v3.0. See
docs/engineering/holding/routes.md for the interpretation and limitations.
Only the mesh builders depend on BlenderCLI.
"""
from math import cos, radians, sin

import numpy as np


# Interpretative placement from W1 fig. 87 and the W7 grid. U points along
# the church towards the chancel, V is on the left looking down the nave.
CHURCH = (-47., -224.2, -13.10)
CHURCH_YAW = -16.5
SOUTH = (-6.35, -7.70)
NORTH = (-8.30, 4.50)
_C = cos(radians(CHURCH_YAW))
_S = sin(radians(CHURCH_YAW))


def church_xy(u, v):
    """Project building-local metres into the holding coordinate system."""
    u, v = np.asarray(u), np.asarray(v)
    return CHURCH[0]+_C*u-_S*v, CHURCH[1]+_S*u+_C*v


def church_uv(x, y):
    dx, dy = np.asarray(x)-CHURCH[0], np.asarray(y)-CHURCH[1]
    return _C*dx+_S*dy, -_S*dx+_C*dy


# Design stations measured against the British National Grid on W7, then
# adjusted to the local EA contours. They represent a route hypothesis, not
# surveyed medieval wheel marks. Stations run south from the frontage.
ROAD = np.array([
    (2.5, 9.7), (2.25, 3.), (2.55, -5.), (2.40, -14.),
    (2.24, -19.8), (1.78, -24.), (-.31, -31.),
    (-1.8, -39.), (-2.8, -45.), (-1.6, -53.), (-.7, -60.), (-1.9, -68.),
    (-5., -79.), (-10., -92.), (-16., -103.), (-22.5, -114.), (-27.5, -126.),
    (-35., -137.), (-43., -145.), (-51., -152.), (-59., -161.), (-67., -172.),
    (-73., -184.), (-76.6, -196.), (-78.5, -209.), (-79.3, -222.),
    (-80.2, -235.), (-79.2, -246.), (-76., -256.), (-70.5, -266.),
    (-62., -275.), (-53., -281.), (-45., -285.),
])
POND_BANK = (-65.5, -302.)
# Walkers turn off the terrace, entering the yard on the south-west side.
# A second, separate opening admits a path from the parsonage side.
SOUTH_PATH = np.array([
    (-76., -256.), (-71.4, -254.5), (-66., -252.), (-61.3, -249.1),
    (-58.1, -244.5), (-56.8, -239.8), (-56.45, -233.6), church_xy(*SOUTH),
])
NORTH_PATH = np.array([
    (-54.5, -197.), (-53., -203.), (-52.3, -209.), (-52.7, -214.), church_xy(*NORTH),
])
BANK_PATH = np.array([
    (-62., -275.), (-64.1, -279.), (-66.5, -285.), (-67., -292.),
    (-66.3, -298.), POND_BANK,
])
YARD = np.array([
    (-66., -252.), (-68.6, -244.), (-69.1, -227.), (-66.8, -204.),
    (-53., -203.), (-40., -205.3), (-26., -209.3), (-23., -224.),
    (-26.8, -240.), (-32.2, -256.1), (-42.4, -268.9), (-49., -268.),
    (-58.45, -266.8), (-62.85, -260.8), (-66., -252.),
])
_GATES = (0, 4)
_STONE_RUNS = (10, 11)
_GAP = 1.16

# The centre of the broad northern pool is recognisable in the present
# survey. Continue it up the low ground for the raised dam phase of W2.
# Columns are northing, west and east bank. WATER is a scenario setting.
WATER = -16.24
POND = np.array([
    (-290.3, -52.4, -50.4), (-291.3, -57.2, -45.1),
    (-293., -60., -40.), (-296., -61.4, -36.7),
    (-299.4, -62.2, -34.), (-302., -62.3, -33.7),
    (-305.3, -61.85, -35.2), (-308., -61.55, -38.6),
    (-311.5, -61.8, -41.2), (-315.3, -62.2, -43.7),
    (-320., -62.4, -45.9), (-325., -63.2, -49.1),
    (-329., -64.3, -51.3), (-335., -66.9, -54.8),
    (-339., -68.6, -56.6), (-342.7, -72.5, -57.2),
    (-346., -74.7, -58.4), (-352., -76.6, -61.7),
    (-357., -74.3, -63.4), (-363., -74.6, -63.7),
    (-371., -74.1, -64.), (-377., -75.1, -65.6),
    (-384., -77.2, -66.5), (-390., -76.1, -66.),
    (-398., -74.5, -66.4), (-404., -74., -67.2),
    (-410., -73.7, -68.4), (-415., -72.5, -69.3),
    (-420., -71.9, -70.2),
])

_FIELD = np.random.default_rng(13680517).uniform(-1., 1., (256, 256))


def _smooth(a, b, x):
    u = np.clip((x-a)/(b-a), 0., 1.)
    return u*u*(3.-2.*u)


def _blend(a, b, weight):
    return a+(b-a)*weight


def _bell(x, width):
    return np.exp(-np.square(x/width))


def _noise(u, v, seed):
    """Smooth two-dimensional variation, in caller-defined coordinates."""
    i = np.floor(u).astype(int)
    j = np.floor(v).astype(int)
    x, y = _smooth(0., 1., u-i), _smooth(0., 1., v-j)
    i, j = (i+seed*19) & 255, (j+seed*37) & 255
    a, b = (i+1) & 255, (j+1) & 255
    return _blend(_blend(_FIELD[i, j], _FIELD[a, j], x),
                  _blend(_FIELD[i, b], _FIELD[a, b], x), y)


def _tint(a, b, weight):
    return _blend(np.asarray(a), np.asarray(b), weight[:, None])


def _box(u, v, left, right, bottom, top):
    return np.hypot(np.maximum(np.maximum(u-right, left-u), 0.),
                    np.maximum(np.maximum(v-top, bottom-v), 0.))


def _church_footprint(u, v):
    # The open space beside the western tower remains in grass. Follow the
    # actual projecting aisles and semicircular eastern termination.
    return np.minimum.reduce((
        _box(u, v, -13.10, 3.75, -7.70, 4.50),
        _box(u, v, -8.50, -4.20, -8.46, -7.70),
        _box(u, v, -7.10, 3.75, 4.50, 8.26),
        _box(u, v, 2.711, 3.815, 8.05, 9.215),
        _box(u, v, -14.36, -10.60, -1.77, 1.77),
        _box(u, v, 3.75, 10.20, -4.12, 4.12),
        np.hypot(u-10.20, v)-4.12))


def _distance(x, y, points):
    closest = np.full_like(x, np.inf, dtype=float)
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        dx, dy = x1-x0, y1-y0
        t = np.clip(((x-x0)*dx+(y-y0)*dy)/(dx*dx+dy*dy), 0., 1.)
        closest = np.minimum(closest, (x-x0-dx*t)**2+(y-y0-dy*t)**2)
    return np.sqrt(closest)


def _survey(dtm, x, y):
    """Local elevations of EA cell centres, with bilinear interpolation."""
    u, v = 376.+x, 265.-y
    i = np.clip(np.floor(u).astype(int), 0, dtm.shape[1]-2)
    j = np.clip(np.floor(v).astype(int), 0, dtm.shape[0]-2)
    return _blend(_blend(dtm[j, i], dtm[j, i+1], u-i),
                  _blend(dtm[j+1, i], dtm[j+1, i+1], u-i), v-j)


def _curve(control):
    """Interpolate control stations with a shared tangent at every join."""
    t = np.r_[0., np.cumsum(np.linalg.norm(np.diff(control, axis=0), axis=1))]
    tangents = np.gradient(control, t, axis=0)
    u = np.linspace(0., t[-1], int(np.ceil(t[-1]*4.))+1)
    i = np.minimum(np.searchsorted(t, u, side="right")-1, len(t)-2)
    end = i+1
    span = (t[end]-t[i])[:, None]
    f = (u-t[i])[:, None]/span
    xy = (_blend(control[i], control[end], _smooth(0., 1., f))
          + span*f*(1.-f)*((1.-f)*tangents[i]-f*tangents[end]))
    return xy


_SHORE = _curve(POND)


def water_polygon():
    """CCW world XYZ polygon slotted under the shore. No repeated endpoint.

    The first half follows the west side going upstream, followed by the
    east side heading downstream. Do not triangulate the outline as a fan.
    """
    # Extend the dry shoulders enough to hide the seam even at 1m spacing.
    y, w, e = _SHORE.T
    y = np.r_[y[0]+1.8, y, y[-1]-1.8]
    w = np.pad(w, 1, mode="edge")-1.80
    e = np.pad(e, 1, mode="edge")+1.80
    return np.column_stack((np.r_[w, e[::-1]], np.r_[y, y[::-1]],
                            np.full(2*len(y), WATER)))


def water_mesh():
    """Return matching XYZ vertices and upward triangle indices for the pond."""
    xyz = water_polygon()
    i = np.arange(len(xyz)//2-1, dtype="i4")
    j = len(xyz)-1-i
    faces = np.concatenate((np.column_stack((i, i+1, j-1)), np.column_stack((i, j-1, j))))
    return xyz, faces


def _shore_distance(x, y):
    """Positive on the bank. The cap terms keep the head of the pond closed."""
    n, west, east = _SHORE[::-1].T
    return np.maximum.reduce((np.interp(y, n, west)-x, x-np.interp(y, n, east),
                              y-n[-1], n[0]-y))


def _smooth_samples(z, metres):
    width = int(4*metres*3.)
    kernel = np.exp(-.5*(np.arange(-width, width+1)/(4.*metres))**2)
    return np.convolve(np.pad(z, width, mode="edge"), kernel/kernel.sum(), mode="valid")


class _Walk:
    """One continuous measured-profile interpretation in plan and section."""

    def __init__(self, controls, dtm, smooth, frontage=None):
        self.controls = controls
        self.xy = _curve(controls)
        if frontage is not None:
            y = self.xy[:, 1]
            self.xy[:, 0] = _blend(frontage.lane_x(y), self.xy[:, 0], _smooth(-6., -14., y))
        self.station = np.r_[0., np.cumsum(np.linalg.norm(np.diff(self.xy, axis=0), axis=1))]
        self.length = self.station[-1]
        self.tangent = np.gradient(self.xy, self.station, axis=0)
        self.tangent /= np.linalg.norm(self.tangent, axis=1)[:, None]
        self.raw = _survey(dtm, *self.xy.T)
        self.z = _smooth_samples(self.raw, smooth)
        if frontage is not None:
            # Where the frontages meet a gate the lane has a designed grade.
            old = frontage.height(*self.xy.T)
            self.z = _blend(old+.014, self.z, _smooth(-9., -22., y))

    def at(self, s):
        return tuple(np.interp(s, self.station, field) for field in (*self.xy.T, self.z))

    def project(self, x, y):
        # Every path is monotone in northing. Start at that section, then
        # project back onto the real tangent. This keeps the road gauge
        # measured across the lane even on oblique climbs.
        keys, values = self.xy[:, 1], self.station
        if keys[0] > keys[-1]:
            keys, values = keys[::-1], values[::-1]
        s = np.interp(y, keys, values)
        for _ in range(3):
            cx, cy = (np.interp(s, self.station, f) for f in self.xy.T)
            tx, ty = (np.interp(s, self.station, f) for f in self.tangent.T)
            correction = (x-cx)*tx+(y-cy)*ty
            s = np.clip(s+correction, 0., self.length)
        cx, cy, z = self.at(s)
        side = np.sign((y-cy)*tx-(x-cx)*ty)
        distance = np.hypot(x-cx, y-cy)
        return s, np.where(side < 0., -distance, distance), z


def _corridor(x, y, line, radius):
    """Cells within a metric band. Includes the end caps of the path."""
    mask = np.zeros((len(y), len(x)), bool)
    for start, end in zip(line, line[1:]):
        i, j = np.searchsorted(x, [min(start[0], end[0])-radius, max(start[0], end[0])+radius])
        k, l = np.searchsorted(y, [min(start[1], end[1])-radius, max(start[1], end[1])+radius])
        if i == j or k == l:
            continue
        u, v = x[None, i:j]-start[0], y[k:l, None]-start[1]
        dx, dy = end-start
        t = np.clip((u*dx+v*dy)/(dx*dx+dy*dy), 0., 1.)
        mask[k:l, i:j] |= (u-dx*t)**2+(v-dy*t)**2 < radius*radius
    return mask


def _selection(pitch, x, y):
    """Raise detail around travel surfaces without refining the entire dale."""
    if pitch <= .0625 or pitch >= 8.:
        return np.zeros((len(y), len(x)), bool)
    radius, foot, apron = {
        .125: (1.22, .69, 0.),
        .25: (3.4, 1.55, 1.),
        .50: (7.4, 3.6, 5.),
        1.: (12., 9., 10.),
        2.: (22., 18., 20.),
        4.: (32., 28., 32.),
    }[pitch]
    active = _corridor(x, y, ROAD, radius)
    for route in (NORTH_PATH, SOUTH_PATH, BANK_PATH):
        active |= _corridor(x, y, route, foot)
    if apron > 0.:
        u, v = church_uv(x[None, :], y[:, None])
        active |= (abs(u) <= 15.+apron) & (abs(v) <= 9.+apron)
        active |= _corridor(x, y, YARD, min(3., apron))
    if pitch == .25:
        active |= (abs(x[None, :]+62.5) < 4.) & (abs(y[:, None]+300.) < 8.)
    if pitch == .5:
        active |= ((x[None, :] >= -66.) & (x[None, :] < -30.) &
                   (y[:, None] >= -323.) & (y[:, None] < -287.))
    if pitch >= 1.:
        active |= ((x[None, :] >= -84.) & (x[None, :] < -26.) &
                   (y[:, None] >= -428.) & (y[:, None] < -283.))
    return active


class _Ring:
    """Dyadic cells with matching edges on both sides of a resolution change."""

    def __init__(self, base, finer, points, faces, first, refinement=None):
        h = self.step = base.x[1]-base.x[0]
        patch = refinement.get(h) if refinement else None
        if h in (.0625, 8.):
            self.x, self.y = base.x, base.y
        else:
            left, south = {
                .125: (-88., -312.), .25: (-92., -316.), .5: (-100., -324.),
                1.: (-120., -432.), 2.: (-144., -440.), 4.: (-208., -448.),
            }[h]
            right, north = max(16., base.x[-1]), base.y[-1]
            if patch is not None:
                # Extra terrain studies may add distant refinement. Keep
                # every level aligned with its enclosing coarse ring.
                (west, east, bottom, top), _ = patch
                left, right = min(left, west), max(right, east)
                south, north = min(south, bottom), max(north, top)
            self.x = np.arange(left, right+h*.5, h)
            self.y = np.arange(south, north+h*.5, h)
        xs, ys = self.x[:-1]+.5*h, self.y[:-1]+.5*h
        requested = _selection(h, xs, ys)
        if patch is not None:
            requested |= patch[1](h, xs[None, :], ys[:, None])
        requested |= ((xs[None, :] >= base.x[0]) & (xs[None, :] < base.x[-1]) &
                      (ys[:, None] >= base.y[0]) & (ys[:, None] < base.y[-1]))
        cutout = np.zeros_like(requested)
        ids = self.ids = np.full((len(self.y), len(self.x)), -1, dtype="i4")
        if finer is not None:
            left, right = np.searchsorted(self.x, finer.x[[0, -1]])
            south, north = np.searchsorted(self.y, finer.y[[0, -1]])
            cutout[south:north, left:right] = finer.full[::2, ::2]
            ids[south:north+1, left:right+1] = finer.ids[::2, ::2]
            # Keep a collar so no edge ever crosses two resolution changes.
            v = np.pad(cutout, 1)
            expand = v[1:-1] | v[2:] | v[:-2]
            requested |= expand[:, 1:-1] | expand[:, 2:] | expand[:, :-2]
        if h < 8.:
            ny, nx = requested.shape
            blocks = requested.reshape(ny//2, 2, nx//2, 2).any(axis=(1, 3))
            requested = blocks.repeat(2, axis=0).repeat(2, axis=1)
        self.full = requested
        j, i = np.nonzero(requested & ~cutout)
        self.index = np.full(requested.shape, -1, "i4")
        self.index[j, i] = np.arange(len(i), dtype="i4")
        needed = np.zeros(ids.shape, bool)
        for dj, di in ((0, 0), (0, 1), (1, 1), (1, 0)):
            needed[j+dj, i+di] = True
        row, col = np.nonzero(needed & (ids < 0))
        ids[row, col] = first+np.arange(len(row), dtype="i4")
        points.append(np.column_stack((self.x[col], self.y[row])))
        first += len(row)
        q = self.quad = np.column_stack((ids[j, i], ids[j, i+1], ids[j+1, i+1], ids[j+1, i]))
        mid = self.mid = np.full_like(q, -1)
        if finer is not None:
            a, b = 2*(i-left), 2*(j-south)
            for side, (du, dv) in enumerate(((1, 0), (2, 1), (1, 2), (0, 1))):
                u, v = a+du, b+dv
                valid = (u >= 0) & (u < len(finer.x)) & (v >= 0) & (v < len(finer.y))
                mid[valid, side] = finer.ids[v[valid], u[valid]]
            del finer.full, finer.ids
        split = (mid >= 0).any(1)
        regular = q[~split]
        faces.extend([regular[:, (0, 1, 2)], regular[:, (0, 2, 3)]])
        # A transition cell may turn a corner. Fan every side from an extra
        # centre, assigning the centre the value on the original diagonal.
        self.centre = first+np.arange(np.sum(split), dtype="i4")
        self.diagonal = q[split][:, (0, 2)]
        points.append(np.column_stack((xs[i[split]], ys[j[split]])))
        for side in range(4):
            a = q[split, side]
            b = q[split, (side+1) % 4]
            m = mid[split, side]
            extra = m >= 0
            faces.append(np.column_stack((a, np.where(extra, m, b), self.centre)))
            faces.append(np.column_stack((m[extra], b[extra], self.centre[extra])))
        self.end = first+len(self.centre)

    def lookup(self, x, y, field):
        # Looking up cells using edges also handles the stretched outer rim.
        i = np.minimum(np.searchsorted(self.x, x, side="right")-1, len(self.x)-2)
        j = np.minimum(np.searchsorted(self.y, y, side="right")-1, len(self.y)-2)
        k = self.index[j, i]
        ok = k >= 0
        i, j, k = i[ok], j[ok], k[ok]
        u = (x[ok]-self.x[i])/(self.x[i+1]-self.x[i])
        v = (y[ok]-self.y[j])/(self.y[j+1]-self.y[j])
        q, m = self.quad[k], self.mid[k]
        a, b, c, d = field[q].T
        z = a*(1.-np.maximum(u, v))+b*np.maximum(u-v, 0.)+c*np.minimum(u, v)+d*np.maximum(v-u, 0.)
        # The centre lies on the original AC diagonal. A split edge adds a
        # tent that reaches zero on the two lines from its ends to that centre.
        for side, (along, inward) in enumerate(((u, v), (v, 1.-u), (u, 1.-v), (v, u))):
            new = m[:, side] >= 0
            if not new.any():
                continue
            s = along[new]
            weight = 2.*np.maximum(0., np.minimum(s, 1.-s)-inward[new])
            edge = field[q[new, side]]+field[q[new, (side+1) % 4]]
            z[new] += weight*(field[m[new, side]]-.5*edge)
        return ok, z


class Routed:
    """An independent scenario. The base Ground remains available unchanged."""

    def __init__(self, base):
        self.base = base
        self.road = _Walk(ROAD, base.dtm, 4., base)
        self.south = _Walk(SOUTH_PATH, base.dtm, 2.5)
        self.north = _Walk(NORTH_PATH, base.dtm, 1.6)
        self.bank = _Walk(BANK_PATH, base.dtm, 1.8)
        for walk in (self.south, self.bank):
            _, _, join = self.road.project(*walk.controls[0])
            # Keep enough run to turn off the bench without a steep lip.
            reach = 16. if walk is self.south else 7.
            walk.z = _blend(join, walk.z, _smooth(0., reach, walk.station))
        for walk, approach in ((self.south, 2.5), (self.north, 6.5)):
            reach = walk.length-approach
            walk.z = _blend(walk.z, CHURCH[2], _smooth(reach-9., reach, walk.station))
        points, faces = [], []
        self.levels = []
        previous, start = None, 0
        for layer in base.levels:
            previous = _Ring(layer, previous, points, faces, start)
            self.levels.append(previous)
            start = previous.end
        del previous.ids, previous.full
        self.triangles = np.concatenate(faces)
        x, y = np.concatenate(points).T
        z, self._cover, self.surface, self.sward = base._shape(x, y)
        self._edit(x, y, z)
        for layer in self.levels:
            for field in (z, self._cover, self.surface, self.sward):
                field[layer.centre] = field[layer.diagonal].mean(1)
        self.xyz = np.column_stack((x, y, z)).astype("f")

    def __getattr__(self, key):
        # Pass through the unchanged datum, gate heights and export name.
        return getattr(self.base, key)

    def _lookup(self, x, y, field):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        value = np.empty(x.size)
        # Native site export queries millions of samples. Bound interpolation
        # memory while still allowing dense NumPy scatter queries.
        xx, yy = x.ravel(), y.ravel()
        for start in range(0, x.size, 196608):
            span = slice(start, start+196608)
            self._part(xx[span], yy[span], field, value[span])
        return float(value[0]) if x.ndim == 0 else value.reshape(x.shape)

    def _part(self, x, y, field, value):
        left = np.arange(x.size)
        for grid in self.levels:
            xx, yy = x[left], y[left]
            inside = ((xx >= grid.x[0]) & (xx <= grid.x[-1]) &
                      (yy >= grid.y[0]) & (yy <= grid.y[-1]))
            if inside.any():
                ok, amount = grid.lookup(xx[inside], yy[inside], field)
                which = np.flatnonzero(inside)[ok]
                value[left[which]] = amount
                inside[inside] = ok
            left = left[~inside]
            if not len(left):
                break
        if len(left):
            raise ValueError("Route query outside the EA crop")

    def lane_x(self, y):
        y = np.asarray(y, dtype=float)
        x = np.interp(y, self.road.xy[::-1, 1], self.road.xy[::-1, 0])
        return np.where(y > ROAD[0, 1], self.base.lane_x(y), x)

    def height(self, x, y):
        return self._lookup(x, y, self.xyz[:, 2])

    def cover(self, x, y):
        return self._lookup(x, y, self._cover)

    def make(self):
        return type(self.base).make(self)

    def boundary(self):
        """Build the churchyard enclosure and return native XY collision boxes."""
        from holding_yard_surface import YardGroup, BARK, STONE

        wooden = YardGroup("Churchyard | bowed stakes and split branches", BARK)
        chalk = YardGroup("Churchyard | southern chalk revetment", STONE)
        gates = YardGroup("Churchyard | open gates and packing")
        rng = np.random.default_rng(13680926)
        boxes = []
        for i, a, b, start, end in _runs():
            stone = i in _STONE_RUNS
            if stone:
                _revetment(chalk, self, rng, a, b)
            else:
                _hurdle(wooden, self, rng, a, b, start, end, i)
            _barrier(boxes, a, b, .34 if stone else .13)
            if start:
                _gate(gates, self, a, b, i, boxes)
        for group in (wooden, chalk, gates):
            group.object()
        return boxes

    def _edit(self, x, y, z):
        # Keep the H01 buildings and prepared gate levels intact. Rework the
        # old provisional lane south of the plots before forming the terrace.
        ids = np.flatnonzero((y < -6.) & (y > -433.) & (x > -112.) & (x < 18.))
        xx, yy = x[ids], y[ids]
        u, v = .8*xx+.6*yy, -.6*xx+.8*yy
        pasture = _noise(u/37.5, v/37.5, 11)
        meadow = _noise(u/7.3, v/7.3, 0)
        clump = _noise(u/1.26, v/1.26, 1)
        scuff = _noise(u/.41+.22*clump, v/.41, 2)
        grit = _noise(u/.16, v/.16+.25*scuff, 3)
        exposure = _smooth(-.91, .97, .52*pasture+.25*meadow+.27*clump+.13*scuff)
        turf = _tint((.068, .107, .029), (.163, .151, .049), exposure)
        turf = _tint(turf, (.088, .126, .031), .21+.14*scuff)
        turf *= (1.+.026*meadow+.035*clump+.064*scuff+.061*grit)[:, None]
        grass = np.clip(.88+.14*meadow+.23*clump+.24*scuff+.13*grit, 0., 1.)

        station, d, road = self.road.project(xx, yy)
        shoulder = np.abs(d)
        # Fade into a pale turning surface on the western shoulder of the
        # dam. The wheel grooves peter out rather than curving round a cap.
        tx, ty = self.road.tangent[-1]
        dx, dy = xx-ROAD[-1, 0], yy-ROAD[-1, 1]
        beyond = np.maximum(0., dx*tx+dy*ty)
        offset = np.where(station >= self.road.length, dy*tx-dx*ty, d)
        renew = _smooth(-6., -14., yy)*np.maximum(_smooth(-19., -24., yy), _smooth(.30, 1.35, xx))
        influence = np.maximum.reduce((
            _smooth(10., 5., shoulder),
            _smooth(6., 4., abs(xx-self.base.lane_x(yy)))*_smooth(-110., -96., yy),
            _smooth(-88., -76., xx)*_smooth(-13., -23., xx)*
            _smooth(-170., -195., yy)*_smooth(-430., -423., yy)))
        renew *= influence
        height = _survey(self.base.dtm, xx, yy)
        height += .041*clump+.018*scuff+.007*grit
        passable = _smooth(3., 0., beyond)
        ride, worn, track, wet, chalk = self._road(
            height, station, offset, road, clump, scuff, grit)
        height = _blend(height, ride, passable)
        worn *= passable
        track *= passable
        wet *= passable
        chalk *= passable

        # Let a broad approach level into each threshold. Feet cut a lighter
        # line than wheels, with wider worn patches inside the two openings.
        foot = np.zeros_like(xx)
        for route, width in ((self.south, .57), (self.north, .42), (self.bank, .50)):
            s, side, grade = route.project(xx, yy)
            t = abs(side+.066*scuff+.06*clump)
            if route is self.bank:
                foot_width = width+.65*_smooth(route.length-4., route.length, s)
            else:
                gate = YARD[0] if route is self.south else YARD[4]
                gate_dist = np.hypot(xx-gate[0], yy-gate[1])
                foot_width = (width+.24*_bell(gate_dist, 2.1)
                              +.33*_smooth(route.length-3., route.length, s))
            contact = _smooth(foot_width+.37, foot_width-.11, t+.074*grit)
            transition = _smooth(foot_width+2.4, foot_width+.13, t)
            if route is not self.north:
                transition *= _smooth(.9, 3., shoulder)
            stepped = grade-.023*contact-.007*_bell(side, .17)+.013*scuff+.005*grit
            height = _blend(height, stepped, transition)
            foot = np.maximum(foot, contact)
        worn = np.maximum(worn, foot)
        chalk = np.maximum(chalk, foot*(.14+.11*clump+.085*grit))

        # Turf bank on the enclosure line, interrupted for the two gates.
        # South and west have the stronger exposed face. Avoid any artificial
        # line across the approaches or step just inside a doorway.
        yard = _distance(xx, yy, YARD)
        mouth = np.minimum(np.hypot(xx-YARD[0, 0], yy-YARD[0, 1]),
                           np.hypot(xx-YARD[4, 0], yy-YARD[4, 1]))
        closed = _smooth(1.0, 1.97, mouth)*(1.-foot)
        bank = _bell(yard+.052*scuff, .70+.09*clump)*closed
        height += (.33+.054*clump+.034*scuff)*bank
        chalk = np.maximum(chalk, bank*.23)
        gate_wear = _smooth(4., 1.3, mouth)*_smooth(2., 0., yard)
        worn = np.maximum(worn, .32*bank+.21*gate_wear)

        u, v = church_uv(xx, yy)
        pad = _box(u, v, -15.48, 15.48, -9.48, 9.48)
        # Preserve a slight fall for the alternative east-end extension.
        platform = CHURCH[2]-.034*np.maximum(u-15.48, 0.)
        blend = _box(u, v, -15.48, 18., -9.48, 9.48)
        height = _blend(height, platform, _smooth(5.65, 0., blend))
        height[pad == 0.] = CHURCH[2]
        splash = _smooth(.74, .40, _church_footprint(u, v)+.044*scuff)
        worn = np.maximum(worn, splash)
        chalk = np.maximum(chalk, splash*(.16+.08*grit))

        # The DTM flattens present standing water to a level patch. Excavate
        # actual submerged silt, with a shallow wet shelf on the western side.
        shore = _shore_distance(xx, yy)+.17*clump+.11*scuff
        pool = _smooth(5.4, 1.53, shore)
        depth = np.maximum(-shore, 0.)
        lip = np.maximum(shore, 0.)
        raised = WATER+lip*(.157+.059*lip+.029*clump)
        mud = WATER-(.91+.075*meadow+.046*clump)*(1.-np.exp(-depth*.39))
        bed = np.where(shore > 0., raised, mud)+.023*scuff+.009*grit
        # Farther upstream the spring channel has a much lower cross-section.
        bed = np.where(shore > 0., np.minimum(bed, np.maximum(height, WATER+.31)), bed)
        height = _blend(height, bed, pool)
        damp = _smooth(1.48, .25, shore)
        wet = np.maximum(wet, .92*damp)
        worn = np.maximum(worn, _smooth(1.11, .28, shore))
        grass *= _smooth(.07, 1., shore)

        soil = _tint((.151, .102, .060), (.231, .168, .104), exposure)
        soil = _tint(soil, (.353, .298, .209), np.clip(chalk, 0., 1.))
        soil = _tint(soil, (.114, .080, .047), track)
        soil = _tint(soil, (.081, .052, .031), wet)
        soil = _tint(soil, (.078, .057, .029), _smooth(.28, -1.2, shore)*.86)
        soil *= (1.+.042*meadow+.046*clump+.055*scuff+.079*grit)[:, None]
        colour = _tint(turf, soil, worn)
        gloss = .008+.009*worn+.007*track+.028*wet
        rough = np.clip(.848-.119*worn-.083*track-.185*wet+.045*grit, .38, .96)
        surface = np.column_stack((colour, gloss, rough))
        self.surface[ids] = _tint(self.surface[ids], surface, renew)
        self._cover[ids] = _blend(self._cover[ids], (1.-worn)*grass, renew)
        self.sward[ids] = _blend(self.sward[ids], 1.-worn, renew)
        z[ids] = _blend(z[ids], height, renew)

    @staticmethod
    def _road(z, s, d, grade, clump, scuff, grit):
        # Moist dark lines and thrown-up lips on both sides of the wheel
        # beds. Fine mineral wear follows the direction of travel. A foot
        # line and intermittent turf share the narrow strip between wheels.
        wander = .088*np.sin(.63*s)+.039*np.sin(1.53*s)+.021*clump
        track = d-wander
        gap = abs(track)-.75-.019*np.sin(.33*s-1.3)
        streak = _noise(track*9., s*.84, 4)
        scrape = _noise(track*13.+.18*streak, s*3.2, 5)
        # Dry fill and loose chalk interrupt the darker wheel traces. The
        # two ruts weather independently without changing their common axle.
        fill = _smooth(.09, .81, .70*_noise(track+.14*scuff, s/3.7, 8)
                       +.30*clump+.21*scuff+.12*grit)
        rut = _bell(gap, .128+.014*clump+.011*scrape)
        tread = _bell(gap, .224+.030*streak)
        lip = _bell(abs(gap)-.205, .085)
        foot = _bell(track-.053*clump, .285)
        rill = _bell(d-1.85-.074*clump, .26)
        verge = _bell(abs(d)-2.26-.08*scuff, .58)
        # Fall towards the valley on average, with the route benched into
        # its upslope side. Soften the cut at the edge of the terrace.
        ride = (grade-.045*d-.013*np.minimum(d*d, 5.)+.067*verge-.075*rill
                -(.044+.008*clump+.004*scrape)*rut-.013*tread+.011*lip
                -.016*foot+.009*scuff+.004*grit+.003*scrape)
        shoulder = abs(d)+.093*clump+.055*scuff
        z = _blend(z, ride, _smooth(5.1, 1.92, shoulder))
        width = 1.38+.086*np.sin(.17*s)+.104*clump
        worn = _smooth(width+.47, width-.20, shoulder+.094*grit)
        worn = np.maximum(worn, .67*rill)
        track = np.clip((.72*rut+.23*tread)*(1.-.74*fill)+.13*foot+.27*rill, 0., 1.)*worn
        wet = np.clip(.33*rut+.14*rill+.14*tread, 0., 1.)*(.76+.23*clump+.21*scrape)*(1.-fill)
        chalk = (.40+.12*streak+.065*scrape+.063*clump+.035*grit+.28*lip
                 +(.24*fill-.14)*tread-.16*foot)*worn
        return z, worn, track, wet, chalk

def _runs():
    """Leave matching breaks in the fabric, its supports and the colliders."""
    for i, (a, b) in enumerate(zip(YARD, YARD[1:])):
        start = i in _GATES
        end = (i+1) % (len(YARD)-1) in _GATES
        along = (b-a)/np.linalg.norm(b-a)
        yield i, a+along*(_GAP*start), b-along*(_GAP*end), start, end


def _barrier(boxes, a, b, width):
    p = np.linspace(a, b, int(np.ceil(np.linalg.norm(b-a)/.68))+1)
    lo = np.minimum(p[:-1], p[1:])-width
    hi = np.maximum(p[:-1], p[1:])+width
    boxes.extend(np.column_stack((lo, hi)).tolist())


def _hurdle(group, ground, rng, a, b, start, end, index):
    """Rough boundary pales on the bank and short runs of woven coppice."""
    from holding_yard_surface import WICKER
    length = np.linalg.norm(b-a)
    along = (b-a)/length
    inward = np.array((along[1], -along[0]))
    n = int(np.ceil(length/1.55))
    span = np.r_[0., np.cumsum(rng.uniform(.82, 1.16, n))]
    span *= length/span[-1]
    shake = rng.uniform(-.035, .035, n+1)
    shake[[0, -1]] = 0.
    root = a+span[:, None]*along+shake[:, None]*inward
    grade = ground.height(*root.T)
    # Share the corner post with the next panel except at a masonry return.
    stop = n+int(not end and index+1 in _STONE_RUNS)
    for k in range(int(start), stop):
        angle = np.arange(8)*np.pi/4.+rng.random()
        section = np.column_stack((np.cos(angle), np.sin(angle)))
        rind = rng.uniform(.86, 1.12, 8)
        radius = rng.uniform(.038, .054)*rind
        f = np.array([0., .58, 1.])
        lean = rng.uniform(-.033, .033, 2)
        xy = (root[k]+f[:, None, None]*lean+
              (1.08-.17*f)[:, None, None]*radius[:, None]*section)
        cut = (.017*np.sin(angle)-.013*np.cos(angle))*f[:, None]**4
        tip = grade[k]+rng.uniform(.55, .72)
        xyz = np.concatenate((xy, (np.interp(f, (0., 1.), (grade[k]-.18, tip))[:, None]
                                   +cut)[:, :, None]), axis=2)
        tone = (.71+.24*f[:, None])*rind*rng.uniform(.83, 1.16)
        group.grid(xyz, tone[:, :, None]*[.121, .078, .041], .015, .79,
                   around=True, caps=True)
    # Bend through alternating sides of the stakes. The individual rods
    # change thickness, bow and colour as they pass around each support.
    station = np.ravel(np.column_stack((span[:-1], span[:-1]+.24*np.diff(span),
                                        span[1:]-.24*np.diff(span))))
    station = np.r_[station, span[-1]]
    t = np.interp(station, span, np.arange(n+1))
    warp = np.interp(station, span, shake)
    level = np.interp(station, span, grade)
    a6 = np.arange(6)*np.pi/3.
    for row in range(4):
        side = (-1.)**row
        r = rng.uniform(.026, .036)*(.92+.12*np.sin(t*1.63+row))
        sway = side*.054*np.cos(t*np.pi)
        bow = .024*np.sin(.8*t+row)-.018*np.sin(np.pi*t)**2
        line = a+station[:, None]*along+(sway+warp)[:, None]*inward
        xy = line[:, None]+inward*(r[:, None]*np.cos(a6))[:, :, None]
        # inward cross downward equals the direction of the fibres.
        z = level[:, None]+.087+.115*row+bow[:, None]-1.17*r[:, None]*np.sin(a6)
        xyz = np.concatenate((xy, z[:, :, None]), axis=2)
        tint = np.array([.143, .089, .045])*rng.uniform(.66, 1.26)
        grain = .98+.134*np.cos(a6*2.+t[:, None])+rng.uniform(-.092, .083, z.shape)
        group.grid(xyz, grain[:, :, None]*tint, .014, .784,
                   around=True, caps=True, material=WICKER)


def _revetment(group, ground, rng, a, b):
    """Two courses of fractured chalk over the earth bank facing the pond."""
    length = np.linalg.norm(b-a)
    along = (b-a)/length
    inward = np.array((along[1], -along[0]))
    # Local plan is counter-clockwise around the base.
    u = np.array([-.94, -.62, .73, 1., .94, .65, -.72, -1.])
    v = np.array([-.72, -1., -.93, -.6, .69, 1., .92, .61])
    f = np.array([0., .25, .77, 1.])[:, None]
    for row, spacing in enumerate((.43, .39)):
        steps = rng.uniform(.76, 1.34, int(np.ceil(length/spacing)))
        s = np.r_[0., np.cumsum(steps)]
        s *= length/s[-1]
        bed = ground.height(*(a+s[:, None]*along).T)
        for i, (lo, hi) in enumerate(zip(s, s[1:])):
            phase = rng.uniform(0., 2.*np.pi)
            fracture = np.sin(4.7*u+2.56*v+phase-f)**3
            size = (.894+.096*np.sin(f*np.pi)+.065*fracture)
            p = .5*(lo+hi)+u*(hi-lo+.017)*.5*size
            q = v*size*rng.uniform(.278, .322)+.012*np.cos(phase)
            xy = a+p[:, :, None]*along-q[:, :, None]*inward
            mid = _blend(bed[i], bed[i+1], (p-lo)/(hi-lo))
            z = (mid-.108+row*.193+f*rng.uniform(.214, .249)
                 +.021*fracture+.007*np.cos(v+u*2.+phase))
            xyz = np.concatenate((xy, z[:, :, None]), axis=2)
            tint = np.array([.391, .342, .255])*rng.uniform(.69, 1.14)
            if rng.random() < .11:
                tint *= (.64, .54, .51)
            tone = .83+.13*f+.106*fracture+.11*np.sin(phase+v+f)
            group.grid(xyz, tint*tone[:, :, None], .011, .837,
                       around=True, caps=True)


def _gate(group, ground, pivot, end, index, boxes):
    """Hewn jambs, pegged rail leaf folded back, withies and chalk chocking."""
    from aperture_craft import timber
    from holding_yard_forms import OAK, PALE, UP, lump, rod, stem
    from holding_yard_surface import CORD, STONE
    along = np.r_[(end-pivot)/np.linalg.norm(end-pivot), 0.]
    inside = np.cross(along, UP)
    origin = YARD[index]
    closing = YARD[index-1 if index else -2]-origin
    stop = origin+closing*_GAP/np.linalg.norm(closing)
    length = np.linalg.norm(stop-pivot)-.19
    axis = np.r_[pivot, 0.]+.164*inside
    sweep = axis+np.linspace(0., length, 24)[:, None]*along
    floor = np.max(ground.height(*sweep[:, :2].T))+.079
    key = 1950+index*37
    for k, pt in enumerate((pivot, stop)):
        base = np.r_[pt, ground.height(*pt)]
        cap = max(floor+.986, base[2]+1.15)+.057*k
        tip = np.r_[pt, cap]+.014*inside-.023*k*along
        timber(group, base-.24*UP, tip, .181, .191, key+k, udir=along,
               bevel=.014, cuts=(12, 3, 3), tint=OAK*.72, outside=True,
               wander=.0032, weather=.44, knot=True)
        boxes.append(np.r_[pt-.12, pt+.12].tolist())
        for j in range(6):
            a = j*np.pi/3.+key
            p = base+.134*(np.cos(a)*along+np.sin(a)*inside)
            p[2] = ground.height(*p[:2])-.015
            r = .053+.022*np.cos(key+j)
            lump(group, p, r, r*.85, r*.74, [.26, .227, .174], key+j, material=STONE)

    def at(s, h, face=0.):
        return axis+s*along+(floor+h-.014*s)*UP+face*inside

    for k, s in enumerate((0., length)):
        timber(group, at(s, -.026), at(s, .91), .095, .086, key+3+k, udir=along,
               cuts=(6, 2, 2), tint=OAK*.74, weather=.34, knot=True)
        for j, h in enumerate((.066, .41, .81)):
            rod(group, at(s, h, -.05), at(s, h, .055), .012, PALE*.75,
                key=key+4*j+k, sides=8)
    for j, h in enumerate((.066, .41, .81)):
        timber(group, at(.032, h), at(length-.032, h), .084, .051,
               key+7+j, udir=UP, cuts=(8, 1, 1), weather=.48, tint=OAK*.71)
    timber(group, at(.01, .073, .036), at(length-.01, .808, .036),
           .069, .033, key+17, udir=UP, cuts=(8, 1, 1), tint=OAK*.61)
    for h in (.15, .727):
        a = np.linspace(0., 4.34*np.pi, 45)
        loop = (at(0., h, -.105)+.112*np.cos(a)[:, None]*along
                +.154*np.sin(a)[:, None]*inside+.0038*a[:, None]*UP)
        stem(group, loop, .0086, PALE*.38, key=key+27, hint=UP, material=CORD)
    _barrier(boxes, axis[:2], sweep[-1, :2], .074)


def apply(ground):
    """Return a separate ground with the route enabled. Use .base to revert."""
    return Routed(ground)
