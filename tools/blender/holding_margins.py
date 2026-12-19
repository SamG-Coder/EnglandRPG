"""Rooted vegetation for the church pond, western landing and spring margins.

W2 pp. 175–176 and 190–195 supply local habitat evidence and analogues.
September habit, densities and bank clearings are reconstruction choices.
See docs/engineering/holding/margins.md. Run with BlenderCLI for the contact
checks. Normal integration calls make(ground) on the routed terrain.
"""
from pathlib import Path
import sys

import numpy as np

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import holding_bank_detail as detail
from holding_routes import BANK_PATH, ROAD, WATER, _distance, _noise, _shore_distance, _smooth


# Point-domain families registered in the native craft material packer.
STRAW, LEAF, BLADE, PAIRED, ROSETTE, STUBBLE = 7, 9, 18, 20, 21, 22
TAU = np.pi*2.
UP = np.array([0., 0., 1.])
LANDING = np.array([(-66.3, -298.), (-64.8, -300.8), (-65.5, -302.)])


def _unit(v):
    return v/np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1.e-12)


def _mix(a, b, t):
    return np.asarray(a)+(np.asarray(b)-a)*t[..., None]


def _bearing(angle):
    return np.stack((np.cos(angle), np.sin(angle), np.zeros_like(angle)), axis=-1)


def _along(angle, scale):
    return _bearing(angle)*scale[..., None]


def _height(ground, xy):
    return ground.height(xy[..., 0], xy[..., 1])


def _root(ground, xy, bury):
    return np.column_stack((xy, _height(ground, xy)-bury))


def _redirect(ground, axes):
    """Shorten outward bends facing a steep bank, keeping each foot fixed."""
    stems = axes[:, 1:]
    delta = _height(ground, stems)-stems[:, :, 2]
    against = delta.max(1) > -.003
    if against.any():
        root = axes[against, :1, :2]
        scale = np.clip(.031/(delta[against].max(1)+.041), .11, .95)
        stems[against, :, :2] = root+(stems[against, :, :2]-root)*scale[:, None, None]
        stems[against, :, 2] = np.maximum(stems[against, :, 2],
                                          _height(ground, stems[against])+.008)


def _clear(x, y):
    """Plan distance to the landing and the two incoming treads."""
    return np.minimum.reduce((_distance(x, y, BANK_PATH), _distance(x, y, ROAD[-5:]),
                              _distance(x, y, LANDING)))


def _habitat(ground, rng):
    # Start with a strip of actual mesh samples on either side of the water.
    # A flat map offset would send roots into the air at the steeper shelves.
    x, y = rng.uniform([-83., -426.], [-28., -284.], (118000, 2)).T
    d = _shore_distance(x, y)
    use = (d > -1.45) & (d < 4.45)
    x, y, d = x[use], y[use], d[use]
    z = ground.height(x, y)-WATER
    # The western approach has more grazing and edge wear. The quieter
    # spring-fed margins support longer continuous patches.
    reach = _smooth(-330., -308., y)*_smooth(-49., -61., x)
    neck = _smooth(-328., -371., y)
    shelter = _smooth(-.64, .61, .78*_noise(x/3., y/4.3, 16)+.51*_noise(x/.9, y/1.2, 26))
    bare = np.hypot((x+62.6)*.51, y+302.)
    # Leave a short accessible sightline through the wet fringe at the
    # landing. Other tongues of bare mud separate neighbouring colonies.
    open_bank = _smooth(.84, 2.04, bare)
    clear = _clear(x, y)
    return np.column_stack((x, y, d, z, reach, neck, shelter, open_bank, clear))


