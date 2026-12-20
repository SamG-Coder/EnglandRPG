"""J01. A partial Wharram profile, a conjectural complete vessel.

Run in BlenderCLI. All profile dimensions below are in mm. See docs/history/jug.md.
"""
import math
from pathlib import Path
import sys

import bpy
import bmesh
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench

# Outside, in section. Measured bands are at z=195, 274–303 and 310–370.
# The bearing ring, missing belly, lip and pouring side are hypotheses.
OUT = [
    (1,5.8),(42,5.3),(68,4.8),(78,3.6),(83,1),(86,0),(92,0),(95,1.3),
    (97,4),(97.6,7),(96.4,10.3),(93.5,12.8),(94,15),(102,21),(118,34),
    (133,51),(148,73),(161,100),(168,125),(170.5,149),(170.7,163),
    (169.5,181),(165.7,199),(159,217),(147,237),(131,255),(112,269),
    (98,276),(94,277.9),(92,279.4),(91.9,281),(90.8,282.4),(89,282.5),
    (87,282.3),(80,285.5),(77,287.6),(76.4,289.6),(75,291.2),(73.2,291.2),
    (70.6,291.5),(63,295.2),(55,300),(51.4,305),(49.3,314),(48.3,331),
    (48.6,347),(50.4,365),(52.6,377),(55.7,384),(59.5,389),(60.7,392.4),
    (60,395),(57,397),(54,397.2),(51.7,395.7),(50.5,392.2)]
INSIDE = [
    (48,387),(45,378),(42.1,364),(40.5,346),(40.5,330),(41.8,312),
    (44.2,302),(50,294),(60,288),(76,279.7),(94,271),(108,263),(126,249),
    (141,232),(152.6,213),(159.2,194),(162.6,174),(163,149),(160.5,126),
    (154,102),(141,78),(126,56),(109,37),(94,25),(82,18),(62,15.4),(31,15),(1,15.8)]
PI = math.pi
sin, cos = np.sin, np.cos


def ramp(a,b,x):
    f=np.clip((x-a)/(b-a),0,1)
    return f*f*(3-2*f)


def spline(points,step):
    """Cubic Hermite interpolation at near-uniform meridional spacing."""
    p=np.asarray(points,dtype=float)
    distances=np.linalg.norm(np.diff(p[:,:2],axis=0),axis=1)
    d=np.r_[0,np.cumsum(distances)]
    tangent=np.gradient(p,d,axis=0)
    rings=[]
    for i,length in enumerate(distances):
        t=np.arange(max(3,math.ceil(length/step)),dtype=float)[:,None]
        t/=len(t)
        u=1-t
        rings.append(p[i]*(1+2*t)*u*u + p[i+1]*(1+2*u)*t*t +
                     length*t*u*(tangent[i]*u-tangent[i+1]*t))
    return np.vstack([*rings,p[-1:]])


def fan_caps(bm,sides):
    # Narrow ears of a nearly circular N-gon can become collinear when
    # placed in float32. Only use the fan on the two convex end rings.
    caps=[f for f in bm.faces if len(f.verts)==sides]
    if sides<=4 or len(caps)!=2:
        raise ValueError("Expected a pair of intact circular end rings")
    bmesh.ops.poke(bm,faces=caps,center_mode='MEAN')


def split_pads(seam):
    # The union leaves a few two-edge vertices between a quad and an
    # irregular pad. If both polygons clip off the same ear, their triangles
    # coincide with opposite winding. Force the other diagonal on the quad.
    for v in seam:
        if v.is_valid and len(v.link_edges)==2:
            quad=next((face for face in v.link_faces if len(face.verts)==4),None)
            if quad is not None:
                ring=list(quad.verts)
                bmesh.utils.face_split(quad,v,ring[(ring.index(v)+2)%4])


