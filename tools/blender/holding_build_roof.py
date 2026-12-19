"""Full-depth, double-pitched laid straw. Profiles remain open at the smoke eye."""
import numpy as np

import holding_build_coat as coatwork

from holding_build_parts import (X, Y, Z, SMOKED, STRAW, OAK, WALNUT, ramp,
                                 mix, colour, noise, cos, sin, rod, stick, tube, skin, station)


def covering(h):
    low=h.x0-.331
    high=h.x1+.331
    eave=h.half+h.spec.drip
    for sign in (-1,1):
        key=h.key()
        slope(h,low,high,sign,key,eave)
    if h.spec.vent is not None:
        smoke(h,h.spec.vent)
    ridge(h,low,high)


def thickness(x,r,u,key):
    fold = noise(x*2.7,r*1.7,key)
    bund = noise(x*8.1+.8*fold,r*1.74,key+1)
    fine = noise(x*34.+.78*fold,r*4.1,key+104)
    roll = .5-.5*cos(r*23.+.57*fold+.25*bund)
    dz = .021*fold+.024*bund+.012*fine+.013*roll
    return .017*fold+u*(.43+dz)


def slope(h,a,b,sign,key,eave):
    g=h.group("Laid straw")
    eye=h.spec.vent if sign==-1 else None
    xline=station(a,b,[eye-.337,eye+.337] if eye is not None else [],
                  .039)
    rline=station(-.025,eave,[.473,.885] if eye is not None else [],.071)
    keep=np.ones((xline.size-1,rline.size-1),bool)
    if eye is not None:
        xx=.5*(xline[:-1]+xline[1:])
        rr=.5*(rline[:-1]+rline[1:])
        keep &= ~((abs(xx-eye)<.337)[:,None]&((rr>.473)&(rr<.885))[None,:])
    x=xline[None,:,None]
    r=rline[None,None,:]
    u=np.array([1.,.956,.882,.791,.691,.596,.495,.387,.287,.173,.089,.034,0.])[:,None,None]
    f=noise(x*1.9,r*1.3,key+10)
    bundle=noise(x*6.1+.36*f,r*1.39,key+11)
    stems=noise(x*21.6+.44*bundle,r*3.07,key+12)
    ends=noise(x*35.5+u*2.1,r*19.+u*13.,key+13)
    edge=ramp(r,eave-.30,eave)
    finish=ramp(np.minimum(x-a,b-x),.31,0.)
    # Depth across a sheaf is measured vertically. A 430 mm vertical
    # offset gives about 300 mm normal depth on the house rake.
    fall=.023*f+.031*bundle+.005*ends+.029*sin(2.47*x+key)+.057*sin(.964*x+key)
    radial=r+edge*(.069*u+fall)
    across=x+(x-(a+b)*.5)*finish*(.004*f+.00041*ends)
    height=h.under(r)+thickness(x,r,u,key)-edge*(.035*u+.0037*ends+.32*fall)
    underside=mix(SMOKED,[.205,.126,.059],.37+.26*stems+.18*f)
    if h.barn:
        underside=colour(underside,1.28)
    wear=ramp(.61*f+.45*bundle-.12*stems-r*.072,-.37,.52)
    runs=mix(h.spec.straw,[.141,.104,.064],.73*wear)
    tip=mix([.198,.125,.059],[.506,.372,.223],.19+.48*u+.19*bundle)
    coat=mix(runs,tip,ramp(u,.999,.85))
    coat=mix(underside,coat,ramp(u,0.,.30))
    gain=1.+.21*bundle+.18*stems+.16*ends+.104*f
    # Older courses are greyer and retain dark washed channels under the
    # sheltered edge. A broad local patch of renewed straw breaks the grain.
    age=h.spec.ageing
    run=noise(x*4.56+.518*f,r*1.21,key+46)
    crease=noise(x*12.11+.9*f,r*5.65,key+54)
    blotch=noise(x*.73,r*1.33,key+45)
    dried=ramp(.79*blotch+.31*run+.34*crease,-.42,.56)*age
    fresh=ramp(blotch+.27*bundle+.08*stems,.42,.89)*.28
    gain*=1.-age*.244-.30*dried-.128*age*run+fresh
    shade=ramp(r,eave-.488,eave)*ramp(.74*run+.26*crease,-.41,.42)
    gain*=1.-age*.41*shade
    coat=mix(coat,[.177,.149,.117],.25*age+.27*dried)
    height-=.046*dried*u
    if eye is not None:
        # Weathered straw under a leaking edge of the upper repair.
        leak=ramp(abs(x-eye+.065*f),.74,.24)*ramp(r,2.53,.76)
        gain*=1.-.43*leak
    rgb=colour(coat,gain)
    xyz=np.stack((across,h.cy+sign*radial,height),axis=-1)
    # At the gable the fibre runs down the pitch. Unwrap the thickness
    # normal to that direction so the lateral cut keeps its own grain.
    scale=np.hypot(1.,h.pitch)
    thickness_uv=.423*(1.-u)/scale
    gable=np.sign(x-(a+b)*.5)*ramp(np.minimum(x-a,b-x),.701,.0)
    uv=np.stack(((across+.011*bundle+.009*f+gable*thickness_uv)/1.226,
                  (r*scale+thickness_uv*h.pitch+.025*f+.048*bundle)/1.785),axis=-1)
    coatwork.dress(h,x,r,key,eave,u,xyz,rgb)
    skin(g,xyz,rgb,.015,.862,keep,sign<0,uv)
    coatwork.tufts(h,key,xline,rline,xyz[0],rgb[0],eye)
    verge(h,a,b,eave,sign,key,xline,rline,xyz[0],xyz[::-1,:,-1].transpose(1,0,2))


