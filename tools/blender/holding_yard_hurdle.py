"""Coppice stakes and woven stock barriers for the village yards."""
import numpy as np

from aperture_craft import TAU, basis, colour, cos, mix, noise, ramp, sin
from holding_yard_forms import UP, PALE
from holding_yard_surface import BARK, WICKER


def stake(g, p, q, radius, end, dye, key, short=False):
    """A tapering rod with a clipped branch, torn rind and a sloping axe cut."""
    length, axis, x, y = basis(q-p)
    # Keep the cutoff curved on slender stock without spending as many
    # faces as a much broader gatepost. Limit the radial chord error.
    sides = 14 if short else (22 if radius > .03 else 16)
    angle = np.arange(sides)*TAU/sides+.17*key
    annuli = np.array([.84, .53, .18]) if short else np.array([.931, .867, .704, .526, .36, .166])
    body = np.linspace(.0, .954, 6 if short else 20)
    body = np.r_[body, .984 if short else .976, .996, 1.]
    size = np.r_[np.ones(len(body)), annuli][:, None]
    t = np.r_[body, np.ones(len(annuli))][:, None]
    # Lateral fibres continue down the stem. Only isolated pieces of outer
    # bark peel away, most often beside a cut branch and at the rubbed foot.
    z = t*length
    rate = .14*sin(3.23*t+key)+angle
    ridge = noise(4.16*sin(rate)+.4*t, 4.16*cos(rate)+1.7*z, key)
    grain = noise(angle*3.72+.3*sin(t*5.44), z*4.12, key+5)
    wind = noise(1.7*sin(angle)-.95*t, 2.*cos(angle)+z*3.11, key+8)
    flake = ramp(ridge+.64*grain+.81*wind+.24*t, .644, 1.069)
    wet = ramp(z+.063*wind+.022*grain, .31, .067) if not short else .0
    branch = 2.*radius*sin(.5*(angle-key*.783-.21))
    ring = np.hypot(branch, (t-.775-.071*cos(key))*length*.62)
    knot = np.exp(-np.square(ring/(.69*radius)))
    collar = np.exp(-np.square((ring-.81*radius)/(.233*radius)))
    # Dress the larger end at two angles leaving a small beard, with
    # checks running from one side across part of the exposed end grain.
    face = angle+.713*key
    cut = ramp(t, .896, 1.)
    nick = ramp(abs(sin(.5*(face-.22*ridge))), .156, .038)
    nick *= cut*ramp(size, .214, .693)
    profile = (1.+.06*cos(2.*angle+key)+.058*ridge+.031*grain+
               .047*wind-.042*flake+.116*knot+.103*collar-.106*nick)
    r = size*(radius+t*(end-radius))*profile
    a = r*cos(angle)
    b = r*sin(angle)
    bevel = np.maximum(.0, r*cos(face)-.589*radius)
    heel = .086*grain+.132*nick+.054*wind
    z = z+cut*(.384*r*cos(face-.341)-1.22*bevel-size*radius*heel)
    xyz = p+z[..., None]*axis+a[..., None]*x+b[..., None]*y
    bark = colour(dye, 1.04+.239*grain+.239*wind+.328*ridge-.391*knot-.614*nick)
    bark = mix(bark, PALE*.62, np.maximum(.784*flake, .332*collar))
    bark = mix(bark, [.041, .03, .019], .72*wet)
    pale = .581+.11*sin(key)+.069*grain-.231*nick
    endwood = colour(PALE, pale*(1.-.61*nick-.242*ramp(size, .77, 1.)))
    rgb = np.where((size < 1.)[..., None], endwood, bark)
    g.grid(xyz, rgb, .015+.008*wet, .822+.088*ridge-.105*flake,
           around=True, caps=True, end_rows=(0, len(annuli)), material=BARK)


def _course(phase, row, key, height, paired):
    """The binding pair crosses once per bay. Looser courses settle in groups."""
    contact = cos(np.pi*phase)
    gap = 1.-contact*contact
    if paired:
        # Roll one wand over the other, alternately above and below at the
        # crossing. Their centres must clear by at least a rod diameter.
        return height+(-1)**row*.0135*sin(np.pi*phase), .002*gap
    load = row*.81+key
    sag = (.009+.012*cos(phase*1.84+load))*gap
    rise = (.019*sin(1.07*phase+.39*row+key)+.013*cos(.7*phase+.72*row)
            +.0085*sin(phase*2.2+load)-sag)
    bow = gap*(.024*sin(phase*1.97+load)+.009*cos(phase*3.5+key-.92*row))
    return height+rise, bow


