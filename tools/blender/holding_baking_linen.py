"""Short linen covering with sides draped clear of the handles and bench."""
import numpy as np
from mathutils.bvhtree import BVHTree
from aperture_craft import colour, cos, noise, ramp, sin
from holding_craft_maps import LINEN
import holding_yard_surface as surface

NATURAL = np.array([.533, .442, .311])


def supports(obj):
    mesh = obj.data
    mesh.calc_loop_triangles()
    p = np.empty((len(mesh.vertices), 3), np.float32)
    f = np.empty((len(mesh.loop_triangles), 3), np.int32)
    mesh.vertices.foreach_get('co', p.ravel())
    mesh.loop_triangles.foreach_get('vertices', f.ravel())
    return BVHTree.FromPolygons(p.tolist(), f.tolist(), all_triangles=True)


def drape(trough, dough):
    """Measure the real rim, account for the dough and clear the eased edge."""
    u = np.linspace(.0, 1., 83)
    x = .009+.202*u+.0023*sin(17.*u+2.)
    folds = .0061*sin(14.*u+.61)+.0031*cos(31.*u)+.0017*sin(54.*u+1.)
    top = np.linspace(-1., 1., 177)[:, None]
    xx = x+.0113*sin(3.1*top+1.54*u)+.016*top*(1.-u)
    rims = []
    for sign, row in ((-1., 0), (1., -1)):
        points = [trough.ray_cast((a, .226*sign, .135), (0., -sign, 0.))[0]
                  for a in xx[row]]
        if any(p is None for p in points):
            raise ValueError("Linen extends beyond the hollow")
        rims.append(np.asarray([p.y for p in points]))
    yy = (rims[0]+rims[1])*.5+top*(rims[1]-rims[0])*.5
    zz = .1117+.0279*top**2+.45*folds+.0019*cos(46.*yy+u*8.)
    # Constraint height in the local frame. Four tenths of a millimetre is
    # the thickness budget for the fabric over the two contact bands.
    lower = np.zeros_like(xx)
    for j, i in np.ndindex(xx.shape):
        p = (xx[j, i], yy[j, i], .206)
        cast = trough if abs(top[j, 0]) > .61 else dough
        q = cast.ray_cast(p, (0., 0., -1.))[0]
        if q is not None:
            lower[j, i] = q.z+.00029
    # Follow the upper arris until past the outer edge. A cloth draped
    # over the crest cannot also hug the steep underside of the lip.
    border = .00152*ramp(np.minimum(u, 1.-u), .052, .017)
    for s in (slice(0, 29), slice(-29, None)):
        band = lower[s]
        high = band.max(axis=0)
        band[:] = np.maximum(band, high-.014*ramp(abs(top[s]), .849, .691))
    lower += border+.00014*ramp(x, .154, .19)
    zz = np.maximum(zz, lower)
    # Relax kinks at the irregular rim while retaining the unsupported sag.
    for _ in range(14):
        zz[1:-1] = np.maximum(lower[1:-1], .5*zz[1:-1]+.25*(zz[:-2]+zz[2:]))
    xyz = np.stack((xx, yy, zz), axis=2)
    tails = []
    for sign, row in ((-1., 0), (1., -1)):
        t = np.r_[.009, .017, .028, .041, .056, np.linspace(.074, .94, 37),
                  .952, .966, .977, .988, 1.][:, None]
        p = xyz[row]
        # Turn over the rim in a tight arc before gravity draws the ends down.
        base = .105 if sign > 0. else .093
        px = p[:, 0]+t*(.0045*sign+.005*sin(6.*u))
        py = p[:, 1]+sign*(.0086*(1.-np.exp(-t*36.))+
                            t*(.017+.61*folds+.003*sin(32.*u-4.*t)))
        pz = p[:, 2]-t*(base+.52*folds+.013*sin(5.*u+sign))
        pz += .0014*(1.-np.exp(-t*36.))
        pz += t*.00139*sin(37.*u+sign)
        tails.append(np.stack((px, py, pz), axis=2))
    return np.concatenate((tails[0][::-1], xyz, tails[1]))


def linen(g, wood, batch):
    p = drape(supports(wood), supports(batch))
    # Distances around the fall keep the weave on the bend and on the hems.
    uv = surface.chart(p, False).reshape((*p.shape[:2], 2))
    u, v = uv.transpose(2, 0, 1)
    dx = np.minimum(u-u.min(), u.max()-u)
    dy = np.minimum(v-v.min(), v.max()-v)
    edge = np.minimum(dx, dy)
    hem = ramp(edge, .011, .0064)
    crease = np.exp(-((dx-.009)/.00158)**2)+np.exp(-((dy-.008)/.00147)**2)
    normal = np.cross(np.gradient(p, axis=1), np.gradient(p, axis=0))
    normal /= np.linalg.norm(normal, axis=2)[:, :, None]
    # A narrow double turn, with a slightly raised crease at the sewing line.
    p += (.00023*hem+.00049*crease)[:, :, None]*normal
    thickness = .000369+.000362*hem+.000124*crease
    shifted = p-normal*thickness[:, :, None]
    mottled = noise(u*46., v*36., 694)
    tint = .932+.095*mottled-.118*hem-.047*crease-.084*ramp(p[:, :, 2], .062, .021)
    g.grid(p, colour(NATURAL, tint), .01, .841+.033*mottled, uv=uv,
           material=LINEN)
    # A true underside bears against both crests. The turned hem is thicker
    # than the middle, with a rounded selvedge visible beside the handle.
    g.grid(shifted[::-1], colour(NATURAL, tint[::-1]*.961), .009,
           .861, uv=uv[::-1], material=LINEN)
    for j in (0, -1):
        inside = 1 if j == 0 else -2
        for side in (0, 1):
            rim, under = (a if side == 0 else a.transpose(1, 0, 2)
                          for a in (p, shifted))
            top = rim[j]
            bottom = under[j]
            direction = top-rim[inside]
            direction /= np.linalg.norm(direction, axis=1)[:, None]
            width = np.linalg.norm(top-bottom, axis=1)[:, None]
            middle = .5*(top+bottom)+.147*width*direction
            middle[[0, -1]] = .5*(top+bottom)[[0, -1]]
            turn = np.stack((top, middle, bottom))
            g.grid(turn if bool(j) != bool(side) else turn[::-1],
                   NATURAL*.832, .009, .853, material=LINEN)
    return g.object()
