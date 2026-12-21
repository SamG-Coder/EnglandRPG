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
    ('hazel', -20.30, 17.67, 1.47, .89),
    ('sloe', -20.69, 18.75, 1.31, .76),
    ('elm', -35.11, 18.89, .31, .91),
    ('thicket', -1.08, 21.11, -1.06, .91),
    ('rowan', -3.00, 35.69, .02, .74),
    ('elm', -26.84, -5.32, -2.53, .73),
    ('thorn', -4.46, -15.46, .18, .80),
    ('thicket', -2.89, -16.47, -.95, .93),
    ('oak', -52.94, -19.35, 2.77, 1.14),
    ('hazel', -20.03, 37.23, 2.85, .86),
    ('elm', 45.79, 37.73, 1.73, .93),
    ('sloe', 18.18, -5.30, .17, .81),
    ('oak', 82.21, -42.29, -.11, 1.12),
]


def walk_surface(ground, barriers, plants, routes=False):
    # Reserve an extra sample ring beyond the walking boundary. A 12.5 cm
    # pitch follows the relief under the 16 cm nine-point footprint.
    lower, upper = ((-118.,-323.),(42.,55.)) if routes else ((-49.,-28.),(25.,49.))
    if hasattr(ground, 'green'):
        from holding_green import LOWER, UPPER
        lower, upper = LOWER, UPPER
    if hasattr(ground,'manor'):
        from holding_manor_ground import UPPER
        upper = UPPER
    pitch = .125
    x, y = [np.arange(a, b + .5*pitch, pitch) for a, b in zip(lower, upper)]
    height = np.empty((len(y),len(x)),np.int32)
    for row in range(0,len(y),96):
        xx, yy = np.meshgrid(x, y[row:row+96])
        height[row:row+96] = np.rint(1000.*ground.height(xx, yy)).astype(np.int32)
    walls = np.asarray(barriers, float).reshape(-1, 4)
    if not (np.isfinite(walls).all() and (walls[:, :2] <= walls[:, 2:]).all()):
        raise ValueError('expected planar obstacle bounds')
    return dict(lower=lower, pitch=pitch, shape=[len(x), len(y)],
                height_mm=height.ravel().tolist(), barriers=walls.tolist(), plants=plants)


def planting(ground, directory, barriers):
    details = json.loads((directory/'trees/species.json').read_text(encoding='utf8'))
    radii = {row['id']: row['recipe']['radius'] for row in details['plants']}
    result = []
    stems = STEMS.copy()
    if hasattr(ground, 'green'):
        import holding_stems
        stems.extend(holding_stems.additional(ground, barriers))
    for species, x, y, turn, size in stems:
        if not (directory/'trees'/(species+'.treegen')).is_file():
            raise FileNotFoundError(species)
        r = radii[species] * size
        # Plant the collar below local grade across a slope.
        t = np.arange(12)*np.pi/6
        z = float(ground.height(x+r*np.cos(t), y+r*np.sin(t)).min())-.035
        result.append(dict(species=species, root=[x,y,z], angle=turn, scale=size))
        barriers.append([x-r,y-r,x+r,y+r])
    return result


def apertures(spec):
    """Importance-sampling planes at the middle of the actual reveals."""
    x0, y0, x1, y1 = spec.bounds
    holes = []
    for side, items in spec.holes.items():
        for _, a, b, lo, hi in items:
            mid, span = .5*(a+b), .5*(b-a)
            if side in 'SN':
                x, y, hx, hy = mid, (y0+.14 if side == 'S' else y1-.14), span, 0.
            else:
                x, y, hx, hy = (x0+.14 if side == 'W' else x1-.14), mid, 0., span
            holes.append([x, y, spec.z+.5*(lo+hi), hx, hy, .5*(hi-lo)])
    return holes


