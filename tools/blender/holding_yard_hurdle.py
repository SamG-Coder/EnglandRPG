"""Coppice stakes and unpeeled weavers at the H01 lane frontage."""
import numpy as np

from aperture_craft import TAU, basis, colour, cos, mix, noise, ramp, sin
from holding_yard_forms import UP, PALE
from holding_yard_surface import BARK, WICKER


def stake(g, p, q, radius, end, dye, key, short=False):
    """A tapering rod with a clipped branch, torn rind and a sloping axe cut."""
    length, axis, x, y = basis(q-p)
    sides = 16 if short else 26
    angle = np.arange(sides)*TAU/sides+.17*key
    annuli = np.array([.84, .53, .18]) if short else np.array([.931, .867, .704, .526, .36, .166])
    body = np.linspace(.0, .954, 6 if short else 29)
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


def weaver(g, path, radius, dye, key, stripped):
    """Weathered rod, worn smooth where bent, trimmed at a shallow angle."""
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
    angle = np.arange(16)*TAU/16.+.753*key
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
    factor = 1.+.037*peel+.048*rib+.13*eye+.063*swell-.058*pale
    cut = (size*cos(angle+key)*.46+.053*rib+edge)*r*lean
    a, b = r*size*factor*cos(angle)*.935, r*size*factor*sin(angle)
    xyz = path[:, None]+x[:, None]*a[..., None]+y[:, None]*b[..., None]+d[:, None]*cut[..., None]
    pigment = colour(dye, 1.+.243*rib+.179*peel+.198*wash-.517*eye+.112*swell)
    pigment = mix(pigment, PALE*(.848 if stripped else .525), pale*.716)
    cutwood = colour(PALE, .63+.142*rib+.083*wash)
    rgb = np.where((size < 1.)[..., None], cutwood, pigment)
    g.grid(xyz, rgb, .014+.013*pale, .798+.062*peel-.094*pale, around=True,
           caps=True, end_rows=(1, 1), material=BARK if key % 4 == 1 and not stripped else WICKER)
