"""H01. Broken chalk reset in short and uneven lengths under the wall plate."""
import numpy as np

from aperture_craft import colour, mix, noise, ramp, sin
from holding_build_parts import skin, station
from holding_build_plinth import outline


def earth(w, a, b, key):
    """An earth bed partly washed away, pressed out between the remaining stones."""
    u = station(a, b, [], .047)[None, :, None]
    z = np.array([-.235, -.076, .0, .033, .066, .096, .127, .157, .193,
                  .23, .267, .292, .318, .344, .357, .361])[None, None, :]
    side = np.array([.0, .061, .944, 1.])[:, None, None]
    run = noise(u*1.39, z*3.51, key+611)
    crust = noise(u*6.839, z*9.183, key+283)
    grit = noise(u*18.72, z*23.24, key+128)
    bare = ramp(run+.45*crust+.27*grit, -.391, .618)
    top = ramp(z, .292, .354)
    face = -.051+.014*bare+.0069*crust+.0057*grit+.061*top
    corner = ramp(np.minimum(u-w.a, w.b-u), .318, .053)
    face += .016*corner
    d = face*(1.-side)+side*(.296+.007*crust+.003*grit)
    wet = ramp(z+.066*crust+.071*run, .26, .017)
    chalk = ramp(-.71*run+.64*grit+.477*crust, -.091, .514)
    paste = mix([.199, .157, .104], [.282, .241, .185], .72*chalk)
    tint = mix(paste, [.098, .066, .041], .72*wet)
    rgb = colour(tint, 1.+.19*grit+.217*crust+.099*run)
    skin(w.h.group("Chalk core"), w.p(u, d, z), rgb, .017, .879-.092*wet,
         np.ones((u.size-1, z.size-1), bool), w.reverse)


def bearing(w, u, key):
    """Local bedding heights, shared by adjoining pieces and the end returns."""
    t = np.minimum(u-w.a, w.b-u)
    full = ramp(t, .038, .60)
    ground = np.full_like(u, -.081)
    broad = noise(1.348*u, .271*u, key+74)
    cross = noise(3.858*u, .119*u, key+257)
    lip = noise(7.871*u, .165*u, key+218)
    slope = .047*sin(2.571*u+key*.235)+.064*broad
    lower = np.clip(.107+full*(slope+.043*cross+.014*lip), .038, .164)
    mid = .239+full*(.39*slope-.028*lip-.066*cross)
    mid = np.clip(mid, lower+.062, .291)
    high = .369+full*(.017*broad+.024*lip+.009*sin(9.265*u+key))
    high = np.maximum(high, mid+.052)
    return np.stack((ground, lower, mid, high), axis=-1)


def returns(w, a, b, j):
    """A long stone covers the end of the neighbouring return, then trades places."""
    long = w.long ^ (j == 1) ^ w.h.barn
    inset = -.062 if long else .257
    if w.long:
        inset -= .053
    if a == w.a:
        a += inset
    if b == w.b:
        b -= inset
    return a, b


def breaks(rng, a, b, width, j):
    """Vary the length of each piece and incline the cross-breaks independently."""
    marks = [a]
    while marks[-1] < b:
        d = rng.uniform(.178, .387)
        big = rng.random()
        if big > .69:
            d *= rng.uniform(1.47, 1.91)
        elif big < .21:
            d *= rng.uniform(.53, .78)
        d *= [1.236, 1.03, .931][j]*width
        if marks[-1] == a:
            d = max(d, min(.336, .61*(b-a)))
        at = marks[-1]+d
        marks.append(at if b-at > .135 else b)
    u = np.asarray(marks)
    lengths = np.diff(u)
    reach = np.minimum(np.r_[.0, lengths], np.r_[lengths, .0])
    skew = rng.uniform(-.211, .211, len(u))*np.minimum(.358, reach)
    return np.stack((u-skew, u+skew), axis=1)


