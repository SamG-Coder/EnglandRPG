"""Metre-scale joinery and native surface packing for the lighting room."""
from pathlib import Path
import sys

import bpy
from mathutils import Vector
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "blender"))
import bench
import holding_charts
from holding_materials import append_tile, assign, extend_hem


# Linear pigment, perceptual roughness, glossy mixture and physical tile.
LIME = ((.66, .635, .575), .86, .010, "plaster")
OAK = ((.247, .127, .054), .65, .024, "timber")
FRAME = ((.125, .071, .034), .73, .017, "timber")
IRON = ((.067, .057, .048), .49, .155, "iron")
CLAY = ((.455, .145, .064), .67, .019, "clay")
TIN = ((.158, .152, .143), .245, .589, "iron")


def finish(obj, material, grain=2, scale=1., smooth=False):
    colour, roughness, spec, tile = material
    obj["roughness"] = roughness
    obj["gloss"] = spec
    obj["tile"] = tile or ""
    obj["grain"] = int(grain)
    obj["emitter"] = 0
    rgb = tuple(float(v * scale) for v in colour)
    obj["reflectance"] = rgb
    if smooth:
        obj.data.polygons.foreach_set("use_smooth", np.ones(len(obj.data.polygons), bool))
    # Keep the editable study compact. The native export applies the physical
    # maps using measured chart distances, independent of the viewport swatch.
    label = obj.name.split(" | ")[0] + f" {rgb[0]:.3f} {roughness:.3f} {spec:.3f}"
    mat = bpy.data.materials.get(label)
    if mat is None:
        mat = bpy.data.materials.new(label)
        mat.diffuse_color = (*rgb, 1.)
        mat.roughness = roughness
        mat.metallic = spec
    obj.data.materials.append(mat)
    return obj


def block(name, center, size, material=OAK, bevel=.004, *, grain=None, scale=1.):
    x, y, z = .5 * np.asarray(size)
    verts = [(a * x, b * y, h) for h in (-z, z)
             for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    faces = [(3, 2, 1, 0), (4, 5, 6, 7)]
    faces.extend((i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4))
    obj = bench.mesh(name, verts, faces)
    obj.location = center
    if bevel:
        edge = obj.modifiers.new("Eased arris", "BEVEL")
        edge.width = min(bevel, .44 * min(size))
        edge.segments = 5
        edge.harden_normals = True
    return finish(obj, material, np.argmax(size) if grain is None else grain, scale)


def beam(name, a, b, width, depth, material=FRAME, bevel=.006):
    a, b = Vector(a), Vector(b)
    obj = block(name, .5 * (a + b), (width, depth, (b - a).length), material, bevel, grain=2)
    obj.rotation_euler = (b - a).to_track_quat('Z', 'Y').to_euler()
    return obj


def pin(name, center, radius=.009, material=IRON):
    # Low forged head with an actual rounded shoulder and a flat crown.
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, location=center, calc_uvs=False)
    obj = bpy.context.object
    obj.name = name
    obj.scale = (radius, .38 * radius, radius)
    return finish(obj, material, smooth=True)


def projected(obj, vertices, triangles):
    """Project across each board and along its grain. Split only at chart changes."""
    tri = triangles.reshape(-1, 3)
    pos = vertices[:, :3].astype(float)
    rotation = np.array(obj.matrix_world.to_quaternion().to_matrix())
    local = pos @ rotation
    normal = np.cross(local[tri[:, 1]] - local[tri[:, 0]],
                      local[tri[:, 2]] - local[tri[:, 0]])
    axis = np.argmax(np.abs(normal), axis=1)
    keys, index = np.unique((3 * tri + axis[:, None]).ravel(), return_inverse=True)
    points, plane = divmod(keys, 3)
    out = vertices[points]
    grain = obj["grain"]
    for i in range(3):
        take = plane == i
        u, v = [k for k in range(3) if k != i]
        if u == grain:
            u, v = v, u
        out[take, 12:14] = local[points[take]][:, [u, v]]
    return out, index.reshape(-1).astype(np.int32), plane == grain


def export(path, data, shutter, prop=None):
    materials = {}
    with path.with_suffix(".maps").open("wb") as maps:
        # Word zero is reserved for the paired terrain path in the shader.
        # The small iron map uses the regular full-resolution fallback there.
        append_tile(maps, "iron", materials)

        def chart(name, vertices, triangles):
            obj = bpy.context.scene.objects[name]
            if "holding_surface" in obj.data.attributes:
                vertices, triangles = holding_charts.seam(name, vertices, triangles)
                assign(name, vertices, materials, maps)
                return vertices, triangles
            if "gloss" not in obj:
                return vertices, triangles
            vertices[:, 7] = obj["gloss"]
            vertices[:, 3] = obj["roughness"]
            family = obj["tile"]
            if not family:
                return vertices, triangles
            if obj.data.uv_layers.active:
                if obj.get("mapped_hem"):
                    extend_hem(obj, vertices, vertices[:, 12:14], triangles)
                ends = np.zeros(len(vertices), bool)
            else:
                vertices, triangles, ends = projected(obj, vertices, triangles)
            if family != "timber":
                ends[:] = False
            for tile, take in ((family, ~ends), ("endgrain", ends)):
                if not take.any():
                    continue
                if tile not in materials:
                    append_tile(maps, tile, materials)
                m = materials[tile]
                vertices[take, 12:14] /= np.asarray(m["metres"])
                vertices[take, 14] = m["address"]
                vertices[take, 3] = min(1., obj["roughness"] * m["roughness"])
                vertices[take, 8:11] *= m["tint"]
            return vertices, triangles

        data["maps"] = True
        bench.export(path, data, seam=chart)
    parts = {part["name"]: part for part in data["parts"]}
    parts["Shutter"]["motion"] = shutter
    if prop:
        parts["J01 | Ewer"]["motion"] = prop
    assert list(parts)[-2:] == ["Emitter", "Fill"]
    assert parts["Emitter"]["triangles"] == parts["Fill"]["triangles"] == 2
