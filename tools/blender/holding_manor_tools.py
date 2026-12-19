"""One paused threshing task on the north edge of the southern working floor.

All positions are in the barn's local frame. The two opened threshing lanes
stay clear. Objects laid on the lip of the floor use its actual triangles.
"""
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

from aperture_craft import TAU, basis, colour, cos, ramp, section, sin
from holding_build_parts import X, Y, Z
from holding_craft_maps import HIDE
from holding_yard_forms import STRAW, stem
from holding_yard_surface import STRAW as CULM, WICKER
from holding_yard_work import bundle, grain_ear


def surface(g):
    """Return local heights above grade before any material seam splits."""
    points=np.concatenate(g.points)
    polygons=[f.tolist() for part in g.faces for f in part]
    tree=BVHTree.FromPolygons(points.tolist(),polygons)

    def level(u,v):
        p=tree.ray_cast(Vector((u,v,.72)),Vector((0.,0.,-1.)),1.)[0]
        return max(.0,p.z) if p is not None else .0

    return level


def band(g,path,across,width,thickness,tint,key):
    """Curved thong, retaining the reveal of its cut edge as it folds."""
    path=np.asarray(path)
    d=np.gradient(path,axis=0)
    d/=np.linalg.norm(d,axis=1)[:,None]
    y=np.cross(d,across)
    y/=np.linalg.norm(y,axis=1)[:,None]
    x=np.cross(y,d)
    u,v=section(width,thickness,.00059,3,1,segments=3).T
    a=np.linspace(.0,1.,len(path))[:,None]
    scale=(.992+.029*cos(a*14.+key)+.017*sin(a*23.-key))
    xyz=path[:,None]+(scale*u)[:,:,None]*x[:,None]+v[None,:,None]*y[:,None]
    burnish=ramp(abs(u),width*.378,width*.487)
    light=(.96+.091*cos(a*7.+u*239.+key))*(1.+.211*burnish)
    g.grid(xyz,colour(tint,light),.038+.012*burnish,.59-.09*burnish,around=True,caps=True)


def haft(wood,leather,head,tail,heavy):
    """Shouldered stave and its eye, with the eye tails bound into the neck."""
    length,x,y,z=basis(tail-head,Y)
    key=6 if heavy else 3
    p=np.array([.0,.001,.003,.007,.012,.014,.017,.022,.031,.052,.063,.071,.085,.098])
    d=np.r_[p,np.linspace(.122,length-.035,37),length-.016,length-.006,
            length-.003,length-.001,length]
    knob=.0263 if heavy else .0212
    neck=.0203 if heavy else .0151
    root=.0275 if heavy else .0187
    foot=.0318 if heavy else .0181
    section_r=[knob*.753,knob*.849,knob*.945,knob,knob,knob*.969,knob*.841,
               neck*1.021,neck,neck,neck*1.027,neck*1.096,root*.978,root]
    body=root+(foot-root)*d[len(p):]/length
    r=np.r_[section_r,body]
    r[-4:]*=[.987,.945,.884,.746]
    t=d[:,None]/length
    grip=ramp(t,.55,.76)*ramp(t,1.,.918)
    wear=grip*.4+.52*ramp(t,.34,.81) if heavy else grip
    a=np.arange(44)*TAU/44
    faceting=.015*cos(a*9.+key+.72*t)+.024*sin(a*2.+key)+.009*sin(a*5.+9.*t)
    r=r[:,None]*(1.+faceting-.035*wear)
    centre=head+d[:,None]*x+(.004*y+.00145*z)*sin(t*np.pi)
    xyz=centre[:,None]+r[:,:,None]*(cos(a)[:,None]*y+sin(a)[:,None]*z)
    tint=(.223,.124,.052) if heavy else (.286,.175,.084)
    light=.961+.108*sin(a*3.+key+4.8*t)+.086*cos(a*8.+t*7.)-.172*wear
    light*=1.-.204*np.exp(-((d[:,None]-.039)/.024)**2)
    wood.grid(xyz,colour(tint,light),.023+.053*wear,.696-.243*wear,around=True,caps=True)

    # The tongue passes over both shoulders and doubles back over the head.
    # Leave a gap beyond the end for the separate transverse leather link.
    run=np.array([.079,.071,.062,.045,.033,.024,.019,.014,.008,.002,-.006,-.013])
    offset=np.interp(run,p,section_r)+.00107
    offset[-4:]=knob+.00107
    loop=head+run[:,None]*x
    a=np.linspace(.0,np.pi,21)[1:-1,None]
    bow=head+(-.013-(knob+.007)*sin(a))*x+(knob+.00107)*cos(a)*z
    path=np.vstack((loop+offset[:,None]*z,bow,(loop-offset[:,None]*z)[::-1]))
    band(leather,path,y,.0167,.00374,(.136,.067,.033),key)
    # Several tight turns of a narrow thong lock the folded tails.
    t=np.linspace(.0,1.,89)[:,None]
    a=key+TAU*t*4.168
    r=neck+.00122+.00335*abs(sin(a))**14
    path=head+(.0256+.0349*t)*x+r*(cos(a)*y+sin(a)*z)
    band(leather,path,x,.00861,.00241,(.194,.098,.049),key+4)


