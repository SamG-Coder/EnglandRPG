"""Wharram Percy, West Row ground study for holding H01.

Metres east, north and up from E485876.5 N464434.5, 153.10 m ODN.
Modern elevations © Environment Agency 2022, OGL v3.0. See
docs/engineering/holding/ground.md for the interpretation and limitations.
This module needs NumPy. Only Ground.make() needs BlenderCLI.
"""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import numpy as np

import holding_cart_path as cart_path


# The plot coordinates are a working hypothesis. Heights are finished floor
# levels. A barn has a door on both long sides, each house opens to the south.
HOUSES = (
    (-17.5, -4., 13., 18., 0., -7.35),
    (-17.5, -4., -7., -2., -.50, -11.10),
    (-17.5, -4., 33., 38., .65, -7.75),
)
BARN = (-19.5, -4.5, 2., 6.5, -.20, -12.)
GARTH = (-35., -23., 3., 13.)

# Successive nested regular grids. Coarser cells sharing an edge with the
# previous grid are split at the existing half-edge vertex. No skirts or
# overlapping horizontal faces are needed at a change in resolution.
LEVELS = (
    (.0625, -20, 6, 2, 18),
    (.125, -28, 10, -4, 24),
    (.25, -42, 12, -22, 42),
    (.50, -56, 32, -32, 56),
    (1., -84, 64, -64, 84),
    (2., -128, 116, -116, 140),
    (4., -208, 208, -192, 208),
    (8., -376, 320, -528, 264),
)

_FIELD = np.random.default_rng(1368).uniform(-1., 1., (256, 256))


def _smooth(a, b, x):
    t = np.clip((x-a)/(b-a), 0., 1.)
    return t*t*(3.-2.*t)


def _mix(x, y, w):
    return x+(y-x)*w


def _tint(x, y, w):
    return _mix(np.asarray(x), np.asarray(y), w[..., None])


def _noise(x, y, scale, seed):
    # Rotate the sampling grid away from the mesh axes. Use one stable material
    # coordinate system across every ring and both sides of the lane.
    u = (.80*x+.60*y)/scale+seed*19
    v = (.80*y-.60*x)/scale+seed*47
    i, j = np.floor(u).astype(int), np.floor(v).astype(int)
    f, g = _smooth(0., 1., u-i), _smooth(0., 1., v-j)
    i, j = i & 255, j & 255
    k, l = (i+1) & 255, (j+1) & 255
    return _mix(_mix(_FIELD[i, j], _FIELD[k, j], f),
                _mix(_FIELD[i, l], _FIELD[k, l], f), g)


def _streak(across, along, seed):
    # Undo the field rotation for wear aligned to a wheel or a hoof.
    return _noise(.8*across-.6*along, .6*across+.8*along, 1., seed)


def _box(x, y, bounds):
    x0, x1, y0, y1 = bounds[:4]
    dx = np.maximum(x0-x, x-x1)
    dy = np.maximum(y0-y, y-y1)
    return (np.hypot(np.maximum(dx, 0.), np.maximum(dy, 0.))
            + np.minimum(np.maximum(dx, dy), 0.))


def _strip(d, inner, outer):
    return 1.-_smooth(inner, outer, abs(d))


def _bell(d, width):
    return np.exp(-np.square(d/width))


def axle(d, s, hummock, seed=31):
    """Signed offsets from one changing line of travel and its nearer wheel.

    Steering changes slowly. Both wheels follow the same turn, even where
    soil has filled one groove. North Manor suggests a gauge near 1.5 m.
    """
    drift = .159*_streak(.051*s, .083*s, seed)+.063*_streak(.13*s, .256*s, seed+1)
    track = d-drift-.013*hummock
    half = .75+.018*_streak(.026*s, .071*s, seed+2)
    return track, abs(track)-half


def yard_track(x, y, offset, hummock):
    return y-9.7-offset-.19*np.sin(.44*x+.23*offset)-.07*hummock


