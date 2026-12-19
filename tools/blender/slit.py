"""Occlusion and motion apparatus. Static (bind) export and three independent poses."""
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector, Matrix
from math import radians

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench

EYE = (-.86, -1.32, 1.35)
AIM = (-.08, 2.67, 1.32)
FOV = 57
LAMP = ((-.31, 4.56, 1.78), (1.10, 0, 0), (0, 0, .93), (8, 6.8, 5.2))
TRACK = dict(eye_end=(.91, -.73, 1.48), aim_end=(.11, 2.62, 1.34),
             light_delta=(.64, 0, -.24), power_end=.86)
PARTS = {
    "Shutter": dict(pivot=(1.34, 4.19, 0), axis=(0, 0, 1), degrees=84, translation=(0, 0, 0)),
    "Slider": dict(pivot=(0, 0, 0), axis=(0, 0, 1), degrees=0, translation=(1.14, -.15, 0)),
}


def block(name, centre, size, color):
    bpy.ops.mesh.primitive_cube_add(size=1, location=centre)
    obj = bpy.context.object
    obj.name = name
    obj.scale = size
    bench.material(obj, color)


def apparatus():
    neutral = (.58, .56, .51)
    dark = (.052, .042, .034)
    bench.rect("Floor", (0, 2, 0), (2.5, 0, 0), (0, 3, 0), neutral)
    bench.rect("Soffit", (0, 2, 3.1), (2.5, 0, 0), (0, -3, 0), neutral)
    bench.rect("Rear", (0, 5, 1.55), (2.5, 0, 0), (0, 0, 1.55), (.25, .26, .28))
    bench.rect("West", (-2.5, 2, 1.55), (0, 3, 0), (0, 0, 1.55), (.42, .098, .038))
    bench.rect("East", (2.5, 2, 1.55), (0, -3, 0), (0, 0, 1.55), (.064, .26, .39))
    block("Shutter", (.42, 4.19, 1.54), (1.84, .063, 3.06), (.20, .16, .115))
    block("Post", (-.075, .74, 1.55), (.153, .178, 3.10), dark)
    block("Needle", (.24, 1.06, 1.55), (.014, .024, 3.10), dark)
    block("Bench", (-.65, 2.48, .37), (1.32, 1.08, .74), (.47, .39, .28))
    block("Slider", (-.62, 1.57, .258), (.32, .31, .516), (.18, .32, .58))
    block("Block", (1.16, 1.83, .54), (.65, .81, 1.08), (.69, .68, .60))
    return bench.setup_view(EYE, AIM, FOV, LAMP)


def apply(t, scene, base):
    def lerp(a, b):
        return Vector(a).lerp(Vector(b), t)
    for name, spec in PARTS.items():
        pivot = Vector(spec["pivot"])
        matrix = (Matrix.Translation(pivot+Vector(spec["translation"])*t)
                  @ Matrix.Rotation(radians(t*spec["degrees"]), 4, Vector(spec["axis"]))
                  @ Matrix.Translation(-pivot))
        scene.objects[name].matrix_world = matrix@base[name]
    eye = lerp(EYE, TRACK["eye_end"])
    aim = lerp(AIM, TRACK["aim_end"])
    scene.camera.location = eye
    scene.camera.rotation_euler = (aim-eye).to_track_quat('-Z', 'Y').to_euler()
    panel = scene.objects["Emitter"]
    panel.location = Vector(TRACK["light_delta"])*t
    for node in panel.data.materials[0].node_tree.nodes:
        if node.type == 'EMISSION':
            node.inputs['Strength'].default_value = 1+t*(TRACK["power_end"]-1)
    bpy.context.view_layer.update()


if __name__ == '__main__':
    args = bench.arguments("slit")
    path = args.directory/args.tag
    scene = bench.reset()
    data = apparatus()
    bench.export(path, data)
    data["track"] = TRACK
    for part in data["parts"]:
        if part["name"] in PARTS:
            part["motion"] = PARTS[part["name"]]
    path.with_suffix('.json').write_text(json.dumps(data, indent=2)+'\n', encoding="utf8")
    scene.cycles.blur_glossy = 0.0
    scene.cycles.transmission_bounces = 16
    bpy.ops.wm.save_as_mainfile(filepath=str(path)+'.blend', compress=True)
    if args.samples:
        import _bl_cli
        _bl_cli.cycles("scene")
        base = {name: scene.objects[name].matrix_world.copy() for name in PARTS}
        for k in range(3):
            apply(k/2, scene, base)
            bench.cycles(scene, args, args.directory/f"slit-{k}")
