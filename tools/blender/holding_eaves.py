"""September growth in breaks along the West Row drip line.

The given floor levels, gates, doorways and existing plots remain intact.
Call drift(x,y) on terrain samples for the corresponding soil treatment,
then add(ground, walls, patches) after generating the wayside library.
"""
from dataclasses import dataclass

import numpy as np

from holding_ground import BARN, HOUSES, _bell, _box, _noise, _smooth


@dataclass(frozen=True)
class Edge:
    name: str
    face: float
    sign: int
    extent: tuple
    door: tuple
    pockets: tuple
    gable: bool = False

    def local(self, x, y):
        u, out = (y, x) if self.gable else (x, y)
        return u, (out-self.face)*self.sign

    def world(self, u, depth):
        cross = self.face+self.sign*depth
        return (cross, u) if self.gable else (u, cross)


# Each pocket has a centre along the wall, depth away from it, widths
# along and across, and relative strength. A few lie in the lee of stones,
# others in the splash beyond. The gaps include the tread at each hinge.
EDGES = (
    Edge("House", 13., -1, (-17.50, -4.), (-8.30, -6.40), (
        (-16.89, .357, .591, .193, .92), (-15.97, .541, .296, .138, .68),
        (-14.28, .195, .237, .074, .53), (-12.87, .307, .593, .137, .82),
        (-12.39, .546, .37, .179, .71), (-10.43, .423, .41, .122, .57),
        (-9.79, .237, .387, .102, .74), (-8.88, .531, .141, .089, .58),
        (-5.94, .235, .168, .101, .44), (-4.94, .427, .638, .174, 1.),
        (-4.36, .268, .248, .111, .67))),
    Edge("Barn north", 6.50, 1, (-19.50, -4.50), (-13.60, -10.40), (
        (-19.06, .346, .341, .19, .92), (-14.83, .316, .39, .157, .63),
        (-14.37, .503, .348, .195, .76), (-13.89, .223, .208, .089, .47),
        (-10.07, .241, .216, .082, .49), (-9.44, .438, .556, .157, .81),
        (-8.95, .23, .246, .098, .66), (-7.25, .337, .393, .145, .59),
        (-6.43, .519, .265, .158, .51), (-5.11, .346, .63, .205, .98))),
    Edge("Barn south", 2., -1, (-19.50, -4.50), (-13.13, -10.76), (
        (-18.36, .41, .88, .186, .79), (-16.61, .275, .53, .13, .76),
        (-14.85, .454, .39, .179, .83), (-10.11, .316, .274, .16, .42),
        (-8.33, .393, .747, .14, .79), (-5.74, .376, .675, .161, .85))),
    Edge("South house", -7., -1, (-17.50, -4.), (-12.08, -10.12), (
        (-16.11, .261, .65, .124, .72), (-15.54, .498, .41, .145, .73),
        (-13.41, .395, .623, .135, .88), (-9.56, .282, .242, .135, .58),
        (-7.96, .34, .36, .167, .72), (-4.39, .411, .267, .173, .79))),
    Edge("North house", 33., -1, (-17.50, -4.), (-8.73, -6.77), (
        (-16.77, .415, .763, .197, .77), (-15.94, .27, .41, .131, .81),
        (-14.19, .194, .414, .107, .52), (-11.08, .403, .528, .193, .82),
        (-10.39, .269, .37, .123, .61), (-5.24, .47, .644, .15, .73))),
    Edge("House gable", -4., 1, (13., 18.), (), (
        (13.38, .27, .313, .161, .85), (14.26, .425, .531, .174, .78),
        (16.39, .233, .417, .139, .66), (17.62, .356, .268, .135, .82)), True),
    Edge("Barn gable", -4.5, 1, (2., 6.50), (), (
        (2.47, .39, .341, .216, .89), (3.76, .205, .359, .118, .67),
        (5.33, .327, .727, .184, .84), (6.16, .436, .316, .133, .65)), True),
)


def drift(x, y):
    """Return a dry-to-sheltered soil mask for scalars or broadcast arrays."""
    x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
    result = np.zeros(x.shape)
    for j, edge in enumerate(EDGES):
        along, depth = edge.local(x, y)
        lo, hi = edge.extent
        use = (depth > .021) & (depth < .881) & (along > lo-.047) & (along < hi+.047)
        if not use.any():
            continue
        u, d = along[use], depth[use]
        grit = _noise(u, d, .113, 864+j)
        swell = _noise(u+.038*grit, d, .36, 331+j)
        ripple = _noise(.46*u, d+.064*swell, .109, 101+j)
        course = d-.076*swell-.036*ripple
        stripe = np.zeros_like(u)
        for position, centre, width, reach, gain in edge.pockets:
            a = _bell(u-position+.087*grit+.197*(d-centre), width)
            b = _bell(course-centre, reach)
            stripe = np.maximum(stripe, gain*a*b)
        stain = stripe*(1.138+.274*grit+.18*ripple)
        stain *= _smooth(.021, .15, d)*_smooth(.881, .632, d)
        stain *= _smooth(lo-.047, lo+.237, u)*_smooth(hi+.047, hi-.224, u)
        if edge.door:
            a, b = edge.door
            stain *= _smooth(.0, .198, np.maximum(u-b, a-u))
        result[use] = np.maximum(result[use], np.clip(stain, 0., 1.))
    return float(result) if result.ndim == 0 else result


