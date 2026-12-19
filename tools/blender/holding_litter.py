"""Living root collars and the first cast leaves in September.

The planting study is a reconstruction. Species, condition, exact grouping
and litter are interpretations. See docs/engineering/holding/litter.md.
Run holding_litter_check.py in BlenderCLI for the contact checks.
"""
from pathlib import Path
import json
import struct

import numpy as np

from holding_ground import BARN, GARTH, HOUSES, _box, _noise, _smooth
from holding_margins import PAIRED, TAU, UP, _Batch, _along, _bearing, _mix, _unit
from holding_routes import WATER


# Form, basal exclusion, scatter reach, median lamina length, width/length.
# Elder and rowan shed leaflets. The two willows have distinct outlines.
# Exclusion and reach apply to the planted group. Blade lengths stay in
# botanical units regardless of the size of an individual tree.
HABIT = {
    "elder":      ("elder", .16, 1.32, .071, .43),
    "elder-old":  ("elder", .24, 1.68, .076, .41),
    "thorn":      ("thorn", .21, 1.39, .053, .68),
    "thicket":    ("thorn", .14, 1.18, .048, .71),
    "thorn-open": ("thorn", .16, 1.43, .056, .67),
    "hazel":      ("hazel", .27, 1.56, .085, .81),
    "sloe":       ("sloe",  .21, 1.06, .041, .50),
    "elm":        ("elm",   .54, 2.89, .101, .56),
    "elm-young":  ("elm",   .33, 2.18, .082, .53),
    "oak":        ("oak",   .61, 3.47, .103, .60),
    "rowan":      ("rowan", .22, 1.73, .044, .34),
    "salix":      ("grey",  .18, 1.51, .064, .40),
    "sallow":     ("grey",  .12, 1.23, .057, .42),
    "willow":     ("white", .37, 2.28, .093, .17),
}


def _bark(path):
    """Read local positions only. Skip both texture sets and the leaf mesh."""
    with path.open("rb") as src:
        magic, size = struct.unpack("<4sI", src.read(8))
        if magic != b"TGE1" or not 0 < size <= 256*1024:
            raise ValueError("TreeGen header "+str(path))
        info = json.loads(src.read(size))
        if info["profile"] != "full" or len(info["levels"]) != 1:
            raise ValueError("Expected full TreeGen level "+str(path))
        for mat in info["materials"]:
            for image in mat["maps"]:
                src.seek(4*image["width"]*image["height"], 1)
        part = info["levels"][0]["parts"][0]
        if part["name"] != "bark" or not 3 <= part["n"] <= 750000:
            raise ValueError("TreeGen bark "+str(path))
        n = part["n"]
        p = np.frombuffer(src.read(n*12), "<f4", n*3).reshape(n, 3)
        # The native loader converts Y-up into X east, Y north, Z up.
        return p[:, (0, 2, 1)]*[1., -1., 1.]


def _world(points, plant):
    a = plant["angle"]
    c, s = np.cos(a), np.sin(a)
    return points@np.array([[c, s, 0.], [-s, c, 0.], [0., 0., 1.]])*plant["scale"]+plant["root"]


def seat(ground, plants, destination):
    """Lower exposed rims using the actual flare, lateral roots and stems.

    The generator places basal edges in its zero plane. In a spreading
    shrub, several separate stems can start far outside its nominal radius.
    Work after planting. Preserve horizontal positions and collision boxes.
    """
    stock = {}
    drops = []
    for plant in plants:
        key = plant["species"]
        if key not in stock:
            if key not in HABIT:
                raise ValueError("Unregistered tree "+key)
            bark = _bark(Path(destination)/"trees"/(key+".treegen"))
            foot = bark[bark[:, 2] <= 1.e-5]
            if not len(foot) or not np.isfinite(foot).all():
                raise ValueError("Missing basal rim for "+key)
            stock[key] = foot
        x, y, z = _world(stock[key], plant).T
        gap = float((z-ground.height(x, y)).max())
        if gap > -.00599:
            drop = gap+.006
            plant["root"][2] -= drop
            drops.append(drop)
    print("TreeGen collars", len(plants), "placed,", len(drops), "adjusted, largest drop",
          round(1000.*max(drops, default=0.), 1), "mm")


