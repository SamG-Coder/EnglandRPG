"""A low domestic cooking fire for the West Row interior trials.

Each hot surface has its own thermal response. Both groups use the
same opaque charcoal charts as the surrounding fuel when the fire is out.
"""
import numpy as np

from aperture_craft import TAU, colour, cos, mix, noise, ramp, sin
from holding_craft_maps import CHAR
from holding_yard_surface import YardGroup, STONE
from holding_yard_forms import X, Y, UP as Z

POT=np.array([-.173,.061])
HOT=np.array([.166,-.158])
CORES="Hearth | Exposed ember cores"
CRACKS="Hearth | Heat fissures"
BLACK=np.array([.025,.021,.018])
DUST=np.array([.218,.208,.189])
FLOOR=np.array([.221,.151,.087])


def flake(g,c,r,h,tint,rng,*,angle=None,sides=7,stone=False,uv_scale=1.,slope=None,
          clinker=False):
    """A broken chip or slab with a narrow shoulder round irregular edges."""
    if angle is None:
        angle=rng.uniform(.0,TAU)
    a=TAU*(np.arange(sides)+rng.uniform(-.231,.231,sides))/sides
    b=rng.uniform(.761,1.164,sides)
    corners=b[:,None]*np.column_stack((cos(a),sin(a)))
    following=np.roll(corners,-1,axis=0)
    if stone:
        f=np.array([.055,.282,.714,.947])[None,:,None]
        points=((1.-f)*corners[:,None]+f*following[:,None]).reshape(-1,2)
        points*=rng.uniform(.968,1.029,(len(points),1))
        layers=np.array([-.91,-.82,-.588,-.251,.36,.639,.841,.953,.987,.996])
        widths=np.array([.699,.881,.947,.993,1.,.951,.901,.803,.513,.192])
        difference=.041
    else:
        points=corners
        layers=np.array([-.951,-.491,.511,.864,.991])
        widths=np.array([.749,.976,1.,.936,.719])
        difference=.069
        if clinker:
            # Heat opens radial fractures. Leave one inclined shoulder
            # relatively intact and break away the rest of the crown.
            high=.17+.13*sin(2.*angle+16.*c[0])
            widths=np.array([.547,.882,1.,.656+high*.47,.194+high])
            layers=np.array([-.936,-.463,.219,.673,.985])
            difference=.133
    edge=rng.uniform(.763,1.098,len(points))
    shape=widths[:,None]*rng.uniform(1.-difference,1.+difference,(len(layers),len(points)))
    if clinker:
        shape[-2:]*=1.+np.array([[.14],[.352]])*sin(a+angle)
        shape[0]*=1.-.23*sin(a-angle)
    p=points*r
    x=p[:,0]*cos(angle)-p[:,1]*sin(angle)
    y=p[:,0]*sin(angle)+p[:,1]*cos(angle)
    edge=1.+(edge-1.)*(.714 if stone else 1.)
    z=layers[:,None]*h*(1.+(edge-1.)*widths[:,None]**2)
    if slope is None:
        slope=rng.uniform(-.249,.249,2)*h*(1.91 if clinker else 1.)
    z+=shape*(points@slope)
    if stone:
        # Keep a shallow split face and a broken shoulder.
        high=layers[:,None]
        flat=np.minimum(high,.942)*h+shape*(points@slope)
        z+=ramp(high,.475,.878)*(flat-z)
        pock=noise(shape*x*31.13+c[0],shape*y*26.24+c[1],47)
        z+=.0018*pock*ramp(high,.32,.91)
    xyz=np.asarray(c)+(x*shape)[...,None]*X+(y*shape)[...,None]*Y+z[...,None]*Z
    normal=rng.uniform(.786,1.132,shape.shape)
    gain=normal*(.831+.214*layers[:,None]+.128*edge)
    dye=colour(tint,gain)
    if clinker:
        dye=colour(dye,.721+.379*sin(2.*a+.51*angle)+.232*layers[:,None])
    if stone:
        dx=xyz[...,:2]-HOT
        distance=np.linalg.norm(dx,axis=-1)
        soot=ramp(distance+.021*normal,.514,.274)*ramp(xyz[...,2],.121,.02)
        patch=noise(xyz[...,0]*22.,xyz[...,1]*18.,71)
        dye=mix(dye,colour(tint,1.+.153*patch),ramp(layers[:,None],.532,.924))
        stained=ramp(distance+.047*patch,.553,.328)
        dye=mix(dye,[.068,.058,.053],.324*soot+.592*stained)
        dye=colour(dye,.923+.117*patch)
    # Continue around the shallow, split edge with the same chart.
    uv=(xyz[...,:2]+xyz[...,2:]*[.371,.533])*uv_scale
    g.grid(xyz,dye,.012,.891,around=True,caps=True,uv=uv)
    return xyz