def sample(xline,yline,xyz,x,y):
    """Attach small pieces to the interpolated coat instead of a flat roof."""
    x,y=np.broadcast_arrays(x,y)
    i=np.clip(np.searchsorted(xline,x)-1,0,len(xline)-2)
    j=np.clip(np.searchsorted(yline,y)-1,0,len(yline)-2)
    dx=(x-xline[i])/(xline[i+1]-xline[i])
    dy=(y-yline[j])/(yline[j+1]-yline[j])
    return mix(mix(xyz[i,j],xyz[i+1,j],dx),mix(xyz[i,j+1],xyz[i+1,j+1],dx),dy)


def cut_face(h,sign,key,ends):
    """Model transverse cut stalks independently of the laid long straw."""
    g=h.group("Cut straw")
    t=np.linspace(0.,1.,ends.shape[1])
    # Dress each end in one stroke. Interpolating its upper and lower
    # boundaries avoids reversed grain or folded triangles between layers.
    ends=mix(ends[:,:1],ends[:,-1:],t)
    x=ends[...,0]
    z=ends[...,2]
    bundle=noise(x*7.23,t*1.13+.046*x,key+18)
    broken=noise(x*22.53,t*6.11,key+37)
    crimp=noise(x*39.53,t*14.07,key+99)
    nick=noise(x*11.87,t*3.33+.357*broken,key+43)
    tooth=ramp(-.517*broken+.719*nick+.674*crimp,.041,.653)
    lip=(.031+.0094*bundle+.0071*broken+.0041*crimp+.015*tooth)*(.52+.48*sin(np.pi*t))
    # Return into the old face at the top and bottom. The broken edge is
    # backed by the full roof, including the underside at the wall plate.
    thickness=np.array([1.,.72,.07,-.75])[:,None,None,None]
    xyz=ends[None]+lip[None,:,:,None]*thickness*Y*sign
    tint=mix(h.spec.straw,[.175,.124,.083],.221+.51*h.spec.ageing)
    damp=ramp(t+.127*broken,.53,.07)
    tone=(.976+.272*bundle+.248*broken+.197*crimp+.143*tooth-.376*damp)
    dye=colour(tint,tone)
    # The stalk section elongates where the sheaf is cut on a slant.
    uv=np.stack(((x+.006*bundle+.002*broken)/.292,
                 (z+.008*bundle+.002*crimp)/(.292*np.hypot(h.pitch,1.))),axis=-1)
    # Return the chart around the narrow cut thickness at both short and
    # long margins. Keep the cut face unchanged and carry metres into the fold.
    depth=(thickness-1.)*lip[None,:,:,None]
    uv=uv[None]+depth*np.array([.628,.793])/.292
    skin(g,xyz,dye,.012,.897,np.ones(np.subtract(x.shape,1),bool),sign>0,uv)
    coatwork.ends(h,key,t,xyz[0],Y*sign)
    return xyz[0],t


def bent(g,path,width,tint):
    """Flattened split stick following the thatch surface."""
    direction=np.gradient(path,axis=0)
    direction/=np.linalg.norm(direction,axis=1,keepdims=True)
    side=np.cross(direction,Z)
    side/=np.linalg.norm(side,axis=1,keepdims=True)
    up=np.cross(direction,side)
    phi=np.arange(8)[:,None]*(np.pi/4.)
    ring=side[:,None,:]*cos(phi)+up[:,None,:]*sin(phi)*.615
    points=path[:,None,:]+width*ring
    g.grid(points,tint,.015,.809,around=True,caps=True)


