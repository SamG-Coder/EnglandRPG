"""September field surfaces above Wharram Percy, in local metres east/north/up.

W1 fig. 106 and W7 guide the extent and grain of the open fields. The strip
layout, grazing, harvest and stook positions are interpretations. See
docs/engineering/holding/fields.md. Elevations © Environment Agency 2022,
OGL v3.0. The surface and placement functions need only NumPy.
"""
import numpy as np

from holding_dale_relief import sculpt
from holding_ground import _filter
import holding_railway
from holding_routes import (BANK_PATH, ROAD, WATER, Routed, _Ring, _SHORE, _bell,
                            _blend, _box, _distance, _noise, _shore_distance,
                            _smooth, _survey, _tint)


TAU = 2.*np.pi


def _limits(x, y):
    """Working limits of the broad upland blocks, positive on the arable."""
    # Clear the back of the settlement crofts, the steep lower slopes and
    # the hollow of Drue Dale. Leave a continuous verged way to Birdsall.
    back = np.interp(y, [-375., -235., -172., -105., 50., 120., 265.],
                     [-227., -218., -214., -190., -179., -182., -165.])
    lip = np.interp(x, [-376., -302., -260., -226., -180.],
                    [-362., -337., -310., -282., -262.])
    way = 128.+.171*(x+179.)+5.*np.sin((x+151.)/62.)
    west = np.minimum(back-x, y-lip)
    # The shoulder of the eastern field turns around the dale head. Do
    # not extend strips down its steep flanks or across the spring valley.
    brow = np.interp(x, [25., 72., 118., 161., 185., 207., 264., 323.],
                     [-302., -230., -198., -173., -166., -171., -202., -257.])
    toe = np.interp(y, [-534., -419., -338., -275., -190.],
                    [32., 40., 52., 70., 116.])
    east = np.minimum(x-toe, brow-y)
    # Only the corner of the next block fits on the far side of Drue Dale.
    south = np.minimum(-170.-x, -467.+.13*(x+222.)-y)
    return west, east, south, way


def _refine(pitch, x, y):
    if pitch <= .25:
        # A narrow collar along the banks and a broader shelf at the
        # northern end where the eye can follow the exposed wet chalk.
        n, w, e = _SHORE[::-1].T
        d = np.minimum(abs(x-np.interp(y, n, w)), abs(x-np.interp(y, n, e)))
        d = np.minimum(d, np.hypot(x+51.4, y+290.3))
        d = np.minimum(d, np.hypot(x+71., y+420.))
        close = np.where(y > -320., 3.1, 1.85)
        collar = close if pitch == .125 else close+3.4
        return (d < collar) & (y < -283.) & (y > -424.)
    if pitch == .5:
        pond = ((x > -119.) & (x < 109.) & (y > -391.) & (y < -162.) &
                ((x > -23.) | (y < -275.) | (x < -91.)))
        along, across = (x+y)*.70710678, (x-y)*.70710678
        bank = ((along > -142.) & (along < 94.) & (x > 16.) &
                (across > 139.) & (across < 227.))
        return pond | bank
    if pitch == 1.:
        # Leave even the unsown corner between nave and southern wall at
        # its old resolution. Re-splitting a transition fan can swap its
        # interpolation diagonal despite preserving the corner heights.
        yard = (x >= -96.) & (x <= -19.) & (y >= -276.) & (y <= -189.)
        return (x > -288.) & (x < 245.) & (y > -443.) & (y < 165.) & ~yard
    if pitch == 2.:
        return (x > -360.) & (x < 304.) & (y < 248.) & (y > -512.)
    return (x > -368.) & (x < 312.) & (y < 256.) & (y > -520.)


_REFINEMENT = {
    .125: ((-90., 18., -426., 26.), _refine),
    .25: ((-98., 20., -434., 48.), _refine),
    .50: ((-132., 236., -442., 60.), _refine),
    1.: ((-316., 252., -464., 182.), _refine),
    2.: ((-364., 308., -516., 252.), _refine),
    4.: ((-368., 312., -520., 256.), _refine),
}


def _key(x, y):
    # Coordinates are dyadic, including the stitching vertices.
    return np.rint(16.*(x+376.)).astype("i4")+16384*np.rint(16.*(y+534.)).astype("i4")