def weave(g, root, phase, radii, offset, lean, side, height, rng, key,
          near, repaired, terminal, keeper):
    """Thread a short panel around its own uprights, including the last binding."""
    posts = np.arange(len(radii))
    span = phase/posts[-1]
    pressure = cos(phase*np.pi)
    steps = round(height/(.046 if near else .063))
    tied_end = None if terminal is None else (0 if terminal == 0 else -1)
    # Rods bridge the little hollows between stakes instead of following
    # every bump in the dirt. Keep enough sweep to separate touches.
    root[:, 2] = np.interp(phase, posts, root[phase == np.round(phase), 2])
    for row in range(steps):
        paired = row >= steps-2
        bend = (-1)**row
        f = .963 if paired else .052+.833*(row+.155*sin(row*2.42+key))/(steps-2)
        wear = np.interp(phase, posts, offset+f*lean)
        stake_radius = np.interp(phase, posts, radii)*(1.-.21*f)
        z, bow = _course(phase, row, key, height*f, paired)
        # Reverse butt and tip, with a modest increase in girth for the more
        # open outer runs. Most wands are whole stems, a few expose a cleft.
        size = rng.uniform(.0087, .0125)*(1. if near else 1.19)
        if paired:
            size *= .861
        taper = 1.+(.48+.17*sin(3.49*row+key))*(span-.5)*bend
        radius = size*taper*(1.+.087*sin(phase*1.93+key+row))
        lateral = wear+bow+(stake_radius+radius*.66)*pressure*bend
        path = root+lateral[:, None]*side+z[:, None]*UP
        if row == steps-1:
            path[[0, -1], 2] += rng.uniform(.012, .035, 2)
        wand = key*43+row
        tint = np.array([.094, .067, .046])*rng.uniform(.69, 1.35)
        if (wand//3)%3 == 1:
            tint *= [.89, .97, 1.055]
        renewal = repaired and 4 <= row <= 7
        if renewal:
            tint = PALE*(.471+.086*sin(row))
        for idx in (0, -1):
            if idx == tied_end:
                continue
            # Differing lengths leave ragged joint lines between hurdles.
            extend = .64+.47*sin(3.51*wand+idx)+.17*cos(1.33*key+idx)
            inner = 1 if idx == 0 else -2
            path[idx] += extend*(path[idx]-path[inner])
            path[idx] += (.018*sin(wand+idx*3.9)*side+.012*cos(wand)*UP)
        if terminal is not None:
            # Deflect the few rods directly behind the gatepost lashing.
            fall = ramp(abs(phase-terminal), .833, .097)
            dz = path[:, 2]-keeper
            path[:, 2] += fall*np.sign(dz)*np.maximum(.0, .051-abs(dz))
        weaver(g, path, radius, tint, wand, renewal, near)


def weaver(g, path, radius, dye, key, stripped, near):
    """An oval rod, worn smooth where bent, trimmed at a shallow angle."""
    d = np.gradient(path, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]
    y = np.cross(d, UP)
    y /= np.linalg.norm(y, axis=1)[:, None]
    x = np.cross(y, d)
    # Add the end grain and a supporting row on each side of the cut.
    # Keep the actual points over every intervening stake.
    def rings(a):
        return np.pad(a, [(2, 2)]+[(0, 0)]*(a.ndim-1), 'edge')
    d, x, y, path = [rings(a) for a in (d, x, y, path)]
    r = rings(radius)[:, None]
    z = np.r_[.0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))][:, None]
    sides = 12 if near else 10
    angle = np.arange(sides)*TAU/sides+.753*key
    lean = np.zeros_like(r)
    lean[:3], lean[-3:] = 1., -1.
    size = np.ones_like(r)
    size[[0, 1, -2, -1], 0] = [.687, .943, .946, .742]
    edge = np.zeros_like(r)
    edge[[2, -3], 0] = .15
    rib = noise(2.76*sin(angle)+.61*z, 2.4*cos(angle)+z*1.272, key)
    peel = noise(z*7.37+.481*sin(angle), 1.787*cos(angle)+.135*z, key+12)
    wash = noise(z*2.317, cos(angle)+.663*sin(angle), key+59)
    pale = ramp(.64*rib+.596*peel+.453*wash, .512, .816)
    # A swell and a dark branch eye recur at irregular intervals along the rod.
    swell = ramp(sin(12.42*z+.71*wash+.736*key), .637, .961)
    eye = swell*ramp(cos(angle-.78*key-5.2*z), .681, .963)
    factor = 1.+.064*peel+.062*rib+.19*eye+.072*swell-.058*pale
    cut = (size*cos(angle+key)*.46+.053*rib+edge)*r*lean
    # Sparse shaved flats keep a strip of sapwood on one face. The rest
    # retain dark bark with scars and short lenticels in the osier map.
    cleft = (key % 11 == 2) or stripped
    flat = np.maximum(.0, sin(angle)-.35) if cleft else 0.
    a = r*size*factor*cos(angle)*(.914+.064*cos(z*4.3+key))
    b = r*size*factor*(sin(angle)-.96*flat)
    xyz = path[:, None]+x[:, None]*a[..., None]+y[:, None]*b[..., None]+d[:, None]*cut[..., None]
    pigment = colour(dye, np.maximum(.18, 1.+.31*rib+.25*peel+.237*wash-.63*eye+.14*swell))
    exposed = np.maximum(pale*.816, np.minimum(1., flat*3.7))
    pigment = mix(pigment, PALE*(.788 if stripped else .611), exposed)
    cutwood = colour(PALE, .63+.142*rib+.083*wash)
    rgb = np.where((size < 1.)[..., None], cutwood, pigment)
    g.grid(xyz, rgb, .014+.013*pale, .798+.062*peel-.094*pale, around=True,
           caps=True, end_rows=(1, 1), material=BARK if key % 7 == 1 and not cleft else WICKER)
