"""Bedded chalk rubble. Dimensions and fracture shapes are reconstructions."""
import numpy as np

from holding_yard_surface import STONE, EARTH

UP = np.array([0., 0., 1.])
PALE = np.array([.448, .398, .322])


def splits(rng, length, pitch):
    """Mixed large slabs and pins, without a short remainder at the ends."""
    n = max(1, round(length/pitch))
    span = rng.uniform(.56, 1.43, n)
    span *= np.where(rng.random(n) < .18, .61, 1.)
    edges = np.r_[0., np.cumsum(span)]
    return edges*(length/edges[-1])


def chalk(g, p, u, w, h, d, key, tint, slope, cope=False):
    """A broken slab with separate upper and lower edges and a skewed joint."""
    rng = np.random.default_rng(int(key))
    v = np.cross(UP, u)
    # Each corner breaks at its own distance from the end. A second lip
    # just inside the exposed face keeps the central split relatively flat.
    a, b, c, e = rng.uniform(.11, .55, 4)
    x = np.array([-.99+a, -.32, .26, 1.-b, 1., .98, 1., 1.-c,
                  .24, -.34, -1.+e, -1., -.979, -1.])
    y = np.array([-1., -.98, -1., -1., -.69, .04, .73, 1.,
                  .98, 1., .95, .67, -.072, -.76])
    if cope and rng.random() < .5:
        x, y = -x, -y
    r = np.array([0., .16, .67, .914, 1.])[:, None]
    m = rng.uniform(.92, 1.05, len(x))
    tooth = rng.random(len(x))**4
    crown = rng.uniform(-.13, .13, len(x))+.083*x*rng.uniform(-1., 1.)
    flake = np.array([.106, .014, .0, .057, .162])[:, None]
    rind = (m-flake*(.56+1.3*tooth)+rng.uniform(-.035, .035, (len(r), len(x))))
    end = x*rind + rng.uniform(-.182, .182)*(r-.44)
    side = y*rind + rng.uniform(-.129, .129)*(r-.5)+rng.uniform(-.095, .095)*x
    dx = .5*w*end
    dy = .5*d*side
    z = h*(r+.64*crown+.43*crown*r + .036*side)
    z += slope*dx
    if cope:
        z += r*(.024*(1.-y*y)+rng.uniform(-.022, .022)*y)
    xyz = p+dx[..., None]*u+dy[..., None]*v+z[..., None]*UP
    # Clay discolours the underside. Fresh split edges are less earthy.
    stain = np.clip(.78-r+.32*crown+.21*side, 0., 1.)
    patina = rng.uniform(.914, 1.067, len(x))-.227*stain+.105*tooth
    rgb = tint*patina[..., None]
    rgb[..., 2] *= 1.-.145*stain
    g.grid(xyz, rgb, .013, .802+.076*stain, around=True, caps=True, material=STONE)


def revetment(group, ground, a, b, key):
    """Site 71. Clay packing behind a roughly 0.61 m chalk bank edge."""
    rng = np.random.default_rng(136871+key)
    length = np.linalg.norm(b-a)
    along = np.r_[(b-a)/length, 0.]
    outward = np.cross(UP, along)
    start = np.r_[a, 0.]
    distance = np.linspace(0., length, round(length/.138)+1)
    drift = .016*np.sin(distance*2.143+key)
    track = start+distance[:, None]*along+drift[:, None]*outward
    level = ground.height(track[:, 0], track[:, 1])
    # The earth core ties the ends to the slope. No daylight through
    # the joints and no straight, freestanding plane behind the slabs.
    bed = np.convolve(np.pad(level, 1, mode='edge'), [.25, .5, .25], mode='valid')
    crown = .302+.045*np.sin(2.11*distance+key)+.019*np.cos(5.7*distance)
    shape = np.array([[-.219, -.129], [.214, -.148], [.211, .055],
                      [.152, .138], [.089, .206], [-.183, .207]])
    core = track[:, None]+shape[:, 0, None]*outward+UP*(
        bed[:, None, None]+shape[:, 1, None]+(crown[:, None, None]-.31)*.65)
    group.grid(core, [.182, .134, .081], .008, .91, around=True, caps=True, material=EARTH)
    # Course heights follow the bank. Vary the joints separately so the
    # wedge-like ends of a slab can sit on two smaller pieces beneath.
    heights = [bed-.128]
    for j, h in enumerate((.01, .107, .197)):
        heights.append(bed+h+(crown-.31)*(.18+.24*j)+.022*np.sin(distance*3.85+key+j))
    heights.append(bed+crown)
    for row, pitch in enumerate((.388, .343, .261, .367)):
        top = row == 3
        for sign in ((0,) if top else (1, -1)):
            run = splits(rng, length, pitch*rng.uniform(.88, 1.21))
            for left, right in zip(run, run[1:]):
                centre = .5*(left+right)
                lo, hi = [np.interp(centre, distance, z) for z in heights[row:row+2]]
                width = right-left
                gradient = np.diff(np.interp([left,right],distance,bed))[0]/width
                side = np.interp(centre, distance, drift)+sign*(.17-.013*row)
                h = hi-lo+.031
                p = start+centre*along+side*outward+UP*(lo-.014)
                depth = rng.uniform(.509, .606) if top else rng.uniform(.252, .322)
                tone = rng.uniform(.753, 1.134)*(.788+.067*row)
                tint = PALE*tone
                if width > .329 and h > .119 and rng.random() < .31:
                    # Thin packing stones below a short slab.
                    size = h*rng.uniform(.35, .49)
                    chalk(group, p, along, width+.015, size+.011, depth*.962,
                          rng.integers(1<<30), tint*.843, gradient)
                    h -= size
                    p += UP*(size-.005)
                chalk(group, p, along, width+.016, h, depth, rng.integers(1<<30),
                      tint, gradient, top)