def solid(name,xyz,*,radial_caps=False,fired_chart=False):
    rows,n,_=xyz.shape
    i=np.arange((rows-1)*n)
    j=i+1-(i%n==n-1)*n
    faces=np.column_stack([i,j,j+n,i+n]).tolist()
    faces.extend([list(range(n-1,-1,-1)),list(range((rows-1)*n,rows*n))])
    obj=bench.mesh(name,(xyz.reshape(-1,3)*.001).tolist(),faces)
    if fired_chart:
        # Turn the shell and pull the strap in their own directions. The
        # continuous point chart survives the union and the pressed pads.
        from holding_yard_surface import chart
        from holding_craft_maps import CLAY
        uv=chart(xyz*.001,around=True)
        attr=obj.data.attributes.new("holding_surface","FLOAT_VECTOR","POINT")
        attr.data.foreach_set("vector",np.column_stack((uv,np.full(len(uv),CLAY))).astype('f').ravel())
    if radial_caps:
        bm=bmesh.new()
        bm.from_mesh(obj.data)
        fan_caps(bm,n)
        bm.to_mesh(obj.data)
        bm.free()
    if obj.data.validate():
        raise ValueError("Invalid topology in "+name)
    return obj


def throw(*,artist=False):
    section=spline(OUT+INSIDE,1.48)
    radius,z=section.T[:,:,None]
    a=np.arange(544)[None,:]*2*PI/544
    # Off-centre thrown wall, faint continuous turning ridges, a pulled lip.
    lift=ramp(1,25,z)
    pour=np.exp(-((cos(a)+1)*24)**2)*ramp(361,401,z)
    runout=lift*(1.05*sin(2*a+.012*z)+.57*cos(3*a+.04*z)+.21*sin(7*a-.02*z))
    rhythm=.66+.27*sin(z*.15+1.3*sin(a))+.12*cos(4*a+.09*z)
    ripple=rhythm*(.226*sin(z*.52+a+.71*sin(3*a)+1.3*cos(z*.16))+.104*sin(z*1.29+a))
    # Thumbing at the base. The scallops are in the material, including the return.
    toe=np.exp(-((z-7.5)/5.3)**2)*ramp(79,94,radius)
    thumb=(.5+.5*cos(29*a+1.08*sin(5*a)+.75*sin(7*a)+.24*z))**1.65
    r=radius+ramp(10,35,radius)*(runout+13*pour+lift*ripple+toe*(.4-2.3*thumb))
    h=z+lift*(.76*cos(2*a+.033*z)+.37*sin(5*a+.01*z))*ramp(1,63,radius)
    h+=ramp(338,399,z)*(1.52*sin(3*a+.8)+.63*cos(5*a-.7))-3.3*pour
    h+=.85*toe*thumb
    # Thumb impressions compress the upper clay around the ribbed pad.
    press=np.zeros_like(h)
    for ay,az,width in [(-18,374,5.7),(-5,377,6.1),(9,375,5.0),(21,369,5.2)]:
        d=((49*a-ay)/width)**2+((h-az)/6.2)**2
        press+=(2.1*np.exp(-d)-.55*np.exp(-.24*d))
    r-=press
    h-=h.min()
    x=r*cos(a)+lift*1.6*sin(z*.019)
    y=r*sin(a)+lift*1.4*cos(z*.023)
    xyz=np.stack([x,y,h],axis=-1)
    lip=np.argmax(h.mean(axis=1))
    # Intersect each descending inside meridian with a horizontal spill plane.
    # Sum the frusta between successive rings by integrating in polar wedges.
    inner=xyz[lip:]
    spill=h[lip].min()
    def capacity(level):
        z0=np.minimum(inner[:-1,:,2],level)
        z1=np.minimum(inner[1:,:,2],level)
        r0,r1=np.linalg.norm(inner[:,:,:2],axis=2)[:-1],np.linalg.norm(inner[:,:,:2],axis=2)[1:]
        return float(PI*np.mean(np.sum((z0-z1)*(r0*r0+r0*r1+r1*r1)/3,axis=0))/1e6)
    print("Estimated litres under lip",capacity(spill),"at 100 mm",capacity(100))
    shell=solid("J01 | Wheel-thrown wall and foot",xyz,fired_chart=artist)
    shell["estimated_spill_litres"]=capacity(spill)
    return shell,xyz[:lip]


