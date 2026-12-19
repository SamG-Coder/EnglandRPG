"""Single-opening motion and material study for BlenderCLI and native Vulkan.

The optical rig is conjectural and excluded from production. Read the reference
notes in docs/engineering/aperture before changing dimensions or light levels.
"""
import argparse
import json
from math import ceil, radians, tan
from pathlib import Path
import sys

import bpy
import bl_shape as shape
from mathutils import Matrix, Vector
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench
from aperture_board import worktop
from aperture_checks import check_sections
from aperture_shell import ground, rafters
from aperture_craft import Group, timber, tube, ring, noise, mix, colour, ramp, cos, sin

ORIGIN = [.242, -.198, 0.]
START = 21.
MOTION = dict(pivot=ORIGIN, axis=[0., 0., 1.], degrees=88., translation=[0., 0., 0.])
EYE = [-1.24, -2.52, 1.60]
AIM = [-.335, -.22, 1.228]
FOV = 69.
TRACK = dict(eye_end=[.365, -2.32, 1.60], aim_end=[-.186, -.303, 1.218],
             light_delta=[.315, 0., -.084], power_end=1.075)
PANEL = [[-.431, .54, 1.937], [.938, 0., 0.], [0., 0., 1.034], [32., 36., 42.]]
IRON = (.061, .052, .044)
AGED = (.166, .089, .041)
HONEY = (.304, .159, .072)
INNER = .024
OUTER = .138
X_LIMITS = (-.638, .238)
Z_LIMITS = (1.121, 1.890)
DETAILS = {
    # Independent lens positions for inspecting corners hidden during the walk.
    # Phase, eye, target, horizontal field of view.
    "roof": (.71, (-1.405, -1.966, 1.60), (-.385, -.453, 2.482), 68),
    "ground": (1., (.96, -2.57, 1.60), (.36, -1.20, .09), 71),
    "under": (.92, (.89, -2.19, .442), (-.393, -.55, .377), 68),
    "rear": (.96, (-.607, -1.418, 1.60), (.343, -.621, 1.48), 52),
    "face": (.56, (1.19, -1.272, 1.60), (.137, -.531, 1.473), 58),
    "board": (.79, (-.833, -1.250, 1.374), (-.553, -.682, .911), 65),
}


def point(x, y, z):
    return np.broadcast_arrays(np.asarray(x), np.asarray(y), np.asarray(z))


def plaster(g, x0, x1, z0, z1, seed, *, side=False, distant=False):
    """Keyed daub on the camera side of a light-tight optical enclosure."""
    density = 14 if distant else 58
    x, z = np.meshgrid(np.linspace(x0, x1, ceil((x1-x0)*density)+1),
                       np.linspace(z0, z1, ceil((z1-z0)*density)+1))
    coarse = noise(x*3.7, z*4.5, seed)
    dab = noise(x*13, z*22, seed+1)
    grain = noise(x*93, z*99, seed+2)
    wipe = noise(x*4., z*44+x*6+coarse*2, seed+7)
    # The surviving skim has a chipped, rolled back edge at head-and-shoulder height.
    old = ramp(.45*coarse+.32*dab+.26*grain+.08*wipe, .27, .50)
    hollow = (x+.8)**2+.2*(z-1.35)**2
    loss = np.maximum(old*.65, ramp(.7*old-hollow+.23*dab, .03, .34))
    eroded = .005*loss
    y = -.020-.008*coarse-.0032*dab-.0018*grain-.0016*wipe+eroded
    grime = .29*ramp(z, 1.66, 2.5)+.24*ramp(z, .97, .26)
    tint = mix([.627, .561, .440], [.342, .237, .151], loss*.76)
    rgb = colour(tint, 1.+.051*grain+.070*dab+.092*coarse+.038*wipe-grime)
    if not side:
        # Discontinuous shrinkage along the exposed stud and the foot of the
        # daub, with a rolled repair across the patch beside the sill.
        seam = np.minimum(x-x0, x1-x)
        border = ramp(seam+.024*dab+.007*grain, .121, .023)
        strike = ramp(z+.031*coarse+.037*grain, .843, .464)
        lip = z-1.16+.076*dab+.032*grain-.212*(x+.764)
        run = ramp(abs(x+.91), .48, .13)*ramp(abs(lip), .326, .146)
        flake = ramp(lip+.136*coarse, -.036, .038)*run
        y += .008*border+.004*strike-.009*flake+.0024*noise(x*42, z*53, 5+seed)
        rgb = colour(rgb, 1.-.202*border-.119*strike+.123*flake)
    xyz = np.stack((x, y, z), axis=-1)
    if side:
        # The rear partitions are scenery limits for the test, without openings.
        if side == 'left':
            xyz[:, :, [0, 1]] = xyz[:, :, [1, 0]]
            xyz[:, :, 0] = -2.055-xyz[:, :, 0]
        elif side == 'right':
            xyz, rgb, grain = xyz[:, ::-1], rgb[:, ::-1], grain[:, ::-1]
            xyz[:, :, [0, 1]] = xyz[:, :, [1, 0]]
            xyz[:, :, 0] += 2.055
        else:
            xyz, rgb, grain = xyz[:, ::-1], rgb[:, ::-1], grain[:, ::-1]
            xyz[:, :, 1] = -4.40-xyz[:, :, 1]
    g.grid(xyz, rgb, .005, .81+.055*grain)


