"""Build the West Row, September 1368, with BlenderCLI. Local metres, Z up."""
import argparse
import json
from pathlib import Path
import sys
import time

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench
from holding_ground import Ground
import holding_ground_detail
import holding_materials

# Near-parallel warm daylight. The half-axes face the holding and the
# far rectangle stays well within the native path length bound.
SUN = [[1536., -2048., 2048.], [20., 15., 0.], [9., -12., -18.75],
       [18000., 15250., 12000.]]
# West Row placements are provisional. Keep the lane clear for laden traffic,
# the south eaves in the sun and the garden outside the elder's shade.
STEMS = [
    ('elder', -1.88, 15.81, 1.27, .94),
    ('thorn', -.84, 4.06, -1.89, .85),
    ('hazel', -19.67, 17.88, .29, .89),
    ('sloe', -20.69, 18.75, 1.31, .76),
    ('elm', -35.11, 18.89, .31, .91),
    ('thicket', -1.08, 21.11, -1.06, .91),
    ('rowan', -3.00, 35.69, .02, .74),
    ('elm', -26.84, -5.32, -2.53, .73),
    ('thorn', -4.46, -15.46, .18, .80),
    ('thicket', -2.89, -16.47, -.95, .93),
    ('oak', -52.94, -19.35, 2.77, 1.14),
    ('hazel', -18.56, 36.93, 1.72, .86),
    ('elm', 45.79, 37.73, 1.73, .93),
    ('sloe', 18.18, -5.30, .17, .81),
    ('oak', 82.21, -42.29, -.11, 1.12),
]


def walk_surface(ground, barriers, plants):
    # Reserve an extra sample ring beyond the walking boundary. A 12.5 cm
    # pitch follows the relief under the 16 cm nine-point footprint.
    lower, upper, pitch = (-49., -28.), (25., 49.), .125
    x, y = [np.arange(a, b + .5*pitch, pitch) for a, b in zip(lower, upper)]
    xx, yy = np.meshgrid(x, y)
    height = np.rint(1000. * ground.height(xx, yy)).astype(np.int32)
    walls = np.asarray(barriers, float).reshape(-1, 4)
    if not (np.isfinite(walls).all() and (walls[:, :2] <= walls[:, 2:]).all()):
        raise ValueError('expected planar obstacle bounds')
    return dict(lower=lower, pitch=pitch, shape=[len(x), len(y)],
                height_mm=height.ravel().tolist(), barriers=walls.tolist(), plants=plants)


def planting(ground, directory, barriers):
    details = json.loads((directory/'trees/species.json').read_text(encoding='utf8'))
    radii = {row['id']: row['recipe']['radius'] for row in details['plants']}
    result = []
    for species, x, y, turn, size in STEMS:
        if not (directory/'trees'/(species+'.treegen')).is_file():
            raise FileNotFoundError(species)
        r = radii[species] * size
        # Plant the collar below local grade across a slope.
        t = np.arange(12)*np.pi/6
        z = float(ground.height(x+r*np.cos(t), y+r*np.sin(t)).min())-.035
        result.append(dict(species=species, root=[x,y,z], angle=turn, scale=size))
        barriers.append([x-r,y-r,x+r,y+r])
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory', type=Path)
    p.add_argument('--tag', default='village')
    layers = ('ground','yard','buildings','inside','cart','verge','trees')
    p.add_argument('--layers', nargs='+', choices=layers, default=layers)
    p.add_argument('--blend', action='store_true')
    args = p.parse_args(sys.argv[1:])
    destination = args.directory.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    path = destination/args.tag
    scene = bench.reset()
    clock = time.monotonic()
    ground = Ground()
    walls = []
    if 'ground' not in args.layers:
        raise ValueError('terrain required')
    ground.make()
    for layer in ('buildings','yard','inside','cart','verge'):
        if layer in args.layers:
            module = __import__('holding_'+layer)
            walls.extend(module.make(ground))
            print('Built', layer, len(walls), 'colliders at', round(time.monotonic()-clock, 1), flush=True)
    plants = planting(ground, destination, walls) if 'trees' in args.layers else []

    x, y = 6.88, 6.42
    eye = [x, y, float(ground.height(x, y)) + 1.60]
    aim = [-5.7, 11.42, 1.37]
    data = bench.setup_view(eye, aim, 78., SUN)
    scene.camera.data.clip_end = 5000
    scene.render.resolution_x, scene.render.resolution_y = 1600, 900
    data['track'] = dict(eye_end=[-4.48,9.56,float(ground.height(-4.48,9.56))+1.60],
                         aim_end=[-7.24,13.20,1.42],light_delta=[0.,0.,0.],power_end=1.)
    if args.blend:
        bpy.ops.wm.save_as_mainfile(filepath=str(path.with_suffix('.blend')), compress=True)
    bench.export(path, data)
    holding_ground_detail.apply(path, data)
    finishes = {}
    if 'buildings' in args.layers:
        import holding_buildings
        holding_buildings.pack(path, data)
        finishes.update(holding_buildings.MATERIALS)
    holding_materials.pack(path, data, finishes)
    data['site'] = walk_surface(ground, walls, plants)
    path.with_suffix('.json').write_text(json.dumps(data, separators=(',',':'), allow_nan=False)+'\n', encoding='utf8')
    print('HOLDING', len(walls), 'collision rectangles', len(plants), 'TreeGen instances',
          len(data['parts']), 'mesh groups', 'elapsed', round(time.monotonic()-clock, 1), flush=True)


if __name__ == '__main__':
    main()
