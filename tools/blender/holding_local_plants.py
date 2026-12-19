"""Original metre-scale September turf, herbs and tumbled chalk for the village.

The pieces are authored at z = 0. Native instances follow a tangent plane.
A stem below ground keeps a contact witness, while branches and forked
leaves join an existing stem. See docs/engineering/holding/local-growth.md.
"""
import numpy as np

from holding_margins import (BLADE, LEAF, PAIRED, ROSETTE, STRAW, TAU, UP, _Batch,
                             _along, _bearing, _mix, _tube, _unit)
from holding_routes import _smooth


# Family, number of distinct meshes and full-quality population.
TYPES = (
    ("Wet sedge", 2, 750),
    ("Chalk", 3, 1350),
    ("Wall", 2, 1800),
    ("Short edge", 2, 1650),
    ("Ribwort", 2, 950),
    ("Burnet", 2, 325),
    ("Daisy", 2, 425),
    ("Bent", 3, 2650),
    ("Grazed", 3, 3150),
    ("Rough pasture", 2, 1950),
)


class Patch(_Batch):
    def __init__(self, label, index):
        from holding_yard_surface import YardGroup
        self.group = YardGroup(f"Wayside | {label} {index+1:02d}")
        self.label = label
        self.feet, self.crowns = [], []
        self.attached = False

    def witnesses(self, xyz):
        # Each independent leaf or stem has to be in the soil and have
        # visible growth. Use real mesh points on both sides of the terrain.
        p = xyz.astype("f").reshape(len(xyz), -1, 3)
        self.feet.append(p[np.arange(len(p)), p[:, :, 2].argmin(1)])
        self.crowns.append(p[np.arange(len(p)), p[:, :, 2].argmax(1)])

    def add(self, xyz, *args, **kw):
        if len(xyz) and not self.attached:
            self.witnesses(xyz)
        super().add(xyz, *args, **kw)


class _Fringe(_Batch):
    """Rare close growth on irregular masonry splashes and steep verge lips."""

    def __init__(self, ground, name):
        from holding_yard_surface import YardGroup
        self.group = YardGroup("Wayside | "+name+" scattered shoots")
        self.ground = ground
        self.label = "Wall"

    def add(self, xyz, *args, **kw):
        if len(xyz):
            xyz[..., 2] += self.ground.height(xyz[..., 0], xyz[..., 1])
        super().add(xyz, *args, **kw)


def fringe(ground, name, xy, rng):
    """Build directly in the active scene, separately from local templates."""
    patch = _Fringe(ground, name)
    base = np.column_stack((xy, np.full(len(xy), -.035)))
    _grass(patch, rng, base, 6, .078, .368, .456)
    return patch.finish()


def _roots(rng, n, size, groups=4):
    """Tilted lobes of growth, each one a group of tussocks in its own right."""
    theta = rng.uniform(0., TAU, groups)
    spread = rng.uniform(.10, .74, groups)
    spread[0] = 0.
    x, y, _ = _along(theta, spread)[rng.integers(groups, size=n)].T
    x += rng.normal(0., .34, n)
    y += rng.normal(0., .31, n)
    x, y = x-x.mean()*.8, y-y.mean()*.8
    limit = np.maximum(1., np.hypot(x, y))
    return np.column_stack((x*size[0]/limit, y*size[1]/limit, np.full(n, -.035)))


