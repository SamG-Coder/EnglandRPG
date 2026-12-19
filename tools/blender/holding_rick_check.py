"""Check the optional upper rick in BlenderCLI, plus a native village if supplied."""
from pathlib import Path
import json
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import bench
import holding_fields
import holding_green
import holding_manor_ground
import holding_oven_ground
import holding_rick as rick
import holding_routes
from holding_build_check import require, topology
from holding_east_check import supports
from holding_ground import Ground
from holding_manor_check import charts, cut_ends
from holding_yard_check import array

VIEWS=(
    ((13.85,56.15,1.2011),(8.26,61.02,.60)),
    ((10.62,61.86,1.0961),(8.26,61.02,.709)),
    ((9.841,60.861,.223),(9.045,60.957,.107)),
    ((9.839,60.451,-.346),(8.874,60.762,-.438)),
    ((6.795,60.372,-.198),(7.649,60.72,-.354)),
)


def tree(p,f):
    return BVHTree.FromPolygons(p.tolist(),f.tolist(),all_triangles=True,epsilon=.00034)


def pieces(obj):
    """Recover closed islands despite the duplicated cut-face rings."""
    p=array(obj.data.vertices,"co",3)
    tri=array(obj.data.loop_triangles,"vertices",3,np.int32)
    _,first,index=np.unique(p,axis=0,return_index=True,return_inverse=True)
    order=np.argsort(first)
    xyz=p[first[order]]
    tri=np.argsort(order)[index.ravel()[tri]]
    lo,hi=tri.min(1),tri.max(1)
    ends=np.flatnonzero(np.cumsum(np.bincount(lo,minlength=len(xyz))-
                                  np.bincount(hi,minlength=len(xyz)))==0)
    ids=np.searchsorted(ends,lo)
    idx=np.argsort(ids)
    offsets=np.r_[0,np.bincount(ids).cumsum()]
    for i,(l,r) in enumerate(zip(np.r_[0,ends[:-1]+1],ends)):
        yield xyz[l:r+1],tri[idx[offsets[i]:offsets[i+1]]]-l


def bearing(scene,ground,z):
    """Test the first tier independently of contacts with the ones above it."""
    supports=[]
    for obj in (scene.objects[rick.PAD],scene.objects[rick.BED]):
        supports.append(tree(array(obj.data.vertices,"co",3),
                             array(obj.data.loop_triangles,"vertices",3,np.int32)))
    for p,f in pieces(scene.objects[rick.PAD]):
        stone=BVHTree.FromPolygons(p.tolist(),f.tolist(),all_triangles=True)
        require(not stone.overlap(stone),"self-overlapping chalk")
    count=0
    for p,f in pieces(scene.objects[rick.STORE]):
        if len(p)>200 and p[:,2].min()<z+.075:
            bvh=tree(p,f)
            require(any(bvh.overlap(s) for s in supports),"unseated bottom sheaf")
            count+=1
    require(count==14,"incomplete bearing check")
    context=bpy.context.evaluated_depsgraph_get()
    centre=np.r_[rick.CENTRE,z]
    for a in np.arange(97)*np.pi*2./97:
        radial=np.array([np.cos(a),np.sin(a),.0])
        for lift in (-.042,.024):
            origin=centre+radial*1.11+[.0,.0,lift]
            hit=scene.ray_cast(context,Vector(origin),Vector(-radial),distance=.497)
            require(hit[0],f"visible through platform at angle {a}")
    print("Direct bearing",count,"sheaves and 194 low views",flush=True)


def visibility(obj,labels):
    """Measure which stalks cover the two close views before lighting or filtering."""
    p=array(obj.data.vertices,"co",3)
    f=array(obj.data.loop_triangles,"vertices",3,np.int32)
    kinds=np.concatenate(labels)
    require(len(kinds)==len(f),"missing cut surface classes")
    raw=array(obj.data.attributes['holding_surface'].data,'vector',3)[:,2]
    require(np.all(raw[f[kinds==2,0]]==rick.CULM),"mislabelled hollow stalks")
    kinds[(kinds==0)&(raw[f[:,0]]==rick.CUT)]=3
    bvh=BVHTree.FromPolygons(p.tolist(),f.tolist(),all_triangles=True)
    for k,fov in ((2,65.),(3,78.)):
        eye,target=VIEWS[k]
        forward=(Vector(target)-Vector(eye)).normalized()
        right=forward.cross(Vector((.0,.0,1.))).normalized()
        up=right.cross(forward)
        scale=np.tan(np.radians(fov*.5))/200.
        hits=np.zeros(4,int)
        origin=Vector(eye)
        for row in range(225):
            d=forward+up*((112-row)*scale)
            for col in range(400):
                hit=bvh.ray_cast(origin,(d+right*((col-199.5)*scale)).normalized(),3.1)
                if hit[2] is not None:
                    hits[kinds[hit[2]]]+=1
        require(hits.sum()>22000 and hits[2]>.21*hits.sum(),"too little exposed straw")
        require(hits[2]+hits[1]>.46*hits.sum(),"clipped ends dominate the view")
        print("Sheaf view",k,"side, separate, hollow, clipped",hits,
              "percent",np.round(hits*(100./hits.sum()),2),flush=True)


