"""Run with BlenderCLI to check E1 architecture and the three main passages."""
from pathlib import Path
from collections import Counter
import argparse
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
import bench
from holding_build_check import require,topology
from holding_build_parts import SKINS
from holding_ground import Ground
import holding_east
import holding_green
import holding_routes


def world(site,p):
    x,y=site.xy(*p[:2])
    return Vector((x,y,p[2]+site.centre[2]))


def routes(scene,site,boxes):
    """Walk the centreline of each approach and test the full body space."""
    context=bpy.context.evaluated_depsgraph_get()
    walls=np.asarray(boxes)
    counts=Counter()
    for a,b in (((site.door,-3.266),(site.door,3.26)),
                ((-2.136,.008),(site.door,.008)),
                ((site.door,.675),(.861,.675))):
        for u,v in np.linspace(a,b,57):
            here=np.asarray(site.xy(u,v))
            near=here-np.clip(here,walls[:,:2],walls[:,2:])
            radius=np.linalg.norm(near,axis=1)
            require(radius.min()>.30,
                    f"route obstructed near {u},{v}, distance {radius.min()} to {walls[radius.argmin()]}")
            counts["positions"]+=1
        for s in np.linspace(-.30,.30,15):
            side=np.array([s,.0]) if a[0]==b[0] else np.array([.0,s])
            for z in np.linspace(.057,1.919,34):
                p=world(site,(*np.add(a,side),z))
                q=world(site,(*np.add(b,side),z))
                d=q-p
                hit=scene.ray_cast(context,p,d.normalized(),distance=d.length)
                require(not hit[0],f"walk blocked on {a} to {b}, s={s} z={z}, by {hit[4]}")
                counts["walk rays"]+=1
    return dict(counts)


def supports(scene,ground,split_ends=()):
    """Recover the original solids and check each connection to the graded earth."""
    from mathutils.bvhtree import BVHTree
    pieces=[]
    for obj in scene.objects:
        mesh=obj.data
        p=np.empty((len(mesh.vertices),3),np.float32)
        mesh.vertices.foreach_get("co",p.ravel())
        tri=np.empty((len(mesh.loop_triangles),3),np.int32)
        mesh.loop_triangles.foreach_get("vertices",tri.ravel())
        if split_ends and obj.name.endswith(split_ends):
            # Split cap rings carry an independent chart in Blender. Weld
            # coincident positions in this audit only, preserving the order
            # of the original disconnected solids for the volume test.
            _,first,inverse=np.unique(p,axis=0,return_index=True,return_inverse=True)
            order=np.argsort(first)
            p=p[first[order]]
            tri=np.argsort(order)[inverse.ravel()[tri]]
        # Each appended solid is contiguous before the native chart pass.
        first,last=tri.min(1),tri.max(1)
        boundaries=np.bincount(first,minlength=len(p))-np.bincount(last,minlength=len(p))
        end=np.flatnonzero(np.cumsum(boundaries)==0)
        start=np.r_[0,end[:-1]+1]
        ids=np.searchsorted(end,first)
        a,b,c=p[tri].astype(float).transpose((1,0,2))
        normal=np.cross(b-a,c-a)
        signed=np.einsum("ij,ij->i",a-p[start[ids]],normal)
        volume=np.bincount(ids,weights=signed)
        require(volume.min()>0.,obj.name+" inverted piece "+str(volume.argmin()))
        order=np.argsort(ids)
        offset=np.r_[0,np.bincount(ids).cumsum()]
        for i,(l,r) in enumerate(zip(start,end)):
            xyz=p[l:r+1]
            faces=tri[order[offset[i]:offset[i+1]]]-l
            tree=BVHTree.FromPolygons(xyz.tolist(),faces.tolist(),all_triangles=True,
                                      epsilon=.00045)
            pieces.append((obj.name.split(" | ")[1],xyz.min(0),xyz.max(0),tree))
    low=np.stack([p[1] for p in pieces]).astype(float)
    high=np.stack([p[2] for p in pieces]).astype(float)
    links=[[] for _ in pieces]
    for i,(_,_,_,tree) in enumerate(pieces):
        candidates=np.all((high[:i]>=low[i]-.00091)&(low[:i]<=high[i]+.00091),axis=1)
        for j in np.flatnonzero(candidates):
            if tree.overlap(pieces[j][3]):
                links[i].append(j)
                links[j].append(i)
    xy=(low[:,:2]+high[:,:2])*.5
    queue=list(np.flatnonzero(low[:,2]-ground.height(*xy.T)<=.001))
    seen=set(queue)
    for i in queue:
        for j in links[i]:
            if j not in seen:
                seen.add(j)
                queue.append(j)
    for i,(name,_,_,_) in enumerate(pieces):
        require(i in seen,f"unseated {name} at {low[i]}")
        if name in ("Turning courses","Low cooking vessel"):
            needed="Laid straw" if name=="Turning courses" else "Fire reddened slabs"
            require(any(pieces[j][0]==needed for j in links[i]),name+" lacks "+needed)
    return len(seen)


