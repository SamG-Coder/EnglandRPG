"""Solid pieces for the city, many at a time.

A Mesh collects corners as rows of fourteen numbers: place, normal, colour,
roughness, two metres on the surface, the kind of material and how much grass
grows on the earth, or how much light a pane or a blade lets through. Every maker takes arrays of pieces, so that a street of
houses is a matter of seconds.
"""
import numpy as np

KINDS = ['plain', 'plaster', 'timber', 'ashlar', 'limewash', 'flagstone', 'chalk', 'lime_mortar',
         'clay', 'earth', 'slate', 'endgrain', 'iron', 'straw', 'osier', 'linen', 'hide', 'bark',
         'cord', 'limestone', 'ground', 'render', 'glaze',
         'dough', 'fruit', 'wool', 'flax', 'meal', 'latten', 'stubble', 'pane']
STONES = [KINDS.index(k) for k in ('ashlar', 'limestone', 'lime_mortar', 'flagstone')]
KIND = {name: i for i, name in enumerate(KINDS)}
UP = np.array([0., 0., 1.])
OAK = np.array([.205, .158, .112])
# Pieces whose look is worked out where they lie have a cell of the chart to
# themselves, see looks.glsl. METRES says how far a map goes, by its name.
LOOKS, CELL = 1000., 1.37
METRES = {}


def once(v, f):
    """The same corners and faces with every corner written a single time."""
    if not len(v):
        return v, f
    words = np.ascontiguousarray(v, '<f4').view('<u4').reshape(len(v), -1).astype('u8')
    odd = np.random.default_rng(1).integers(1, 2**63, words.shape[1], dtype='u8') | np.uint64(1)
    mark = (words*odd).sum(1, dtype='u8')
    mark ^= mark >> np.uint64(29)
    _, first, there = np.unique(mark, return_index=True, return_inverse=True)
    if len(first) == len(v):
        return v, f
    if (words[first[there]] != words).any():
        raise ValueError('two corners with one mark')
    order = np.argsort(first)                    # they stay in the order they came in
    place = np.empty(len(first), '<u4')
    place[order] = np.arange(len(first), dtype='<u4')
    return v[first[order]], place[there.reshape(-1)][f]


def cells(kind, i, j):
    """Where the cell of a piece begins, in metres on the surface."""
    return (LOOKS+CELL*np.stack([i, j], -1)+.02)*np.asarray(METRES[kind])


def unit(v):
    v = np.asarray(v, float)
    return v/np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def rows(v, k):
    """One value for all pieces, or one for each."""
    v = np.asarray(v, float)
    return np.broadcast_to(v, (k,)+v.shape[-1:]) if v.ndim < 2 else v


def each(v, k):
    return np.broadcast_to(np.asarray(v, float), (k,))


