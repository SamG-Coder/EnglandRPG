"""A full-depth roof with one hipped end, a held-down ridge and a smoke eye."""
import numpy as np

import holding_build_coat as coatwork

from holding_build_parts import (X,Y,Z,OAK,SMOKED,WALNUT,skin,colour,noise,
                                 ramp,mix,sin,cos,station,stick)
from holding_build_roof import bent,ridge,sample,smoke


def slope(h,sign):
    """Lay courses parallel to each eave, turning at the two hip arrises."""
    group=h.group("Laid straw")
    key=h.key()
    end=sign==0
    t,d=(Y,-X) if end else (X,sign*Y)
    a,b=h.fork-.059,h.x1+.326
    eave=h.half+h.spec.drip
    vent=h.spec.vent if sign<0 else None
    rline=station(-.014,eave,[.473,.885] if vent is not None else [],.052)
    xline=(np.linspace(-1.,1.,149) if end else
           station(a,b,[vent-.337,vent+.337] if vent is not None else [],.032))
    keep=np.ones((xline.size-1,rline.size-1),bool)
    if vent is not None:
        xx=.5*(xline[:-1]+xline[1:])
        rr=.5*(rline[:-1]+rline[1:])
        keep &= ~((abs(xx-vent)<.337)[:,None]&((rr>.473)&(rr<.885))[None,:])
    u=xline[None,:,None]
    r=rline[None,None,:]
    depth=np.array([1.,.955,.871,.766,.673,.58,.486,.389,.299,.235,.128,.044,.0])[:,None,None]
    # Extend each end of the hip a little under the next slope. Only
    # the western third of each long face fans out towards the corners.
    x=(r+.061)*u if end else u-r*np.clip((-.45-u)/(-.45-a),0.,1.)
    distance=(r-abs(x)) if end else (x+r-h.fork)
    hip=ramp(distance,.271,-.048)
    damp=ramp(r,eave-.413,eave)
    swell=noise(x*1.931,r*1.472,key)
    sheaf=noise(x*7.71+.343*swell,r*1.093,key+1)
    fine=noise(x*31.+.68*sheaf,r*4.612,key+4)
    breakage=noise(35.81*x+depth*3.7,15.721*r+depth*14.,key+6)
    lichen=noise(.714*x,1.884*r,key+13)
    dribble=noise(x*11.36+.781*sheaf,r*2.02,key+21)
    # The outer coat sags and carries a darker run below the repair.
    age=ramp(.646*lichen+.227*sheaf+.391*dribble,-.577,.77)
    dip=.026*swell+.018*sheaf+.012*fine+.011*sin(21.2*r+.51*swell)-.036*age
    shift=.041*sin(.901*x+key)+.021*sheaf+.014*swell+.006*breakage
    radial=r+damp*(.063*depth+shift)
    height=h.under(r)+.013*swell+(.441+dip-.044*hip)*depth
    height-=damp*(.033*depth+.271*shift+.004*breakage)
    weather=ramp(.56*sheaf+.54*lichen+.28*fine,-.321,.618)
    tint=mix(h.spec.straw,[.139,.112,.082],.779*weather+.087)
    tint=mix(SMOKED,tint,ramp(depth,0.,.44))
    tone=.965+.161*swell+.194*sheaf+.181*fine+.163*breakage-.182*age
    tone*=1.-damp*(.157+.122*dribble)
    if vent is not None:
        tone*=1.-.38*ramp(abs(x-vent+.083*swell),.733,.31)*ramp(r,2.42,.65)
    xyz=x[...,None]*t+radial[...,None]*d+height[...,None]*Z
    if end:
        xyz+=h.fork*X
    # Run the fibres down the true fall on each of the three slopes. Use
    # a separate unwrapped return at the eaves and at the eastern gable.
    uv=np.stack(np.broadcast_arrays((x+.279*depth+.006*sheaf)/1.226,
                                    (r*np.hypot(1.,h.pitch)+.234*depth+.011*swell)/1.785),axis=-1)
    dye=colour(tint,tone)
    coatwork.dress(h,x,r,key,eave,depth,xyz,dye)
    skin(group,xyz,dye,.013,.865,keep,sign<0,uv)
    coatwork.tufts(h,key,xline,rline,xyz[0],dye[0],vent,end)
    edge=xyz[::-1,:,-1].transpose(1,0,2)
    fringe(h,edge,d,t,sign,key)
    rods(h,xline,rline,xyz[0],sign,key)
    return xline,rline,xyz[0]


