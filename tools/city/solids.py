"""What is solid about the things of York that stand in many places.

The game knows by itself where the walls of things are that stand once. Of a
piece with copies it knows nothing, and one looked and leaned through some two
thousand houses. So the scene brings a few boxes for each such piece, in its own
axes (`site.solids`, src/footing/chase/shells.rs)."""
import numpy as np

CELL = .25
SHY = .06                        # a box ends so far within the cells that it fills
# Pieces whose boxes are measured on their mesh. Houses say themselves where
# their walls are, see House.solid.
MEASURED = ('Church ', 'Curtain ', 'Deep curtain ', 'Low curtain', 'Wall tower ', 'Bar below', 'High bar', 'Low bar', 'Postern',
            'Paling ', 'Shed ', 'Stack ', 'Lean-to ')


def filled(v, f, cell=CELL):
    """The cells that the faces of a mesh go through, and where the first is."""
    a, b, c = (np.asarray(v[f[:, k], :3], float) for k in range(3))
    long = np.maximum.reduce([np.linalg.norm(p-q, axis=1) for p, q in ((a, b), (b, c), (c, a))])
    many = np.maximum(np.ceil(long/(.45*cell)).astype(int), 1)
    low = np.floor(np.minimum.reduce([a, b, c]).min(0)/cell).astype(int)
    size = np.floor(np.maximum.reduce([a, b, c]).max(0)/cell).astype(int)-low+1
    on = np.zeros(size, bool)
    for n in np.unique(many):
        ids = np.flatnonzero(many == n)
        i, j = (q.ravel() for q in np.meshgrid(np.arange(n+1), np.arange(n+1), indexing='ij'))
        i, j = i[i+j <= n]/n, j[i+j <= n]/n
        for part in np.array_split(ids, max(1, len(ids)*len(i)//2_000_000)):
            p = a[part, None]+(b-a)[part, None]*i[:, None]+(c-a)[part, None]*j[:, None]
            on[tuple((np.floor(p.reshape(-1, 3)/cell).astype(int)-low).T)] = True
    return on, low


def joined(on):
    """Few boxes that fill the same cells: first and last cell of each."""
    left, out = on.copy(), []
    for i, j, k in np.argwhere(on):
        if not left[i, j, k]:
            continue
        top = [i, j, k]
        # as high as it goes, then along the longer way, then across
        ways = [2, 0, 1] if on.shape[0] >= on.shape[1] else [2, 1, 0]
        for way in ways:
            while top[way]+1 < on.shape[way]:
                ends = [slice(a, b+1) for a, b in zip((i, j, k), top)]
                ends[way] = top[way]+1
                if not left[tuple(ends)].all():
                    break
                top[way] += 1
        left[tuple(slice(a, b+1) for a, b in zip((i, j, k), top))] = False
        out.append(((i, j, k), tuple(top)))
    return out


def measured(v, f, cell=CELL):
    """The boxes of a mesh."""
    on, low = filled(v, f, cell)
    ends = np.concatenate([v[:, :3].min(0), v[:, :3].max(0)])
    out = []
    for a, b in joined(on):
        lo, hi = (np.array(a)+low)*cell+SHY, (np.array(b)+1+low)*cell-SHY
        lo = np.minimum(np.maximum(lo, ends[:3]), ends[3:]-.02)
        out.append([*lo, *np.maximum(np.minimum(hi, ends[3:]), lo+.02)])
    return np.round(out, 3).tolist()


def footprints(city, names, low=.45, high=1.6):
    """The ground that pieces with copies take from whoever walks: their boxes
    between his knees and his head, as corners in the city."""
    out = []
    for name in names:
        rows = city.patches.get(name)
        if not rows:
            continue
        boxes = [b for b in measured(*city.stock[name].arrays()) if b[2] < high and b[5] > low]
        # A face is thinner than a cell of the map on which people walk.
        boxes = [(b[0]-.1, b[1]-.1, 0., b[3]+.1, b[4]+.1, 0.) for b in boxes]
        for x, y, _, yaw, size, *_ in rows:
            c, s = np.cos(yaw)*size, np.sin(yaw)*size
            for a, b, _, d, e, _ in boxes:
                out.append([(x+c*u-s*v, y+s*u+c*v) for u, v in ((a, b), (d, b), (d, e), (a, e))])
    return out


def of(city):
    """Every piece with its boxes, for the scene."""
    out = {name: np.round(boxes, 3).tolist() for name, boxes in city.solids.items() if city.patches.get(name)}
    for name, mesh in city.stock.items():
        if name not in out and name.startswith(MEASURED) and city.patches.get(name):
            out[name] = measured(*mesh.arrays())
    return dict(sorted(out.items()))