def tone(ground, plants):
    """Mix humus and exposed fibres into the turf of planted trees.

    Call after the trunk-clearance tests and before making the terrain.
    Leave the landform, plant cover and obstacle tests alone.
    """
    if not plants:
        return
    sx, sy = ground.xyz[:, :2].T
    # Bound the work per tree on the extended village surface. Never
    # colour a location where a structure excluded a candidate trunk.
    order = np.argsort(sx)
    east = sx[order]
    stain = np.zeros(len(sx), "f")
    for plant in plants:
        a, b, _ = plant["root"]
        angle, size = plant["angle"], plant["scale"]
        _, rim, reach, _, _ = HABIT[plant["species"]]
        radius = size*(rim+reach*.49)
        left, right = np.searchsorted(east, (a-2.*radius, a+2.*radius))
        use = order[left:right]
        use = use[abs(sy[use]-b) < 2.*radius]
        if not len(use):
            continue
        xx, yy = sx[use].astype(float), sy[use].astype(float)
        dx, dy = xx-a, yy-b
        az = np.arctan2(dy, dx)+angle
        clod = _noise(xx, yy, .33, 223)
        grain = _noise(xx+.021*clod, yy, .094, 419)
        roots = .22*np.cos(az*3.+.46*clod)+.13*np.cos(az*5.-.97*grain)
        d = np.hypot(dx, dy)/radius
        core = _smooth(.51, .11, d-.116*roots-.061*grain)
        loose = _smooth(1.14, .18, d-.31*clod-.134*grain-roots)
        influence = np.maximum(core, loose)
        stain[use] = np.maximum(stain[use], influence)
    ids = np.flatnonzero(stain > 0.)
    if not len(ids):
        return
    x, y, stain = sx[ids], sy[ids], stain[ids]
    wall = np.minimum.reduce([_box(x, y, bounds) for bounds in (*HOUSES, BARN, GARTH)])
    stain *= _smooth(.15, .42, wall)*_smooth(.027, .43, ground.cover(x, y))
    dust = _smooth(-.71, .82, _noise(x, y, .17, 923)+.64*_noise(x, y, .43, 452))
    earth = _mix([.054, .033, .019], [.142, .092, .050], dust)
    base = ground.surface[ids]
    base[:, :3] = _mix(base[:, :3], earth, stain*(.781-.139*dust))
    base[:, 4] += .57*stain*(.816-.023*dust-base[:, 4])
    ground.surface[ids] = base
    ground.sward[ids] *= 1.-stain*(.606-.168*dust)


class _Scatter(_Batch):
    def __init__(self, label):
        from holding_yard_surface import YardGroup
        self.group = YardGroup("Litter | "+label)