class Mesh:
    def __init__(self, coarse=False):
        self.parts, self.faces, self.count = [], [], 0
        # for what is only seen from afar: fewer corners in the same shape
        self.coarse = coarse
        # edges from which water drips: both ends, reach and strength
        self.ledges = []

    def add(self, p, n, uv, rgb, kind, faces, rough=.85, cover=0.):
        p = np.asarray(p, float).reshape(-1, 3)
        out = np.empty((len(p), 14), 'f4')
        out[:, :3] = p
        out[:, 3:6] = np.asarray(n, float).reshape(-1, 3)
        # the tip of a round thing has no side
        out[np.linalg.norm(out[:, 3:6], axis=1) < .5, 3:6] = UP
        out[:, 6:9] = np.asarray(rgb, float).reshape(-1, 3)
        out[:, 9] = rough if np.isscalar(rough) else np.asarray(rough).reshape(-1)
        out[:, 10:12] = np.asarray(uv, float).reshape(-1, 2)
        out[:, 12] = KIND[kind]
        out[:, 13] = cover if np.isscalar(cover) else np.asarray(cover).reshape(-1)
        self.parts.append(out)
        self.faces.append((np.asarray(faces).reshape(-1, 3)+self.count).astype('u4'))
        self.count += len(p)

    def join(self, other):
        v, f = other.arrays()
        self.ledges += other.ledges
        if len(v):
            self.parts.append(v)
            self.faces.append(f+np.uint32(self.count))
            self.count += len(v)

    def arrays(self):
        if not self.parts:
            return np.empty((0, 14), 'f4'), np.empty((0, 3), 'u4')
        if len(self.parts) > 1:
            self.parts = [np.concatenate(self.parts)]
            self.faces = [np.concatenate(self.faces)]
        return self.parts[0], self.faces[0]

    def placed(self, origin, along):
        """Turned so that local x runs along a direction on the ground."""
        v, f = self.arrays()
        a = unit(np.asarray(along, float)[:2])
        turn = np.array([[a[0], -a[1], 0.], [a[1], a[0], 0.], [0., 0., 1.]])
        v = v.copy()
        v[:, :3] = v[:, :3]@turn.T+np.asarray(origin, float)
        v[:, 3:6] = v[:, 3:6]@turn.T
        out = Mesh()
        out.parts, out.faces, out.count = [v], [f], len(v)
        move = lambda p: turn@p+np.asarray(origin, float)
        out.ledges = [(move(a), move(b), *more) for a, b, *more in self.ledges]
        return out

    def triangles(self):
        return sum(len(f) for f in self.faces)


