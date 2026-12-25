"""Weathering coat of long straw on sloping, hipped and repaired roofs."""
import numpy as np

from aperture_craft import TAU, colour, cos, mix, noise, ramp, sin
from holding_build_maps import SPEC
from holding_build_parts import Z, fewer, round_of, skin
from holding_church_parts import row

PERIOD = SPEC['straw'][2:4]


def compress(xyz, depth, r, pitch):
    """Press the short folds flat without changing the pitch or the undercoat."""
    height = xyz[0, ..., 2]+r*pitch
    smooth = height.copy()
    # At the scale of a handful the stalks press against their neighbours.
    # Smooth offsets from the rake, including at unequal course spacings.
    # Every layer shares the same correction towards its outer face.
    for _ in range(2):
        smooth[1:-1] += .235*(smooth[2:]+smooth[:-2]-2.*smooth[1:-1])
    smooth[:, 1:-1] += .165*(smooth[:, 2:]+smooth[:, :-2]-2.*smooth[:, 1:-1])
    xyz[..., 2] += (smooth-height)*depth*ramp(r, .121, .418)


def dress(h, x, r, key, eave, depth, xyz, dye):
    """Vary the outer coat in broad handfuls, then split their exposed ends."""
    x, r = np.broadcast_arrays(x[0], r[0])
    key += 273
    age = h.spec.ageing
    wave = noise(x*1.31, r*.979, key)
    pull = noise(x*2.87+.47*wave, r*1.37, key+1)
    tie = noise(x*7.73+.37*pull, r*1.69, key+2)
    throat = noise(x*14.22+.69*tie, r*2.219, key+3)
    hand = noise(2.394*x+.21*wave, r*3.491+.46*tie, key+4)
    # One course laps another. Let the margin wander with each handful,
    # pressing some almost level and leaving others projecting downhill.
    along = r*np.hypot(1., h.pitch)
    track = along*2.26+wave*.284+pull*.221+tie*.126+throat*.089
    lap = track-np.floor(track)
    tip = ramp(lap, .12, .85)*ramp(lap, 1., .896)
    mass = ramp(hand+.36*pull+.417*throat, -.671, .571)
    ply = tip*(.292+1.094*mass)
    trough = ramp(tie+.48*throat+.213*hand, -.35, -.914)
    strand = noise(x*14.52+.772*pull, along*3.217, key+5)
    # Greying and washed channels develop differently at each exposure.
    soak = noise(x*1.791+.247*pull, along*.76, key+6)
    old = ramp(soak-.283*hand+.26*strand, .064, .831)*(.4+.6*age)
    growth = ramp(soak+.429*tie-.29*throat, .54, 1.05)*age
    # Vary the angle and size of a small area of recently worked straw.
    anchor = .298+.37*(.5+.5*sin(key*.944))
    centre = x.min()+anchor*(x.max()-x.min())
    edge = abs(x-centre+.198*wave+.073*throat)
    width = .757+.313*cos(key*1.322)
    patch = ramp(edge, width+.217, width-.089)
    patch *= ramp(r+.186*hand+.057*tie, eave*.342, eave*.531)
    patch *= ramp(r+.171*pull, eave*.965, eave*.846)
    patch *= ramp(age, 1.36, .227)
    raised = .021*pull+.013*tie+.005*throat+.017*ply
    raised += .004*strand+.019*wave-.014*old-.011*trough+.044*patch
    # Protect the ridge seating and the line of the exterior cut.
    influence = ramp(r, .121, .541)*(.544+.456*ramp(r, eave, eave-.427))
    xyz[..., 2] += raised*influence*ramp(depth, .28, 1.)
    compress(xyz, depth, r, h.pitch)
    # Keep coarse weather patches and repairs, but leave fine variation
    # to the shared texture so it follows the actual direction of laying.
    straw = mix(h.spec.straw, [.155, .126, .091], .59*age)
    exposed = mix(dye[0], straw, .231)
    exposed = mix(exposed, [.133, .112, .085], .517*old)
    exposed = mix(exposed, [.099, .091, .042], .429*growth)
    exposed = mix(exposed, [.397, .273, .128], .731*patch)
    gain = 1.+.089*pull+.086*hand+.091*strand+.072*tip-.158*trough-.239*old
    dye[:] = mix(dye, colour(exposed, gain), ramp(depth, .899, 1.))