def _cast(ground, plant, rng, count, rim, reach):
    """Uneven pockets in the lee of stems, a longer tail across the slope."""
    x, y, _ = plant["root"]
    slope = np.array([ground.height(x-.2, y)-ground.height(x+.2, y),
                      ground.height(x, y-.2)-ground.height(x, y+.2)])
    flow = np.array([.082, .026])+slope+rng.uniform(-.059, .059, 2)
    heading = np.arctan2(flow[1], flow[0])
    n = count*12
    pockets = rng.integers(4, 9)
    wind = heading+rng.normal(0., 1.41, pockets)
    distance = rng.uniform(.17, .95, pockets)*reach
    centre = _along(wind, distance)
    group = rng.integers(0, pockets, n)
    d = rng.uniform(.16, .39, pockets)[group]*reach
    along = rng.normal(.0, .87, n)*d
    across = rng.normal(.0, .519, n)*d
    xy = centre[group]+_along(heading, along)+_along(heading+np.pi*.5, across)
    # Occasional singles are blown past the nearest clump. There is
    # also a closer catch of debris behind exposed roots.
    xy[::5] = rng.normal(0., .63*reach, xy[::5].shape)
    xy[1::4] *= .53
    x, y = xy[:, 0]+x, xy[:, 1]+y
    radius = np.hypot(*xy[:, :2].T)
    clear = np.minimum.reduce([_box(x, y, bounds) for bounds in (*HOUSES, BARN, GARTH)])
    height = ground.height(x, y)
    cover = ground.cover(x, y)
    keep = ((radius > rim+.059) & (radius < 1.59*reach) & (clear > .29)
            & ((y > -283.) | (height > WATER+.134)) & (cover > .087))
    # The bole itself is a poor horizontal projection of its root system.
    # Avoid rolling bark into the stem and prefer the worn fringe.
    site = np.flatnonzero(keep)
    if not len(site):
        return np.empty((0, 3))
    surface = _smooth(.085, .53, cover[site])*(1.-.461*_smooth(.61, .95, cover[site]))
    exposure = _smooth(1.63*reach, .72*reach, radius[site])
    lottery = rng.exponential(size=len(site))/(.049+surface*exposure)
    chosen = []
    for k in site[np.argsort(lottery)]:
        if all((x[k]-x[j])**2+(y[k]-y[j])**2 > .042**2 for j in chosen):
            chosen.append(k)
            if len(chosen) == count:
                break
    order = np.array(chosen)
    lay = rng.normal(heading, .91, len(order))+np.pi*rng.integers(0, 2, len(order))
    return np.column_stack((x[order], y[order], lay))


def _settle(ground, coords, dip, *, leaf=False):
    """Fit each piece to the local tangent and find a real support point."""
    x, y, z = np.moveaxis(coords, -1, 0)
    floor = ground.height(x, y)
    # Share the slope of the chord across a leaf or stick. The strip
    # keeps its own twist, and does not follow every sharp terrain seam.
    low, high = coords[:, 0, :, :2].mean(1), coords[:, -1, :, :2].mean(1)
    forward = high-low
    normal = _unit(np.stack((-forward[:, 1], forward[:, 0]), axis=1))
    mid = .5*(low+high)
    side = np.stack((mid-.032*normal, mid+.032*normal), axis=1)
    lateral = np.diff(ground.height(side[..., 0], side[..., 1]), axis=1)[:, 0]/.064
    run = np.linalg.norm(forward, axis=1)
    long = (floor[:, -1].mean(1)-floor[:, 0].mean(1))/run
    slope = _unit(forward)*long[:, None]+normal*lateral[:, None]
    z += x*slope[:, 0, None, None]+y*slope[:, 1, None, None]
    z += ((floor-z).max((1, 2))-dip)[:, None, None]
    if leaf:
        # A leaf can bridge two adjacent triangles. Check between the
        # measured nodes before accepting the pose. Keep a single point
        # of contact and ease the paper-thin surface over any high seam.
        n = len(coords)
        sections = (
            (coords[:, 1:], coords[:, :-1]),
            (coords[:, :, 1:], coords[:, :, :-1]),
            (coords[:, 1:, 1:], coords[:, :-1, :-1]),
            (coords[:, 1:, :-1], coords[:, :-1, 1:]))
        free = np.full(n, .000036)
        for t in (.25, .5, .75):
            inner = np.concatenate([(a+t*(b-a)).reshape(n, -1, 3) for a, b in sections], axis=1)
            residual = ground.height(inner[..., 0], inner[..., 1])-inner[..., 2]
            # At least the lesser of the two edge weights applies to
            # unpinned vertices. Either endpoint can be the contact.
            free = np.maximum(free, (residual.max(1)+.000006)/min(t, 1.-t))
        anchor = (z-floor).reshape(n, -1).argmin(1)
        z += free[:, None, None]
        i, j = np.unravel_index(anchor, z.shape[1:])
        z[np.arange(n), i, j] -= free