def walls():
    # The opaque layer overlaps the reveal. A single panel with the middle
    # face removed prevents ambiguous hits from coplanar overlapping quads.
    g = Group("Envelope | light stops and exposed reveals")
    def plane(xs, zs, y):
        a, b = np.meshgrid(xs, zs)
        g.grid(np.stack(point(a, y, b), axis=-1), [.43, .37, .295])
    for y in (INNER, OUTER):
        plane((-2.33, *X_LIMITS, 2.33), (-.21, *Z_LIMITS, 4.36), y)
        g.faces[-1] = np.delete(g.faces[-1], 4, axis=0)
    # Thin backing behind chalk.
    plane((-2.09, 2.09), (-.14, .42), -.04)
    g.object()
    g = Group("Walls | worn pale skim on daub")
    plaster(g, -2.08, -.693, .382, 2.212, 61)
    plaster(g, .294, 2.08, .382, 2.212, 48)
    plaster(g, -.683, .289, .382, 1.118, 102)
    plaster(g, -.683, .289, 1.904, 2.232, 49)
    plaster(g, -4.41, .09, -.06, 4.20, 19, side='left', distant=True)
    plaster(g, -4.41, .09, -.06, 4.20, 27, side='right', distant=True)
    plaster(g, -2.15, 2.15, -.06, 4.22, 80, side='back', distant=True)
    g.object()
    plinth()
    ground()


def plinth():
    g = Group("Plinth | chalk blocks and sandstone packing")
    rng = np.random.default_rng(140)
    for j in range(3):
        z = .062+j*.121
        x = -2.21
        i = 0
        while x < 2.09:
            w = rng.uniform(.137, .297)
            key = 87*j+i
            pale = [.56, .494, .363] if key % 9 else [.37, .241, .15]
            timber(g, (x, -.041, z), (x+w, -.043+rng.uniform(-.019, .019), z+.008*sin(key)),
                   .181, .124+rng.uniform(-.012, .009), key, cuts=(7, 4, 4), stone=True,
                   tint=colour(pale, rng.uniform(.74, 1.02)), wander=.016, bevel=.033)
            x += w-.001
            i += 1
    g.object()


def frame():
    g = Group("Opening | hewn jambs, lintel and sill")
    for i, x in enumerate([-.671, .271]):
        timber(g, (x, -.004, .479), (x, -.004, 2.079), .122, .200, 18+i, knot=True,
               bevel=.0075, cuts=(74, 14, 9), tint=AGED, weather=.21)
    for i, z in enumerate([1.099, 1.916]):
        timber(g, (-.613, -.003, z), (.213, -.003, z), .207, .112, 54+i,
               bevel=.007, cuts=(52, 19, 11), tint=AGED, weather=.33)
    for i, x in enumerate([-.669, .264]):
        for j, z in enumerate([1.094, 1.921]):
            tube(g, (x, -.089, z), (x, -.116, z), .013, (.273, .154, .074),
                 sides=11, key=7*i+39*j)
    timber(g, (-.252, -.071, 1.136), (-.246, -.069, 1.875), .047, .068, 41,
           bevel=.010, tint=AGED, weather=.51, wander=.0019, cuts=(39, 6, 7))
    for i, z in enumerate([1.170, 1.844]):
        timber(g, (-.252+.006*i, -.067, z-.022), (-.252+.006*i, -.067, z+.022),
               .061, .078, 223+i, bevel=.007, tint=AGED, cuts=(4, 4, 3))
    # Rebate against the inner leaf. Leave clearance for quirk and clench ends.
    for i, x in enumerate([-.623, .224]):
        timber(g, (x, -.111, 1.136), (x, -.111, 1.872), .027, .020, 17+i,
               bevel=.003, tint=AGED, wander=.0005, cuts=(23, 3, 4))
    for i, z in enumerate([1.145, 1.870]):
        timber(g, (-.61, -.111, z), (.211, -.111, z), .020, .019, 47+i,
               bevel=.003, tint=AGED, wander=.0005, cuts=(26, 3, 4))
    g.object()
    g = Group("Frame | sleeper, edge posts and braces")
    timber(g, (-2.065, -.05, .415), (2.065, -.05, .424), .185, .149, 61,
           bevel=.015, cuts=(104, 9, 9), wander=.007, tint=AGED, weather=.24)
    for i, x in enumerate([-1.627, 1.571]):
        timber(g, (x, -.065, .486), (x+.024, -.064, 2.062), .137, .196, 154+i,
               bevel=.012, tint=AGED, knot=True, wander=.006, cuts=(55, 8, 9))
        j = 1-2*i
        timber(g, (x+j*.077, -.053, 1.424), (x+j*.691, -.053, 2.066), .088, .112, 195+i,
               udir=(0, 1, 0), tint=AGED, wander=.002, cuts=(27, 5, 6))
    g.object()


