"""Adaptively refine the measured slopes beyond the Village.

Stationary physical geometry shared by all views and both ray directions.
Preserve the inner village grid and its surveyed seam, with no skirts.
"""
import numpy as np

from holding_ground import _noise, _smooth, _tint


def _widths(hills, error):
    """Subdivide where a straight chord misses the measured hillside.

    Project the miss relative to the nearest walking position. Give the
    nearby skyline a minimum sampling rate even where relief is shallow.
    Retain the finer strip spacing where ridges are modelled explicitly.
    """
    x = .5*(hills.x[:-1]+hills.x[1:])
    y = .5*(hills.y[:-1]+hills.y[1:])
    xx, yy = np.meshgrid(x, y)
    distance = np.hypot(np.maximum(abs(xx)-200., 0.), np.maximum(abs(yy+81.)-246., 0.))
    miss = error/(65.+distance)
    ring = np.hypot(xx, yy+81.)
    splits = np.where((ring < 1200.) | (miss > 1./4200.), 2, 1)
    splits[(ring < 710.) | (miss > 1./1800.)] = 4
    splits[(distance < 185.) | ((distance < 830.) & (miss > 1./650.))] = 8
    # Leave the outermost cells whole. Never introduce a new vertex on
    # the village seam. The common edge uses the coarser side's spacing.
    outside = np.minimum.reduce([hills.index[1:, 1:], hills.index[1:, :-1],
                                 hills.index[:-1, 1:], hills.index[:-1, :-1]]) >= 0
    splits[~outside] = 1
    splits[[0, -1], :] = 1
    splits[:, [0, -1]] = 1
    narrow = np.where(splits > 2, splits//2, splits)
    along = np.where(np.diff(hills.x) > 13., splits, narrow)
    across = np.where(np.diff(hills.y)[:, None] > 13., splits, narrow)

    east = (xx > 344.) & (xx < 1020.) & (yy > -671.) & (yy < 843.)
    north = (xx > -263.) & (xx <= 344.) & (yy > 286.) & (yy < 849.)
    crops = east | (north & ((xx > 173.) | (yy < 647.)))
    along[crops] = np.maximum(along[crops], 4)
    across = np.maximum(across, np.where(crops, np.where(np.diff(hills.y)[:, None] > 13., 8, 4), 1))
    return along, across


def _tile(j, i, nx, ny, width, depth, stride):
    """Create common integer keys on either side of every cell edge.

    At a coarser neighbour, collapse excess nodes on the shared side
    towards the nearest retained sample. The first inner strip becomes
    a fan. All remaining positive-area cells retain their diagonals.
    """
    iu, iv = np.meshgrid(np.arange(nx+1), np.arange(ny+1))
    jump = np.array([0, 1, nx+2, 0, nx+2, nx+1])
    start = (iv[:-1, :-1]*(nx+1)+iu[:-1, :-1]).ravel()
    faces = (start[:, None]+jump).reshape(-1, 3)
    u = iu.ravel()[None, :]*(8//nx)
    v = iv.ravel()[None, :]*(8//ny)
    a = np.where(v == 0, width[j-1, i, None], width[j+1, i, None])
    b = np.where(u == 0, depth[j, i-1, None], depth[j, i+1, None])
    # Adjacent cells use the lesser of their two subdivisions.
    dx = 8//np.minimum(nx, np.where((v == 0) | (v == 8), a, nx))
    dy = 8//np.minimum(ny, np.where((u == 0) | (u == 8), b, ny))
    x = 8*i[:, None]+np.rint(u/dx).astype(np.int32)*dx
    y = 8*j[:, None]+np.rint(v/dy).astype(np.int32)*dy
    code = (stride*y+x)[:, faces]
    good = ((code[:, :, 0] != code[:, :, 1]) & (code[:, :, 0] != code[:, :, 2])
            & (code[:, :, 1] != code[:, :, 2]))
    return code[good], good.sum(axis=1)


def _subdivide(h, ground, error):
    width, depth = _widths(h, error)
    stride = 8*len(h.x)
    keep = width != 1
    outer = (np.minimum.reduce([h.index[1:, 1:], h.index[1:, :-1],
                                h.index[:-1, 1:], h.index[:-1, :-1]]) >= 0)
    old = h.triangles[len(ground.triangles):]
    # The central atlas is convex. Each outside quad has four valid
    # indices. Marking whole outside cells here also protects the seam.
    if np.any(keep & ~outer) or 2*outer.sum() != len(old):
        raise ValueError('refinement does not match outer grid')
    offset = np.full(width.shape, -1, np.int32)
    count = np.zeros(width.shape, np.int32)
    keys, total = [], 0
    for nx, ny in sorted(set(zip(width[keep], depth[keep]))):
        j, i = np.nonzero((width == nx) & (depth == ny))
        code, sizes = _tile(j, i, nx, ny, width, depth, stride)
        offset[j, i] = total+sizes.cumsum()-sizes
        count[j, i] = sizes
        keys.append(code)
        total += len(code)
    codes = np.concatenate(keys)
    packed, inverse = np.unique(codes.ravel(), return_inverse=True)
    a, b = packed % stride, packed//stride
    i, j = a//8, b//8
    u, v = (a%8)/8., (b%8)/8.
    insert = (u != 0.) | (v != 0.)
    ids = h.index[j, i].copy()
    ids[insert] = len(h.xyz)+np.arange(insert.sum())
    faces = ids[inverse.ravel()].reshape(-1, 3)
    retained = old.reshape(-1, 2, 3)[~keep[outer]].reshape(-1, 3)
    h.triangles = np.concatenate((ground.triangles, retained, faces))
    return ids, insert, (j, i, u, v), (offset, count, faces)


def _inherit(h, j, i, u, v):
    """Every fine node starts on the current coarse triangle plane."""
    vertices = h.index[j, i]
    ne = h.index[j+1, i+1]
    mid = np.where(u >= v, h.index[j, i+1], h.index[j+1, i])
    take = (u != 0.) | (v != 0.)
    if np.any(vertices < 0) or np.any(mid[take] < 0) or np.any(ne[take] < 0):
        raise ValueError('attempt to refine the village')
    # A coarse sample on the west or south edge can face into the
    # village. Only its own weight is nonzero in that case.
    mid[~take] = ne[~take] = vertices[~take]

    def project(data):
        return (data[vertices]*(1.-np.maximum(u, v))[:, None]+
                data[mid]*abs(u-v)[:, None]+data[ne]*np.minimum(u, v)[:, None])
    return project(h.xyz), project(h.surface), project(h.sward[:, None]).ravel()


def heights(h, x, y, i, j, base):
    """Intersect the same refined faces used in the export at arbitrary XY."""
    offset, count, faces = h.refined
    answer = np.asarray(base).copy().ravel()
    x, y, i, j = (np.asarray(q).ravel() for q in np.broadcast_arrays(x, y, i, j))
    active = np.flatnonzero(count[j, i])
    if not len(active):
        return base
    start = offset[j, i]
    stop = count[j, i]
    def cross(a, b):
        return a[:, 0]*b[:, 1]-a[:, 1]*b[:, 0]
    # Batch the candidate intersections to avoid large temporary arrays
    # when checking the centre of every triangle in a single call.
    for k in range(0, len(active), 4096):
        r = active[k:k+4096]
        trial = np.arange(stop[r].max())
        point, tri = np.nonzero(trial[None, :] < stop[r, None])
        which = r[point]
        a, b, c = h.xyz[faces[start[which]+tri]].astype(float).transpose(1, 0, 2)
        d = np.column_stack((x[which], y[which]))-a[:, :2]
        u, v = b-a, c-a
        det = cross(u, v)
        p, q = cross(d, v)/det, cross(u, d)/det
        hit = (p >= -1.e-8) & (q >= -1.e-8) & (p+q <= 1.+1.e-8)
        if len(np.unique(which[hit])) != len(r):
            raise ValueError('open triangle in distant cultivation')
        answer[which[hit]] = (a[:, 2]+p*u[:, 2]+q*v[:, 2])[hit]
    return answer.reshape(np.shape(base))[()]

def _slope(h, j, i, u, v):
    # Measure on the unaltered long slopes. The hollows between the
    # added banks must not determine whether a whole run can be worked.
    gy, gx = np.gradient(h.z.astype(float), h.y.astype(float), h.x.astype(float))
    bank = np.hypot(gy, gx)
    return ((1.-u)*((1.-v)*bank[j, i]+v*bank[j+1, i])+
            u*((1.-v)*bank[j, i+1]+v*bank[j+1, i+1]))


def _extent(x, y, z, slope):
    # Rough tongues on the gentler side of the steep scarp. These are
    # limits drawn for the trial. Neither banks nor ownership are dated.
    foot = np.interp(y,
        [-670., -542., -407., -282., -164., -36., 87., 232., 381., 507., 637., 820.],
        [678., 612., 557., 498., 432., 374., 404., 448., 414., 385., 363., 327.])
    end_drift = 11.5*_noise(x, y, 79., 36)+6.7*_noise(x*.55, y, 27., 37)
    crest = x-foot+end_drift+2.87*_noise(x, y, 11., 63)
    head = 962.-x+.014*y-21.*np.cos(y/149.)
    east = np.minimum(crest, head)
    near = _smooth(344., 389., x)*_smooth(1012., 908., x)
    near *= _smooth(-648., -529., y)*_smooth(811., 693., y)
    # Continue the broad, gently bending meadow runs north of the
    # curia. Leave the broken fall towards the beck in close grass.
    west = x+192.+.22*(y-280.)-8.5*np.cos(y/61.)
    lip = 155.-x-.41*(y-281.)+21.*np.sin(y/105.)
    end = 565.-y-.17*x+6.7*np.sin(x/61.)
    north = np.minimum(np.minimum(west, lip), end)
    beyond = _smooth(-252., -204., x)*_smooth(228., 137., x)
    beyond *= _smooth(286., 325., y)*_smooth(622., 534., y)
    arable = np.where(x > 250., east, north)
    influence = near+beyond
    use = _smooth(.178, .092, slope)*_smooth(-17., -1., z)
    bank = np.exp(-np.square((arable-3.)/6.1))*use
    return influence, _smooth(-1., 19., arable)*use, bank


def _runs(x, y):
    """Cross-ridge phase and the grass left for turning at the heads."""
    # Different shallow bends give the high ground and the southern
    # shoulder distinct alignments, separated by a grassy headland.
    turn = y+102.+.196*(x-531.)-8.*np.sin((x-193.)/92.)
    turn += 4.3*_noise(x, y, 48., 109)
    high = turn >= 0.
    along = x+np.where(high, .121*y, .276*y)
    across = np.where(high, y-.121*x+4.1*np.sin(x/94.),
                      .962*y-.276*x-6.3*np.cos((x+12.)/152.))
    cross = across+1.46*np.sin(across/33.)+.84*np.cos((along+32.)/52.)
    cross += .89*_noise(along*.61, across, 43., 87)
    cross += 4.2*np.sin(along/81.+.008*across)+.061*across*np.cos(along/281.)
    high_phase = cross/np.where(high, 10.92, 9.85)
    meadow = y-.102*x+.87*np.sin(x/27.)+1.62*np.sin(y/32.)
    phase = np.where(x < 250., meadow/11.6, high_phase)
    # Leave variable widths of slightly raised grass at the ends.
    margin = abs(turn)+1.84*_noise(x, y, 24., 25)
    run = _smooth(3., 13., margin)
    bank = np.exp(-np.square((margin-4.)/4.3))
    group = np.where(x < 250., 1., np.where(high, 4., -7.))
    return phase, group, run, bank


def _finish(xyz, surface, mat, slope):
    """Autumn stubble, picked-over fallow and tilth under the same sun."""
    x, y, z = xyz.T
    extent, ground, limit = _extent(x, y, z, slope)
    phase, group, working, head = _runs(x, y)
    # A broad crown and narrow trough, with a slight ridge of displaced
    # earth at turning places. The high points rise by a few centimetres.
    land = np.floor(phase+.5)
    wave = np.cos(2.*np.pi*phase)
    crown = .81*wave-.19*(2.*wave*wave-1.)
    broad = _noise(x, y, 112., 79)
    fleck = _noise(x, y, 15., 186)
    split = _noise(x*.61, y, 28., 31)
    sweep = _noise(x*.37, y-.119*x, 11., 117)
    speck = _noise(x, y, 8.5, 94)
    density = .83+.07*np.sin(land*2.972)+.21*split
    # The assignment changes by groups of several strips and by degree
    # within a run. No particular holding is assigned any of these lands.
    stack = (land+1.94*np.sin(.099*land)+1.4*np.sin(.213*land+group))/6.8
    bundle = np.floor(stack)
    lot = .68*np.sin(bundle*4.213+group)+.38*np.sin(bundle*2.195+group*.608)
    drift = .62*np.sin(land*1.77+group)+.38*np.cos(land*3.61)
    cut = _smooth(-.53, .236, lot+.106*drift+.169*broad+.073*sweep)
    fresh = _smooth(.54, .93, lot+.112*drift-.102*split)
    dry = np.clip(.51+.233*broad+.21*split+.133*fleck+.113*drift+.119*sweep, .04, .97)
    short = _tint((.065, .108, .031), (.179, .154, .053), dry)
    straw = _tint((.156, .104, .037), (.314, .234, .092), dry)
    broken = _tint((.085, .056, .031), (.195, .133, .072), dry)
    crop = _tint(_tint(short, straw, cut), broken, fresh)
    crop *= (1.+.069*crown+.071*fleck+.056*drift+.097*speck+.052*sweep)[:, None]
    # Keep fragments of longer grass in the hollows nearest the scarp.
    grass = _tint((.043, .091, .023), (.151, .153, .048),
                  np.clip(.49+.29*split+.33*broad+.14*fleck+.083*speck, .0, 1.))
    furrow = _smooth(-.52, -.951, crown)*_smooth(.89, .12, fresh)
    crop = _tint(crop, grass, furrow*(.143+.122*split))
    # Ends of effective cultivation retreat slightly and unevenly
    # where the cut gives way to rougher ground or leafier regrowth.
    shortfall = _smooth(.91, .42, ground)*_smooth(.03, .99, .57+.39*sweep+.23*fleck)
    use = ground*working*(1.-.61*shortfall)
    bank = limit+ground*head
    weight = extent*(.49+.51*_smooth(.16, .045, slope))
    shade = _tint(grass, crop, use)
    shade *= (1.-.139*bank+.063*fleck+.069*speck)[:, None]
    changed = np.column_stack((shade, .008+.003*use, .847-.063*use))
    surface = _tint(surface, changed, weight)
    turf = .962-use*(.144+.206*cut+.55*fresh)
    mat = mat+weight*(turf-mat)
    relief = .107*use*density*crown+.074*bank+.009*use*fleck
    z += extent*relief
    return xyz, surface, mat


def _pasture(h, first, survey):
    """Carry the same slope-dependent pasture over the atlas edge."""
    from holding_fields import _grazing

    vertices = h.xyz[first:]
    surface = h.surface[first:]
    turf = h.sward[first:]
    radius = np.max(abs(vertices[:, :2]), axis=1)
    # Respect the worked strips, including their variation in soil cover.
    amount = _smooth(.0091, .008, surface[:, 3])*_smooth(1880., 760., radius)
    ids = np.flatnonzero(amount > 0.)
    for start in range(0, len(ids), 65536):
        take = ids[start:start+65536]
        x, y, z = vertices[take].astype(float).T
        a, b = survey.sample(x-5., y), survey.sample(x+5., y)
        c, d = survey.sample(x, y-5.), survey.sample(x, y+5.)
        slope = .1*np.hypot(a-b, c-d)
        pocket = np.clip(.9*(a+b+c+d)-3.6*z, -1., 1.)
        grass, mat = _grazing(x, y, z, slope, pocket)
        # Gradually lose the short runs as the mesh spacing increases.
        weight = amount[take]*(.61+.39*_smooth(970., 560., radius[take]))
        surface[take, :3] = _tint(surface[take, :3], grass, weight)
        turf[take] += weight*(mat-turf[take])


def refine(h, ground, survey):
    """Place the measured surface under the field relief and existing plants."""
    error, corners = survey.errors(h, len(ground.xyz))
    ids, insert, q, mesh = _subdivide(h, ground, error)
    xyz, surface, mat = _inherit(h, *q)
    slope = _slope(h, *q)
    base = xyz[:, 2].copy()
    xyz, surface, mat = _finish(xyz, surface, mat, slope)
    raised = xyz[:, 2]-base

    # Keep the broad planning surface for land use and repeatable planting.
    # Use the finished heights for all geometry and ground intersections.
    h.planning = h.z
    outer = h.index >= len(ground.xyz)
    h.xyz[h.index[outer], 2] = corners[outer]
    take = ~insert & (ids >= len(ground.xyz))
    h.xyz[ids[take], 2] += raised[take].astype('f')
    h.surface[ids[take]] = surface[take]
    h.sward[ids[take]] = mat[take]
    added = xyz[insert].astype('f')
    added[:, 2] = survey.sample(*added[:, :2].T)+raised[insert]
    h.xyz = np.vstack((h.xyz, added))
    h.surface = np.vstack((h.surface, surface[insert].astype('f')))
    h.sward = np.r_[h.sward, mat[insert].astype('f')]
    _pasture(h, len(ground.xyz), survey)
    h.z = h.planning.copy()
    h.z[outer] = h.xyz[h.index[outer], 2]
    return mesh