def _edge(form, t, side):
    """Half-width at each station. A short first section is the petiole."""
    base = np.sin(np.pi*np.clip(t, .0, 1.))
    if form == "oak":
        phase = np.pi*(8.54*t+.15*np.sin(TAU*t))+.58*side
        lobes = .743+.245*np.cos(phase)-.051*np.cos(2.*phase)
        w = base**.42*lobes*(.79+.38*t)
    elif form == "thorn":
        lobes = .686+.314*np.cos(5.*np.pi*t+.269*side)
        w = base**.60*lobes*(.594+.82*t)
    else:
        power = {"hazel": .38, "white": .92, "elm": .54}.get(form, .66)
        w = base**power
        if form == "hazel":
            w *= 1.19-.47*t
        if form == "elm":
            w *= 1.16-.34*t+.24*side*_smooth(.49, .0, t)
        if form in ("sloe", "grey"):
            w *= .82+.34*t
        teeth = .033 if form in ("white", "grey") else .069
        w *= 1.+teeth*np.cos(np.pi*np.arange(len(t)))
    return np.maximum(.025, w)


def _leaves(batch, ground, rng, habit, sites):
    if not len(sites):
        return
    form, _, _, length, ratio = habit
    n = len(sites)
    x, y, angle = sites.T
    size = length*rng.uniform(.73, 1.24, (n, 1, 1))
    half = size*rng.uniform(.436, .555, (n, 1, 1))*ratio
    stem = {"oak": .034, "elder": .071, "rowan": .049, "thorn": .217}.get(form, .139)
    rows = {"oak": 26, "thorn": 14, "elm": 15, "hazel": 15}.get(form, 11)
    t = np.r_[-stem, np.linspace(0., 1., rows)]
    cols = 5 if form in ("hazel", "oak", "elm") else 3
    lateral = np.linspace(-1., 1., cols)
    outline = np.where(lateral < 0., _edge(form, t, -1.)[:, None],
                       _edge(form, t, 1.)[:, None])
    crown = np.clip(t, .0, 1.)
    outline[:2] = .049 if form in ("white", "rowan") else .033
    # Ragged damage is most frequent near the outer edge of a dry leaf.
    dry = rng.beta(2.6, 1.51, n)
    bite = rng.random((n, len(t), cols)) < (.039+.068*dry)[:, None, None]
    if form == "oak":
        bite &= rng.random(bite.shape) < .32
    bite[:, :2] = False
    bite[:, :, 1:-1] = False
    edge = outline*(1.-bite*rng.uniform(.17, .431, bite.shape))
    s = t[None, :, None]
    field = crown[None, :, None]
    tooth = (.031 if form != "oak" else .019)*np.sin(np.pi*field)
    width = half*edge*lateral
    forward = size*(s-.487+tooth*lateral**2)
    if form == "elm":
        forward += .058*size*lateral*(1.-field)**2*_smooth(0., .092, s)
    if form == "hazel":
        forward -= .078*size*lateral**2*(1.-field)**3*_smooth(0., .061, s)
    # Across the pitch, one side catches as the other flattens.
    wave = np.sin(np.pi*field)
    bend = rng.uniform(-.142, .142, (n, 1, 1))
    twist = rng.uniform(-.46, .46, (n, 1, 1))
    rise = rng.uniform(-.055, .058, (n, 1, 1))
    cup = rng.uniform(-.135, .39, (n, 1, 1))
    side = width+size*bend*wave*(field-.32)
    lift = size*(rise*wave+.047*dry[:, None, None]*field**5)
    lift = lift+width*(twist*(2.*field-1.)+cup*lateral)
    lift += .00037*(1.-abs(lateral))*edge
    centre = np.column_stack((x, y, np.zeros(n)))
    xyz = centre[:, None, None]+_bearing(angle)[:, None, None]*forward[..., None]
    xyz += _bearing(angle-.5*np.pi)[:, None, None]*side[..., None]+UP*lift[..., None]
    _settle(ground, xyz, .000002, leaf=True)

    # Retain green, dull yellow and weathered chestnut in the same drift.
    # Only a few still have a wholly live edge.
    live = [.069, .132, .027]
    if form in ("grey", "white"):
        live = [.113, .161, .077]
    elif form == "oak":
        live = [.104, .134, .032]
    amber = [.296, .161, .032] if form in ("elm", "hazel", "rowan") else [.225, .137, .044]
    value = dry[:, None, None]+.131*lateral+.068*field+rng.normal(0., .055, edge.shape)
    tint = _mix(live, amber, _smooth(.12, .71, value))
    tint = _mix(tint, [.091, .043, .017], _smooth(.682, 1.051, value))
    tint[:, :2] = _mix(tint[:, :2], [.19, .107, .047], np.full((n, 1, 1), .69))
    tint *= rng.uniform(.74, 1.21, (n, 1, 1, 1))
    tint *= (1.066-.152*abs(lateral))[:, None]
    tint[bite] *= .622
    batch.add(xyz, tint, PAIRED, .017, .796)


