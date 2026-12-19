"""A small batch of hand-worked dough and meal at the nearer end."""
import numpy as np

from aperture_craft import TAU, colour, cos, noise, ramp, sin
from mathutils.bvhtree import BVHTree
from holding_baking_dust import stuck
from holding_baking_linen import supports

DOUGH = 32
RAW = np.array([.495, .336, .184])
DRY = np.array([.687, .563, .381])


def kneaded(g):
    """One closed batch. A fold has been drawn over and partly pressed down."""
    a = TAU*np.arange(264)/264
    radial = np.r_[.52, .67, .738, .793, .854, .899, .943, .978, .995,
                   1., .988, .965, .928, np.linspace(.908, .018, 69)][:, None]
    u, v = cos(a), sin(a)
    d = (abs(u)**2.46+abs(v)**2.46)**(-1./2.46)
    x = .149*radial*d*u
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
    px = x+swell*u-.025+.0031*sin(78.*z)
    py = y+.723*swell*v-.0054*cos(26.*x)
    # A diagonal return in the skin, with the broad heel of a hand beside it.
    line = x+.037-.43*y-.0081*sin(y*47.+.38)+.0017*pits
    fold = np.exp(-(line/.0059)**2)*ramp(y, -.067, -.041)*ramp(y, .093, .021)
    crest = np.exp(-((line+.015)/.014)**2)
    hollow = np.exp(-((x+.094)/.031)**2-((y+.018)/.048)**2)
    drag = np.exp(-((x+.085+.183*y+.004*sin(52*y))/.0037)**2)*ramp(y, -.03, .04)
    dent = np.zeros_like(px)
    for i in (-1., .0, 1.):
        dent += np.exp(-((x+.071+i*.018)/.0093)**2-((y-.031-i*.005)/.022)**2)
    pz = z+contact*(.002*rough+.0011*pits+.002*sin(29.*x-23.*y))
    curl = (x+.083+.17*y+.006*sin(57.*y)-.0012*pits)
    ridge = np.exp(-((curl+.012)/.013)**2)*ramp(y, -.061, -.003)
    groove = np.exp(-(curl/.0041)**2)*ramp(y, -.053, .029)
    pinch = np.exp(-((x+.02-.307*y)/.029)**2-((y-.051)/.024)**2)
    pz += press*(-.0169*fold+.011*crest-.004*drag-.009*hollow-.0039*dent+
                 .0074*ridge-.0052*groove-.0041*pinch)
    # A compressed, nubbly end and the wet return of the folded skin.
    px += press*(.0039*crest+.0063*ridge-.003*groove)
    py -= .0031*press*pinch
    xyz = np.stack((px, py, pz), axis=2)
    speck = noise(231.*x+.281*pits, 216.*y+.373*rough, 186)
    hand = np.exp(-((x+.086+.43*y)/.025)**2-((y-.023)/.068)**2)
    dust = ramp(.419*rough+.439*pits+.29*speck+.616*hand+.36*crest, .261, .738)
    dry = np.minimum(1., .78*dust+.319*hand)
    wet = (1.-dry)*ramp(.584*rough-.49*pits+.81*fold+.381*pinch, -.411, .472)
    tint = colour(RAW, 1.+.093*rough+.084*pits-.217*fold-.114*drag-.176*groove)
    tint += dry[..., None]*(DRY-RAW)
    tint *= (1.-.123*wet+.063*speck)[..., None]
    g.grid(xyz, tint, .026+.044*wet-.013*dry, .614+.217*dry-.192*wet,
           around=True, caps=True, cap_material=DOUGH, end_rows=(0, 67),
           material=DOUGH)


def batch(g, wood):
    kneaded(g)
    top = BVHTree.FromPolygons(np.concatenate(g.points).tolist(),
                               [row.tolist() for faces in g.faces for row in faces])
    stuck(g, top, [(-.113, .012, 34, .039, 1.83), (-.078, -.007, 41, .037, 1.18),
                   (-.091, .045, 27, .023, -.741), (-.141, -.026, 21, .029, .795)],
          308, True)
    stuck(g, supports(wood), [(-.172, .148, 31, .042, -.026),
                             (-.259, .071, 36, .039, 1.014),
                             (-.222, -.118, 27, .029, -.526),
                             (-.088, -.15, 16, .023, .033)],
          719, False)
    return g.object()
