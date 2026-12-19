"""Long, weathered thatch slopes with a renewed course over the working yard."""
import numpy as np

import holding_build_coat as coatwork

from holding_build_parts import (X,Y,Z,WALNUT,OAK,SMOKED,skin,stick,
                                 noise,ramp,mix,colour,sin,cos)
from holding_build_roof import bind,bent,cut_face,sample


def side(h,sign,a,b):
    key=h.key()
    g=h.group("Laid straw")
    eave=h.half+h.spec.drip
    xl=np.linspace(a,b,554)
    yl=np.linspace(-.036,eave,57)
    x=xl[None,:,None]
    r=yl[None,None,:]
    t=np.array([1.,.943,.837,.682,.525,.372,.217,.088,.0])[:,None,None]
    far=ramp(np.minimum(x-a,b-x),.771,.05)
    lip=ramp(r,eave-.314,eave)
    wave=noise(x*1.97,r*1.03,key)
    sheaf=noise(x*9.07+.513*wave,r*.827,key+11)
    fibre=noise(x*26.2+.546*sheaf,r*3.538,key+12)
    crimp=noise(x*43.121+t*2.83,r*21.27+t*17.,key+18)
    stain=noise(x*1.546,r*1.412,key+75)
    splash=noise(x*16.37+.471*stain,r*4.635,key+115)
    age=ramp(.743*stain+.266*sheaf+.377*splash,-.341,.609)
    course=sin(17.72*r+.497*wave+.153*fibre)
    patch=(ramp(abs(x-h.site.doors[1]+.232*wave+.096*crimp),2.817,2.457)
           *ramp(r+.132*sheaf+.078*wave,2.119,2.362)) if sign>0 else .0
    flow=.019*wave+.024*sheaf+.011*fibre+.01*course
    height=h.under(r)+.013*wave+t*(.458+flow-.043*age+.061*patch)
    length=.031*sheaf+.026*wave+.043*sin(x*.566+key)+.011*crimp
    height-=lip*(.026*t+.29*length+.003*crimp)
    radial=r+lip*(.061*t+length)
    across=x+np.sign(x)*(far*(.034*sheaf+.021*wave+.004*crimp))
    xyz=across[...,None]*X+radial[...,None]*Y*sign+height[...,None]*Z
    grain=mix(h.spec.straw,[.151,.121,.092],.191+.648*age)
    grain=mix(grain,[.371,.249,.125],.718*patch)
    inside=mix([.149,.091,.041],[.269,.17,.082],.259+.342*sheaf)
    tint=mix(inside,grain,ramp(t,.03,.369))
    wash=(1.+.181*wave+.214*sheaf+.164*crimp+.161*fibre-.166*age)
    wash*=1.-.264*ramp(r,eave-.517,eave)*ramp(splash+.43*sheaf,-.47,.41)
    # Preserve the laid direction across weather patches and turn the UV
    # chart at the bevel from the upper course towards its undercoat.
    transverse=.306*(1.-t)
    uv=np.stack(((x+.009*wave+.014*sheaf+np.sign(x)*far*transverse)/1.226,
                 (r*np.hypot(1.,h.pitch)+transverse*h.pitch+.021*sheaf)/1.785),axis=-1)
    keep=np.ones((len(xl)-1,len(yl)-1),bool)
    dye=colour(tint,wash)
    coatwork.dress(h,x,r,key,eave,t,xyz,dye)
    skin(g,xyz,dye,.013,.862,keep,sign<0,uv)
    coatwork.tufts(h,key,xl,yl,xyz[0],dye[0])
    bind(h,key,eave,xl,yl,xyz[0])
    ends=xyz[::-1,:,-1].transpose(1,0,2)
    edge,u=cut_face(h,sign,key,ends)
    loose=h.group("Loose straw")
    rng=h.rng
    number=round(17.8*(b-a))
    seeds=np.repeat(rng.uniform(a+.027,b-.026,number),3)
    seeds+=rng.uniform(-.018,.018,len(seeds))
    layers=np.repeat(rng.uniform(.061,.926,number),3)+rng.uniform(-.041,.041,len(seeds))
    seat=sample(xl,u,edge,seeds,layers)
    fall=np.repeat(rng.uniform(.017,.107,number),3)[:,None]*rng.uniform(.713,1.311,(len(seeds),1))
    tips=seat+(.717*sign*Y-.914*Z)*fall+rng.uniform(-.025,.028,(len(seeds),1))*X
    for p,q in zip(seat-sign*.042*Y+.041*Z,tips):
        stick(loose,p,q,rng.uniform(.0016,.0032),colour(h.spec.straw,rng.uniform(.49,1.171)),
              sides=6,end=.0012)
    g=h.group("Verge stock")
    for outer,hand in ((a,-1.),(b,1.)):
        # The outer stock carries the lath ends, under the cut sheaves.
        x=outer-hand*.117
        h.beam(g,(x,.0,h.top-.071),(x,sign*(eave-.059),h.under(eave-.059)-.077),
               .113,.151,X,WALNUT,22,.016,.226,knot=True,faces=3)
        y=rng.uniform(.293,eave-.181,173)
        start=sample(xl,yl,xyz[0],outer-hand*rng.uniform(.027,.084,len(y)),y)
        finish=start+rng.uniform(.091,.271,(len(y),1))*(Y*sign-h.pitch*Z)
        finish[:,0]=outer+hand*rng.uniform(.035,.087,len(y))
        for p,q in zip(start-.054*Z,finish):
            stick(loose,p,q,rng.uniform(.0021,.0036),colour(h.spec.straw,rng.uniform(.57,1.135)),
                  sides=6,end=.0011)


