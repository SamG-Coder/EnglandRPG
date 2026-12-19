"""Build one controlled optical experiment in BlenderCLI.

Geometry is in metres. The rig is deliberately independent of the game assets.
Run 'blender.exe tools/blender/optics.py --help' for the individual cases.
"""

import argparse
import json
import math
from pathlib import Path
import sys

import _bl_cli
import bl_shape
import bmesh
import bpy
from mathutils import Vector
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench


WHITE = (1., 1., 1.)
LEAF = (.28, .64, .11)
TAU = .34
GLASS = 1.5
WATER = 4 / 3
SIGMA = (.20, .72, .98)
POLISH = (.18, .34, .54, .78)


def box(name, center, half):
    # Work at unit object scale so the volume shader's distance is in metres.
    bpy.ops.mesh.primitive_cube_add(size=2., calc_uvs=False, location=center)
    obj = bpy.context.object
    obj.name = name
    for vert in obj.data.vertices:
        vert.co = Vector([a * b for a, b in zip(vert.co, half)])
    obj.data.update()
    return obj


def sphere(name, center, radius, segments):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=segments // 2,
                                         radius=radius, calc_uvs=False, location=center)
    obj = bpy.context.object
    obj.name = name
    obj.data.polygons.foreach_set("use_smooth", np.ones(len(obj.data.polygons), bool))
    return obj


def new_material(obj, rgb, spec, roughness):
    """Write constant point data for compact smooth exports from bench.export."""
    obj["reflectance"] = list(rgb)
    obj["emitter"] = 0
    obj["roughness"] = roughness
    me = obj.data
    tint = me.color_attributes.new(name='surface', type='FLOAT_COLOR', domain='POINT')
    colors = np.tile(np.array([*rgb, spec], np.float32), (len(me.vertices), 1))
    tint.data.foreach_set("color", colors.ravel())
    mat = bpy.data.materials.new(obj.name)
    if mat.node_tree is None:
        mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    obj.data.materials.append(mat)

    def add(kind, x, y):
        node = tree.nodes.new("ShaderNode" + kind)
        node.location = x, y
        return node

    return add, tree.links.new, add('OutputMaterial', 520, 0)


def dielectric(obj, index=GLASS, surrounding=1., absorption=(0., 0., 0.)):
    """Smooth, closed boundary. Cycles uses a relative IOR, native uses absolute."""
    volume = bmesh.new()
    try:
        volume.from_mesh(obj.data)
        if volume.calc_volume(signed=True) <= 0 or any(
                not e.is_manifold or not e.is_contiguous for e in volume.edges):
            raise ValueError(obj.name + " must be one consistently oriented closed solid")
    finally:
        volume.free()
    obj["medium_ior"] = index
    obj["outside_ior"] = surrounding
    obj["extinction_per_m"] = list(absorption)
    add, connect, output = new_material(obj, absorption, 0., 0.)
    glass = add('BsdfGlass', 100, 100)
    glass.distribution = 'GGX'
    glass.inputs['IOR'].default_value = index / surrounding
    glass.inputs['Roughness'].default_value = 0.
    glass.inputs['Color'].default_value = (*WHITE, 1.)
    if abs(glass.inputs['IOR'].default_value - index / surrounding) > 1e-5:
        raise ValueError("Cycles clipped the requested relative index")
    connect(glass.outputs[0], output.inputs['Surface'])
    if max(absorption) > 0:
        # Cycles computes density * (1 - tint) in its absorption closure.
        volume = add("VolumeAbsorption", 100, -180)
        volume.inputs['Density'].default_value = 1.
        volume.inputs['Color'].default_value = (*[1 - v for v in absorption], 1.)
        connect(volume.outputs[0], output.inputs["Volume"])