class Bed:
    def __init__(self,origin,key,power):
        self.origin=origin
        self.key=key
        self.rng=np.random.default_rng(key+8562)
        self.live=power>0.
        self.full=power>.7
        self.bed=YardGroup("Hearth | Scuffed ash bed",CHAR)
        self.stone=YardGroup("Hearth | Burnt chalk",STONE)
        self.ash=YardGroup("Hearth | Cinders and pale ash",CHAR)
        self.fuel=YardGroup("Hearth | Cleft wood and brush ends",CHAR)
        self.scales=YardGroup("Hearth | Lifted charcoal scales",CHAR)
        self.cores=YardGroup(CORES,CHAR)
        self.cracks=YardGroup(CRACKS,CHAR)

    def emit(self):
        for group in (self.bed,self.stone,self.ash,self.fuel,self.scales,self.cores,self.cracks):
            if group.first:
                obj=group.object()
                obj.location=self.origin
                if group is self.cores:
                    obj["thermal_role"]="ember_core"
                elif group is self.cracks:
                    obj["thermal_role"]="heat_fissure"

    def radius(self,a):
        return 1.+.063*sin(3.*a+self.key)+.049*cos(7.*a+.4)+.021*sin(15.*a-.511)

    def profile(self,x,y):
        x,y=np.broadcast_arrays(x,y)
        a=np.arctan2(y/.522,x/.623)
        f=np.hypot(x/.623,y/.522)/self.radius(a)
        crumb=noise(x*21.7,y*33.1,self.key)
        scuff=noise(x*5.3,y*7.4,self.key+1)
        fire=np.hypot((x-HOT[0])/.142,(y-HOT[1])/.176)
        press=np.hypot(x-POT[0],y-POT[1])
        seat=ramp(press,.148,.095)
        rake=ramp(abs(y-.012*crumb-.141*x+.255),.173,.041)*ramp(x,.216,-.31)
        grooves=noise(x*6.41,y*73.3-8.*x,self.key+3)
        bank=ramp(f,.918,.694)*ramp(f,.174,.397)
        z=.018+.009*scuff+.006*crumb+.009*bank+.008*grooves*rake
        z+=.018*ramp(fire,1.237,.368)*float(self.live)
        # The scatter thins out over handbreadths. Raking drags a few
        # tongues farther down the packed earth than the undisturbed ash.
        ash=f+.046*crumb+.023*noise(x*56.,y*71.,self.key+11)+.034*grooves*rake
        z*=1.-.84*ramp(ash,.521,.891)
        z-=.015*ramp(ash,.719,.974)
        z=z*(1.-seat)+.03242*seat
        return np.maximum(-.014,z),crumb,scuff,fire,grooves*rake,bank

    def height(self,x,y):
        return self.profile(x,y)[0]

    def grade(self,x,y):
        """Seat tiny flakes on the tessellated scatter or the bare floor."""
        p,_,_,_=self.surface.ray_cast((x,y,.16),(.0,.0,-1.))
        return .0 if p is None else max(.0,p.z)

    def bedding(self):
        from mathutils.bvhtree import BVHTree
        n=178 if self.full else 123
        a=TAU*np.arange(n)[None,:]/n
        f=np.r_[.856,np.linspace(1.,.632,23 if self.full else 16,endpoint=False),
                np.linspace(.632,.011,27 if self.full else 22)][:,None]
        x=.623*f*self.radius(a)*cos(a)
        y=.522*f*self.radius(a)*sin(a)
        z,fleck,marl,fire,rake,bank=self.profile(x,y)
        z[0]=-.027
        patch=noise(x*9.53+.156*marl,y*13.66,self.key+88)
        powder=ramp(.536*marl+.571*patch+.471*fleck+.389*rake,-.463,.471)
        core=ramp(fire+.135*patch+.053*fleck,1.49,.611)
        shade=mix([.041,.033,.027],DUST,.618*powder)
        shade=mix(shade,BLACK,.801*core)
        tint=colour(shade,.897+.147*bank+.223*fleck+.176*patch+.228*rake)
        edge=ramp(f+.049*fleck-.061*patch+.067*rake,.544,.874)
        tint=mix(tint,colour(FLOOR,.932+.14*marl+.186*patch),.914*edge)
        p=np.stack((x,y,z),axis=-1)
        self.bed.grid(p,tint,.003,.926,around=True,caps=True,uv=p[...,:2]*1.83)
        self.surface=BVHTree.FromPolygons(p.reshape(-1,3).tolist(),self.bed.faces[0].tolist())
        # Two unequal clusters give a hard working margin. Leave the
        # approach to the pot open and the raked ash visible on the floor.
        blocks=[(-.526,.245,.108,.091,.043,-.48),
                (-.598,.063,.087,.11,.052,.19),
                (-.562,-.131,.119,.077,.034,.21),
                (-.492,-.238,.078,.064,.03,-.21),
                (.515,-.261,.105,.072,.037,-.89),
                (.579,-.087,.091,.116,.044,.18),
                (.543,.115,.108,.114,.063,.73),
                (.388,.268,.159,.097,.047,-.34)]
        rng=self.rng
        for x,y,w,d,h,ang in blocks:
            x,y=np.array([x,y])+rng.uniform(-.015,.015,2)
            h*=rng.uniform(.849,1.118)
            tint=np.array([.296,.245,.183])*rng.uniform(.616,1.189)
            flake(self.stone,[x,y,h*.417],(w,d),h,tint,rng,sides=11,angle=ang,stone=True)
        for i in range(42):
            x,y,*_=blocks[i%len(blocks)]
            a=rng.uniform(.0,TAU)
            x+=.119*cos(a)
            y+=.104*sin(a)
            if (x/.684)**2+(y/.587)**2>1. or abs(x)<.35:
                continue
            h=rng.uniform(.004,.021)
            z=max(.0,self.height(x,y))+.14*h
            flake(self.stone,[x,y,z],(h*1.45,h),h,.249*np.array([1.,.837,.677]),
                  rng,sides=7)

    def scatter(self):
        rng=self.rng
        count=363 if self.full else 227 if self.live else 201
        for i in range(count):
            x,y=rng.uniform(-.558,.558),rng.uniform(-.462,.462)
            if (x/.628)**2+(y/.521)**2>.981:
                continue
            if np.linalg.norm([x-POT[0],y-POT[1]])<.161:
                continue
            if rng.random()<.42:
                x=.62*x+.38*HOT[0]
                y=.62*y+.38*HOT[1]
                if np.linalg.norm([x-POT[0],y-POT[1]])<.168:
                    continue
            # Wider than they are deep, with a mix of torn powder and
            # pieces retaining black cores under their oxidised surfaces.
            ash=rng.random()<.576
            width=rng.uniform(.0062,.0238)*(1.18 if i%5==0 else .799)
            h=width*rng.uniform(.148,.318) if ash else width*rng.uniform(.419,.739)
            z=max(self.height(x,y),.0)+h*rng.uniform(-.172,.324)
            tint=DUST*rng.uniform(.374,1.288) if ash else BLACK*rng.uniform(.241,1.541)
            flake(self.ash,[x,y,z],(width,width*rng.uniform(.381,.894)),h,
                  tint,rng,sides=int(rng.integers(6,10)),uv_scale=1.471,clinker=not ash)