def bind(h,key,eave,xline,rline,coat):
    """Split rods and spar ends at wind-exposed gables and eaves."""
    g=h.group("Ridge binders")
    a,b=xline[0],xline[-1]
    rng=np.random.default_rng(key+409)
    for run in range(h.spec.liggers):
        # A light second rod lies upslope on the older repair.
        d=.13+run*.161
        for side in (-1,0,1):
            def seat(t,across=0.):
                if side:
                    s=(a if side<0 else b)-side*(d+across)
                    r=t
                else:
                    s=t
                    r=eave-d-across
                return sample(xline,rline,coat,s,r)
            start,end=(.29,eave-.077) if side else (a+.062,b-.062)
            count=max(2,round((end-start)/1.128))
            nodes=np.linspace(start,end,count+1)
            for l,r in zip(nodes,nodes[1:]):
                t=np.linspace(l-.015,r+.016,16)
                path=seat(t,.013*sin(t*6.671+key))+.011*Z
                bent(g,path,rng.uniform(.012,.019),colour(OAK,rng.uniform(.563,1.112)))
            for k in np.arange(start+.118,end-.054,.384):
                # Paired sharpened ends bury into the coat on either side.
                t=np.linspace(-1.,1.,8)
                path=seat(k+.048*t,.079*t)+(.035-.081*t*t)[:,None]*Z
                bent(g,path,.008,colour(WALNUT,rng.uniform(.937,1.618)))


def verge(h,low,high,eave,sign,key,xline,rline,coat,ends):
    """Buried culms project along the pitch and fray beside the split rod."""
    g=h.group("Loose straw")
    rng=np.random.default_rng(key+137)
    edge,t=cut_face(h,sign,key,ends)
    # Ragged eave tufts have adjacent stems with a common direction.
    count=int((high-low)*26.)
    x=np.repeat(rng.uniform(low+.018,high-.018,count),4)
    x=np.clip(x+rng.uniform(-.021,.021,len(x)),low+.002,high-.002)
    v=np.repeat(rng.uniform(.054,.937,count),4)+rng.uniform(-.038,.038,len(x))
    root=sample(xline,t,edge,x,v)
    length=np.repeat(rng.uniform(.016,.103,count),4)*rng.uniform(.661,1.427,len(x))
    start=root-.033*sign*Y+.044*Z
    end=root+length[:,None]*(.676*sign*Y-.903*Z)+rng.uniform(-.019,.019,(len(x),1))*X
    tint=mix(h.spec.straw,[.152,.108,.063],.534*h.spec.ageing)
    gain=rng.uniform(.543,1.466,len(x))
    for p,q,tone in zip(start,end,gain):
        stick(g,p,q,rng.uniform(.0014,.0031),colour(tint,tone),sides=6,end=.0011)
    # The two cut gables expose the ends of each laid course in section.
    for side in (-1,1):
        edge_x=(low if side<0 else high)
        x=edge_x-side*rng.uniform(.058,.103,144)
        r=rng.uniform(.247,eave-.329,len(x))
        p=sample(xline,rline,coat,x,r)
        L=rng.uniform(.092,.321,(len(x),1))
        q=p+L*(sign*Y-h.pitch*Z)
        margin=sample(xline,rline,coat,edge_x,r+L[:,0])[:,0]
        q[:,0]=margin+side*rng.uniform(.018,.062,len(x))
        for start,end in zip(p-.047*Z,q):
            stick(g,start,end,rng.uniform(.0023,.0039),colour(tint,rng.uniform(.61,1.437)),
                  sides=6,end=.0013)
    bind(h,key,eave,xline,rline,coat)
    # The undercloak projects at each end. The two rods support the end of
    # every lath and give the edge a clean dark shadow.
    g=h.group('Verge stock')
    for x in (low+.095,high-.095):
        h.beam(g,(x,h.cy+sign*(eave-.061),h.under(eave-.061)-.058),
               (x,h.cy,h.top-.059),.093,.114,X,WALNUT,17,.014,.37,faces=2)