# Targets run in EDGES order. Upper limits leave the ground clear where
# the stone, stored crop or the edge of a door needs the space instead.
MIX = (
    ("Ribwort", 2, (2, 2, 1, 1, 1, 1, 1)),
    ("Wall", 2, (3, 3, 2, 2, 2, 1, 1)),
    ("Sill straw", 3, (0, 11, 6, 0, 0, 0, 0)),
    ("Bent tips", 2, (2, 2, 1, 1, 1, 0, 1)),
    ("Short edge", 2, (14, 12, 7, 7, 8, 4, 5)),
    ("Chalk", 3, (13, 12, 7, 8, 7, 4, 4)),
    ("Torn grass", 4, (33, 29, 18, 17, 19, 9, 12)),
    ("Worn shoots", 4, (45, 42, 23, 24, 22, 11, 13)),
    ("Wall foot", 4, (27, 22, 12, 11, 13, 5, 7)),
)
MAX_PATCHES = 32000


def _straw(patch, rng, index):
    """Short ends caught against the barn foot, with a bent or torn rim."""
    from holding_margins import STRAW, TAU, UP, _along, _mix, _unit
    n = (5, 4, 7)[index]
    roots = rng.normal(0., [.024, .016, .0], (n, 3))
    roots[:, 2] = -.031
    t = np.array([0., .21, .43, .479, .502, .526, .68, .87, 1.])
    reach = rng.uniform(.024, .099, (n, 1))
    rise = rng.uniform(.105, .217, (n, 1))-.57*reach
    theta = rng.uniform(-.96, .98, (n, 1))+np.pi*(index % 2)
    bent = _smooth(.52, 1., t)
    twist = rng.uniform(-.57, .57, (n, 1))*bent
    kinks = _along(theta+twist, reach*(.68*t+.32*bent))
    line = roots[:, None]+kinks+UP*(rise*t)[:, :, None]
    tangent = _unit(np.gradient(line, axis=1))
    lateral = _unit(np.cross([0., 1., 0.], tangent))
    side = np.cross(tangent, lateral)
    phi = np.arange(7)*TAU/7.
    reed = lateral[:, :, None]*np.cos(phi)[:, None]+side[:, :, None]*np.sin(phi)[:, None]
    width = rng.uniform(.0014, .00266, (n, 1))*(1.-.23*t+.283*_bell(t-.502, .027))
    skin = line[:, :, None]+reed*width[..., None, None]
    split = rng.uniform(-.0039, .0042, (n, 7))
    skin[:, -1] += tangent[:, -1, None]*split[..., None]
    # A hollow lip, with the pith turned back inside the cut.
    inside = skin[:, -1]-.347*reed[:, -1]*width[:, -1, None, None]+.00021*tangent[:, -1, None]
    back = inside-tangent[:, -1, None]*.006
    shaft = np.concatenate((skin, inside[:, None], back[:, None]), axis=1)
    weight = rng.uniform(.13, .94, n)
    body = _mix([.18, .106, .04], [.45, .309, .137], weight)
    value = np.r_[.441+.62*t+.121*_bell(t-.502, .026), 1.33, .335]
    colour = body[:, None, None]*value[:, None, None]*(.914+.124*np.cos(phi))[:, None]
    patch.add(shaft, colour, STRAW, .016, .813, around=True)