def margin(bed):
    """Stray remnants trampled beyond the ash, mostly in the rake tracks."""
    rng=np.random.default_rng(19337+bed.key)
    count=71 if bed.full else 33
    for i in range(count):
        a=rng.uniform(-2.31,-.77) if i%3 else rng.uniform(.0,TAU)
        f=rng.uniform(.741,1.013)
        x,y=f*bed.radius(a)*np.array([.623*cos(a),.522*sin(a)])
        if abs(x)>.669 or abs(y)>.592:
            continue
        z=bed.grade(x,y)
        w=rng.uniform(.004,.023)
        h=w*rng.uniform(.091,.233)
        tint=mix(BLACK,DUST,rng.uniform(.0,.836))
        tint=mix(tint,FLOOR,.413 if i%4 else .196)
        flake(bed.ash,[x,y,z],(w,w*rng.uniform(.249,.716)),h,tint,rng,
              angle=rng.uniform(-.37,.48),sides=6,uv_scale=1.672)


def coals(bed):
    rng=bed.rng
    debris=np.random.default_rng(51342+bed.key)
    count=77 if bed.full else 58 if bed.live else 31
    for i in range(count):
        a=TAU*i*.38196601125+rng.uniform(-.177,.151)
        d=np.sqrt((i+.53)/count)
        x,y=HOT+d*np.array([.122*cos(a),.143*sin(a)])
        w=rng.uniform(.011,.029)
        h=rng.uniform(.008,.023)*(1.-.29*d)
        if not bed.live:
            x-=.061
            y+=.064
            h*=.562
        z=bed.height(x,y)+h*.438
        core=bed.live and i%5 in (0,2)
        g=bed.cores if core else bed.ash
        tint=BLACK*rng.uniform(.517,1.871)
        shell=flake(g,[x,y,z],(w,w*rng.uniform(.47,.94)),h,tint,rng,
                    sides=int(rng.integers(6,10)),uv_scale=1.218,clinker=True)
        if i%3!=0:
            # Powder and unburned crust obscure a portion of the ember.
            scale=rng.uniform(.411,.811)
            tint=DUST*rng.uniform(.58,1.14) if i%3==1 else BLACK*.812
            apex=shell[-1].mean(axis=0)
            flake(bed.scales,apex-.112*h*Z,
                  (w*scale*.812,w*.406),h*.197,tint,rng,sides=8,clinker=True)
        if core:
            # Set dark fragments into the exposed shoulder of each core.
            # The broken intervals expose small licks of the hot interior.
            wrap=len(shell[-1])
            first=int(debris.integers(wrap))
            for j in range(2+i%2):
                k=(first+(j*wrap)//3)%wrap
                p=.53*shell[-2,k]+.26*shell[-2,(k+1)%wrap]+.21*shell[-1,k]
                tangent=shell[-2,(k+1)%wrap]-shell[-2,k]
                angle=np.arctan2(tangent[1],tangent[0])
                tint=BLACK*debris.uniform(.314,.813)
                flake(bed.scales,p,(w*.372,w*.234),h*.213,tint,debris,
                      angle=angle,sides=6,uv_scale=1.623,clinker=True)


def powder(bed):
    """A little torn crust over the hot centre and finer airborne ash at rest."""
    rng=np.random.default_rng(4747+bed.key)
    if bed.full:
        # Keep the very centre below the source, with an open vertical path.
        flake(bed.cores,[.162,-.155,.059],(.024,.021),.026,BLACK,rng,sides=11,
              angle=.38,slope=np.array([.002,-.003]))
    if bed.live:
        for i in range(41):
            a=rng.uniform(.0,TAU)
            t=rng.uniform(.047,1.)
            x,y=HOT+t*np.array([.111*cos(a),.137*sin(a)])
            h=rng.uniform(.006,.017)
            z=bed.height(x,y)+h*.771
            tint=BLACK*rng.uniform(.521,1.421)
            flake(bed.scales,[x,y,z],(1.21*h,.69*h),h,tint,rng,sides=8,clinker=True)
    for i in range(118 if bed.full else 77 if bed.live else 63):
        a=rng.uniform(.0,TAU)
        r=rng.uniform(.192,.576)
        x,y=np.array([cos(a),.818*sin(a)])*r
        if np.hypot(x-POT[0],y-POT[1])<.156:
            continue
        z=bed.grade(x,y)
        w=rng.uniform(.0036,.0117)
        col=DUST*rng.uniform(.541,1.427) if i%3 else BLACK*rng.uniform(.513,1.721)
        flake(bed.ash,[x,y,z],(w,w*.57),.382*w,col,rng,sides=6,uv_scale=2.171)


def make(origin,key,power):
    from holding_hob_wood import billets, brush
    bed=Bed(origin,key,power)
    bed.bedding()
    bed.scatter()
    coals(bed)
    if bed.live:
        billets(bed)
    brush(bed)
    powder(bed)
    margin(bed)
    bed.emit()
