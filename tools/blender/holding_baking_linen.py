"""Short linen covering with sides draped clear of the handles and bench."""
import numpy as np
from mathutils.bvhtree import BVHTree
from aperture_craft import colour, cos, noise, ramp, sin
from holding_craft_maps import LINEN
from holding_baking_stitch import hems
import holding_yard_surface as surface

NATURAL = np.array([.536, .418, .276])
WIDTH = 103
FIELD = 177
FALL = 47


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
    u = np.linspace(.0, 1., WIDTH)
    # The nearer edge is pulled towards the left grip, drawing up two
    # unequal pinches. They open out as they cross the unsupported middle.
    x = .015+.172*u+.0023*sin(17.*u+2.)
    top = np.linspace(-1., 1., FIELD)[:, None]
    xx = x+.0093*sin(3.1*top+1.54*u)+.029*top*(1.-.406*u)
    first = u-.218-.112*top-.032*sin(3.51*top+.31)
    second = u-.673+.086*top-.038*sin(4.18*top)
    loose = u-.936+.093*top
    peak = np.exp(-np.square(first/(.093-.021*top)))*(.0121+.0068*top)
    peak += np.exp(-np.square(second/(.087+.034*top)))*(.0126-.0029*top)
    peak += np.exp(-np.square(loose/.041))*.0059*ramp(top, -.83, .327)
    ridge = np.exp(-np.square((first-.158)/.039))*.0038*ramp(top, .271, 1.)
    ridge += np.exp(-np.square((second+.134)/.054))*.0046*ramp(top, .131, -.856)
    folds = peak+ridge
    rims = []
    for sign, row in ((-1., 0), (1., -1)):
        points = [trough.ray_cast((a, .226*sign, .135), (0., -sign, 0.))[0]
                  for a in xx[row]]
        if any(p is None for p in points):
            raise ValueError("Linen extends beyond the hollow")
        rims.append(np.asarray([p.y for p in points]))
    yy = (rims[0]+rims[1])*.5+top*(rims[1]-rims[0])*.5
    zz = .1071+.0312*top**2+.00187*cos(46.*yy+u*8.)+.00232*sin(14.3*u-5.23*top)
    # Constraint height in the local frame. Four tenths of a millimetre is
    # the thickness budget for the fabric over the two contact bands.
    lower = np.zeros_like(xx)
    for j, i in np.ndindex(xx.shape):
        p = (xx[j, i], yy[j, i], .206)
        cast = trough if abs(top[j, 0]) > .61 else dough
        q = cast.ray_cast(p, (0., 0., -1.))[0]
        if q is not None:
            lower[j, i] = q.z+(.000291 if cast is trough else .00143)
    # Follow the upper arris until past the outer edge. A cloth draped
    # over the crest cannot also hug the steep underside of the lip.
    border = .00152*ramp(np.minimum(u, 1.-u), .052, .017)
    for s in (slice(0, 29), slice(-29, None)):
        band = lower[s]
        high = band.max(axis=0)
        band[:] = np.maximum(band, high-.014*ramp(abs(top[s]), .849, .691))
    lower += border+.00014*ramp(x, .154, .19)
    zz = np.maximum(zz, lower)+folds
    # Relax kinks at the irregular rim while retaining the unsupported sag.
    for _ in range(20):
        zz[1:-1] = np.maximum(lower[1:-1], .5*zz[1:-1]+.25*(zz[:-2]+zz[2:]))
    xyz = np.stack((xx, yy, zz), axis=2)
    tails = []
    for sign, row in ((-1., 0), (1., -1)):
        t = np.r_[.009, .017, .028, .041, .056, np.linspace(.074, .94, 37),
                  .952, .966, .977, .988, 1.][:, None]
        p = xyz[row]
        # Turn over the rim in a tight arc before gravity draws the ends down.
        base = .089 if sign > 0. else .076
        # A crease that drops over the lip retains its local height
        # through the turn. The weight below pulls the rest towards the wood.
        drag = u+.048*t*sign
        pleats = np.interp(drag, u, folds[row])
        turn = 1.-np.exp(-t*32.)
        px = p[:, 0]+t*(.0127*sign+.0091*sin(6.*u)-.0037*cos(14.6*u))
        py = p[:, 1]+sign*(.00837*turn+.64*pleats*turn+
                            t*(.0093+.0061*sin(23.1*u-2.738*t)+.54*pleats))
        pz = p[:, 2]-t*(base+.846*folds[row]+.014*sin(5.31*u+sign)+.018*u)
        pz += .00174*turn+t*.00123*sin(37.*u+sign)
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
    crease = np.exp(-((dx-.009)/.00184)**2)+np.exp(-((dy-.008)/.00172)**2)
    normal = np.cross(np.gradient(p, axis=1), np.gradient(p, axis=0))
    normal /= np.linalg.norm(normal, axis=2)[:, :, None]
    # A narrow double turn, with a slightly raised crease at the sewing line.
    p += (.00054*hem+.00071*crease)[:, :, None]*normal
    thickness = .000369+.000614*hem+.000126*crease
    shifted = p-normal*thickness[:, :, None]
    mottled = noise(u*46., v*36., 694)
    dry = noise(u*26.3, v*17.1, 991)
    soil = ramp(.81*dry+.37*mottled, .212, .638)*ramp(p[..., 2], .102, .018)
    sill = ramp(abs(p[..., 1]), .106, .166)
    tint = .917+.102*mottled+.064*dry-.162*hem+.091*crease-.261*soil-.041*sill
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
    first = g.first
    count = hems(g, p, normal, np.array([.334, .216, .107]))
    obj = g.object()
    obj["holding_hem_stitches"] = count
    obj["holding_hem_start"] = first
    return obj