def lobe(obj, tint, roughness, spec=0., transmission=0.):
    """A defined convex mixture, with no procedural variation or light baking."""
    add, connect, output = new_material(obj, tint, spec, roughness)
    diffuse = add('BsdfDiffuse', -440, 145)
    diffuse.inputs["Color"].default_value = (*tint, 1.)
    diffuse.inputs["Roughness"].default_value = 0.
    response = diffuse
    if transmission > 0:
        obj["transmission"] = transmission
        leaf = add('BsdfTranslucent', -440, -80)
        leaf.inputs["Color"].default_value = (*tint, 1.)
        mix = add('MixShader', -155, 80)
        mix.inputs[0].default_value = transmission
        connect(response.outputs[0], mix.inputs[1])
        connect(leaf.outputs[0], mix.inputs[2])
        response = mix
    if spec > 0:
        gloss = add('BsdfAnisotropic', -145, -120)
        gloss.distribution = 'GGX'
        gloss.inputs['Color'].default_value = (*WHITE, 1.)
        gloss.inputs['Roughness'].default_value = roughness
        mix = add('MixShader', 185, 100)
        mix.inputs[0].default_value = spec
        connect(response.outputs[0], mix.inputs[1])
        connect(gloss.outputs[0], mix.inputs[2])
        response = mix
    connect(response.outputs[0], output.inputs['Surface'])


def view(eye, aim, fov, panel, end=None):
    data = bench.setup_view(eye, aim, fov, panel)
    if end is not None:
        data["track"] = dict(eye_end=end, aim_end=aim, light_delta=(0., 0., 0.), power_end=1.)
    return data


def glass():
    """The displaced stripe edges test inversion, front reflection and caustics."""
    dielectric(sphere("Clear sphere", (0., 0., .345), .345, 160))
    bench.rect("Floor", (0., -.52, 0.), (1.70, 0., 0.), (0., 1.29, 0.),
               (.206, .192, .163))
    edges = [-1.7, -.835, -.747, -.386, -.309, -.172, .135, .222, .294, .618, .677, 1.7]
    blue = (.031, .103, .148)
    rust = (.454, .092, .047)
    linen = (.69, .629, .474)
    ebony = (.028, .022, .024)
    brass = (.62, .329, .079)
    palette = [blue, brass, blue, linen, ebony, rust, brass, linen, blue, ebony, linen]
    for i, (lo, hi, tint) in enumerate(zip(edges, edges[1:], palette)):
        bench.rect(f"Ruler {i + 1:02d}", ((lo + hi) / 2, .77, .9),
                   ((hi - lo) / 2, 0., 0.), (0., 0., .9), tint)
    for i, height in enumerate([.224, .239, .517]):
        bench.rect(f"Register {i + 1}", (0., .768, height),
                   (1.66, 0., 0.), (0., 0., .0045 if i else .010),
                   ebony if i != 1 else linen)
    bench.rect("Return card", (1.245, -.25, .72), (0., .79, 0.),
               (0., 0., .71), (.68, .66, .649))
    return view((-.45, -1.92, .606), (0., 0., .34), 29.,
                ((-.56, -.34, 1.34), (.28, -.43, 0.), (-.225, -.147, -.273), (6.4,)*3),
                (.45, -1.92, .606))


def ggx():
    """Rows read left to right from the lower pair to the upper pair."""
    for i, roughness in enumerate(POLISH):
        x = -.287 if i % 2 == 0 else .287
        y, z = (-.265, .225) if i < 2 else (.265, .660)
        ball = sphere(f"GGX roughness {roughness:.2f}", (x, y, z), .225, 112)
        lobe(ball, (.068, .125, .148), roughness, spec=.23)
    # A single strip for the stepped support avoids two coplanar undersides.
    section = [(-1.77, 0.), (0., 0.), (0., .435), (1.05, .435), (1.05, 1.72)]
    points = [(x, y, z) for y, z in section for x in (-2.15, 2.15)]
    panels = [(i, i+1, i+3, i+2) for i in range(0, len(points)-2, 2)]
    bench.material(bench.mesh("Steps", points, panels), (.157, .144, .12))
    bench.rect("Return card", (1.32, -.51, .85), (0., .49, 0.),
               (0., 0., .82), (.66, .684, .695))
    return view((-.545, -2.75, 1.04), (0., 0., .435), 29.,
                ((-.53, -.62, 1.67), (.255, -.195, 0.), (-.24, -.315, -.27),
                 (8.7,)*3), (.86, -2.75, 1.04))


