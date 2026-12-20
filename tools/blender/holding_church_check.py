"""BlenderCLI tests for the two east-end alternatives. No render required."""
from collections import Counter
from pathlib import Path
import sys

import bpy
from mathutils import Vector
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import bench
import holding
import holding_buildings
import holding_routes
import holding_church as church
from holding_build_check import require, topology
from holding_ground import Ground
from holding_church_envelope import east, nave, NAVE, TOWER_HALF, TOWER_HEIGHT
from holding_routes import CHURCH, NORTH, SOUTH, church_xy


def point(p,z):
    x,y=church_xy(*p)
    return Vector((x,y,z+CHURCH[2]))


def check_sills(context,variant):
    """Catch wedges in the inner skin, including the curved apse wall."""
    from mathutils.bvhtree import BVHTree
    from holding_church_openings import catalogue
    skin=BVHTree.FromObject(bpy.data.objects["St Martin's | Renders and reveals"],context)
    rays=0
    for light in catalogue(variant):
        if light.sill<=0.:
            continue
        cx,cy,_,dx,dy,_=light.rectangle()
        half=np.hypot(dx,dy)
        tangent=Vector((dx/half,dy/half,0.))
        outward=Vector((dy/half,-dx/half,0.))
        for below in (.135,.17,.211,.258,.304,.35):
            origin=Vector((cx,cy,CHURCH[2]+light.sill-below))-1.09*outward
            for sign in (-1,1):
                last=None
                for offset in np.linspace(-.111,.415,35):
                    p=origin+tangent*float(sign*(half+offset))
                    _,_,_,distance=skin.ray_cast(p,outward,1.)
                    where=f"{light.zone} {light.s}, {sign}, {offset:.3f}, {below}"
                    require(distance is not None,"missing inner wall under sill "+where)
                    require(last is None or abs(distance-last)<.038,
                            "split wall under sill "+where)
                    last=distance
                    rays+=1
    return rays


def check_route(scene,ground,barriers,variant):
    walls=np.asarray(barriers)
    require(np.isfinite(walls).all() and np.all(walls[:,:2]<walls[:,2:]),"bad wall boxes")
    context=bpy.context.evaluated_depsgraph_get()
    counts=Counter()
    counts['under-sill rays']=check_sills(context,variant)

    def cast(a,b):
        d=b-a
        hit,location,_,_,obj,_=scene.ray_cast(context,a,d.normalized(),distance=d.length)
        return obj.name if hit else None

    def walking(a,b):
        line=np.linspace(a,b,199)
        xy=np.stack(church_xy(*line.T),axis=1)
        delta=xy[:,None,:]-np.clip(xy[:,None,:],walls[None,:,:2],walls[None,:,2:])
        near=np.linalg.norm(delta,axis=2).min()
        require(near>.245,f"impassable collider at {a} to {b}, {near:.3f}")
        counts["collision positions"]+=len(line)
        step=np.subtract(b,a)
        across=np.array([step[1],-step[0]])/np.linalg.norm(step)
        for r in np.linspace(-.244,.244,7):
            for z in np.linspace(.12,1.931,18):
                block=cast(point(a+across*r,z),point(b+across*r,z))
                require(block is None,f"{block} at {a} to {b}, {r:.3f}, {z:.3f}")
                counts["clear movement rays"]+=1

    # Check real stone and the exact sets delivered to the two eye zones.
    choices=church.all_apertures(variant)
    require(len(choices)==(21 if variant=='apse' else 23),"unexpected opening count")
    require(len(set(map(tuple,choices)))==len(choices)<=24,"duplicate or excess openings")
    if variant=='apse':
        site={}
        holding.exposure(site,('church',),ground)
        rooms=site['interiors']
        require(len(rooms)==4 and all(r['openings']==choices for r in rooms),
                "all church zones need the complete, ordered physical openings")
        def covered(u, v, z):
            for box in rooms:
                x, y, h = box['center']
                a, b = holding_routes.church_uv(x, y)
                if np.all(np.abs([a-u, b-v, h-CHURCH[2]-z]) <= box['half']):
                    return True
            return False

        require(covered(1.25, 7.70, 2.06) and covered(-4.6, -7.18, 3.),
                "window reveals outside indoor lighting")
        require(not covered(-8.3, NAVE+.4, 1.6), "north entrance extends outside")
        for room, top in zip(rooms, (nave(0.), nave(0.), east(0.), TOWER_HEIGHT), strict=True):
            z = room["center"][2]-CHURCH[2]
            require(abs(z+room["half"][2]-top) < 1.e-5, "ridge outside receiver volume")
            require(abs(z-room["half"][2]+.37) < 1.e-5, "indoor floor datum moved")
    for record in choices:
        cx,cy,cz,hx,hy,hz=record
        centre=np.array([cx,cy,cz])
        edge=np.array([hx,hy,0.])
        normal=np.array([hy,-hx,0.])/np.linalg.norm(edge)
        require(np.isfinite(record).all() and hz>.0 and np.isfinite(normal).all(),
                "degenerate opening")
        clear=0
        for x in (-.71,-.42,-.19,.19,.42,.71):
            for z in (-.614,-.418,-.257,.091,.367):
                p=centre+x*edge+np.array([0.,0.,z*hz])
                clear+=int(cast(Vector(p-1.025*normal),Vector(p+.334*normal)) is None)
        require(clear>0,f"blocked sampling plane {record}")
        counts["open sampling planes"]+=1
        counts["clear aperture rays"]+=clear

    walking((SOUTH[0],-9.89),(SOUTH[0],0.))
    walking((NORTH[0],6.68),(NORTH[0],0.))
    walking((-10.18,0.),(10.003,0.))
    walking((-10.36,-5.478),(1.694,-5.478))
    walking((-4.15,-.16),(-4.15,5.867))
    walking((-4.12,5.979),(.351,5.979))
    if variant=='rebuilt':
        walking((5.057,9.164),(5.057,.47))
        walking((5.079,-5.371),(5.079,-.15))
        walking((-1.419,6.217),(6.866,6.217))
    for u,v in (SOUTH,NORTH):
        r=np.linspace(-.29,.29,17)[:,None]
        d=np.linspace(-1.254,1.354,36)
        x,y=church_xy(u+r,v+d)
        require(np.max(abs(ground.height(x,y)-CHURCH[2]))<.019,
                f"threshold ground mismatch at {u}, {v}")
        counts["threshold heights"]+=x.size
    for u,v in ((-6.35,-6.145),(-8.30,3.711),(-9.27,1.107),(-2.51,-2.626),
                (-3.114,6.814),(-.21,-6.146),(6.43,1.41),(10.211,-.773)):
        hit=cast(point((u,v),.199),point((u,v),.003))
        require(hit and ("Flags" in hit or "Floor beds" in hit),f"floor gap at {u},{v}")
        counts["floor rays"]+=1
    # Probe dense vertical fans through the nave, aisles and chancel.
    for u in np.arange(-11.856,15.103,.304):
        for v in np.arange(-6.717,7.154,.299):
            if u>3.57:
                if variant=='apse':
                    if np.hypot(max(0.,u-10.2),v)>3.192:
                        continue
                elif abs(v)>3.141 and not (u<9.47 and v>4.143):
                    continue
            if u<-7.06 and v>3.496:
                continue
            require(cast(point((u,v),1.942),point((u,v),14.31)),
                    f"open roof at {u:.3f}, {v:.3f}")
            counts["roof rays"]+=1
    # The vertical fan also hits walls and trusses. Probe just the roof
    # near its joins, from below at three angles, independent of windows.
    for profile, lo, hi, seams in (
            (nave, -10.43, 3.50, (0., TOWER_HALF-.047, NAVE+.216)),
            (east, 4.08, 9.96, (0.,))):
        for seam in seams:
            for v in ((seam, -seam) if seam else (0.,)):
                for u in np.linspace(lo, hi, 401):
                    for du, dv in ((.11, .23), (-.13, -.28), (0., .001)):
                        a = point((u-du, v-dv), profile(v)-.68)
                        b = point((u+du, v+dv), profile(v)+.68)
                        require(cast(a,b), f"open roof seam at {u:.3f}, {v:.3f}")
                        counts["roof joint rays"] += 1
    return dict(counts)