def _retile(target, source, refinement):
    """Keep every common sample bit for bit. Subdivide existing surfaces."""
    points, faces = [], []
    previous, start = None, 0
    target.levels = []
    for level in source.base.levels:
        previous = _Ring(level, previous, points, faces, start, refinement)
        target.levels.append(previous)
        start = previous.end
    del previous.ids, previous.full
    target.triangles = np.concatenate(faces)
    x, y = np.concatenate(points).T
    old = _key(*source.xyz[:, :2].T)
    new = _key(x, y)
    order = np.argsort(old)
    gather = order[np.minimum(np.searchsorted(old[order], new), len(old)-1)]
    missing = np.flatnonzero(new != old[gather])
    xx, yy = x[missing], y[missing]

    def lift(field):
        result = field[gather]
        result[missing] = source._lookup(xx, yy, field)
        return result

    target._cover = lift(source._cover)
    target.surface = np.column_stack([lift(k) for k in source.surface.T])
    target.sward = lift(source.sward)
    for name in ("_cut", "_arable"):
        if name in vars(source):
            setattr(target, name, lift(getattr(source, name)))
    return x, y, lift(source.xyz[:, 2])


def _ridges(x, y, west, east, way):
    """Distance across a bowed ridge run and distance along its length."""
    # West of the village the plough turns before the way and starts again
    # at a different bearing on its northern side. The southeast furlongs
    # meet at a grassed baulk. Change grain there, without a hedge line.
    north = y > way
    w = west > 0.
    e = east > 0.
    turn = .59*x-.808*(y+438.)-3.+4.*np.sin((x-110.)/73.)
    outer = e & (turn > 0.)
    across = np.where(north, .93*x-.35*y+2., x-.108*y+5.2*np.sin((y+47.)/76.))
    along = np.where(north, .35*x+.93*y, .108*x+y)
    across = np.where(e, .733*x+.68*y+3.6*np.sin((y-x)/65.), across)
    along = np.where(e, .68*x-.733*y, along)
    across = np.where(outer, .632*x-.775*y+2.7*np.sin((x+y)/53.), across)
    along = np.where(outer, .775*x+.632*y, along)
    across = np.where(~(w | e), .99*x+.136*y, across)
    along = np.where(~(w | e), .99*y-.136*x, along)
    pitch = np.where(w, np.where(north, 10.5, 9.6), np.where(outer, 11.4, 9.8))
    cross = (across+1.31*np.sin(across/24.+.4)+.59*np.sin(along/27.)+
             .84*_noise(across/28., along/51., 71))
    phase = cross/pitch
    # A broad crown drains into a shallower, narrower hollow. Taking a
    # second harmonic off the cosine narrows only the furrow floor.
    wave = np.cos(TAU*phase)
    profile = .78*wave-.22*(2.*wave*wave-1.)
    baulk = np.where(e, abs(turn)-1.7, np.where(w, abs(way-y)-4.1, 100.))
    raised = np.where(e, _bell(turn, 2.2), np.where(w, _bell(abs(way-y)-3.6, 1.8), 0.))
    return phase, along, profile, baulk, raised, north, outer


def _grazing(x, y, z, slope, pocket):
    # Slope and local concavity distinguish exposed chalk, rough grass
    # and greener bottoms. These are albedo changes, never light or shade.
    u, v = .81*x+.586*y, .81*y-.586*x
    broad = _noise(u/45., v/29., 51)
    run = _noise(u/13.8, v/7.6, 52)
    clump = _noise(u/3.4, v/2.9, 53)
    # Short dry runs follow the contour, with local interruptions where
    # the ground turns. Dry grass still carries the turf normal map.
    lay = _noise((u+3.2*run)/13.4, .54*z+.079*v+.31*run, 54)
    straw = _smooth(-.18, .83, .63*lay+.43*run+.29*clump+.19*broad-.14*pocket)
    dry = _smooth(-.9, .87, .54*broad+.26*run+.28*lay+.24*clump+.24*slope-.28*pocket)
    wet = _smooth(-5., -16., z)*_smooth(.24, .045, slope)*(.63+.2*run+.13*clump)
    # Reserve exposed soil for broken, convex shoulders. A uniform steep
    # slope by itself is insufficient evidence for bare ground.
    chalk = _smooth(.21, .51, slope)*_smooth(-.02, .83, .41*run+.37*clump-.56*pocket+.32*lay)
    # The crofts fan out from West Row. Their low banks retain a thin
    # rougher strip beside closely grazed, occasionally cut sward.
    north = y+.125*x+1.42*np.sin(x/29.)+.013*x*np.sin(y/39.)
    seam = np.interp(north, [-325., -211., -140., -96., -36., 72.],
                     [-12., -8., -4., -3., 1., 4.])
    unit = (north-seam)/20.4
    in_croft = (_smooth(-32., -61., x)*_smooth(-202., -159., x)*
                _smooth(111., 81., y)*_smooth(-279., -256., y))
    bank = _bell((unit+.5) % 1.-.5, .104)*in_croft
    pressure = (.61*np.cos(np.floor(unit)*2.24)+.28*run)*in_croft
    # The northern meadow edge instead carries slight east-west runs.
    meadow = _smooth(179., 206., y)*_smooth(-174., -146., x)*_smooth(175., 144., x)
    meadow_run = .5+.5*np.cos((y-.102*x+.87*np.sin(x/27.))*TAU/11.6)
    colour = _tint((.040, .079, .018), (.170, .158, .050), dry)
    colour = _tint(colour, (.233, .197, .098), .59*straw)
    colour = _tint(colour, (.040, .084, .021), wet)
    colour = _tint(colour, (.211, .194, .132), .62*chalk)
    colour = _tint(colour, (.126, .153, .038), meadow*(.47+.21*meadow_run))
    colour = _tint(colour, (.053, .077, .016), .72*bank)
    colour *= (1.+.17*pressure+.078*clump+.047*run+.056*lay)[:, None]
    return colour, 1.-.27*chalk


