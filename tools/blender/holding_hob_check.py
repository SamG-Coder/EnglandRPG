"""Check the hearth layers and vessel in BlenderCLI, including native charts."""
from pathlib import Path
import sys
import numpy as np
from mathutils.bvhtree import BVHTree
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bench
import holding_inside as inside
import holding_hob as fire
from holding_yard_check import array
from holding_build_check import require,topology
from holding_manor_check import charts,cut_ends
from holding_rick_check import pieces
from holding_craft_maps import CHAR
from holding_yard_surface import END,BARK


def clean_ends(obj):
    """A twig may rest on a split but must not pierce its cut face."""
    data=obj.data
    p=array(data.vertices,"co",3)
    f=array(data.loop_triangles,"vertices",3,np.int32)
    tags=array(data.attributes["holding_surface"].data,"vector",3)[:,2]
    if not np.any(tags==CHAR):
        return
    # Both the twigs and billets have END chart caps. The latter alone
    # share a seam with the charred body of the split log.
    _,duplicate=np.unique(p,axis=0,return_inverse=True)
    duplicate=duplicate.ravel()
    body=np.isin(duplicate,duplicate[tags==CHAR])
    caps=f[(tags[f]==END).all(axis=1)]
    wood=body[caps].any(axis=1)
    sticks=np.vstack((f[(tags[f]==BARK).all(axis=1)],caps[~wood]))
    require(wood.any() and len(sticks)>0,"burned stock or brush absent")
    ends=BVHTree.FromPolygons(p.tolist(),caps[wood].tolist(),all_triangles=True)
    twigs=BVHTree.FromPolygons(p.tolist(),sticks.tolist(),all_triangles=True)
    require(not ends.overlap(twigs),"brush pierces a split end")


def contacts(scene):
    """Weld exact seam duplicates, then test each solid and its contacts."""
    parts=[]
    for obj in scene.objects:
        if obj.name.endswith("brush ends"):
            clean_ends(obj)
        for i,(xyz,tri) in enumerate(pieces(obj)):
            p=xyz.astype(float)-xyz[0]
            a,b,c=p[tri].transpose(1,0,2)
            signed=np.einsum("ij,ij->",a,np.cross(b,c))/6.
            require(signed>0.,f"{obj.name} reversed piece {i}")
            tree=BVHTree.FromPolygons(xyz.tolist(),tri.tolist(),all_triangles=True)
            require(not tree.overlap(tree),f"{obj.name} self-intersection {i}")
            parts.append((obj.name,i,xyz.min(0),xyz.max(0),tree))
    lo=np.asarray([p[2] for p in parts])
    hi=np.asarray([p[3] for p in parts])
    links=[[] for _ in parts]
    seated=False
    for i,(name,k,_,_,tree) in enumerate(parts):
        other=(lo[:i]<=hi[i]).all(axis=1)&(hi[:i]>=lo[i]).all(axis=1)
        for j in np.flatnonzero(other):
            if not tree.overlap(parts[j][4]):
                continue
            links[i].append(j)
            links[j].append(i)
            adjacent=parts[j][0]
            if name.endswith("cooking pot") and adjacent!=name:
                require(adjacent.endswith("ash bed"),"pot intersects "+adjacent)
                seated=True
    require(seated,"cooking pot has lost its seat")
    reached=set()
    todo=np.flatnonzero(lo[:,2]<=0.).tolist()
    for i in todo:
        if i in reached:
            continue
        reached.add(i)
        todo.extend(links[i])
    for i,(name,k,*_) in enumerate(parts):
        require(i in reached,f"{name} unsupported piece {k}")
        if name==fire.CRACKS:
            require(any(parts[j][0].endswith("brush ends") for j in links[i]),
                    f"unseated heat fissure {k}")
    print(len(reached),"supported pieces",flush=True)


def heat(scene,power):
    names={o.name:o for o in scene.objects}
    responses={fire.CORES:"ember_core",fire.CRACKS:"heat_fissure"}
    for name,obj in names.items():
        require(bench.section_role(obj)==responses.get(name,"surface"),"thermal response "+name)
    if not power:
        require(fire.CORES not in names and fire.CRACKS not in names,"cold emitters")
        return
    parts=[]
    for name,obj in names.items():
        p=array(obj.data.vertices,"co",3)
        f=array(obj.data.loop_triangles,"vertices",3,np.int32)
        tree=BVHTree.FromPolygons(p.tolist(),f.tolist(),all_triangles=True)
        parts.append((name,p,f,tree))
    def ray(eye,d):
        results=[]
        for name,p,f,t in parts:
            v,_,i,length=t.ray_cast(Vector(eye),Vector(d),1.91)
            if v is not None:
                results.append((length,name,v))
        return min(results) if results else None
    origin=Vector((*fire.HOT,.095))
    down=ray(origin,(0,0,-1))
    require(down and .003<down[0]<.026 and ray(origin,(0,0,1)) is None,
            "fire source outside the open pocket above the coals")
    print("Under source",round(down[0]*1000,2),"mm to",down[1],flush=True)
    for name,p,f,t in parts:
        if name not in (fire.CORES,fire.CRACKS):
            continue
        tag=names[name].data.attributes["holding_surface"].data
        require((array(tag,"vector",3)[:,2]==CHAR).all(),"hot material changed")
        radius=abs(p-origin).max(axis=0)
        require((radius<[.142,.177,.079]).all(),"ember group outside the bed")
        a,b,c=p[f].astype(float).transpose((1,0,2))
        area=np.linalg.norm(np.cross(b-a,c-a),axis=1)*.5
        centroid=(a+b+c)/3.
        location=np.average(centroid,axis=0,weights=area)
        print("Relative centre",name,np.round(location-origin,6),
              "area",round(area.sum(),5),flush=True)
    for eye in ((1.12,-.7,.564),(.81,-.106,.224),(.369,-1.542,.532)):
        counts={}
        for x in np.linspace(.012,.329,24):
            for y in np.linspace(-.339,.019,29):
                d=Vector((x,y,.059))-Vector(eye)
                hit=ray(eye,d.normalized())
                if hit:
                    counts[hit[1]]=counts.get(hit[1],0)+1
        require(counts.get(fire.CORES,0)>0,f"hidden coals from {eye}")
        print("View",eye,"cores",counts[fire.CORES],
              "cracks",counts.get(fire.CRACKS,0),flush=True)


def main():
    for x,y,z,key,power in inside.HEARTHS:
        scene=bench.reset()
        boxes=[]
        inside.hearth(boxes,x,y,z,key,power)
        scene.view_layers[0].update()
        require(boxes==[[x-.708,y-.614,x+.708,y+.614]],"changed walking barrier")
        totals=[]
        for obj in scene.objects:
            p=array(obj.data.vertices,"co",3)
            require(np.allclose(np.asarray(obj.location),[x,y,z]),"misplaced hearth")
            require((abs(p[:,:2])<=[.708,.614]).all(),"unprotected hearth edge")
            if obj.name.endswith(("brush ends","cooking pot")):
                totals.append(cut_ends(obj))
            else:
                totals.append(topology(obj))
        print("Key",key,"mesh",np.sum(totals,axis=0),flush=True)
        contacts(scene)
        heat(scene,power)
        charts(scene)
    scene=bench.reset()
    for args in inside.HEARTHS:
        inside.hearth([],*args)
    for label in (fire.CORES,fire.CRACKS):
        names={obj.name for obj in scene.objects if obj.name.startswith(label)}
        require(names=={label,label+".001"},"unexpected active hearth names")


if __name__=="__main__":
    main()