def fringe(h,ends,d,t,sign,key):
    """A broken face of transverse cut stalks and individually frayed tufts."""
    rng=np.random.default_rng(key+89)
    g=h.group("Cut straw")
    frac=np.linspace(0.,1.,ends.shape[1])
    root=mix(ends[:,:1],ends[:,-1:],frac)
    along=root@t
    curl=noise(along*8.13,frac*1.933,key+41)
    poke=noise(along*26.3,frac*7.012,key+42)
    chaff=noise(along*42.28,frac*15.49,key+46)
    tooth=ramp(-.52*poke+.769*curl+.684*chaff,.147,.654)
    bulge=(.026+.0061*curl+.0074*poke+.0049*chaff+.013*tooth)*(.53+.47*sin(np.pi*frac))
    dt=np.array([1.,.68,.017,-1.41])[:,None,None]
    xyz=root+(bulge*dt)[...,None]*d
    base=mix(h.spec.straw,[.136,.093,.043],.37)
    wet=ramp(frac+.08*poke,.611,.031)
    dye=colour(base,1.089+.219*curl+.262*poke+.163*chaff-.361*wet)
    uv=np.stack(np.broadcast_arrays((along+.004*curl+.613*bulge*dt)/.292,
                (root[...,2]+.002*poke+.906*bulge*dt)/(.292*np.hypot(1.,h.pitch))),axis=-1)
    skin(g,xyz,dye,.016,.902,np.ones(np.subtract(along.shape,1),bool),sign>=0,uv)
    loose=h.group("Loose straw")
    axis=along[:,0]
    coatwork.ends(h,key,frac,xyz[0],d)
    count=round(25.*(axis[-1]-axis[0]))
    x=np.repeat(rng.uniform(axis[0]+.027,axis[-1]-.027,count),4)
    x+=rng.uniform(-.017,.017,len(x))
    v=np.repeat(rng.uniform(.091,.89,count),4)+rng.uniform(-.047,.047,len(x))
    seat=sample(axis,frac,xyz[0],x,v)
    rise=rng.uniform(.027,.052,(len(x),1))
    first=seat-.046*d+rise*Z
    length=np.repeat(rng.uniform(.019,.111,count),4)[:,None]*rng.uniform(.68,1.31,(len(x),1))
    tips=seat+length*(.624*d-.879*Z)+rng.uniform(-.028,.028,(len(x),1))*t
    for a,b in zip(first,tips):
        stick(loose,a,b,rng.uniform(.0017,.0034),colour(base,rng.uniform(.672,1.663)),
              sides=6,end=.0012)


def rods(h,xline,rline,coat,sign,key):
    """Split rods are held against the upper face with paired spar ends."""
    g=h.group("Ridge binders")
    rng=np.random.default_rng(key+137)
    eave=rline[-1]
    a,b=xline[0],xline[-1]
    def held(count,seat):
        for i in range(count):
            f=np.linspace((i-.016)/count,(i+1.017)/count,17)
            path=seat(f,.012*sin(f*11.492+key))+.008*Z
            bent(g,path,rng.uniform(.0121,.0177),colour(OAK,rng.uniform(.493,1.013)))
        for at in np.linspace(.017,.98,3*count):
            u=np.linspace(-1.,1.,11)
            path=seat(at+.045*u/count,.071*u)+(.033-.078*u*u)[:,None]*Z
            bent(g,path,.0091,colour(WALNUT,rng.uniform(.843,1.317)))
    held(5 if not sign else 11,lambda f,q:sample(xline,rline,coat,
         a+(b-a)*(.017+.966*f),eave-.119-q))
    if sign:
        held(3,lambda f,q:sample(xline,rline,coat,b-.126-q,.211+f*(eave-.28)))
        g=h.group("Verge stock")
        h.beam(g,(b-.089,sign*(eave-.06),h.under(eave-.06)-.053),
               (b-.089,.0,h.top-.053),.107,.123,X,WALNUT,25,.014,.33,faces=4)
        # The cut gable exposes layers of worn straw under the split rod.
        r=rng.uniform(.241,eave-.119,219)
        x=b-rng.uniform(.008,.053,len(r))
        roots=sample(xline,rline,coat,x,r)
        tips=roots+rng.uniform(.06,.278,(len(r),1))*(sign*Y-h.pitch*Z)
        tips[:,0]=b+rng.uniform(.012,.067,len(r))
        for p,q in zip(roots-.057*Z,tips):
            stick(h.group("Loose straw"),p,q,rng.uniform(.0021,.0035),
                  colour(h.spec.straw,rng.uniform(.492,1.12)),sides=6,end=.0011)


def turn(h,side,hip,sign):
    """A dressed strip of flared bundles across the two overlapping hips."""
    g=h.stock("Turning courses","Laid straw")
    length=side[1][-1]
    r=np.linspace(.116,length-.049,117)
    u=np.linspace(-1.,1.,29)
    a,b=side[0][0],-.45
    # Take both margins directly from the adjacent irregular straw coats.
    span=.24*ramp(r,-.37,.79)+.016
    x=a+(span+.059)*(b-a)/(b-a+r)
    y=sign*(r-span)/(r+.061)
    p=sample(*side,x,r)
    q=sample(*hip,y,r)
    f=(u+1.)*.5
    arc=(1.-u*u)
    line=mix(p[:,None,:],q[:,None,:],f)
    lump=noise(r[:,None]*11.13,u*4.1,217)
    # The centre sits on the corner itself. This keeps a single low fold
    # rather than a cylindrical second ridge down the face.
    line+=arc[None,:,None]*.493*span[:,None,None]*(sign*Y-X)
    line+=((.029+.013*lump)*arc-.009)[...,None]*Z
    d=np.array([.0,-.012,-.088,-.128])[:,None,None]
    xyz=line+d[...,None]*Z
    gain=.804+.159*lump+.161*noise(r[:,None]*4.,u*18.19,212)
    tint=colour(h.spec.straw,gain)
    uv=np.stack(np.broadcast_arrays((u*span[:,None]+.571*d)/1.226,
                                    (r[:,None]*np.sqrt(2.+h.pitch**2)+.791*d)/1.785),axis=-1)
    skin(g,xyz,tint,.015,.863,np.ones((len(r)-1,len(u)-1),bool),sign<0,uv)


def covering(h):
    hip=slope(h,0)
    for sign in (-1,1):
        side=slope(h,sign)
        turn(h,side,hip,sign)
    ridge(h,h.fork-.128,h.x1+.326)
    smoke(h,h.spec.vent)
