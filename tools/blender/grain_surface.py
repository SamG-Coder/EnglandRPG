"""Author the timber signals in metres. No illumination terms or scene queries."""

from dataclasses import dataclass
from math import pi

import numpy as np

TAU = 2*pi
sin, cos, exp, sqrt = np.sin, np.cos, np.exp, np.sqrt


def smooth(a, lo, hi):
    x = np.clip((a-lo)/(hi-lo), 0., 1.)
    return x*x*(3.-2.*x)


def bell(x):
    return exp(-x*x)


def noise(x, y, key):
    """Smooth value field, with independent lattice coordinates per signal."""
    rng = np.random.default_rng(key)
    lattice = rng.uniform(-1., 1., 512*512).astype(np.float32)
    theta = np.float32(.37+.85*abs(sin(key*1.43)))
    x, y = x*cos(theta)+y*sin(theta), y*cos(theta)-x*sin(theta)
    i, j = np.floor(x).astype(np.int32), np.floor(y).astype(np.int32)
    a, b = x-i.astype(np.float32), y-j.astype(np.float32)
    a, b = a*a*(3.-2.*a), b*b*(3.-2.*b)
    # Wrap each coordinate separately. Carrying the final column into the
    # next row creates a straight discontinuity through a rotated field.
    i, j = i & 511, (j & 511) << 9
    right = (i+1) & 511
    top = lattice[i+j]*(1-a)+lattice[right+j]*a
    j = (j+512) & 262143
    bottom = lattice[i+j]*(1-a)+lattice[right+j]*a
    return top*(1-b)+bottom*b


def marks_field(x, s, key, skew=.28):
    """Tapered irregular strokes. Coordinates and slope are in local cell units."""
    rng = np.random.default_rng(key)
    shape = rng.uniform(-1., 1., (5, 512*512)).astype(np.float32)
    i, j = np.floor(x).astype(np.int32), np.floor(s).astype(np.int32)
    ix = (i & 511)+((j & 511) << 9)
    dx = x-i.astype(np.float32)-.5-.16*shape[0, ix]
    dz = s-j.astype(np.float32)-.5-.19*shape[1, ix]
    u = dx/(.244+.074*shape[2, ix])
    v = (dz+skew*dx*shape[3, ix]+.181*dx*dx)/(.113+.027*shape[4, ix])
    return u, v, shape[4, ix]


@dataclass(frozen=True)
class Cut:
    seed: int
    # Position of the pith relative to the section centre, in millimetres.
    heart: tuple
    # Branch centre across the piece, distance from end, radius, inclination.
    knots: tuple = ()
    # Irregular splits starting at a specified end and face.
    checks: tuple = ()
    # Local centres of the fasteners, measured along the width of each board.
    nails: tuple = ()


BOARD = (
    Cut(380, (128, -7), ((-22, 1404, 8.1, -.57), (59, 359, 5.2, .27)),
        ((-39, 0, 142), (68, 1, 98))),
    Cut(509, (19, -153), ((-11, 291, 14.3, .32), (34, 1259, 6.2, .31)),
        ((57, 0, 88), (-63, 1, 249))),
    Cut(624, (-168, 36), ((76, 438, 6.2, .33), (-43, 1571, 10.5, -.26)),
        ((-59, 0, 219), (38, 0, 65), (-71, 1, 128))),
)

LEAF = (
    Cut(790, (48, -147), ((-17, 423, 14.2, .41), (64, 191, 6., -.42)),
        ((-38, 0, 182), (-51, 0, 96), (104, 1, 138)), (-40.,)),
    Cut(563, (-216, 24), ((-97, 265, 6., .25), (31, 649, 4.3, .41)),
        ((-97, 1, 88), (39, 0, 245)), (-109.5, 41.5)),
    Cut(923, (196, 87), ((-50, 522, 10.3, -.33), (88, 267, 5.3, .18)),
        ((52, 0, 131), (-103, 0, 88), (-60, 1, 76)), (-42.5, 70.5)),
)

