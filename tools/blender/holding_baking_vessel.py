"""A hollowed wooden trough. The long axis follows the original roundwood."""
import numpy as np

from holding_baking_wear import carved
from aperture_craft import TAU, cos, noise, ramp, sin
import holding_yard_surface as surface

ALDER = np.array([.369, .216, .105])


NAME = "H01 bread work | Hollowed trough and end grips"


def split(vertices, triangles):
    """Add material seams after native export while retaining the smooth lip."""
    import bpy
    import holding_charts
    obj = bpy.context.scene.objects[NAME]
    local = np.empty((len(obj.data.vertices), 3), np.float32)
    obj.data.vertices.foreach_get('co', local.ravel())
    pose = np.array(obj.matrix_world, np.float32)
    if not np.array_equal(vertices[:, :3], local @ pose[:3, :3].T+pose[:3, 3]):
        raise ValueError("Unexpected trough coordinate order")
    # Use the dominant plane of each facet. The length of the original log
    # remains the direction of the grain on every long cut. Both end faces
    # look into growth rings centred just above the lip of the split block.
    f = triangles.reshape(-1, 3)
    a, b, c = local[f].astype(float).transpose(1, 0, 2)
    normal = np.cross(b-a, c-a)
    axis = np.argmax(abs(normal), axis=1)
    seam, remap = np.unique((f*3+axis[:, None]).ravel(), return_inverse=True)
    source, plane = divmod(seam, 3)
    x, y, z = local[source].T
    chart = np.empty((len(source), 3), np.float32)
    # Runout and a small sweep left in the blank carry the longitudinal
    # grain through a crooked piece of wood without rotating it at the lip.
    sweep = .019*x+.0037*sin(12.4*x-1.43)+.00121*cos(28.5*x)
    across = np.where(plane == 1, np.sign(y)*(z+.009), y)
    chart[:, 0] = across+.013+np.where(plane == 0, .0, sweep)
    chart[:, 1] = np.where(plane == 0, z-.178, x)
    chart[:, 2] = np.where(plane == 0, surface.END, surface.CARVED)
    holding_charts.CORNERS[NAME] = chart
    return vertices[source], remap.astype(np.int32)