def _new(label, index):
    """Small growth for the seam, with fallback stock for partial scenes."""
    import holding_local_plants as plants
    import holding_short_turf as short
    seed = 13681013+31*next(i for i, (name, _, _) in enumerate(MIX) if name == label)+index
    if label in ("Torn grass", "Worn shoots", "Sill straw", "Wall foot"):
        rng = np.random.default_rng(seed)
        batch = plants.Patch(label, index)
        if label == "Torn grass":
            centres = plants._roots(rng, (4, 3, 5, 3)[index], (.047, .025), 2)
            plants._grass(batch, rng, centres, 8, (.092, .071, .109, .083)[index], .457, .642)
        elif label == "Worn shoots":
            bases, relative = short._spread(rng, (3, 5, 3, 2)[index], (.063, .027), 0)
            short._leaves(batch, rng, bases, relative, 5, (.066, .053, .069, .054)[index],
                          .78, .475)
        elif label == "Wall foot":
            # Dry, small fans where the scattered chips and clay end.
            n = 1+index % 2
            roots = np.zeros((n, 3))
            roots[:, 0] = .019*(np.arange(n)-.5*(n-1))
            short._leaves(batch, rng, roots, np.zeros(n), (5, 4, 6, 5)[index],
                          (.045, .052, .061, .042)[index], .36, .586)
        else:
            _straw(batch, rng, index)
        xyz = np.concatenate(batch.group.points)
        batch.radius = float(np.hypot(*xyz[:, :2].T).max())
    elif label == "Bent tips":
        batch = short.prototype(label, index, seed)
    else:
        batch = plants.prototype(label, index, seed)
    batch.group.name = f"Eaves | {label} {index+1:02d}"
    return batch


@dataclass
class Stock:
    name: str
    radius: float
    feet: np.ndarray
    crowns: np.ndarray
    source: object = None


def _stock(label, index, patches):
    """Take measurements from the actual Blender mesh when already present."""
    import bpy
    name = f"Wayside | {label} {index+1:02d}"
    if name not in patches:
        batch = _new(label, index)
        return Stock(batch.group.name, batch.radius, np.concatenate(batch.feet),
                     np.concatenate(batch.crowns), batch)
    mesh = bpy.context.scene.objects[name].data
    mesh.calc_loop_triangles()
    v = np.empty((len(mesh.vertices), 3), "f")
    f = np.empty((len(mesh.loop_triangles), 3), "i4")
    mesh.vertices.foreach_get("co", v.ravel())
    mesh.loop_triangles.foreach_get("vertices", f.ravel())
    # Each stock is a series of separate grid sections. Attached bracts
    # remain on the head, with the primary culm carrying the contact.
    cuts = np.zeros(len(v), "i4")
    np.add.at(cuts, f.min(1), 1)
    np.add.at(cuts, f.max(1), -1)
    ends = np.flatnonzero(cuts.cumsum() == 0)+1
    feet, crowns = [], []
    for start, end in zip(np.r_[0, ends[:-1]], ends):
        z = v[start:end, 2]
        if z.min() < -.005 and z.max() > .001:
            feet.append(start+z.argmin())
            crowns.append(start+z.argmax())
    if not feet:
        raise ValueError("No grounded sections in "+name)
    return Stock(name, float(np.hypot(*v[:, :2].T).max()), v[feet], v[crowns])


# Work surfaces extending beyond the bare thresholds. The actual barriers
# are also tested, including the sheaf bundles at the west end of the barn.
WORK = ((-18.82, -15.02, 6.47, 7.76),
        (-15.33, -11.69, 30.87, 32.64),
        (-7.26, -4.83, -8.47, -7.41))


def _room(x, y, barriers):
    from holding_local_growth import _obstacles
    masonry = np.minimum.reduce([_box(x, y, spec) for spec in (*HOUSES, BARN)])
    clear = np.minimum.reduce([_box(x, y, bounds) for bounds in WORK])
    for edge in EDGES:
        if edge.door:
            u, d = edge.local(x, y)
            clear = np.minimum(clear, _box(u, d, (*edge.door, -.19, 1.83)))
    objects, _ = _obstacles(x, y, barriers)
    return np.minimum.reduce((masonry-.143, clear-.014, objects-.014))