def _grass(batch, rng, centres, count, height, age, crushed=0.):
    wet = batch.label == "Wet sedge"
    shadow = batch.label == "Wall"
    n = len(centres)*count
    order = np.arange(n) % count
    outer = order/(count-1.)
    turn = np.repeat(rng.uniform(0., TAU, len(centres)), count)
    theta = turn+order*(TAU/3.+.067 if wet else 2.396)+rng.normal(0., .199, n)
    base = np.repeat(centres, count, axis=0)
    base += _along(theta, (.005+.022*outer)*rng.uniform(.58, 1.2, n))
    fade = np.repeat(rng.uniform(age-.19, age+.11, len(centres)), count)
    fade = np.clip(fade+.22*outer+rng.uniform(-.17, .14, n), 0., 1.)
    dead = rng.random(n) < fade*.35
    worn = rng.random(n) < crushed
    length = np.repeat(rng.uniform(.69, 1.19, len(centres)), count)
    length *= height*rng.uniform(.72, 1.23, n)
    length[worn] *= .76
    length = np.maximum(.060, length)
    curl = .073+.59*outer+.18*dead+rng.uniform(-.027, .089, n)
    t = np.array([0., .19, .34, .57, .75, .9, 1.])
    turn = rng.uniform(-.65, .64, (n, 1))
    az = theta[:, None]+turn*t**2
    radius = length[:, None]*(.044*t+curl[:, None]*t**1.76)
    rise = length[:, None]*(t+.22*t*(1.-t)-.96*curl[:, None]**1.74*t**3)
    rise += .035*(1.-(1.-t)**4)
    line = base[:, None]+UP*rise[:, :, None]+_along(az, radius)
    line += (.072*length[:, None]*t**2)[:, :, None]*[1., -.43, 0.]
    tangent = _unit(np.gradient(line, axis=1))
    face = _unit(np.cross(_bearing(az+.5*np.pi+.92*t*turn), tangent))
    side = np.cross(tangent, face)
    width = rng.uniform(.00155, .00361, (n, 1))*(1.17 if wet else 1.)
    width = width*(.75+.29*np.sin(np.pi*t)-.70*t**3)
    width[worn, -1] = .77*width[worn, -2]
    kink = rng.uniform(-.0036, .0046, (n, 1))*worn[:, None]
    rib = line+face*(width*(.58-.29*t))[:, :, None]
    edge = side*width[:, :, None]
    blade = np.stack((line-edge, rib, line+edge), axis=2)
    blade[:, -1, 0] += tangent[:, -1]*kink
    blade[:, -1, 2] -= tangent[:, -1]*kink
    if wet:
        live = _mix([.054, .142, .077], [.147, .176, .082], fade)
    elif shadow:
        live = _mix([.045, .106, .025], [.131, .139, .045], fade)
    else:
        live = _mix([.051, .126, .022], [.183, .167, .048], fade)
    straw = _mix([.148, .102, .036], [.361, .269, .113], fade)
    age_tip = _smooth(.62, 1., t+.39*(fade[:, None]-.5))*fade[:, None]
    tint = _mix(live[:, None], straw[:, None], age_tip)
    tint[dead] = straw[dead, None]
    tint *= (.53+.66*t)[:, None]
    tint = tint[:, :, None]*np.array([.89, 1.13, .96])[:, None]
    for use, family in ((~dead, BLADE), (dead, STRAW)):
        batch.add(blade[use], tint[use], family, .016, .764)


def _panicles(batch, rng, centres):
    """Loose spent grass heads with spreading branchlets on the upper culm."""
    n = len(centres)
    t = np.array([0., .31, .53, .705, .79, .83, .90, .95, 1.])
    height = rng.uniform(.257, .367, (n, 1))
    az = rng.uniform(0., TAU, n)
    sweep = _along(az, rng.uniform(.041, .135, n))
    axis = centres[:, None]+sweep[:, None]*(t**1.94)[:, None]+UP*(height*t)[:, :, None]
    r = rng.uniform(.00087, .00131, (n, 1))*(1.13-.89*t)
    colour = _mix([.112, .133, .044], [.284, .182, .065], _smooth(.41, .88, t))
    _tube(batch, axis, r, colour[None]*rng.uniform(.77, 1.21, (n, 1, 1)), STRAW, sides=5)
    # Branches start inside their parent tube, at actual ring centres.
    batch.attached = True
    ranks = np.array([3, 3, 3, 4, 4, 5, 5, 6, 7])
    origin = axis[:, ranks].reshape(-1, 3)
    a = np.repeat(az, len(ranks))+np.arange(len(origin))*2.391+rng.normal(0., .22, len(origin))
    L = np.tile(1.-t[ranks], n)*rng.uniform(.118, .196, len(origin))+.009
    s = np.array([0., .52, .75, .855, 1.])
    reach = _along(a, L*rng.uniform(.52, 1.16, len(origin)))
    height = L*rng.uniform(.59, 1.31, len(origin))
    axis = origin[:, None]+reach[:, None]*s[:, None]+UP*(height[:, None]*s**1.38)[:, :, None]
    r = rng.uniform(.00084, .00121, (len(origin), 1))*[.36, .21, .35, 1.03, .113]
    pigment = _mix([.181, .106, .046], [.317, .232, .086], s)
    _tube(batch, axis, r, pigment[None]*rng.uniform(.67, 1.3, (len(origin), 1, 1)),
          STRAW, sides=4)
    batch.attached = False