def tied(scene):
    """Keep every clump, projecting stalk and binding with its own sheaf."""
    body=[]
    radius=0.
    labels=[]
    count=0
    for p,f in pieces(scene.objects[rick.STORE]):
        # Each course appends the broad closed sheaf, then its smaller ties
        # and stems. Work on the original solids after welding UV seams.
        if len(p)>200:
            body.append([])
        kind=0 if len(p)>100 else 1
        # The hollow has four six-sided rings, distinct from a solid stem
        # with three eight-sided rings. Test the actual throat dimensions.
        if len(p)==26 and np.count_nonzero(f==24)==6:
            rim=p[6:12]-p[6:12].mean(0)
            lip=p[12:18]-p[12:18].mean(0)
            require(.54<np.linalg.norm(lip)/np.linalg.norm(rim)<.82,"missing straw wall")
            depth=np.linalg.norm(p[12:18].mean(0)-p[18:24].mean(0))
            require(.0037<depth<.0082,"shallow or displaced straw throat")
            count+=1
            kind=2
        labels.append(np.full(len(f),kind,np.uint8))
        radius=max(radius,np.linalg.norm(p[:,:2]-rick.CENTRE,axis=1).max())
        tree=BVHTree.FromPolygons(p.tolist(),f.tolist(),all_triangles=True)
        require(not tree.overlap(tree),f"folded straw on sheaf {len(body)}")
        body[-1].append(tree)
    require(len(body)==93 and radius<1.02,"cut ends extend into walking space")
    for i,group in enumerate(body):
        linked=[group[0]]
        loose=group[1:]
        for host in linked:
            for piece in loose.copy():
                if host.overlap(piece):
                    loose.remove(piece)
                    linked.append(piece)
        require(not loose,f"{len(loose)} loose pieces on sheaf {i+1}")
    require(count>11000,"missing hollow stalks")
    print("Bound sheaves",len(body),"outer radius",round(radius,5),"open stalks",count,flush=True)
    visibility(scene.objects[rick.STORE],labels)


def materials(scene):
    """Verify both dedicated charts and check the physical grain direction."""
    import holding_craft_maps as craft
    import holding_rick_straw as straw

    surface=scene.objects[rick.STORE].data.attributes["holding_surface"]
    labels=array(surface.data,"vector",3)[:,2]
    require(set(labels)=={rick.CORD,straw.CUT,straw.CULM},"incomplete sheaf materials")
    size=0
    for code,key in straw.FAMILY.items():
        require(craft.FAMILY[code]==key,"wrong shared material registration")
        pixels,tint,rough=craft.tile(key)
        w,h,_,_,_,_=straw.SPEC[key]
        require(pixels.shape==(3,h,w,4) and np.all(pixels[:,:,:,3]==255),"invalid rick tile")
        require(.63<rough<.97 and np.all((tint>.25)&(tint<.72)),"invalid rick tint")
        red=pixels[0,:,:,0].astype(float)
        if code==straw.CUT:
            require(np.percentile(red,5)<127.,'sealed or faded cut tile')
        if code==straw.CULM:
            require(np.std(np.diff(red,axis=1))>np.std(np.diff(red,axis=0))*1.5,
                    "grain does not follow the stalks")
        size+=pixels.nbytes
    require(size<=6*1024**2,"rick tile budget exceeded")
    print("Dedicated stalk maps",size,"bytes",flush=True)


def clearance(p,walls):
    nearest=np.clip(p[:,None],walls[:,:2],walls[:,2:])
    return np.min(np.linalg.norm(p[:,None]-nearest,axis=2))