def _sprays(g, base, path, width, thickness, rng, *, pressed=False):
    """A short pressed tuft or split stem, rooted under the coat at one end."""
    count = len(path)
    if not count:
        return
    axis = path[:, -1]-path[:, 0]
    length = np.linalg.norm(axis, axis=1)
    axis /= length[:, None]
    # Short projections cover a changing slope. Limit the inner stations
    # to their own part of the overall chord so a kink cannot turn inside out.
    step = np.einsum("ijk, ik->ij", path[:, 1:3]-path[:, :1], axis)/length[:, None]
    delta = np.clip(step, [.18, .631], [.559, .823])-step
    path[:, 1:3] += (delta*length[:, None])[:, :, None]*axis[:, None, :]
    side = np.cross(Z, axis)
    side /= np.linalg.norm(side, axis=1)[:, None]
    up = np.cross(axis, side)
    # Keep the cross sections parallel across a slight kink. The upper
    # fibres spread apart and break at unequal lengths by the open end.
    sides = 7 if round_of(6) == 6 else 4
    a = TAU*np.arange(sides)/sides
    s = cos(a)[None, None, :, None]
    t = sin(a)[None, None, :, None]
    x = width[:, None, None, None]*side[:, None, None, :]
    z = thickness[:, None, None, None]*up[:, None, None, :]
    if pressed:
        spread = np.array([.69, 1., .688, .171])
        fold = np.array([.88, 1., .713, .282])
        split = np.minimum(.97*width, .092*length)
    else:
        spread = np.array([.75, 1., .717, .191])
        fold = np.array([.826, .938, .826, .283])
        split = np.minimum(.0037, .73*width)
    jitter = rng.uniform(.839, 1.139, (count, 1, len(a), 1))
    rings = path[:, :, None, :]+jitter*(x*s*spread[None, :, None, None]+
                                      z*t*fold[None, :, None, None])
    split = split[:, None, None]*rng.uniform(-1., .914, (count, len(a), 1))
    rings[:, -1] += axis[:, None, :]*split
    scale = rng.uniform(.617, 1.426, (count, 1, 1))
    veins = rng.uniform(.689, 1.304, (count, 1, len(a)))
    wear = np.array([.74, .879, 1., .903])[None, :, None]
    tone = colour(base[:, None, None, :], scale*veins*wear)
    start = g.first
    row(g, rings, tone, .012, .862)
    # Run V along the actual bend, including the broken tips. Measure U
    # across the pressed section. A quarter-station rotation keeps the
    # chart off the lateral tangent and a small return covers each cap.
    length = np.linalg.norm(np.diff(path, axis=1), axis=2)
    v = np.c_[np.zeros(count), length.cumsum(axis=1)]
    angle = a+TAU/(4*sides)
    u = cos(angle)*spread[None, :, None]*width[:, None, None]
    v = v[:, :, None]+.328*sin(angle)*fold[None, :, None]*thickness[:, None, None]
    v[:, -1] += split[..., 0]
    seed = rng.uniform(0., 1., (count, 1, 2))
    chart = np.stack((u, v), axis=-1)
    end = chart[:, [0, -1]].mean(axis=2)
    uv = np.concatenate((chart.reshape(count, -1, 2), end), axis=1)
    g.layout.append((start, (uv/PERIOD+seed).reshape(-1, 2)))