def shutter():
    # Model closed first. The union is rotated as one piece about the centre
    # line of the iron pins and exported at the precisely measured start angle.
    g = Group("Pintles | fixed eye supports")
    for i, z in enumerate([1.277, 1.733]):
        tube(g, (.262, -.083, z-.036), (.242, -.204, z-.036), .010, IRON, key=i, forged=True)
        tube(g, (.242, -.198, z-.041), (.242, -.198, z+.044), .0068, IRON, key=i, forged=True)
        tube(g, (.242, -.198, z-.026), (.242, -.198, z-.0215), .011, IRON, key=i, forged=True)
        tube(g, (.262, -.105, z-.036), (.262, -.111, z-.036), .019, IRON,
             key=13+i, forged=True, sides=9)
    g.object()
    g = Group("Shutter | three boards, ledges and wrought straps")
    edges = [-.642, -.35, -.041, .224]
    for i, (x0, x1) in enumerate(zip(edges, edges[1:])):
        x = .5*(x0+x1)
        timber(g, (x, -.14, 1.124), (x, -.14, 1.887), x1-x0-.003, .03, 95+i,
               tint=colour(HONEY, .72+i*.07), weather=.19, bevel=.0034, wander=.0007,
               cuts=(75, 54, 4), knot=i != 1, outside=True)
    for i, z in enumerate([1.277, 1.733]):
        timber(g, (-.605, -.172, z), (.191, -.172, z), .035, .084, 29+i,
               bevel=.004, cuts=(46, 5, 12), wander=.0006, tint=AGED, weather=.18)
        ring(g, np.array([.242, -.198, z]), (0, 0, 1), .013, .042, .0084, IRON, 24)
        timber(g, (-.304, -.192, z), (.2331, -.192, z), .005, .032, 326+i,
               cuts=(28, 3, 5), tint=IRON, bevel=.001, weather=0, wander=.00025)
        tube(g, (-.304, -.191, z), (-.304, -.196, z), .024, IRON, forged=True)
        for j, x in enumerate([-.536, -.305, -.154, .049, .162]):
            tube(g, (x, -.188, z), (x, -.202, z+.0006), .008, IRON, end=.006, key=j,
                 forged=True, sides=8)
            # Turn the nail over the fibres of the far face.
            tube(g, (x, -.130, z), (x, -.122, z), .0029, IRON,
                 forged=True, sides=6, key=31+j)
            tube(g, (x, -.122, z), (x+.014*cos(j), -.128, z+.014*sin(j)),
                 .0026, IRON, forged=True, end=.0016, sides=6, key=11+j)
    # A short iron staple that doubles as a pull.
    for z in [1.452, 1.545]:
        tube(g, (-.567, -.145, z), (-.567, -.204, z),
             .006, IRON, forged=True)
        tube(g, (-.567, -.152, z), (-.567, -.159, z), .014, IRON, forged=True)
    tube(g, (-.567, -.204, 1.452), (-.567, -.204, 1.545), .0065, IRON,
         forged=True, bend=(-.003, -.012, 0))
    obj = g.object()
    # A meaningful local pivot makes the saved leaf directly editable in Blender.
    obj.data.transform(Matrix.Translation(-Vector(ORIGIN)))
    obj.location = ORIGIN
    obj.rotation_euler.z = radians(START)
    return obj


TOP = .814


