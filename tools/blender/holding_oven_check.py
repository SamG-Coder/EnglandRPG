"""BlenderCLI regression checks for each of the two provisional oven sites."""
import argparse
from collections import Counter
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import bench
import holding_oven
import holding_oven_ground
import holding_routes
from holding_craft_maps import FAMILY
from holding_ground import Ground
from holding_oven_body import BED
from holding_yard_surface import END


def require(condition,message):
    if not condition:
        raise ValueError(message)


def inspect(obj,trial,pieces,ground):
    """Weld cut-end transitions for the edge test only. Test each solid's winding."""
    mesh=obj.data
    name=obj.name
    p=np.empty((len(mesh.vertices),3),np.float32)
    n=np.empty_like(p)
    charts=np.empty_like(p)
    mesh.vertices.foreach_get("co",p.ravel())
    mesh.vertex_normals.foreach_get("vector",n.ravel())
    mesh.attributes["holding_surface"].data.foreach_get("vector",charts.ravel())
    tri=np.empty((len(mesh.loop_triangles),3),np.int32)
    mesh.loop_triangles.foreach_get("vertices",tri.ravel())
    require(np.isfinite(p).all() and np.isfinite(n).all() and np.isfinite(charts).all(),
            name+" invalid vertex")
    require(np.min(np.linalg.norm(n,axis=1))>.97,name+" invalid normal")
    codes=charts[tri,2]
    require(obj["oven_trial"]==trial and np.all(codes==codes[:,:1]),name+" mixed map")
    kinds=set(np.unique(codes))
    require(kinds.issubset(FAMILY) and obj["holding_material"] in {FAMILY[i] for i in kinds},
            name+" missing surface label")
    chip = name.removeprefix("Common oven | ") in ("Cold sweepings","Split fuel","Tread chalk")
    if chip:
        # The chip rims also split at their top and underside charts.
        from holding_tread_check import measure, surface
        require(len(kinds)==1,name+" unexpected chips in surface family")
        a,b,c=charts[tri,:2].astype(float).transpose(1,0,2)
        u,w=b-a,c-a
        area=abs(u[:,0]*w[:,1]-u[:,1]*w[:,0])
        require(area.min()>1.e-12,name+" degenerate fragment chart")
        measure(ground,surface(ground,p),p,tri,next(iter(kinds)))
    if END in kinds or chip:
        # A central fan and its duplicate rim have no topological connection
        # to the stock before welding. Map each cut back to its parent ring.
        _,first,key=np.unique(p,axis=0,return_index=True,return_inverse=True)
        tri=first[key.ravel()[tri]]
    # Vertices of each solid are contiguous even after YardGroup inserts
    # the duplicate cut-end rings next to the central fan vertices.
    first,last=tri.min(1),tri.max(1)
    boundary=np.bincount(first,minlength=len(p))-np.bincount(last,minlength=len(p))
    boundary=np.cumsum(boundary)
    start=(boundary>0)&(np.r_[0,boundary[:-1]]==0)
    ids=start.cumsum()-1
    island=ids[first]
    a,b,c=p[tri].astype(float).transpose((1,0,2))
    normal=np.cross(b-a,c-a)
    require(np.linalg.norm(normal,axis=1).min()>1.e-11,name+" collapsed face")
    origin=p[np.unique(ids,return_index=True)[1]]
    signed=np.bincount(island,weights=np.einsum("ij,ij->i",a-origin[island],normal))
    require(signed.min()>0.,name+" inverted piece "+str(signed.argmin()))
    x=tri.ravel().astype(np.int64)
    y=tri[:,[1,2,0]].ravel().astype(np.int64)
    edges=np.minimum(x,y)*len(p)+np.maximum(x,y)
    order=np.argsort(edges)
    left,right=order[::2],order[1::2]
    require(np.array_equal(edges[left],edges[right]) and np.all(x[left]==y[right])
            and np.all(edges[left[:-1]]!=edges[left[1:]]),name+" unpaired edge")
    if pieces is not None:
        # One tree per solid lets contact checks skip the many distant
        # pairs and avoids treating shared edges as evidence of support.
        order=np.argsort(island)
        row=np.r_[0,np.bincount(island).cumsum()]
        ends=(boundary==0)&(np.r_[0,boundary[:-1]]>0)
        for i,(left,right) in enumerate(zip(np.flatnonzero(start),np.flatnonzero(ends))):
            xyz=p[left:right+1]
            faces=tri[order[row[i]:row[i+1]]]-left
            tree=BVHTree.FromPolygons(xyz.tolist(),faces.tolist(),
                                      all_triangles=True,epsilon=.00045)
            pieces.append((name.removeprefix("Common oven | "),xyz.min(0),xyz.max(0),tree))
    return (len(p),len(tri),len(signed))