def _wood(group, ground, rng, form, sites, *, flake):
    """Split scales of bark, tapered twiglets and attached fork remnants."""
    from holding_yard_surface import BARK, END
    if not len(sites):
        return
    x, y, angle = sites.T
    n = len(x)
    rows, perimeter = (4, 6) if flake else (6, 6)
    t = np.linspace(0., 1., rows)
    phase = np.linspace(.15, TAU+.15, perimeter, endpoint=False)
    a, b = _bearing(angle), _bearing(angle+np.pi*.5)
    length = rng.uniform(*((.026, .089) if flake else (.094, .261)), (n, 1))
    radius = rng.uniform(*((.0047, .014) if flake else (.0021, .0054)), (n, 1))
    bend = np.sin(t*np.pi)*rng.uniform(-.169, .169, (n, 1))
    bend += rng.normal(.0, .012, (n, rows))
    rise = np.sin(t*np.pi)*rng.uniform(-.032, .059, (n, 1))
    mid = np.column_stack((x, y, np.zeros(n)))[:, None]
    line = mid+length[:, :, None]*(a[:, None]*(t-.5)[:, None]
                                    +b[:, None]*bend[:, :, None]+UP*rise[:, :, None])
    profile = (.70+.29*np.sin(np.pi*t) if flake else
               1.-.485*t+.159*np.exp(-((t-.37)/.084)**2))
    width = (radius*profile)[:, :, None]*rng.uniform(.83, 1.12, (n, rows, perimeter))
    across = width*np.cos(phase)
    high = width*np.sin(phase)
    if flake:
        # A short curled strip with a splintered margin and a paler inner skin.
        high = high*.183+.421*width*np.cos(phase)**2
        across[:, :, 0] *= rng.uniform(.43, 1.31, (n, rows))
    xyz = line[:, :, None]+across[..., None]*b[:, None, None]+high[..., None]*UP
    split = radius[:, :, None]*rng.uniform(-.77, .77, (n, 2, perimeter))
    xyz[:, (0, -1)] += a[:, None, None]*split[..., None]
    _settle(ground, xyz, .00076 if flake else .00126)
    colour = np.array([.113, .078, .048])
    if form in ("white", "grey", "hazel"):
        colour = np.array([.134, .102, .065])
    if form in ("sloe", "thorn"):
        colour = np.array([.078, .052, .037])
    rgb = colour*rng.uniform(.58, 1.44, (n, 1, 1, 1))*rng.uniform(.71, 1.24, (n, rows, perimeter, 1))
    if flake:
        rgb[:, :, np.sin(phase) < 0.] *= [1.13, 1.01, .94]
    rgb[:, -1] *= [1.63, 1.51, 1.23]
    # Only some have retained a snapped lateral. Keep a mixture even
    # under the largest trees and bound the stock for all 96 site slots.
    fork = np.zeros(n, bool) if flake else rng.permutation(n) < n//2
    for i in range(n):
        group.grid(xyz[i], rgb[i], .014, .871, around=True, caps=True,
                   material=BARK, cap_material=END)
        if not fork[i]:
            continue
        # Start inside the parent at a swelling. A snapped side shoot
        # rises slightly above it and exposes a torn lighter end.
        join = xyz[i, 2].mean(0)
        heading = angle[i]+rng.choice([-1., 1.])*rng.uniform(.51, 1.08)
        direction = _bearing(heading)
        side = _bearing(heading+np.pi*.5)
        u = np.array([0., .24, .73, 1.])
        shoot = length[i, 0]*rng.uniform(.163, .437)
        off = _along(heading+.24*u, u*shoot)
        q = join+off
        h = ground.height(q[:, 0], q[:, 1])
        pitch = max(rng.uniform(.095, .459), np.max((h[1:]+.003-join[2])/(u[1:]*shoot)))
        q[:, 2] += u*shoot*pitch
        tangent = _unit(direction+UP*pitch)
        ring = np.arange(5)*(TAU/5.)
        circle = side*np.cos(ring)[:, None]+np.cross(tangent, side)*np.sin(ring)[:, None]
        tube = q[:, None]+circle*radius[i, 0]*(.58-.34*u)[:, None, None]
        tube[-1] += tangent*rng.uniform(-.00093, .00093, (len(ring), 1))
        twig = rgb[i, 2, :5]*rng.uniform(.79, 1.16, (4, 1, 1))
        twig[-1] *= [1.57, 1.37, 1.15]
        group.grid(tube, twig, .014, .855, around=True, caps=True,
                   material=BARK, cap_material=END)


