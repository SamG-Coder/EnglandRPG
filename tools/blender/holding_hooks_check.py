"""Audit H01 peg attachments, reach, clothing contacts and clear work paths."""
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import bench
import holding_baking as baking
from holding_baking_route import poses
from holding_baking_check import plan_clearance
import holding_buildings
import holding_charts
from holding_ground import Ground
import holding_hooks as hooks
import holding_inside
from holding_yard_check import array,check


def tree(xyz,tri,eps=.0):
    return BVHTree.FromPolygons(xyz.tolist(),tri.tolist(),all_triangles=True,epsilon=eps)


def geometry(o):
    mesh=o.data
    mesh.calc_loop_triangles()
    local=array(mesh.vertices,'co',3)
    tri=array(mesh.loop_triangles,'vertices',3,np.int32)
    mat=np.array(o.matrix_world)
    world=local@mat[:3,:3].T+mat[:3,3]
    return local,tri,world


def surfaces(o,local,tri,world):
    """Verify the real chart handoff and all geometrically closed edges."""
    name=o.name
    norm=array(o.data.vertices,'normal',3)
    check(np.min(np.linalg.norm(norm,axis=1))>.85,name+" invalid normal")
    a,b,c=local[tri].astype(float).transpose(1,0,2)
    area=np.linalg.norm(np.cross(b-a,c-a),axis=1)
    check(area.min()>1.e-11,name+" degenerate face")
    v=np.zeros((len(world),16),dtype=np.float32)
    v[:,:3]=world
    v[:,4:7]=norm
    v,f=holding_charts.seam(name,v,tri.ravel().copy())
    f=f.reshape(-1,3)
    check(np.array_equal(v[f,:3],world[tri].astype('f')),name+" seam moved material")
    uv=holding_charts.CORNERS.get(name)
    if uv is None:
        uv=array(o.data.attributes["holding_surface"].data,"vector",3)
    charts=uv[f].astype(float)
    ids=charts[:,:,2]
    check(np.all(ids==ids[:,:1]) and np.isin(ids,[1,3,5,13,14,19,33]).all(),
          name+" unregistered or mixed triangle")
    p,q,r=charts[:,:,:2].transpose(1,0,2)
    du,dv=(q-p).T
    su,sv=(r-p).T
    minimum=min(abs(du*sv-su*dv))
    check(minimum>1.e-12 and np.isfinite(charts).all(),name+" defective UV")
    print(name,len(tri),"triangles, charts",np.unique(ids),"minimum",minimum,flush=True)
    return len(v)


def solids(name,local,tri,world):
    """Weld only exact chart duplicates in the audit, never in the exported asset."""
    _,first,index=np.unique(local,axis=0,return_index=True,return_inverse=True)
    order=np.argsort(first)
    xyz=world[first[order]]
    f=np.argsort(order)[index.ravel()[tri]]
    edges=np.column_stack((f.ravel(),f[:,[1,2,0]].ravel()))
    forward=edges[:,0]*len(xyz)+edges[:,1]
    reverse=edges[:,1]*len(xyz)+edges[:,0]
    check(np.array_equal(np.sort(forward),np.unique(reverse)),name+" open surface")
    start,end=f.min(1),f.max(1)
    split=np.flatnonzero(np.cumsum(np.bincount(start,minlength=len(xyz))-
                                   np.bincount(end,minlength=len(xyz)))==0)
    owner=np.searchsorted(split,start)
    ids=np.argsort(owner)
    offsets=np.r_[0,np.bincount(owner).cumsum()]
    result=[]
    for i,(l,r) in enumerate(zip(np.r_[0,split[:-1]+1],split)):
        points=xyz[l:r+1]
        faces=f[ids[offsets[i]:offsets[i+1]]]-l
        a,b,c=points[faces].transpose(1,0,2)
        signed=np.einsum("ij,ij->",a-points[0],np.cross(b-a,c-a))
        check(signed>0.,f"{name} reversed island {i}")
        part=tree(points,faces,.00024)
        result.append((name,i,points.min(0),points.max(0),part))
    return result


def attachment(parts,frame):
    """Recover every supported stitch and fitting from the original blade."""
    low,high=(np.stack([p[i] for p in parts]) for i in (2,3))
    adjacent=[[] for _ in parts]
    queue=[]
    for i,(name,idx,_,_,bvh) in enumerate(parts):
        if bvh.overlap(frame):
            check(name==hooks.PEG and idx in (0,1,2),"unexpected contact with blade")
            queue.append(i)
        near=((low[:i]<=high[i]+.00051)&(high[:i]>=low[i]-.00051)).all(axis=1)
        for j in np.flatnonzero(near):
            if bvh.overlap(parts[j][-1]):
                adjacent[i].append(j)
                adjacent[j].append(i)
    check(len(queue)==3,"both pins and rail must bear against the cruck")
    seen=set(queue)
    for i in queue:
        for j in adjacent[i]:
            if j not in seen:
                seen.add(j)
                queue.append(j)
    loose=[(part[0],part[1]) for i,part in enumerate(parts) if i not in seen]
    check(not loose,"unsupported pieces "+repr(loose[:8]))
    print(len(seen),"islands connected to blade",flush=True)