def pull(profile,*,artist=False):
    # X, Z and two radii in the plane normal to the spine.
    track=spline([(46,359,26,20),(51,359,26.2,19.6),(59,358,21,16.5),
                  (72,356,16.5,14.9),(91,351,14.9,14.5),(112,341,14.2,14.1),
                  (128,326,14,14.2),(139,305,14.6,14.2),(146,281,15,14.5),
                  (151,260,16.1,13.8),(154,247,19.6,12.7),(157.6,235,24,11.5),
                  (160,224,30,8.1),(161,215,33,5),(162,207,31,1.4)],.94)
    x,z,w,h=track.T[:,:,None]
    t=np.linspace(0,1,len(x))[:,None]
    a=np.arange(128)[None,:]*2*PI/128
    dx,dz=np.gradient(x,axis=0),np.gradient(z,axis=0)
    length=np.hypot(dx,dz)
    rib=a*11+.4*sin(3*a)+.72*sin(t*6.1)
    ridges=.72*cos(rib)+.20*cos(2*rib)+.13*sin(a*4+t*13)
    # Pressed tongues of clay at both terminals. Flatten the lower face
    # into the local shoulder curve so the return stops within the wall.
    y=(w+ridges)*cos(a)+.88*sin(8*t)
    relief=(h+ridges)*sin(a)
    sx=x-dz/length*relief
    sz=z+dx/length*relief
    pad=ramp(.705,.93,t)
    sz=sz*(1-pad)+z*pad
    sz+=pad*(2.5*sin(y*.25)+4.2*(y/34)**2)*ramp(1,.968,t)
    edge_x,edge_z=profile[:,0,0],profile[:,0,2]
    radius=np.interp(sz,edge_z,edge_x)
    well=(.5+.5*cos(5*PI*y/32+.35*sin(.3*sz)))**2
    # Keep paired sides strictly ordered as the lower pad flattens out.
    width=w+.55*cos(5*PI*t)
    y=y*(1-pad)+pad*width*cos(a)
    surface=np.sqrt(np.maximum(0,radius**2-y*y))
    depth=h*(1-.28*well)
    pressed=surface+depth*sin(a)+(depth-2.9)*ramp(1,.946,t)-2.9*ramp(.946,1,t)
    sx=sx*(1-pad)+pressed*pad
    top=ramp(.1,0,t)
    sx=sx*(1-top)+(surface-3+28*t*4.4-2.3*well)*top
    return solid("J01 | Pulled and ribbed rod",np.stack([sx,y,sz],axis=-1),fired_chart=artist)


def noise(p,period,seed):
    """Continuous 3D value field in vessel coordinates. No UV pole or seam."""
    q=p/period
    i=np.floor(q).astype(int)
    f=q-i
    f=f*f*(3-2*f)
    lattice=np.random.default_rng(seed).uniform(-1,1,(64,64,64))
    result=0
    for k in range(8):
        delta=(k>>np.arange(3))&1
        weight=np.prod(np.where(delta,f,1-f),axis=1)
        result+=lattice[tuple(((i+delta)%64).T)]*weight
    return result


