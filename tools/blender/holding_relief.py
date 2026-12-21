"""Broken chalk, clay and straw on packed yard crossings and wheel beds.

The material and size distributions are interpretations. Each transform is a
physical placement in metres, shared by camera, shadow and bounce rays.
"""
import bpy
from mathutils.kdtree import KDTree
import numpy as np

import holding_cart_path as cart
from holding_ground import _bell, _noise, axle, yard_track
from holding_yard_surface import EARTH, STONE, STRAW, YardGroup

LANE = "Lane | chips in the tread and broken straw"
COUNT = 535


def _free(ground, x, y):
    """Keep clear of the gates, loaded wheels, chocks and shaft support."""
    run, cross = cart.project(x, y)
    _, gap = cart.treads(ground, run, cross)
    wheel = (run > -.27) & (run < cart.LENGTH+.98) & (abs(gap) < .124)
    u, v = x-cart.CENTRE[0], abs(y-cart.CENTRE[1])
    chock = (abs(u) < .52) & (abs(v-.75) < .226)
    rest = (abs(u-2.265) < .336) & (abs(v-.566) < .254)
    return ((x < -2.41) | (x > .61)) & ~(wheel | chock | rest)


def _beds(ground, rng):
    """Sample the tracks used by holding_loam. The central yard already has loose grit."""
    y = rng.uniform(-15.68, 38.71, 340)
    x = ground.lane_x(y)+rng.uniform(-1.49, 1.49, len(y))
    _, gap = axle(x-ground.lane_x(y), y, _noise(x, y, 1.37, 7))
    yield x, y, gap, np.full(len(x), np.pi/2)
    for offset, count in ((-20., 752), (0., 169), (20., 733)):
        x = rng.uniform(-17.62, -2.53, count)
        y = 9.7+offset+rng.uniform(-1.46, 1.46, count)
        path = yard_track(x, y, offset, _noise(x, y, 1.37, 7))
        yield x, y, abs(path)-.75, np.zeros(count)
    station = rng.uniform(-1.58, cart.LENGTH+.21, 982)
    offset = rng.uniform(-1.46, 1.46, len(station))
    x, y, turn = cart.forward(station)
    _, gap = cart.treads(ground, station, offset)
    yield x-offset*np.sin(turn), y+offset*np.cos(turn), gap, turn


def _chip(x, y, radius, rng):
    """A planar fracture in a flaked rim, with a wider part below the break."""
    n = 8 if radius < .017 else 10
    angle = (np.arange(n)+rng.uniform(-.2, .2, n))*2.*np.pi/n
    outline = radius*rng.uniform(.795, 1., n)
    u = outline*np.cos(angle)
    v = outline*np.sin(angle)*rng.uniform(.43, .85)
    # Intersect the profile with a pair of fracture planes.
    cut = np.maximum(1., (u+.22*v)/(radius*rng.uniform(.48, .862)))
    cut = np.maximum(cut, (.246*u-v)/(radius*rng.uniform(.331, .691)))
    u, v = u/cut, v/cut
    az = rng.uniform(-np.pi, np.pi)
    reach = np.array([.73, 1., .944, .801])[:, None]*rng.uniform(.954, 1., (4, n))
    xx = x+reach*(u*np.cos(az)-v*np.sin(az))
    yy = y+reach*(u*np.sin(az)+v*np.cos(az))
    depth = np.clip(radius*rng.uniform(.31, .49), .00271, .0096)
    tilt = (u*rng.uniform(-.28, .28)+v*rng.uniform(-.21, .21))/radius
    lift = np.array([-1.03, .13, .67, .919])[:, None]+reach*tilt
    lift += rng.uniform(-.059, .059, lift.shape)
    return np.stack((xx, yy, depth*lift), axis=-1)


def _prototype(index, tint):
    """Small groups of broken chalk mixed with displaced clay."""
    from holding_local_growth import _Spacing
    from holding_local_plants import TYPES

    # Continue the rigid wayside family after its larger scattered stones.
    previous = next(n for label, n, _ in TYPES if label == "Chalk")
    name = f"Wayside | Chalk {previous+index+1:02d}"
    group = YardGroup(name)
    rng = np.random.default_rng(748340+index)
    beds, crowns = [], []
    space = _Spacing()
    extent = .0
    width = rng.uniform(.083, .134)
    for i in range(4+index%4):
        radius = rng.uniform(.014, .031) if i == 0 else .0066+.016*rng.random()**1.23
        for _ in range(128):
            x, y = rng.uniform(-width, width, 2)*[1., .57]
            if space.accept(x, y, radius+.002):
                break
        else:
            raise ValueError('Crowded chalk sample '+name)
        xyz = _chip(x, y, radius, rng)
        extent = max(extent, np.hypot(xyz[..., 0], xyz[..., 1]).max())
        beds.append(xyz[0])
        crowns.append(xyz[-1])
        if i == 0 or rng.random() < .71:
            family, gloss, rough = STONE, .017, .746
            base = tint[:3]+rng.uniform(.42, .91)*([.448, .392, .293]-tint[:3])
        else:
            family, gloss, rough = EARTH, tint[3], tint[4]
            base = tint[:3]*rng.uniform(.56, .961)
        face = np.array([.62, .763, .912, 1.])[:, None]*rng.uniform(.91, 1.09, xyz.shape[:2])
        colour = base*rng.uniform(.82, 1.19)*face[..., None]
        group.grid(xyz, colour, gloss, rough, around=True, caps=True,
                   material=family, cap_material=family)
        # Vary the exposed part of the tile, keeping the cap in phase.
        phase = rng.uniform(.01, 1., 2)
        for _, uv, _, end, _, _ in group.cuts[-2:]:
            uv[:, :2] += phase
            group.charts[-1][-2+end, :2] += phase
    return group, np.concatenate(beds), np.concatenate(crowns), extent


