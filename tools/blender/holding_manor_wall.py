"""Raised chalk walling, infilled panels and the two possible door stoppings."""
from copy import copy

import numpy as np

from holding_build_parts import (X,Y,Z,Wall,station,skin,rod,stick,
                                 OAK,WALNUT,BLEACHED,SMOKED,noise,ramp,mix,colour)
from holding_manor import layout
from holding_oven_stone import facing
from holding_yard_surface import STONE,EARTH

BED=.548


def plinth(w,a,b,height=BED,inset=.0):
    h=w.h
    middle=.18+inset
    p=w.p(a,middle,.0)
    q=w.p(b,middle,.0)
    side=np.cross(Z,w.t)
    back=h.craft("Earthen bedding",EARTH)
    chalk=h.craft("Weathered chalk",STONE)
    rod(back,p+Z*(.5*height-.062),q+Z*(.5*height-.062),.341,
        height+.107,[.149,.115,.067],side,.125)
    hue=np.array([.82,.79,.746]) if w.side=="S" else np.array([1.091,1.052,1.036])
    facing(chalk,h.rng,p,b-a,.392,w.t,side,-.114,height,hue,.319 if not inset else .229)
    g=h.stock("Wall grounds","Door and window linings")
    run=b-a
    n=max(1,round(run/5.468))
    for l,r in zip(np.linspace(a,b,n+1),np.linspace(a,b,n+1)[1:]):
        x=w.p(l-.012,middle,height+.041)
        y=w.p(r+.012,middle,height+.041)
        h.beam(g,x,y,.363,.162,w.d,WALNUT,17,.014,.307,knot=True,stain=True)
    h.block(w.p(a,-.036+inset,.0),w.p(b,.36+inset,.0))


def plaster(w):
    """Thick earthen panels with different repair and splash patterns by aspect."""
    h=w.h
    key=h.key()
    g=h.group("Daub and washes")
    marks=[]
    tops=[]
    for _,l,r,_,high in w.holes:
        marks.extend((l-.127,r+.127))
        tops.append(high+.131)
    uline=station(w.a,w.b,marks,.084)
    zline=station(BED-.017,h.spec.spring+.063,tops,.084)
    keep=np.ones((len(uline)-1,len(zline)-1),bool)
    midu=.5*(uline[:-1]+uline[1:])[:,None]
    midz=.5*(zline[:-1]+zline[1:])[None,:]
    for _,l,r,_,high in w.holes:
        keep &= ~((midu>l-.127)&(midu<r+.127)&(midz<high+.131))
    u=uline[None,:,None]
    z=zline[None,None,:]
    layer=np.array([.0,.082,.87,1.])[:,None,None]
    stain=noise(u*1.743,z*.975,key)
    dust=noise(9.7*u+stain,12.16*z,key+1)
    grain=noise(3.331*u,z*3.061+.452*stain,key+2)
    run=noise(8.473*u+.157*grain,z*.706,key+7)
    patch=ramp(grain*.586+.563*stain+.198*dust,.197,.643)
    splash=ramp(z+.121*stain+.091*run+.086*dust,1.063,.478)
    leak=ramp(z+run*.477+grain*.287,h.spec.spring-1.22,h.spec.spring+.083)
    if w.side=="N":
        leak*=.66
    shape=.013*grain+.012*stain+.007*run+.005*dust
    d=.068+.261*layer+(.5-layer)*2.*shape-.011*patch*(1.-layer)
    base=mix(h.spec.wash,[.484,.393,.274],patch)
    if w.side=="S":
        base=mix(base,[.273,.226,.127],.343)
    wet=mix(base,[.129,.092,.047],np.clip(.72*splash+.55*leak,.0,.917))
    dye=colour(wet,(.973+.115*stain+.161*dust+.096*run+.079*grain)*(1.-.334*layer))
    uv=np.stack(np.broadcast_arrays((u+.737*d+.092*stain+.025*run)/2.64,
                                     (z+.613*d+.057*grain+.009*dust)/2.64),axis=-1)
    skin(g,w.p(u,d,z),dye,.013,.829,keep,w.reverse,uv)