class _Sites:
    def __init__(self, ground, barriers):
        rng = np.random.default_rng(13680915)
        rows = []
        for i, edge in enumerate(EDGES):
            a, b = edge.extent
            n = round((b-a)*228)
            u = rng.uniform(a-.037, b+.037, n)
            d = rng.uniform(.161, .771, n)
            x, y = edge.world(u, d)
            rows.append(np.column_stack((np.full(n, i), u, d, x, y)))
        idx, u, d, x, y = np.vstack(rows).T
        clear = np.minimum(_room(x, y, barriers), .884-d)
        keep = clear > .035
        self.face, self.u = idx[keep], u[keep]
        self.d, self.clear = d[keep], clear[keep]
        self.x, self.y = x, y = x[keep], y[keep]
        self.z = ground.height(x, y)
        self.gx = (ground.height(x+.103, y)-ground.height(x-.103, y))/.206
        self.gy = (ground.height(x, y+.103)-ground.height(x, y-.103))/.206
        self.soil = drift(x, y)
        self.rough = .73+.41*_noise(x, y, .22, 156)+.16*_noise(x, y, .074, 142)
        self.pick = np.zeros((sum(sum(ns) for _, _, ns in MIX), 3))
        self.used = 0

    def score(self, label):
        wet = self.soil
        d = self.d
        if label == "Sill straw":
            # Lodge some shed culms beside the outer jamb and more where
            # the loads stand. Neither standing piece is in the tread.
            north = np.minimum(abs(self.u+14.19), abs(self.u+9.99))
            south = np.minimum(abs(self.u+13.43), abs(self.u+10.43))
            near = np.where(self.face == 1, north, south)
            value = _bell(near, .451)*_bell(d-.278, .203)
        elif label == "Chalk":
            value = (.24+.71*wet)*(.16+_bell(d-.268, .172))
        elif label == "Ribwort":
            value = _smooth(.25, .93, wet)*_bell(d-.445, .123)
        elif label in ("Wall", "Bent tips"):
            value = _smooth(.337, .951, wet)*_bell(d-.427, .171)
        elif label == "Short edge":
            value = _smooth(.224, .873, wet)*_bell(d-.381, .219)
        elif label == "Torn grass":
            value = _smooth(.092, .791, wet)
        elif label == "Wall foot":
            value = _smooth(.031, .428, wet)*_bell(d-.202, .051)
        else:
            value = (.77*_smooth(.035, .468, wet)+.021)*_bell(d-.456, .213)
        return value*self.rough

    def accept(self, x, y, width):
        a, b, w = self.pick[:self.used].T
        if np.any((x-a)**2+(y-b)**2 < (width+w)**2):
            return False
        self.pick[self.used] = x, y, width
        self.used += 1
        return True


def _place(ground, sites, rng, label, stock, targets):
    from holding_field_patches import _clearance
    chip = label == "Chalk"
    base, exposure, shift = (.003, .0035, .005) if chip else (.007, .011, .017)
    factor = .34 if chip else (.48 if label != "Ribwort" else .61)
    result = []
    weights = sites.score(label)
    for i, target in enumerate(targets):
        if target == 0:
            continue
        ids = np.flatnonzero((sites.face == i) & (weights > .007))
        size = rng.uniform(.766, 1.042, len(ids))
        if label in ("Wall", "Bent tips", "Wall foot"):
            size = .766+.622*(size-.766)
        fits = sites.clear[ids] > size*stock.radius
        ids, size = ids[fits], size[fits]
        if not len(ids):
            continue
        order = np.argsort(rng.exponential(size=len(ids))/weights[ids])
        ids, size = ids[order], size[order]
        yaw = rng.normal(0., .683, len(ids))+rng.integers(0, 2, len(ids))*np.pi
        if EDGES[i].gable:
            yaw += np.pi*.5
        candidates = np.column_stack((sites.x[ids], sites.y[ids], sites.z[ids], yaw,
                                      size, sites.gx[ids], sites.gy[ids]))
        left = target
        for j in range(0, len(candidates), 48):
            block = candidates[j:j+48]
            top = np.minimum(shift, -base-_clearance(ground, block, stock.feet).max(1))
            low = np.maximum(-shift, exposure-_clearance(ground, block, stock.crowns).min(1))
            block[:, 2] += np.clip(0., low, top)
            for row in block[low <= top]:
                width = max(.026, row[4]*stock.radius*factor)
                if sites.accept(row[0], row[1], width):
                    result.append(row)
                    left -= 1
                    if not left:
                        break
            if not left:
                break
    return np.asarray(result, float).reshape(-1, 7)


def add(ground, barriers, patches, audit=None):
    """Append supported placements after the field and wayside passes.

    Partial scenes can omit both libraries. In that case create only the
    necessary stock in this layer. Return the number of additional rows.
    """
    slots = MAX_PATCHES-sum(map(len, patches.values()))
    if slots <= 0:
        return 0
    sites = _Sites(ground, barriers)
    reuse = 0
    for i, (label, variants, desired) in enumerate(MIX):
        for j in range(variants):
            if sites.used == slots:
                break
            targets = [(n+variants-1-j)//variants for n in desired]
            stock = _stock(label, j, patches)
            rng = np.random.default_rng(13681028+13*i+j)
            before = sites.used
            rows = _place(ground, sites, rng, label, stock, targets)
            if not len(rows):
                continue
            if sites.used > slots:
                rows = rows[:slots-before]
                sites.used = slots
            if stock.source is None:
                reuse += len(rows)
            else:
                obj = stock.source.finish()
                if obj.name != stock.name or obj.name in patches:
                    raise ValueError("Repeated eaves template "+obj.name)
                patches[stock.name] = []
            patches[stock.name].extend(rows.tolist())
            if audit is not None:
                audit(label, stock, rows)
    print("Eaves", sites.used, "placements,", reuse, "on existing stock")
    return sites.used