def _colony(ground, rng, site, count, children, elevation, spread, key, *, low=False):
    """Select wet pockets then place subsidiary crowns along their contours."""
    x, y, d, z, near, neck, shelter, opening, free = site.T
    lower, centre, upper = elevation
    moisture = _smooth(lower, centre, z)*_smooth(upper, centre, z)
    population = .20+1.78*near+.12*neck
    patch = np.clip(.64+.47*_noise(x/1.69, y/2.81, key), .05, 1.)
    clearance = .72 if low else 1.16
    likelihood = (population*moisture*patch*(.062+.94*shelter**1.46)*opening
                  *_smooth(clearance, clearance+.53, free))
    if upper > .65:
        # Bank grasses extend up the slope, rooted in the surviving sward.
        likelihood *= np.clip(ground.cover(x, y), 0., 1.)
    chosen = rng.choice(len(x), size=int(np.ceil(count/children)), replace=False,
                        p=likelihood/likelihood.sum())
    chosen = np.repeat(chosen, children)[:count]
    centres = site[chosen, :2]
    # Use the mesh gradient itself, including the secondary side pools.
    fx = _height(ground, centres+[.23, 0.])-_height(ground, centres-[.23, 0.])
    fy = _height(ground, centres+[0., .23])-_height(ground, centres-[0., .23])
    angle = np.arctan2(fy, fx)
    along = rng.normal(0., spread, len(centres))
    across = rng.normal(0., .42*spread, len(centres))
    offset = _along(angle+np.pi*.5, along)+_along(angle, across)
    offset[::children] *= .053
    xy = centres+offset[:, :2]
    z = _height(ground, xy)-WATER
    x, y = xy.T
    use = ((z > lower) & (z < upper) & (_clear(x, y) > clearance) &
           (np.hypot((x+62.6)*.51, y+302.) > .91))
    if upper > .65:
        use &= ground.cover(x, y) > .30
    # Keep colour and height coherent within each growing patch.
    vigour = (.69+.24*shelter[chosen]+rng.uniform(-.13, .12, count))
    dry = np.clip(.34-.18*near[chosen]+.21*_noise(x/1.7, y/2.4, 7)+
                  .18*(z-centre)/(upper-lower)+rng.uniform(-.11, .11, count), .024, .85)
    return np.column_stack((xy, vigour, dry, angle, near[chosen]))[use]


class _Batch:
    """Vectorised surface sections, all with independent metre charts."""

    def __init__(self, name):
        from holding_yard_surface import YardGroup
        self.group = YardGroup("Pond | "+name)

    def add(self, xyz, rgb, family, gloss=.013, rough=.78, *, around=False):
        if not len(xyz):
            return
        from aperture_craft import quads
        group = self.group
        if not around:
            xyz, rgb, family, gloss, rough = detail.finish(
                group.name, xyz, rgb, family, gloss, rough)
        n, rows, cols = xyz.shape[:3]
        size = rows*cols
        faces = quads(rows, cols, around).astype("i4")
        faces = faces[None]+(group.first+size*np.arange(n, dtype="i4"))[:, None, None]
        info = np.empty((n, rows, cols, 5), "f")
        info[..., :3] = np.clip(rgb, .003, .91)
        info[..., 3] = gloss
        info[..., 4] = rough
        # Centre the rib on every two-sided leaf. For a round stem fold the
        # perimeter at the back, sharing normals and avoiding an extra seam.
        mid = xyz.mean(axis=2)
        chart = np.full((n, rows, cols, 3), family, "f")
        along = np.linalg.norm(np.diff(mid, axis=1), axis=-1)
        chart[:, 0, :, 1] = 0.
        chart[:, 1:, :, 1] = along.cumsum(1)[:, :, None]
        width = np.linalg.norm(np.diff(xyz, axis=2), axis=-1)
        u = np.concatenate((np.zeros((n, rows, 1)), width.cumsum(2)), axis=2)
        half = cols//2
        if around:
            circumference = u[:, :, -1]+np.linalg.norm(xyz[:, :, 0]-xyz[:, :, -1], axis=-1)
            ratio = u[:, :, half]/np.maximum(circumference-u[:, :, half], 1.e-9)
            u[:, :, half+1:] = (circumference[:, :, None]-u[:, :, half+1:])*ratio[:, :, None]
        else:
            u -= u[:, :, half:half+1].copy()
        chart[..., 0] = u
        if family in detail.FAMILY:
            detail.chart(chart, xyz)
        elif family not in (LEAF, PAIRED, ROSETTE):
            phase = np.remainder(mid[:, 0, :2], (.445, .325))
            chart[..., :2] += phase[:, None, None]
        group.points.append(xyz.reshape(-1, 3).astype("f"))
        group.colours.append(info.reshape(-1, 5))
        group.charts.append(chart.reshape(-1, 3))
        group.faces.append(faces.reshape(-1, 4))
        group.first += n*size

    def finish(self):
        return self.group.object()