def access(ground,boxes):
    """Check the road approaches and a full orbit around the store."""
    paths=[]
    roads=ground.green.roads
    for key in ("1B","4"):
        line=roads[key]
        _,margin,_=line.project(*rick.CENTRE)
        require(abs(margin)>3.74,"encroachment on "+key)
        print(key,"centreline distance",round(abs(margin),4),flush=True)
        paths.append(line.xy)
    track=roads["4"].xy
    a=np.linspace(.0,2*np.pi,361)
    loop=np.asarray(rick.CENTRE)+np.column_stack((np.cos(a),np.sin(a)))*1.694
    distances=np.linalg.norm(track-rick.CENTRE,axis=1)
    near=track[distances.argmin()]
    target=loop[np.linalg.norm(loop-near,axis=1).argmin()]
    paths.extend((loop,np.linspace(near,target,231)))
    for path in paths:
        require(clearance(path,boxes)>.341,"crop blocks passage")
    for path in paths[-2:]:
        height=ground.height(*path.T)
        change=np.linalg.norm(np.diff(path,axis=0),axis=1)
        require(np.max(abs(np.diff(height))/change)<.531,"steep approach")
    return np.vstack(paths[-2:])


def views(scene,ground):
    context=bpy.context.evaluated_depsgraph_get()
    rays=[]
    for eye,look in VIEWS:
        require(eye[2]>ground.height(*eye[:2])+.082,"embedded camera")
        d=Vector(look)-Vector(eye)
        hit=scene.ray_cast(context,Vector(eye),d.normalized(),distance=d.length+.37)
        require(hit[0],"view misses stack")
        rays.append((Vector(eye),d.normalized(),(Vector(eye)-hit[1]).length))
        print(eye,"sees",hit[4].name,flush=True)
    return rays


def native(path,boxes,rays,walk):
    """Check previous or updated village export against the same review rays."""
    data=json.loads(path.read_text(encoding="utf-8"))
    walls=np.asarray(data["site"]["barriers"])
    keep=np.ones(len(walls),bool)
    for rect in boxes:
        keep&=~(np.abs(walls-rect)<1.e-5).all(axis=1)
    previous=walls[keep]
    margin=clearance(np.array([rick.CENTRE]),previous)
    require(margin>1.61 and clearance(walk,previous)>.368,"prior artwork blocks the stack")
    n,m=data['vertices'],data['triangles']
    v=np.memmap(path.with_suffix('.bin'),'<f4','r',shape=(n,16))[:,:3]
    f=np.memmap(path.with_suffix('.bin'),'<u4','r',shape=(m,3),offset=64*n)
    flags=np.zeros(n,np.uint8)
    for k,(lo,hi) in enumerate(((5.,15.),(55.,64.),(-1.,3.))):
        flags|=(v[:,k]<lo).astype(np.uint8)<<(2*k)
        flags|=(v[:,k]>hi).astype(np.uint8)<<(2*k+1)
    keep=(flags[f[:,0]]&flags[f[:,1]]&flags[f[:,2]])==0
    index=0
    for part in data['parts']:
        stop=index+part['triangles']
        if part['name'].startswith(rick.NAME):
            keep[index:stop]=False
        index=stop
    indices,tri=np.unique(f[keep].ravel(),return_inverse=True)
    bvh=tree(v[indices],tri.reshape(-1,3))
    for eye,direction,length in rays:
        hit=bvh.ray_cast(eye,direction,length-.002)
        require(hit[0] is None,f"blocked native review ray at {hit[0]}")
    print("Prior barrier distance",margin,"native triangles in review area",keep.sum(),flush=True)


def main():
    scene=bench.reset()
    ground=Ground()
    require(not rick.make(ground) and not len(scene.objects),"rick leaked into isolated terrain")
    ground=holding_fields.apply(holding_routes.apply(ground))
    ground=holding_oven_ground.apply(ground,"common")
    ground=holding_green.apply(ground,sites=("E1",))
    ground=holding_manor_ground.apply(ground)
    boxes=np.asarray(rick.make(ground))
    scene.view_layers[0].update()
    z=rick.level(ground)
    print("Platform",z,"boxes",len(boxes),flush=True)
    split=(rick.STORE,rick.POST)
    counts=[cut_ends(o) if o.name.endswith(split) else topology(o) for o in scene.objects]
    print("Vertices, triangles",np.sum(counts,axis=0),flush=True)
    bearing(scene,ground,z)
    materials(scene)
    tied(scene)
    walk=access(ground,boxes)
    rays=views(scene,ground)
    if len(sys.argv)>1:
        native(Path(sys.argv[1]),boxes,rays,walk)
    print("Connected",supports(scene,ground,split),flush=True)
    charts(scene)


if __name__=="__main__":
    main()