def _outside(x, y):
    # None of the active tofts, east-west entrances, churchyard, spring
    # margins, roads or footpaths receive an additional material layer.
    road = np.full_like(x, 100.)
    near = (x > -117.) & (x < 35.) & (y < 49.) & (y > -317.)
    road[near] = _distance(x[near], y[near], ROAD)
    keep = np.minimum.reduce((
        _box(x, y, -45., 18., -27., 46.),
        _box(x, y, -91., -16., -279., -186.),
        _box(x, y, -89., -27., -434., -276.),
        road-9.,
        abs(x-2.9)-5.+np.maximum(0., y-104.)+np.maximum(0., -30.-y)))
    east_toe = _smooth(-21., -16., x)*_smooth(-181., -200., y)
    return np.maximum(_smooth(3., 17., keep), east_toe)


def _shore_metric(x, y):
    """True perpendicular distance to the closed survey-based profile."""
    north, west, east = _SHORE.T
    outline = np.column_stack((np.r_[west, east[::-1], west[0]],
                               np.r_[north, north[::-1], north[0]]))
    a, b = outline[:-1], outline[1:]
    edge = b-a
    length = np.sum(edge*edge, 1)
    # Near the end of the pond a bank can cross many metres east in a
    # metre north. A horizontal width there produces a sawtoothed face.
    # Test just the line segments within reach of each 2 m square.
    xy = np.column_stack((x, y))
    cell = 1024*np.floor(y*.5)+np.floor(x*.5)
    order = np.argsort(cell)
    boundary = np.flatnonzero(np.diff(cell[order]))+1
    result = np.full(len(x), 5.)
    for ids in np.split(order, boundary):
        if not len(ids):
            continue
        middle = np.floor(xy[ids[0]]*.5)*2.+1.
        close = np.flatnonzero(np.sum((a-middle)**2, 1) < 6.25**2)
        if not len(close):
            continue
        dx = x[ids, None]-a[close, 0]
        dy = y[ids, None]-a[close, 1]
        u, v = edge[close].T
        t = np.clip((dx*u+dy*v)/length[close], 0., 1.)
        result[ids] = np.sqrt(np.min((dx-u*t)**2+(dy-v*t)**2, 1))
    return np.copysign(result, _shore_distance(x, y))