def _tube(batch, line, radius, pigment, family, *, sides=6, angular=False,
          gloss=.016, rough=.71):
    """Round rush, square herb or three-ridged sedge culm."""
    tangent = _unit(np.gradient(line, axis=1))
    # A shared reference across each bent stalk avoids end-to-end flips.
    axes = np.eye(3)[np.max(abs(tangent), axis=1).argmin(1)]
    a = _unit(np.cross(tangent, axes[:, None]))
    b = np.cross(tangent, a)
    phase = np.arange(sides)*TAU/sides
    scale = 1.+.043*np.cos(phase*3.+.84)
    if angular:
        scale = np.where(np.arange(sides) % 2, .55, 1.)
    circle = a[:, :, None]*np.cos(phase)[:, None]+b[:, :, None]*np.sin(phase)[:, None]
    xyz = line[:, :, None]+circle*(radius[:, :, None]*scale)[:, :, :, None]
    rgb = pigment[:, :, None]*(.956+.064*np.sin(phase*2.+.44))[:, None]
    batch.add(xyz, rgb, family, gloss, rough, around=True)


def _blades(ground, rng, roots, *, sedge):
    """A folded, twisting leaf. Outer blades bend further than young growth."""
    group = _Batch("sedge fans and bent tips" if sedge else "bank grasses and grazed tufts")
    count, rows = (15, 7) if sedge else (8, 5)
    x, y, growth, dry, slope, near = np.repeat(roots, count, axis=0).T
    n = len(x)
    order = np.arange(n) % count
    outer = order/(count-1.)
    # Three-ranked leaves in the sedge crowns, irregular rotations in turf.
    turn = np.repeat(rng.uniform(0., TAU, len(roots)), count)
    theta = turn+(TAU/3.+.13 if sedge else 2.39)*order+rng.normal(0., .209, n)
    radius = (.011+.052*outer if sedge else .011+.026*outer)*rng.uniform(.51, 1.25, n)
    xy = np.column_stack((x, y))+_along(theta, radius)[:, :2]
    root = _root(ground, xy, .012 if sedge else .008)
    L = (rng.uniform(.35, .78, n) if sedge else rng.uniform(.092, .289, n))*growth
    half = (rng.uniform(.0035, .0078, n) if sedge else rng.uniform(.0024, .0049, n))
    half *= .75+.27*growth
    thatch = (rng.random(n) < .05+.25*dry+.10*outer**3)
    curl = .10+.63*outer+rng.uniform(-.05, .13, n)+.19*thatch
    twist = rng.uniform(-.77, .84, n)
    theta = theta[:, None]
    t = np.linspace(0., 1., rows)
    az = theta+twist[:, None]*t**2*.37
    reach = L[:, None]*(.13*t+curl[:, None]*t**1.76)
    rise = L[:, None]*(t+.28*t*(1.-t)-curl[:, None]**1.65*t**3*.98)
    rise *= np.where(thatch, .61, 1.)[:, None]
    spine = root[:, None]+_along(az, reach)+UP*rise[:, :, None]
    _redirect(ground, spine)
    edge = _bearing(az+np.pi/2.+twist[:, None]*t*.72)
    tangent = _unit(np.gradient(spine, axis=1))
    axis = _unit(np.cross(edge, tangent))
    edge = np.cross(tangent, axis)
    taper = .78+.27*np.sin(np.pi*t)-.75*t**3
    widths = half[:, None]*taper
    midrib = spine+axis*(widths*(.49-.31*t))[:, :, None]
    side = edge*widths[:, :, None]
    xyz = np.stack((spine-side, midrib, spine+side), axis=2)
    aged = np.clip(dry+rng.uniform(-.12, .22, n), 0., 1.)
    pigment = _mix([.036, .113, .034], [.17, .196, .048], aged)
    if not sedge:
        pigment = _mix([.065, .129, .023], [.249, .206, .055], aged)
    green = pigment[:, None]*(.67+.57*t)[None, :, None]
    brown = _mix([.139, .079, .027], [.375, .253, .097], aged)
    burned = _smooth(.68, 1.07, t+.14*(aged[:, None]-.5))*(.17+aged[:, None]*.83)
    live = _mix(green, brown[:, None], burned)
    live[thatch] = brown[thatch, None]*(.77+.32*t)[None, :, None]
    rgb = live[:, :, None]*np.array([.91, 1.13, .95])[:, None]
    for keep, code in ((~thatch, BLADE), (thatch, STRAW)):
        group.add(xyz[keep], rgb[keep], code, .016, .729 if sedge else .786)
    group.finish()


