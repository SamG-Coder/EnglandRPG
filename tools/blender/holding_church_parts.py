"""Section cutters for the St Martin's hypothesis. All coordinates in metres.

U points east along the church. V points left when looking towards the apse.
Keep construction local until the last transform to avoid submillimetre drift.
"""
from math import pi
import numpy as np

from aperture_craft import TAU, colour, mix, noise, ramp, timber, quads
from holding_build_parts import Piece, SKINS, X, Y, Z, stick, rod
from holding_church_maps import SPEC as CHURCH_MAPS
from holding_build_maps import SPEC as BUILDING_MAPS
from holding_routes import CHURCH, church_xy
from holding_stone_chart import course_chart, place_courses

ASH=np.array([.382,.313,.224])
DRESS=np.array([.569,.495,.378])
CARVE=np.array([.586,.506,.393])
BED=np.array([.214,.178,.135])
WASH=np.array([.743,.682,.564])
LIME=np.array([.512,.458,.369])
SLATE=np.array([.195,.176,.137])
EAVE=np.array([.122,.098,.072])
OAK=np.array([.205,.124,.065])
DARK=np.array([.099,.061,.032])
RUST=np.array([.083,.051,.038])
OCHRE=np.array([.39,.104,.048])
TILES=np.array([.232,.178,.116])
LAYOUTS={}

# Name UV periods consistently with the building material tables.
PERIODS={kind:spec[2:4] for kind,spec in (BUILDING_MAPS | CHURCH_MAPS).items()}


def unit(v):
    length=np.linalg.norm(v,axis=-1,keepdims=True)
    if np.any(length<1.e-9):
        raise ValueError("vanishing direction in cut stone")
    return v/length


def triple(a,b,c):
    return np.stack(np.broadcast_arrays(a,b,c),axis=-1)


class Fabric:
    def __init__(self,ground,variant):
        if variant not in ('apse','rebuilt'):
            raise ValueError("select the earlier apse or the rebuilt east end")
        self.ground=ground
        self.early=variant=='apse'
        self.groups={}
        self.barriers=[]
        self.rng=np.random.default_rng(136816)
        self.seed=0

    def key(self):
        self.seed+=1
        return self.seed

    def group(self,label,kind='ashlar'):
        if label not in self.groups:
            group=Piece("St Martin's",label)
            group.kind=kind
            self.groups[label]=group
        if self.groups[label].kind!=kind:
            raise ValueError("material mismatch "+label)
        return self.groups[label]

    def bounds(self,a,b,extra=0.):
        """Segment the rotated rectangle to keep narrow passages usable."""
        lo=np.minimum(a,b)[:2]-extra
        hi=np.maximum(a,b)[:2]+extra
        # Small axis-aligned world boxes approximate the church-local wall.
        # Split along both axes so the projecting corners avoid the threshold.
        nx,ny=np.maximum(1,np.ceil((hi-lo)/.57).astype(int))
        x=np.linspace(lo[0],hi[0],nx+1)
        y=np.linspace(lo[1],hi[1],ny+1)
        xx,yy=church_xy(x[:,None],y[None,:])
        for i in range(nx):
            for k in range(ny):
                xs=xx[i:i+2,k:k+2]
                ys=yy[i:i+2,k:k+2]
                self.barriers.append([float(xs.min()),float(ys.min()),
                                      float(xs.max()),float(ys.max())])

    def finish(self):
        for group in self.groups.values():
            if group.first==0:
                continue
            local=np.concatenate(group.points)
            kind=group.kind
            # Per-island longitudinal coordinates for wood, dressed courses
            # about a common datum for masonry, a separate rake on the roof.
            if kind=='timber':
                if sum(len(part) for start,part in group.layout)!=len(local):
                    raise ValueError("missing timber chart "+group.name)
                uv=np.concatenate([part for start,part in group.layout])
            else:
                x,y,z=local.T
                if kind=='slate':
                    s,t=x+.155*y+.099*z,y-.142*x-.184*z
                elif kind=='iron':
                    s,t=.871*x+.774*y-.142*z,z+.223*y-.187*x
                else:
                    s,t=.913*x+.842*y+.036*z,z+.269*y-.223*x
                uv=np.stack((s,t),axis=1)/PERIODS[kind]
                if kind in ('ashlar','flagstone'):
                    place_courses(uv,group.layout,PERIODS[kind])
            local[:,0],local[:,1]=church_xy(local[:,0],local[:,1])
            local[:,2]+=CHURCH[2]
            group.points=[local]
            obj=group.object()
            obj['holding_material']=kind
            obj['holding_structure']="St Martin's"
            obj['east_end']="apse" if self.early else "rebuilt"
            entries=LAYOUTS if kind in CHURCH_MAPS else SKINS
            entries[obj.name]=(kind,uv.astype('f'),local.astype('f'))
        return self.barriers


