"""Build a matched diffuse control or export an individually selected study.

Run with BlenderCLI, not the system Python. One metre per unit, Z up.
"""
import argparse
import json
import math
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector


def arguments(default="room"):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("--size", type=int, default=384)
    p.add_argument("--samples", type=int, default=0)
    p.add_argument("--seed", type=int, default=37)
    p.add_argument("--tag", default=default)
    p.add_argument("--cpu", action="store_true")
    p.add_argument("--exposure", type=float, default=0)
    p.add_argument("--turn", type=float, default=0)
    p.add_argument("--view", choices=("front", "grip", "mouth", "base", "rake"), default="front")
    args = p.parse_args(sys.argv[1:])
    args.directory = args.directory.resolve()
    args.directory.mkdir(parents=True, exist_ok=True)
    return args


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new("Black, no ambient")
    scene.world.color = (0, 0, 0)
    if scene.world.node_tree is not None:
        sky = scene.world.node_tree.nodes.get("Background")
        if sky is None:
            raise RuntimeError("Unexpected world shader")
        sky.inputs["Color"].default_value = (0, 0, 0, 1)
        sky.inputs["Strength"].default_value = 0
    scene.unit_settings.system = 'METRIC'
    scene.render.engine = 'CYCLES'
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.look = 'None'
    return scene


def mesh(name, verts, faces):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    data.update()
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    return obj


def material(obj, color, *, emitter=False):
    mat = bpy.data.materials.new(obj.name)
    if mat.node_tree is None:
        mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    out = tree.nodes.new('ShaderNodeOutputMaterial')
    shader = tree.nodes.new('ShaderNodeEmission' if emitter else 'ShaderNodeBsdfDiffuse')
    shader.inputs['Color'].default_value = (*color, 1)
    if emitter:
        shader.inputs['Strength'].default_value = 1
        geo = tree.nodes.new('ShaderNodeNewGeometry')
        mix = tree.nodes.new('ShaderNodeMixShader')
        black = tree.nodes.new('ShaderNodeBsdfDiffuse')
        black.inputs['Color'].default_value = (0, 0, 0, 1)
        tree.links.new(geo.outputs['Backfacing'], mix.inputs[0])
        tree.links.new(shader.outputs[0], mix.inputs[1])
        tree.links.new(black.outputs[0], mix.inputs[2])
        shader = mix
    else:
        shader.inputs['Roughness'].default_value = 0
    tree.links.new(shader.outputs[0], out.inputs['Surface'])
    obj.data.materials.append(mat)
    obj["reflectance"] = list(color)
    obj["emitter"] = int(emitter)
    return obj


def rect(name, c, u, v, color, emitter=False):
    # This is also the exact emitter parameterisation used for light sampling.
    verts = [Vector(c)+i*Vector(u)+j*Vector(v) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    return material(mesh(name, verts, [(0,1,2,3)]), color, emitter=emitter)


def setup_view(eye, aim, fov, light):
    cam = bpy.data.cameras.new("Matched pinhole")
    obj = bpy.data.objects.new("Optical centre",cam)
    bpy.context.collection.objects.link(obj)
    cam.sensor_fit = 'HORIZONTAL'
    cam.lens = 0.5*cam.sensor_width/math.tan(math.radians(fov)/2)
    obj.location = eye
    obj.rotation_euler = (Vector(aim)-Vector(eye)).to_track_quat('-Z','Y').to_euler()
    cam.clip_start = 0.001
    bpy.context.scene.camera = obj
    rect("Emitter",*light,emitter=True)
    return dict(version=1,eye=eye,aim=aim,fov=fov,light=light)


def room():
    neutral = (.70,.70,.70)
    rect("Floor", (0,1,0),(1,0,0),(0,1,0),neutral)
    rect("Ceiling", (0,1,2),(1,0,0),(0,-1,0),neutral)
    rect("Back", (0,2,1),(1,0,0),(0,0,1),neutral)
    rect("Red", (-1,1,1),(0,1,0),(0,0,1),(.66,.075,.04))
    rect("Green", (1,1,1),(0,-1,0),(0,0,1),(.08,.45,.105))
    for name,x,y,h,turn in [("Short",-.36,.65,.56,17),("Tall",.34,1.33,1.14,-16)]:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x,y,.5*h))
        obj = bpy.context.object
        obj.name=name
        obj.scale=(.59,.58,h)
        obj.rotation_euler.z=math.radians(turn)
        material(obj,neutral)
    return setup_view((0,-3.15,1),(0,1,1),36,
                      ((0,1,1.99),(.31,0,0),(0,-.245,0),(12,12,12)))


def section_role(obj):
    """Preserve the authored light response even when an object is renamed."""
    panel = obj["emitter"]
    thermal = obj.get("thermal_role")
    if panel == 0:
        if thermal is None:
            return "surface"
        if thermal in ("ember_core", "heat_fissure"):
            return thermal
    elif panel in (1, 2) and thermal is None:
        return "emitter" if panel == 1 else "fill"
    raise ValueError(f"Invalid or conflicting section roles on {obj.name}")