def _spikes(ground, rng, roots):
    """Three-ridged flowering stalks, lateral nutlets and a darker top spike."""
    group = _Batch("sedge fruit, bracts and angled culms")
    selected = roots[rng.random(len(roots)) < .17+.27*roots[:, 5]]
    x, y, growth, dry, angle, _ = selected.T
    n = len(x)
    base = _root(ground, selected[:, :2], .014)
    height = growth*rng.uniform(.49, .92, n)
    reach = _along(angle+rng.uniform(-np.pi, np.pi, n), rng.uniform(.043, .242, n))
    t = np.array([0., .24, .46, .60, .71, .82, .914, 1.])
    line = base[:, None]+reach[:, None]*t[:, None]**1.52+UP*(height[:, None]*t)[:, :, None]
    scale = rng.uniform(.0022, .0034, (n, 1))
    pigment = _mix([.057, .133, .039], [.224, .163, .058], dry)
    rgb = pigment[:, None]*(.71+.42*t)[:, None]
    _tube(group, line, scale*(1.-.61*t), rgb, BLADE, angular=True)

    # Ears sit at real stem nodes. Their bases enter the solid stalk and
    # then rise clear of it. A spent terminal spike is narrower and darker.
    start = line[:, [3, 4, 5, 6]].reshape(-1, 3)
    layer = np.arange(len(start)) % 4
    terminal = layer == 3
    direction = np.repeat(angle, 4)+layer*TAU/3.+rng.normal(0., .39, len(start))
    reach = _along(direction, np.where(terminal, .008, rng.uniform(.015, .047, len(start))))
    t = np.array([0., .23, .32, .46, .63, .82, .94, 1.])
    rise = np.where(terminal, .11, rng.uniform(.041, .109, len(start)))
    line = (start[:, None]+reach[:, None]*(1.-(1.-t)**1.65)[:, None]
            +UP*(t*rise[:, None])[:, :, None])
    radius = np.where(terminal, .0034, rng.uniform(.0042, .0074, len(start)))
    radius = radius[:, None]*np.array([.22, .21, .78, 1., .86, .91, .65, .17])
    age = np.clip(np.repeat(dry, 4)+rng.uniform(-.13, .29, len(start)), 0., 1.)
    colour = _mix([.057, .038, .022], [.181, .107, .041], age)
    colour[terminal] *= .65
    rgb = colour[:, None]*np.array([.76, .82, .92, 1.13, .87, 1.19, .84, .56])[:, None]
    _tube(group, line, radius, rgb, STUBBLE, sides=4, rough=.86)
    group.finish()


def _rushes(ground, rng, roots):
    """Fine cylindrical stems and occasional loose side-borne brown panicles."""
    count = 13
    x, y, growth, dry, slope, near = np.repeat(roots, count, axis=0).T
    n = len(x)
    number = np.arange(n) % count
    theta = np.repeat(rng.uniform(0., TAU, len(roots)), count)+2.4*number
    theta += rng.normal(0., .24, n)
    distance = rng.uniform(.004, .063, n)
    xy = np.column_stack((x, y))+_along(theta, distance)[:, :2]
    base = _root(ground, xy, .013)
    height = growth*rng.uniform(.38, .98, n)
    dead = rng.random(n) < .041+.26*dry
    height[dead] *= rng.uniform(.22, .73, dead.sum())
    lean = (.031+2.75*distance+rng.uniform(-.019, .043, n))*(1.+.56*dead)
    bow = _along(theta, lean)
    tip = _along(theta+.54, rng.normal(0., .037, n))
    t = np.array([0., .26, .56, .79, 1.])
    rise = height[:, None]*(t+.10*np.sin(np.pi*t))
    line = (base[:, None]+bow[:, None]*(t**1.45)[:, None]
            +tip[:, None]*(t**3)[:, None]+UP*rise[:, :, None])
    _redirect(ground, line)
    colour = _mix([.033, .102, .028], [.174, .196, .039], dry)
    colour[dead] = _mix([.115, .076, .033], [.31, .226, .091], dry[dead])
    tone = rng.uniform(.79, 1.26, (n, 1))*np.array([.57, .86, 1.06, 1.17, 1.24])
    rgb = colour[:, None]*tone[:, :, None]
    radius = rng.uniform(.00185, .00309, (n, 1))*[1.14, 1., .91, .66, .12]
    # Keep fruit-bearing stems with their heads in a separate assembly for
    # direct contact checks. A vegetative culm needs only its buried base.
    bearing = (number == 0) & ~dead & (rng.random(n) < .37+.35*near)
    group = _Batch("soft rush tufts and cut stems")
    for keep, code in (((~bearing) & (~dead), BLADE), (dead, STRAW)):
        _tube(group, line[keep], radius[keep], rgb[keep], code, sides=4)
    group.finish()
    group = _Batch("rush fruit and side branches")
    _tube(group, line[bearing], radius[bearing], rgb[bearing], BLADE)
    start = np.repeat(line[bearing, 3], 5, axis=0)
    m = len(start)
    angle = np.repeat(theta[bearing], 5)+rng.normal(0., .53, m)
    reach = _along(angle, rng.uniform(.017, .065, m))
    rise = rng.uniform(-.013, .046, m)
    t = np.array([0., .48, .67, .77, .92, 1.])
    branch = start[:, None]+reach[:, None]*t[:, None]
    branch[:, :, 2] += rise[:, None]*t+.031*t*(1.-t)
    radius = rng.uniform(.80, 1.16, (m, 1))*[.0011, .00072, .00092, .0031, .0038, .00053]
    pigment = _mix([.111, .068, .026], [.324, .196, .082], rng.random(m))
    rgb = pigment[:, None]*np.array([.89, .77, .89, .68, 1.13, 1.29])[:, None]
    _tube(group, branch, radius, rgb, STUBBLE, sides=4, rough=.84)
    group.finish()