def beds(w, a, b, rng, key):
    """Bridge part of the second bed with the deeper pieces in the first one."""
    start, end = returns(w, a, b, 1)
    fill = []
    for j in (0, 1, 2):
        if j == 1:
            runs = fill+[(start, end)]
        else:
            runs = [returns(w, a, b, j)]
        for lo, hi in runs:
            if hi-lo < .072:
                continue
            cuts = breaks(rng, lo, hi, w.h.spec.stone_spacing, j)
            for left, right in zip(cuts, cuts[1:]):
                top = j+1
                if (j == 0 and left.min() > lo+.15 and right.max() < hi-.19 and
                        right.mean()-left.mean() > .233 and rng.random() < .251):
                    if left.mean() > start+.071:
                        fill.append((start, left.mean()))
                    start = right.mean()
                    top += 1
                u = np.array([left[0], right[0], right[1], left[1]])
                z = bearing(w, u, key)[np.arange(4), [j, j, top, top]]
                rock = np.column_stack((u, z))
                yield fracture(rock, rng)


def fracture(rock, rng):
    """A blunt corner knocked off across the grain, and shorter broken edges."""
    points = []
    for left, p, right in zip(np.roll(rock, 1, 0), rock, np.roll(rock, -1, 0)):
        if rng.random() < .322:
            points.append(p+(left-p)*rng.uniform(.101, .342))
            points.append(p+(right-p)*rng.uniform(.062, .319))
        else:
            points.append(p)
        axis = right-p
        length = np.linalg.norm(axis)
        if length > .215 and rng.random() < .648:
            across = axis[::-1]*[-1., 1.]/length
            points.append(p+rng.uniform(.417, .579)*axis+rng.uniform(-.008, .018)*across)
    return np.array(points)


def radial(shape):
    """Keep each cut corner visible from its core, even under a thin bearing."""
    centre = shape.mean(0)
    ray = shape-centre
    # A very thin fragment can acquire a reflex tooth when a fracture
    # crosses a taper. Pare only those teeth that would fold a radial fan.
    while len(ray) > 3:
        nxt = np.roll(ray, -1, axis=0)
        area = ray[:, 0]*nxt[:, 1]-ray[:, 1]*nxt[:, 0]
        k = np.argmin(area)
        if area[k] > 1.e-7:
            break
        if ray[k] @ ray[k] > nxt[k] @ nxt[k]:
            k = (k+1) % len(ray)
        ray = np.delete(ray, k, axis=0)
    return centre, ray


def rock(w, g, shape, key, rng, chip=False):
    """Hold small sharp arrises between irregular worn faces and chipped sides."""
    anchor, rel = radial(outline(shape, rng, chip))
    if not w.reverse:
        rel = rel[::-1]
    turned = not chip and (shape[:, 0].min() < w.a or shape[:, 0].max() > w.b)
    if chip:
        front, back = rng.uniform(-.066, -.059), .038
        stations = [front, front+.0011, front+.006, front+.018, back]
        profile = [.608, .848, .957, .984, .782]
    else:
        front, back = rng.uniform(-.087, -.061), rng.uniform(.307, .336)
        stations = [front, front, front+.00012, front+.00043, front+.005,
                    front+.011, front+.043, back-.033, back-.008, back-.0013, back]
        profile = [.351, .728, .918, .932, .971, .978, .988, .967, .922, .886, .748]
        if turned:
            # The side of a long corner stone is also on show.
            stations[7:7] = [.057, .082, .106, .133, .175, .224]
            profile[7:7] = [.980, .981, .976, .941, .929, .968]
    edge = rel+anchor
    wear = noise(17.71*edge[:, 0], 13.87*edge[:, 1], key+38)
    salt = noise(41.623*edge[:, 0], 37.26*edge[:, 1], key+217)
    radius = np.array(profile)[:, None]*(.977+.059*wear+.051*salt)
    if turned:
        return_wear = noise(edge[:, 1]*12., np.array(stations)[:, None]*17., key+86)
        radius[7:13] *= 1.+.095*return_wear[7:13]
    x, y = radius*rel[:, 0], radius*rel[:, 1]
    u = anchor[0]+x
    z = anchor[1]+y
    station = np.array(stations)[:, None]
    angle = rng.uniform(.0, 2.*np.pi)
    # Two intersecting fracture planes. A shallower fine-grained break
    # runs out onto a brighter shoulder where an old edge has fallen away.
    split = x*np.cos(angle)+y*sin(angle)
    bite = np.maximum(.0, split/max(.001, split.max())-rng.uniform(.234, .692))
    run = x*sin(angle)-y*np.cos(angle)
    shear = np.maximum(.0, run/max(.001, run.max())-.629)
    chipface = noise(u*27.719, z*47.291, key+228)
    grain = noise(u*13.592, z*20.713, key+205)
    cleft = (.013 if chip else rng.uniform(.031, .078))*bite
    scab = ramp(.59*wear+.633*salt, .128, .657)
    lost = ramp(radius, .717, .949)*scab
    cleft += (.0023 if chip else .0183)*lost
    cleft += (.012 if chip else .051)*shear+.0047*chipface+.0044*grain
    tilt = rng.uniform(-.047, .046)*x+rng.uniform(-.077, .082)*y
    face = ramp(station, front+.089, front+.021)-.591*ramp(station, back-.059, back-.017)
    # Let one long stone turn a corner without tearing its exposed face
    # back into the core at the change of wall direction.
    hold = .051 if turned else .031
    d = np.clip(station+tilt+face*cleft, -.093, .349)
    d[:4] = np.minimum(d[:4], -hold+.005*grain[:4])
    loam = noise(u*1.741, z*4.977, key+17)
    salt = noise(u*6.74, z*8.93, key+29)
    wet = ramp(z+.059*sin(u*6.05+key)+.064*loam+.041*salt, .302, .003)
    inclusion = rng.random()
    dye = ([.227, .152, .086] if inclusion < .068 else
           [.288, .255, .194] if inclusion < .208 else
           [.428, .412, .358] if inclusion > .766 else [.344, .309, .251])
    base = colour(dye, rng.uniform(.798, 1.137))
    dirt = .267*(1.-abs(face))+.562*wet+.298*ramp(.77*salt+.419*loam, .153, .71)
    tint = mix(base, [.109, .077, .052], np.minimum(.895, dirt))
    stain = ramp(grain+.35*wear-.56*chipface, .542, 1.11)*(1.-wet)
    tint = mix(tint, [.128, .103, .069], .527*stain)
    tint = mix(tint, [.492, .438, .372], .509*lost*(1.-wet))
    patina = 1.+.198*loam+.193*grain+.177*salt+.225*chipface+.289*bite+.177*shear
    g.grid(w.p(u, d, z), colour(tint, patina), .012+.013*wet, .862-.167*wet+.05*grain,
           around=True, caps=True)


