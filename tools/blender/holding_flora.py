"""September chalk grassland, with solid TreeGen leaves, spikelets and bells.

Read the single-surface TGE1 files produced by tools/holding_flora.mjs.
Fit a local tangent to each root group, then test its individual feet.
The installed native pack needs neither the intermediate files nor Node.
"""
from hashlib import sha256
import json
import math
import struct

import numpy as np

from holding_field_patches import _clearance
from holding_local_growth import _obstacles, _paths, _Spacing
from holding_margins import BLADE, ROSETTE
from holding_pasture import _tilt
from holding_routes import _noise, _shore_distance, _smooth

PREFIX = "Chalk grassland | "
# Specimen count, clumps per specimen, scale limits, lateral spread of a colony.
STOCK = {
    "fescue": ("Sheep fescue", 3, 466, .59, .93, 1.72),
    "quaking": ("Quaking grass", 3, 247, .64, 1.00, 1.13),
    "harebell": ("Harebell", 2, 69, .74, 1.08, .79),
}
COUNT = sum(n*count for _, n, count, *_ in STOCK.values())


def _read(path, record):
    raw = path.read_bytes()
    if not raw.startswith(b'TGE1') or sha256(raw).hexdigest() != record["sha256"]:
        raise ValueError("Changed or missing TreeGen data for "+path.name)
    offset = 8+struct.unpack_from("<I", raw, 4)[0]
    info = json.loads(raw[8:offset])
    material, = info["materials"]
    level, = info["levels"]
    part, = level["parts"]
    n, m = part["n"], part["i"]
    size = record["recipe"]["resolution"]
    if (info["profile"] != "full" or info["recipe"]["species"] != record["recipe"]["species"]
            or material["name"] != "leaf" or part["name"] != "leaf" or material["opacity"] != 1
            or material["maps"] != [dict(width=size, height=size)]*3 or size != 256
            or not 0 < n <= 100000 or m % 3 or len(raw) != offset+12*size*size+48*n+4*m):
        raise ValueError("Expected a single full TreeGen herb surface")
    panels = np.frombuffer(raw, 'u1', 12*size*size, offset).reshape(3, size, size, 4)
    offset += 12*size*size
    points = np.frombuffer(raw, '<f4', 3*n, offset).reshape(n, 3)
    rgb = np.frombuffer(raw, '<f4', 3*n, offset+24*n).reshape(n, 3)
    uv = np.frombuffer(raw, '<f4', 2*n, offset+36*n).reshape(n, 2)
    faces = np.frombuffer(raw, '<u4', m, offset+48*n).reshape(-1, 3)
    xyz = points[:, [0, 2, 1]].copy()
    xyz[:, 1] *= -1.
    if (not len(faces) or faces.max() >= n or not np.all((uv >= 0.) & (uv < 1.))
            or not np.isfinite(xyz).all() or not np.isfinite(rgb).all()):
        raise ValueError("Invalid TreeGen herb attributes")
    # The rendered surfaces occupy solid subpanels. The colour multiplier
    # and roughness travel with the vertices. The engine's existing physical
    # blade and rosette maps add fine relief and transmission in metres.
    x, y = (uv.T*size).astype(int)
    tile = (y//64)*4 + x//64
    if (not np.isin(tile, [10, 11, 15]).all() or np.ptp(tile[faces], axis=1).any()
            or not (panels[0, y, x, 3] == 255).all()):
        raise ValueError("Unexpected cutout or UV seam in "+path.name)
    colour = rgb*((panels[0, y, x, :3]/255.+.055)/1.055)**2.4
    # Allow for extra diffuse scattering already carried by the native
    # blade tile. Retain the authored colour on the corolla.
    # TreeGen uses the leaf panel for the fused tube of the harebell
    # and the petal panel for its lobes. Both share the corolla colour.
    petal = (tile == 11) | (rgb[:, 2] > rgb[:, 1]*1.1)
    if np.ptp(petal[faces].astype('i1'), axis=1).any():
        raise ValueError("Mixed petal and blade faces in "+path.name)
    if record["recipe"]["species"] == "Quaking Grass":
        _spikelets(xyz, faces, colour)
    colour[~petal] *= .78
    surface = np.column_stack((np.clip(colour, .003, .90), np.full(n, .018),
                               panels[2, y, x, 1]/255.))
    # Centre each organ on its midrib, with separate physical chart widths
    # for stems, broad petals and the pendant seeds.
    chart = np.empty((n, 3), 'f')
    u, v = ((uv*4.) % 1.-.056).T/.888
    chart[:, 0] = (u-.5)*np.where(petal, .026, np.where(tile == 15, .006, .009))
    chart[:, 1] = v*np.where(petal, .032, np.where(tile == 15, .016, .14))
    chart[:, 2] = np.where(petal, ROSETTE, BLADE)
    return xyz, faces, surface, chart


def _components(xyz, faces):
    # Separate contiguous components using the indexed triangles. The
    # high leaves and seed heads belong on stems, not on the ground.
    crossed = np.zeros(len(xyz), np.int32)
    np.add.at(crossed, faces.min(1), 1)
    np.add.at(crossed, faces.max(1), -1)
    starts = np.r_[0, np.flatnonzero(crossed.cumsum()[:-1] == 0)+1]
    return starts, np.diff(np.r_[starts, len(xyz)])


def _spikelets(xyz, faces, colour):
    """Fit the pendant spikelets of Briza media, keeping their stalks attached."""
    starts, steps = _components(xyz, faces)
    heads = np.flatnonzero(steps == 30)
    if not len(heads) or not np.all(steps[heads-1] == 8) or heads[0] == 0:
        raise ValueError("Expected stalks and five rings per spikelet")
    idx = starts[heads, None]+np.arange(30)
    point = xyz[idx]
    # Each ring closes with a duplicate vertex. The top ring meets the
    # three-sided pedicel at its centre, even when the stalk is sloping.
    pin = point[:, 24:29].mean(1)
    end = xyz[starts[heads, None]-np.arange(2, 5)].mean(1)
    height = np.ptp(point[:, :, 2], axis=1)
    if (np.max(abs(pin-end)) > 2e-6 or (height < .010).any() or (height > .019).any()
            or np.max(abs(point[:, :, 2].max(1)-pin[:, 2])) > 2e-6):
        raise ValueError("Unexpected pendant layout")
    # Give the overlapping scales a broad shoulder and a flattened
    # cross-section. The stalk azimuth sets the lateral orientation.
    radial = end[:, :2]-xyz[starts[heads, None]-np.arange(6, 9), :2].mean(1)
    radial /= np.maximum(np.linalg.norm(radial, axis=1, keepdims=True), 1e-6)
    length = .0067+.0004*np.sin(heads*2.4)
    delta = (point-pin[:, None, :])*(length/height)[:, None, None]
    side = delta[:, :, :2]
    side -= .44*(side*radial[:, None, :]).sum(2, keepdims=True)*radial[:, None, :]
    side *= np.repeat([1., .83, 1.12, 1.48, 1.], 6)[None, :, None]
    xyz[idx] = pin[:, None, :]+delta
    colour[idx] *= np.repeat([.78, 1.07, .87, 1.15, .74], 6)[None, :, None]


def _supports(xyz, faces):
    starts, step = _components(xyz, faces)
    roots = np.minimum.reduceat(xyz[:, 2], starts) < .003
    rooted = np.repeat(roots, step)
    feet = xyz[rooted & (xyz[:, 2] < .003)]
    top = np.maximum.reduceat(xyz[:, 2], starts)
    tips = xyz[rooted & (xyz[:, 2] == np.repeat(top, step))]
    if len(feet) < 3 or len(tips) < roots.sum() or not roots.any():
        raise ValueError("Incomplete grassland stock")
    return feet, tips


def _grassland(g, barriers, x, y):
    """Reserve paths, floors, worked land, wet margins and basal spread."""
    floor, tread = _paths(g, x, y)
    gap = _obstacles(x, y, barriers)[0]
    cover = g.cover(x, y)
    free = ((gap > 1.18) & (tread > .49) & (floor > .87)
            & (g.arable(x, y) < .001) & (_shore_distance(x, y) > 3.7)
            & (cover > .74) & ~g.manor.reserve(x, y) & ~g.green.reserve(x, y))
    # Grazing reaches into each patch. Avoid regular spacing on contours.
    gx = (g.height(x+.32, y)-g.height(x-.32, y))/.64
    gy = (g.height(x, y+.32)-g.height(x, y-.32))/.64
    grade = np.hypot(gx, gy)
    free &= (grade < .34) & (g.height(x, y) > -13.)
    return free, grade, tread


def _candidates(g, barriers, kind, spread, rng):
    # Draw loose stands on rough grass. Include some closer to the two
    # approaches and the back of the crofts, leaving breaks between them.
    x, y = rng.uniform((-187., -313.), (189., 157.), (5600, 2)).T
    along = np.asarray(g.road.xy)
    a = along[rng.integers(0, len(along), size=3200)]
    x[:len(a)], y[:len(a)] = (a+rng.normal(0., (8., 6.), a.shape)).T
    free, slope, tread = _grassland(g, barriers, x, y)
    across = _noise(x/18., y/14., 149)
    broken = _noise(x/4.3, y/7.2, 89)
    edge = _smooth(7., .4, tread)
    rough = _smooth(.02, .145, slope)
    if kind == "fescue":
        weight = .36+.49*rough+.32*across-.24*broken
    elif kind == "quaking":
        weight = .26+.38*edge+.44*broken-.31*rough
    else:
        weight = .14+.64*rough-.34*across+.25*broken
    ids = np.flatnonzero(free & (weight > .12))
    p = weight[ids]
    heads = rng.choice(ids, size=min(len(ids), 275), replace=False, p=p/p.sum())
    # One open core with small neighbouring groups aligned obliquely.
    site = np.repeat(heads, 32)
    angle = np.repeat(rng.uniform(0., math.tau, len(heads)), 32)
    a, b = rng.normal(0., spread, (2, len(site)))
    u = x[site]+np.cos(angle)*a-.53*np.sin(angle)*b
    v = y[site]+np.sin(angle)*a+.53*np.cos(angle)*b
    keep, _, _ = _grassland(g, barriers, u, v)
    return np.column_stack((u[keep], v[keep]))


def _fit(g, candidates, stock, space, rng, count, low, high):
    xyz, faces, *_ = stock
    feet, tips = _supports(xyz, faces)
    anchors = feet[::max(1, len(feet)//40), :2].T
    radius = np.hypot(*xyz[:, :2].T).max()
    rows = []
    for start in range(0, len(candidates), 64):
        xy = candidates[start:start+64]
        x, y = xy.T
        row = np.column_stack((xy, g.height(x, y), rng.uniform(-np.pi, np.pi, len(x)),
                               rng.uniform(low, high, len(x)), np.zeros((len(x), 2))))
        _tilt(g, row, anchors)
        row[:, 2] -= .006+_clearance(g, row, feet).max(1)
        bottom = _clearance(g, row, tips).min(1)
        for entry in row[(bottom > .015) & (np.hypot(row[:, 5], row[:, 6]) < .4)]:
            if space.accept(*entry[:2], .69*radius*entry[4]):
                rows.append(entry)
                if len(rows) == count:
                    return np.asarray(rows)
    raise ValueError(f"Seated only {len(rows)} grassland groups of {count}")


def add(g, directory, barriers, patches, audit=None):
    """Append to the patch table after all earlier distribution passes."""
    from holding_yard_surface import YardGroup
    folder = directory/"trees"
    flora = json.loads((folder/"flora.json").read_bytes())
    trees = json.loads((folder/"species.json").read_bytes())
    if flora["commit"] != trees["commit"]:
        raise ValueError("Mixed TreeGen revisions in this Village pack")
    source = {row['id']: row for row in flora["plants"]}
    space = _Spacing(.75)
    total = 0
    for group, (key, (name, variants, count, low, high, spread)) in enumerate(STOCK.items()):
        rng = np.random.default_rng(13680917 + group)
        sites = _candidates(g, barriers, key, spread, rng)
        for i in range(variants):
            ident = f"{key}-{i+1:02d}"
            stock = _read(folder/(ident+".treegen"), source[ident])
            rows = _fit(g, sites[i::variants], stock, space, rng, count, low, high)
            mesh = YardGroup(f"{PREFIX}{name} {i+1:02d}")
            xyz, faces, surface, chart = stock
            mesh.points.append(xyz)
            mesh.colours.append(surface)
            mesh.faces.append(faces)
            mesh.charts.append(chart)
            mesh.first = len(xyz)
            obj = mesh.object()
            if mesh.name != obj.name or obj.name in patches:
                raise ValueError("Repeated specimen "+mesh.name)
            if audit is not None:
                audit(obj, stock, rows)
            patches[obj.name] = rows.tolist()
            total += len(rows)*len(faces)
    print(f"Chalk grassland {COUNT:,} placements, {total:,} placed triangles", flush=True)
