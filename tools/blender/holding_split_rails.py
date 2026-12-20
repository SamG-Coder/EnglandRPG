"""Split rails laid in short, overlapping lengths across bank and toft posts."""
import numpy as np

from aperture_craft import TAU, colour, mix
from holding_yard_forms import UP, RIND
from holding_yard_surface import BARK, TIMBER


def rail(group, path, radius, key, *, sides=12):
    """Retain the round back and expose the split face along one side."""
    path = np.asarray(path)
    t = np.linspace(0., 1., len(path))[:, None]
    # The roll of the cleft varies with each limb, not with the camera.
    angle = np.arange(sides)*TAU/sides
    roll = .43*np.sin(key*3.271)+.28*t*np.cos(key)+(key % 2)*np.pi
    direction = np.gradient(path, axis=0)
    side = np.cross(direction, UP)
    side /= np.linalg.norm(side, axis=1)[:, None]
    vertical = np.cross(side, direction)
    vertical /= np.linalg.norm(vertical, axis=1)[:, None]
    across = side*np.cos(roll)+vertical*np.sin(roll)
    up = vertical*np.cos(roll)-side*np.sin(roll)
    eye = np.maximum(0., np.cos(angle-1.718*key+t*.87))**6
    knot = eye*np.maximum(0., np.sin(key*.272+7.*t))**4
    rib = np.sin(3.*angle+.617*key+3.41*t)
    # Carry the wider butt through the first support. The adze leaves a
    # short, oblique cut through the end, not a perfect circular disk.
    size = radius*(1.153-.31*t+.081*rib+.18*knot)
    flat = np.maximum(0., np.sin(angle)-.29)
    x = size*(np.sin(angle)-.954*flat)
    y = size*np.cos(angle)
    cut = ((t == 0.) | (t == 1.))*(.52*y+.29*x+.002*rib)
    xyz = (path[:, None]+x[..., None]*across[:, None]+y[..., None]*up[:, None]
           +cut[..., None]*(direction/np.linalg.norm(direction, axis=1)[:, None])[:, None])
    face = np.minimum(1., 2.27*flat+.21*eye)
    weather = .93+.171*np.cos(.571*key)+.172*rib+.119*np.sin(11.*t-key)-.41*knot
    rgb = colour(mix(RIND, [.245, .171, .102], face), weather)
    group.grid(xyz, rgb, .016, .835-.099*face+.043*rib, around=True, caps=True,
               material=TIMBER if key % 4 else BARK)


def paling(group, foot, head, radius, key):
    """Bury the dark heel and leave a slanting, slightly split crown."""
    angle = np.arange(10)*TAU/10.+key
    t = np.array([0., .41, .84, 1.])[:, None]
    rib = np.sin(3.*angle+t+key)
    r = radius*(1.14-.265*t+.105*rib+.071*np.cos(5.*angle+key))
    x, y = r*np.cos(angle), r*np.sin(angle)
    nick = np.maximum(0., np.cos(angle+3.*key))**8
    cut = (t == 1.)*(.584*x-.251*y-.021*nick+.004*rib)
    heel = foot-.16*UP
    xyz = (heel+t[..., None]*(head-heel)+np.stack((x, y, cut), axis=-1))
    bare = (.5+.5*np.sin(2.*angle+key-.84*t))**3
    tint = mix(RIND, [.229, .166, .102], bare*.792)
    group.grid(xyz, colour(tint, (.58+.54*t+.158*rib-.173*nick)), .014,
               .858-.107*bare, around=True, caps=True, material=BARK)


def boundary(group, ground, rng, a, b, start, end, return_post, index):
    """On the wider bank, spring short cleft rails around the driven pales."""
    length = np.linalg.norm(b-a)
    along = (b-a)/length
    inward = np.array([along[1], -along[0]])
    n = int(np.ceil(length/1.55))
    span = np.r_[0., np.cumsum(rng.uniform(.82, 1.16, n))]
    span *= length/span[-1]
    shake = rng.uniform(-.064, .064, n+1)
    shake[[0, -1]] = 0.
    xy = a+span[:, None]*along+shake[:, None]*inward
    feet = np.column_stack((xy, ground.height(*xy.T)))
    heads = feet+rng.uniform([-.054, -.054, .558], [.054, .054, .791], (n+1, 3))
    radius = rng.uniform(.036, .052, n+1)
    # At each corner the next run owns the post. There are separate
    # gateposts at both openings and one last post against the stone.
    heads[[0, -1], :2] = xy[[0, -1]]
    radius[[0, -1]] = .046
    for k in range(int(start), n+int(return_post)):
        paling(group, feet[k], heads[k], radius[k], index*53+k)
    for row, height in enumerate((.101, .215, .342, .471)):
        level = height+rng.uniform(-.031, .031, n+1)
        anchor = feet+(heads-feet)*(level/(heads[:, 2]-feet[:, 2]))[:, None]
        first = 0
        hand = (-1)**row
        while first < n:
            last = min(n, first+rng.integers(2, 4))
            # The replacement length laps on the opposite side of the
            # common post. No branch spans the entire side of a field.
            knots = np.arange(first, last+1)
            turn = hand*(-1.)**np.arange(len(knots))
            centre = anchor[knots].copy()
            centre[:, :2] += (turn*(radius[knots]+.005))[:, None]*inward
            middle = .5*(centre[1:]+centre[:-1])
            middle[:, 2] -= rng.uniform(.008, .064, len(middle))
            middle[:, :2] += rng.uniform(-.051, .051, (len(middle), 1))*inward
            path = np.empty((2*len(knots)+1, 3))
            path[1:-1:2], path[2:-1:2] = centre, middle
            path[0] = centre[0]-np.r_[along*rng.uniform(.085, .182), rng.uniform(-.022, .02)]
            path[-1] = centre[-1]+np.r_[along*rng.uniform(.095, .18), rng.uniform(-.049, .018)]
            # Keep a free end clear of an open entrance.
            if start and first == 0:
                path[0] = centre[0]-.056*np.r_[along, 0.]
            if end and last == n:
                path[-1] = centre[-1]+.056*np.r_[along, 0.]
            rail(group, path, rng.uniform(.023, .033), index*151+row*31+first, sides=8)
            first, hand = last, -turn[-1]