def chinks(w, g, first, rocks, rng, key, a, b):
    """Probe actual spaces between stones. Let chips sit just inside the arrises."""
    from mathutils.bvhtree import BVHTree
    n, j, offset = first
    points = np.concatenate(g.points[n:])
    polygons = [row for chunk in g.faces[j:] for row in (chunk-offset).tolist()]
    face = BVHTree.FromPolygons(points.tolist(), polygons)
    origin = w.origin-.119*w.d

    def gap(u, z):
        p = origin+u*w.t
        p[2] += z
        # At least 61 mm of room before the next exposed stone.
        hit = face.ray_cast(p, w.d, .061)
        return hit[0] is None

    used = set()
    for shape in rocks:
        for u, z in shape:
            if not (.019 < z < .321 and a+.07 < u < b-.07):
                continue
            tag = round(u*11.), round(z*17.)
            if tag in used or rng.random() < .38 or not gap(u, z):
                continue
            height = rng.uniform(.01, .032)
            slope = rng.uniform(-.46, .41)
            # Try both directions. Prefer a longer fragment if there is
            # clearance. The narrow end can disappear behind the joint.
            left, right = [], []
            for step, distances in ((-1., left), (1., right)):
                for h in (.014, .029, .048, .069, .088):
                    if not gap(u+step*h, z+step*slope*h):
                        break
                    distances.append(h)
            if len(left)+len(right) < 3:
                continue
            used.add(tag)
            x0 = left[-1] if left else .0
            x1 = right[-1] if right else .0
            width = (x0+x1)*.557
            x = u+.5*(x1-x0)
            if not .022 < z+(x-u)*slope < .317:
                continue
            polygon = np.array([[-1., -.37], [.86, -.87], [1., .193],
                                [.32, .796], [-.86, .238]])
            polygon[:, 0] = x+width*polygon[:, 0]
            polygon[:, 1] = z+height*polygon[:, 1]+slope*(polygon[:, 0]-u)
            rock(w, g, polygon, key, rng, chip=True)


def bed(w, a, b, rng, key):
    earth(w, a, b, key)
    g = w.h.group("Course work")
    rocks = list(beds(w, a, b, rng, key))
    first = len(g.points), len(g.faces), g.first
    for shape in rocks:
        rock(w, g, shape, key, rng)
    chinks(w, g, first, rocks, rng, key, a, b)