def flail(h):
    """Fold the shorter beater back alongside the staff."""
    wood=h.stock("Threshing staff and beater","Rafters and purlins")
    leather=h.craft("Flail leather",HIDE)
    upper=np.array([-2.186,1.263,.0266])
    lower=np.array([-2.186,1.358,.0315])
    for head,tail,heavy in [(upper,(-.746,1.189,.0177),False),
                            (lower,(-1.461,1.587,.0301),True)]:
        haft(wood,leather,head,np.array(tail),heavy)
        h.bar(head,np.array(tail),.047)
    a=np.linspace(-.051,TAU+.263,57)[:,None]
    path=(upper+lower)*.5-.0428*X+(.0196*cos(a)-.0031*sin(a))*X+.0531*sin(a)*Y
    path+=(.00467*sin(a)+.00148*cos(2.*a))*Z+.0031*ramp(a,TAU-.22,TAU)*X
    band(leather,path,Z,.0116,.00361,(.151,.079,.039),9)


def fan(h,rng):
    """A shallow winnowing basket with lowered lip and two oval finger holds."""
    g=h.craft("Withy winnowing fan",WICKER)
    centre=np.array([-.641,2.248,.0083])
    light=np.array([.319,.189,.071])
    stakes=31

    def shell(radius,theta,over=.0):
        r,a=np.broadcast_arrays(radius,theta)
        tip=.103+.049*cos(a)+.0053*cos(5.*a+.74)
        bulge=1.+.018*sin(4.*a+.1)+.014*cos(3.*a-1.19)
        radial=bulge[...,None]*(.306*cos(a)[...,None]*X+.396*sin(a)[...,None]*Y)
        bed=centre+r[...,None]*radial+(tip*r**4.23+.00151*r**2*sin(8.*a))[...,None]*Z
        rise=4.23*tip*r**3.23/np.sum(radial*radial,axis=-1)
        normal=Z-rise[...,None]*radial
        normal/=np.linalg.norm(normal,axis=-1)[...,None]
        return bed+normal*np.asarray(over)[...,None]

    for j in range(3):
        axis=cos(j*TAU/3.)*X+sin(j*TAU/3.)*Y
        path=centre+np.linspace(-.047,.052,11)[:,None]*axis
        path+=(j-1)*.00417*cos(np.linspace(-1.47,1.49,11))[:,None]*Z
        stem(g,path,.0037,light*.89,sides=10,key=j+44,hint=Z,oval=1.371)
    for j in range(stakes):
        a=j*TAU/stakes
        # Extra stakes begin beneath the first turns, outside the crossed base.
        r=np.linspace(.018 if j%3==0 else .124,1.,25)
        stem(g,shell(r,a),.00436*(.88+.21*r),light*rng.uniform(.69,.973),
             sides=10,key=j,hint=cos(a)*Y-sin(a)*X,oval=.883)
    # Odd stake count alternates the side met on consecutive turns. Keep
    # each split rod seated in the weave as it turns up into the steeper rim.
    t=np.linspace(.0,1.,stakes*3*41+1)
    r=.041+.957*(1.-(1.-t)**1.203)
    a=TAU*t*41.
    relief=.00517*cos(.5*stakes*a)*ramp(r,.086,.207)+.00073*sin(5.*a)
    path=shell(r,a,relief)
    # Bury the splice of each new length beneath its neighbour.
    for j,start in enumerate(range(0,len(t)-1,stakes*3*3)):
        portion=path[start:start+stakes*3*3+2].copy()
        if start:
            portion[0]-=.0049*Z
        stem(g,portion,.00247,light*rng.uniform(.784,1.138),sides=8,key=j,
             hint=Z,oval=2.674)
    a=np.linspace(-.073,TAU+.07,157)
    for j,z in enumerate((-.0033,.0078)):
        p=shell(1.002,a)+z*Z-.0038*Z*ramp(a,TAU-.051,TAU+.071)[:,None]
        stem(g,p,.00661,light*(.769+.191*j),sides=12,key=4+j,hint=Z)
    # A continuous narrower skein winds over the upper rods.
    a=np.linspace(.0,TAU+.039,763)
    p=shell(1.002,a,.00955*cos(a*68.))+(.0024+.0136*sin(a*68.))[:,None]*Z
    stem(g,p,.00177,light*.73,sides=8,key=901,hint=Z)
    for j,side in enumerate((-1.,1.)):
        # Each handle engages the rim at both ends. Lift the ends of the
        # carried span far enough to fit the hand under the centre.
        a=side*np.pi*.5
        b=np.linspace(-np.pi*.5,np.pi*.5,37)
        p=shell(1.,a+.244*sin(b))
        p+=cos(b)[:,None]*(.0651*Z+.042*side*Y)
        p[0]-=.011*Z
        p[-1]-=.011*Z
        stem(g,p,.0086,light*.856,sides=14,key=43+j,hint=Y,oval=.846)
        for offset in (-.244,.244):
            t=np.linspace(-.5,.5,45)
            angle=t*TAU*3.81
            rim=shell(1.,a+offset+.074*t,.0106*cos(angle))
            rim+=(.005+.0152*sin(angle))[:,None]*Z
            stem(g,rim,.00269,light*.68,key=j+21,hint=X)
    h.block((-.969,1.804),(-.318,2.701))
    # Keep only a few remnants of an earlier batch on the woven bottom.
    seat=surface(g)
    small=h.craft("Scattered straw and chaff",CULM)
    for j in range(34):
        u,v=rng.normal((-.616,2.215),(.052,.078))
        z=seat(u,v)
        if z>.002:
            kernel(small,np.array((u,v,z+.00053)),rng,j)