def tufts(h, key, xline, rline, xyz, dye, vent=None, end=False):
    """Scatter raised fingers of straw along the actual slope interpolation."""
    from holding_build_roof import sample
    rng = np.random.default_rng(key+4337)
    # Measure the plan area once. This also handles a tapering hip.
    a = xyz[1:, :-1]-xyz[:-1, :-1]
    b = xyz[:-1, 1:]-xyz[:-1, :-1]
    area = abs(np.cross(a, b)[..., 2]).sum()*np.hypot(1., h.pitch)
    count = int(area*(4.86+h.spec.ageing))
    if not count:
        return
    count = fewer(count)
    x0, x1 = xline[0], xline[-1]
    x = rng.uniform(x0+.128, x1-.128, count)
    eave = rline[-1]
    r = rng.uniform(.36, eave-.449, count)
    if end:
        # Distribute by surface area on the triangular hip.
        r = np.sqrt(rng.uniform(.36**2, (eave-.449)**2, count))
    if vent is not None:
        keep = (abs(x-vent) > .583) | (r > 1.117)
        x, r = x[keep], r[keep]
    count = len(x)
    n = rng.integers(2, 4, count)
    pair = np.repeat(np.arange(count), n)
    bold = np.zeros(len(pair), bool)
    bold[np.cumsum(n)-n] = True
    size = (len(pair), 1)
    # A handful projects out of the weathering coat. Smaller parted
    # filaments share its root but diverge slightly towards the tips.
    station = x[pair][:, None]+rng.uniform(-.016, .016, size)
    reach = rng.uniform(.109, .294, (count, 1))[pair]*rng.uniform(.821, 1.197, size)
    drift = rng.uniform(-.027, .026, (count, 1))[pair]+rng.uniform(-.019, .022, size)
    fraction = np.array([.0, .477, .801, 1.])
    u = station+drift*fraction
    v = r[pair][:, None]+fraction*reach/np.hypot(1., h.pitch)
    path = sample(xline, rline, xyz, u, v)
    base = sample(xline, rline, dye, u[:, 1], v[:, 1])
    lift = rng.uniform(.005, .016, (count, 1))[pair]*rng.uniform(.713, 1.133, size)
    path[..., 2] += lift*np.array([.0, .326, .807, .956])+np.array([-.036, -.007, -.003, -.003])
    width = np.where(bold, rng.uniform(.0024, .0046, len(pair)),
                     rng.uniform(.00153, .00281, len(pair)))
    depth = width*np.where(bold, rng.uniform(.373, .693, len(pair)), .868)
    _sprays(h.group("Laid straw"), base, path, width, depth, rng)


def exposed_length(h, root, length):
    """Trim loose ends to keep the walking line clear under the lowest eave."""
    clearance = root[:, 2] - (h.z+1.965)
    return np.minimum(length, np.maximum(.04, clearance))


def direction(x, axis, out):
    """Follow the turned arris without resetting the rake at a corner."""
    if out.ndim == 1:
        return np.broadcast_to(out, (len(x), 3))
    face = np.column_stack([np.interp(x, axis, k) for k in out.T])
    return face/np.linalg.norm(face, axis=1)[:, None]


def cut_layers(offsets, fraction):
    """Tuck the upper ends beneath the laid coat without thinning the cut."""
    return np.asarray(offsets)[:, None, None]-1.65*ramp(fraction, .716, .986)


