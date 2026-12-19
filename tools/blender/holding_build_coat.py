"""Weathering coat of long straw on sloping, hipped and repaired roofs."""
import numpy as np

from aperture_craft import TAU, colour, cos, mix, noise, ramp, sin
from holding_build_parts import Z
from holding_church_parts import row


def dress(h,x,r,key,eave,depth,xyz,dye):
    """Vary the outer coat in broad handfuls, then split their exposed ends."""
    x,r=np.broadcast_arrays(x[0],r[0])
    key+=273
    age=h.spec.ageing
    wave=noise(x*1.31,r*.979,key)
    pull=noise(x*2.87+.47*wave,r*1.37,key+1)
    tie=noise(x*7.73+.37*pull,r*1.69,key+2)
    throat=noise(x*14.22+.69*tie,r*2.219,key+3)
    hand=noise(2.394*x+.21*wave,r*3.491+.46*tie,key+4)
    # One course laps another. Let the margin wander with each handful,
    # pressing some almost level and leaving others projecting downhill.
    along=r*np.hypot(1.,h.pitch)
    track=along*2.26+wave*.284+pull*.221+tie*.126+throat*.089
    lap=track-np.floor(track)
    tip=ramp(lap,.12,.85)*ramp(lap,1.,.896)
    mass=ramp(hand+.36*pull+.417*throat,-.671,.571)
    ply=tip*(.292+1.094*mass)
    trough=ramp(tie+.48*throat+.213*hand,-.35,-.914)
    strand=noise(x*14.52+.772*pull,along*3.217,key+5)
    # Greying and washed channels develop differently at each exposure.
    soak=noise(x*1.791+.247*pull,along*.76,key+6)
    old=ramp(soak-.283*hand+.26*strand,.064,.831)*(.4+.6*age)
    growth=ramp(soak+.429*tie-.29*throat,.54,1.05)*age
    # Vary the angle and size of a small area of recently worked straw.
    anchor=.298+.37*(.5+.5*sin(key*.944))
    centre=x.min()+anchor*(x.max()-x.min())
    edge=abs(x-centre+.198*wave+.073*throat)
    width=.757+.313*cos(key*1.322)
    patch=ramp(edge,width+.217,width-.089)
    patch*=ramp(r+.186*hand+.057*tie,eave*.342,eave*.531)
    patch*=ramp(r+.171*pull,eave*.965,eave*.846)
    patch*=ramp(age,1.36,.227)
    raised=.036*pull+.026*tie+.012*throat+.052*ply
    raised+=.008*strand+.032*wave-.025*old-.034*trough+.058*patch
    # Protect the ridge seating and the line of the exterior cut.
    influence=ramp(r,.121,.541)*(.544+.456*ramp(r,eave,eave-.427))
    xyz[...,2]+=raised*influence*ramp(depth,.28,1.)
    exposed=mix(dye[0],[.133,.112,.085],.517*old)
    exposed=mix(exposed,[.099,.091,.042],.429*growth)
    exposed=mix(exposed,[.397,.273,.128],.731*patch)
    gain=1.+.146*pull+.189*hand+.154*strand+.107*tip-.278*trough-.288*old
    dye[:]=mix(dye,colour(exposed,gain),ramp(depth,.899,1.))


def _sprays(g,base,path,width,thickness,rng):
    """A short pressed tuft or split stem, rooted under the coat at one end."""
    count=len(path)
    if not count:
        return
    axis=path[:,-1]-path[:,0]
    length=np.linalg.norm(axis,axis=1)
    axis/=length[:,None]
    # Short projections cover a changing slope. Limit the inner stations
    # to their own part of the overall chord so a kink cannot turn inside out.
    step=np.einsum("ijk,ik->ij",path[:,1:3]-path[:,:1],axis)/length[:,None]
    delta=np.clip(step,[.18,.631],[.559,.823])-step
    path[:,1:3]+=(delta*length[:,None])[:,:,None]*axis[:,None,:]
    side=np.cross(Z,axis)
    side/=np.linalg.norm(side,axis=1)[:,None]
    up=np.cross(axis,side)
    # Keep the cross sections parallel across a slight kink. The upper
    # fibres spread apart and break at unequal lengths by the open end.
    a=TAU*np.arange(7)/7.
    s=cos(a)[None,None,:,None]
    t=sin(a)[None,None,:,None]
    x=width[:,None,None,None]*side[:,None,None,:]
    z=thickness[:,None,None,None]*up[:,None,None,:]
    spread=np.array([.67,.963,1.013,.621])[None,:,None,None]
    fold=np.array([.826,.938,.826,.431])[None,:,None,None]
    jitter=rng.uniform(.839,1.139,(count,1,len(a),1))
    rings=path[:,:,None,:]+jitter*(x*s*spread+z*t*fold)
    split=np.minimum(.016,.122*length)[:,None,None]*rng.uniform(-1.,.914,(count,len(a),1))
    rings[:,-1]+=axis[:,None,:]*split
    scale=rng.uniform(.617,1.426,(count,1,1))
    veins=rng.uniform(.689,1.304,(count,1,len(a)))
    wear=np.array([.74,.879,1.,.903])[None,:,None]
    tone=colour(base[:,None,None,:],scale*veins*wear)
    start=g.first
    row(g,rings,tone,.012,.862)
    # Unwrap the seven-sided tube in metres. The chart follows the bend.
    length=np.linalg.norm(np.diff(path,axis=1),axis=2)
    v=np.c_[np.zeros(count),length.cumsum(axis=1)]
    u=np.arange(len(a))[None,:]/len(a)*np.pi*(width+thickness)[:,None]
    seed=rng.uniform(0.,1.,(count,1,2))
    chart=np.stack(np.broadcast_arrays(u[:,None,:],v[:,:,None]),axis=-1)
    end=chart[:,[0,-1]].mean(axis=2)
    end[:,:,1]+=np.array([-1.,1.])*thickness[:,None]
    uv=np.concatenate((chart.reshape(count,-1,2),end),axis=1)
    g.layout.append((start,(uv/[1.226,1.785]+seed).reshape(-1,2)))