def _spikes(batch, rng, centres, kind):
    """One continuous stalk including its seed head, drawn at actual scale."""
    n = len(centres)
    wet, burnet = kind == "Wet sedge", kind == "Burnet"
    t = np.r_[0., .27, .49, .67, .78, .823, .86, .904, .939, .972, .991, 1.]
    if wet:
        shape = [1.43, 1.29, 1.11, .85, .71, .84, 2.34, 1.87, 1.86, 1.16, .82, .14]
        chroma = [.071, .041, .017]
        length = [.233, .319]
    elif burnet:
        t[5:] = [.91, .947, .959, .969, .983, .993, 1.]
        shape = [1.45, 1.32, 1.05, .99, .89, .82, .89, 3.44, 4.07, 3.45, 1.93, .17]
        chroma = [.135, .040, .025]
        length = [.235, .355]
    else:
        shape = [1.34, 1.18, .994, .87, .80, .95, 2.43, 2.98, 2.86, 2.69, 1.82, .22]
        chroma = [.125, .068, .022]
        length = [.188, .305]
    h = rng.uniform(*length, (n, 1))
    a = rng.uniform(0., TAU, n)
    sweep = _along(a, rng.uniform(.038, .106, n))
    line = centres[:, None]+sweep[:, None]*(t**1.42)[:, None]+UP*(h*t)[:, :, None]
    green = [.067, .119, .047] if wet else [.103, .136, .035]
    radii = rng.uniform(.00110, .00149, (n, 1))*shape
    colour = _mix(green, chroma, _smooth(t[5], t[7], t))
    _tube(batch, line, radii, colour[None]*rng.uniform(.86, 1.17, (n, 1, 1)), STRAW,
          sides=6 if wet else 8, angular=wet)
    # Narrow, pointed scale bracts sprout directly from the spike. Varying
    # their lightness keeps ribwort heads legible as seeds on a dark core.
    batch.attached = True
    k = np.repeat(np.arange(7, 11), 4)
    origin = line[:, k].reshape(-1, 3)
    phase = np.repeat(a, len(k))+np.arange(len(origin))*2.392
    growth = radii[:, k].reshape(-1)*rng.uniform(1.16, 1.49, len(origin))
    slant = _unit(line[:, k+1]-line[:, k]).reshape(-1, 3)
    shoulder = _unit(np.cross(slant, _bearing(phase)))
    tip = _unit(np.cross(shoulder, slant))
    blade = origin[:, None]+(tip*growth[:, None])[:, None]*np.array([0., 1., .94])[:, None]
    blade += (slant*growth[:, None])[:, None]*np.array([0., .42, 1.39])[:, None]
    side = shoulder[:, None]*growth[:, None, None]*np.array([.06, .34, .024])[:, None]
    tint = np.asarray(chroma)*rng.uniform(.92, 1.94, (len(origin), 1, 1, 1))
    batch.add(np.stack((blade-side, blade+side), axis=2), tint, STRAW, .018, .734)
    batch.attached = False