FRAME = (
    Cut(49, (-31, -5), ((-51, 1675, 17, .31), (7, 2687, 25, .14), (1, 721, 9, -.3))),
    Cut(155, (39, -61), ((11, 1905, 16, .51), (-28, 3653, 12, -.46))),
    Cut(289, (-16, 49), ((9, 1378, 12, -.32), (-13, 216, 6, .21))),
    Cut(71, (73, 6), ((-11, 862, 5.4, .36),)),
)


def grain(x, y, s, cut, end=False):
    """Exposed growth in a riven, radial or more tangential cut."""
    key = cut.seed
    # Pith meanders along the stem. A board cut off axis reveals broad arches
    # at the tangency and straighter bands near a radial split.
    px, py = (a*.001 for a in cut.heart)
    u = x-px+.0081*sin(4.7*s+key)+.0014*sin(13.3*s+key*2.1)-s*.0025
    v = y-py+.0053*cos(6.3*s+.643*key)-.0067*sin(2.9*s+key*.568)
    radius = np.hypot(u, v)
    rip = noise(26*x+19*y, s*5., key+1)
    roll = noise(8*x-13*y, s*2.2, key+2)
    twist = .0038*roll+.00121*rip+.00027*noise(77*x-19*y, s*14, key+3)
    branch, bark, flow = 0., 0., 0.
    for across, length, radius_mm, slope in cut.knots:
        rad = radius_mm*.001
        dx = (x-across*.001-slope*y+.00082*rip)/rad
        dz = (s-length*.001+.23*(x-across*.001)+.66*y+.0013*roll)/(1.43*rad)
        d = sqrt(dx*dx+dz*dz+.0005)
        # Flow around a branch rather than drawing a circular decal. The
        # core is darker and the branch collar catches a narrower pale ray.
        # Carry the nearby fibres out of parallel as they part round the knot.
        bow = -1.12*rad*dx*exp(-.65*d)
        flow = flow+bow
        twist += bow*np.sign(u)-.24*rad*exp(-.65*d)*sin(.44*dz)
        scar = smooth(np.abs(dz), 2.6, .92)*bell((dx+.089*dz+.058*rip)/.091)
        branch += (smooth(d, 1.06, .57)*(.77+.23*cos(16*d))+
                   .46*bell((d-.98)/.105)+.41*scar)
        bark += bell((d-1.23)/.14)
    radius = np.abs(radius+twist)
    # Irregular annual spacing with runs of lean years. Smooth the bands when
    # their period approaches one map sample. Retain broken earlywood pores.
    rng = np.random.default_rng(key)
    years = np.arange(160, dtype=np.float32)
    mm = rng.uniform(2.15, 4.37, years.shape)+.52*sin(.61*years+key)+.46*cos(.12*years)
    phase = np.interp(radius, np.cumsum(mm)*.001, years).astype(np.float32)
    freq = np.hypot(*np.gradient(phase))
    band_limited = smooth(freq, .46, .129)
    phase = TAU*phase
    annual = sin(phase)*band_limited
    early = (.5+.5*cos(phase))**4*band_limited
    stripe = noise(129*radius, s*1.23, key+5)
    radial = smooth(np.abs(u)/(radius+.0001), .28, .83)
    # A coherent coordinate along the fibres gives interrupted vessels and
    # patches of bright medullary ray on the more radial cuts.
    a = x+.57*y+.44*twist+.32*radius+.63*flow
    if end:
        a = x
        s = y
        radial = .3
    fibre = noise(356*a, 18*s, key+8)
    pores = smooth(.64*fibre+.53*noise(386*a, 83*s, key+9), -.085, .661)
    pores *= .43+.81*early
    xx, zz, amount = marks_field(37*a+roll*.4, 71*s+15*x+19*twist, key+13, .44)
    fleck = smooth(xx*xx+zz*zz, 1.24, .09)*smooth(amount, -.215, .615)*radial
    pale = noise(9*x+7*y, s*7, key+15)
    ray = smooth(.35*pale+.36*rip+.56*stripe, .14, .67)
    dark = smooth(.52*stripe-.33*fibre-.31*roll, .27, .78)
    streak = noise(178*a+.29*roll, 5.1*s, key+371)
    shake = smooth(streak+.35*rip, .51, .95)
    grain_run = noise(76*a+1.46*rip, 3.6*s, key+344)
    gain = (1.059+.048*annual-.123*early+.084*stripe+.106*fibre-.16*pores+
            .171*fleck+.044*ray-.099*dark-.541*branch+.131*bark+.083*roll-.267*shake+
            .085*grain_run)
    # A map of surface elevation in millimetres drives normals. Colour from
    # pores, ray and minerals stays separate from this directional response.
    height = (.039*annual-.058*early-.052*pores+.037*fibre-.016*fleck+
              .087*stripe-.28*branch+.052*bark+.096*rip+.168*roll-.129*shake)
    rough = (.762+.053*pores-.028*fleck+.043*dark+.024*fibre-.029*ray+.028*roll+
             .053*shake+.026*grain_run)
    return gain, height, rough, pale, dark, twist


