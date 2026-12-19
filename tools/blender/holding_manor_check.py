"""BlenderCLI North Manor check for each eastern closure, entirely in memory."""
import argparse
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys

import bpy
from mathutils import Vector
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import bench
import holding_charts
import holding_endgrain
import holding_green
import holding_manor as barn
import holding_manor_ground
import holding_routes
from holding_build_check import require, topology
from holding_build_parts import SKINS
from holding_east_check import supports, world
from holding_ground import Ground
from holding_yard_check import array


CUTS=("Bound crop and cut ends","Withy winnowing fan")


def fixture_routes(boxes,blocked):
    """Conservative continuous clearance for the native walking fixture."""
    fixture=Path(__file__).resolve().parents[2]/"fixtures"/"holding"/"manor.json"
    paths=json.loads(fixture.read_text(encoding="utf-8"))
    walls=np.asarray(boxes)
    margins={}
    for name,points in paths.items():
        if blocked and name=="paired_doors":
            continue
        minimum=np.inf
        for a,b in zip(points,points[1:]):
            length=np.linalg.norm(np.subtract(b,a))
            n=max(1,int(np.ceil(length/.036)))
            p=np.linspace(a,b,n+1)[:,None,:]
            # Distance to the closest box is 1-Lipschitz. Subtract half a
            # step to cover every point between the sampled positions.
            d=np.linalg.norm(p-np.clip(p,walls[:,:2],walls[:,2:]),axis=2)
            minimum=min(minimum,d.min()-.5*length/n)
        require(minimum>.30,f"insufficient fixture clearance on {name} at {minimum} m")
        margins[name]=round(float(minimum),4)
    return margins


def routes(scene,site,boxes,blocked):
    """Cross the two floors and walk the full spine into the field."""
    context=bpy.context.evaluated_depsgraph_get()
    walls=np.asarray(boxes)
    counts=Counter()
    paths=[((u,5.996),(u,-3.131 if blocked else -5.928),1.179) for u in site.doors]
    paths.append(((15.983,.0),(-13.364,.0),.535))
    for a,b,half in paths:
        for u,v in np.linspace(a,b,211):
            xy=np.asarray(site.xy(u,v))
            distance=np.linalg.norm(xy-np.clip(xy,walls[:,:2],walls[:,2:]),axis=1)
            require(distance.min()>.30,
                    f"collision at {u},{v} near {walls[distance.argmin()]}")
            counts["positions"]+=1
        for s in np.linspace(-half,half,27):
            side=np.array([s,.0]) if a[0]==b[0] else np.array([.0,s])
            for z in np.linspace(.059,1.967,37):
                p=world(site,(*np.add(a,side),z))
                d=world(site,(*np.add(b,side),z))-p
                hit=scene.ray_cast(context,p,d.normalized(),distance=d.length)
                require(not hit[0],f"blocked at {a} to {b}, s={s}, z={z}, by {hit[4]}")
                counts["clearance rays"]+=1
    return dict(counts)


def enclosure(scene,site,blocked):
    context=bpy.context.evaluated_depsgraph_get()
    counts=Counter()
    openings=barn.apertures(site,blocked)
    require(len(openings)==(3 if blocked else 5),"unexpected aperture count")
    for x,y,z,hx,hy,hz in openings:
        tangent=Vector((hx,hy,.0))
        normal=Vector((hy,-hx,.0)).normalized()
        for u in np.linspace(-.897,.897,15):
            for v in np.linspace(-.923,.923,21):
                p=Vector((x,y,z+v*hz))+float(u)*tangent-.331*normal
                hit=scene.ray_cast(context,p,normal,distance=.662)
                require(not hit[0],f"obstructed aperture at {p} by {hit[4]}")
                counts["aperture rays"]+=1
    for u in np.arange(-14.204,14.241,.174):
        for v in np.arange(-3.987,4.003,.153):
            p=world(site,(u,v,2.102))
            hit=scene.ray_cast(context,p,Vector((0.,0.,1.)),distance=7.711)
            require(hit[0],f"roof gap at {u},{v}")
            counts["cover rays"]+=1
    spec=barn.layout(site,blocked)
    for side in "SENW":
        long=side in "SN"
        half=14.36 if long else 4.11
        openings=spec.holes.get(side,[])
        for along in np.arange(-half+.084,half-.069,.156):
            top=3.281 if long else 3.34+1.017*(4.11-abs(along))
            for z in np.arange(.049,top,.113):
                if any(l-.047<along<r+.049 and lo-.05<z<hi+.042 for _,l,r,lo,hi in openings):
                    continue
                start=4.417 if long else 14.679
                start*=1 if side in "NE" else -1
                end=start+(-1.027 if start>0 else 1.027)
                a,b=((along,start,z),(along,end,z)) if long else ((start,along,z),(end,along,z))
                p=world(site,a)
                d=world(site,b)-p
                hit=scene.ray_cast(context,p,d.normalized(),distance=d.length)
                require(hit[0],f"{side} gap at {along},{z}")
                counts["wall rays"]+=1
    return dict(counts)