def coat(obj,*,keep_glaze=False):
    mesh=obj.data
    points=np.empty((len(mesh.vertices),3),np.float32)
    mesh.vertices.foreach_get("co",points.ravel())
    p=points.astype(float)*1000
    x,y,z=p.T
    a=np.arctan2(y,x)
    fleck=noise(p,1.7,1)
    medium=noise(p,6,3)
    cloud=noise(p,17,6)
    fire=noise(p,70,9)
    layer=sin(.62*z+a+.9*medium)
    edge=205+28*sin(a+.7)+13*sin(3*a+2)+4*sin(13*a)+4*medium+2*fleck
    rng=np.random.default_rng(1368)
    drips=np.zeros(len(p))
    for center,width,drop in zip(rng.uniform(-PI,PI,37),rng.uniform(1.1,5.2,37),rng.uniform(4,54,37)):
        d=2*164*sin(.5*(a-center))+.8*sin(.08*z+center)
        drips=np.maximum(drips,drop*np.exp(-.5*(d/width)**2))
    margin=z-edge+drips
    # Restrict the glaze inside the mouth. Check direction against the local radius.
    inner_radius=np.interp(z,[0,149,194,213,232,249,263,271,288,302,330,365,390],
                           [0,163,159,153,141,126,108,94,60,44,40,42,50])
    inner=ramp(inner_radius+5,inner_radius+1,np.hypot(x,y))
    glass=ramp(-2,3.2,margin)*(1-inner*ramp(382,363,z))
    patches=.30*cloud+.19*medium+.24*fire+.14*fleck+.036*layer
    runs=ramp(15,1,margin)+.45*ramp(276,286,z)*ramp(296,289,z)
    kiln=.66+.13*fire+.103*cloud+.083*medium+.142*fleck+.021*layer
    clay=np.array([.48,.17,.068])*kiln[:,None]
    clay+=np.array([.058,.045,.029])*(fire+.55*fleck+ramp(13,1,z))[:,None]
    green=ramp(-.65,.52,patches-.24*runs)
    glaze=np.array([.042,.05,.013])+green[:,None]**1.65*np.array([.193,.151,.033])
    glaze+=np.array([.048,.019,.008])*(fire+.4*cloud)[:,None]
    glaze+=np.array([.032,.021,.008])*(medium+.63*fleck)[:,None]
    # Sparse dark inclusions and light grains on the uncoated fabric.
    inclusions=ramp(-.54,-.8,fleck+.12*medium)
    grit=ramp(.61,.9,fleck-.11*medium)
    clay=clay*(1-.69*inclusions[:,None])+np.array([.23,.163,.11])*grit[:,None]
    glaze=glaze*(1-.61*inclusions[:,None])
    rgb=np.clip(clay*(1-glass[:,None])+glaze*glass[:,None],.008,.8)
    spec=.016+glass*(.063+.021*cloud+.009*medium+.01*runs)
    rough=.65+glass*(-.396+.048*medium+.042*cloud-.038*runs)+.035*fleck
    rgba=np.column_stack([rgb,spec]).astype(np.float32)
    color=mesh.color_attributes.new(name='surface',type='FLOAT_COLOR',domain='POINT')
    color.data.foreach_set("color",rgba.ravel())
    mesh.attributes.new("roughness","FLOAT","POINT").data.foreach_set("value",rough.astype(np.float32))
    if keep_glaze:
        mesh.attributes.new("glaze_coverage","FLOAT","POINT").data.foreach_set("value",glass.astype(np.float32))
    # Both renderers evaluate the same restricted diffuse / glossy mixture.
    mat=bpy.data.materials.new("J01 | Hard Orange and partial glaze")
    if mat.node_tree is None:
        mat.use_nodes=True
    tree=mat.node_tree
    tree.nodes.clear()
    def node(ty,x,y):
        n=tree.nodes.new('ShaderNode'+ty)
        n.location=x,y
        return n
    out=node('OutputMaterial',520,40)
    tint=node('VertexColor',-420,220)
    tint.layer_name='surface'
    attr=node('Attribute',-420,-100)
    attr.attribute_name='roughness'
    diffuse=node('BsdfDiffuse',-100,160)
    diffuse.inputs["Roughness"].default_value=0
    gloss=node('BsdfAnisotropic',-100,-50)
    gloss.distribution='GGX'
    gloss.inputs["Color"].default_value=(1,1,1,1)
    mix=node('MixShader',245,40)
    link=tree.links.new
    link(tint.outputs["Color"],diffuse.inputs["Color"])
    link(tint.outputs["Alpha"],mix.inputs[0])
    link(attr.outputs["Fac"],gloss.inputs["Roughness"])
    link(diffuse.outputs[0],mix.inputs[1])
    link(gloss.outputs[0],mix.inputs[2])
    link(mix.outputs[0],out.inputs["Surface"])
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    obj.data.polygons.foreach_set("material_index",np.zeros(len(obj.data.polygons),np.int32))
    obj['reflectance']=[.3,.11,.05]
    obj['emitter']=0