def check_pack(output):
    data={}
    bench.export(output,data)
    holding_buildings.pack(output,data)
    church.pack(output,data)
    records=holding_buildings.MATERIALS | church.MATERIALS
    addresses={rec['address'] for rec in records.values()}
    require(set(church.MATERIALS)=={'limewash','ashlar','flagstone','lime_mortar'},
            "missing church material")
    require(all(rec['address']%16==0 for rec in church.MATERIALS.values()),
            "unaligned church map")
    verts=np.memmap(output.with_suffix('.bin'),'<f4','r',shape=(data['vertices'],16))
    require(np.isfinite(verts).all() and set(np.unique(verts[:,14]))==addresses,
            "invalid church material bindings")
    require(np.all((verts[:,8:11]>0.) & (verts[:,8:11]<=2.)),"invalid church colour")
    del verts
    print("Mapped",data['vertices'],"vertices across",sorted(records),flush=True)


def main():
    ground=holding_routes.apply(Ground())
    if len(sys.argv)>2:
        raise ValueError("Optional argument is an output directory for the pack test")
    for variant in ('apse','rebuilt'):
        scene=bench.reset()
        barriers=church.make(ground,variant)
        scene.view_layers[0].update()
        stats=np.sum([topology(o) for o in bpy.data.objects],axis=0)
        charts=church.SKINS|church.LAYOUTS
        require(set(charts)=={o.name for o in bpy.data.objects},"missing material chart")
        for obj in bpy.data.objects:
            tag,uv,pos=charts[obj.name]
            require(tag==obj.get('holding_material') and variant==obj.get('east_end') and
                    len(uv)==len(pos)==len(obj.data.vertices) and np.isfinite(uv).all(),
                    "church chart mismatch "+obj.name)
        print(variant,stats.tolist(),len(barriers),"boxes",
              dict(Counter(row[0] for row in charts.values())),flush=True)
        print("Verified",check_route(scene,ground,barriers,variant),flush=True)
        if len(sys.argv)>1:
            folder=Path(sys.argv[1])
            folder.mkdir(parents=True,exist_ok=True)
            check_pack(folder/"church-check")


if __name__=="__main__":
    main()
