"""Loose stalks of straw and hay. Many of them are one piece of mesh."""
import numpy as np

from aperture_craft import TAU, cos, sin, quads
from holding_yard_forms import STRAW, UP
import holding_yard_surface as surface

HAY = np.array([.335, .287, .128])


def stalks(g, paths, radius, tint, *, sides=3, rough=.84, material=surface.STRAW):
    """Sweep a small section along each path of points, all stems at once."""
    n, k = paths.shape[:2]
    along = np.gradient(paths, axis=1)
    along /= np.linalg.norm(along, axis=2, keepdims=True)
    seed = np.random.default_rng(n+17*k)
    hint = seed.normal(size=(n, 1, 3))
    v = np.cross(along, hint)
    v /= np.linalg.norm(v, axis=2, keepdims=True)
    u = np.cross(v, along)
    a = TAU*np.arange(sides)/sides
    r = np.reshape(radius, (n, 1, 1, 1))*np.linspace(1.08, .72, k)[None, :, None, None]
    xyz = paths[:, :, None]+r*(u[:, :, None]*cos(a)[:, None]+.8*v[:, :, None]*sin(a)[:, None])
    faces = quads(k, sides, True)[None]+(np.arange(n)*k*sides)[:, None, None]
    colour = np.empty((n, k, sides, 5), 'f')
    shade = seed.uniform(.9, 1.1, (n, k, 1, 1))
    colour[..., :3] = np.clip(np.reshape(tint, (n, 1, 1, 3))*shade, .004, .9)
    colour[..., 3], colour[..., 4] = .013, rough
    length = np.cumsum(np.linalg.norm(np.diff(paths, axis=1, prepend=paths[:, :1]), axis=2), axis=1)
    chart = np.empty((n, k, sides, 3), 'f')
    # Seen from between two faces no face is edge on, so none needs a seam.
    chart[..., 0] = seed.uniform(0., 1., (n, 1, 1))+np.reshape(radius, (n, 1, 1))*cos(a-np.pi/6.)
    chart[..., 1] = seed.uniform(0., 1.7, (n, 1, 1))+length[:, :, None]
    chart[..., 2] = material
    g.points.append(xyz.reshape(-1, 3))
    g.faces.append(faces.reshape(-1, 4)+g.first)
    g.colours.append(colour.reshape(-1, 5))
    g.charts.append(chart.reshape(-1, 3))
    g.first += n*k*sides


def dye(rng, count, base=STRAW, dark=1.):
    tint = base*rng.uniform(.6, 1.22, (count, 1))*dark
    tint[:, 2] *= rng.uniform(.93, 1.4, count)
    return tint


def scattered(g, rng, height, x, y, length, *, lift=.012, base=STRAW, dark=1., radius=(.0012, .0026)):
    """Stalks that lie on a surface where they fell. x and y are their middles."""
    n = len(x)
    turn = rng.uniform(0., TAU, n)
    bend = rng.normal(0., .16, n)
    t = np.array([-.5, -.17, .17, .5])
    size = rng.uniform(.35, 1., n)*length
    a = turn[:, None]+bend[:, None]*t*2.
    px = x[:, None]+t*size[:, None]*cos(a)
    py = y[:, None]+t*size[:, None]*sin(a)
    r = rng.uniform(*radius, n)
    pz = height(px, py)+r[:, None]+rng.random((n, 1))**2*lift*np.array([.3, 1.1, 1., .35])
    stalks(g, np.stack((px, py, pz), axis=-1), r, dye(rng, n, base, dark))


def pile(g, rng, height, count, points, out, length, *, base=STRAW, dark=1., radius=(.0013, .0028),
         way=None, proud=.3):
    """Stalks half pulled out of the face of a heap. out points away from it.
    Those that were forked up together lie one way."""
    pick = rng.integers(0, len(points), count)
    p, n = points[pick], out[pick]
    side = np.cross(n, rng.normal(size=(count, 3)))
    side /= np.linalg.norm(side, axis=1)[:, None]
    if way is not None:
        side = .55*side+way[pick]*rng.choice((-1., 1.), (count, 1))
        side /= np.linalg.norm(side, axis=1)[:, None]
    size = rng.uniform(.3, 1., (count, 1))*length
    lean = n*rng.uniform(.02, proud, (count, 1))+side-.25*UP
    lean /= np.linalg.norm(lean, axis=1)[:, None]
    droop = -UP*size*rng.uniform(.02, .22, (count, 1))
    t = np.array([0., .3, .66, 1.])[None, :, None]
    paths = p[:, None]-.03*n[:, None]+lean[:, None]*size[:, None]*t+droop[:, None]*t*t
    if height is not None:
        paths[..., 2] = np.maximum(paths[..., 2], height(paths[..., 0], paths[..., 1])+.004)
    stalks(g, paths, rng.uniform(*radius, count), dye(rng, count, base, dark))