def _leaves(group, ground, rng, nodes, angle, dry, *, mint):
    """Opposite leaf pairs with a raised rib, twisted edges and rolled tips."""
    m = len(nodes)
    base = nodes[:, 1:6].repeat(2, axis=1).reshape(-1, 3)
    layer = np.tile(np.repeat(np.arange(5), 2), m)
    direction = np.repeat(angle, 10)+layer*np.pi*.5+(np.arange(m*10) % 2)*np.pi
    direction += rng.normal(0., .117, len(base))
    reach, side = _bearing(direction), _bearing(direction+.5*np.pi)
    scale = (rng.uniform(.047, .087, len(base)) if mint else rng.uniform(.031, .064, len(base)))
    scale *= 1.-.24*(layer/4.)**3
    width = scale*rng.uniform(.195, .356, len(base))
    pitch = rng.uniform(-.29, .29, len(base))+.51*layer/4.
    roll = rng.uniform(-.23, .26, len(base))
    t = np.linspace(0., 1., 10 if mint else 8)
    across = np.array([-1., -.49, 0., .49, 1.])
    broad = (.034+.96*np.sin(np.pi*t)**(.79 if mint else .57))*(.84+.29*t)
    if mint:
        broad *= 1.+.115*(-1.)**np.arange(len(t))
    mid = base[:, None]+reach[:, None]*(scale[:, None]*t)[:, :, None]
    mid[:, :, 2] += scale[:, None]*(pitch[:, None]*t+.18*np.sin(np.pi*t))
    _redirect(ground, mid)
    span = width[:, None, None]*broad[:, None]*across
    leaf = mid[:, :, None]+side[:, None, None]*span[:, :, :, None]
    leaf[:, :, :, 2] += span*roll[:, None, None]
    leaf[:, :, :, 2] += width[:, None, None]*broad[:, None]*(.11*across**2-.14*abs(across))
    leaf[:, :, 2, 2] += width[:, None]*broad*.17
    light = np.clip(np.repeat(dry, 10)+rng.uniform(-.18, .21, len(base)), 0., 1.)
    tint = _mix([.024, .082, .025], [.132, .169, .041], light)
    if not mint:
        tint *= (.84, 1.17, 1.03)
    amount = (.71+.37*t)[:, None]*np.array([.94, .97, 1.21, 1.02, .92])
    rgb = tint[:, None, None]*amount[:, :, None]
    group.add(leaf, rgb, LEAF if mint else PAIRED, .024 if mint else .041,
              .719 if mint else .532)


