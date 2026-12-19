"""BlenderCLI geometry and access tests for H01. No renderer or snapshots."""
from collections import Counter
from pathlib import Path
import sys

import bpy
from mathutils import Vector
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import bench
import holding_buildings as buildings
from holding_build_parts import Parts, Wall
from holding_ground import Ground


def require(test,why):
    if not test:
        raise ValueError(why)


def topology(obj):
    mesh=obj.data
    xyz=np.empty((len(mesh.vertices),3),dtype="f")
    mesh.vertices.foreach_get("co",xyz.ravel())
    normals=np.empty_like(xyz)
    mesh.vertex_normals.foreach_get("vector",normals.ravel())
    faces=np.empty((len(mesh.loop_triangles),3),np.int32)
    mesh.loop_triangles.foreach_get("vertices",faces.ravel())
    u,v,w=xyz[faces].astype(float).transpose(1,0,2)
    cross=np.cross(v-u,w-u)
    area=np.linalg.norm(cross,axis=1)
    require(np.isfinite(area).all() and area.min()>1.e-11,obj.name+" collapsed triangle")
    require(np.isfinite(normals).all() and np.min(np.sum(normals*normals,axis=1))>.5,
            obj.name+" invalid shading normal")
    require(np.einsum("ij,ij->",u,cross)>0.,obj.name+" winding")
    a=faces.ravel().astype(np.int64)
    b=faces[:,[1,2,0]].ravel().astype(np.int64)
    edges=np.minimum(a,b)*len(xyz)+np.maximum(a,b)
    pairs=np.argsort(edges)
    require(np.array_equal(edges[pairs[::2]],edges[pairs[1::2]]) and
            np.all(a[pairs[::2]]==b[pairs[1::2]]) and
            np.all(edges[pairs[1:-1:2]]!=edges[pairs[2::2]]),
            obj.name+" open, reversed or non-manifold edge")
    return len(xyz),len(u)


def inspect_entrances(ground,descriptions,collisions,scene):
    context=bpy.context.evaluated_depsgraph_get()
    walls=np.asarray(collisions)
    result=Counter()
    def hit(p,d,extent):
        return scene.ray_cast(context,Vector(p),Vector(d),distance=extent)[0]
    for spec in descriptions:
        h=Parts(ground,spec)
        for side in 'SENW':
            wall=Wall(h,side)
            for kind,a,b,lo,hi in wall.holes:
                if lo>.15:
                    p=wall.p((a+b)*.5,.65,(lo+hi)*.5)
                    require(not hit(p,-wall.d,1.02),spec.name+" closed shutter")
                    result["open window centres"]+=1
                else:
                    u=(a+b)*.5
                    for d in np.linspace(-.97,1.55,43):
                        p=wall.p(u,d,0.)[:2]
                        delta=p-np.clip(p,walls[:,:2],walls[:,2:])
                        require(np.min(np.linalg.norm(delta,axis=1))>.30,
                                spec.name+" door obstructed by collider")
                    for x in np.linspace(-.31,.31,13):
                        for z in np.linspace(.096,1.917,32):
                            require(not hit(wall.p(u+x,-.74,z),wall.d,2.246),
                                    spec.name+" blocked passage")
                            result["door rays"]+=1
                    result["passages"]+=1
            for x in np.arange(wall.a+.114,wall.b-.114,.157):
                for z in np.arange(.103,2.27,.135):
                    if any(a-.09<x<b+.09 and lo-.05<z<hi+.05 for _,a,b,lo,hi in wall.holes):
                        continue
                    require(hit(wall.p(x,.541,z),-wall.d,.94),
                            f"{spec.name} gap in {side} at {x}, {z}")
                    result["wall rays"]+=1
        for x in np.arange(h.x0+.101,h.x1-.103,.22):
            for y in np.arange(h.y0+.112,h.y1-.12,.225):
                require(hit((x,y,h.z+1.95),(0.,0.,1.),5.),f"{spec.name} roof gap at {x},{y}")
                result["roof rays"]+=1
    return dict(result)


def main():
    scene=bench.reset()
    ground=Ground()
    plans=buildings.layouts(ground)
    blocked=buildings.make(ground)
    counts={}
    for plan in plans:
        results=[topology(o) for o in bpy.data.objects if o.get("holding_structure")==plan.name]
        counts[plan.name]=np.sum(results,axis=0).tolist()
        print(plan.name,counts[plan.name],flush=True)
    require(sum(pair[1] for pair in counts.values())<1<<24,
            "triangles outside the native exact-address range")
    require(set(buildings.SKINS)=={o.name for o in bpy.data.objects},
            "unmapped building component")
    for group in bpy.data.objects:
        material,uv,points=buildings.SKINS[group.name]
        require(len(uv)==len(points)==len(group.data.vertices) and np.isfinite(uv).all(),
                group.name+" incomplete chart")
        require(material==group.get("holding_material"),group.name+" material label")
    print("OK",dict(Counter(item[0] for item in buildings.SKINS.values())))
    print("OK",len(blocked),"collision rectangles",inspect_entrances(ground,plans,blocked,scene))


if __name__=="__main__":
    main()