def _rosettes(batch, rng, centres, count, daisy=False):
    """A springing rosette with low spoon leaves or a strongly ridged lance."""
    n = len(centres)*count
    rank = np.arange(n) % count
    outer = rank/(count-1.)
    origin = np.repeat(centres, count, axis=0)
    theta = np.repeat(rng.uniform(0., TAU, len(centres)), count)+rank*2.390
    theta += rng.normal(0., .143, n)
    t = np.array([0., .18, .31, .43, .59, .72, .83, .94, 1.])
    if daisy:
        length = rng.uniform(.038, .061, (n, 1))
        width = rng.uniform(.0062, .011, (n, 1))*[.08, .13, .21, .34, .67, 1., .93, .69, .12]
        shape = np.array([-1., -.52, 0., .52, 1.])
        fold = np.array([.14, .09, .19, .07, .155])
        tint = np.array([.89, .98, 1.14, .95, .87])
    else:
        length = rng.uniform(.074, .141, (n, 1))
        width = rng.uniform(.0066, .0137, (n, 1))*[.084, .19, .53, .76, 1., .86, .62, .35, .036]
        shape = np.array([-1., -.61, -.32, 0., .32, .61, 1.])
        fold = np.array([.18, .216, .011, .197, .036, .23, .103])
        tint = np.array([.88, 1.122, .97, 1.22, .92, 1.16, .89])
    a = theta[:, None]+rng.uniform(-.34, .39, (n, 1))*t
    reach = length*(.56+.52*outer[:, None])*t**1.28
    rise = .049*(1.-(1.-t)**5)+length*(t-.43*t**2-.42*outer[:, None]*t**3)
    mid = origin[:, None]+_along(a, reach)+UP*rise[:, :, None]
    side = _bearing(a+np.pi*.5)
    xyz = mid[:, :, None]+side[:, :, None]*(shape*width[:, :, None])[:, :, :, None]
    wave = .13*np.sin(15.2*t[None, :]+theta[:, None])
    xyz += UP*(width[:, :, None]*(fold+wave[:, :, None]*shape**2))[:, :, :, None]
    dry = np.clip(.63*outer+rng.uniform(-.07, .29, n), 0., 1.)
    colour = _mix([.037, .124, .026], [.149, .145, .039], dry)
    rgb = colour[:, None, None]*(.71+.49*t)[:, None, None]*tint[:, None]
    batch.add(xyz, rgb, ROSETTE, .019, .715)


def _daisies(batch, rng, centres):
    """Short simple scapes ending in yellow disks under uneven white rays."""
    n = len(centres)
    a = rng.uniform(0., TAU, n)
    t = np.array([0., .33, .59, .82, .912, .942, .96, .984, 1.])
    h = rng.uniform(.083, .128, (n, 1))
    mid = centres[:, None]+_along(a, rng.uniform(.009, .041, n))[:, None]*(t**1.35)[:, None]
    mid += UP*(h*t)[:, :, None]
    r = rng.uniform(.00088, .00119, (n, 1))*[.97, .91, .81, .87, 1.16, 3.84, 4.32, 3.66, .37]
    colour = _mix([.068, .103, .021], [.66, .37, .029], _smooth(.942, .957, t))
    _tube(batch, mid, r, np.broadcast_to(colour, mid.shape), STRAW, sides=10)
    # Two staggered whorls. Each petal begins inside the receptacle.
    batch.attached = True
    count = 17
    theta = np.repeat(a, count)+np.arange(count*n)*2.39+rng.normal(0., .049, count*n)
    normal = np.repeat(_unit(mid[:, -1]-mid[:, -2]), count, axis=0)
    ray = _unit(np.cross(normal, _bearing(theta)))
    side = np.cross(ray, normal)
    s = np.array([0., .31, .59, .86, .96, 1.])
    length = rng.uniform(.009, .0144, (count*n, 1))
    tip = rng.uniform(-.43, .44, (count*n, 1))
    bend = length*(.21*s+tip*s**1.74)
    line = np.repeat(mid[:, 5], count, axis=0)[:, None]+ray[:, None]*(length*s)[:, :, None]
    line += normal[:, None]*bend[:, :, None]
    width = length*np.array([.02, .083, .104, .118, .098, .048])
    flank = side[:, None]*width[:, :, None]
    ridge = line-normal[:, None]*width[:, :, None]*.23
    xyz = np.stack((line-flank, ridge, line+flank), axis=2)
    rose = rng.uniform(0., .28, (count*n, 1))*s**2
    rgb = _mix([.762, .722, .615], [.65, .122, .141], rose)
    batch.add(xyz, rgb[:, :, None]*np.array([.91, 1., .97])[:, None], LEAF, .014, .767)
    batch.attached = False


