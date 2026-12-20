"""Validate packed artist charts, welded caps and the ewer's painted glaze.

    python -B tools/studio/check_artist_materials.py out/room_lab/v5/room.json
    python -B tools/studio/check_artist_materials.py out/new/room.json --before out/old/room.json --embree D:/BlenderCLR/install/blender.shared

The optional comparison expects the original unmapped hearth-room ewer.
The separate --control fixture deliberately keeps its optical reference mesh.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from verify_room import check_rig, load, require

TOOLS = Path(__file__).resolve().parents[1]
sys.path.extend((str(TOOLS), str(TOOLS / 'blender')))
from audit_materials import atlas, inspect_group
from holding_craft_maps import SPEC, tile

JUG = 'J01 | Ewer'
HEM = 'Wool | Indigo runner'


def recipes():
    result = {}
    for family in ('wool', 'clay', 'glaze'):
        w, h, dx, dy, _, retention = SPEC[family]
        pixels, pigment, roughness = tile(family)
        key = w, h, sha256(pixels).hexdigest()
        result[key] = family, dict(metres=[dx, dy], tint=retention/pigment, roughness=roughness)
        if family == 'glaze':
            normal = pixels[1, :, :, :3].astype(float)*(2./255.)-1.
            tilt = np.degrees(np.arctan2(np.linalg.norm(normal[..., :2], axis=2), normal[..., 2]))
            gain = pixels[2, :, :, 1]/(255.*roughness)
            require(.4 < np.percentile(tilt, 99) < 2. and tilt.max() < 3.,
                    'expected subtle relief on polished ware')
            require(.93 < gain.min() < .99 < 1.01 < gain.max() < 1.07,
                    'invalid fired roughness range')
            report = dict(tilt_degrees_p99_max=np.percentile(tilt, [99, 100]).tolist(),
                          roughness_gain=[float(gain.min()), float(gain.max())])
    return result, report


def keys(vertices):
    """A shared edge must meet at exactly the same float32 world position."""
    return np.ascontiguousarray(vertices[:, :3]).view('V12').ravel()


def welded(vertices, faces, euler):
    points, first, ids = np.unique(keys(vertices), return_index=True, return_inverse=True)
    n = len(points)
    tri = ids.ravel()[faces].astype(np.int64)
    other = np.roll(tri, 1, axis=1)
    edges = np.sort((n*tri+other).ravel())
    require(n-len(edges)//2+len(faces) == euler and (np.diff(edges) > 0).all()
            and np.array_equal(edges, np.sort((n*other+tri).ravel())),
            'open, duplicated or reversed edge after welding')
    return first, ids.ravel()


def paint(v, charts, catalog):
    """Undo the mean-map compensation to check continuity across the mask."""
    out = v[:, :11].astype(float)
    for address in np.unique(v[:, 14]):
        tile_info = charts[int(address)]
        _, meta = catalog[(*tile_info['texels'], tile_info['sha256'])]
        choose = v[:, 14] == address
        out[choose, 8:11] /= meta['tint']
        out[choose, 3] *= meta['roughness']
    return out


def section(v, f):
    first = int(f.min())
    return v[first:int(f.max())+1], f-first


def cap(name):
    return name in (JUG, 'Clay | Storage jar') or name.startswith('Trestle | Rosette')


def compare(before, h, v, parts, charts, catalog):
    old, source, _, groups = load(before)
    require(old.keys() == h.keys() and list(parts) == list(groups), 'fixture layout changed')
    for k in h.keys()-{'triangles', 'vertices', 'parts'}:
        require(h[k] == old[k], 'fixture changed: '+k)
    require([p.get('motion') for p in h['parts']] == [p.get('motion') for p in old['parts']],
            'changed rigid motion')
    original, _ = atlas(before.with_suffix('.maps'))
    require({t['sha256'] for t in original.values()} <= {t['sha256'] for t in charts.values()},
            'an original map payload changed')
    for name, f in parts.items():
        x, a = section(source, groups[name])
        y, b = section(v, f)
        if cap(name):
            old_keys, old_ids = np.unique(keys(x), return_index=True)
            new_keys, new_ids = np.unique(keys(y), return_index=True)
            shared, i, j = np.intersect1d(old_keys, new_keys, return_indices=True)
            require(len(shared) == len(old_keys) == len(new_keys)-2 and len(b) == len(a)+4,
                    'expected only the two cap centres on '+name)
            if name == JUG:
                prior = x[old_ids[i]]
                after = paint(y[new_ids[j]], charts, catalog)
                require(np.array_equal(after[:, 7], prior[:, 7]) and
                        np.allclose(after[:, (3, 8, 9, 10)], prior[:, (3, 8, 9, 10)], atol=1.e-7),
                        'the ewer firing paint changed')
            continue
        require(np.array_equal(a, b), 'changed triangle indices on '+name)
        columns = list(range(12)) + [15] if name == HEM else list(range(14)) + [15]
        require(np.array_equal(x[:, columns], y[:, columns]), 'changed vertex data on '+name)
        for addr in np.unique(x[:, 14]):
            tags = np.unique(y[x[:, 14] == addr, 14])
            require(len(tags) == 1 and (tags[0] == addr if addr < 0 else
                    charts[int(tags[0])]['sha256'] == original[int(addr)]['sha256']),
                    'changed coating on '+name)
        if name == HEM:
            uv = x[a, 12:14]
            e, t = uv[:, 1]-uv[:, 0], uv[:, 2]-uv[:, 0]
            side = abs(e[:, 0]*t[:, 1]-e[:, 1]*t[:, 0]) <= 1.e-12
            require(side.any() and np.array_equal(side, np.any(uv != y[b, 12:14], axis=(1, 2))),
                    'expected UV changes confined to the previously flat selvage')


def silhouettes(path, before, h, library):
    """Reuse the moving-prop sampling grid with an independent camera basis."""
    from check_jug_motion import silhouettes as cast
    from dynamics import WIDTH, HEIGHT, routes
    eye = np.asarray(h['eye'])
    forward = np.asarray(h['aim']) - eye
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, (0., 0., 1.))
    right *= np.tan(np.radians(h['fov'])/2.) / np.linalg.norm(right)
    axes = eye, forward, right, np.cross(right, forward)*HEIGHT/WIDTH
    steps, _, _ = routes(h)
    crop, counts = cast(path, axes, steps, library)
    old_crop, old = cast(before, axes, steps, library)
    require(crop == old_crop and counts.keys() == old.keys() and
            all(np.array_equal(value, old[k]) for k, value in counts.items()),
            'changed moving-prop silhouette')
    return dict(steps=sorted(counts), subpixel_tests=sum(q.size*16 for q in counts.values()))


def check(path, before=None, library=None):
    h, v, _, parts = load(path)
    check_rig(h, v, parts)
    catalog, result = recipes()
    charts, _ = atlas(path.with_suffix('.maps'), catalog=catalog)
    for name, f in parts.items():
        if not cap(name) and name != HEM:
            continue
        points, tri = section(v, f)
        g = inspect_group(name, points, tri, charts)
        require(g['modes'] == ['opaque'] and
                not (g['collapsed'] or g['degenerate'] or g['short_tangent_bound']),
                'bad packed chart on '+name)
        if cap(name):
            first, ids = welded(points, tri, 0 if name == JUG else 2)
        if name == JUG:
            require(set(g['materials']) == {'clay', 'glaze'}, 'missing vessel finish')
            colours = paint(points, charts, catalog)
            require(np.allclose(colours, colours[first[ids]], atol=1.e-7),
                    'paint or normal seam on fired ware')
            result.update(jug_vertices=len(first), materials=g['materials'])
        if name == HEM:
            require(set(g['materials']) == {'wool'}, 'missing physical weave')
        if name in (JUG, HEM):
            ratio = g['peak_stretch']['ratio']
            require(ratio < (6.51 if name == JUG else 2.), 'excessive chart shear on '+name)
            result[name] = dict(max_stretch_ratio=ratio, triangles=len(tri))
    require(HEM in result and JUG in result, 'missing textile or vessel')
    if before:
        compare(before, h, v, parts, charts, catalog)
        if library:
            result['motion'] = silhouettes(path, before, h, library)
    return result


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('room', type=Path)
    cli.add_argument('--before', type=Path)
    cli.add_argument('--embree', type=Path, help='also compare moving silhouettes against --before')
    args = cli.parse_args()
    if args.embree and not args.before:
        cli.error('--embree requires --before')
    print(json.dumps(check(args.room, args.before, args.embree), indent=2))