def contact(ground,pieces):
    """Require a spatial contact path to ground and specific tool supports."""
    low=np.stack([x[1] for x in pieces]).astype(float)
    high=np.stack([x[2] for x in pieces]).astype(float)
    links=[[] for _ in pieces]
    for i,(_,_,_,tree) in enumerate(pieces):
        candidates=(high[:i]>=low[i]-.00091)&(low[:i]<=high[i]+.00091)
        for j in np.flatnonzero(candidates.all(axis=1)):
            if tree.overlap(pieces[j][3]):
                links[i].append(j)
                links[j].append(i)
    xy=.5*(low[:,:2]+high[:,:2])
    clearance=low[:,2]-ground.height(*xy.T)
    queue=list(np.flatnonzero(clearance<=.001))
    seen=set(queue)
    for i in queue:
        for j in links[i]:
            if j not in seen:
                queue.append(j)
                seen.add(j)
    pairs={"Fired tiles":"Tile battens","Drawn linen":"Bench and tray",
           "Waiting dough":"Bench and tray","Peel and rake":"Tool rests",
           "Mouth stop":"Flat bedding stones"}
    for i,(name,_,_,_) in enumerate(pieces):
        require(i in seen,f"floating piece of {name} at {low[i]}")
        if name in pairs:
            require(any(pieces[j][0]==pairs[name] for j in links[i]),
                    f"{name} needs contact with {pairs[name]} near {low[i]}")
    print("Support",len(seen),"solids linked to graded earth",flush=True)


def grading(base, ground, origin):
    """One spur only. Preserve the routed hillside across the lane."""
    x0, y0, level = origin
    x, y, z = ground.xyz.T
    region = (abs(y-y0) < 3.) & (x > x0-25.) & (x < x0-8.)
    ids = np.flatnonzero(region)
    west = ids[x[ids] <= base.lane_x(y[ids])]
    require(len(west) > 100, "missing opposite bank samples")
    a, b = x[west], y[west]
    for field in ("_cover", "sward"):
        original = base._lookup(a, b, getattr(base, field))
        require(np.max(abs(getattr(ground, field)[west]-original)) < 1.e-6,
                "spur beyond the lane in "+field)
    require(np.max(abs(z[west]-base.height(a,b))) < 2.e-6,
            "oven grading cut the opposite hill")
    offsets = np.array([-1.10, .0, 1.10])[:,None]
    yy = y0+np.linspace(-2.,2.,49)
    xx = base.lane_x(yy)+offsets
    require(np.max(abs(ground.height(xx,yy)-base.height(xx,yy))) < 2.e-6,
            "oven grading changed the wheel beds")
    # Traverse the intended approach, including the shoulder and the
    # transition from the walking surface to the level loading area.
    xx = np.linspace(float(base.lane_x(y0))+1.31, x0-1.38, 181)
    yy = np.linspace(-.32,.32,5)[:,None]+y0
    path = ground.height(xx, yy)
    require(np.max(abs(path[:,-1]-level)) < 1.e-5, "oven entrance datum")
    require(ground.cover(xx, yy).max() < .35, "missing eastern approach")
    grade = np.max(abs(np.diff(path, axis=1)/np.diff(xx)))
    require(grade < .36, "sharp lip on the approach")
    print("Approach", len(west), "unaltered uphill samples,",
          path.size, "entry samples, steepest interval", round(grade,3))


