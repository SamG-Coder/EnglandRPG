"""Loose straw and broken rut shoulders on the West Row. Local metres."""
import numpy as np

from holding_ground import _noise, _smooth, axle, yard_track
from holding_yard_surface import EARTH


def curls(ground, rng, x, y, angle):
    """Press both cut ends into the tread. Leave a varying arch between."""
    n = len(x)
    axis = np.column_stack((np.cos(angle), np.sin(angle)))
    cross = np.column_stack((-np.sin(angle), np.cos(angle)))
    length = rng.uniform(.033, .237, (n, 1, 1))
    width = rng.uniform(.0011, .00236, (n, 1, 1))
    flex = rng.uniform(-1., 1., (n, 1, 1))*np.minimum(.017, .137*length)
    bow = rng.uniform(.0012, .0098, (n, 1, 1))*np.minimum(1., length/.115)
    # Leave two ragged lips on a cut end. The projecting edges bind to
    # the ground. A thin, slightly twisted ridge rises along the stem.
    side = np.linspace(1., -1., 5)
    s = np.array([.0, .073, .227, .413, .638, .791, .889, 1.])[None, :, None]
    split = rng.uniform(.0, .078, (n, 1, 1))*np.array([.0, .31, 1., .44, .0])
    t = s-np.where(s == 1., split, .0)
    twist = .277*np.sin(5.14*t+angle[:, None, None])
    arch = 4.*t*(1.-t)
    thick = width*(.86+.21*arch-.24*t)
    off = side*thick+flex*arch
    xy = np.column_stack((x, y))[:, None, None]
    xy = xy+(t*length)[..., None]*axis[:, None, None]+off[..., None]*cross[:, None, None]
    z = ground.height(xy[..., 0], xy[..., 1])
    z += bow*arch-.00032+thick*(.68+twist*side)*(1.-side*side)
    xyz = np.concatenate((xy, z[..., None]), axis=-1)
    old = rng.random((n, 1, 1, 1))
    tint = [.146, .084, .026]+old*np.array([.329, .249, .133])
    grain = .96+.089*np.sin(5.*t+angle[:, None, None])+.102*arch
    grain += .07*twist-.135*abs(side)+.144*(1.-side*side)
    return xyz.reshape(n, -1, 3), (tint*grain[..., None]).reshape(n, -1, 3)


def banks(ground, rng):
    """Broken lengths on the shoulders of existing cuts. Both axes in metres."""
    lanes, yards = 703, 421
    n = lanes+yards
    route = np.arange(n) < lanes
    # Move from the centre of each existing wheel bed to one of its
    # shoulders. Use the axle variation and offsets of the original cuts.
    sign, side = rng.choice([-1., 1.], (2, n))
    step = side*rng.uniform(.131, .225, n)
    y = rng.uniform(.26, 23.5, n)
    x = ground.lane_x(y)+sign*(.75+step)
    _, gap = axle(x-ground.lane_x(y), y, _noise(x, y, 1.37, 7))
    x += sign*(step-gap)
    x[~route] = rng.uniform(-16.4, 1.04, yards)
    y[~route] = 9.7+sign[~route]*(.75+step[~route])
    offset = yard_track(x, y, .0, _noise(x, y, 1.37, 7))
    y[~route] += (sign*(.75+step)-offset)[~route]
    # Preserve stretches where the trodden material has worn smooth.
    scars = _noise(x, y, .473, 305)+.52*_noise(x, y, .185, 306)
    active = rng.random(n) < .19+.67*_smooth(-.52, .59, scars)
    keep = np.flatnonzero(active)
    count = rng.integers(2, 6, len(keep))
    group = np.repeat(keep, count)
    order = np.arange(len(group))-np.repeat(count.cumsum()-count, count)
    group_angle = np.where(route, np.pi/2., .0)+rng.normal(.0, .174, n)
    radius = rng.uniform(.033, .084, n)[group]*rng.uniform(.77, 1.09, len(group))
    run = radius*(1.57*order)*rng.uniform(.82, 1.21, len(group))
    radius /= 1.+.41*order
    direction = group_angle[group]
    spread = rng.normal(.0, .031, len(group))
    x = x[group]+np.cos(direction)*run-np.sin(direction)*spread
    y = y[group]+np.sin(direction)*run+np.cos(direction)*spread
    # Leave the ground under the swinging leaves unobstructed, and
    # avoid each planted edge even if a short fragment strays from a rut.
    clear = ((x > .52) | (x < -2.36)) & (ground.cover(x, y) == 0.)
    turn = direction+rng.normal(.0, .39, len(group))
    return x[clear], y[clear], radius[clear], turn[clear]


def clods(g, ground, rng):
    """Thin flakes of compacted earth break away on the displaced lips."""
    x, y, radius, turn = banks(ground, rng)
    n, points = len(x), 11
    # Keep a slightly flatter face on the pressed side and a ragged edge
    # at the break. The lower ring follows the actual slope below grade.
    phase = np.arange(points)+rng.uniform(-.23, .23, (n, points))
    phase *= 2.*np.pi/points
    size = rng.uniform(.82, 1.19, (n, points))*radius[:, None]
    wide = rng.uniform(.34, .71, (n, 1))
    u, v = size*np.cos(phase), size*np.sin(phase)*wide
    reach = .688*radius[:, None]*wide
    trim = reach/np.maximum(reach, v-u*rng.uniform(-.154, .154, (n, 1)))
    u, v = u*trim, v*trim
    c, s = np.cos(turn)[:, None], np.sin(turn)[:, None]
    scale = np.array([.793, 1., .883, .448])[:, None]
    xx = x[:, None, None]+scale*(u*c-v*s)[:, None]
    yy = y[:, None, None]+scale*(u*s+v*c)[:, None]
    depth = np.clip(radius*rng.uniform(.12, .29, n), .0026, .014)
    tilt = np.sin(phase)*rng.uniform(-.26, .26, (n, 1))
    lift = np.array([-.84, .117, .639, .935])[:, None]+tilt[:, None]*scale
    lift += rng.uniform(-.142, .142, lift.shape)
    xyz = np.stack((xx, yy, ground.height(xx, yy)+depth[:, None, None]*lift), axis=-1)
    # Follow changes in colour and roughness across the drying loam.
    local = np.column_stack([ground._lookup(x, y, channel) for channel in ground.surface.T])
    pigment = local[:, :3]*rng.uniform(.691, 1.066, (n, 1))
    chip = rng.uniform(.86, 1.13, lift.shape)+.133*lift
    for i in range(n):
        g.grid(xyz[i], pigment[i]*chip[i, ..., None], local[i, 3], local[i, 4],
               around=True, caps=True, material=EARTH, cap_material=EARTH)
    return n