def marks(x, y, s, length, cut, kind, index, shape):
    """Localized tool pressure, lifted ends, rubbed faces and iron discolouration."""
    key = cut.seed
    pale, dark, twist = shape
    top = smooth(y, -.004, .008)
    mineral = np.zeros_like(dark)
    split, stain, worn, oil, water = 0., 0., 0., 0., 0.
    # Feet, handled arrises and areas beside a clench weather differently
    # from the sheltered middle. Keep these signals tied to cut coordinates.
    side = .5*np.ptp(x)-np.abs(x)
    ridge = np.minimum(np.abs(.5*np.ptp(y)-np.abs(y)), .03)
    corner = smooth(side+ridge+.003*pale+.5*twist, .014, .003)
    raised = smooth(side+.003*pale-.2*twist, .027, .003)
    rust = noise(61*x-97*y, 6*s, key+81)
    chatter = noise(74*x+66*y, 35*s, key+397)
    for position, end, reach in cut.checks:
        d = s if not end else length-s
        along = d/(reach*.001)
        wavering = (x-position*.001+.51*twist+.00057*noise(12*x, 118*s, key+127)+
                    .0016*sin(6*along+key))
        split += smooth(along, 1., .07)*bell(wavering/(.0024-.00124*np.minimum(along, 1.)))
    split = split*(.32+.68*top)
    end = smooth(np.minimum(s, length-s)+.016*pale, .075, -.018)
    if kind == 'leaf':
        # Rain enters around fasteners. Faint runnels start at the clench
        # positions of the existing animated hardware, never at a UV seam.
        for nail in cut.nails:
            dx = x-nail*.001
            for row in (.153, .609):
                dz = s-row
                halo = bell((dx+.0017*rust)/.016)*bell((dz+.0026*chatter)/.016)
                fall = smooth(dz, .002, -.008)*smooth(dz, -.138, -.021)
                trail = fall*bell((dx+.42*twist+.00083*pale)/.0058)
                mineral += (halo+.63*trail)*(.89+.22*dark+.18*rust)
        stain = (top*smooth(s+.069*rust+.022*dark, .18, -.031)*.94+
                 raised*smooth(.24*chatter+rust, -.81, .645)*.47)
        # The outer left-hand edge is reachable along the pull.
        if index == 0:
            worn = smooth(x+twist, -.07, -.139)*bell((s-.367)/.114)
        worn += corner*(.21+.14*rust)
    if kind == 'board':
        # The working patch lies below and slightly in front of the bowl.
        wear = top*bell((s-.81)/.47)*(.85+.15*pale)
        if index == 2:
            handled = smooth(x-.004*rust+.53*twist, -.053, -.111)*bell((s-.826)/.604)
            worn = handled*(.55+.34*chatter+.31*corner)
            oil = smooth(.77*rust+.34*chatter, -.276, .671)*handled
        if index == 1:
            # One broken water mark, outside the current jug position.
            dx, ds = x+.025, s-.372
            d = np.hypot(dx, ds)+.00057*chatter+.00114*rust
            water = bell((d-.064)/.0028)*smooth(ds+.044*chatter, -.034, .023)*top
        score = 0.
        if index in (1, 2):
            rng = np.random.default_rng(key+63)
            for _ in range(29):
                c = rng.uniform(-.085, .086)
                pulse = x-c
                trace = s-rng.uniform(.45, 1.132)+rng.uniform(-1.22, 1.49)*pulse+.19*twist
                score += (bell(trace/.00121)*bell(pulse/rng.uniform(.011, .042))*
                          smooth(chatter+.053*rust, -.82, .34))
        score = top*np.minimum(score, 1.)
        stain = .43*top*dark*bell((s-.76)/.46)
    elif kind == 'beam':
        # The apex and structural timber retain broad axe facets.
        oil = smooth(rust+.44*chatter, .38, .89)*.23
        worn = corner*(.37+.29*chatter)
        wear = .07
        score = 0.
    else:
        wear = .08
        score = 0.
    # Offset strokes across a hewn beam. A well-used board carries shallower,
    # longer strokes running with the fibres. No periodic saw-tooth pattern.
    force = {'beam': 1., 'board': .38, 'leaf': .70}[kind]
    u = x+.76*y+.34*twist
    if kind == 'beam':
        a, b = u*8.4, (s+u*.63+twist)*9.82
    else:
        a, b = s*5.14+u*2.72, 12.7*u+.264*s
    xx, zz, pressure = marks_field(a, b, key+129)
    taper = smooth(abs(xx), 1., .42)*(.75+.25*pressure)*force
    edge = bell((zz+.84-.41*xx*xx)/.206)*taper
    scoop = bell(zz-.42*xx*xx)*taper
    gain = (1.-.57*split-.115*end-.163*stain-.43*mineral-.081*wear-.29*score-
            .114*edge+.057*scoop+.184*worn-.17*oil-.154*water)
    height = -.31*split-.131*score-.125*edge-.437*scoop-.077*worn+.14*chatter*corner
    rough = (.087*split+.065*stain+.033*end-.123*wear+.059*mineral+
             .033*edge-.066*worn-.049*oil+.043*water)
    return gain, height, rough, .81*stain+mineral+.3*worn-.44*oil