def row(g,xyz,rgb,gloss=.013,rough=.781):
    """Indexed batch of separately capped, bevelled courses or stone slates."""
    count,m,n,_=xyz.shape
    if not count:
        return
    xyz=np.asarray(xyz,float)
    surface=np.empty((count,m,n,5),dtype=np.float32)
    surface[...,:3]=np.clip(rgb,.003,.90)
    surface[...,3]=np.clip(gloss,0.,.95)
    surface[...,4]=np.clip(rough,.105,.95)
    stride=m*n+2
    centers=xyz[:,[0,-1]].mean(axis=2)
    tones=surface[:,[0,-1]].mean(axis=2)
    g.points.append(np.concatenate([xyz.reshape(count,m*n,3),centers],axis=1).reshape(-1,3))
    g.colours.append(np.concatenate([surface.reshape(count,m*n,5),tones],axis=1).reshape(-1,5))
    offsets=(g.first+np.arange(count,dtype=np.int32)*stride)[:,None,None]
    g.faces.append((quads(m,n,True)[None,:,:]+offsets).reshape(-1,4))
    for j in (0,1):
        ids=np.arange(n)+j*(m-1)*n
        fan=np.stack((ids,np.roll(ids,-1),np.full_like(ids,m*n+j)),axis=-1)
        if not j:
            fan=fan[:,::-1]
        g.faces.append((fan[None,:,:]+offsets).reshape(-1,3))
    g.first+=stride*count


def octants(bevel=.13):
    t=1.-bevel
    return np.array([[-t,-1.],[t,-1.],[1.,-t],[1.,t],
                     [t,1.],[-t,1.],[-1.,t],[-1.,-t]])