def gable(w):
    """Lapped, unevenly riven boards below the wide thatch projection."""
    h=w.h
    g=h.stock("Gable boards","Riven shutters")
    frame=h.stock("Gable grounds","Paired crucks and ties")
    pins=h.group("Frame pins")
    rng=h.rng
    bottom=h.spec.spring-.086
    for z in np.arange(bottom+.078,h.top-.238,.843):
        extent=(h.top-z)/h.pitch-.017
        h.beam(frame,w.p(-extent,.231,z),w.p(extent,.231,z),.152,.184,w.d,
               WALNUT,24,.013,.163,faces=3)
    for pos in (-2.09,.0,2.09):
        h.beam(frame,w.p(pos,.189,bottom-.016),w.p(pos,.189,h.under(abs(pos))-.066),
               .187,.146,w.t,SMOKED,17,.019,.171,knot=True)
    widths=rng.uniform(.183,.264,38)
    edges=np.r_[w.a,w.a+np.cumsum(widths)*(w.b-w.a)/widths.sum()]
    for i,(l,r) in enumerate(zip(edges,edges[1:])):
        u=.5*(l+r)
        half=.5*(r-l)+.012
        # The shoulder and bevel are cut to the rake at the head of
        # each single board. Reverse the outline on the far gable.
        t=np.linspace(.0,1.,13)[:,None]
        corners=np.array([[-1.,-.75],[-.98,-1.],[-.76,-1.],[.0,-1.],[.92,-1.],[1.,-.68],
                          [1.,.74],[.98,1.],[.772,1.],[.008,1.],[-.97,1.],[-1.,.71]])
        if w.reverse:
            corners=corners[::-1]
        s=u+half*corners[None,:,0]+.004*np.sin(i*.83+t*5.)
        layer=corners[None,:,1]
        face=.105+.031*layer+.022*corners[None,:,0]+.0039*np.sin(4.06*t+i)
        z0=bottom+rng.uniform(-.026,.024)
        z=z0+(h.under(abs(s))+.052-z0)*t
        tone=.823+.121*noise(s*19.68,z*4.559,41)+.17*layer+.16*ramp(t,.719,.093)
        dye=colour(OAK,rng.uniform(.734,1.193)*tone)
        g.grid(w.p(s,face,z),dye,.012,.816,around=True,caps=True)
        for level in np.arange(bottom+.078,h.under(abs(u))-.069,1.686):
            p=w.p(u,.117,level)
            stick(pins,p-.072*w.d,p+.127*w.d,.0116,BLEACHED,end=.0105,sides=13)


def studs(w):
    h=w.h
    g=h.stock("Wall braces","Paired crucks and ties")
    pegs=h.group("Frame pins")
    if w.long:
        sites=h.frames
    else:
        sites=(w.a+.204,-2.08,2.08,w.b-.207)
    for u in sites:
        h.beam(g,w.p(u,.098,BED-.023),w.p(u,.098,h.spec.spring+.061),
               .159,.213,w.t,OAK,16,.018,.347,knot=True,stain=True)
        for z in (BED+.046,h.spec.spring-.164):
            p=w.p(u,.088,z)
            stick(pegs,p-.121*w.d,p+.181*w.d,.0189,BLEACHED,end=.016,sides=13)
    for i,(left,right) in enumerate(zip(sites,sites[1:])):
        if any(left<a<right for _,a,_,_,_ in w.holes):
            continue
        hand=1 if i%2 else -1
        high=right if hand<0 else left
        low=high+hand*min(1.373,(right-left)-.13)
        p=w.p(low,.092,BED+.057)
        q=w.p(high,.092,2.441)
        for mid in (.0,.83):
            at=p+mid*(q-p)
            stick(pegs,at-w.d*.121,at+w.d*.13,.0158,BLEACHED,sides=13)
        h.beam(g,p,q,.168,.158,w.d,WALNUT,15,.013,.27,knot=True,stain=True)


def blocking(w,a,b,hi):
    """Stop the old opening just inside the face, leaving the original jambs."""
    # Share the live groups, placement and collisions, but use a separate
    # stream for repairs so that closing a door cannot change the roof.
    w=copy(w)
    h=copy(w.h)
    w.h=h
    h.rng=np.random.default_rng(h.spec.seed+round(a*1000))
    height=.934
    shift=.128
    plinth(w,a-.089,b+.089,height,shift)
    earth=h.craft("Inset eastern daub",EARTH)
    g=h.stock("Stopping frame","Door and window linings")
    for v in (a+.093,(a+b)*.5,b-.117):
        h.beam(g,w.p(v,.294,height-.084),w.p(v,.294,hi+.066),.123,.246,w.t,
               colour(BLEACHED,.768),15,.011,.303)
    p=w.p(a-.057,.319,(height+hi)*.5)
    q=w.p(b+.053,.319,(height+hi)*.5)
    rod(earth,p,q,.26,hi-height+.194,[.231,.151,.078],w.d,.083)
    h.beam(g,w.p(a-.12,.256,hi+.045),w.p(b+.118,.256,hi+.045),.21,.147,
           w.d,WALNUT,14,.015,.263)


def shell(h):
    from holding_manor_doors import entry
    for side in "SENW":
        w=Wall(h,side)
        if h.blocked and side=="S":
            w.holes=layout(h.site,False).holes["S"]
        plaster(w)
        if not w.long:
            gable(w)
        studs(w)
        first=w.a
        for kind,l,r,_,high in w.holes:
            plinth(w,first,l-.071)
            stopped=h.blocked and side=="S"
            entry(w,kind,l,r,high,stopped)
            if stopped:
                blocking(w,l,r,high)
            first=r+.071
        plinth(w,first,w.b)