def encode(gain, elevation, rough, minerals, pitch_x, pitch_y):
    """Linear modulation before sRGB transfer. Tangent +Y follows increasing V."""
    gain = np.clip(.61*gain, .084, .964)
    modifier = np.array([-.12, -.023, .114], np.float32)
    rgb = gain[..., None]*(1.+np.asarray(minerals)[..., None]*modifier)
    rgb = np.clip(rgb, 0., 1.)
    rgb = np.where(rgb <= .0031308, 12.92*rgb, 1.055*rgb**(1/2.4)-.055)
    dv, du = np.gradient(elevation*.001, pitch_y, pitch_x)
    normal = np.stack([-du, -dv, np.ones_like(du)], axis=-1)
    normal *= 1./np.linalg.norm(normal, axis=-1, keepdims=True)
    maps = np.full((3, *gain.shape, 4), 255, np.uint8)
    maps[0, ..., :3] = np.rint(rgb*255)
    maps[1, ..., :3] = np.rint((.5+.5*normal)*255)
    maps[2, ..., 1] = np.rint(np.clip(rough, .39, .995)*255)
    maps[2, ..., 2] = 0
    return maps


def surface(section, length, cut, kind, index, width, height, cap=None):
    """One perimeter strip or a matching end section, sampled at texel centres."""
    if cap is None:
        d, p = section
        step_u, step_v = d[-1]/width, length/height
        t = (np.arange(width)+.5)*step_u
        x, y = [np.interp(t, d, a).astype(np.float32)[None, :] for a in p.T]
        s = ((np.arange(height, dtype=np.float32)+.5)*step_v)[:, None]
        gain, z, rough, *shape = grain(x, y, s, cut)
        stain, carving, rub, mineral = marks(x, y, s, length, cut, kind, index, shape)
        return encode(gain*stain, z+carving, rough+rub, mineral, step_u, step_v)
    _, p = section
    w, h = np.ptp(p, axis=0)
    x = ((np.arange(width, dtype=np.float32)+.5)/width-.5)*w
    y = ((np.arange(height, dtype=np.float32)+.5)/height-.5)*h
    x, y = np.meshgrid(x, y)
    gain, z, rough, *_ = grain(x, y, cap*length, cut, True)
    return encode(.91*gain, z, rough+.09, .16, w/width, h/height)
