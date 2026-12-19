"""A small batch of hand-worked dough and meal at the nearer end."""
import numpy as np

from aperture_craft import TAU, colour, cos, noise, ramp, sin
from holding_neighbours_forms import MEAL

DOUGH = 32
RAW = np.array([.42, .306, .181])
DRY = np.array([.559, .424, .276])


def kneaded(g):
    """One closed batch. A fold has been drawn over and partly pressed down."""
    a = TAU*np.arange(204)/204
    radial = np.r_[.52, .67, .738, .793, .854, .899, .943, .978, .995,
                   1., .988, .965, .928, np.linspace(.908, .025, 44)][:, None]
    u, v = cos(a), sin(a)
    d = (abs(u)**2.46+abs(v)**2.46)**(-1./2.46)
    x = .151*radial*d*u
    y = .088*radial*d*v
    bottom = [.02197, .02197, .0221, .02275, .024, .026, .0294, .0345,
              .0401, .047, .0545, .061, .067]
    z = np.r_[bottom, np.sqrt(1.-radial[len(bottom):, 0]**2)*.066+.044][:, None]
    contact = ramp(z, .022, .04)
    press = ramp(z, .041, .079)
    rough = noise(48.*x+8.*z, 37.*y+5.*z, 73)
    pits = noise(143.*x, 146.*y, 61)
    outline = sin(3.*a)+.59*cos(5.*a-.726)+.27*sin(11.*a+.364)
    swell = radial*(.0031*outline+.0028*rough+.012*sin(23.*y+21.*z))
    px = x+swell*u-.014+.002*sin(78.*z)
    py = y+.633*swell*v-.0037*cos(23.*x)
    # A diagonal return in the skin, with the broad heel of a hand beside it.
    line = x-.012-.41*y-.008*sin(y*48.+.44)
    fold = np.exp(-(line/.0053)**2)*ramp(y, -.067, -.041)*ramp(y, .093, .021)
    crest = np.exp(-((line+.016)/.012)**2)
    hollow = np.exp(-((x-.071)/.036)**2-((y+.007)/.047)**2)
    drag = np.exp(-((x+.085+.183*y+.004*sin(52*y))/.0037)**2)*ramp(y, -.03, .04)
    dent = np.zeros_like(px)
    for i in (-1., .0, 1.):
        dent += np.exp(-((x+.071+i*.018)/.0093)**2-((y-.031-i*.005)/.022)**2)
    pz = z+contact*(.002*rough+.0011*pits+.002*sin(29.*x-23.*y))
    pz += press*(-.0125*fold+.007*crest-.004*drag-.009*hollow-.0033*dent)
    xyz = np.stack((px, py, pz), axis=2)
    mealy = ramp(.712*rough+.288*pits+.19*crest, -.126, .454)
    tint = colour(RAW, 1.+.065*rough+.054*pits-.14*fold-.071*drag)
    tint += (.345*mealy)[..., None]*(DRY-RAW)
    g.grid(xyz, tint, .027-.012*mealy, .704+.089*mealy-.084*hollow,
           around=True, caps=True, cap_material=DOUGH, end_rows=(0, 42),
           material=DOUGH)


def dust(g, origin, half, axis, key):
    """Meal streak and a few larger fragments embedded in the support plane."""
    # Irregular tapers and a wipe through one side. Plane plus a return ring.
    u = TAU*np.arange(56)/56
    t = np.r_[.773, 1., .926, .799, .659, .47, .26, .094][:, None]
    a = np.array([np.cos(axis), np.sin(axis), .0])
    b = np.array([-a[1], a[0], .0])
    up = np.array([.0, .0, 1.])
    rough = noise(4.*cos(u)*t, 5.*sin(u)*t, key)
    r = t*(1.+.09*sin(5*u+.52)+.073*cos(9*u)+.29*rough)
    p = r*cos(u)*half[0]
    q = r*sin(u)*half[1]
    h = np.array([-.00011, .00003, .000239, .00086, .00119, .00184,
                  .00225, .00241])[:, None]*(1.+.34*rough)
    xyz = origin+p[:, :, None]*a+q[:, :, None]*b+h[:, :, None]*up
    tint = colour(DRY, 1.+.22*rough)
    g.grid(xyz, tint, .009, .907, around=True, caps=True, cap_material=MEAL,
           material=MEAL, end_rows=(0, 5))
    rng = np.random.default_rng(key)
    sizes = rng.uniform(.00095, .00257, 24)
    theta = TAU*np.arange(10)[None, :]/10
    for j, s in enumerate(sizes):
        angle = j*2.406+key
        p = origin+1.35*(half[0]*a*cos(angle)+half[1]*b*sin(angle))
        r = s*np.array([.74, .96, .83, .49])[:, None]
        z = np.array([-.00011, .0002, .29*s, .43*s])[:, None]
        xyz = p+(r*cos(theta))[:, :, None]*a+(.62*r*sin(theta))[:, :, None]*b
        xyz += z[:, :, None]*up
        g.grid(xyz, DRY*rng.uniform(.49, 1.11), .011, .884, around=True, caps=True,
               material=MEAL, cap_material=MEAL)


def batch(g):
    kneaded(g)
    dust(g, [.128, -.052, .022], [.029, .0075], .928, 731)
    dust(g, [.106, .072, .022], [.021, .0071], -.412, 514)
    return g.object()