def board():
    g = Group("Working board | three lengths and two trestles")
    for i, x in enumerate([-1.195, .302]):
        timber(g, (x, -.96, .723), (x, -.285, .723), .111, .085, 227+i,
               bevel=.009, cuts=(20, 6, 4), weather=.32)
        for j in range(2):
            y = -.304-j*.636
            timber(g, (x+(.5-i)*.093, y, -.014), (x, y-.061*(1-2*j), .701), .07, .081,
                   105+i*8+j, tint=AGED, bevel=.009, cuts=(22, 6, 5), wander=.003)
            tube(g, (x-.056, y-.061*(1-2*j), .703), (x+.062, y-.061*(1-2*j), .703),
                 .011, HONEY)
        timber(g, (x+(.5-i)*.062, -.937, .255), (x+(.5-i)*.062, -.31, .255), .052, .071,
               62+i, tint=AGED, cuts=(11, 4, 4))
    for i in range(3):
        y = -.394-.226*i
        timber(g, (-1.402+i*.005, y, TOP-.025), (.507+i*.002, y, TOP-.025), .222, .050, 26+i,
               tint=colour([.30, .166, .072], 1-.05*i), weather=.24, knot=True, bevel=.005,
               cuts=(133, 31, 5), wander=.0008, tabletop=True)
    return g.object()


def build():
    scene = bench.reset()
    walls()
    rafters()
    frame()
    leaf = shutter()
    worktop(TOP, board())
    data = bench.setup_view(EYE, AIM, FOV, PANEL)
    data["track"] = TRACK
    # Native sampling hint in the emitter's U,V basis. The stops remain
    # ordinary geometry. Both the source and all visibility tests are intact.
    bounds = (X_LIMITS, (INNER, OUTER), Z_LIMITS)
    data["portal"] = dict(center=[round(.5*(a+b), 6) for a, b in bounds],
                          half_size=[round(.5*(b-a), 6) for a, b in (X_LIMITS, Z_LIMITS)],
                          thickness=round(OUTER-INNER, 6))
    scene.cycles.blur_glossy = 0
    scene.cycles.transmission_bounces = 16
    scene.camera.data.sensor_fit = 'HORIZONTAL'
    scene.render.resolution_x = scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    bpy.context.view_layer.update()
    return scene, data, leaf


def pose(scene, leaf, t):
    def lerp(a, b):
        return Vector(a).lerp(Vector(b), t)
    eye = lerp(EYE, TRACK["eye_end"])
    aim = lerp(AIM, TRACK["aim_end"])
    scene.camera.location = eye
    scene.camera.rotation_euler = (aim-eye).to_track_quat('-Z', 'Y').to_euler()
    leaf.rotation_euler.z = radians(START+t*MOTION["degrees"])
    emitter = scene.objects['Emitter']
    emitter.location = Vector(TRACK['light_delta'])*t
    light = next(n for n in emitter.active_material.node_tree.nodes if n.type == 'EMISSION')
    light.inputs["Strength"].default_value = 1+t*(TRACK['power_end']-1)
    bpy.context.view_layer.update()


def sweep(leaf):
    obstacles = [o.name for o in bpy.context.scene.objects if o.type == 'MESH' and o != leaf]
    return shape.command('shape', 'sweep', {'moving': [leaf.name], 'obstacles': obstacles, 'axis': [0, 0, 1],
                                  'pivot': ORIGIN, 'angles': [float(a) for a in
                                  np.linspace(-START, MOTION['degrees'], 110)], 'minimum': .00035})


