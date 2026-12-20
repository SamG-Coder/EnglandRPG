"""Exposed cereal sheaves on the cart and in the barn, in metres.

The eleven stations come from holding_yard_work.bundle. The sixth lies
under the tie. The core carries the crop between full-length stalks and
shorter broken ends. These densities and dimensions are artistic choices.
"""
import numpy as np

from aperture_craft import TAU, colour, cos, noise, sin
from holding_yard_forms import STRAW, UP
import holding_yard_surface as surface


def _culms(g, paths, axis, u, v, radii, rng, sides=5):
    """Sweep a slightly crushed, slant-cut section around each strand."""
    count, rings = paths.shape[:2]
    theta = TAU*np.arange(sides)/sides+rng.uniform(0., TAU, (count, 1))
    across = cos(theta)
    along = sin(theta)*rng.uniform(.81, 1.03, (count, 1))
    section = across[..., None]*u+along[..., None]*v
    xyz = paths[:, :, None]+radii[..., None, None]*section[:, None]
    cut = across*rng.uniform(-.73, .66, (count, 1))+.17*along
    xyz[:, 0] += (cut*radii[:, :1])[..., None]*axis
    # Ripening, thin split skins and paler stalks vary independently.
    tint = STRAW*rng.uniform(.658, 1.284, (count, 1))
    tint[:, 2] *= rng.uniform(.95, 1.39, count)
    strength = rng.uniform(.946, 1.057, (count, rings))
    strength[:, 0] *= 1.066
    rgb = tint[:, None, None]*strength[:, :, None, None]
    for points, colours in zip(xyz, rgb):
        g.grid(points, colours, .014, .833, around=True, caps=True, material=surface.STRAW)


def _outer_stems(g, centre, axis, u, v, rng):
    """Stems are caught under the binding, spreading in small groups on either side."""
    # Around seven millimetres apart at the cut, closer under the rope.
    count = 148

    def rand():
        return rng.uniform(-1., 1., count)

    a = TAU*(np.arange(count)+.32*rand())/count
    radial = cos(a)[:, None]*u+sin(a)[:, None]*v
    tangent = cos(a)[:, None]*v-sin(a)[:, None]*u
    tufts = .61*sin(13.*a+rng.uniform(0., TAU))+.39*sin(21.*a+rng.uniform(0., TAU))
    spread = tufts+.43*rand()
    bias = .5*sin(8.*a)+.5*rand()
    root = .173+.012*spread+.008*rand()
    waist = .102+.0011*rand()
    tip = .111+.017*spread+.019*rand()
    paths = np.empty((count, 5, 3))
    paths[:, 0] = (centre[0]+root[:, None]*radial+(.009*bias)[:, None]*tangent
                   +(-.022+.024*tufts+.045*rand())[:, None]*axis)
    paths[:, 1] = (.5*(centre[2]+centre[3])+(.154+.009*spread)[:, None]*radial
                   +(.004*bias)[:, None]*tangent)
    paths[:, 2] = centre[5]+waist[:, None]*radial
    paths[:, 3] = centre[7]+(.142+.012*spread)[:, None]*radial+(.008*rand())[:, None]*tangent
    paths[:, 4] = (centre[-1]+tip[:, None]*radial+(.027*rand())[:, None]*tangent
                   +(.018+.038*bias+.048*rand())[:, None]*axis)
    radius = (.00249+.00052*rand())[:, None]
    _culms(g, paths, axis, u, v, radius*[1., 1., .89, .86, .625], rng)


def _cut_ends(g, p, axis, u, v, rng):
    """Closed ends of shorter stalks project through the broken cut face."""
    # Nearby ends were cut together, then pulled into tufts. Displace them
    # across the cut in a common direction and let the loose ends drop.
    count = 56
    i = np.arange(count)
    a = 2.399963*i+rng.uniform(-.237, .237, count)
    r = .128*np.sqrt((i+.36)/count)
    x, y = r*cos(a), r*sin(a)
    direction = rng.uniform(-np.pi, np.pi)
    drop = UP-axis[2]*axis
    lean = .011*(cos(direction)*u+sin(direction)*v)-.025*drop
    lean = lean+rng.uniform(-.019, .019, (count, 1))*u+rng.uniform(-.018, .018, (count, 1))*v
    centre = p+x[:, None]*u+y[:, None]*v
    s = rng.uniform(0., TAU, (count, 1))+.5*np.pi*np.arange(4)
    patch = cos(s)[..., None]*u+sin(s)[..., None]*v
    points = centre[:, None]+patch*rng.uniform(.005, .018, (count, 4, 1))
    length = rng.uniform(.021, .084, (count, 1, 1))+rng.uniform(-.023, .033, (count, 4, 1))
    tip = points+lean[:, None]+patch*rng.uniform(.0, .017, (count, 4, 1))-length*axis
    depth = np.linalg.norm(points-p, axis=2, keepdims=True)
    inset = np.minimum(1., .114/np.maximum(.001, depth))
    base = p+inset*(points-p)+.106*axis
    paths = np.stack((tip, base), axis=2).reshape(-1, 2, 3)
    radius = rng.uniform(.00178, .00304, (len(paths), 1))
    _culms(g, paths, axis, u, v, radius*[.945, 1.], rng, sides=4)


def exposed_sheaf(g, centre, xyz, shade, axis, u, v, key):
    """A packed core occludes the interior between individually modelled stalks."""
    # Keep the layout generator's stream independent of the detail count.
    rng = np.random.default_rng(7641+key)
    a = TAU*np.arange(xyz.shape[1])/xyz.shape[1]
    scale = np.array([.793, .851, .877, .906, 1., 1., 1., .864, .79, .731, .687])
    xyz = centre[:, None]+(xyz-centre[:, None])*scale[:, None, None]
    # Rope pressure keeps a circular core directly beneath the turns. Seat
    # the thin stems in that core before letting them diverge at the edges.
    radial = cos(a)[:, None]*u+sin(a)[:, None]*v
    for i, station, radius in ((4, -.047, .111), (5, 0., .106), (6, .047, .111)):
        xyz[i] = centre[5]+station*axis+radius*radial

    # Separate the transverse face from the fluted perimeter. Its relief
    # follows broken clumps across the full disc, without a central rosette.
    p = centre[0]+.057*axis
    rim = xyz[0]-centre[0]
    rim -= (rim @ axis)[:, None]*axis
    r = np.array([.182, .397, .623, .813, 1.])[:, None]
    offsets = r[:, :, None]*rim
    x, y = offsets @ u, offsets @ v
    clumps = noise(x*24., y*24., key)
    relief = .008*clumps+.005*noise(x*42., y*42., key+31)
    caps = p+offsets+relief[:, :, None]*axis
    gain = .839+.119*clumps+.101*noise(x*36., y*36., key+7)
    xyz[1] += (.087-(xyz[1]-centre[0]) @ axis)[:, None]*axis

    # Both end charts are transverse. The grain end keeps the stalk
    # material and must not interpolate across the full bundle perimeter.
    g.grid(np.vstack((caps, xyz[1:])), colour(STRAW, np.vstack((gain, shade[1:]))),
           .015, .801, around=True, caps=True, end_rows=(len(caps)-1, 0),
           cap_material=(surface.STUBBLE, surface.STRAW))
    _outer_stems(g, centre, axis, u, v, rng)
    _cut_ends(g, centre[0], axis, u, v, rng)