def _flowers(group, rng, tops, direction, *, mint):
    """A few late flowers. Keep most worn stems in leaf or fruit."""
    n = len(tops)
    if not n:
        return
    # A small terminal head on water mint. The paired blue flowers of
    # brooklime stand on short side stalks, close to the water.
    if mint:
        # Start inside the stem before flaring out. A hollow head beginning
        # wider than its stalk looks joined but would only surround the tip.
        t = np.array([0., .003, .009, .016, .022, .027])
        centre = tops[:, None]+UP*t[:, None]
        radius = np.broadcast_to([.00039, .004, .011, .013, .009, .002], (n, len(t)))
        colour = _mix([.113, .058, .075], [.407, .157, .27], rng.random(n))
        rgb = _mix(colour[:, None]*.58, colour[:, None], np.broadcast_to(t/.027, (n, len(t))))
        _tube(group, centre, radius, rgb, ROSETTE, sides=8)
        p = np.repeat(tops+.015*UP, 9, axis=0)
        phi = np.repeat(direction, 9)+TAU*np.arange(n*9)/9.
        tilt = rng.uniform(-.35, .72, n*9)
        d = _unit(_bearing(phi)+tilt[:, None]*UP)
        start = p+.010*d
        line = start[:, None]+d[:, None]*np.array([0., .0037, .0066, .009])[:, None]
        radius = np.broadcast_to([.0012, .0024, .0035, .0017], (len(start), 4))
        bloom = _mix([.316, .131, .221], [.568, .311, .416], rng.random(len(start)))
        _tube(group, line, radius, bloom[:, None], ROSETTE, sides=4)
    else:
        start = np.repeat(tops, 2, axis=0)
        phi = np.repeat(direction, 2)+np.arange(n*2)*np.pi
        axis = _unit(_bearing(phi)+UP*rng.uniform(.62, 1.2, (n*2, 1)))
        sizes = rng.uniform(.023, .052, (n*2, 1))*np.array([0., .63, 1.])
        line = start[:, None]+axis[:, None]*sizes[:, :, None]
        radius = np.broadcast_to([.00091, .00072, .0013], (n*2, 3))
        _tube(group, line, radius, np.full((n*2, 1, 3), [.062, .111, .016]), BLADE, sides=4)
        x = _unit(np.cross(axis, UP))
        y = np.cross(axis, x)
        a = np.arange(4)*np.pi*.5
        reach = (x[:, None]*np.cos(a)[:, None]+y[:, None]*np.sin(a)[:, None]).reshape(-1, 3)
        side = np.cross(np.repeat(axis, 4, axis=0), reach)
        start = np.repeat(line[:, -1]-.00055*axis, 4, axis=0)
        mid = start[:, None]+reach[:, None]*np.array([0., .0020, .0037, .0044])[:, None]
        span = side[:, None]*np.array([.00036, .00163, .00168, .00069])[:, None]
        xyz = np.stack((mid-span, mid+.00034*UP, mid+span), axis=2)
        pigment = _mix([.46, .51, .64], [.056, .121, .58], np.array([0., .73, 1., .87]))
        group.add(xyz, pigment[None, :, None], ROSETTE, .024, .63)


def _herbs(ground, rng, roots, *, mint):
    group = _Batch("water mint and spent heads" if mint else "brooklime at wet toes")
    x, y, growth, dry, slope, near = roots.T
    n = len(x)
    height = growth*(rng.uniform(.25, .59, n) if mint else rng.uniform(.14, .29, n))
    reach = rng.uniform(.049, .143, n) if mint else rng.uniform(.081, .211, n)
    angle = slope+np.pi+rng.normal(0., 1.42, n)
    lean = _along(angle, reach)
    base = _root(ground, roots[:, :2], .013)
    t = np.array([0., .19, .35, .51, .67, .817, .987, 1.])
    nodes = base[:, None]+lean[:, None]*(t**(.86 if mint else .55))[:, None]
    nodes[:, :, 2] += height[:, None]*t**(1. if mint else 1.34)
    _redirect(ground, nodes)
    radius = rng.uniform(.0022, .0036, (n, 1))*(1.-.61*t**2)
    colour = _mix([.064, .131, .024], [.16, .071, .037], dry)
    _tube(group, nodes, radius, colour[:, None], BLADE, sides=4 if mint else 6)
    _leaves(group, ground, rng, nodes, angle, dry, mint=mint)
    bloom = rng.random(n) < (.47 if mint else .21)
    _flowers(group, rng, nodes[bloom, -2 if mint else 4], angle[bloom], mint=mint)
    group.finish()