def close_floor(g, xyz):
    """Keep both flat fans welded. Their full planar charts come from split."""
    n = xyz.shape[1]
    for end in (0, -1):
        i = np.arange(n)+(xyz.size//3-n if end else 0)
        cap = g.charts[0][i].mean(0)
        cap[1] += .126 if end else -.126
        g.charts.append(cap[None])
        g.points.append(g.points[0][i].mean(0, keepdims=True))
        g.colours.append(g.colours[0][i].mean(0, keepdims=True))
        j = np.roll(i, -1)
        g.faces.append(np.stack((i if end else j, j if end else i,
                                 np.full(n, g.first)), axis=1))
        g.first += 1


def trough(g):
    # Half-length, half-width, height and integral extension at the ends.
    # Work up the outside, turn over both lips and cut down into the hollow.
    rings = np.array([
        [.182, .088, .0, .0], [.202, .099, .0, .0],
        [.214, .108, .0011, .0], [.221, .113, .0028, .0],
        [.229, .118, .005, .0], [.238, .123, .0088, .0],
        [.25, .13, .0148, .0], [.259, .136, .0228, .0],
        [.267, .141, .032, .0], [.274, .146, .043, .0],
        [.281, .151, .056, .0], [.286, .155, .069, .0],
        [.29, .158, .083, .0], [.293, .160, .096, .0],
        [.295, .161, .108, .0], [.296, .162, .113, .0],
        [.297, .1623, .116, .002], [.297, .1626, .1174, .005],
        [.297, .1629, .1178, .009], [.297, .1632, .118, .017],
        [.297, .1635, .118, .028], [.297, .1638, .118, .043],
        [.297, .1641, .118, .057], [.297, .1644, .1184, .064],
        [.297, .1646, .119, .068], [.297, .1648, .1204, .071],
        [.297, .165, .123, .073], [.297, .1652, .126, .074],
        [.297, .1655, .136, .074], [.297, .1656, .1394, .073],
        [.297, .1654, .1415, .071], [.296, .1647, .1432, .068],
        [.294, .1634, .144, .065], [.292, .1612, .1445, .058],
        [.289, .1588, .1447, .047], [.286, .1564, .1448, .033],
        [.281, .1541, .1446, .022], [.275, .1514, .1445, .012],
        [.269, .149, .1442, .004], [.26, .146, .1434, .0],
        [.257, .1443, .142, .0], [.255, .1432, .14, .0],
        [.254, .1424, .1373, .0], [.253, .142, .1342, .0],
        [.252, .1412, .124, .0], [.25, .1401, .110, .0],
        [.247, .138, .096, .0], [.243, .1354, .082, .0],
        [.238, .132, .068, .0], [.233, .128, .056, .0],
        [.227, .123, .045, .0], [.22, .118, .037, .0],
        [.213, .1128, .0311, .0], [.205, .1078, .027, .0],
        [.198, .1032, .024, .0], [.191, .1, .0224, .0],
        [.185, .097, .022, .0], [.181, .095, .022, .0]])
    # Carry shallow cuts along long, exposed faces and across the flat
    # floor. Keep the profile around the hand purchase unchanged.
    insert = [i for i in range(len(rings)-1) if .029 < rings[i, 2] < .114]
    extra = np.array([i+.5 for i in insert]+[16.5, 21.5, 27.5, 34.5, 35.5, 36.5])
    stations = np.sort(np.r_[np.arange(len(rings)), extra])
    rings = np.stack([np.interp(stations, np.arange(len(rings)), x) for x in rings.T], axis=1)
    inner = np.searchsorted(stations, 40.)
    floor = np.linspace(.932, .069, 9)[:, None]*rings[-1]
    floor[:, 2] = .022
    a, b, h, lip = np.vstack([rings, floor]).T[:, :, None]
    angle = TAU*np.arange(352)/352
    u, v = cos(angle), sin(angle)
    # Rounded ends, straighter sides, intentionally short of a perfect oval.
    d = (abs(u)**3.27+abs(v)**3.27)**(-1./3.27)
    x, y = a*d*u, b*d*v
    grip = np.exp(-(y/.107)**8)
    x += np.sign(u)*lip*grip
    x += .0011*sin(v*7.+.18)+.00136*noise(x*21., y*14., 74)
    y += .0022*sin(u*3.+.86)+.00098*noise(y*11., x*18., 85)
    inside = (np.arange(len(a)) >= inner)[:, None]
    # A few shallow, overlapping adze scoops along the hollow. The side
    # walls have more hewing marks. The floor and the base retain true flats.
    side = ramp(abs(v), .39, .75)
    cuts = .0
    for k, cy in enumerate((-.096, -.051, -.016, .035, .089, .128)):
        cuts += np.exp(-((x-cy+.1*h)/.018)**2-((h-.086-.024*sin(4.*k))/.029)**2)
    gouge = noise(x*44.+y*7., h*91., 63)
    dip = np.exp(-((x+.154)/.014)**2)*ramp(y, .118, .145)
    height = ramp(h, .023, .067)
    rim = ramp(h, .12, .142)
    flat = ramp(h, .022, .058)*ramp(h, .135, .094)
    y += side*flat*np.sign(y)*(.0011*gouge+np.where(inside, .00094*cuts, -.00042*cuts))
    z = h+height*(.0013*cos(19.*x+13.*y)+.00097*sin(14.*y-4.*x))
    z += rim*(.0007*gouge-.00278*dip)
    wear = np.exp(-((abs(x)-.336)/.061)**2-(y/.088)**6)
    tint = .837+.15*gouge+.055*sin(82.*x+23.*y)-.168*wear
    tint *= 1.-.22*ramp(h, .079, .0)-.19*inside+.083*rim-.28*dip
    tint += .19*inside*side*np.exp(-((h-.059-.026*cos(48.*x))/.022)**2)
    xyz, rgb, gloss, rough = carved(x, y, z, h, inside, side, wear, tint, gouge, rim, ALDER)
    g.grid(xyz, rgb, gloss, rough, around=True, material=surface.CARVED)
    close_floor(g, xyz)
    return g.object()
