"""Pond leaf and blade surfaces, anchored on real folds and measured in metres."""
import numpy as np

from holding_build_maps import smooth


BANK_LEAF, BANK_BLADE = 37, 38
FAMILY = {BANK_LEAF: "bank_leaf", BANK_BLADE: "bank_blade"}
SPEC = {
    "bank_leaf": (384, 1024, .120, .346, 13681401, .96),
    "bank_blade": (128, 960, .027, .324, 13681402, .94),
}
TURN = 2.*np.pi


def _lamina(f):
    """Curved principal veins and small loops below the outer skin."""
    u = (f.u-.5)*SPEC["bank_leaf"][2]
    d = abs(u)
    length = np.clip(d/.059, 0., 1.)
    side = np.tanh(u/.0012)
    # Ease the branch angle as it leaves the rib. V repeats over an
    # integer number of intervals with slow changes of pace along a leaf.
    v = f.v
    bend = 89.*d+1100.*d**2+.203*np.sin(TURN*(3.*v+8.*d))
    row = 39.*v+.367*np.sin(TURN*6.*v)+.23*np.sin(TURN*3.*v)-bend
    row += .154*side*np.cos(TURN*5.*v)+.088*f(28, 47)
    mid = np.exp(-(u/(.00079+.00018*f(2, 6)))**2)
    rib = (.5+.5*np.cos(TURN*row))**(14.+26.*length)*(1.-length**1.8)
    spur = (2.*row+112.*d+.133*f(39, 78)+.19*np.sin(TURN*row))
    loop = (.5+.5*np.cos(TURN*spur))**17
    loop *= (.5-.5*np.cos(TURN*row))*(1.-length)
    # Irregular internodes, translucent pale tissue and a few small
    # ochre marks. The local vein network appears in both relief and dye.
    skin = f(84, 244)
    fine = f(209, 641)
    mesh = np.exp(-((skin+.26*f(136, 455))/.113)**2)
    body = .62*f(13, 23)+.38*f(24, 58)
    gold = smooth((f(43, 88)+.18*skin-.69)*4.3)
    spot = smooth((-f(68, 173)+.227*skin-.78)*6.4)
    z = (.00023*mid+.000161*rib+.000061*loop+.000035*mesh
         +.000063*skin+.000121*body+.000031*fine-.000095*spot)
    gain = (.907+.397*mid+.362*rib+.158*loop+.078*mesh+.232*body
            +.135*skin+.047*fine+.233*gold-.39*spot)
    warm = .147*mid+.17*rib+.063*mesh+.164*body+.43*gold+.33*spot
    rough = .641+.082*body+.068*skin+.071*fine-.077*mid-.06*rib+.18*spot
    return z, gain, warm, rough


def _blade(f):
    """A shallow keel with parallel fibres and broken lengths of dry cuticle."""
    u = (f.u-.5)*SPEC["bank_blade"][2]
    across = f.u+.0031*f(6, 5)+.0027*f(14, 16)
    mid = np.exp(-(u/(.000419+.000079*f(3, 8)))**2)
    cords = (.5+.5*np.cos(TURN*21.*across))**4
    hairs = (.5+.5*np.cos(TURN*(49.*across+.067*f(23, 34))))**5
    oil = f(18, 11, .004*f(4, 7))
    grain = f(63, 121)
    stress = f(11, 29)+.34*f(16, 47)
    yellow = smooth((stress+.39*oil-.553)*2.63)
    fleck = smooth((-f(27, 143)+.3*f(48, 292)-.771)*5.1)
    edge = smooth((abs(u)-.0075)/.0055)
    z = (.000117*mid+.000057*cords+.000026*hairs+.000047*oil
         +.000022*grain-.000025*yellow-.000041*fleck)
    gain = (.911+.277*mid+.203*cords+.108*hairs+.222*oil+.066*grain
            +.191*yellow-.34*fleck+.10*edge)
    warm = .076*oil+.165*cords+.149*mid+.411*yellow+.38*fleck
    rough = .683-.104*mid-.081*cords+.058*oil+.043*grain+.18*yellow+.145*fleck
    return z, gain, warm, rough


RECIPES = {"bank_leaf": _lamina, "bank_blade": _blade}


