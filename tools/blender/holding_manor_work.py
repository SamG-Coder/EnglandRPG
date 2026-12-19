"""Two swept earth floors, binding straw and small stores awaiting threshing."""
import numpy as np

from aperture_craft import TAU, colour, cos, noise, ramp, sin
from holding_build_parts import X, Y, Z
from holding_yard_forms import STRAW, stem
from holding_yard_surface import EARTH, STRAW as CULM
from holding_yard_work import bundle


def wear(x,y,key):
    """A slightly dished beating surface with two well-trodden approaches."""
    rib=x+.062*sin(1.228*y+key)+.037*sin(3.07*y-key)
    track=np.exp(-((abs(rib)-.729)/.166)**2)*ramp(abs(y),.153,2.91)
    bowl=np.exp(-.732*x*x-.25*y*y)
    scuff=noise(2.21*x,1.407*y,key)
    grit=noise(7.62*x,6.81*y,key+2)
    height=.01371-.00289*track-.00365*bowl+.00181*scuff+.00084*grit
    light=1.06-.117*track+.117*bowl+.133*scuff+.086*grit
    return height,light


def floor(h,u,key,rng):
    """Feather the compacted clay into the ground and retain a continuous top chart."""
    g=h.craft("Beaten earth",EARTH)
    # Radial quads with a slightly broken perimeter. The entire lower fan
    # is buried. There is no visible paving joint at either threshold.
    a=TAU*np.arange(138)/138.
    d=(cos(a)**6+sin(a)**6)**(-1./6.)
    d*=.992+.015*cos(7*a+key)+.009*sin(11*a+key)+.007*sin(21*a-key)
    r=np.r_[1.014,1.,np.linspace(.973,.019,52)][:,None]
    x=1.919*r*d*cos(a)
    y=3.561*r*d*sin(a)
    z,light=wear(x,y,key)
    edge=ramp(r+.015*sin(9*a+key),.872,.989)
    z-=edge*.0174
    z[0]=-.036
    light*=1.-.237*edge
    light+=.038*rng.standard_normal(x.shape)
    xyz=np.stack((u+x,y,z),axis=2)
    g.grid(xyz,colour((.219,.147,.091),light),.022,.864-.053*light,
           around=True,caps=True,uv=xyz[:,:,:2])
    g.charts[-1][-2:,:2]=xyz[[0,-1],:,:2].mean(axis=1)
    # Cullings are swept to one side. Some short stalks and grains remain
    # across the foot line. Place each one on the same analytic surface.
    litter=h.craft("Scattered straw and chaff",CULM)
    for i in range(241):
        sign=1. if (i+key)%5 else -1.
        if i%7:
            x=sign*rng.uniform(.901,1.461)
            y=rng.uniform(-2.39,2.37)
        else:
            x=rng.uniform(-1.42,1.463)
            y=rng.uniform(-2.747,2.786)
        a=rng.uniform(.0,TAU) if i%4==0 else rng.normal(1.32,.471)
        axis=cos(a)*X+sin(a)*Y
        side=cos(a)*Y-sin(a)*X
        length=.021+.239*rng.random()**2
        radius=rng.uniform(.00115,.00239)
        t=np.array([-.5,.083,.5])[:,None]
        p=u*X+x*X+y*Y+t*length*axis
        p[1]+=side*length*rng.uniform(-.083,.083)
        p[:,2]=wear(p[:,0]-u,p[:,1],key)[0]+radius*np.array([.397,1.24,.541])
        stem(litter,p,radius*np.array([.895,1.,.783]),STRAW*rng.uniform(.46,1.14),
             key=i,hint=Z,oval=.84)
    for j in range(59):
        x=rng.normal(1.237,.072)
        y=rng.normal(.932 if j%2 else -1.037,.179)
        a=rng.uniform(.0,TAU)
        axis=cos(a)*X+sin(a)*Y
        centre=(x+u)*X+y*Y+(wear(x,y,key)[0]+.00091)*Z
        p=centre+axis*np.array([-.00346,-.00219,.00037,.00227,.00302])[:,None]
        radius=np.array([.00048,.00134,.00166,.00124,.00061])*rng.uniform(.88,1.117)
        stem(litter,p,radius,STRAW*rng.uniform(.87,1.32),key=key+j,hint=Z,oval=.878)


def store(h,u,v,hand,rows,key,rng):
    """Nest each short pile in the gaps between the lower sheaves."""
    g=h.craft("Bound crop and cut ends",CULM)
    for row in range(rows):
        for col in range(rows-row):
            across=.327*(col-.5*(rows-row-1))+rng.uniform(-.012,.015)
            jitter=rng.uniform(-.033,.046)
            z=.155+.251*row+rng.uniform(-.009,.009)
            p=(u+jitter)*X+(v+across)*Y+z*Z
            q=p+hand*X*rng.uniform(1.059,1.179)+rng.uniform(-.036,.033)*Y
            q-=Z*(.049+.056*row)
            bundle(g,p,q,key+11*row+col,rng,stalks=16,exposed=True)
    width=rows*.164+.016
    h.block((u-.074*hand,v-width),(u+1.197*hand,v+width))
    litter=h.craft("Scattered straw and chaff",CULM)
    for j in range(rows*24):
        x=u+rng.uniform(-.469,1.036)*hand
        y=v+rng.uniform(-width-.259,width+.259)
        a=rng.normal(.0,.631)
        length=rng.uniform(.072,.434)
        r=rng.uniform(.00106,.00256)
        p=x*X+y*Y+r*.47*Z
        q=p+length*hand*(cos(a)*X+sin(a)*Y)
        mid=.5*(p+q)+.015*sin(j)*Y+r*1.155*Z
        stem(litter,[p,mid,q],[r,r*1.077,r*.89],STRAW*rng.uniform(.497,1.144),
             key=j,hint=Z,oval=.84)


def work(h):
    rng=np.random.default_rng(70153)
    for i,u in enumerate(h.site.doors):
        floor(h,u,724+i,rng)
    store(h,-11.25,2.142,-1.,3,531,rng)
    store(h,-12.579,2.163,-1.,2,917,rng)
    store(h,8.112,-2.297,1.,2,162,rng)