def export(stem, data, *, seam=None):
    # One corner per loop for flat edges, UV seams and split normals.
    # No attempt to translate arbitrary Blender shader graphs.
    deps = bpy.context.evaluated_depsgraph_get()
    vertices, indices, first, parts = [], [], 0, []
    for src in bpy.context.scene.objects:
        if src.type != 'MESH' or src.hide_render:
            continue
        obj = src.evaluated_get(deps)
        me = obj.to_mesh()
        try:
            me.calc_loop_triangles()
            n = len(me.loops)
            tri = np.empty(len(me.loop_triangles)*3, np.int32)
            me.loop_triangles.foreach_get("loops",tri)
            vi = np.empty(n,np.int32)
            me.loops.foreach_get('vertex_index',vi)
            # Smooth, point-domain surfaces need one vertex per point.
            # Retain the corner path for flat faces, custom normals and UV seams.
            by_point = ('surface' in me.color_attributes and
                        me.normals_domain == 'POINT' and not me.uv_layers.active)
            if by_point:
                tri = vi[tri]
                n = len(me.vertices)
                vi = np.arange(n)
            a = np.zeros((n,16),dtype='<f4')
            verts = np.empty((len(me.vertices),3),np.float32)
            me.vertices.foreach_get('co',verts.ravel())
            mat = np.array(obj.matrix_world,dtype=np.float32)
            a[:,:3]=verts[vi]@mat[:3,:3].T+mat[:3,3]
            normals=np.empty((n,3),np.float32)
            if by_point:
                me.vertex_normals.foreach_get('vector',normals.ravel())
            else:
                me.corner_normals.foreach_get('vector',normals.ravel())
            normals=normals@np.linalg.inv(mat[:3,:3])
            a[:,4:7]=normals/np.linalg.norm(normals,axis=1,keepdims=True)
            a[:,3]=.5
            a[:,8:11]=src['reflectance']
            a[:,11]=src['emitter']
            a[:,14]=-1
            if me.uv_layers.active:
                uv=np.empty((n,2),np.float32)
                me.uv_layers.active.data.foreach_get('uv',uv.ravel())
                a[:,12:14]=uv
            if 'surface' in me.color_attributes:
                attr=me.color_attributes['surface']
                if attr.domain!='POINT': raise ValueError("Expected per-vertex surface data")
                rgb=np.empty((len(verts),4),np.float32)
                attr.data.foreach_get('color',rgb.ravel())
                a[:,8:11]=rgb[vi,:3]
                a[:,7]=rgb[vi,3]
                if "roughness" in me.attributes:
                    rough = np.empty(len(verts), np.float32)
                    me.attributes["roughness"].data.foreach_get('value', rough)
                    a[:,3] = rough[vi]
                else:
                    a[:,3]=float(src['roughness'])
            if seam is not None:
                a,tri = seam(src.name,a,tri)
            indices.append(tri.astype("<u4")+first)
            first += len(a)
            if not np.isfinite(a).all():
                raise ValueError(src.name+" has invalid vertex data")
            vertices.append(a)
            parts.append(dict(name=src.name,triangles=len(tri)//3,role=section_role(src)))
        finally:
            obj.to_mesh_clear()
    data.update(vertices=first, triangles=sum(len(i)//3 for i in indices),parts=parts)
    with stem.with_suffix('.bin').open('wb') as f:
        for chunk in vertices+indices:
            f.write(chunk.tobytes())
    stem.with_suffix('.json').write_text(json.dumps(data,indent=2)+'\n',encoding="utf8")
    print("EXPORT",stem,first,data["triangles"])


def cycles(scene,args,stem):
    prefs=bpy.context.preferences.addons['cycles'].preferences
    scene.cycles.device='CPU'
    if not args.cpu:
        prefs.compute_device_type='OPTIX'
        prefs.refresh_devices()
        enabled=[]
        for d in prefs.devices:
            d.use=d.type=='OPTIX'
            if d.use: enabled.append(d.name)
        if not enabled:
            raise RuntimeError("No OptiX device, rerun with --cpu")
        print('Cycles reference',enabled)
        scene.cycles.device='GPU'
    scene.render.resolution_x=scene.render.resolution_y=args.size
    scene.render.resolution_percentage=100
    scene.cycles.samples=args.samples
    scene.cycles.seed=args.seed
    scene.cycles.use_denoising=False
    scene.cycles.use_adaptive_sampling=False
    scene.cycles.max_bounces=16
    scene.cycles.diffuse_bounces=16
    scene.cycles.glossy_bounces=16
    scene.cycles.sample_clamp_direct=0
    scene.cycles.sample_clamp_indirect=0
    scene.cycles.light_sampling_threshold=0
    scene.cycles.pixel_filter_type='BOX'
    scene.render.filter_size=1
    scene.view_settings.exposure=args.exposure
    scene.render.image_settings.file_format='OPEN_EXR'
    scene.render.image_settings.color_depth='32'
    scene.render.image_settings.color_mode='RGB'
    scene.render.filepath=str(stem)+".exr"
    bpy.ops.render.render(write_still=True)
    img=bpy.data.images.load(scene.render.filepath,check_existing=False)
    buf=np.empty(args.size*args.size*4,dtype=np.float32)
    img.pixels.foreach_get(buf)
    raw=buf.reshape(args.size,args.size,4)[:,:,:3]
    if not np.isfinite(raw).all() or not raw.max()>0:
        raise ValueError("Invalid Cycles output")
    with open(str(stem)+".pfm","wb") as f:
        f.write(f"PF\n{args.size} {args.size}\n-1.0\n".encode("ascii"))
        f.write(raw.astype('<f4').tobytes())
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_depth='8'
    img.save_render(str(stem)+".png",scene=scene)
    print("CYCLES",args.size,args.samples,"mean",raw.mean(axis=(0,1)))


if __name__ == "__main__":
    args=arguments()
    scene=reset()
    data=room()
    path=args.directory / args.tag
    export(path,data)
    bpy.ops.wm.save_as_mainfile(filepath=str(path)+'.blend',compress=True)
    if args.samples:
        cycles(scene,args,path)