def _banks(g, x, y, z):
    ids = np.flatnonzero((x > -83.) & (x < -26.) & (y > -427.) & (y < -284.))
    u, v = x[ids], y[ids]
    distance = _shore_metric(u, v)
    safe = np.minimum(_distance(u, v, BANK_PATH), _distance(u, v, ROAD[-6:]))
    influence = _smooth(3.2, 1.02, abs(distance))*_smooth(1.2, 2.5, safe)
    # A tilted silty shelf, gentle worn toe and weathered chalk rise into
    # the existing upland. Blend back to the original deeper bed as well
    # as to the existing landing. The water level and polygon are fixed.
    lean = _noise(u/3.9, v/2.6, 104)
    tuft = _noise((u+v)/1.14, (v-u)/1.14, 106)
    clod = _noise((v-.6*u)/.39, (u+.6*v)/.39, 108)
    d = distance+.083*tuft+.035*clod+.043*lean
    depth = np.maximum(-d, 0.)
    dry = np.maximum(d, 0.)
    relief = (.285+.014*tuft+.032*lean)
    bed = WATER+relief*((1.-np.exp(-dry*.33))/.33-(1.-np.exp(-depth*.31))/.31)
    bed += .006*clod+.008*tuft+.012*lean
    z[ids] = _blend(z[ids], bed, influence)
    stain = _smooth(.32, -.16, d)
    mud = _tint((.114, .079, .042), (.058, .060, .030), stain)
    lime = _smooth(.24, .82, d)*_smooth(-.56, .76, .85*tuft+.51*lean+.38*clod)
    soil = _tint(mud, (.30, .261, .174), .72*lime)
    turf = _tint((.047, .091, .020), (.142, .141, .043), .5+.23*lean+.19*tuft)
    live = _smooth(.12, 1.12, d+.095*clod+.17*tuft)
    colour = _tint(soil, turf, live)*(1.+.033*lean+.057*tuft+.053*clod)[:, None]
    surface = np.column_stack((colour, .009+.031*stain, .79-.21*stain+.053*clod))
    g.surface[ids] = _tint(g.surface[ids], surface, influence)
    g._cover[ids] = _blend(g._cover[ids], live*_smooth(.26, 1.15, d), influence)
    g.sward[ids] = _blend(g.sward[ids], live, influence)


