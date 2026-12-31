"""Build "le Stable", a cottage and stable with its yard, for the living village.

It stands on the ground of the finished village, which is only read, and is
written in the same form. src/scene/annex.rs adds it to the village.

BlenderCLI tools/blender/stable.py out/yard --village out/holding/village.json --places assets/life/yard.json
"""
import argparse
import json
from operator import add
from pathlib import Path
import struct
import sys
import time

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench
import holding_buildings
import holding_charts
import holding_endgrain
import holding_materials
from holding_build_parts import ENDS, SKINS
import stable_cart
import stable_ground as plan
import stable_house
import stable_places
import stable_straw
from stable_stone import Wall
import stable_wear
import stable_yard

# All that one can stand on of what is made of stone or earth.
FLOORS = ('Stable | Floor stones', 'Stable cottage | Door slab')
# Meshes of the village that grow and lie along the edge of the yard.
EDGE = {
    'Wayside | Short edge 0': (2, 3.4), 'Wayside | Scattered blades 0': (4, 2.6),
    'Wayside | Cropped tufts 0': (3, 2.2), 'Wayside | Wall 0': (2, 1.6), 'Wayside | Chalk 0': (3, 1.9),
    'Eaves | Torn grass 0': (4, 1.8)}


def growth(land, village, rng):
    """Tufts and chalk from the village hide the seam and creep in along walls."""
    names, weight = [], []
    for stem, (count, share) in EDGE.items():
        for k in range(count):
            name = stem+str(k+1)
            if name not in village['site']['patches']:
                raise ValueError('the village has no '+name)
            names.append(name)
            weight.append(share/count)
    weight = np.array(weight)/sum(weight)
    spots = []
    ring = np.vstack((plan.OUTLINE, plan.OUTLINE[:1]))
    for a, b in zip(ring[:-1], ring[1:]):
        length = np.linalg.norm(b-a)
        for t in rng.uniform(0., 1., round(length*3.4)):
            p = a+(b-a)*t+rng.normal(0., .22, 2)
            spots.append(p)
    for (a, b), side in zip(stable_yard.WALLS, (1., 1., -1.)):
        a, b = np.array(a), np.array(b)
        d = (b-a)/np.linalg.norm(b-a)
        for t in rng.uniform(0., 1., 14):
            spots.append(a+(b-a)*t+np.array([-d[1], d[0]])*side*rng.uniform(.3, .42))
    rows = {}
    for p in spots:
        u, v = plan.uv(*p)
        inside = -5.75 < u < 7.55 and abs(v) < 2.66
        # Wheels and hooves keep the gap to the lane and the gate bare.
        if inside or plan.along(np.array([[-2.9, -71.9], [-.6, -71.9]]), *p) < 1.25 or \
                plan.along(plan.DOORSTEP, *p) < .5 or plan.along(plan.GATE, *p) < .9:
            continue
        x, y = p
        z = land.height(x, y)
        dx = (land.height(x+.2, y)-land.height(x-.2, y))/.4
        dy = (land.height(x, y+.2)-land.height(x, y-.2))/.4
        name = str(rng.choice(names, p=weight))
        size = rng.uniform(.45, .85)
        rows.setdefault(name, []).append(
            [float(q) for q in (x, y, z-.004, rng.uniform(-np.pi, np.pi), size, dx, dy)])
    return rows


def unseen(name, land, walls, p):
    """Corners in the ground, within a wall or in the closed cottage."""
    x, y, z = p.T
    hidden = z < land.height(x, y)-.06
    if name.startswith('Stable yard | C'):
        for wall in walls:
            hidden |= wall.holds(p)
    if name.startswith('Stable cottage'):
        u, v = plan.uv(x, y)
        spec = stable_house.COTTAGE
        roof = plan.UPPER+spec.spring+(plan.HALF-abs(v))*spec.pitch
        hidden |= (u > plan.COTTAGE+.27) & (u < -.13) & (abs(v) < plan.HALF-.27) & (z < roof+.1)
    return hidden


def trim(land, walls, v, faces, parts):
    """Leave out the triangles that nobody can see, and then their corners."""
    kept, first = [], 0
    for part in parts:
        tri = faces[first:first+part['triangles']]
        first += part['triangles']
        lo, hi = tri.min(), tri.max()+1
        hidden = unseen(part['name'], land, walls, v[lo:hi, :3].astype(float))
        tri = tri[~hidden[tri-lo].all(axis=1)]
        part['triangles'] = len(tri)
        kept.append(tri)
    faces = np.concatenate(kept)
    used = np.zeros(len(v), bool)
    used[faces] = True
    return v[used], (np.cumsum(used)-1)[faces].astype('<u4')


def upright(v, faces, parts, names):
    """Keep boots off the foot of a wall, where they find no hold. The engine
    takes low things of stone and earth for floors and goes by the first
    corner of a part. So the others begin with a speck of wood in the ground."""
    wood, firm = names.index('timber'), [names.index(name) for name in ('chalk', 'earth')]
    specks, kept, first = [], [], 0
    for part in parts:
        tri = faces[first:first+part['triangles']]
        first += part['triangles']
        if v[tri[0, 0], 14] in firm and part['name'] not in FLOORS:
            lowest = tri.ravel()[v[tri.ravel(), 2].argmin()]
            speck = np.repeat(v[lowest:lowest+1], 3, axis=0)
            speck[:, :3] += [[0., 0., -.05], [.002, 0., -.05], [0., .002, -.05]]
            speck[:, 14] = wood
            kept.append(len(v)+3*len(specks)+np.arange(3, dtype='<u4')[None])
            specks.append(speck)
            part['triangles'] += 1
        kept.append(tri)
    return np.concatenate((v, *specks)), np.concatenate(kept).astype('<u4')