def kernel(g,centre,rng,key):
    """Asymmetric grain with the crease modelled along one side."""
    a=rng.uniform(.0,TAU)
    direction=cos(a)*X+sin(a)*Y
    right=cos(a)*Y-sin(a)*X
    t=np.array([-.00381,-.00327,-.00227,-.00048,.00081,.0021,.00294,.0033])[:,None]
    r=np.array([.00033,.00073,.00131,.00162,.00155,.00131,.00092,.00041])[:,None]
    a=np.arange(12)*TAU/12.
    size=rng.uniform(.832,1.147)
    radial=right*cos(a)[:,None]+.871*Z*sin(a)[:,None]
    radial[3]*=.631
    c=centre+t*size*direction
    xyz=c[:,None]+(r*size)[:,:,None]*radial
    shade=(.912+.115*sin(2.8*a+key)+.041*cos(7.*a))*(.9+.117*sin(417.*t))
    g.grid(xyz,colour(STRAW*rng.uniform(.767,1.218),shade),.021,.711,around=True,caps=True)


def loose_band(g,level,rng):
    """The released straw tie curls on the earth next to the cut heels."""
    t=np.linspace(.0,1.,68)
    u=-2.46+.807*t+.043*sin(2.2*np.pi*t)
    v=2.053-.217*sin(1.831*np.pi*t+.313)-.053*cos(np.pi*3.7*t)
    z=np.array([level(x,y) for x,y in zip(u,v)])+.00563+.005*(1.+cos(t*23.))
    line=np.stack((u,v,z),axis=1)
    side=np.stack((-np.gradient(v),np.gradient(u),0.*v),axis=1)
    side/=np.linalg.norm(side,axis=1)[:,None]
    for j in range(5):
        angle=t*TAU*4.53+j*TAU/5.
        scale=1.+1.36*ramp(abs(t-.5),.379,.5)
        path=line+(.00438*scale)[:,None]*(cos(angle)[:,None]*side+sin(angle)[:,None]*Z)
        path[0,0]+=rng.uniform(-.058,.0)
        path[-1,0]+=rng.uniform(.0,.033)
        stem(g,path,.00321/np.sqrt(scale),STRAW*rng.uniform(.582,.946),
             key=98+j,hint=Z,oval=1.12)