def _phase(xyz):
    """Stable variation for each leaf without advancing the placement RNG."""
    # Work relative to the stem tip as paired leaves share an origin.
    key = xyz[:, 0].mean(1) @ [.731, .287, .116]
    key += xyz[:, -1].mean(1) @ [17.2, 43.1, 7.3]
    return np.remainder(key, 1.)


def chart(coords, xyz):
    """Keep the midrib on U=.5. Every plant samples its own length of V."""
    width, length = SPEC[FAMILY[int(coords[0, 0, 0, 2])]][2:4]
    if int(coords[0, 0, 0, 2]) == BANK_BLADE:
        # A torn tip travels along the blade as well as across it.
        # Resolve each corner in the last segment's local tangent frame.
        rib = xyz[:, -1, 1:2]
        axis = rib-xyz[:, -2, 1:2]
        axis /= np.linalg.norm(axis, axis=-1, keepdims=True)
        delta = xyz[:, -1]-rib
        along = np.sum(delta*axis, axis=-1)
        across = np.linalg.norm(delta-along[..., None]*axis, axis=-1)
        coords[:, -1, :, 0] = across*[-1., 0., 1.]
        coords[:, -1, :, 1] += along
    phase = _phase(xyz)
    coords[..., 0] *= np.where(phase < .5, -1., 1.)[:, None, None]
    coords[..., 0] += width*.5
    coords[..., 1] += (length*phase)[:, None, None]


def _mix(a, b, t):
    return np.asarray(a)+(np.asarray(b)-a)*t[..., None]


def _spread(a):
    """Intermediate shoulders to either side of a narrow central fold."""
    b = a[:, :, [0, 1, 1, 2, 3, 3, 4]].copy()
    b[:, :, 2] = .68*a[:, :, 2]+.32*a[:, :, 1]
    b[:, :, 4] = .68*a[:, :, 2]+.32*a[:, :, 3]
    # Ease the apex into the last row. Retain the original tip and base.
    extra = .41*b[:, -2]+.59*b[:, -1]
    return np.concatenate((b[:, :-1], extra[:, None], b[:, -1:]), axis=1)