def write(path, raw, village, land, boxes, patches, leaves):
    """Join the ground and the water to the mapped parts. A map is named and
    not brought along, so each has to be the very one of the village."""
    data = json.loads(raw.with_suffix('.json').read_text(encoding='utf8'))
    known = json.loads(village.with_suffix('.surfaces.json').read_text(encoding='utf8'))['maps']
    made = json.loads(raw.with_suffix('.surfaces.json').read_text(encoding='utf8'))['maps']
    names = [name for name in made if name != 'ground']
    for name in names:
        if made[name]['sha256'] != known[name]['sha256']:
            raise ValueError('the village has another '+name)
    n, m = data['vertices'], data['triangles']
    mesh = raw.with_suffix('.bin')
    v = np.fromfile(mesh, '<f4', n*16).reshape(n, 16)
    faces = np.fromfile(mesh, '<u4', m*3, offset=n*64).reshape(m, 3)
    address = {made[name]['address']: k for k, name in enumerate(names)}
    v[:, 14] = np.vectorize(address.__getitem__, otypes='f')(v[:, 14].astype(int))
    parts = data['parts']
    v, faces = trim(land, [Wall(land, *ends) for ends in stable_yard.WALLS], v, faces, parts)
    parts = [part for part in parts if part['triangles']]
    patches.update(stable_wear.mark(land, v, faces, parts, leaves))
    v, faces = upright(v, faces, parts, names)
    chunks, triangles, first = [v], [faces], len(v)
    pools, silt = plan.water(land)
    for name, map_name, (corners, tri) in (
            ('Ground | Stable yard', 'ground', plan.mesh(land, village, plan.read(village))),
            ('Stable yard | water in the trough', 'ripples', stable_yard.water(land)),
            ('Stable yard | water in the pools', 'ripples', pools), ('Stable yard | mud in the pools', None, silt)):
        if map_name and map_name not in names:
            names.append(map_name)
        corners[:, 14] = names.index(map_name) if map_name else -1.
        chunks.append(corners)
        triangles.append(tri+first)
        first += len(corners)
        parts.append(dict(name=name, triangles=len(tri), role='surface'))
    header = dict(version=1, vertices=first, triangles=sum(map(len, triangles)), parts=parts,
                  maps=[[name, known[name]['sha256']] for name in names], ground=land.field(),
                  barriers=[stable_places.row(box) for box in boxes], interiors=stable_house.rooms(),
                  patches=patches, bare=[plan.BARE.tolist()])
    # A game that is just being started reads the old pair or the new one.
    fresh = path.with_name('new.json')
    with fresh.with_suffix('.bin').open('wb') as f:
        for chunk in chunks+triangles:
            f.write(chunk.tobytes())
    fresh.write_text(json.dumps(header, separators=(',', ':'), allow_nan=False)+'\n', encoding='utf8')
    for kind in ('.bin', '.json'):
        fresh.with_suffix(kind).replace(path.with_suffix(kind))
    for part in sorted(parts, key=lambda p: -p['triangles'])[:24]:
        print(f"{part['triangles']:9d} {part['name']}")
    print('YARD', first, 'corners', header['triangles'], 'triangles', len(parts), 'parts', len(boxes),
          'boxes', sum(map(len, patches.values())), 'patches', names, flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory', type=Path)
    p.add_argument('--village', type=Path, required=True)
    p.add_argument('--places', type=Path, help='where to write the places of men and horses')
    args = p.parse_args(sys.argv[1:])
    clock = time.monotonic()

    def mark(what):
        print(what, round(time.monotonic()-clock, 1), 's', flush=True)
    args.directory.mkdir(parents=True, exist_ok=True)
    path = args.directory.resolve()/'yard.json'
    bench.reset()
    village = plan.read(args.village)
    land = plan.Land(village)
    mark('ground')
    SKINS.clear()
    ENDS.clear()
    holding_buildings.MATERIALS.clear()
    straw = stable_straw.Armfuls()
    boxes, leaves = map(add, stable_house.cottage(land), stable_house.stable(land, straw))
    mark('house')
    more, patches = stable_yard.make(land, straw)
    boxes += more
    shed, shafts = stable_cart.make(land, straw)
    boxes += shed+shafts
    for g in (*straw.meshes(), *stable_wear.mounds()):
        g.object()
    patches.update(straw.rows)
    patches.update(growth(land, village, np.random.default_rng(99)))
    leaves.append(stable_yard.gate(land))
    mark('yard')
    raw = path.with_name('raw.json')
    data = dict(version=1, maps=True)
    # The kit counts on a record for the ground before all others.
    raw.with_suffix('.maps').write_bytes(struct.pack('<II', 1, 1)+bytes(12))
    holding_endgrain.CHARTS.clear()
    holding_charts.CORNERS.clear()
    bench.export(raw, data, seam=holding_charts.seam)
    mark('export')
    holding_buildings.pack(raw, data)
    holding_materials.pack(raw, data, dict(holding_buildings.MATERIALS))
    mark('maps')
    write(path, raw, args.village, land, boxes, patches, leaves)
    # The game has these built in. They change only with a yard that is done.
    if args.places:
        stable_places.write(args.places, land, leaves, shafts)
    for kind in ('.json', '.bin', '.maps', '.surfaces.json'):
        raw.with_suffix(kind).unlink()
    mark('done')


if __name__ == '__main__':
    main()
