"""Check the exposed coats, timber fittings and church roof without an export."""
import argparse
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import bench
from holding_build_check import require, topology
import holding_buildings as houses
from holding_build_parts import SKINS
from holding_charts import seam
import holding_church as church
from holding_church_check import point
from holding_church_envelope import FALL, NAVE, NORTH_AISLE, SOUTH_AISLE, TOWER_HALF
from holding_church_slate import beds
from holding_east_check import supports
from holding_ground import Ground
from holding_manor_check import charts
from holding_routes import apply
from holding_yard_check import array


def west_row():
    ground=Ground()
    for spec in houses.layouts(ground):
        scene=bench.reset()
        boxes=houses.create(ground,spec)
        totals=np.sum([topology(o) for o in scene.objects],axis=0)
        connected=supports(scene,ground)
        print(spec.name,totals.tolist(),len(boxes),"boxes",connected,"solids",flush=True)
        charts(scene)


def graduated():
    """Include the transitions between individually fitted nave sections."""
    for edge in (-SOUTH_AISLE+.241,NORTH_AISLE+.218):
        portions=[(.0,TOWER_HALF-.036),(TOWER_HALF-.047,NAVE+.223),
                  (NAVE+.21,edge)]
        gauge=np.concatenate([np.diff(beds(a,b,FALL)) for a,b in portions])
        require(np.min(np.diff(gauge))>-1.e-10,"larger roof stone above smaller one")
        require(gauge.max()>1.35*gauge.min(),"uniform slate gauge")


def plates(scene):
    """Whole-object BVH overlap. Aperture coverage alone misses hovering slates."""
    def mesh(label):
        obj=scene.objects["St Martin's | "+label]
        p=array(obj.data.vertices,"co",3)
        tri=array(obj.data.loop_triangles,"vertices",3,np.int32)
        tree=BVHTree.FromPolygons(p.tolist(),tri.tolist(),all_triangles=True,epsilon=.00032)
        return obj,tree,p,tri
    bed=mesh("Slate beds")[1]
    obj,slates,p,tri=mesh("Stone slates")
    low,high=tri.min(1),tri.max(1)
    events=np.bincount(low,minlength=len(p))-np.bincount(high,minlength=len(p))
    end=np.flatnonzero(events.cumsum()==0)
    start=np.r_[0,end[:-1]+1]
    owner=np.searchsorted(end,low)
    contacts=bed.overlap(slates)
    hit=np.unique(owner[[j for _,j in contacts]])
    require(len(hit)==len(start),f"{len(start)-len(hit)} slates clear of the bed")
    a,b,c=p[tri].astype(float).transpose((1,0,2))
    signed=np.einsum("ij,ij->i",a-p[start[owner]],np.cross(b-a,c-a))
    volumes=np.bincount(owner,weights=signed)/6.
    require(volumes.min()>.0,"inverted roof plate")
    source=np.zeros((len(p),16),"f")
    source[:,:3]=p
    v,ids=seam(obj.name,source,tri.copy().ravel())
    _,uv,pos=SKINS[obj.name]
    require(np.array_equal(pos,v[:,:3]),"unregistered slate seam")
    ids=ids.reshape(-1,3)
    require(np.array_equal(p[tri],pos[ids]),"slate position changed")
    a,b,c=uv[ids].astype(float).transpose((1,0,2))
    x,y=b-a,c-a
    area=abs(x[:,0]*y[:,1]-x[:,1]*y[:,0])
    require(np.isfinite(area).all() and area.min()>1.e-12,"collapsed slate chart")
    return len(hit),area.min()


def arcades(scene):
    """An internal wall head must never show through a sloping roof."""
    ctx=bpy.context.evaluated_depsgraph_get()
    count=0
    for sign in (-1.,1.):
        for v in sign*np.arange(NAVE-.394,NAVE+.263,.031):
            for u in np.arange(-6.013,3.469,.112):
                hit=scene.ray_cast(ctx,point((u,v),11.24),Vector((.0,.0,-1.)),distance=8.)
                labels=("St Martin's | Slate beds","St Martin's | Stone slates")
                require(hit[0] and hit[4].name in labels,
                        f"uncovered plate over {u},{v} at {hit[4]}")
                count+=1
    return count


def stone():
    graduated()
    ground=apply(Ground())
    for variant in ("apse","rebuilt"):
        scene=bench.reset()
        church.make(ground,variant)
        scene.view_layers[0].update()
        hits,minimum=plates(scene)
        print(variant,hits,"seated slates",arcades(scene),"rays over arcades",
              "minimum slate UV determinant",minimum,flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--part",choices=["both","west","church"],default="both")
    args=parser.parse_args(sys.argv[1:])
    if args.part!="church":
        west_row()
    if args.part!="west":
        stone()