def exposure(site, layers, ground):
    zones = []
    def room(center,half,stops,openings,yaw=0.,ends=(0.,0.)):
        zones.append(dict(center=center,half=half,angle=float(np.radians(yaw)),stops=stops,
                          openings=openings,ends=ends))
    if 'buildings' in layers:
        from holding_buildings import layouts
        adaptation = [(3.40, (2.35,.67)), (4.28, (3.12,2.91)),
                      (3.81, (2.09,.14)), (5.36, (1.34,1.46))]
        for spec, (stops, ends) in zip(layouts(ground), adaptation, strict=True):
            x0,y0,x1,y1 = spec.bounds
            room([.5*(x0+x1), .5*(y0+y1), spec.z+1.72],
                 [.5*(x1-x0)-.29, .5*(y1-y0)-.27, 2.1], stops, apertures(spec), ends=ends)
    if 'east' in layers:
        import holding_east
        plot = ground.green.plots['E1']
        x,y,z = plot.centre
        room([x,y,z+1.72],[5.21,1.98,2.1],4.1,holding_east.apertures(plot),plot.yaw,(1.2,.72))
    if 'church' in layers:
        import holding_church
        from holding_routes import CHURCH_YAW
        from holding_church_envelope import east, nave
        from holding_church_openings import interior_bounds
        # A ray can cross several bays. Share the aperture set, and keep
        # all the way up to the boarded roof in the interior estimator.
        lights = holding_church.all_apertures()
        for center, half in interior_bounds(nave(0.), east(0.)):
            room(center, half, 4.8, lights, CHURCH_YAW)
    if 'oven' in layers:
        from holding_oven_ground import SITES
        x,y,z = SITES[ground.oven_trial]
        room([x,y,z+1.48],[3.27,3.02,1.83],1.18,[])
    if 'manor' in layers:
        import holding_manor
        plot = ground.manor
        x,y,z = plot.centre
        room([x,y,z+2.1],[14.,3.75,2.37],3.65,
             holding_manor.apertures(plot,ground.manor_blocked),plot.yaw,(1.1,1.18))
    site['interiors'] = zones
    if 'inside' in layers:
        from holding_inside import HEARTHS
        site['fires'] = [[x+.166,y-.158,z+.095,power] for x,y,z,key,power in HEARTHS if power]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory', type=Path)
    p.add_argument('--tag', default='village')
    layers = ('ground','yard','buildings','inside','cart','verge','trees','routes','church',
              'neighbours','margins','fittings','fields','oven','pond','baking','green',
              'east','east_inside','east_yard','east_flax','manor','hills','waysides','wear',
              'litter','eaves','flora','landscape')
    p.add_argument('--block-manor-east',action='store_true')
    p.add_argument('--patches',type=int,default=8000)
    p.add_argument('--waysides',type=int,default=20000)
    p.add_argument('--grazing',type=int,default=3360)
    p.add_argument('--pasture',type=int,default=22000)
    p.add_argument('--banks',type=int,default=4100)
    p.add_argument('--oven-site',choices=('controlled','common'),default='common')
    p.add_argument('--layers', nargs='+', choices=layers, default=layers)
    p.add_argument('--blend', action='store_true')
    args = p.parse_args(sys.argv[1:])
    destination = args.directory.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    path = destination/args.tag
    scene = bench.reset()
    clock = time.monotonic()
    ground = Ground()
    if {'church','margins','fields','oven','pond','green','waysides'}.intersection(args.layers) and 'routes' not in args.layers:
        raise ValueError('the church, margins and fields require the route grading')
    if 'fittings' in args.layers and 'church' not in args.layers:
        raise ValueError('church fittings require the church')
    if {'east','manor'}.intersection(args.layers) and 'green' not in args.layers:
        raise ValueError('East Row and North Manor require the tracks across the green')
    if {'east_inside','east_yard','east_flax'}.intersection(args.layers) and 'east' not in args.layers:
        raise ValueError('East Row furnishings require the house')
    if 'routes' in args.layers:
        import holding_routes
        ground = holding_routes.apply(ground)
    if 'fields' in args.layers:
        import holding_fields
        ground = holding_fields.apply(ground)
    if 'oven' in args.layers:
        import holding_oven_ground
        ground = holding_oven_ground.apply(ground,args.oven_site)
    if 'green' in args.layers:
        import holding_green
        ground = holding_green.apply(ground, sites=('E1',) if 'east' in args.layers else ())
    if 'manor' in args.layers:
        import holding_manor_ground
        ground = holding_manor_ground.apply(ground,blocked=args.block_manor_east)
    if 'wear' in args.layers:
        import holding_loam
        holding_loam.finish(ground)
    walls = []
    if 'ground' not in args.layers:
        raise ValueError('terrain required')
    if 'routes' in args.layers:
        walls.extend(ground.boundary())
    for layer in ('buildings','east','east_inside','east_yard','east_flax','manor',
                  'church','fittings','yard','inside','neighbours','cart','verge',
                  'margins','fields','oven','pond','baking'):
        if layer in args.layers:
            module = __import__('holding_'+layer)
            options = dict(blocked=ground.manor_blocked) if layer=='manor' else {}
            walls.extend(module.make(ground,**options))
            print('Built', layer, len(walls), 'colliders at', round(time.monotonic()-clock, 1), flush=True)
    if 'verge' in args.layers:
        import holding_relief
        tread = holding_relief.samples(ground)
    plants = planting(ground, destination, walls) if 'trees' in args.layers else []
    if plants and 'litter' in args.layers:
        import holding_litter
        holding_litter.seat(ground, plants, destination)
        holding_litter.tone(ground, plants)
        walls.extend(holding_litter.make(ground, plants))
    eaves = {'buildings', 'eaves'}.issubset(args.layers)
    if eaves:
        import holding_eaves
        holding_ground_detail.splash(ground, holding_eaves.drift)
    # Plants are conditional on the solid placements. Only their actual
    # root collars modify the mixture of exposed turf and loose soil.
    terrain = ground
    if 'hills' in args.layers:
        import holding_wolds
        terrain = holding_wolds.Hills(ground)
    frontage = {'waysides','green'}.issubset(args.layers) and args.waysides
    grazing = frontage and args.grazing > 0
    wet_bank = {'pond','fields'}.issubset(args.layers)
    if grazing or wet_bank:
        import holding_grazing
        # Keep local surface finishes out of the habitat search.
        if terrain is ground:
            terrain = holding_grazing.material_view(ground)
    if grazing:
        rick = holding_grazing.scuff(terrain)
    if wet_bank:
        import holding_pond_edge
        holding_pond_edge.stain(terrain)
        holding_pond_edge.make(ground)
    terrain.make()
    dale = bool(plants) and {'fields', 'hills'}.issubset(args.layers)
    if dale:
        import holding_dale
    patches = {}
    if 'fields' in args.layers and args.patches:
        patches = holding_fields.patch_library(ground, args.patches)
    if 'waysides' in args.layers and args.waysides:
        import holding_local_growth
        roots = list(holding_dale.root_bounds(destination)) if dale else []
        nearby = holding_local_growth.library(ground, walls, args.waysides, reserved=roots)
        if patches.keys() & nearby.keys():
            raise ValueError('field and wayside prototypes require distinct names')
        patches.update(nearby)
    if eaves:
        holding_eaves.add(ground, walls, patches)
    if grazing:
        holding_grazing.add(ground, walls, patches, args.grazing, rick=rick)
    if frontage and args.pasture > 0:
        import holding_pasture
        holding_pasture.add(ground, walls, patches, args.pasture, rick='neighbours' in args.layers)
    if 'margins' in args.layers and args.banks > 0:
        import holding_banks
        holding_banks.add(ground, walls, patches, args.banks)
    if dale:
        # The dale groups use both surveyed surfaces. They follow the bank
        # pass so the original placement choices and tree order are stable.
        holding_dale.add(ground, terrain, destination, walls, plants)
    if 'verge' in args.layers:
        holding_relief.add(ground, patches, tread)
    if wet_bank and 'margins' in args.layers and args.banks > 0:
        import holding_bank_turf
        holding_bank_turf.add(ground, walls, patches, round(
            holding_bank_turf.COUNT*args.banks/holding_banks.COUNT))
    if wet_bank:
        import holding_shingle
        holding_shingle.add(ground, patches)
    if {'flora', 'trees', 'fields', 'green', 'manor'}.issubset(args.layers):
        import holding_flora
        holding_flora.add(ground, destination, walls, patches)
    if {'landscape', 'fields', 'hills'}.issubset(args.layers) and args.patches:
        import holding_dale_growth
        holding_dale_growth.add(ground, plants, patches)
    if {'routes', 'verge'}.issubset(args.layers):
        import holding_road_detail
        holding_road_detail.add(ground, patches)

    x, y = 6.88, 6.42
    eye = [x, y, float(ground.height(x, y)) + 1.60]
    aim = [-5.7, 11.42, 1.37]
    data = bench.setup_view(eye, aim, 78., SUN)
    scene.camera.data.clip_end = 10000
    scene.render.resolution_x, scene.render.resolution_y = 1600, 900
    data['track'] = dict(eye_end=[-4.48,10.95,float(ground.height(-4.48,10.95))+1.60],
                         aim_end=[-7.24,13.20,1.42],light_delta=[0.,0.,0.],power_end=1.)
    if args.blend:
        bpy.ops.wm.save_as_mainfile(filepath=str(path.with_suffix('.blend')), compress=True)
    import holding_endgrain
    import holding_charts
    holding_endgrain.CHARTS.clear()
    holding_charts.CORNERS.clear()
    bench.export(path, data, seam=holding_charts.seam)
    holding_ground_detail.apply(path, data, terrain)
    if {'landscape','fields'}.issubset(args.layers):
        import holding_landscape
        holding_landscape.write(path, data, ground.dtm)
    finishes = {}
    if {'buildings','east','church','manor'}.intersection(args.layers):
        import holding_buildings
        holding_buildings.pack(path, data)
        finishes.update(holding_buildings.MATERIALS)
    if 'church' in args.layers:
        import holding_church
        holding_church.pack(path,data)
        finishes.update(holding_church.MATERIALS)
    holding_materials.pack(path, data, finishes)
    data['site'] = walk_surface(ground, walls, plants,'routes' in args.layers)
    data['site']['patches'] = patches
    if 'yard' in args.layers:
        from holding_yard_gate import opening
        data['site']['gate'] = opening(ground)
    if {'baking','oven'}.issubset(args.layers):
        import holding_baking
        from holding_oven_ground import SITES
        frames = holding_baking.carry_frames(ground)
        x,y,z = SITES[ground.oven_trial]
        # Both work tops face west. Match the sculpted underside to
        # the clear portion of the north serving board at the oven.
        data['site']['trough'] = dict(
            parts=frames['parts'],
            origin=[row[3] for row in frames['world_from_trough'][:3]],
            counter=[x-2.823,y+1.96,z+.878],
            reach=holding_baking.STANDOFF,
            worktop=holding_baking.HEIGHT,
            forward=frames['forward'], lift=frames['lift'],
            half_width=frames['half_width'], half_depth=frames['half_depth'],
            height=frames['height'])
    exposure(data['site'],args.layers,ground)
    path.with_suffix('.json').write_text(json.dumps(data, separators=(',',':'), allow_nan=False)+'\n', encoding='utf8')
    print('HOLDING', len(walls), 'collision rectangles', len(plants), 'TreeGen instances',
          len(data['parts']), 'mesh groups', 'elapsed', round(time.monotonic()-clock, 1), flush=True)


if __name__ == '__main__':
    main()