def _burnet(batch, rng, centres):
    """Paired, toothed pinnae sprout along a curved red-tinged leaf axis."""
    count = 7
    n = len(centres)*count
    theta = np.repeat(rng.uniform(0., TAU, len(centres)), count)+np.arange(n)*2.39
    theta += rng.normal(0., .184, n)
    origin = np.repeat(centres, count, axis=0)
    t = np.array([0., .18, .31, .43, .556, .68, .798, .91, .98, 1.])
    L = rng.uniform(.087, .144, (n, 1))
    line = origin[:, None]+_along(theta[:, None], L*t**1.49)
    line += UP*(.058*(1.-(1.-t)**4)+L*(t-.50*t*t-.24*t**3))[:, :, None]
    r = rng.uniform(.00076, .00111, (n, 1))*(1.-.65*t)
    colour = _mix([.116, .041, .024], [.097, .132, .053], t)
    _tube(batch, line, r, np.broadcast_to(colour, line.shape), PAIRED, sides=4)
    batch.attached = True
    nodes = np.array([3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8])
    direction = np.array([-1, 1, -1, 1, -1, 1, -1, 1, -1, 1, 0])
    base = line[:, nodes].reshape(-1, 3)
    m = len(base)
    a = np.repeat(theta, len(nodes))+np.tile(direction, n)*1.19+rng.normal(0., .132, m)
    length = rng.uniform(.012, .019, (m, 1))
    tilt = rng.uniform(-.11, .64, (m, 1))
    s = np.array([0., .14, .27, .34, .49, .56, .72, .77, .92, 1.])
    mid = base[:, None]+_along(a[:, None], length*s)
    mid += UP*(length*(tilt*s+.12*np.sin(np.pi*s)))[:, :, None]
    width = length*[.012, .141, .293, .218, .355, .268, .349, .201, .224, .032]
    roll = rng.uniform(-.32, .21, m)
    side = _unit(_bearing(a+.5*np.pi)+UP*roll[:, None])
    edge = side[:, None]*width[:, :, None]
    xyz = np.stack((mid-edge, mid+UP*.184*width[:, :, None], mid+edge), axis=2)
    rgb = _mix([.047, .108, .036], [.104, .155, .063], rng.random(m))
    rgb = rgb[:, None, None]*(.78+.39*s)[:, None, None]*np.array([.87, 1.14, .95])[:, None]
    batch.add(xyz, rgb, PAIRED, .015, .751)
    batch.attached = False


def _chalk(batch, rng, index):
    """Uneven bedding faces, flaked margins and an occasional darker clast."""
    from holding_yard_surface import STONE
    centres = _roots(rng, (4, 6, 3)[index], (.166, .094), 2)
    centres[0, :2] = 0.
    for j, centre in enumerate(centres):
        n = rng.integers(6, 10)
        theta = (np.arange(n)+rng.uniform(-.19, .19, n))*TAU/n
        shape = rng.uniform(.79, 1.19, n)
        outline = _along(theta, shape)
        radius = rng.uniform(.0124, .0253) if j else rng.uniform(.029, .044)
        scale = np.array([radius, radius*rng.uniform(.52, .84), 0.])
        taper = np.array([.66, 1., .96, .77, .44])[:, None]
        contour = taper*rng.uniform(.89, 1.115, (len(taper), n))
        p = outline[None]*contour[:, :, None]*scale
        p[:, :, 2] = np.array([-.016, -.007, .003, .0065, .009])[:, None]
        p[:, :, 2] += rng.uniform(-.001, .001, (len(taper), n))
        p[:, :, 2] += .103*p[:, :, 0]+.077*p[:, :, 1]
        p[:, :, 2] *= rng.uniform(.91, 1.43)
        p[:, :, :2] += centre[:2]
        base = [.311, .272, .211] if rng.random() > .23 else [.104, .094, .079]
        rgb = base*rng.uniform(.71, 1.29, (len(taper), n, 1))
        rgb *= np.array([.68, .71, .87, 1.02, 1.10])[:, None, None]
        batch.group.grid(p, rgb, gloss=.019, rough=.816, around=True, caps=True,
                         material=STONE, cap_material=STONE)
        batch.witnesses(p[None])