def build(*,artist=False):
    shell,profile=throw(artist=artist)
    handle=pull(profile,artist=artist)
    # Constrain the diagonals of the curved pads on both sides of the cut.
    for piece in (handle,shell):
        bm=bmesh.new()
        bm.from_mesh(piece.data)
        curved=[f for f in bm.faces if f.verts[0].co.x>.031 and f.verts[0].co.z>.188
                and abs(f.verts[0].co.y)<.044]
        bmesh.ops.triangulate(bm,faces=curved)
        bm.to_mesh(piece.data)
        bm.free()
    # Form the single solid before applying the glaze. Blender boolean
    # interpolation can borrow an unrelated point attribute from the wall.
    join=shell.modifiers.new("Press into body","BOOLEAN")
    join.operation='UNION'
    join.solver='MANIFOLD'
    join.object=handle
    handle.hide_render=True
    handle.hide_set(True)
    bpy.context.view_layer.objects.active=shell
    shell.select_set(True)
    bpy.context.view_layer.update()
    bpy.ops.object.modifier_apply(modifier=join.name)
    bpy.data.objects.remove(handle,do_unlink=True)
    bm=bmesh.new()
    bm.from_mesh(shell.data)
    seam=[v for v in bm.verts if v.co.x>.03 and v.co.z>.192 and abs(v.co.y)<.04]
    bmesh.ops.remove_doubles(bm,verts=seam,dist=.00004)
    # Compress the foot of the rod into the damp shoulder. Relax narrow
    # slivers left by the cut without rounding the long ribs on the grip.
    for _ in range(6):
        bmesh.ops.smooth_vert(bm,verts=[v for v in seam if v.is_valid and
                              (.195<v.co.z<.252 or .328<v.co.z<.389 and v.co.x<.064)],
                              factor=.38,use_axis_x=True,use_axis_y=True,use_axis_z=True)
    if artist:
        # Keep the exact input order of the Boolean and smoothing passes.
        # They do not touch the two caps inside the foot.
        fan_caps(bm,profile.shape[1])
        split_pads(seam)
    if any(not e.is_manifold or not e.is_contiguous for e in bm.edges):
        raise ValueError("Non-manifold union")
    shell["clay_volume_litres"]=bm.calc_volume(signed=True)*1000
    euler=len(bm.verts)-len(bm.edges)+len(bm.faces)
    if euler!=0 or shell["clay_volume_litres"]<=0:
        raise ValueError("Expected an outward-facing vessel with one handle")
    print("Material volume, litres",shell["clay_volume_litres"],"Euler characteristic",euler)
    bm.to_mesh(shell.data)
    bm.free()
    shell.data.polygons.foreach_set("use_smooth",np.ones(len(shell.data.polygons),bool))
    coat(shell,keep_glaze=artist)
    return [shell]


def studio(args,parts):
    eye,aim,fov=(.009,-1.14,.482),(.009,0,.192),24.6
    if args.view=='grip':
        eye,aim,fov=(.429,-.293,.43),(.111,0,.288),29
    if args.view=='mouth':
        eye,aim,fov=(-.16,-.225,.682),(0,0,.382),30
    if args.view=='base':
        for o in parts:
            o.rotation_euler.x=PI
            o.location.z=.402
        eye,aim,fov=(-.10,-.345,.76),(0,0,.39),30
    for o in parts:
        o.rotation_euler.z=math.radians(args.turn)
    cross=[(-1.6,0)]+[(.34+.31*sin(t),.31*(1-cos(t))) for t in np.linspace(0,PI/2,49)]+[(.65,2)]
    floor=bench.mesh("Studio sweep",[(x,y,z) for y,z in cross for x in (-2,2)],
                     [(i,i+1,i+3,i+2) for i in range(0,2*len(cross)-2,2)])
    bench.material(floor,(.108,.105,.096))
    for poly in floor.data.polygons:
        poly.use_smooth=True
    bench.rect("Return card",(.87 if args.view=="mouth" else .57,-.03,.36),
               (0,.58,0),(0,0,.36),(.73,.77,.79))
    light=((- .50,-.47,.82),(.25,-.265,0),(-.20,-.185,-.29),(7,6.95,6.84))
    if args.view=='rake':
        light=((- .6,-.095,.37),(.024,-.155,0),(-.073,0,-.26),(14,14,14))
    return bench.setup_view(eye,aim,fov,light)


if __name__=='__main__':
    args=bench.arguments('jug')
    scene=bench.reset()
    parts=build()
    stem=args.directory / args.tag
    bpy.ops.wm.save_as_mainfile(filepath=str(stem)+'.blend',compress=True)
    scene_data=studio(args,parts)
    bench.export(stem,scene_data)
    if args.samples:
        bench.cycles(scene,args,stem)