def ridge(h,low,high):
    """A compressed roll over the head of each slope, strapped down in wood."""
    g=h.group("Ridge roll")
    binding=h.group("Ridge binders")
    key=h.key()
    count=43
    x=station(low-.039,high+.039,[],.031)[None,:,None]
    r=np.linspace(-.474,.474,count)[None,None,:]
    u=np.array([1.,.891,.091,0.])[:,None,None]
    def sway(x):
        return .022*sin(1.84*x+key)+.019*cos(.67*x+key)
    def rise(x,y):
        return h.top+.533+.017*cos(x*2.98+key)+.016*sin(.95*x+key)-2.45*y*y
    f=noise(x*3.8,r*2.33,key)
    tufts=noise(x*19.,r*4.52,key+1)
    y=h.cy+r+sway(x)+(.014*f+.029*tufts)*ramp(abs(r),.29,.469)
    z=rise(x,r)+.013*f+.020*tufts-(1.-u)*(.312-abs(r)*.234)
    cut=x+(.035*f+.016*tufts)*ramp(np.minimum(x-low,high-x),.125,.0)
    wear=noise(x*1.72,r*4.,key+38)*.24+h.spec.ageing
    grey=mix(h.spec.straw,[.153,.118,.084],.76*wear)
    rgb=colour(grey,.98+.167*f+.31*tufts-.144*wear)
    xyz=np.stack(np.broadcast_arrays(cut,y,z),axis=-1)
    # The wrap-over returns into the gable. Unfold transverse thickness
    # at both ends rather than sending the roof texture through the seam.
    tip=np.sign(x-.5*(low+high))*ramp(np.minimum(x-low,high-x),.435,.0)
    transverse=tip*(1.-u)*(.271-abs(r)*.371)
    cut=cut+tip*(.074*(4.*u*(1.-u))-.023*ramp(u,.19,.0))
    xyz[...,0]=cut
    uv=np.stack(np.broadcast_arrays((x+transverse+.011*f)/1.226,
                                    (r*1.53+.013*tufts+.026*u)/1.785),axis=-1)
    keep=np.ones((x.size-1,count-1),bool)
    skin(g,xyz,rgb,.018,.783,keep,False,uv)
    # A split rod along each slope holds pairs of small binding spars. The
    # bent spars span the whole ridge and both ends enter the coat below.
    for side in [-1,1]:
        r=.317*side
        centre=np.linspace(low+.052,high-.051,21)
        for a,b in zip(centre[:-1],centre[1:]):
            stick(binding,(a,h.cy+sway(a)+r,rise(a,r)+.003),
                  (b,h.cy+sway(b)+r,rise(b,r)+.003),.0173,
                  colour(OAK,h.rng.uniform(.67,1.05)),sides=7)
    a=low+.113
    while a<high-.15:
        turn=h.rng.uniform(-.18,.22)
        for tilt in [turn-.106,turn+.084]:
            r=np.linspace(-.503,.503,24)
            x=a+tilt*(r+.421)
            y=h.cy+r+sway(x)
            z=rise(x,r)+.010+.009*sin(17.*r+a)+.022*ramp(abs(r),.25,.346)
            z-=ramp(abs(r),.412,.49)*.094
            curve=np.stack((x,y,z),axis=-1)
            tangent=np.gradient(curve,axis=0)
            tangent/=np.linalg.norm(tangent,axis=1,keepdims=True)
            normal=np.cross(tangent,X)
            normal/=np.linalg.norm(normal,axis=1,keepdims=True)
            angle=np.arange(5)[:,None]*(2*np.pi/5)
            circ=X*cos(angle)+normal[:,None,:]*sin(angle)
            core=curve[:,None,:]+h.rng.uniform(.008,.014)*circ
            binding.grid(core,colour(OAK,h.rng.uniform(.66,1.22)),.014,.77,
                         around=True,caps=True)
        a+=h.rng.uniform(.347,.513)


def smoke(h,x):
    """A roof break above the hall, with darkened splayed cheeks and stone cover."""
    g=h.group("Smoke eye")
    a,b=.44,.935
    for sign in (-1,1):
        i=x+sign*.333
        rod(g,(i,h.cy-a,h.under(a)+.391),(i,h.cy-b,h.under(b)+.401),
            .084,.342,SMOKED,X)
        p=(i,h.cy-a-.111,h.under(a+.111)+.561)
        q=(i,h.cy-b+.057,h.under(b-.057)+.561)
        for v in (p,q):
            stick(g,np.asarray(v)-.20*Z,np.asarray(v)+.204*Z,.037,SMOKED)
    for r in (a,b):
        z=h.under(r)-.101
        rod(g,(x-.417,h.cy-r,z),(x+.417,h.cy-r,z),.112,.115,SMOKED,Y)
    # Two overlapping slabs rising to the low crest. Surfaces remain open
    # below the cover. There is no flue stack or enclosed domestic hood.
    g=h.group('Smoke cover')
    for i in range(3):
        u=x-.325+i*.318
        p=(u,h.cy-b-.116,h.under(b+.116)+.731+.018*i)
        q=(u,h.cy-a+.092,h.under(a-.092)+.731+.018*i)
        rod(g,p,q,.354,.043,colour([.185,.154,.120],1.+.067*sin(29.*i)),X)