class Fields(Routed):
    """A new surface. The supplied Routed ground remains usable unchanged."""

    def __init__(self, source):
        if not isinstance(source, Routed) or isinstance(source, Fields):
            raise ValueError("Apply fields once to the routed ground")
        self.__dict__.update(vars(source))
        x, y, z = _retile(self, source, _REFINEMENT)
        self._arable = np.zeros(len(x), "f")
        self._cut = np.zeros(len(x), "f")
        before = z.copy()
        self._land(x, y, z)
        _banks(self, x, y, z)
        for layer, old in zip(self.levels, source.levels):
            # A source centre was rounded to float after interpolation.
            # Recomputing it from rounded corners can change a millimetre
            # quantisation tie in the native walking grid.
            q, centre = layer.diagonal, layer.centre
            matched = np.isin(_key(x[centre], y[centre]),
                              _key(*source.xyz[old.centre, :2].T))
            changed = ~matched | (z[q] != before[q]).any(1) | (z[centre] != before[centre])
            if layer.step != 8.:
                z[centre[changed]] = z[q[changed]].mean(1)
            active = changed | (_outside(x[centre], y[centre]) > 0.)
            for field in (self._cover, self.surface, self.sward, self._arable, self._cut):
                field[centre[active]] = field[q[active]].mean(1)
        self.xyz = np.column_stack((x, y, z)).astype("f")

    def arable(self, x, y):
        """0 for pasture and settlement, 1 inside a working strip."""
        return self._lookup(x, y, self._arable)

    def cut(self, x, y):
        """Portion in the recently cut cereal portion of the scenario."""
        return self._lookup(x, y, self._cut)

    def _land(self, xx, yy, zz):
        # Exclude the large, densely sampled central holding up front.
        ids = np.flatnonzero((xx < -48.) | (xx > 21.) | (yy < -30.) | (yy > 49.))
        # Sample the survey again where the old silhouette had 4 and 8 m
        # intervals. Simply subdividing the planar faces preserves facets.
        # Keep the measured atlas unchanged. The interpreted valley must
        # drive height, exposure and the location of grazing together.
        y, x = np.ogrid[:self.dtm.shape[0], :self.dtm.shape[1]]
        survey = holding_railway.correct(
            x-376., 265.-y, self.dtm, lambda a, b: _survey(self.dtm, a, b))
        grade = _filter(survey, 5)
        close = _filter(survey, 1)
        for start in range(0, len(ids), 98304):
            self._plot(xx, yy, zz, ids[start:start+98304], grade, close)
        sculpt(grade, xx, yy, zz)

    def _plot(self, xx, yy, zz, ids, grade, close):
        x, y = xx[ids], yy[ids]
        strength = _outside(x, y)
        keep = strength > 0.
        ids, x, y, strength = ids[keep], x[keep], y[keep], strength[keep]
        z = zz[ids].astype(float)
        # Outside the prepared yards use the new metre samples, including
        # the former two- and four-metre cells along the western crofts.
        conserve = _box(x, y, -48., 21., -30., 49.)
        coarse = _smooth(0., 12., _box(x, y, -118., 42., -162., 55.))
        bank = _box(x, y, -86., -30., -428., -287.)
        free = strength*_smooth(0., 12., conserve)*_smooth(1., 8., bank)
        target = _blend(_survey(close, x, y), _survey(grade, x, y), coarse)
        z = _blend(z, target, free)
        zz[ids] = z
        a, b = _survey(close, x-5., y), _survey(close, x+5., y)
        c, d = _survey(close, x, y-5.), _survey(close, x, y+5.)
        slope = .1*np.hypot(a-b, c-d)
        pocket = np.clip(.9*(a+b+c+d)-3.6*_survey(close, x, y), -1., 1.)
        pasture, mat = _grazing(x, y, z, slope, pocket)
        west, east, south, way = _limits(x, y)
        edge = np.maximum.reduce((west, east, south))
        phase, along, profile, baulk, raised, north, outer = _ridges(x, y, west, east, way)
        # Furlong-wide land use with smaller differences between bundles
        # of strips. End wear and seedling growth break up long colour runs.
        strip = np.floor(phase+.5)
        lot = np.floor((strip+.28*np.sin(strip*.48))/3.65)
        patch = _noise(phase/1.7, along/22., 76)
        fleck = _noise(phase/.55, along/5.3, 48)
        scatter = np.sin(strip*1.513)+.45*np.sin(strip*2.578)
        grain = np.sin(lot*2.231+.5)+.18*scatter
        usable = _smooth(.224, .13, slope)
        boundary = np.minimum(edge+1.3*patch, baulk+.56*fleck)
        field = usable*_smooth(.3, 4.4, boundary)
        headland = usable*_smooth(-3.8, .5, boundary)*_smooth(10., 1., boundary)
        cropped = ((west > 0.) & ~north) | ((east > 0.) & ~outer)
        cropped |= (south > 0.)
        aftermath = _smooth(.04, .85, .37+.31*patch+.21*fleck+.12*scatter)
        # The same scarred soil and root mat maps used by the holding take
        # on a straw colour on the harvested crowns and darker earth below.
        straw = _tint((.203, .121, .039), (.351, .249, .094),
                      np.clip(.52+.34*grain+.12*patch+.05*fleck, 0., 1.))
        straw = _tint(straw, (.115, .119, .026), .24*aftermath)
        fallow = _tint((.085, .095, .021), (.178, .163, .044),
                       np.clip(.52+.26*grain+.27*patch+.18*fleck, 0., 1.))
        grazing = _tint(fallow, (.052, .084, .018), .44*aftermath)
        ridged = np.where(cropped[:, None], straw, grazing)
        furrow = _smooth(-.13, -.95, profile)
        ridged = _tint(ridged, (.123, .082, .037), furrow*np.where(cropped, .57, .34))
        ridged *= (1.+.073*profile+.038*fleck+.027*scatter)[:, None]
        pasture = _tint(pasture, (.148, .125, .042), .58*headland)
        colour = _tint(pasture, ridged, field)
        result = self.surface[ids]
        result[:, :3] = _tint(result[:, :3], colour, strength)
        result[:, 3] = _blend(result[:, 3], .009+.005*furrow*field, strength)
        result[:, 4] = _blend(result[:, 4], .836+.037*fleck-.063*furrow*field, strength)
        self.surface[ids] = result
        self._arable[ids] = field
        self._cut[ids] = field*cropped
        self._cover[ids] *= 1.-field*np.where(cropped, .995, .58)
        target = _blend(mat-.16*headland,
                        np.where(cropped, .79, .95)-furrow*.43+.036*patch, field)
        self.sward[ids] = _blend(self.sward[ids], np.clip(target, 0., 1.), strength)
        # A shallow crown, green baulk and worn headland. Ease the last
        # coarse cells away from the survey rim to avoid aliased waves.
        rim = np.minimum.reduce((x+360., 301.-x, y+496., 238.-y))
        relief = (profile*(.104+.012*scatter+.016*patch)*field+
                  .071*raised*usable*_smooth(-2., 4., edge)-.018*headland)
        zz[ids] += (_smooth(1., 15., rim)*strength*relief).astype("f")


def apply(ground):
    """Apply to holding_routes.apply(Ground()) before ground.make()."""
    return Fields(ground)


def _stooks(g):
    """Fit a few irregular runs of gathered grain to the harvested crowns."""
    runs = (
        (-194., 15., 1.44, 6),
        (-208., -88., 1.52, 5),
        (-230., -188., 1.45, 5),
        (-244., -266., 1.41, 4),
        (-270., -506., 1.68, 3),
        (94., -257., -.79, 5),
        (132., -239., -.87, 4),
    )
    return _rows(g, runs, 13680929)