def compression(h,a,b):
    """A continuous laid head of straw held down by rods and sharpened spars."""
    g=h.group("Ridge roll")
    binders=h.group("Ridge binders")
    key=h.key()
    xlines=np.linspace(a-.023,b+.026,524)
    across=np.linspace(-.569,.569,29)
    x=xlines[None,:,None]
    y=across[None,None,:]
    t=np.array([.0,.086,.912,1.])[:,None,None]
    warp=.027*sin(1.799*x+key)+.019*cos(.617*x+key)
    thatch=noise(x*6.31,y*3.11,key)
    folded=noise(x*21.19,y*5.31,key+1)
    worn=ramp(noise(x*1.63,y*2.29,key+2)+.631*folded,-.443,.673)
    under=.311-.123*abs(y)
    roof=h.top+.569+.012*thatch+.018*folded+.028*sin(x*2.378+key)
    roof-=.94*np.sqrt(y*y+.097**2)-.091
    roof-=.033*worn
    # Ease the depth of the compressed head under each edge. The tension
    # sticks straddle this fall with both ends sunk into the thatch.
    rounded=ramp(abs(y),.37,.568)
    shift=np.sign(x)*ramp(np.minimum(x-a,b-x),.216,.0)
    bend=shift*(.067*thatch+.033*folded+.014*sin(t*3.24))
    xyz=((x+bend)[...,None]*X+(y+warp+(.038*thatch+.016*folded)*rounded)[...,None]*Y
         +(roof-t*under-.069*rounded)[...,None]*Z)
    tint=mix(h.spec.straw,[.129,.108,.081],.391+.382*worn)
    dye=colour(tint,.962+.282*folded+.192*thatch)
    uv=np.stack(np.broadcast_arrays((x+.013*thatch+t*shift*under)/1.226,
                                   (y*1.416+.018*folded+.057*t)/1.785),axis=-1)
    keep=np.ones((len(xlines)-1,len(across)-1),bool)
    skin(g,xyz,dye,.016,.826,keep,False,uv)
    for sign in (-1.,1.):
        nodes=np.linspace(a+.048,b-.038,31)
        for l,r in zip(nodes,nodes[1:]):
            xx=np.linspace(l-.018,r+.018,18)
            p=sample(xlines,across,xyz[0],xx,sign*.387+.016*sin(4.41*xx))
            bent(binders,p+.009*Z,.0176,colour(OAK,h.rng.uniform(.581,1.062)))
    for x0 in np.linspace(a+.131,b-.123,67):
        for phase in (-.071,.079):
            yy=np.linspace(-.562,.562,21)
            xx=x0+phase*yy
            p=sample(xlines,across,xyz[0],xx,yy)
            z=.021-.128*ramp(abs(yy),.417,.561)
            bent(binders,p+z[:,None]*Z,h.rng.uniform(.0087,.0126),
                 colour(WALNUT,h.rng.uniform(.877,1.537)))


def covering(h):
    a,b=h.x0-.379,h.x1+.382
    for sign in (-1.,1.):
        side(h,sign,a,b)
    compression(h,a,b)
