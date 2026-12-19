"""Full-depth, double-pitched laid straw. Profiles remain open at the smoke eye."""
import numpy as np

from holding_build_parts import (X, Y, Z, SMOKED, STRAW, OAK, WALNUT, ramp,
                                 mix, colour, noise, cos, sin, rod, stick, tube, skin, station)


def covering(h):
    low=h.x0-.331
    high=h.x1+.331
    eave=h.half+h.spec.drip
    for sign in (-1,1):
        key=h.key()
        slope(h,low,high,sign,key,eave)
        verge(h,low,high,eave,sign,key)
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
    u=np.array([1.,.956,.84,.62,.35,.114,.034,0.])[:,None,None]
    f=noise(x*1.9,r*1.3,key+10)
    bundle=noise(x*6.1+.36*f,r*1.39,key+11)
    stems=noise(x*21.6+.44*bundle,r*3.07,key+12)
    ends=noise(x*35.5+u*2.1,r*19.+u*13.,key+13)
    edge=ramp(r,eave-.30,eave)
    finish=ramp(np.minimum(x-a,b-x),.31,0.)
    # Depth across a sheaf is measured vertically. A 430 mm vertical
    # offset gives about 300 mm normal depth on the house rake.
    fall=.023*f+.035*bundle+.016*ends+.029*sin(2.47*x+key)+.057*sin(.964*x+key)
    radial=r+edge*(.069*u+fall)
    across=x+(x-(a+b)*.5)*finish*(.005*f+.0012*ends)
    height=h.under(r)+thickness(x,r,u,key)-edge*(.035*u+.016*ends+.32*fall)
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
    uv=np.stack(((across+.019*bundle+.012*f)/1.226,
                  (r*np.hypot(1.,h.pitch)+.39*(1.-u)+.033*f+.071*bundle)/1.785+
                  np.zeros_like(across)),axis=-1)
    skin(g,xyz,rgb,.015,.862,keep,sign<0,uv)


def verge(h,low,high,eave,sign,key):
    """Culms at the lip vary in exposure and length and break the cut line."""
    g=h.group("Loose straw")
    n=int((high-low)*46.)
    if n:
        x=h.rng.uniform(low+.014,high-.014,n)
        run=h.rng.uniform(.054,.257,n)
        r=eave-run
        start=h.under(r)+thickness(x,r,1.,key)-.031
        end=h.under(eave)+thickness(x,eave,1.,key)-h.rng.uniform(.039,.175,n)
        spread=h.rng.uniform(-.042,.047,n)
        lip=h.rng.uniform(.054,.143,n)
        tint=colour(STRAW,h.rng.uniform(.53,1.51,n))
        for i in range(n):
            a=(x[i],h.cy+sign*r[i],start[i])
            b=(x[i]+spread[i],h.cy+sign*(eave+lip[i]),end[i])
            stick(g,a,b,h.rng.uniform(.002,.0057),tint[i],sides=4,end=.0016)
    # Burst ends run from buried roots out through the cut face. Vary the
    # exposure of bunches independently of the underlying broad envelope.
    n=int((high-low)*32)
    rng=np.random.default_rng(key+137)
    x=np.repeat(rng.uniform(low+.016,high-.016,n),2)
    x+=rng.uniform(-.018,.018,len(x))
    t=rng.uniform(.07,.94,len(x))
    z=h.under(eave)+thickness(x,eave,t,key)
    f=noise(x*1.9,eave*1.3,key+10)
    b=noise(x*6.1+.36*f,eave*1.39,key+11)
    ends=noise(x*35.5+t*2.1,eave*19.+t*13.,key+13)
    fall=.023*f+.035*b+.016*ends+.029*sin(2.47*x+key)+.057*sin(.964*x+key)
    z-=.035*t+.016*ends+.32*fall
    radius=eave+.069*t+fall
    gain=rng.uniform(.54,1.53,len(x))*(.94-h.spec.ageing*.264)
    length=rng.uniform(.027,.121,len(x))
    for i in range(len(x)):
        p=(x[i],h.cy+sign*(radius[i]-.042),z[i]+.018)
        q=(x[i]+rng.uniform(-.03,.03),h.cy+sign*(radius[i]+length[i]*.68),
           z[i]-length[i])
        stick(g,p,q,rng.uniform(.0022,.0053),colour(STRAW,gain[i]),sides=3,end=.0014)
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
    z=rise(x,r)+.013*f+.020*tufts-(1.-u)*(.289-abs(r)*.413)
    cut=x+(.035*f+.016*tufts)*ramp(np.minimum(x-low,high-x),.125,.0)
    wear=noise(x*1.72,r*4.,key+38)*.24+h.spec.ageing
    grey=mix(h.spec.straw,[.153,.118,.084],.76*wear)
    rgb=colour(grey,.98+.167*f+.31*tufts-.144*wear)
    xyz=np.stack(np.broadcast_arrays(cut,y,z),axis=-1)
    uv=np.stack(np.broadcast_arrays((x+.011*f)/1.226,(r*1.53+.013*tufts)/1.785),
                axis=-1)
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