def gathering(g):
    """Additional runs on selected crowns of the east field."""
    return _rows(g, (
        (117., -251., -.78, 5),
        (138., -258., -.83, 4),
        (144., -211., -.84, 4),
        (169., -219., -.91, 7),
        (175., -199., -.85, 3),
        (219., -204., -.81, 5),
    ), 13680925)


def _rows(g, runs, seed):
    rng = np.random.default_rng(seed)
    rows = []
    for key, (x, y, angle, count) in enumerate(runs):
        tangent = np.array([np.cos(angle), np.sin(angle)])
        side = np.array([-tangent[1], tangent[0]])
        along = np.r_[0., np.cumsum(rng.uniform(6.9, 12.6, count-1))]
        along -= along.mean()
        across = np.linspace(-6.2, 6.2, 49)
        test = [x, y]+along[:, None, None]*tangent+across[None, :, None]*side
        xx, yy = test.transpose(2, 0, 1)
        west, east, _, way = _limits(xx, yy)
        profile = _ridges(xx, yy, west, east, way)[2]
        cut = g.cut(xx, yy)
        score = profile+.97*cut-.052*abs(across)
        for i, pick in enumerate(np.argmax(score, axis=1)):
            if cut[i, pick] > .81:
                centre = test[i, pick]+side*rng.uniform(-.38, .38)
                rows.append((key, centre, angle+rng.uniform(-.14, .14), 3+(i+key) % 2))
    return rows


def make(ground):
    """Build grain still awaiting cartage, outside the current walking area."""
    from holding_yard_surface import YardGroup, STRAW
    from holding_yard_work import bundle
    from holding_yard_forms import rod, STRAW as GOLD, UP

    if not isinstance(ground, Fields):
        raise ValueError("Stook placement requires the field surface")
    rng = np.random.default_rng(13680930)
    work = _stooks(ground)
    groups = {}
    feet, raised, keys = [], [], []
    # Pairs lean into one another. Keep each cut foot at the actual local
    # grade, including the more sloping eastern plots.
    for i, (run, centre, turn, pairs) in enumerate(work):
        groups.setdefault(run, YardGroup(f"Fields | Grain in stook {run+1:02d}", STRAW))
        axis = np.array([np.cos(turn), np.sin(turn)])
        across = np.array([-axis[1], axis[0]])
        for j in range(pairs):
            shift = j-.5*(pairs-1)
            place = centre+shift*.372*axis
            for sign in (-1., 1.):
                foot = (place+sign*across*rng.uniform(.257, .294)+
                        rng.uniform(-.016, .016)*axis)
                tip = place+sign*across*.025-.041*shift*axis+.018*rng.normal(size=2)
                feet.append(foot)
                raised.append(tip)
                keys.append(run)
    feet, raised = np.asarray(feet), np.asarray(raised)
    z = ground.height(*feet.T)
    for i, (run, foot, tip) in enumerate(zip(keys, feet, raised)):
        p = np.r_[foot, z[i]-.041]
        q = np.r_[tip, z[i]+rng.uniform(1.044, 1.17)]
        bundle(groups[run], p, q, 91+i*7, rng, stalks=12+(i % 3))
    # A few splayed loose pieces at each foot. Sample both endpoints so
    # that no stalk hangs above a furrow.
    a = feet+rng.normal(0., .145, feet.shape)
    b = a+rng.normal(0., .206, feet.shape)
    for j, (run, p, q, z0, z1) in enumerate(zip(
            keys, a, b, ground.height(*a.T), ground.height(*b.T))):
        if np.linalg.norm(p-q) > .092:
            rod(groups[run], np.r_[p, z0-.012], np.r_[q, z1-.011],
                .0023, GOLD*rng.uniform(.68, 1.09), key=j,
                end=.0013, bow=UP*rng.uniform(.017, .037))
    for group in groups.values():
        group.object()
    print("FIELDS", len(work), "stooks,", len(feet), "tied sheaves")
    return []


def patch_library(ground, limit=8000):
    """Make named local prototypes for an instance-aware native packer.

    Each object maps to [x, y, z, yaw radians, scale, dz/dx, dz/dy] rows.
    Rotate and scale XY first. Shear local height along those transformed
    horizontal displacements in world axes, then add the XYZ anchor.
    """
    from holding_field_patches import build
    return build(ground, limit)