def opened(h,level,rng):
    """Set the heads towards the hard floor, fan apart five flattened handfuls."""
    g=h.craft("Opened sheaf",CULM)
    for k in range(5):
        side=k-2
        length=rng.uniform(.993,1.087)
        heel=-2.532+rng.uniform(-.039,.029)
        t=np.array([.0,.034,.124,.208,.338,.486,.561,.678,.747,.856,.927,.977,1.])
        u=heel-length*t
        v=2.028+side*(.073+.053*t)+.015*sin(5.6*t+.47*k)
        v+=.037*cos(4.317*t+.1*k)
        z=np.array([level(x,y) for x,y in zip(u,v)])+.025+.008*sin(6.65*t+1.2*k)
        centre=np.stack((u,v,z),axis=1)
        a=np.arange(28)*TAU/28
        radial=cos(a)[:,None]*Y-.61*sin(a)[:,None]*Z
        r=.048+.006*sin(8.*t+k)-.021*ramp(t,.886,1.)
        swell=1.+.11*cos(6.*a+.74*k+3.1*t[:,None])+.076*sin(9.*a-k)
        xyz=centre[:,None]+(r[:,None]*swell)[:,:,None]*radial
        xyz[0]+=(.023*sin(7.*a+k)+.014*cos(3.*a))[:,None]*X
        xyz[-1]+=(-.045*sin(6.*a-.6*k))[:,None]*X
        shade=.656+.142*cos(8.*a-k)+.092*sin(11.*a+6.*t[:,None])
        g.grid(xyz,colour(STRAW,shade),.017,.837,around=True,caps=True)
        for j in range(24):
            angle=rng.uniform(.036,3.125)
            tangent=cos(angle)*Y+sin(angle)*Z*.591
            width=rng.uniform(.817,1.329)
            path=centre+(r*width)[:,None]*tangent
            path[0,0]+=rng.uniform(-.012,.114)
            path[0,1]+=rng.uniform(-.043,.041)
            path[5:7]=centre[5:7]+r[5:7,None]*tangent*.762
            path[9:]+=(t[9:]-t[8])[:,None]*rng.normal((-.211,.0,.053),(.083,.231,.051))
            shade=STRAW*rng.uniform(.663,1.218)
            start=path[-1].copy()
            end=start+rng.normal((-.078,.0,-.019),(.015,.017,.024))
            end[2]=max(level(*end[:2])+.0072,end[2])
            key=k*24+j
            stem(g,path,rng.uniform(.0014,.00255)*(1.07-.245*t),shade,hint=Z,key=key)
            if j%9:
                grain_ear(g,start,end,shade*.851,key,Y)
    loose_band(g,level,rng)
    h.block((-3.858,1.696),(-2.427,2.371))


def prepare(h):
    """Stage one batch beside the southern crossing. Keep the haul lanes open."""
    rng=np.random.default_rng(130189)
    flail(h)
    fan(h,rng)
    level=surface(h.other["Beaten earth"])
    opened(h,level,rng)
    g=h.craft("Bound crop and cut ends",CULM)
    for i,(u,v,length) in enumerate(((-2.476,2.553,1.117),(-2.571,2.887,1.049))):
        p=u*X+v*Y+.158*Z
        q=p-length*X+.025*Y-.047*Z
        bundle(g,p,q,621+i,rng,stalks=29,exposed=True)
    h.block((-3.879,2.369),(-2.348,3.104))
    litter=h.craft("Scattered straw and chaff",CULM)
    for j in range(104):
        u,v=rng.normal((-3.775,1.938),(.194,.285)) if j%3 else rng.normal((-1.217,2.021),(.218,.281))
        if j%5:
            kernel(litter,np.array((u,v,level(u,v)+.00057)),rng,701+j)
        else:
            a=rng.normal(-.241,.972)
            axis=cos(a)*X+sin(a)*Y
            p=u*X+v*Y+np.linspace(-.5,.5,5)[:,None]*rng.uniform(.021,.128)*axis
            p[:,2]=[level(x,y) for x,y,_ in p]
            p[:,2]+=np.array((.00067,.00256,.00417,.00158,.00063))
            stem(litter,p,.00137,STRAW*rng.uniform(.431,.927),hint=Z,key=j+814)
