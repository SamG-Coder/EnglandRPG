"""Small linen running stitches crossing the turned edge of the dough cloth."""
import numpy as np

from aperture_craft import TAU, colour, sin, cos
from holding_craft_maps import LINEN
from holding_yard_forms import UP, X, stem


def points(field, arc, q):
    return np.stack([np.interp(q, arc, v) for v in field.T], axis=1)


def seam(g, line, normals, rng, flax):
    # Stitches are measured along the actual stretched edge, both on
    # the horizontal field and down the folded end of the cloth.
    arc = np.r_[.0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    centres = rng.uniform(.00481, .00691, round(arc[-1]/.004)).cumsum()
    t = np.array([.0, .107, .247, .511, .774, .908, 1.])
    turn = TAU*np.arange(9)/9.
    count = 0
    for d in centres:
        if d+.004 > arc[-1]:
            break
        half = rng.uniform(.00145, .00212)
        q = d+(2.*t-1.)*half
        normal = points(normals, arc, q)
        normal /= np.linalg.norm(normal, axis=1)[:, None]
        base = points(line, arc, q)
        tangent = np.gradient(base, axis=0)
        side = np.cross(tangent, normal)
        side /= np.linalg.norm(side, axis=1)[:, None]
        offset = (.000416*sin(np.pi*t)**.61-.000123)[:, None]
        slant = (t[:, None]-.5)*rng.uniform(-.000539, .000532)
        path = base+normal*offset+side*slant
        # Turn into the cloth at each end. A single piece continues
        # below the exposed surface on both sides of the stitch.
        fwd = np.gradient(path, axis=0)
        transverse = np.cross(side, fwd)
        transverse /= np.linalg.norm(transverse, axis=1)[:, None]
        r = rng.uniform(.000227, .000318)
        shape = (cos(turn)[:, None]*transverse[:, None]+
                 sin(turn)[:, None]*side[:, None])
        xyz = path[:, None]+shape*r
        tint = colour(flax, .768+.21*sin(3.*turn-13.*t[:, None])+rng.uniform(-.12, .16))
        g.grid(xyz, tint, .012, .831, around=True, caps=True, material=LINEN)
        count += 1
    return count


def hems(g, p, normals, flax):
    rng = np.random.default_rng(61697)
    count = 0
    for i in (4, -5):
        count += seam(g, p[i], normals[i], rng, flax)
        count += seam(g, p[:, i], normals[:, i], rng, flax)
    # A short pair of pulled ends on the lower corner, still caught in
    # the rolled edge. Both stay clear of the fingers and the worktop.
    for i, j in enumerate((-4, -7)):
        q = p[-1, j]-.00016*normals[-1, j]
        u = np.linspace(.0, 1., 27)[:, None]
        path = (q-.0137*u*UP+.00217*sin(4.7*u+i)*u*X+.0061*u*X+
                normals[-1, j]*(.00163*sin(u*6.53)+u*.00331))
        stem(g, path, (.000317-.000114*u[:, 0]), flax*.843, sides=9,
             key=741+i, hint=X, material=LINEN)
    return count