def _paired(xyz, rgb, *, mint):
    """Opposite pairs. A rolled rim, a narrow midrib and differing leaf ages."""
    phase = _phase(xyz)[:, None, None]
    n, rows = xyz.shape[:2]
    p = _spread(xyz)
    # At the two narrow ends, space the projected points evenly. A
    # 0.02 mm shoulder can round onto the rib near Y = -400 m in f32.
    for row in (0, -1):
        rib = p[:, row, 3:4, :2]
        rim = p[:, row, [0, 6], :2]
        p[:, row, [1, 5], :2] = rib+(rim-rib)*(2./3.)
        p[:, row, [2, 4], :2] = rib+(rim-rib)*(1./3.)
    tint = _spread(np.broadcast_to(rgb, xyz.shape))
    x = np.array([-1., -.49, -.16, 0., .16, .49, 1.])
    t = np.linspace(0., 1., rows)
    t = np.insert(t, rows-1, .41*t[-2]+.59)[:, None]
    # Broaden the final shoulder on the rounder brooklime. Keep the
    # support and tip fixed, including the original maximum radial reach.
    extra = p[:, -2, :, :2]
    delta = p[:, -3, :, :2]-p[:, -3, 3:4, :2]
    shoulder = extra+(.119 if mint else .247)*delta
    radius = np.max(np.linalg.norm(xyz[..., :2], axis=-1), axis=(1, 2))
    fit = np.all(np.linalg.norm(shoulder, axis=-1) < radius[:, None], axis=1)
    extra[fit] = shoulder[fit]
    rim = abs(x)**2.3
    wave = np.sin(TURN*(phase+.371*x+t*(2.5+1.1*phase)))
    wave += .36*np.cos(TURN*(phase*1.41-.149*x+5.*t))
    half = .5*np.linalg.norm(p[:, :, :1]-p[:, :, -1:], axis=-1)
    lift = (.13 if mint else .086)*wave*rim
    lift += (.104+.081*np.cos(phase*TURN))*x**2
    lift += .192*np.sin(TURN*(phase-.31*t))*x
    lift[:, :, 2:5] += [-.084, .038, -.084]
    # Keep the original support point, attachment and extreme heights of
    # each leaf. This keeps the fit to soil and water valid for every clone.
    z = xyz[..., 2]
    low, high = z.min((1, 2)), z.max((1, 2))
    moving = (p[..., 2] > low[:, None, None]+1.e-5) & (p[..., 2] < high[:, None, None]-1.e-5)
    moving[:, 0] = False
    curved = p[..., 2]+half*lift
    bounded = np.clip(curved, low[:, None, None]+1.e-5, high[:, None, None]-1.e-5)
    p[..., 2] = np.where(moving, bounded, p[..., 2])

    # The lower, older pairs carry yellowing edges, with a few dry ends.
    bottom = 1.-((np.arange(n)//2) % 5)[:, None, None]/4.
    age = np.clip(.59*bottom+.37*phase+.12*wave, 0., 1.)
    fade = smooth((age+.23*rim+.15*t-.733)*3.05)
    spent = smooth((age+.21*rim+.15*t-1.05)*6.3)
    colour = tint*(1.+.061*wave[..., None])
    colour = _mix(colour, [.219, .181, .042], .56*fade)
    colour = _mix(colour, [.153, .073, .026], .86*spent)
    vein = smooth(1.-abs(x)/.25)
    colour = _mix(colour, [.224, .258, .092], (.18-.068*t)*vein)
    gloss = (.026 if mint else .042)-.014*fade
    rough = (.557 if mint else .461)+.094*age+.079*spent
    return p, colour, BANK_LEAF, gloss, rough


def _folds(xyz, rgb, *, dry):
    """Uneven folded strips. Keep extreme vertices and the first two rows fixed."""
    phase = _phase(xyz)[:, None, None]
    t = np.linspace(0., 1., xyz.shape[1])[:, None]
    side = np.array([-1., 0., 1.])
    crease = np.sin(TURN*(phase+.86*t-.19*side))
    crease += .33*np.sin(TURN*(3.7*phase+2.4*t+.29*side))
    take = smooth((crease+.52)*.67)*smooth((t-.09)*3.6)
    # Fold one margin in towards the rib. Keep XY within the authored
    # section and leave all vertical and radial witnesses untouched.
    section = xyz.astype("f")
    z = section[..., 2]
    r = np.hypot(section[..., 0], section[..., 1])
    move = ((z > z.min((1, 2), keepdims=True)) & (z < z.max((1, 2), keepdims=True)) &
            (r < r.max((1, 2), keepdims=True)))
    move[:, :2] = False
    move[:, -1] = False
    p = xyz.copy()
    p[..., :2] = _mix(xyz[..., :2], xyz[:, :, 1:2, :2], .198*take*move)
    colour = np.broadcast_to(rgb, xyz.shape)
    age = np.clip(.32*phase+.61*t+.103*crease+.086*side**2, 0., 1.)
    faded = smooth((age-.674)*3.4)
    colour = colour*(.977+.091*crease[..., None])
    if dry:
        colour = _mix(colour, [.377, .289, .14], .28*faded)
        return p, colour, BANK_BLADE, .014, .74
    colour = _mix(colour, [.291, .234, .052], .47*faded)
    colour = _mix(colour, [.18, .093, .027], .61*smooth((age-.879)*8.))
    colour = _mix(colour, [.154, .189, .046], (1.-abs(side))*(.112+.095*t))
    return p, colour, BANK_BLADE, .021-.006*faded, .612+.09*faded


def finish(name, xyz, rgb, family, gloss, rough):
    """Use the two new chart families only on open pond foliage."""
    from holding_margins import BLADE, LEAF, PAIRED, STRAW
    if name.startswith(("Pond | brooklime", "Pond | water mint", "Banks | Brooklime")):
        if family in (LEAF, PAIRED):
            return _paired(xyz, rgb, mint=family == LEAF)
    if name.startswith("Banks | Curled dock") and family == LEAF:
        return xyz, rgb, BANK_LEAF, gloss, .602
    if (name.startswith(("Pond | sedge fans", "Pond | bank grasses", "Banks | Sedge",
                         "Banks | Spent grass", "Banks | Short bank"))
            and family in (STRAW, BLADE) and xyz.shape[2] == 3):
        return _folds(xyz, rgb, dry=family == STRAW)
    return xyz, rgb, family, gloss, rough