def grazing():
    """Pure white GGX coupon. No second reflecting surface."""
    points = [(-4., -2., 0.), (4., -2., 0.), (4., 12., 0.), (-4., 12., 0.)]
    lobe(bench.mesh("Single scatter", points, [(0, 1, 2, 3)]), WHITE, .8, spec=1.)
    return view((0., -1.5, .205), (0., 0., 0.), 6.5,
                ((0., 1.5, .36), (.37, 0., 0.), (0., -.0624, .26), (4.,)*3),
                (0., -1.5, 1.31))


def furnace():
    """Six touching strips beneath a finite, near-hemispherical white source."""
    bounds = [-.25, -.022, -.011, 0., .011, .022, .25]
    for i, (lo, hi) in enumerate(zip(bounds, bounds[1:])):
        points = [(lo, -.8, 0.), (hi, -.8, 0.), (hi, .8, 0.), (lo, .8, 0.)]
        if i == 0:
            bench.material(bench.mesh("Lambert", points, [(0, 1, 2, 3)]), WHITE)
        else:
            r = (*POLISH, 1.)[i-1]
            strip = bench.mesh(f"Single scatter {r:.2f}", points, [(0, 1, 2, 3)])
            lobe(strip, WHITE, r, spec=1.)
    return view((0., -1., .14), (0., 0., 0.), 6.,
                ((0., 0., 1.20), (256., 0., 0.), (0., -256., 0.), WHITE),
                (0., -.01, 1.))


def mirror():
    """A fixed polished test panel, a moving flag, and a light behind the flag."""
    # Panel is in x+y=0. The virtual camera is at (+2,0,0), looking along -X.
    def frame(lo, hi, height):
        return [(x, -x, z) for x, z in (
            (lo, -height), (hi, -height), (hi, height), (lo, height))]

    inner = frame(-.875, .465, .505)
    outer = frame(-.92, .485, .532)
    lobe(bench.mesh("Polished panel", inner, [(0, 1, 2, 3)]), WHITE, .10, spec=1.)
    edges = [(i, (i+1) % 4, 4+(i+1) % 4, i+4) for i in range(4)]
    bench.material(bench.mesh("Matte rim", outer+inner, edges), (.52, .225, .08))
    # The waist is rectangular for edge measurements. Unequal notches prevent
    # a symmetric silhouette from concealing a reflection or handedness bug.
    outline = [(-.192, -.415), (.192, -.415), (.192, .216), (.10, .216),
               (.10, .364), (.015, .448), (-.105, .448), (-.105, .314),
               (-.192, .314)]
    points = [(-1.56, .68+y, z) for y, z in outline]
    flag = bench.mesh("Moving flag", points, [tuple(range(len(points)))])
    bench.material(flag, (0., 0., 0.))
    flag["travel"] = (0., -1.36, 0.)
    eye = (0., -2., 0.)
    return view(eye, (0., 0., 0.), 41.,
                ((-2.14, 0., 0.), (0., 1.73, 0.), (0., 0., 1.64), (.78,)*3), eye)


def prism():
    # XY right triangle. With +Y incidence, the sloping rear surface turns
    # the chief ray towards +X by total internal reflection.
    triangle = [(-.5, 0.), (.5, 0.), (.5, 1.)]
    verts = [(x, y, z) for z in (-.355, .355) for x, y in triangle]
    faces = [(2, 1, 0), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)]
    dielectric(bench.mesh("Right angle prism", verts, faces))
    return view((0., -2., 0.), (0., 0., 0.), 33.,
                ((1.12, .5, 0.), (0., -.805, 0.), (0., 0., .64), (1.,)*3))