def blackout(scene, leaf, where, tag):
    """After normal renders, cap only the missing face. Leave the lamp live."""
    g = Group("Temporary seal | diagnostic only")
    x, z = np.meshgrid(X_LIMITS, Z_LIMITS)
    g.grid(np.stack(point(x, OUTER, z), axis=-1), [.43, .37, .295])
    cap = g.object()
    scene.cycles.samples = 96
    scene.render.resolution_x = scene.render.resolution_y = 224
    scene.render.image_settings.file_format = 'OPEN_EXR'
    scene.render.image_settings.color_depth = '32'
    scene.camera.data.lens = .5*scene.camera.data.sensor_width/tan(.5*radians(FOV))
    results = {}
    for t in [0., .5, 1.]:
        pose(scene, leaf, t)
        scene.render.filepath = str(where/(tag+"-seal-"+f"{round(t*1000):04}.exr"))
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(scene.render.filepath, check_existing=False)
        raw = np.empty((img.size[0]*img.size[1], 4), dtype=np.float32)
        img.pixels.foreach_get(raw.ravel())
        results[t] = dict(maximum=float(np.abs(raw[:, :3]).max()),
                          nonzero=int(np.count_nonzero(raw[:, :3].any(axis=-1))))
        if results[t]["nonzero"]:
            print("SEAL HITS", [(int(n%224), int(n//224)) for n in
                                np.flatnonzero(raw[:, :3].any(axis=-1))[:8]])
    bpy.data.objects.remove(cap, do_unlink=True)
    print("APERTURE SEALED", results)
    if any(r["nonzero"] for r in results.values()):
        raise ValueError("Illumination remains with aperture sealed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--tag', default='aperture')
    parser.add_argument('--render-dir', type=Path)
    parser.add_argument('--size', type=int, default=512)
    parser.add_argument('--samples', type=int, default=0)
    parser.add_argument('--phases', type=float, nargs='+', default=[0., .5, 1.])
    parser.add_argument('--inspect', nargs='*', choices=DETAILS,
                        help='render additional views instead of the track. No names selects all')
    parser.add_argument('--seed', type=int, default=37)
    parser.add_argument('--cpu', action='store_true')
    parser.add_argument('--exposure', type=float, default=.65)
    parser.add_argument('--preview', action='store_true', help='skip saving source and exported model')
    parser.add_argument('--check', action='store_true', help='test intermediate shutter clearances')
    parser.add_argument('--blackout', action='store_true', help='also test for light leaks after rendering')
    parser.add_argument('--no-bump-correction', action='store_true',
                        help='diagnostic Cycles comparison with uncorrected glossy normals')
    parser.add_argument('--knife-crop', action='store_true',
                        help='restrict sampling to the phase zero knife region for diagnosis')
    args = parser.parse_args()
    if args.size <= 0 or args.samples < 0:
        parser.error("Positive image dimensions and non-negative sample count required")
    if any(not 0. <= t <= 1. for t in args.phases):
        parser.error("Phase must lie in [0,1]")
    if args.blackout and not args.samples:
        parser.error("--blackout requires --samples")
    if (args.no_bump_correction or args.knife_crop) and not args.preview:
        parser.error("Use --preview for diagnostic settings to preserve the base scene")
    folder = args.directory.resolve()
    folder.mkdir(exist_ok=True, parents=True)
    where = args.render_dir.resolve() if args.render_dir else folder
    where.mkdir(exist_ok=True, parents=True)
    scene, data, leaf = build()
    if args.no_bump_correction:
        # All reflecting assemblies share this material. Change the flag before
        # the first Cycles synchronization, even when rendering only a border.
        mat = leaf.active_material
        mat.cycles.use_bump_map_correction = False
        mat.update_tag()
        mat.node_tree.update_tag()
    if args.knife_crop:
        scene.render.use_border = True
        scene.render.use_crop_to_border = False
        scene.render.border_min_x = 216/512
        scene.render.border_max_x = 277/512
        scene.render.border_min_y = (512-364)/512
        scene.render.border_max_y = (512-345)/512
    path = folder / args.tag
    if args.check:
        check_sections(scene, where/(args.tag+"-sections.json"))
        checks = sweep(leaf)
        (where/'sweep.json').write_text(json.dumps(checks, indent=2)+'\n')
        print("SHUTTER SWEEP", checks['ok'], "failures", checks['failures'], checks['contacts'][:2])
        if not checks['ok']:
            raise ValueError("Shutter clearance failed")
    if not args.preview:
        bench.export(path, data)
        part = next(p for p in data["parts"] if p["name"] == leaf.name)
        part["motion"] = MOTION
        path.with_suffix('.json').write_text(json.dumps(data, indent=2)+'\n', encoding='utf8')
        bpy.context.preferences.filepaths.save_version = 0
        bpy.context.preferences.filepaths.file_preview_type = 'NONE'
        bpy.ops.wm.save_as_mainfile(filepath=str(path)+'.blend', compress=True)
    if args.samples:
        if args.inspect is None:
            for t in args.phases:
                pose(scene, leaf, t)
                bench.cycles(scene, args, where / (args.tag+"-"+f"{round(t*1000):04}"))
        else:
            for label in args.inspect or DETAILS:
                t, eye, aim, fov = DETAILS[label]
                pose(scene, leaf, t)
                cam = scene.camera
                cam.location = Vector(eye)
                cam.rotation_euler = (Vector(aim)-Vector(eye)).to_track_quat('-Z', 'Y').to_euler()
                cam.data.lens = .5*cam.data.sensor_width/tan(.5*radians(fov))
                bench.cycles(scene, args, where / (args.tag+"-"+label))
        if args.blackout:
            scene.render.use_border = False
            blackout(scene, leaf, where, args.tag)


if __name__ == '__main__':
    main()
