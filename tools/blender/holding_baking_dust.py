"""Sifted bran, gritty meal and small clumps of dry flour. Dimensions in metres."""
import numpy as np

from aperture_craft import TAU, basis, colour, cos, sin
from holding_neighbours_forms import MEAL
from holding_yard_forms import UP

MEAL_TINT = np.array([.562, .435, .271])
BRAN = np.array([.304, .161, .063])


def crumb(g, point, normal, rng, radius, colour0, flatten=1.):
    """Press a small irregular flake into the measured skin, retaining a thin edge."""
    _, axis, x, y = basis(normal)
    t = np.arange(9)*TAU/9.
    a = rng.uniform(.0, np.pi)
    major = x*cos(a)+y*sin(a)
    minor = y*cos(a)-x*sin(a)
    shape = np.array([.771, 1., .817, .411])[:, None]
    r = radius*shape*(1.+.119*sin(3.*t+a)+.168*cos(2.*t+3.2*a))
    wet = rng.uniform(.39, .813)
    z = radius*flatten*np.array([-.201, .051, .224, .419])[:, None]
    z = z*(1.+.197*sin(2.*t+4.33*a))
    xyz = (point+major*(r*cos(t))[..., None]+minor*(r*wet*sin(t))[..., None]+axis*z[..., None])
    g.grid(xyz, colour(colour0, .964+.117*cos(2.*t-a)), .011, .875,
           around=True, caps=True, material=MEAL, cap_material=MEAL)


def flecks(g, origin, count, seed, hoop=False):
    """Several short loose trails after the hoop has been lifted and tapped."""
    rng = np.random.default_rng(seed)
    origin = np.asarray(origin, float)
    for j in range(count):
        if hoop:
            a = rng.normal(1.53, 1.09) if j % 4 else rng.uniform(.0, TAU)
            r = min(.087, abs(rng.normal(.061+.017*cos(4.32*a), .011 if j % 3 else .039)))
            x, y = r*cos(a), r*sin(a)
            tint = BRAN*1.08 if j % 3 else MEAL_TINT*.832
        else:
            # Leave the rubbed area at the edge of the board mostly bare.
            u = rng.uniform(-1., 1.)
            x = .049*u
            y = .006*sin(3.*u)+rng.normal(.0, .0055*(1.-.54*u))
            tint = MEAL_TINT*(.938 if j % 5 else .481)
        radius = (.00043+.00257*rng.random()**2.35)*(1. if hoop else .822)
        q = origin+[x, y, .0]
        crumb(g, q, UP, rng, radius, tint*rng.uniform(.74, 1.101))


def stuck(g, support, rows, key, grain):
    """Use the actual exposed triangles, including the undulating rim."""
    rng = np.random.default_rng(key)
    for x, y, count, width, angle in rows:
        for _ in range(count):
            u = rng.uniform(-width, width)
            v = rng.normal(.0, .0046)
            p = x+u*cos(angle)-v*sin(angle), y+u*sin(angle)+v*cos(angle), .20
            q, n = support.ray_cast(p, (0., 0., -1.))[:2]
            if q is None or q.z < .047 or n.z < .43:
                continue
            radius = .000416+.00196*rng.random()**2.11
            tint = MEAL_TINT*rng.uniform(.811, 1.21)
            if grain and rng.random() < .162:
                tint = BRAN
            crumb(g, np.array(q), np.array(n), rng, radius, tint, .822)