def beams(mesh, a, b, wide, high, rgb, rng, up=UP, bow=None, cuts=3, edge=.011, wander=.004,
          kind='timber', rough=.86, caps=True, taper=1., hewn=0., checks=0.):
    """Squared timbers from a to b with worn edges and a little wander.

    hewn is how far axe and drying have moved the edges, in metres. Such a
    timber swings gently, has a face for every row of axe marks and now and
    then an edge where the round of the tree was left. checks is the number of
    drying cracks in the face that looks along up."""
    a = np.atleast_2d(np.asarray(a, float))
    k = len(a)
    b = rows(b, k)
    wide, high, edge = each(wide, k), each(high, k), each(edge, k)
    rgb = rows(rgb, k)
    span = b-a
    length = np.linalg.norm(span, axis=1)
    along = unit(span)
    top = rows(up, k)
    top = top-along*(top*along).sum(1)[:, None]
    weak = np.linalg.norm(top, axis=1) < 1e-3
    if weak.any():
        side = np.cross(along[weak], [1., 0., 0.])
        low = np.linalg.norm(side, axis=1) < 1e-3
        side[low] = np.cross(along[weak][low], [0., 1., 0.])
        top[weak] = side
    top = unit(top)
    out = np.cross(top, along)
    t = np.linspace(0., 1., cuts+1)
    centre = a[:, None]+span[:, None]*t[None, :, None]
    if bow is not None:
        centre = centre+rows(bow, k)[:, None]*(4.*t*(1.-t))[None, :, None]
    sway = rng.normal(0., 1., (k, cuts+1, 2))*wander
    if hewn:
        far = np.minimum(length/2.2, 1.6)[:, None, None]
        turn = rng.uniform(0., 2.*np.pi, (k, 1, 2))
        sway = sway+hewn*1.5*far*np.sin(t[None, :, None]*rng.uniform(2.5, 6., (k, 1, 2))+turn)*[1., .3]
    centre = centre+sway[..., :1]*out[:, None]+sway[..., 1:]*top[:, None]
    grow = 1.+rng.normal(0., .018, (k, cuts+1, 2))
    fall = 1.+(taper-1.)*t
    hw = wide[:, None]*.5*grow[..., 0]*fall
    hh = high[:, None]*.5*grow[..., 1]*fall
    c = np.repeat(edge[:, None, None], cuts+1, 1)*np.ones(4)
    if hewn:
        wane = (rng.random((k, 1, 4)) < .16)*rng.uniform(.6, 3.4, (k, 1, 4))
        run = np.clip(np.sin((t[None, :, None]+rng.uniform(-.5, .5, (k, 1, 4)))*np.pi), 0., 1.)
        c = c*(1.+rng.uniform(-.35, .5, c.shape)+wane*run)
    c = np.minimum(c, .4*np.minimum(hw, hh)[..., None])
    c = [c[..., q] for q in range(4)]
    ring = [(hw, -hh+c[0], 1, 0), (hw, hh-c[1], 1, 0), (hw-c[1], hh, 0, 1), (-hw+c[2], hh, 0, 1),
            (-hw, hh-c[2], -1, 0), (-hw, -hh+c[3], -1, 0), (-hw+c[3], -hh, 0, -1), (hw-c[0], -hh, 0, -1)]
    if hewn:
        jog = rng.normal(0., .5*hewn, (2, 8, k, cuts+1))
        ring = [(x+jog[0, q]*abs(nx), y+jog[1, q]*abs(ny), nx, ny) for q, (x, y, nx, ny) in enumerate(ring)]
    ring.append(ring[0])
    p = np.stack([centre+x[..., None]*out[:, None]+y[..., None]*top[:, None]
                  for x, y, _, _ in ring], 2)
    n = np.stack([np.broadcast_to((nx*out+ny*top)[:, None], centre.shape)
                  for _, _, nx, ny in ring], 2)
    if hewn:
        lean = rng.normal(0., .045, (k, cuts+1, 8, 3))
        n = unit(n+np.concatenate([lean, lean[:, :, :1]], 2))
    step = np.stack([np.zeros(k), high-2*edge, edge*1.4, wide-2*edge, edge*1.4, high-2*edge,
                     edge*1.4, wide-2*edge, edge*1.4], 1).cumsum(1)
    shift = rng.uniform(0., 5., (k, 2))
    uv = np.empty(p.shape[:-1]+(2,))
    uv[..., 0] = step[:, None]+shift[:, None, None, 0]
    uv[..., 1] = (length[:, None]*t)[:, :, None]+shift[:, None, None, 1]
    m = 9
    i, j = np.meshgrid(np.arange(8), np.arange(cuts), indexing='ij')
    q = (j*m+i).ravel()
    quad = np.stack([q, q+1, q+1+m, q, q+1+m, q+m], 1).reshape(-1, 3)
    size = m*(cuts+1)
    faces = (quad[None]+np.arange(k)[:, None, None]*size)
    tone = np.broadcast_to(rgb[:, None, None], p.shape)
    if hewn:
        # each face has had another weather
        face = np.repeat(rng.normal(0., .07, (k, 1, 4)), 2, 2)
        tone = tone*np.exp(face[:, :, [0, 1, 2, 3, 4, 5, 6, 7, 0]]+rng.normal(0., .06, (k, cuts+1, 1)))[..., None]
    mesh.add(p, n, uv, tone, kind, faces, rough)
    if checks:
        _checks(mesh, p[:, :, 3], p[:, :, 2], top, length, rgb, rng, checks)
    if caps:
        fan = np.stack([np.zeros(6, int), np.arange(1, 7), np.arange(2, 8)], 1)
        for end, sign, order in ((cuts, 1., fan), (0, -1., fan[:, ::-1])):
            q = p[:, end, :8]
            mid = centre[:, end]
            local = q-mid[:, None]
            face = np.stack([(local*out[:, None]).sum(2), (local*top[:, None]).sum(2)], 2)
            face = face+shift[:, None]*.08+.2
            mesh.add(q, np.broadcast_to(sign*along[:, None], q.shape), face,
                     np.broadcast_to(rgb[:, None]*(rng.uniform(.75, 1.3, (k, 1, 1)) if hewn else .92), q.shape),
                     'endgrain' if kind == 'timber' else kind,
                     order[None]+np.arange(k)[:, None, None]*8, rough)