def clearances(scene,groups,peg_box):
    """The upright is the only permitted piece of other art to meet either fitting."""
    frame=None
    for o in scene.objects:
        if o.name.startswith(hooks.NAME):
            continue
        corners=np.array([o.matrix_world@Vector(p) for p in o.bound_box])
        if (corners.max(0)[:2]<peg_box[:2]).any() or (corners.min(0)[:2]>peg_box[2:]).any():
            continue
        _,tri,xyz=geometry(o)
        bvh=tree(xyz,tri)
        if o.name=='H01 House | Paired crucks and ties':
            frame=bvh
            continue
        for name,part in groups.items():
            check(not bvh.overlap(part),f"{name} snagged {o.name}")
    check(frame is not None,"no H01 frame")
    for a,b in ((hooks.PEG,hooks.HOOD),(hooks.PEG,hooks.BELT),
                (hooks.HOOD,hooks.MEND),(hooks.BELT,hooks.BUCKLE)):
        check(groups[a].overlap(groups[b]),f"missing contact {a}, {b}")
    for a in (hooks.HOOD,hooks.MEND):
        for b in (hooks.BELT,hooks.BUCKLE):
            check(not groups[a].overlap(groups[b]),f"clash {a}, {b}")
    for name in (hooks.HOOD,hooks.BELT):
        check(not groups[name].overlap(groups[name]),name+" self-intersection")
    return frame


def reach(scene,boxes):
    """Geometric reach trial from the clear floor, with a 0.30 m stance radius."""
    deps=bpy.context.evaluated_depsgraph_get()
    for x in hooks.HOOKS:
        x+=hooks.ORIGIN[0]
        shoulder=Vector((x,16.798,1.383))
        target=Vector((x,17.402,1.655))
        hit=scene.ray_cast(deps,shoulder,(target-shoulder).normalized(),distance=.68)
        check(hit[0] and hit[4].name.startswith(hooks.NAME),"peg beyond reach")
        p=np.linspace([-7.35,15.806],shoulder[:2],188)
        margin=np.min(np.linalg.norm(p[:,None]-np.clip(p[:,None],boxes[:,:2],boxes[:,2:]),axis=2))
        check(margin>.31,"insufficient reach stance")
        print(hit[4].name,"reach",round((hit[1]-shoulder).length,4),"stance",round(margin,4))


def trough(ground,box):
    """Check every body position and the extended envelope of load and hands."""
    body,fwd,pivot=poses(ground)
    w,d,_=baking.HAND_CLEARANCE
    extent=w*abs(fwd[:,::-1])+d*abs(fwd)
    lo=pivot[:,:2]-extent-.012
    hi=pivot[:,:2]+extent+.012
    delta=np.maximum(.0,np.maximum(box[:2]-hi,lo-box[2:]))
    distance=np.linalg.norm(delta,axis=1).min()
    check(distance>0.,"trough or hand touches a hanging garment")
    clearance=np.linalg.norm(body-np.clip(body,box[:2],box[2:]),axis=1).min()-.012
    check(clearance>.30,"bearer reaches wall pegs")
    print(len(body),"carry poses, margins",distance,clearance,"fixture",plan_clearance(box))


def main():
    scene=bench.reset()
    ground=Ground()
    walls=holding_buildings.create(ground,holding_buildings.layouts(ground)[0])
    interior=holding_inside.make(ground)
    centre=hooks.ORIGIN
    box=next(np.asarray(b) for b in interior if b[0]<centre[0]<b[2] and b[1]<centre[1]<b[3])
    table=baking.make(ground)
    scene.view_layers[0].update()
    parts=[]
    groups={}
    n=m=k=0
    holding_charts.CORNERS.clear()
    for o in scene.objects:
        if o.name.startswith(hooks.NAME):
            local,tri,world=geometry(o)
            n+=len(local)
            m+=len(tri)
            k+=surfaces(o,local,tri,world)
            check((world[:,:2]>=box[:2]).all() and (world[:,:2]<=box[2:]).all(),
                  o.name+" not protected by collision box")
            parts.extend(solids(o.name,local,tri,world))
            groups[o.name]=tree(world,tri)
    frame=clearances(scene,groups,box)
    attachment(parts,frame)
    reach(scene,np.asarray(walls+interior+table))
    trough(ground,box)
    print(n,"source vertices",k,"native vertices",m,"triangles")


if __name__=="__main__":
    main()
