"""Geometric load path, roof closure and access checks on the H01 barn."""
from pathlib import Path
from dataclasses import replace
import sys
import json
import numpy as np

from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0,str(Path(__file__).resolve().parent))
import bench
import holding_buildings as houses
from holding_build_check import require, inspect_entrances, topology
from holding_east_check import supports
from holding_ground import Ground
from holding_manor_check import charts
from holding_yard_check import array

def pieces(obj):
    p=array(obj.data.vertices,"co",3)
    tri=array(obj.data.loop_triangles,"vertices",3,np.int32)
    lo,hi=tri.min(1),tri.max(1)
    ends=np.flatnonzero(np.cumsum(np.bincount(lo,minlength=len(p))-
                                  np.bincount(hi,minlength=len(p)))==0)
    ids=np.searchsorted(ends,lo)
    order=np.argsort(ids)
    offsets=np.r_[0,np.bincount(ids).cumsum()]
    for i,(l,r) in enumerate(zip(np.r_[0,ends[:-1]+1],ends)):
        xyz=p[l:r+1]
        faces=tri[order[offsets[i]:offsets[i+1]]]-l
        yield BVHTree.FromPolygons(xyz.tolist(),faces.tolist(),all_triangles=True)


def seating(scene):
    """Direct physical contacts on the actual exported timber sections."""
    def get(name,count=None):
        c=pieces(scene.objects['H01 Barn | '+name])
        return list(c) if count is None else [next(c) for _ in range(count)]
    support=get("Pad stones",9)
    posts=get("East posts and fork")
    pairs=get("Paired crucks and ties")
    stock=get("Ridge, plates and hips")
    rafters=get("Common and jack rafters")
    ribs=get("End and side laths")
    n=0
    errors=[]
    def seat(name,p,*q):
        nonlocal n
        n+=1
        if not any(p.overlap(s) for s in q): errors.append(name)
    for i in range(3):
        for j in [0,1]:
            seat(f"foot {i}.{j}",pairs[4*i+j],support[2*i+j])
            seat(f"tie {i}.{j}",pairs[4*i+2],pairs[4*i+j])
            seat(f"plate {i}.{j}",stock[1+j],pairs[4*i+2])
            seat(f"side purlin {i}.{j}",stock[5+j],pairs[4*i+j])
        seat(f"ridge chock {i}",stock[0],pairs[4*i],pairs[4*i+1])
    for i in [0,1]:
        seat(f"post {i}",posts[i],support[6+i])
        seat(f"end tie {i}",posts[2],posts[i])
        seat(f"wall plate {i}",stock[1+i],posts[2])
        seat(f"hip heel {i}",stock[3+i],stock[1+i])
        seat(f"hip head {i}",stock[3+i],stock[0])
        seat(f"short purlin {i}",stock[3+i],stock[5+i])
        seat(f"cross purlin {i}",stock[3+i],stock[8])
        seat(f"cheek foot {i}",posts[4+i],posts[3])
        seat(f"cheek lip {i}",posts[4+i],stock[0])
        seat(f"knee {i}",posts[6+i],posts[i])
        seat(f"brace {i}",posts[6+i],posts[2])
    seat("end plate on tie",stock[7],posts[2])
    seat("fork foot",posts[3],support[8])
    seat("fork tie",posts[3],posts[2])
    seat("fork bears ridge",posts[3],stock[0])
    for i,p in enumerate(rafters):
        seat(f"rafter {i} foot",p,stock[1],stock[2],stock[7])
        seat(f"rafter {i} head",p,stock[0],stock[3],stock[4])
    for i,p in enumerate(ribs):
        seat(f"lath {i}",p,*rafters)
    require(not errors,"missing physical timber bearings "+str(errors))
    print("Seating",n,"direct contacts",flush=True)