def slab(water=False):
    """Entry, unpolarised internal reflections, then return to the same medium."""
    shell = box("Glass", (0., .2, 0.), (.835, .2, .835))
    dielectric(shell, absorption=(0.,)*3 if water else SIGMA)
    if water:
        inside = box("Water", (0., .2, 0.), (.76, .142, .76))
        dielectric(inside, index=WATER, surrounding=GLASS)
    return view((0., -2., 0.), (0., .2, 0.), 29.,
                ((0., .52, 0.), (1.30, 0., 0.), (0., 0., 1.30), (1.,)*3),
                (.92, -2., 0.))


def blade(name, center, along, across, flip=False):
    """Two-sided idealised tissue coupon, no opacity map and no holes."""
    contour = []
    count = 38
    for i in range(2*count):
        t = 1. - abs(i / count - 1.)
        edge = (1 if i < count else -1) * math.sin(math.pi * t)**.82
        edge *= (1.11 - .22*t) * (.944 if i % 2 else 1.)
        contour.append((2*t - 1., edge))
    points = [Vector(center)]
    points.extend(Vector(center) + Vector(along)*t + Vector(across)*w for t, w in contour)
    fans = [(0, i+1, (i+1) % len(contour)+1) for i in range(len(contour))]
    if flip:
        fans = [f[::-1] for f in fans]
    obj = bench.mesh(name, points, fans)
    lobe(obj, LEAF, .5, transmission=TAU)


def leaf():
    blade("Near", (-.10, -.04, -.022), (.136, 0., .308), (.15, 0., -.066))
    blade("Far", (.10, .04, .022), (-.126, 0., .315), (.143, 0., .057), flip=True)
    return view((0., -1.70, 0.), (0., 0., 0.), 28.,
                ((0., .55, 0.), (.90, 0., 0.), (0., 0., .82), (.56,)*3))


def sheet():
    # Faces +Z. Front and rear cameras see identical foreshortening, vertically
    # mirrored, so swapping reflected and transmitted weights is measurable.
    blade("Single", (0., 0., 0.), (.30, 0., 0.), (0., -.183, 0.))
    return view((0., -1.50, .80), (0., 0., 0.), 23.,
                ((0., 0., .85), (.54, 0., 0.), (0., -.38, 0.), (5.40,)*3),
                (0., -1.50, -.80))


BUILDERS = {
    "glass": glass, "prism": prism, "slab": slab, "stack": lambda: slab(True),
    "ggx": ggx, "grazing": grazing, "sheet": sheet, "leaf": leaf, "mirror": mirror,
    "furnace": furnace,
}


def export(stem, data):
    bench.export(stem, data)
    path = stem.with_suffix(".bin")
    raw = bytearray(path.read_bytes())
    vertices = np.frombuffer(raw, dtype="<f4", count=data["vertices"] * 16).reshape(-1, 16)
    triangles = np.frombuffer(raw, dtype="<u4", offset=data["vertices"] * 64).reshape(-1, 3)
    first = 0
    for part in data["parts"]:
        obj = bpy.context.scene.objects[part["name"]]
        end = first + part["triangles"]
        if "travel" in obj:
            part["motion"] = dict(pivot=(0., 0., 0.), axis=(0., 0., 1.), degrees=0.,
                                  translation=list(obj["travel"]))
        if "medium_ior" in obj or "transmission" in obj:
            ids = np.unique(triangles[first:end])
            if "medium_ior" in obj:
                vertices[ids, 3] = vertices[ids, 7] = vertices[ids, 11] = 0.
                vertices[ids, 8:11] = obj["extinction_per_m"]
                vertices[ids, 14] = -2.
                vertices[ids, 15] = obj["medium_ior"]
            else:
                vertices[ids, 14] = -1.
                vertices[ids, 15] = obj["transmission"]
        first = end
    if first != len(triangles) or not np.isfinite(vertices).all():
        raise ValueError("invalid native payload")
    path.write_bytes(raw)
    stem.with_suffix(".json").write_text(json.dumps(data, indent=2)+"\n", encoding="utf8")