def turn(h, key, xyz, dye, chart, out, *, loose=None):
    """Carry the continuous outer coat down to a narrow exposed cut."""
    edge = xyz[0, :, -1]
    axis = np.r_[0., np.linalg.norm(np.diff(edge, axis=0), axis=1).cumsum()]
    x = np.linspace(.0, axis[-1], fewer(round(axis[-1]*43.))+1)

    def along(value):
        return np.column_stack([np.interp(x, axis, c) for c in value.T])

    face = direction(x, axis, out)
    p = along(edge)
    reverse = np.mean(np.sum(np.cross(np.diff(p, axis=0), -Z)*face[:-1], axis=1)) < 0.
    hand = noise(6.717*x, x*.6, key+431)
    tip = noise(38.76*x, x*3.19, key+432)
    wear = noise(1.537*x, x*.375, key+433)
    # The upper edge enters under the slope. Lower down each handful
    # varies in length while its free ends stay backed by the main coat.
    depth = p[:, 2]-along(xyz[-1, :, -1])[:, 2]
    broken = .029*hand+.047*tip+.013*wear
    fraction = np.array([0., .0, .0, .125, .308, .531, .746, .909, 1.])
    down = np.array([-.047, -.029, -.006, .0, .0, .0, .0, .0, .0])
    down = down+(.751*depth+broken)[:, None]*fraction
    reach = np.array([-.096, -.035, .013, .048, .076, .086, .089, .082, .071])
    relief = .021*hand+.016*tip+.011*wear
    reach = reach+relief[:, None]*np.array([0., .15, .41, .748, .94, 1., 1., 1., .91])
    reach += .011*noise(x[:, None]*27., down*9.43, key+434)*fraction
    front = p[:, None, :]+face[:, None, :]*reach[..., None]-Z*down[..., None]
    thickness = np.array([.54, .83, 1., 1., 1., 1., 1., .737, .219])
    back = front-(.097*face[:, None, :]+.049*Z)*thickness[:, None]
    # Continue both the local weathering and the existing grain. Along
    # the bend, advance V by the arc length from the old outer edge.
    dist = np.linalg.norm(np.diff(front, axis=1), axis=2)
    arc = np.c_[np.zeros(len(x)), dist.cumsum(axis=1)]
    run = arc-arc[:, 2:3]+.013
    uv = along(chart[0, :, -1])[:, None, :]*PERIOD
    uv = uv+np.stack((.041*tip[:, None]*run, run), axis=-1)
    edge_depth = np.linalg.norm(back-front, axis=2)
    uv = np.stack((uv, uv+edge_depth[..., None]*np.array([.684, .729])))
    tint = along(dye[0, :, -1])
    tone = colour(tint, 1.+.087*hand+.106*tip+.088*wear)
    keep = np.ones((len(x)-1, dist.shape[1]), bool)
    skin(h.group("Laid straw"), np.stack((front, back)), tone[:, None, :],
         .013, .864, keep, reverse, uv/PERIOD)
    # Measure the free stems from the returned coat, leaving only a
    # narrow reveal of the transverse cut under the lowest projecting tips.
    lip = front[:, :1:-1]
    frac = 1.-fraction[:1:-1]
    hanging_courses(h, key, frac, lip, face, x)
    if loose is None:
        loose = np.random.default_rng(key+174), round(x[-1]*20.4), 5
    loose_ends(h, frac, lip, face, x, *loose)
    loose_ends(h, frac, lip, face, x, np.random.default_rng(key+195),
               round(x[-1]*15.8), 5, upper=True)


def hanging_courses(h, key, frac, edge, out, axis):
    """Overlapping upper and lower handfuls narrow to separate torn tips."""
    from holding_build_roof import sample
    rng = np.random.default_rng(key+814)
    base = mix(h.spec.straw, [.155, .117, .081], .541*h.spec.ageing)
    for upper, density in ((False, 12.4), (True, 20.2)):
        count = fewer(round(axis[-1]*density))
        gap = axis[-1]/count
        x = (np.arange(count)+rng.uniform(.11, .89, count))*gap
        face = direction(x, axis, out)
        side = np.cross(face, Z)
        weather = noise(x*4.39, x*.76, key+417)
        if upper:
            f = rng.uniform(.414, .927, count)
            fall = .113+.024*weather+rng.uniform(-.043, .062, count)
            reach = rng.uniform(.033, .074, (count, 1))
        else:
            f = rng.uniform(.057, .381, count)
            fall = .092+.024*weather+rng.uniform(-.041, .038, count)
            reach = rng.uniform(.028, .071, (count, 1))
        p = sample(axis, frac, edge, x, f)
        # Keep both root and shoulder inside the mass at the cut. The
        # free stem follows the rake before its own weight turns it down.
        seat = rng.uniform(.009, .036, (count, 1))
        shoulder = p+seat*(.615*h.pitch*Z-face)
        root = shoulder+.119*(.508*h.pitch*Z-face)
        drift = side*rng.uniform(-.044, .044, (count, 1))
        tip = face*reach+drift
        length = exposed_length(h, p, fall)[:, None]
        bend = side*rng.uniform(-.011, .011, (count, 1))
        bend += rng.uniform(.573, .659, (count, 1))*tip
        path = np.stack((root, shoulder,
                         p+bend-.484*length*Z, p+tip-length*Z), axis=1)
        width = rng.uniform(.0047, .0096, count)
        thickness = width*rng.uniform(.412, .631, count)
        shade = .918+.186*weather+.131*f
        _sprays(h.group("Laid straw"), colour(base, shade), path, width,
                thickness, rng, pressed=True)