def shell(scene,site):
    context=bpy.context.evaluated_depsgraph_get()
    counts=Counter()
    openings=holding_east.apertures(site)
    for x,y,z,hx,hy,hz in openings:
        tangent=Vector((hx,hy,0.))
        normal=Vector((hy,-hx,0.)).normalized()
        for u in np.linspace(-.763,.763,9):
            for v in np.linspace(-.79,.79,13):
                p=Vector((x,y,z+v*hz))+float(u)*tangent-.31*normal
                hit=scene.ray_cast(context,p,normal,distance=.62)
                require(not hit[0],f"obstructed reveal near {p} by {hit[4]}")
                counts["aperture rays"]+=1
    for u in np.arange(-5.381,5.41,.117):
        for v in np.arange(-2.109,2.157,.116):
            hit=scene.ray_cast(context,world(site,(u,v,1.947)),Vector((0.,0.,1.)),distance=4.677)
            require(hit[0],f"roof gap at {u},{v}")
            counts["cover rays"]+=1
    spec=holding_east.layout(site)
    for side in "SENW":
        half=5.5 if side in "SN" else 2.25
        openings=spec.holes.get(side,[])
        for along in np.arange(-half+.091,half-.061,.156):
            for z in np.arange(.047,2.311,.098):
                if any(l-.041<along<r+.045 and lo-.047<z<hi+.039 for _,l,r,lo,hi in openings):
                    continue
                start=2.461 if side in "SN" else 5.826
                start*=1 if side in "NE" else -1
                end=start+(-.887 if start>0 else .887)
                segment=((along,start,z),(along,end,z)) if side in "SN" else ((start,along,z),(end,along,z))
                p=world(site,segment[0])
                d=world(site,segment[1])-p
                hit=scene.ray_cast(context,p,d.normalized(),distance=d.length)
                require(hit[0],f"{side} wall gap at {along},{z}")
                counts["wall rays"]+=1
    return dict(counts)


def pack(path,ground,site):
    """Check physical scales and area after native seam splitting and mapping."""
    import holding_charts
    import holding_endgrain
    import holding_buildings
    import holding_ground_detail
    import holding_materials
    from holding import SUN
    path.parent.mkdir(parents=True,exist_ok=True)
    ground.make()
    eye=world(site,(-9.55,7.22,1.66))
    aim=world(site,(-1.,.10,2.001))
    data=bench.setup_view(list(eye),list(aim),71.,SUN)
    holding_endgrain.CHARTS.clear()
    holding_charts.CORNERS.clear()
    bench.export(path,data,seam=holding_charts.seam)
    holding_ground_detail.apply(path,data,ground)
    holding_buildings.pack(path,data)
    holding_materials.pack(path,data,holding_buildings.MATERIALS)
    n,m=data["vertices"],data["triangles"]
    v=np.memmap(path.with_suffix(".bin"),"<f4","r",shape=(n,16))
    triangles=np.memmap(path.with_suffix(".bin"),"<u4","r",shape=(m,3),offset=n*64)
    total=first=0
    minimum=np.inf
    for part in data["parts"]:
        name=part["name"]
        faces=triangles[first:first+part["triangles"]]
        first+=len(faces)
        if not name.startswith("E1 House | "):
            continue
        corners=v[faces,12:15].astype(float)
        require((corners[:,:,2]==corners[:,:1,2]).all(),name+" mixed chart")
        a,b,c=corners[:,:,:2].transpose((1,0,2))
        u,w=b-a,c-a
        area=abs(u[:,0]*w[:,1]-u[:,1]*w[:,0])
        require(np.isfinite(area).all() and area.min()>1.e-12,name+" degenerate packed chart")
        minimum=min(minimum,area.min())
        total+=len(faces)
    require(total>0,"empty E1 export")
    print("Packed E1",total,"triangles, minimum UV determinant",minimum,flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack",type=Path,help="Also write and check native exports here")
    args=parser.parse_args(sys.argv[1:])
    scene=bench.reset()
    ground=holding_green.apply(holding_routes.apply(Ground()),sites=("E1",))
    site=ground.green.plots["E1"]
    boxes=holding_east.make(ground)
    for obj in scene.objects:
        require(obj.get("holding_plot")=="E1",obj.name+" missing plot")
        if obj.name in SKINS:
            material,uv,xyz=SKINS[obj.name]
            require(len(uv)==len(xyz)==len(obj.data.vertices) and np.isfinite(uv).all(),
                    obj.name+" missing chart")
            require(material==obj["holding_material"],obj.name+" material mismatch")
        else:
            require("holding_surface" in obj.data.attributes,obj.name+" absent craft chart")
    n,m=np.sum([topology(o) for o in scene.objects],axis=0)
    print("E1",len(scene.objects),"groups",n,"vertices",m,"triangles",len(boxes),"boxes",flush=True)
    print("Linked solids",supports(scene,ground),flush=True)
    print("Passages",routes(scene,site,boxes),flush=True)
    print("Cover",shell(scene,site),flush=True)
    if args.pack:
        pack(args.pack/"east-E1",ground,site)


if __name__=="__main__":
    main()