def _read_dtm():
    # Reuse the atlas reader, including all checksums and orientation controls,
    # without changing Blender's module path or importing a system terrain module.
    path = Path(__file__).resolve().parents[1]/"terrain.py"
    spec = spec_from_file_location("wharram_atlas", path)
    atlas = module_from_spec(spec)
    spec.loader.exec_module(atlas)
    return np.asarray(atlas.load_grid(), dtype=float).reshape(atlas.HEIGHT, atlas.WIDTH)*.01


def _sample(grid, x, y):
    u, v = 376.+x, 265.-y
    i = np.clip(np.floor(u).astype(int), 0, grid.shape[1]-2)
    j = np.clip(np.floor(v).astype(int), 0, grid.shape[0]-2)
    return _mix(_mix(grid[j, i], grid[j, i+1], u-i),
                _mix(grid[j+1, i], grid[j+1, i+1], u-i), v-j)


def _filter(z, passes):
    # Compact binomial kernel, for the occupied strip and track only.
    for _ in range(passes):
        v = np.pad(z, ((1, 1), (0, 0)), mode="edge")
        u = np.pad(.25*(v[:-2]+v[2:])+.5*z, ((0, 0), (1, 1)), mode="edge")
        z = .25*(u[:, :-2]+u[:, 2:])+.5*u[:, 1:-1]
    return z


class _Level:
    """One conforming ring. Grid nodes on an inner border are shared."""

    def __init__(self, spec, previous, points, faces, offset):
        pitch, left, right, bottom, top = spec
        self.x = np.arange(left, right+pitch*.5, pitch)
        self.y = np.arange(bottom, top+pitch*.5, pitch)
        if spec == LEVELS[-1]:
            # The last cells stretch to the actual outermost survey centres.
            self.x[-1], self.y[0], self.y[-1] = 323., -534., 265.
        xx, yy = np.meshgrid(self.x, self.y)
        ids = self.ids = np.full(xx.shape, -1, dtype=np.int32)
        new = np.ones_like(ids, dtype=bool)
        keep = np.ones_like(ids[:-1, :-1], dtype=bool)
        self.edges = []
        if previous is not None:
            l, r = np.searchsorted(self.x, previous.x[[0, -1]])
            b, t = np.searchsorted(self.y, previous.y[[0, -1]])
            new[b:t+1, l:r+1] = False
            keep[b:t, l:r] = False
            ids[b, l:r+1] = previous.ids[0, ::2]
            ids[t, l:r+1] = previous.ids[-1, ::2]
            ids[b:t+1, l] = previous.ids[::2, 0]
            ids[b:t+1, r] = previous.ids[::2, -1]
            # Edges AB, BC, CD, DA in winding order, split by the finer ring.
            self.edges = [
                (t, l, r, previous.ids[-1, 1::2]),
                (l-1, b, t, previous.ids[1::2, 0]),
                (b-1, l, r, previous.ids[0, 1::2]),
                (r, b, t, previous.ids[1::2, -1]),
            ]
        self.count = int(new.sum())
        ids[new] = offset+np.arange(self.count, dtype=np.int32)
        points.append(np.column_stack((xx[new], yy[new])))
        a, b, c, d = ids[:-1, :-1], ids[:-1, 1:], ids[1:, 1:], ids[1:, :-1]
        first, second = keep.copy(), keep
        for side, (on, start, stop, middle) in enumerate(self.edges):
            sel = (on, slice(start, stop)) if side % 2 == 0 else (slice(start, stop), on)
            (first if side < 2 else second)[sel] = False
            corners = (a, b, c, d)
            i, j = corners[side][sel], corners[(side+1) % 4][sel]
            opposite = (c, a, a, c)[side][sel]
            faces.extend([np.column_stack((i, middle, opposite)),
                          np.column_stack((middle, j, opposite))])
        faces.extend([np.column_stack((a[first], b[first], c[first])),
                      np.column_stack((a[second], c[second], d[second]))])

    def sample(self, x, y, field):
        i = np.clip(np.searchsorted(self.x, x, side="right")-1, 0, len(self.x)-2)
        j = np.clip(np.searchsorted(self.y, y, side="right")-1, 0, len(self.y)-2)
        u = (x-self.x[i])/(self.x[i+1]-self.x[i])
        v = (y-self.y[j])/(self.y[j+1]-self.y[j])
        ids = self.ids
        a, b, c, d = (ids[j, i], ids[j, i+1], ids[j+1, i+1], ids[j+1, i])
        weights = (1.-np.maximum(u, v), np.maximum(u-v, 0.),
                   np.minimum(u, v), np.maximum(v-u, 0.))
        nodes = (a, b, c, d)
        value = sum(w*field[p] for p, w in zip(nodes, weights))
        # A midpoint contributes a triangular tent of height one relative to
        # the coarse edge. This is the precise barycentric value in the split.
        for s, (on, start, stop, middle) in enumerate(self.edges):
            along, across = (i, j) if s % 2 == 0 else (j, i)
            use = (across == on) & (along >= start) & (along < stop)
            if np.any(use):
                t = (s+1) % 4
                delta = field[middle[along[use]-start]] - .5*(
                    field[nodes[s][use]]+field[nodes[t][use]])
                value[use] += 2.*np.minimum(weights[s][use], weights[t][use])*delta
        return value


