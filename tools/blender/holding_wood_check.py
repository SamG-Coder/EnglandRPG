"""Check grain direction, boundary continuity and the actual native material records."""
from io import BytesIO
from pathlib import Path
import struct
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench
import holding_baking
import holding_charts
import holding_east_inside
import holding_green
import holding_inside
import holding_materials
import holding_routes
from holding_baking_vessel import NAME
from holding_build_maps import SPEC
from holding_ground import Ground
from holding_neighbours_quern import southern
from holding_wood import CARVED, CARVED_SPEC
from holding_yard_check import array, check
from holding_yard_surface import END, TIMBER, chart


def tile(raw, record, spec):
    """Check texel pitch and continuity after packing and sRGB decoding."""
    start = 4*record['address']
    check(start % 64 == 0 and np.float32(start//4) == start//4, 'Unaligned map')
    w, h = struct.unpack_from('<II', raw, start)
    check((w, h) == spec[:2] and tuple(record['metres']) == spec[2:4], 'Scale mismatch')
    pixels = np.frombuffer(raw, np.uint8, 12*w*h, offset=start+8).reshape(3, h, w, 4)
    rgb = ((pixels[0, :, :, :3].astype('f')/255.+.055)/1.055)**2.4
    light = rgb @ np.array([.2126, .7152, .0722], 'f')
    n = pixels[1, :, :, :3].astype('f')/127.5-1.
    check(np.max(abs(np.linalg.norm(n, axis=2)-1.)) < .009 and n[..., 2].min() > .75,
          'Invalid packed slope')
    check(.028 < light.std() < .21 and np.std(pixels[2, :, :, 1]) > 4.,
          'Flat or clipped pigment and roughness')
    # A vessel mark has a smaller width than its length. A wrapped seam
    # should be no more conspicuous than a typical pair of adjacent samples.
    diffs = []
    for axis in (1, 0):
        slope = abs(light-np.roll(light, 1, axis))
        across = np.take(slope, 0, axis=axis)
        check(across.mean() < 1.95*slope.mean(), 'Discontinuous wood wrap')
        diffs.append(slope.mean()/(1000.*spec[3-axis]/(h if axis == 0 else w)))
    return pixels.nbytes, diffs[0]/diffs[1]


def materials():
    out, records = BytesIO(), {}
    # Begin after an intentionally short preceding record.
    out.write(bytes(124))
    for kind in ('timber', 'carved', 'endgrain'):
        holding_materials.append_tile(out, kind, records)
    raw = out.getbuffer()
    heavy, a = tile(raw, records['timber'], SPEC['timber'])
    fine, b = tile(raw, records['carved'], CARVED_SPEC)
    check(a > 3. and b > 3., 'Lost longitudinal grain')
    check(heavy+fine == 48*1024**2, 'Unexpected hardwood footprint')
    print(f"Longitudinal records {heavy+fine:,} bytes, cross/along gradients {a:.2f}, {b:.2f}")


def stock():
    """A long beam keeps its fibre direction and carries no visible texture reset."""
    t = np.linspace(0., 5.3, 160)[:, None]
    u = np.arange(36)*2.*np.pi/36
    p = np.stack(np.broadcast_arrays(.042*np.sin(u), .068*np.cos(u), t), axis=2)
    raw = chart(p, True, timber=True).reshape(*p.shape[:2], 2)
    delta = np.diff(raw, axis=0)
    check(np.allclose(delta[..., 1], np.diff(t, axis=0)), 'Wrong scale along the beam')
    rake = abs(delta[..., 0]/delta[..., 1])
    check(.0109 < rake.min() and rake.max() < .0221, 'Runout outside limits')


def orientation(ob, expected, material, upper=False):
    """Recover the V tangent from each exported face and compare with the blank."""
    d = ob.data
    d.calc_loop_triangles()
    pos = array(d.vertices, 'co', 3)
    tri = array(d.loop_triangles, 'vertices', 3, np.int32)
    uv = array(d.attributes['holding_surface'].data, 'vector', 3)
    pose = np.array(ob.matrix_world, np.float32)
    world = pos @ pose[:3, :3].T+pose[:3, 3]
    # Retain local positions alongside the exported world positions so the
    # comparisons also work on a rotated building or a carried object.
    joined = np.column_stack((world, pos))
    packed, indices = holding_charts.seam(ob.name, joined, tri.ravel())
    faces = indices.reshape(-1, 3)
    check(np.array_equal(packed[faces, :3], world[tri]), 'Changed native geometry')
    source = holding_charts.CORNERS.get(ob.name, uv)
    check(np.all(source[faces, 2] == source[faces[:, :1], 2]), 'Mixed families')
    original = uv[tri[:, 0], 2]
    final = source[faces[:, 0], 2]
    relevant = final == material
    stock = d.attributes.get("holding_blank")
    if stock is not None:
        blank = array(stock.data, "vector", 3)
        active = np.any(blank[tri] != 0., axis=(1, 2)) & (original == CARVED)
        check(np.array_equal(final[~active], original[~active]), 'Changed adjacent surfaces')
        end = active & (final == END)
        check(end.any(), 'Missing end cuts on turned vessel')
        relevant &= active
    selected = faces[relevant]
    a, b, c = packed[selected, 3:6].astype(float).transpose(1, 0, 2)
    u, v, w = source[selected, :2].astype(float).transpose(1, 0, 2)
    area_vec = np.cross(b-a, c-a)
    area = np.linalg.norm(area_vec, axis=1)
    direction = np.asarray(expected)/np.linalg.norm(expected)
    # On the side of a piece the grain can be read along the blank. The
    # end cuts are correctly near perpendicular, so test those separately.
    valid = abs(area_vec @ direction) < .32*area
    if upper:
        valid &= (a[:, 2] > a[:, 2].max()-.004) & (abs(area_vec[:, 2]) > .8*area)
    tangent = (b-a)*(w-u)[:, :1]-(c-a)*(v-u)[:, :1]
    length = np.linalg.norm(tangent, axis=1)
    check(valid.sum() >= 30 and np.all(length > 1.e-14), 'Missing chart '+ob.name)
    align = abs(tangent @ direction)/length
    coverage = area[valid & (align > .9)].sum()/area[valid].sum()
    check(coverage > .995, f'Misaligned fibres {ob.name}, {coverage:.5f}')
    if ob.name == NAME:
        check(set(source[:, 2]) == {END, CARVED}, 'Wrong trough cuts')
    print(f"  {ob.name}  {coverage:.2%} aligned side area")


def main():
    materials()
    stock()
    scene = bench.reset()
    ground = holding_green.apply(holding_routes.apply(Ground()), sites=('E1',))
    holding_east_inside.make(ground)
    holding_baking.make(ground)
    holding_inside.workbench([])
    southern(ground, [])
    scene.view_layers[0].update()
    holding_charts.CORNERS.clear()
    cases = [('E1 Mending | Cleft', (1., 0., 0.), TIMBER, True),
             ('E1 Hall | Worn turned', (1., 0., 0.), CARVED, False),
             ('E1 Hall | Whittled', (.927, .375, 0.), CARVED, False),
             (NAME, (1., 0., 0.), CARVED, False),
             ('South meal | Open bowl', (1., 0., 0.), CARVED, False),
             ('Bowl | turned', (1., 0., 0.), CARVED, False),
             ('Personal knife |', (np.cos(.21), -np.sin(.21), .0), CARVED, False),
             ('Working board |', (1., 0., 0.), TIMBER, True)]
    for prefix, axis, family, flat in cases:
        group, = [o for o in scene.objects if o.name.startswith(prefix)]
        orientation(group, axis, family, flat)
    print("WOOD PASS")


if __name__ == '__main__':
    main()