def access(scene,origin,boxes):
    context=bpy.context.evaluated_depsgraph_get()
    obstacles=np.asarray(boxes)
    hits=Counter()

    def ray(a,b,what,closed=False):
        d=Vector(b)-Vector(a)
        hit=scene.ray_cast(context,Vector(a+origin),d.normalized(),distance=d.length)
        require(hit[0]==closed,f"{what} from {a} to {b}, hit {hit[4]}")
        hits[what]+=1
        return hit

    # Standing approach from the western hardstanding and two work stations.
    for a,b in (((-3.64,.0),(-1.342,.0)),((-1.578,.0),(-1.578,1.698)),
                ((-1.723,.0),(-1.723,-1.531))):
        for pos in np.linspace(np.array(a),np.array(b),33):
            here=pos+origin[:2]
            closest=np.clip(here,obstacles[:,:2],obstacles[:,2:])
            require(np.linalg.norm(closest-here,axis=1).min()>.30,"blocked approach "+str(pos))
            hits["collision"]+=1
        for v in np.linspace(-.30,.30,13):
            for z in np.linspace(.055,1.921,22):
                side=np.array([.0,v]) if a[1]==b[1] else np.array([v,.0])
                ray((*np.add(a,side),z),(*np.add(b,side),z),"walk")
    for x in np.arange(-2.66,2.70,.149):
        for y in np.arange(-3.06,3.11,.143):
            ray((x,y,1.95),(x,y,6.46),"covered",True)
    # A peel carrying one of the small rounds passes the arch. End rays
    # must meet the clay shell, and a floor is present directly underneath.
    for y in np.linspace(-.157,.157,13):
        for z in np.linspace(BED+.047,BED+.158,9):
            ray((-1.92,y,z),(2.123,y,z),"loading")
            rear=ray((2.123,y,z),(2.487,y,z),"closed back",True)
            require(rear[4].name in ("Common oven | Clay dome","Common oven | Fired baking floor"),
                    "gap behind oven "+rear[4].name)
        for x in np.linspace(-.757,2.079,33):
            ray((x,y,BED+.045),(x,y,BED-.016),"baking floor",True)
    return dict(hits)


def pack(path,ground,origin):
    """Test the actual native vertex and map records, without rendering."""
    import holding_charts
    import holding_ground_detail
    import holding_materials
    from holding import SUN
    path.parent.mkdir(parents=True,exist_ok=True)
    ground.make()
    data=bench.setup_view((origin+[-6.,0.,1.6]).tolist(),(origin+[0.,0.,1.38]).tolist(),77.,SUN)
    holding_charts.CORNERS.clear()
    bench.export(path,data,seam=holding_charts.seam)
    holding_ground_detail.apply(path,data,ground)
    holding_materials.pack(path,data,{})
    nv,nt=data["vertices"],data["triangles"]
    binpath=path.with_suffix(".bin")
    v=np.memmap(binpath,"<f4","r",shape=(nv,16))
    tri=np.memmap(binpath,"<u4","r",shape=(nt,3),offset=64*nv)
    total=0
    first=0
    minimum=np.inf
    for part in data["parts"]:
        name=part["name"]
        faces=tri[first:first+part["triangles"]]
        first+=len(faces)
        if not name.startswith("Common oven | "):
            continue
        corners=v[faces,12:15].astype(float)
        require((corners[:,:,2]==corners[:,:1,2]).all(),name+" mixed chart")
        a,b,c=corners[:,:,:2].transpose((1,0,2))
        u,w=b-a,c-a
        area=abs(u[:,0]*w[:,1]-u[:,1]*w[:,0])
        require(np.isfinite(area).all() and area.min()>1.e-12,name+" degenerate packed chart")
        minimum=min(minimum,area.min())
        total+=len(faces)
    require(total>0,"no packed oven")
    print("Packed",total,"oven triangles, minimum UV determinant",minimum,flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack",type=Path,help="Also write and check native exports here")
    args=parser.parse_args(sys.argv[1:])
    base=holding_routes.apply(Ground())
    for trial,xyz in holding_oven_ground.SITES.items():
        scene=bench.reset()
        origin=np.array(xyz)
        ground=holding_oven_ground.apply(base,trial)
        grading(base,ground,origin)
        obstacles=holding_oven.make(ground)
        pieces=[]
        stats=np.sum([inspect(o,trial,pieces,ground) for o in scene.objects],axis=0)
        print(trial,len(scene.objects),"groups,",*stats,"vertices / triangles / solids",
              len(obstacles),"collision rectangles",flush=True)
        require(len(pieces)==stats[2],"contact inventory")
        contact(ground,pieces)
        pieces.clear()
        print("Access",access(scene,origin,obstacles),flush=True)
        if args.pack:
            pack(args.pack/("oven-"+trial),ground,origin)


if __name__=="__main__":
    main()