def _numbers(plant):
    """Concentrate detail along the settlement, approach and grazed bank."""
    x, y, _ = plant["root"]
    form, _, reach, _, _ = HABIT[plant["species"]]
    if x < -96. or x > 79. or y > 162. or y < -333.:
        return 0, 0, 0
    rate = 1.
    if -39. < x < .2 and -19. < y < 40.:
        rate = 2.07
    elif -260. < y < -198.:
        rate = 1.41
    elif y < -288.:
        rate = 1.47
    elif y > 49. or x > 49.:
        rate = .56
    mass = rate*(.56+.32*reach*plant["scale"])
    leaves = round(22.*mass*(.8 if form == "oak" else 1.))
    flakes = round((3.26 if form in ("oak", "elm", "elder") else 1.68)*mass)
    twigs = round(2.31*mass)
    return leaves, flakes, twigs


def make(ground, plants):
    """Add real, permeable debris without changing the collision layer."""
    if not plants:
        return []
    blades = _Scatter("cast leaves and leaflets")
    bark = _Scatter("split bark and broken twigs")
    totals = np.zeros(3, dtype=int)
    for plant in plants:
        n, m, k = _numbers(plant)
        if not n:
            continue
        habit = HABIT[plant["species"]]
        form, rim, reach = habit[:3]
        x, y, _ = plant["root"]
        seed = [13680909, int(round((x+500.)*100.)), int(round((y+500.)*100.))]
        rng = np.random.default_rng(seed)
        sites = _cast(ground, plant, rng, n+m+k, rim*plant["scale"], reach*plant["scale"])
        leaves, scales, twigs = sites[:n], sites[n:n+m], sites[n+m:]
        _leaves(blades, ground, rng, habit, leaves)
        _wood(bark.group, ground, rng, form, scales, flake=True)
        _wood(bark.group, ground, rng, form, twigs, flake=False)
        totals += len(leaves), len(scales), len(twigs)
    for batch in (blades, bark):
        if batch.group.first:
            batch.finish()
    print("Tree litter", totals[0], "leaves,", totals[1], "flakes,", totals[2], "twigs")
    return []