class Ground:
    """One indexed surface shared by Blender, the scatter pass and foot placement."""

    easting, northing, datum = 485876.5, 464434.5, 153.10
    barn_z, gate_z = -.20, -.80
    mesh_name = "Ground | West Row, lane and holding"

    def __init__(self, *, detail=0):
        if detail not in (0, 1, 2):
            raise ValueError("Choose full detail 0, preview 1 or coarse preview 2")
        self.dtm = _read_dtm()-self.datum
        self.levels = []
        points, faces, count = [], [], 0
        for spec in LEVELS[detail:]:
            prev = self.levels[-1] if self.levels else None
            ring = _Level(spec, prev, points, faces, count)
            count += ring.count
            self.levels.append(ring)
        self.triangles = np.concatenate(faces)
        x, y = np.concatenate(points).T
        z, self._cover, self.surface, self.sward = self._shape(x, y)
        # The exported positions are floats. Placement interpolates those
        # same heights so that narrow sills and grass roots meet the surface.
        self.xyz = np.column_stack((x, y, z)).astype(np.float32)

    @staticmethod
    def lane_x(y):
        """Centre of the lane in metres east, parameterised by metres north."""
        t = np.asarray(y, dtype=float)-9.7
        # Keep the bend in the frontage clear of the southern yard wall.
        curve = np.where(t < 0., _smooth(29., 54., -t), _smooth(12., 45., t))
        bend = curve*(.145*t+.95*np.sin(t/11.))
        return 2.5+.19*np.sin(t/4.8)+.052*np.sin(t/1.83)+bend

    def _lookup(self, x, y, field):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        result = np.empty(x.size, float)
        raw_x, raw_y = x.ravel(), y.ravel()
        left = np.arange(x.size)
        for layer in self.levels:
            xx, yy = raw_x[left], raw_y[left]
            inside = ((xx >= layer.x[0]) & (xx <= layer.x[-1]) &
                      (yy >= layer.y[0]) & (yy <= layer.y[-1]))
            if np.any(inside):
                result[left[inside]] = layer.sample(xx[inside], yy[inside], field)
            left = left[~inside]
            if not len(left):
                break
        if len(left):
            raise ValueError("Ground query outside the EA study crop")
        return float(result[0]) if x.ndim == 0 else result.reshape(x.shape)

    def height(self, x, y):
        """Finished height of the exact rendered triangle, in metres."""
        return self._lookup(x, y, self.xyz[:, 2])

    def cover(self, x, y):
        """Available sward, from bare earth at zero to undisturbed grass at one."""
        return self._lookup(x, y, self._cover)

    def _shape(self, x, y):
        """Apply local earthworks and wear to the measured slopes."""
        z = _sample(self.dtm, x, y)
        grade = _filter(self.dtm, 6)
        local = _sample(grade, x, y)
        occupied = 1.-_smooth(0., 5., _box(x, y, (-23., 3., -19., 39.)))
        z = _mix(z, local, .79*occupied)

        # Grazed turf, humps and worked soil live at different spatial scales.
        pasture = _noise(x, y, 37.5, 11)
        patch = _noise(x, y, 5.4, 2)
        hummock = _noise(x, y, 1.37, 7)
        scuff = _noise(x+.085*hummock, y, .37, 16)
        crumb = _noise(x, y+.041*scuff, .125, 9)
        grit = _noise(x, y, .064, 5)
        relief = _strip(x+12., 33., 55.)*_strip(y-10., 30., 52.)
        z += relief*(.041*hummock+.022*scuff+.009*crumb+.004*grit)

        # The existing gradient is preserved beyond the two shoulders. Through
        # the holding the west wheel climbs towards the gate, the east wheel
        # drains towards the green. Both beds share the same wandering axle.
        longitudinal = _strip(y-9.7, 75., 115.)
        d = x-self.lane_x(y)
        station = np.arange(-130., 151.)
        line = _sample(grade, self.lane_x(station), station)
        kernel = np.array([1., 2., 3., 4., 5., 4., 3., 2., 1.])/25.
        road = np.interp(y, station, np.convolve(np.pad(line, 4, mode="edge"), kernel, "valid"))
        t = y-9.7
        gate = self.gate_z+.03125*t+.0000625*t*t
        road = _mix(road, gate-.174, _strip(t, 21., 43.))
        track, gap = axle(d, y, hummock)
        streak = _streak(track*9., y*.84, 4)
        scrape = _streak(track*14.+.18*streak, y*3.2, 13)
        # Use one wandering axle. Dry infill and displaced earth interrupt
        # each of its grooves separately. An older pass has softer edges.
        fill = _smooth(-.33,.64,.73*_streak(track*.86,y*.29,17)+
                       .42*scuff+.29*hummock+.17*grit)
        drift = .219*_streak(y*.067, y*.106, 25)+.058*scuff
        old = _bell(abs(track-drift)-.73,.161+.023*streak)
        cut = _bell(gap-.015*scrape, .118+.016*hummock+.017*scrape)
        rut = cut*(1.-.88*fill)
        tread = _bell(gap, .208+.034*streak)*(1.-.61*fill)+.34*old
        rolled = _bell(abs(gap)-.191, .074+.014*scuff)*(1.-.86*fill)
        hooves = _bell(track-.061*hummock, .274)
        bed = _strip(d+.082*scuff, 1.18, 1.86)*longitudinal
        gutter = _bell(d-1.76-.05*hummock, .29)*longitudinal
        verge = _bell(abs(d)-2.13, .51)*longitudinal
        lane = (road-.042*d-.017*np.minimum(d*d, 5.)+.054*verge
                -.055*gutter-.016*hooves-.005*old
                -(.045+.008*hummock+.006*scrape)*rut-.014*tread+.011*rolled
                +.008*scuff+.004*crumb+.002*grit+.003*scrape)
        z = _mix(z, lane, longitudinal*_strip(d, 1.92, 4.55))

        # Short parallel passages reach the croft without crossing a building.
        # Only this holding has the proposed barn and planted garth.
        worn = bed.copy()
        compact = bed*(.65*tread+.17)
        yard = np.zeros_like(x)
        wheel = np.zeros_like(x)
        for offset, floor, gate_z in ((0., 0., -.8), (-20., -.5, -1.4), (20., .65, -.15)):
            v = y-9.7-offset
            path = yard_track(x, y, offset, hummock)
            reach = _smooth(-24., -17., x)*_smooth(2.4, .5, x)
            wheel = np.maximum(wheel, _bell(abs(path)-.75, .175)*reach)
            passage = _strip(path+.12*scuff, 1.56, 2.49)*reach
            # Keep a bare turning apron through the hinge sweep and onto
            # the lane. The wear broadens as the traffic turns either way.
            apron = _strip(v, 2.1, 2.67)*_strip(x+.48, 1.65, 3.1)
            passage = np.maximum(passage, apron)
            compact = np.maximum(compact, passage)
            worn = np.maximum(worn, passage)
            # Slightly convex work surface falling east through the gate.
            centre = floor-.153+.018*v-.010*(x+11.)
            platform = _mix(centre, gate_z+.020*v, _smooth(-10., .70, x))
            transition = _smooth(-23., -17., x)*_smooth(1.8, -.2, x)
            transition *= _strip(v, 2.04 if offset == 0 else 1.42, 4.9)
            z = _mix(z, platform+.011*scuff+.006*crumb+.003*grit, transition)
            if offset == 0.:
                yard = _strip(v+.11*scuff, 2.72, 3.45)*_smooth(-22., -17.3, x)*_smooth(1., -3., x)
                worn = np.maximum(worn, yard)
        # A softer path bends behind the stack and around the north end of
        # the garth. A second tread reaches the garden opening on its east.
        bend = 9.72+4.76*_smooth(-18.2, -24.7, x)+.26*np.sin(.49*x)
        croft = _strip(y-bend-.14*scuff, .48, 1.31)*_strip(x+30., 11., 16.)
        spur = _strip(y-9.88-.12*scuff, .72, 1.41)*_strip(x+21., 2.3, 4.3)
        garden = _smooth(1.14, .41, _box(x, y, GARTH))
        bedrock = _smooth(3., 0., _box(x, y, GARTH))
        z = _mix(z, local+.017*scuff+.012*crumb+.004*grit, bedrock)
        fuel = _smooth(.83, .17, _box(x, y, (-22.3, -19.2, 12.5, 15.2)))
        crop = _smooth(.57, .08, _box(x, y, (-18.6, -15.2, 6.6, 7.7)))
        north_work = _smooth(.97, .39, _box(x, y, (-15.1, -11.7, 30.9, 32.75)))
        south_work = _smooth(.92, .36, _box(x, y, (-7.2, -4.8, -8.4, -7.43)))
        worn = np.maximum.reduce((worn, croft, spur, garden, fuel, crop, north_work, south_work))
        foot = np.maximum(croft, spur)
        z -= .022*foot+.021*wheel

        # The upslope interception run bends around the house and runs into
        # the croft path. Avoid a level retaining shelf behind the whole plot.
        inlet = _bell(x+19.51+.10*hummock, .27)*_strip(y-16.6, 2.9, 4.8)
        z -= .064*inlet
        # Short banks along the frontage leave the three gates free.
        opening = np.minimum.reduce([abs(y-y0) for y0 in (-10.3, 9.7, 29.7)])
        bank = _bell(x+.21+.043*scuff, .38)*_smooth(2.12, 2.94, opening)*_strip(y-10., 27., 31.)
        z += bank*(.118+.042*hummock+.018*scuff)

        # Lay the floors last. On the downhill ends alone the apron may run
        # almost four metres, keeping the chalk toe below the wall sill.
        floor_area = np.zeros_like(x)
        apron = np.zeros_like(x)
        for x0, x1, y0, y1, level, door in (*HOUSES, BARN):
            box = (x0, x1, y0, y1)
            dist = _box(x, y, box)
            dx = np.maximum.reduce(((x0-x)/2.6, (x-x1)/3.88, np.zeros_like(x)))
            dy = np.maximum.reduce(((y0-y)/2.50, (y-y1)/2.50, np.zeros_like(y)))
            edge = 1.-_smooth(.01, 1., np.hypot(dx, dy))
            lip = _smooth(0., .94, dist)
            z = _mix(z, level+lip*(-.071+.009*scuff+.005*crumb), edge)
            z = np.where(dist <= 0., level, z)
            floor_area = np.maximum(floor_area, 1.-_smooth(.035, .23, dist))
            apron = np.maximum(apron, _smooth(.84, .23, dist+.06*scuff))
            approach = _strip(x-door-.10*scuff, .81, 1.22)*_strip(y-y0+1.65, 1.93, 2.93)
            foot = np.maximum(foot, approach)
        thresh = _strip(x+12.-.09*scuff, 1.32, 1.88)*_strip(y-8., 1.63, 3.3)
        foot = np.maximum(foot, thresh)
        # A short, level centre is the gate datum. Blend out towards each post.
        for yy, zz in ((9.7, self.gate_z), (-10.3, -1.40), (29.7, -.15)):
            use = _strip(x, .06, 1.16)*_strip(y-yy, .30, 1.97)
            z = _mix(z, zz, use)

        worn = np.maximum.reduce((worn, apron, floor_area, foot))
        # Keep the parked cart's actual support points. Wear on its turn
        # towards the gate affects the soil and root mat only.
        parked = np.zeros_like(worn)
        near = (x > -9.4) & (x < -1.25) & (y > -15.24) & (y < -8.71)
        station, cross = cart_path.project(x[near], y[near])
        reach = _smooth(-.49, .02, station)*_smooth(.89, -.17, station-cart_path.LENGTH)
        gap = abs(cross)-.5*cart_path.TRACK
        parked[near] = _bell(gap, .204)*reach
        turn = _smooth(.88, -.13, _box(x, y, (-10.3, -5.5, -14.8, -12.3))+.23*scuff)
        worn = np.maximum.reduce((worn, .85*turn, parked))
        wheel = np.maximum(wheel, parked)
        cover = np.clip((1.-worn)*(.88+.12*patch+.24*hummock+.23*scuff+.13*crumb), 0., 1.)
        # Local scuffs run with the direction of passage, with a darker
        # pressed centre and two lightly thrown-up chalk lips to either side.
        dry = _smooth(-.91, .97, .52*pasture+.25*patch+.27*hummock+.13*scuff)
        fine = _smooth(.18, .81, .68*crumb+.52*grit+.33*scuff)
        scar = _streak((y-.1*hummock)*9., x*1.46, 14)
        lime = np.clip((.39+.12*streak+.076*scrape+.063*hummock+.035*grit+
                        .23*rolled+(.32*fill-.09)*tread-.12*hooves)*bed+
                       (.13+.103*scar+.039*crumb)*compact*(1.-bed)+
                       .085*verge+.049*foot+.064*yard+.09*apron*fine, 0., 1.)
        pressed = np.clip((.42*rut+.095*tread+.10*hooves)*bed+
                          .35*gutter+.49*wheel+.15*inlet, 0., 1.)
        damp = np.clip((.21*rut*bed+.23*gutter+.155*wheel+.11*inlet)*
                       (.85-.23*dry+.22*hummock+.10*scrape), 0., 1.)
        turf = _tint((.068, .107, .029), (.163, .151, .049), dry)
        turf = _tint(turf, (.088, .126, .031), .21+.14*scuff)
        soil = _tint((.147, .101, .060), (.235, .170, .104), dry)
        soil = _tint(soil, (.353, .298, .209), lime)
        soil = _tint(soil, (.114, .080, .047), pressed)
        soil = _tint(soil, (.081, .052, .031), damp)
        soil = _tint(soil, (.137, .079, .040), garden*.84)
        interior = _tint((.161, .101, .058), (.313, .230, .139),
                         _smooth(-.69, .70, .62*hummock+.48*scuff+.18*crumb))
        soil = _tint(soil, interior, floor_area)
        colour = _tint(soil, turf, 1.-worn)
        colour *= (1.+.026*patch+.035*hummock+.046*scuff+.072*crumb+.061*grit+.061*fine)[:, None]
        gloss = .008+.009*worn+.022*damp+.004*compact+.007*pressed
        rough = .845-.119*worn-.083*pressed-.165*damp+.046*crumb+.024*scuff
        surface = np.column_stack((np.clip(colour, .006, .85), gloss, np.clip(rough, .35, .955)))
        return z, cover, surface.astype(np.float32), (1.-worn).astype(np.float32)

    def make(self):
        from aperture_craft import Group
        group = Group(self.mesh_name)
        group.points.append(self.xyz)
        group.colours.append(self.surface)
        group.faces.append(self.triangles)
        group.first = len(self.xyz)
        return group.object()