def courses(g,centres,half_a,half_b,half_c,tint,rng,age=0.,thin=False):
    """Place separate masonry units in right-handed local frames.

    The vectors are half-extents. The random fracture is confined to the
    edges and the mortar bed stays continuous beneath every joint.
    """
    count=len(centres)
    if count<1:
        return
    a,b,c=[np.broadcast_to(np.asarray(v),(count,3)) for v in (half_a,half_b,half_c)]
    if np.any(np.einsum('ij,ij->i',np.cross(a,b),c)<=0.):
        raise ValueError("left-handed masonry batch "+g.name)
    paving=getattr(g,'kind',None)=='flagstone'
    if thin:
        # The stone slate is split rather than rounded like a worked block.
        section=octants(.063)[None,:,:]*rng.uniform(.982,1.015,(count,8,1))
        axial=np.array([-1.,-.52,.76,1.])
        size=np.array([.969,1.,.994,.955])
        if paving:
            # The broad treads are gently rounded, not split roof edges.
            section=octants(.035)[None,:,:]+.38*(section-octants(.063))
            axial=np.array([-1.,-.48,.851,.988,1.])
            size=np.array([.981,1.,.998,.981,.944])
    else:
        # Four separate arcs, with an extra degree of rounding low down.
        # Limit each radius in metres so long stones keep flat arrises.
        phi=np.tile(np.linspace(0.,pi*.5,4),4)+np.repeat(np.arange(4)*pi*.5,4)
        curve=np.stack((np.cos(phi),np.sin(phi)),axis=-1)
        corner=np.repeat([[1.,1.],[-1.,1.],[-1.,-1.],[1.,-1.]],4,axis=0)
        lengths=np.stack((np.linalg.norm(a,axis=1),np.linalg.norm(b,axis=1)),axis=1)
        weather=1.+.79*age*ramp(centres[:,2],1.11,.11)
        r=rng.uniform(.011,.034,(count,4,1))*weather[:,None,None]
        radii=np.minimum(.453,np.repeat(r,4,axis=1)/lengths[:,None,:])
        section=corner+(curve-corner)*radii
        axial=np.array([-1.,-.938,-.818,.791,.933,1.])
        size=np.array([.912,.978,1.,.998,.974,.919])
    aa,bb=[u[:,None,None,:] for u in (a,b)]
    edge=aa*section[:,None,:,:1]+bb*section[:,None,:,1:]
    m,n=len(axial),section.shape[1]
    delta=.004 if paving else .016 if thin else .006
    spread=size[None,:,None,None]*rng.uniform(1.-delta,1.+delta,(count,m,n,1))
    dt=axial[None,:,None,None]+rng.uniform(-delta,delta,(count,m,n,1))
    if not thin:
        # Some stones have one chipped arris. The other corners and the
        # centre of mass retain the original bed width.
        scar=rng.choice([0.,.021,.046,.081],size=(count,2,4,1),p=[.811,.097,.069,.023])
        chip=np.repeat(np.repeat(scar,4,axis=2),m//2,axis=1)
        spread-=chip*np.array([1.,.742,.245,.238,.675,1.])[None,:,None,None]
    xyz=centres[:,None,None,:]+edge*spread+c[:,None,None,:]*dt
    tone=rng.uniform(.801,1.178,(count,1,1))*rng.uniform(.937,1.069,(count,m,n))
    base=np.broadcast_to(tint,(count,3))[:,None,None,:]
    if age>0.:
        tide=noise(centres[:,0]*2.5+centres[:,1]*2.3,centres[:,2]*1.95,53)[:,None,None]
        stain=ramp(xyz[...,2]+.401*tide+rng.uniform(-.16,.099,(count,1,1)),1.134,.027)
        tone*=1.-age*stain
        hairline=noise(xyz[...,0]*11.+xyz[...,1]*13.,xyz[...,2]*14.,43)
        base=mix(base,[.147,.161,.071],age*stain*ramp(hairline+tide,.231,.631))
        tone*=1.+.083*hairline
    if getattr(g,'kind',None)=='ashlar' or paving:
        g.layout.append((g.first,course_chart(xyz,centres,a,c,thin)))
    if paving:
        # Foot traffic softens the top, leaving a rough heel in the joint.
        polish=noise(centres[:,0]*1.17,centres[:,1]*1.61,519)[:,None,None]
        rough=np.array([.65,.63,.53,.43,.35])[None,:,None]+.036*polish
        row(g,xyz,colour(base,tone),.036,rough)
    else:
        row(g,xyz,colour(base,tone),.021 if thin else .015,.713 if thin else .781)


def column(g,p,profile,tint,n=48,flats=0,gloss=.018,rough=.732):
    """Stack turned/chamfered stone profiles. Values run from bed to crown."""
    phi=(np.arange(n)*TAU/n)[None,:]
    rings=np.asarray(profile,dtype=float)
    z=rings[:,:1]
    r=rings[:,1:2]
    if flats:
        # True polygon flats at the upper and lower beds of the impost.
        r=r/np.cos((phi+pi/flats)%(TAU/flats)-pi/flats)
    xyz=np.asarray(p)+triple(r*np.cos(phi),r*np.sin(phi),z)
    dye=colour(tint,1.+.077*noise(xyz[...,0]*11.+z,xyz[...,1]*10.+z*13.,n))
    g.grid(xyz,dye,gloss,rough,around=True,caps=True)


def cord(g,path,r,tint,sides=9,up=Z,gloss=.022,rough=.64):
    """A continuous carved rib or bent rod along an open spatial path."""
    path=np.asarray(path,float)
    tangent=unit(np.gradient(path,axis=0))
    a=unit(np.cross(tangent,up))
    b=np.cross(tangent,a)
    v=np.arange(sides)[:,None]*(TAU/sides)
    radius=np.broadcast_to(r,(len(path),))[:,None,None]
    xyz=path[:,None,:]+radius*(a[:,None,:]*np.cos(v)+b[:,None,:]*np.sin(v))
    g.grid(xyz,tint,gloss,rough,around=True,caps=True)


def oak(church,g,p,q,w,h,axis,tint=OAK,steps=12):
    """Framing and lighter fittings share the dressed-timber tool."""
    timber(g,p,q,w,h,church.key(),udir=axis,cuts=(steps,4,3),segments=3,
           bevel=min(w,h)*.124,tint=tint,weather=.183,wander=min(w,h)*.021,knot=True)