def fit(ground, x, y, angle, scale, feet, crowns, *, max_height, free=None):
    """Fit a common support plane to the packer's exact ground triangles."""
    a, b, h = np.vstack((feet, crowns)).T
    c, s = np.cos(angle), np.sin(angle)
    u = x[:, None]+(scale*c)[:, None]*a-(scale*s)[:, None]*b
    v = y[:, None]+(scale*s)[:, None]*a+(scale*c)[:, None]*b
    z = ground.height(u, v)
    basis = np.column_stack((a, b, np.ones(len(a))))
    gx, gy, height = (z @ np.linalg.pinv(basis).T).T
    # Convert the fitted tilt back to world axes after yaw and scale.
    dx, dy = (c*gx-s*gy)/scale, (s*gx+c*gy)/scale
    gap = gx[:, None]*a+gy[:, None]*b+height[:, None]+scale[:, None]*h-z
    low = np.maximum(-.0018, .00042-gap[:, len(feet):].min(1))
    high = np.minimum(.0018, -.00058-gap[:, :len(feet)].max(1))
    # One vertical adjustment must bury every lower ring and expose every
    # crown. Reject a cluster when curvature makes both impossible.
    shift = np.clip(.0, low, high)
    height += shift
    clear = (low <= high) & (np.hypot(dx, dy) <= .61)
    clear &= gap.max(1)+shift < max_height
    if free is not None:
        clear &= free(ground, u, v).all(1)
    return np.column_stack((x, y, height, angle, scale, dx, dy))[clear]


def _old_sites():
    """Sparse plan of the existing straw, stone and loose earth."""
    vertices = bpy.context.scene.objects[LANE].data.vertices
    points = np.empty((len(vertices), 3), np.float32)
    vertices.foreach_get("co", points.ravel())
    cells = .026*np.unique(np.round(points[:, :2]/.026), axis=0)
    tree = KDTree(len(cells))
    for i, (x, y) in enumerate(cells):
        tree.insert((x, y, 0.), i)
    tree.balance()
    return tree


def samples(ground):
    """Collect the worn soil tones before local tree and eave finishes."""
    rng = np.random.default_rng(935618)
    x, y, gap, angle = map(np.concatenate, zip(*_beds(ground, rng)))
    scar = _noise(x, y, .51, 184)+.6*_noise(x, y, .206, 299)
    lip = _bell(abs(gap)-.216, .152)
    wear = np.clip(.52+.39*lip-.39*_bell(gap, .126)+.28*scar, .0, 1.)
    keep = (rng.random(len(x)) < wear) & (ground.cover(x, y) < .41)
    ids = rng.permutation(np.flatnonzero(keep))
    soil = np.column_stack([ground._lookup(x, y, k) for k in ground.surface.T])
    # Match the dust on the fracture to the colour of the nearby soil.
    ids = ids[np.argsort(soil[ids, 1], kind="stable")]
    groups = []
    bins = np.array_split(ids, 32)
    for i in rng.permutation(len(bins)):
        part = bins[i]
        if len(part):
            yaw = angle[part]+rng.uniform(-np.pi, np.pi, len(part))
            scale = rng.uniform(.79, 1.22, len(part))
            groups.append((i, np.median(soil[part], axis=0), x[part], y[part], yaw, scale))
    return groups


def add(ground, patches, groups):
    """Fill unused patch slots without changing earlier planting choices."""
    from holding_eaves import MAX_PATCHES
    from holding_local_growth import _Spacing

    slots = min(COUNT, MAX_PATCHES-sum(map(len, patches.values())))
    if slots <= 0:
        return 0
    previous, room = _old_sites(), _Spacing()
    count = 0
    for index, tint, x, y, yaw, scale in groups:
        group, feet, crowns, radius = _prototype(index, tint)
        rows = fit(ground, x, y, yaw, scale, feet, crowns, max_height=.013, free=_free)
        accepted = []
        for row in rows:
            # Allow for the 26 mm search cells and the space between samples.
            if previous.find((*row[:2], 0.))[2] < radius*row[4]+.036:
                continue
            if room.accept(*row[:2], radius*row[4]):
                accepted.append(row.tolist())
                count += 1
                if count >= slots:
                    break
        if accepted:
            obj = group.object()
            if obj.name != group.name or obj.name in patches:
                raise ValueError('Repeated tread template '+group.name)
            patches[obj.name] = accepted
        if count == slots:
            break
    return count


def straw(g, ground):
    """Seat short split stems directly on the triangle below each point."""
    from holding_tread import curls

    rng = np.random.default_rng(167491)
    x, y, _, angle = map(np.concatenate, zip(*_beds(ground, rng)))
    keep = rng.random(len(x)) < .101
    x, y = x[keep], y[keep]
    angle = angle[keep]+rng.normal(.0, .794, len(x))
    pieces, tint = curls(ground, rng, x, y, angle)
    u, v = pieces[..., 0], pieces[..., 1]
    valid = (np.hypot(u[:, -1]-u[:, 0], v[:, -1]-v[:, 0]) < .124)
    valid &= (ground.cover(x, y) < .39) & _free(ground, u, v).all(1)
    # Follow the split tip on each individual rib. A shared station for
    # the whole width would smear the fibres across the short ends.
    for p, colour, a in zip(pieces[valid], tint[valid], angle[valid]):
        c, s = np.cos(a), np.sin(a)
        uv = p[:, :2] @ np.array([[s, c], [-c, s]])
        g.grid(p.reshape(8, 5, 3), colour.reshape(8, 5, 3), .008, .82, material=STRAW, uv=uv)
    return int(valid.sum())