def _box():
    corner = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float)
    index = {}
    faces = []
    for c in range(8):
        for axis in range(3):
            index[c, axis] = 3*c+axis

    def push(poly, normal):
        p = np.array([corner[i//3]*[1., 1., 1.]+np.eye(3)[i % 3]*corner[i//3] for i in poly])
        for t in range(1, len(poly)-1):
            tri = [poly[0], poly[t], poly[t+1]]
            q = p[[0, t, t+1]]
            if np.dot(np.cross(q[1]-q[0], q[2]-q[0]), normal) < 0:
                tri = tri[::-1]
            faces.append(tri)

    for axis in range(3):
        others = [i for i in range(3) if i != axis]
        for s in (-1, 1):
            find = {tuple(corner[c][others]): c for c in range(8) if corner[c][axis] == s}
            loop = [find[q] for q in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            push([index[c, axis] for c in loop], np.eye(3)[axis]*s)
    for axis in range(3):
        one, two = [i for i in range(3) if i != axis]
        for s in (-1, 1):
            for r in (-1, 1):
                ends = [c for c in range(8) if corner[c][one] == s and corner[c][two] == r]
                push([index[ends[0], one], index[ends[1], one], index[ends[1], two],
                      index[ends[0], two]], np.eye(3)[one]*s+np.eye(3)[two]*r)
    for c in range(8):
        push([index[c, 0], index[c, 1], index[c, 2]], corner[c])
    return corner, np.array(faces)


CORNER, BOX = _box()


def faces(mesh, centre, half, rgb, axes, axis, sign, kind='limestone', rough=.85, taper=0., shift=0.):
    """One plain side of each of these blocks: the one that looks along one of
    its axes. See boxes."""
    centre = np.asarray(centre, float)
    k = len(centre)
    axis, sign = np.broadcast_to(axis, k), np.broadcast_to(np.asarray(sign, float), k)
    row = np.arange(k)
    u, v = (axis+1) % 3, (axis+2) % 3
    p = np.empty((k, 4, 3))
    for q, (a, b) in enumerate(((-1., -1.), (1., -1.), (1., 1.), (-1., 1.))):
        p[row, q, axis] = sign*half[row, axis]
        p[row, q, u] = a*half[row, u]
        p[row, q, v] = b*half[row, v]
    uv = np.stack([p[row[:, None], np.arange(4), u[:, None]], p[row[:, None], np.arange(4), v[:, None]]], -1)
    p[..., 2] *= 1.+each(taper, k)[:, None]*p[..., 0]
    n = axes[row, :, axis]*sign[:, None]
    quad = np.broadcast_to([[0, 1, 2], [0, 2, 3]], (k, 2, 3)).copy()
    away = sign*np.linalg.det(axes) < 0.
    quad[away] = quad[away][:, :, ::-1]
    mesh.add(np.einsum('kij,kvj->kvi', axes, p)+centre[:, None], np.broadcast_to(n[:, None], p.shape), uv+shift,
             np.broadcast_to(rows(rgb, k)[:, None], p.shape), kind, quad+row[:, None, None]*4, rough)


def boxes(mesh, centre, half, rgb, rng, axes=None, bevel=.008, kind='limestone', rough=.85, lay=None,
          taper=0., small=False):
    """Blocks with softened edges. axes holds three unit columns for each.
    taper widens the third side along the first, as the stones of an arch. On
    small ones with broad arrises the map has to go on round them, else those
    show a whole stretch of it as streaks."""
    centre = np.atleast_2d(np.asarray(centre, float))
    k = len(centre)
    if not k:
        return
    half = rows(half, k)
    rgb = rows(rgb, k)
    bevel = np.minimum(each(bevel, k), .4*half.min(1))
    if axes is None:
        axes = np.eye(3)
    axes = np.broadcast_to(np.asarray(axes, float), (k, 3, 3))
    shift = rng.uniform(0., 7., (k, 3))
    if small:
        shift = shift[:, :1]+0.*shift
    p = np.empty((k, 24, 3))
    n = np.zeros((24, 3))
    uv = np.empty((k, 24, 2))
    for c in range(8):
        for axis in range(3):
            q = CORNER[c]*(half-bevel[:, None])
            q[:, axis] = CORNER[c][axis]*half[:, axis]
            p[:, 3*c+axis] = q
            n[3*c+axis, axis] = CORNER[c][axis]
            u, v = [(1, 2), (0, 2), (0, 1)][axis]
            if lay is not None and lay in (u, v):
                u, v = (v, u) if u == lay else (u, v)
            uv[:, 3*c+axis, 0] = q[:, u]+shift[:, axis]
            uv[:, 3*c+axis, 1] = q[:, v]+shift[:, (axis+1) % 3]
    p[..., 2] *= 1.+each(taper, k)[:, None]*p[..., 0]
    world = np.einsum('kij,kvj->kvi', axes, p)+centre[:, None]
    normal = np.einsum('kij,vj->kvi', axes, n)
    faces = np.repeat(BOX[None], k, 0)
    mirrored = np.linalg.det(axes) < 0.
    faces[mirrored] = faces[mirrored][:, :, ::-1]
    mesh.add(world, normal, uv, np.broadcast_to(rgb[:, None], world.shape), kind,
             faces+np.arange(k)[:, None, None]*24, rough)


def heading(along):
    """Axes of a piece whose x runs along a direction on the ground."""
    a = unit(np.append(np.asarray(along, float)[:2], 0.))
    return np.stack([a, np.cross(UP, a), UP], 1)


def _checks(mesh, left, right, out, length, rgb, rng, count):
    """Drying cracks along the grain, dark and thin, on a face with these edges."""
    many = rng.poisson(count*np.minimum(length/2., 1.5))
    own = np.repeat(np.arange(len(left)), many)
    k = len(own)
    if not k:
        return
    rest = left.shape[1]-1
    joints = 5
    long = np.clip(rng.lognormal(-.75, .5, k)/length[own], .08, .8)
    start = rng.uniform(.01, 1., k)*(.99-long)
    t = start[:, None]+long[:, None]*np.linspace(0., 1., joints)
    across = np.clip(rng.normal(.5, .16, (k, 1))+rng.normal(0., .018, (k, joints)), .1, .9)
    cell = np.minimum((t*rest).astype(int), rest-1)
    f = (t*rest-cell)[..., None]
    a = left[own[:, None], cell]*(1.-f)+left[own[:, None], cell+1]*f
    b = right[own[:, None], cell]*(1.-f)+right[own[:, None], cell+1]*f
    side = unit(b-a)
    half = (rng.uniform(.0008, .0024, (k, 1))*np.array([.1, .8, 1., .8, .1]))[..., None]
    mid = a+(b-a)*across[..., None]+out[own][:, None]*.0012
    p = np.stack([mid-side*half, mid+side*half], 2).reshape(k, -1, 3)
    q = np.arange(joints-1)*2
    faces = np.concatenate([np.stack([q, q+2, q+3], 1), np.stack([q, q+3, q+1], 1)])
    turned = np.einsum('ij,ij->i', np.cross(p[:, 2]-p[:, 0], p[:, 3]-p[:, 0]), out[own]) < 0.
    faces = np.repeat(faces[None], k, 0)
    faces[turned] = faces[turned][:, :, ::-1]
    mesh.add(p, np.broadcast_to(out[own][:, None], p.shape), p[..., :2]*0., np.broadcast_to(
        rgb[own][:, None]*.22, p.shape), 'plain', faces+np.arange(k)[:, None, None]*2*joints, 1.)


def _crack(mesh, o, u, v, n, wide, high, tone, rng, waves):
    """A fine crack that starts where the plaster meets a timber."""
    joints = int(rng.integers(5, 10))
    if rng.random() < .5:
        at, way = np.array([rng.choice([0., wide]), rng.uniform(0., high)]), rng.uniform(-.6, .6)
        way += np.pi*(at[0] > 0.)
    else:
        at, way = np.array([rng.uniform(0., wide), rng.choice([0., high])]), np.pi/2.+rng.uniform(-.6, .6)
        way += np.pi*(at[1] > 0.)
    turn = way+np.cumsum(rng.normal(0., .42, joints))
    step = rng.uniform(.025, .07, joints)
    q = at+np.cumsum(np.stack([np.cos(turn)*step, np.sin(turn)*step], 1), 0)
    q = np.clip(q, .004, [wide-.004, high-.004])
    p = o+q[:, :1]*u+q[:, 1:]*v
    p = p+(waves(p)+.0025)[:, None]*n
    along = unit(np.gradient(p, axis=0)+1e-9*u)
    half = np.linspace(rng.uniform(.0006, .0013), .0002, joints)[:, None]
    side = np.cross(n, along)*half
    c = np.stack([p-side, p+side], 1).reshape(-1, 3)
    k = np.arange(joints-1)*2
    mesh.add(c, np.broadcast_to(n, c.shape), c[:, :2]*0., np.broadcast_to(tone*.3, c.shape), 'plain',
             np.concatenate([np.stack([k, k+2, k+3], 1), np.stack([k, k+3, k+1], 1)]), 1.)


def panels(mesh, origin, u, v, wide, high, rgb, rng, waves, kind='render', size=.13, lip=.03):
    """Plaster laid by hand between timbers. waves gives the height of the
    surface at a point. At its edges it has shrunk back and holds the dirt."""
    origin = np.atleast_2d(np.asarray(origin, float))
    u, v = np.asarray(u, float), np.asarray(v, float)
    n = np.cross(u, v)
    for o, w, h, tone in zip(origin, each(wide, len(origin)), each(high, len(origin)), rows(rgb, len(origin))):
        def line(long):
            few = max(1, int(round((long-2.*lip)/size)))
            return np.concatenate([[0.], np.linspace(lip, long-lip, few+1), [long]]) if long > 3.*lip else (
                np.linspace(0., long, 3))
        x, y = np.meshgrid(line(w), line(h), indexing='ij')
        p = o+x[..., None]*u+y[..., None]*v
        near = np.minimum(np.minimum(x, w-x), np.minimum(y, h-y))
        d = waves(p.reshape(-1, 3)).reshape(x.shape)-.007*(near < .5*lip)
        p = p+d[..., None]*n
        a = np.gradient(p, axis=0)
        b = np.gradient(p, axis=1)
        normal = unit(np.cross(a, b))
        # The lime was brushed on thicker here and thinner there.
        thin = waves(p.reshape(-1, 3)*.55+17.).reshape(x.shape)
        colour = tone*np.exp(rng.normal(0., .02, x.shape)+14.*(thin-thin.mean())-.42*(near < .5*lip))[..., None]
        for _ in range(rng.poisson(.55*min(w*h, 1.6))):
            _crack(mesh, o, u, v, n, w, h, tone, rng, waves)
        i, j = np.meshgrid(np.arange(x.shape[0]-1), np.arange(x.shape[1]-1), indexing='ij')
        q, m = (i*x.shape[1]+j).ravel(), x.shape[1]
        mesh.add(p, normal, np.stack([x, y], -1)+rng.uniform(0., 5., 2), colour, kind,
                 np.concatenate([np.stack([q, q+m, q+m+1], 1), np.stack([q, q+m+1, q+1], 1)]), .9)


def sheets(mesh, origin, u, v, wide, high, rgb, rng, kind='plaster', cells=5, swell=.004,
           rough=.9, grime=None):
    """Hand laid surfaces, each a small grid that swells and sinks a little."""
    origin = np.atleast_2d(np.asarray(origin, float))
    k = len(origin)
    if not k:
        return
    u, v = rows(u, k), rows(v, k)
    n = np.cross(u, v)
    wide, high = each(wide, k), each(high, k)
    m = cells+1
    s, t = np.meshgrid(np.linspace(0., 1., m), np.linspace(0., 1., m), indexing='ij')
    d = rng.normal(0., 1., (k, m, m))
    d = (d+np.roll(d, 1, 1)+np.roll(d, 1, 2)+np.roll(d, -1, 1)+np.roll(d, -1, 2))*.45*swell
    du = np.gradient(d, axis=1)*cells/wide[:, None, None]
    dv = np.gradient(d, axis=2)*cells/high[:, None, None]
    x, y = s[None]*wide[:, None, None], t[None]*high[:, None, None]
    p = (origin[:, None, None]+x[..., None]*u[:, None, None]+y[..., None]*v[:, None, None]
         + d[..., None]*n[:, None, None])
    normal = unit(n[:, None, None]-du[..., None]*u[:, None, None]-dv[..., None]*v[:, None, None])
    shift = rng.uniform(0., 5., (k, 1, 1, 2))
    uv = np.stack([x, y], -1)+shift
    tone = np.broadcast_to(rows(rgb, k)[:, None, None], p.shape)
    tone = tone*(1.+rng.normal(0., .025, (k, m, m, 1)))
    if grime is not None:
        tone = tone*grime(p)[..., None]
    i, j = np.meshgrid(np.arange(cells), np.arange(cells), indexing='ij')
    q = (i*m+j).ravel()
    quad = np.stack([q, q+m, q+m+1, q, q+m+1, q+1], 1).reshape(-1, 3)
    mesh.add(p, normal, uv, tone, kind, quad[None]+np.arange(k)[:, None, None]*m*m, rough)


def flat(mesh, corners, rgb, kind='plaster', rough=.9, scale=1., uv=None):
    """Plain faces from corners in order, each with its own normal."""
    corners = np.asarray(corners, float)
    if corners.ndim == 2:
        corners = corners[None]
    k, m, _ = corners.shape
    n = unit(np.cross(corners[:, 1]-corners[:, 0], corners[:, 2]-corners[:, 0]))
    a = unit(corners[:, 1]-corners[:, 0])
    b = np.cross(n, a)
    if uv is None:
        d = corners-corners[:, :1]*0.
        uv = np.stack([(d*a[:, None]).sum(2), (d*b[:, None]).sum(2)], 2)*scale
    fan = np.stack([np.zeros(m-2, int), np.arange(1, m-1), np.arange(2, m)], 1)
    mesh.add(corners, np.broadcast_to(n[:, None], corners.shape), uv,
             np.broadcast_to(rows(rgb, k)[:, None], corners.shape), kind,
             fan[None]+np.arange(k)[:, None, None]*m, rough)


def turned(mesh, base, profile, rgb, kind='limestone', around=24, rough=.85, start=0., sweep=2*np.pi,
           tone=None, soft=False, wobble=0.):
    """A body of revolution from (radius, height) pairs. soft rounds the bends
    that are not sharp, wobble makes it a little oval as from a slow wheel."""
    profile = np.asarray(profile, float)
    base = np.asarray(base, float)
    around = max(6, around//3) if mesh.coarse else around
    angle = start+np.linspace(0., sweep, around+1)
    ring = np.stack([np.cos(angle), np.sin(angle), np.zeros_like(angle)], 1)
    oval = (1.+wobble*np.cos(2.*angle+1.))[:, None]
    slope = np.diff(profile, axis=0)
    flat_ = unit(np.stack([slope[:, 1], -slope[:, 0]], 1))
    bent = np.concatenate([flat_[:1], unit(flat_[1:]+flat_[:-1]), flat_[-1:]])
    for s in range(len(slope)):
        r0, z0 = profile[s]
        r1, z1 = profile[s+1]
        d = slope[s]
        length = np.hypot(*d)
        if length < 1e-6:
            continue
        nr, nz = d[1]/length, -d[0]/length
        lo = base+ring*oval*r0+UP*z0
        hi = base+ring*oval*r1+UP*z1
        n = ring*nr+UP*nz
        ends = [n, n]
        if soft:
            for end, other in ((0, s-1), (1, s+1)):
                if 0 <= other < len(slope) and flat_[s]@flat_[other] > .6:
                    q = bent[s+end]
                    ends[end] = ring*q[0]+UP*q[1]
        r = max(r0, r1)
        uv0 = np.stack([angle*r, np.full_like(angle, z0)], 1)
        uv1 = np.stack([angle*r, np.full_like(angle, z0+length)], 1)
        m = around+1
        q = np.arange(around)
        quad = np.stack([q, q+1, q+1+m, q, q+1+m, q+m], 1).reshape(-1, 3)
        colour = np.broadcast_to(np.asarray(rgb if tone is None else tone(s), float), (2*m, 3))
        mesh.add(np.concatenate([lo, hi]), np.concatenate(ends), np.concatenate([uv0, uv1]),
                 colour, kind, quad, rough)


def rods(mesh, a, b, radius, rgb, kind='plain', around=6, rough=.8, tip=1., rng=None, blind=False):
    """Thin round pieces: withies, pegs, bars and cords. The first end of a blind
    one is in the wood and has no face."""
    a = np.atleast_2d(np.asarray(a, float))
    k = len(a)
    if not k:
        return
    b = rows(b, k)
    radius = each(radius, k)
    along = unit(b-a)
    side = np.cross(along, np.where(abs(along[:, 2:]) > .9, [[1., 0., 0.]], [[0., 0., 1.]]))
    side = unit(side)
    other = np.cross(along, side)
    angle = np.linspace(0., 2*np.pi, around+1)
    ring = np.cos(angle)[None, :, None]*side[:, None]+np.sin(angle)[None, :, None]*other[:, None]
    lo = a[:, None]+ring*radius[:, None, None]
    hi = b[:, None]+ring*radius[:, None, None]*tip
    length = np.linalg.norm(b-a, axis=1)
    m = around+1
    uv = np.empty((k, 2*m, 2))
    uv[..., 0] = np.tile(angle, 2)*radius[:, None]
    uv[:, :m, 1] = 0.
    uv[:, m:, 1] = length[:, None]
    if rng is not None:
        uv += rng.uniform(0., 3., (k, 1, 2))
    q = np.arange(around)
    quad = np.stack([q, q+1, q+1+m, q, q+1+m, q+m], 1).reshape(-1, 3)
    p = np.concatenate([lo, hi], 1)
    mesh.add(p, np.concatenate([ring, ring], 1), uv,
             np.broadcast_to(rows(rgb, k)[:, None], p.shape), kind,
             quad[None]+np.arange(k)[:, None, None]*2*m, rough)
    fan = np.stack([np.zeros(around-2, int), np.arange(1, around-1), np.arange(2, around)], 1)
    for q, sign, order in ((hi, 1., fan), (lo, -1., fan[:, ::-1]))[:2-blind]:
        q = q[:, :around]
        mesh.add(q, np.broadcast_to(sign*along[:, None], q.shape), q[..., :2],
                 np.broadcast_to(rows(rgb, k)[:, None], q.shape), kind,
                 order[None]+np.arange(k)[:, None, None]*around, rough)


def paint(rgb, rng, k, spread=.08, warm=.02):
    """k tones around one colour."""
    tone = np.exp(rng.normal(0., spread, (k, 1)))
    lean = rng.normal(0., warm, (k, 1))*np.array([[1., 0., -1.]])
    return np.clip(np.asarray(rgb)*tone*(1.+lean), .004, .95)