def closure(scene,spec):
    """Test the actual lath and pad contacts, and the folded top as a cover."""
    def bodies(label):
        return pieces(scene.objects[spec.name+" | "+label])
    coat=next(bodies("Laid straw"))
    fold=next(bodies("Ridge roll"))
    edge=next(bodies("Cut straw"))
    for shape in (coat,fold,edge):
        require(not shape.overlap(shape),"folded roof surface intersects itself")
    require(coat.overlap(fold) and coat.overlap(edge),"detached roof covering")
    ribs=list(bodies("End and side laths"))
    require(len(ribs)==30 and all(coat.overlap(p) for p in ribs),"lath under empty air")
    pads=bodies("Pad stones")
    cores=list(bodies("Chalk core"))
    for _ in range(9):
        p=next(pads)
        require(any(p.overlap(s) for s in cores),"pad clear of masonry")
    # A vertical ray must meet the straw itself. No credit for hitting a
    # rafter, tie, plaster return or an individual projecting stalk.
    x0,y0,x1,y1=spec.bounds
    count=0
    for x in np.linspace(x1-2.977,x1+.149,91):
        for y in np.linspace(y0-.139,y1+.139,113):
            origin=Vector((x,y,spec.z+1.97))
            require(any(p.ray_cast(origin,Vector((0,0,1)),3.84)[0] is not None
                        for p in (coat,fold)),f"straw gap at {x},{y}")
            count+=1
    print("Nine pad seats and thirty laths. Direct cover rays",count,flush=True)


def clearance(scene,spec,boxes):
    """Retain the stored sheaves, work rail and clear aisles on both layouts."""
    import holding_inside
    shell=list(scene.objects)
    stock=[]
    holding_inside.barn(stock,spec.z)
    scene.view_layers[0].update()

    def tree(obj):
        p=array(obj.data.vertices,"co",3)
        tri=array(obj.data.loop_triangles,"vertices",3,np.int32)
        return BVHTree.FromPolygons(p.tolist(),tri.tolist(),all_triangles=True)

    outside={o.name for o in shell}
    props=[(o.name,tree(o)) for o in scene.objects if o.name not in outside]
    require(props,"missing stored crop")
    for obj in shell:
        shape=tree(obj)
        for name,t in props:
            require(not shape.overlap(t),name+" overlaps "+obj.name)
    walls=np.asarray(boxes+stock)
    fixtures=json.loads(Path("fixtures/holding/paths.json").read_text(encoding="utf8"))
    fixtures["east"]=[(-12.,4.28),(-6.,4.11),(-5.38,4.22)]
    context=scene.view_layers[0].depsgraph
    for name in ("barn","stores","east"):
        route=fixtures[name]
        margin=np.inf
        for a,b in zip(route,route[1:]):
            length=np.linalg.norm(np.subtract(a,b))
            n=max(1,int(np.ceil(length/.031)))
            path=np.linspace(a,b,n+1)
            d=path[:,None,:]-np.clip(path[:,None,:],walls[:,:2],walls[:,2:])
            # Distance to a closed set changes by at most the length travelled.
            margin=min(margin,np.linalg.norm(d,axis=2).min()-.016)
            if name=="east":
                axis=np.subtract(b,a)/length
                side=np.array([-axis[1],axis[0]])
                for t in np.linspace(-.321,.321,19):
                    for z in np.linspace(.05,1.955,34):
                        origin=Vector((*np.add(a,t*side),spec.z+z))
                        hit=scene.ray_cast(context,origin,Vector((*axis,.0)),distance=length)
                        require(not hit[0],f"end bay obstructed at {origin} by {hit[4]}")
        require(margin>.32,name+" route blocked")
        print(name,"margin",round(float(margin),5),flush=True)


def main():
    ground=Ground()
    active=houses.layouts(ground)[1]
    require(active.barn and active.end_hip,"expected trial barn")
    previous=None
    for spec in (replace(active,end_hip=False),active):
        scene=bench.reset()
        houses.SKINS.clear()
        houses.ENDS.clear()
        boxes=houses.create(ground,spec)
        scene.view_layers[0].update()
        if not spec.end_hip:
            previous=boxes
        else:
            require(previous==boxes,"hip changed walking barriers")
            seating(scene)
            closure(scene,spec)
        print("Hip",spec.end_hip,"groups",len(scene.objects),"boxes",len(boxes),
              "mesh",np.sum([topology(o) for o in scene.objects],axis=0),flush=True)
        print(inspect_entrances(ground,[spec],boxes,scene),flush=True)
        print("Linked",supports(scene,ground),flush=True)
        charts(scene)
        clearance(scene,spec,boxes)


if __name__=="__main__":
    main()