def audit(case):
    # Blender's intersection query includes exact point contacts. Allow
    # only the named touching surfaces, with separately tested pole height.
    contacts = []
    if case == "glass":
        contacts.append(("Clear sphere", "Floor", 0.))
    if case == "ggx":
        contacts.extend((f"GGX roughness {r:.2f}", "Steps", 0. if i < 2 else .435)
                        for i, r in enumerate(POLISH))
    bpy.context.view_layer.update()
    for name, _, z in contacts:
        obj = bpy.context.scene.objects[name]
        low = min((obj.matrix_world @ v.co).z for v in obj.data.vertices)
        if abs(low - z) > 1e-6:
            raise ValueError(name + " is not tangent to its support")
    pairs = [dict(pair=[a, b], mode="allow") for a, b, _ in contacts]
    report = bl_shape.command("shape", "audit", {"full": True, "check_pairs": pairs})
    if not report["ok"] or not report["coverage"]["all_meshes_checked"]:
        raise ValueError(json.dumps(report)[:2400])
    print("AUDIT", report["vertices"], "points", report["faces"], "faces",
          len(contacts), "tangent pole checks")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("case", choices=BUILDERS)
    p.add_argument("--out", type=Path, default=Path("out/optics"))
    p.add_argument("--size", type=int, default=384)
    p.add_argument("--samples", type=int, default=0)
    p.add_argument("--cpu", action="store_true")
    p.add_argument("--seed", type=int, default=37)
    p.add_argument("--phases", type=float, nargs="+", default=[0.])
    args = p.parse_args(sys.argv[1:])
    if not (16 <= args.size <= 4096 and 0 <= args.samples <= 65536):
        p.error("invalid resolution or sample count")
    if not all(0 <= t <= 1 and math.isclose(round(t*100), t*100) for t in args.phases):
        p.error("choose phases from 0 to 1 at percentage intervals")
    args.exposure = 0.
    args.out = args.out.resolve()
    args.out.mkdir(parents=True, exist_ok=True)
    scene = bench.reset()
    # BlenderCLI defaults to automatic GPU selection, even for Python files.
    # Let bench.cycles honour --cpu instead of overriding it in a render hook.
    _bl_cli.cycles("scene")
    scene.cycles.blur_glossy = 0.
    scene.cycles.transmission_bounces = 16
    scene.cycles.caustics_reflective = True
    scene.cycles.caustics_refractive = True
    scene.render.resolution_percentage = 100
    scene.render.resolution_x = scene.render.resolution_y = args.size
    data = BUILDERS[args.case]()
    if "track" not in data and args.phases != [0.]:
        p.error("fixed camera only")
    check = bl_shape.command("shape", "preflight", {})
    print("PREFLIGHT", json.dumps(check)[:460])
    audit(args.case)
    stem = args.out / args.case
    export(stem, data)
    bpy.ops.wm.save_as_mainfile(filepath=str(stem) + ".blend", compress=True)
    if not args.samples:
        return
    moving = [(obj, obj.location.copy(), Vector(obj["travel"]))
              for obj in scene.objects if "travel" in obj]
    for t in args.phases:
        for obj, base, translation in moving:
            obj.location = base+t*translation
        if moving:
            audit(args.case)
        for key in ("eye", "aim"):
            base = Vector(data[key])
            end = Vector(data.get("track", {}).get(key + "_end", base))
            if key == "eye":
                scene.camera.location = base.lerp(end, t)
            else:
                direction = base.lerp(end, t) - scene.camera.location
                scene.camera.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        print("PHASE", t)
        bench.cycles(scene, args, Path(str(stem) + f"-p{round(100*t):03d}"))
        target = "CPU" if args.cpu else "GPU"
        if scene.cycles.device != target:
            raise RuntimeError(f"expected Cycles {target}, got {scene.cycles.device}")


if __name__ == "__main__":
    main()