def tufts(h,key,xline,rline,xyz,dye,vent=None,end=False):
    """Scatter raised fingers of straw along the actual slope interpolation."""
    from holding_build_roof import sample
    rng=np.random.default_rng(key+4337)
    # Measure the plan area once. This also handles a tapering hip.
    a=xyz[1:,:-1]-xyz[:-1,:-1]
    b=xyz[:-1,1:]-xyz[:-1,:-1]
    area=abs(np.cross(a,b)[...,2]).sum()*np.hypot(1.,h.pitch)
    count=int(area*(4.86+h.spec.ageing))
    if not count:
        return
    x0,x1=xline[0],xline[-1]
    x=rng.uniform(x0+.128,x1-.128,count)
    eave=rline[-1]
    r=rng.uniform(.36,eave-.449,count)
    if end:
        # Distribute by surface area on the triangular hip.
        r=np.sqrt(rng.uniform(.36**2,(eave-.449)**2,count))
    if vent is not None:
        keep=(abs(x-vent)>.583)|(r>1.117)
        x,r=x[keep],r[keep]
    count=len(x)
    n=rng.integers(2,4,count)
    pair=np.repeat(np.arange(count),n)
    bold=np.zeros(len(pair),bool)
    bold[np.cumsum(n)-n]=True
    size=(len(pair),1)
    # A handful projects out of the weathering coat. Smaller parted
    # filaments share its root but diverge slightly towards the tips.
    station=x[pair][:,None]+rng.uniform(-.016,.016,size)
    reach=rng.uniform(.137,.412,(count,1))[pair]*rng.uniform(.821,1.259,size)
    drift=rng.uniform(-.027,.026,(count,1))[pair]+rng.uniform(-.019,.022,size)
    fraction=np.array([.0,.477,.801,1.])
    u=station+drift*fraction
    v=r[pair][:,None]+fraction*reach/np.hypot(1.,h.pitch)
    path=sample(xline,rline,xyz,u,v)
    base=sample(xline,rline,dye,u[:,1],v[:,1])
    lift=rng.uniform(.009,.027,(count,1))[pair]*rng.uniform(.713,1.133,size)
    path[...,2]+=lift*np.array([.0,.341,.899,1.])+np.array([-.047,-.004,.003,-.003])
    width=np.where(bold,rng.uniform(.0054,.0147,len(pair)),rng.uniform(.00153,.00321,len(pair)))
    depth=width*np.where(bold,rng.uniform(.193,.391,len(pair)),.868)
    _sprays(h.group("Laid straw"),base,path,width,depth,rng)


def ends(h,key,frac,edge,out):
    """Frayed, bent fingers pressed against the denser transverse stalk ends."""
    from holding_build_roof import sample
    rng=np.random.default_rng(key+174)
    # Distances along the broken lip are monotonic even where the
    # stalks turn back over the neighbouring bevel at a gable corner.
    axis=np.r_[0.,np.linalg.norm(np.diff(edge[:,0,:],axis=0),axis=1).cumsum()]
    count=round((axis[-1]-axis[0])*14.89)
    x=rng.uniform(axis[0]+.044,axis[-1]-.044,count)
    f=rng.uniform(.063,.879,count)
    root=sample(axis,frac,edge,x,f)
    t=np.array([-.056,.002,.047,.084])[None,:,None]
    t=t*rng.uniform(.631,1.486,(count,1,1))
    side=np.cross(out,Z)
    drift=rng.uniform(-.381,.429,(count,1,1))
    path=root[:,None,:]+t*(.819*out-.963*Z+side*drift)
    path[:,0]-=.054*out
    path[:,2]+=.009*Z
    width=rng.uniform(.0043,.0116,count)
    depth=width*rng.uniform(.271,.483,count)
    base=mix(h.spec.straw,[.134,.093,.059],.537*h.spec.ageing)
    grain=colour(base,.727+.397*f+.136*noise(x*8.111,f*2.681,key))
    _sprays(h.group("Laid straw"),grain,path,width,depth,rng)