def make(ground):
    """Build rooted, permeable vegetation. No solid collision rectangles."""
    rng = np.random.default_rng(13680913)
    site = _habitat(ground, rng)
    sedge = _colony(ground, rng, site, 1050, 7, (-.14, .058, .53), .42, 13)
    rush = _colony(ground, rng, site, 550, 7, (-.126, .031, .305), .32, 12)
    grass = _colony(ground, rng, site, 1260, 11, (.22, .56, 1.38), .54, 11, low=True)
    brook = _colony(ground, rng, site, 176, 4, (-.059, .044, .225), .17, 15, low=True)
    mint = _colony(ground, rng, site, 94, 3, (-.026, .123, .318), .189, 48)
    _blades(ground, rng, sedge, sedge=True)
    _spikes(ground, rng, sedge)
    _rushes(ground, rng, rush)
    _blades(ground, rng, grass, sedge=False)
    _herbs(ground, rng, brook, mint=False)
    _herbs(ground, rng, mint, mint=True)
    print("MARGINS", len(sedge), "sedge,", len(rush), "rush,", len(grass),
          "bank turf,", len(brook), "brooklime,", len(mint), "mint crowns")
    return []


def _check(ground):
    """Inspect actual Blender triangles, material charts and physical contacts."""
    import bpy
    from holding_yard_check import array, check, seated

    bpy.context.view_layer.update()
    objects = list(bpy.context.scene.objects)
    check(len(objects) == 7, "unexpected pond assembly count")
    total = sections = 0
    nearest = np.inf
    for obj in objects:
        d = obj.data
        d.calc_loop_triangles()
        p = array(d.vertices, "co", 3)
        f = array(d.loop_triangles, "vertices", 3, np.int32)
        chart = array(d.attributes["holding_surface"].data, "vector", 3)
        normals = array(d.vertices, "normal", 3)
        family = chart[f, 2]
        check(np.isfinite(chart).all() and np.isin(family, [7, 9, 18, 20, 21, 22, *detail.FAMILY]).all()
              and (family == family[:, :1]).all(), "mixed pond material")
        for xyz in (p, chart):
            a, b, c = xyz[f].transpose(1, 0, 2)
            area = np.linalg.norm(np.cross(b-a, c-a), axis=1)
            check(area.min() > 1.e-10, "degenerate plant or chart")
        check(np.allclose(np.linalg.norm(normals, axis=1), 1., atol=1.e-4),
              "invalid plant normal")
        nearest = min(nearest, float(_clear(*p[:, :2].T).min()))
        dz = p[:, 2]-_height(ground, p)
        delta = np.zeros(len(p), np.int32)
        np.add.at(delta, f.min(1), 1)
        np.add.at(delta, f.max(1), -1)
        starts = np.r_[0, 1+np.flatnonzero(np.cumsum(delta) == 0)[:-1]]
        check(np.maximum.reduceat(dz, starts).min() > 0., "buried whole plant section")
        if np.any(np.minimum.reduceat(dz, starts) > .001):
            # Aerial leaves, nutlets and panicles must have a chain of
            # intersecting supports to a genuinely rooted stalk.
            check(seated(ground, [(p, f)]) == len(starts), "plant support partition")
        print(f"{len(f):7,} triangles, {len(starts):6,} parts, {obj.name}")
        total += len(f)
        sections += len(starts)
    # Two extra shoulders and one extra row across the paired leaves.
    # The field layer exposes a few more viable root pockets.
    limit = 1_230_000 if hasattr(ground, "arable") else 1_220_000
    check(500_000 <= total <= limit, "review plant mesh budget")
    check(nearest > .55, "bank approach obstructed")
    # Line-of-sight test from standing eye height to three open water patches.
    for start, end in (((-65.5, -302.), (-46., -303.)),
                       ((-67., -296.), (-54., -311.)),
                       ((-64.8, -300.8), (-58., -297.7))):
        eye = np.r_[start, ground.height(*start)+1.60]
        for offset in (-.51, 0., .51):
            diff = np.r_[end, WATER]-eye+[0., offset, 0.]
            distance = float(np.linalg.norm(diff))
            for obj in objects:
                hit, _, _, _ = obj.ray_cast(eye, diff/distance, distance=distance)
                check(not hit, "standing view blocked by "+obj.name)
    print(f"MARGINS PASS  {total:,} triangles, {sections:,} supported sections, "
          f"nearest vertex {nearest:.3f} m to path, nine open sight lines")


if __name__ == "__main__":
    import bench
    from holding_ground import Ground
    from holding_routes import apply
    bench.reset()
    surface = apply(Ground())
    if make(surface):
        raise ValueError("the margin must remain permeable")
    _check(surface)