def _fringe(batch, rng, span, count):
    """Taper a clump into irregular, shorter grazing beyond the main crowns."""
    a = rng.uniform(0., TAU, count)
    r = rng.uniform(.51, 1., count)
    x, y, _ = _along(a, r).T
    bases = np.column_stack((x*span[0], y*span[1], np.full(count, -.035)))
    _grass(batch, rng, bases, 5, .086, .446, .62)


def _pasture(batch, rng, index):
    """Loose, shallow-rooted fans and groups of shorter grazed neighbours."""
    n = 88
    theta = rng.uniform(0., TAU, n)
    reach = np.sqrt(rng.uniform(.01, 1., n))
    x, y, _ = _along(theta, reach).T
    axes = (.868, .692) if index == 0 else (.906, .514)
    base = np.column_stack((x*axes[0], y*axes[1], np.full(n, -.035)))
    base[:-1:3, :2] = .5*(base[1::3, :2]+base[:-1:3, :2])
    # A ragged outer edge helps adjacent patches flow together. Keep a
    # few smaller tufts inside the high growth as well.
    height = (.186, .144)[index]
    outer = (reach > .83) | (rng.random(n) < .12)
    _grass(batch, rng, base[~outer], 7, height, (.35, .477)[index], .244)
    _grass(batch, rng, base[outer], 6, height*.71, .404, .431)


def prototype(label, index, seed):
    rng = np.random.default_rng(seed)
    patch = Patch(label, index)
    if label == "Grazed":
        centres = _roots(rng, 28, (.371, .251))
        _grass(patch, rng, centres, 12, (.095, .126, .103)[index], (.29, .46, .34)[index], .57)
        _fringe(patch, rng, (.432, .339), 12)
    elif label == "Bent":
        centres = _roots(rng, 27, (.381, .288))
        _grass(patch, rng, centres, 12, (.184, .159, .206)[index], (.33, .54, .42)[index], .19)
        _panicles(patch, rng, centres[:(7, 4, 6)[index]])
        _fringe(patch, rng, (.427, .337), 11)
    elif label == "Wall":
        centres = _roots(rng, 24, (.216, .137))
        _grass(patch, rng, centres, 11, (.143, .199)[index], (.208, .265)[index], .13)
        _fringe(patch, rng, (.281, .194), 10)
    elif label == "Short edge":
        centres = _roots(rng, 17, (.085, .048))
        _grass(patch, rng, centres, 9, (.083, .071)[index], (.51, .37)[index], .73)
        _fringe(patch, rng, (.139, .098), 7)
    elif label == "Wet sedge":
        centres = _roots(rng, 23, (.289, .197))
        _grass(patch, rng, centres, 14, (.229, .264)[index], (.14, .215)[index], .075)
        _spikes(patch, rng, centres[:4], label)
    elif label == "Ribwort":
        centres = _roots(rng, 4, (.158, .134))
        _rosettes(patch, rng, centres, 10)
        _spikes(patch, rng, np.repeat(centres, 2, axis=0), label)
        _grass(patch, rng, _roots(rng, 9, (.146, .13)), 8, .113, .31, .35)
    elif label == "Daisy":
        centres = _roots(rng, 5, (.166, .115))
        _rosettes(patch, rng, centres, 9, daisy=True)
        _daisies(patch, rng, centres[:(2, 4)[index]])
        _grass(patch, rng, _roots(rng, 12, (.163, .133)), 9, .094, .245, .46)
    elif label == "Burnet":
        centres = _roots(rng, 2, (.142, .131))
        _burnet(patch, rng, centres)
        _spikes(patch, rng, centres[:1+index], label)
        _grass(patch, rng, _roots(rng, 10, (.127, .143)), 7, .126, .26, .24)
    elif label == "Chalk":
        _chalk(patch, rng, index)
    elif label == "Rough pasture":
        _pasture(patch, rng, index)
    else:
        raise KeyError(label)
    v = np.concatenate(patch.group.points)
    patch.radius = float(np.hypot(v[:, 0], v[:, 1]).max())
    return patch