def loose_ends(h, frac, edge, out, axis, rng, bunches, strands, *, upper=False):
    """The outer culms fan out over the lip, sharing a root and a rake."""
    from holding_build_roof import sample
    bunches = fewer(bunches)
    n = bunches*strands
    x = (np.arange(bunches)+rng.uniform(.17, .83, bunches))*axis[-1]/bunches
    x = np.clip(np.repeat(x, strands)+rng.uniform(-.021, .021, n), .0, axis[-1])
    lower, higher = (.51, .919) if upper else (.066, .562)
    layer = np.repeat(rng.uniform(lower, higher, bunches), strands)
    layer += rng.uniform(-.038, .038, n)
    p = sample(axis, frac, edge, x, layer)
    face = direction(x, axis, out)
    side = np.cross(face, Z)
    pull = np.repeat(rng.uniform(.83, 1.11, bunches), strands)
    tear = rng.uniform(.686, 1.278, n)
    splay = rng.uniform(-.026, .026, (n, 1))+.157*(pull[:, None]-.97)
    size, light = rng.random((n, 2)).T
    # Shorter lower fibres hang past the cut edge. Longer ones descend
    # from the upper coat. Keep some tucked in and others reaching ahead.
    reach = (.043+.054*layer)*pull*(.442+.537*tear)
    drop = (.072+.097*layer)*tear*pull
    # Only an occasional full-length stem survives the dressing of the lip.
    stray = tear > 1.261
    reach[stray] *= 1.31
    drop[stray] *= 1.53
    tip = p+reach[:, None]*face+splay*side-exposed_length(h, p, drop)[:, None]*Z
    root = p-.091*face+.042*Z
    middle = .42*root+.58*tip+.008*Z+(.011+.071*reach)[:, None]*face
    path = np.stack((root, middle, tip), axis=1)
    # Cross sections perpendicular to the chord remain parallel at the
    # bend so even a trimmed stem stays closed and has positive volume.
    tangent = tip-root
    tangent /= np.linalg.norm(tangent, axis=1)[:, None]
    side = np.cross(Z, tangent)
    side /= np.linalg.norm(side, axis=1)[:, None]
    across = np.cross(tangent, side)
    sides = round_of(6)
    angle = np.arange(sides)[:, None]*(TAU/sides)
    ring = side[:, None, :]*cos(angle)+across[:, None, :]*sin(angle)
    radius = (.00128+.00124*size[:, None])*np.array([.947, 1., .719])
    xyz = path[:, :, None, :]+radius[:, :, None, None]*ring[:, None, :, :]
    tint = mix(h.spec.straw, [.152, .108, .063], .537*h.spec.ageing)
    grain = colour(tint, .564+.917*light+.196*layer)
    row(h.group("Loose straw"), xyz, grain[:, None, None, :], .012, .844)


def crest(h, key, xline, yline, coat):
    """Turn the rolled straw over the ridge and leave a few parted tips."""
    from holding_build_roof import sample
    rng = np.random.default_rng(key+1169)
    count = fewer(round((xline[-1]-xline[0])*23.))
    x = rng.uniform(xline[0]+.057, xline[-1]-.057, (count, 1))
    drift = rng.uniform(-.053, .053, (count, 1))
    fraction = np.array([.0, .414, .766, 1.])
    across = rng.choice([-1., 1.], (count, 1))
    y = (fraction*rng.uniform(.144, .317, (count, 1))-.114)*across
    path = sample(xline, yline, coat, x+fraction*drift, y)
    rise = rng.uniform(.026, .117, (count, 1))
    path[..., 2] += rise*np.array([0., .49, .721, .56])+np.array([-.065, -.01, .0, .0])
    width = rng.uniform(.0031, .0128, count)
    tint = mix(h.spec.straw, [.134, .109, .081], .374+.14*noise(x[:, 0]*4., .0, key))
    _sprays(h.group("Ridge roll"), tint, path, width, .53*width, rng)