def cut_ends(obj):
    """Test exposed crop and withy cut faces on both sides of the exact UV split."""
    mesh=obj.data
    mesh.calc_loop_triangles()
    xyz=array(mesh.vertices,"co",3)
    normal=array(mesh.vertices,"normal",3)
    tri=array(mesh.loop_triangles,"vertices",3,np.int32)
    a,b,c=xyz[tri].astype(float).transpose((1,0,2))
    area=np.linalg.norm(np.cross(b-a,c-a),axis=1)
    require(area.min()>1.e-11 and np.linalg.norm(normal,axis=1).min()>.8,
            obj.name+" invalid cut face")
    points,index=np.unique(xyz,axis=0,return_inverse=True)
    require(len(points)<len(xyz),obj.name+" missing split ends")
    weld=index.ravel()[tri]
    edges=np.column_stack((weld.ravel(),weld[:,[1,2,0]].ravel()))
    directed=edges[:,0]*len(points)+edges[:,1]
    reverse=edges[:,1]*len(points)+edges[:,0]
    require(np.array_equal(np.sort(directed),np.unique(reverse)),
            obj.name+" open or non-manifold cut")
    return len(xyz),len(tri)


def charts(scene):
    """Run the native seam hook and physical UV conversion without disk buffers."""
    from holding_build_maps import SPEC
    import holding_craft_maps as craft
    import holding_materials
    table={**SPEC,**craft.SPEC}
    # Synthetic addresses suffice here. The shared game exporter verifies
    # the texture bytes and physical offsets against the real sidecar.
    info={name:dict(address=i,metres=values[2:4],tint=(1.,1.,1.),roughness=1.)
          for i,(name,values) in enumerate(table.items())}
    holding_charts.CORNERS.clear()
    holding_endgrain.CHARTS.clear()
    minimum=np.inf
    count=0
    for obj in scene.objects:
        name=obj.name
        mesh=obj.data
        p=array(mesh.vertices,"co",3)
        tri=array(mesh.loop_triangles,"vertices",3,np.int32)
        source=np.zeros((len(p),16),"f")
        source[:,:3]=p
        source[:,4:7]=array(mesh.vertices,"normal",3)
        source[:,14]=-1.
        v,f=holding_charts.seam(name,source,tri.copy().ravel())
        f=f.reshape(-1,3)
        require(np.array_equal(p[tri],v[f,:3]),name+" seam moved geometry")
        if name in SKINS:
            kind,uv,xyz=SKINS[name]
            require(np.array_equal(v[:,:3],xyz),name+" wrong vertex order")
            require(kind==obj["holding_material"],name+" wrong material")
            v[:,12:14]=uv
            v[:,14]=info[kind]["address"]
            if name in holding_endgrain.CHARTS:
                v[holding_endgrain.CHARTS[name],14]=info["endgrain"]["address"]
        else:
            holding_materials.assign(name,v,info,None)
        corners=v[f,12:15].astype(float)
        require((corners[:,:,2]==corners[:,:1,2]).all() and corners[:,:,2].min()>=0.,
                name+" mixed or absent chart")
        a,b,c=corners[:,:,:2].transpose((1,0,2))
        x,y=b-a,c-a
        area=abs(x[:,0]*y[:,1]-x[:,1]*y[:,0])
        require(np.isfinite(area).all() and area.min()>1.e-12,name+" degenerate UV")
        minimum=min(minimum,area.min())
        count+=len(v)
    print("Native chart vertices",count,"minimum determinant",minimum,flush=True)


def trial(base,blocked):
    scene=bench.reset()
    ground=holding_manor_ground.apply(base,blocked=blocked)
    site=ground.manor
    boxes=barn.make(ground,blocked)
    require(ground.manor.length==barn.LENGTH and ground.manor.width==barn.WIDTH,
            "grading and building footprints differ")
    for o in scene.objects:
        require(o.get("holding_plot")==site.key,o.name+" missing plot")
    sizes=[cut_ends(o) if o.name.endswith(CUTS) else topology(o)
           for o in scene.objects]
    n,m=np.sum(sizes,axis=0)
    print("Blocked" if blocked else "Open",len(scene.objects),"groups",n,"vertices",
          m,"triangles",len(boxes),"boxes",flush=True)
    print("Fixture clearance",fixture_routes(boxes,blocked),flush=True)
    print("Access",routes(scene,site,boxes,blocked),flush=True)
    print("Cover",enclosure(scene,site,blocked),flush=True)
    print("Linked solids",supports(scene,ground,CUTS),flush=True)
    # A change of use at two doorways cannot change unrelated workmanship.
    unchanged={}
    for obj in scene.objects:
        name=obj.name.split(" | ")[1]
        if name in {"Door and window linings","Hung leaves","Pad stones","Straps and bearings",
                    "Frame pins","Stopping frame","Inset eastern daub","Earthen bedding",
                    "Weathered chalk","Wall grounds"}:
            continue
        digest=sha256(array(obj.data.vertices,"co",3))
        digest.update(array(obj.data.color_attributes["surface"].data,"color",4))
        unchanged[name]=digest.digest()
    charts(scene)
    return unchanged


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--east",choices=["open","blocked","both"],default="both")
    args=parser.parse_args(sys.argv[1:])
    base=holding_green.apply(holding_routes.apply(Ground()),sites=())
    if args.east!="blocked":
        original=trial(base,False)
    if args.east!="open":
        later=trial(base,True)
    if args.east=="both":
        require(original==later,"unrelated detail changed with the eastern blocking")
        print("Identical groups",len(original),flush=True)
