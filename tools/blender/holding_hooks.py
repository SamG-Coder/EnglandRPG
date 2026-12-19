"""A wool hood and a single girdle on the exposed H01 hall cruck.

The short rail bears against the inward slope of the actual blade. Positions
are local metres so the stitches and punched holes survive the native seam pass.
"""
import numpy as np

from aperture_craft import TAU, colour, cos, noise, ramp, section, sin
from holding_build_parts import X, Y, Z
from holding_craft_maps import FADED_WOOL, HIDE, LINEN, WOOL
from holding_yard_forms import stem
from holding_yard_surface import METAL, TIMBER, YardGroup

NAME="H01 wall | "
ORIGIN=np.array([-8.592,17.499,1.640])
HOOKS=(-.198,.193)
PEG=NAME+"Two pegs on a short rail"
HOOD=NAME+"Wool hood and shoulder cape"
MEND=NAME+"Oversewn hood repair"
BELT=NAME+"Worn leather girdle"
BUCKLE=NAME+"Single frame and strap plate"
RED=np.array([.183,.038,.026])
BROWN=np.array([.123,.048,.026])
THREAD=np.array([.314,.171,.083])


def close(g):
    obj=g.object()
    obj.location=ORIGIN
    return obj


def rail():
    """Two riven pins take the rail into the post above its low stone pad."""
    g=YardGroup(PEG,TIMBER)
    y,z=section(.046,.114,.0057,3,7,segments=4).T
    x=np.r_[-.349,-.348,-.345,np.linspace(-.341,.333,39),.336,.339,.34][:,None]
    end=ramp(x,-.349,-.343)*ramp(x,.34,.334)
    ys=y*(.911+.089*end)
    zs=z*(.961+.039*end)
    xn=x+.00081*cos(149.*zs+.61)+.00113*sin(158.*ys)
    zn=zs+.0013*cos(14.*x)+.00058*noise(x*14.,zs*22.,231)
    # Rear plane fit to the 1.58–1.70 m section of blade at station −8.60.
    yn=ys-.0222-.247*zn+.00083*noise(x*16.,zs*9.,7)
    wear=.965+.097*cos(zs*284.+.8*sin(x*16.))-.152*(1.-end)
    g.grid(np.stack((xn,yn,zn),axis=-1),colour((.214,.123,.062),wear),
           .026,.709,around=True,caps=True)
    for j,s in enumerate((-1.,1.)):
        t=np.r_[-.004,-.003,-.002,np.linspace(.0,.131,9)]
        head=s*.056*X+s*.017*Z+(-.046-.247*s*.017)*Y
        p=head+t[:,None]*(Y+.247*Z)
        stem(g,p,np.r_[.0081,.0094,.0098,np.linspace(.0097,.0085,9)],
             (.242,.153,.082),sides=24,hint=X,key=71+j)
    for j,x in enumerate(HOOKS):
        d=np.r_[np.linspace(-.002,.031,6),.037,.039,.04,.041,.046,.049,
                .057,np.linspace(.065,.144,12),.153,.159,.162,.168,.172,.176,.178]
        r=np.array([.0136]*6+[.0139,.0144,.0181,.0195,.0196,.0181,.0161]+
                   [ .01517]*12+[.0158,.0171,.0192,.0202,.0193,.0174,.0146])
        a=np.arange(36)*TAU/36
        centre=x*X-d[:,None]*Y+(.139*d-.0076)[:,None]*Z
        radial=cos(a)[:,None]*X+sin(a)[:,None]*Z
        shape=.994+.026*cos(6.*a+j+.61*d[:,None])+.011*sin(9.*a+d[:,None])
        p=centre[:,None]+(r[:,None]*shape)[:,:,None]*radial
        rub=ramp(d[:,None],.047,.132)*ramp(d[:,None],.172,.153)
        tint=1.-.191*rub+.092*cos(5.*a+j)+.049*sin(a*9.-.6*d[:,None])
        g.grid(p,colour((.269,.173,.093),tint),.033+rub*.041,.68-.199*rub,
               around=True,caps=True)
    return close(g)


def curve(t,values):
    """Interpolating cubic. Use a linear extension at either end."""
    values=np.array(values)
    x=np.clip(t,.0,1.)*(len(values)-1)
    i=np.minimum(x.astype(int),len(values)-2)
    u=x-i
    y=np.r_[2.*values[0]-values[1],values,2.*values[-1]-values[-2]]
    p,q,r,s=(y[i+j] for j in range(4))
    return q+.5*u*(r-p+u*(2.*p-5.*q+4.*r-s+u*(3.*(q-r)+s-p)))


def drape(t,a):
    """One continuous tube between face and hem, folded over the left peg."""
    # The nearer seam passes over the peg head then falls down the back.
    # The opposite edge, under the chin, drops much less before the neck.
    w=.5+.5*sin(a)
    k=np.clip(t-1.,.0,1.)
    crown_y=curve(t,[-.078,-.123,-.172,-.218,-.244,-.251,-.234,-.213,-.201])
    crown_z=curve(t,[.023,.028,.0379,.029,-.026,-.102,-.186,-.259,-.328])
    throat_y=curve(t,[-.078,-.084,-.089,-.094,-.096,-.098,-.099,-.100,-.101])
    throat_z=-.216-.112*np.minimum(t,1.)
    # Define the fall in the YZ plane first. Move a whole fold together
    # across the cape. This keeps even the inner faces apart at the neck.
    u=cos(a)
    y=crown_y*w+throat_y*(1.-w)
    z=crown_z*w+throat_z*(1.-w)-k*.328
    weight=ramp(-z,.007,.322)
    hem=ramp(-z,.217,.748)
    width=.059+.048*weight+.141*hem
    x=HOOKS[0]+width*u+weight*(-.021+.019*sin(9.4*z))
    x-=.012*hem*(y+.161)*7.
    q=1.13*u-.348*u**3
    fold=.82*cos(q*10.7+.58*sin(12.*z)+1.5*q*z)+.398*sin(q*16.+4.*z-.85)
    y+=.027*u*(1.-weight)+(.021*weight+.031*hem)*fold
    y+=weight*(.019*sin(8.33*z+1.8*u)+.0061*cos(16.*z+5.4*u))
    y+=.0037*weight*cos(21.*q+17.*z+.9*sin(18.*z-2.*q))
    y+=.007*ramp(-z,.012,.078)*ramp(-z,.35,.139)*cos(12.*q+13.*z)
    y+=.0027*ramp(-z,.0,.086)*sin(56.*z+q*6.+4.*cos(8.*z))
    z+=.012*weight*cos(u*4.4+6.*z)+.009*weight*sin(u*7.4-9.*z)
    z+=hem*(.063*u-.028*cos(3.3*u)+.146*(y+.148))
    z+=.0028*hem*noise(u*13.,y*21.,913)
    return np.stack((x,y,z),axis=-1)


def unit(a):
    return a/np.linalg.norm(a,axis=-1)[...,None]


def join(g,a,b):
    """Close the edge between two corresponding rings."""
    g.faces.append(np.stack((a,np.roll(a,-1),np.roll(b,-1),b),axis=-1))


def neckline(g,p,facing,shade,t):
    """Turn both open edges around the wool thickness, retaining real holes."""
    n=p.shape[1]
    thickness=.00174+.00059*ramp(abs(t-1.),.937,.994)
    outer=p+thickness[...,None]*facing
    inner=p-thickness[...,None]*facing
    # Dress the face and cape edges with near-coincident rounded returns.
    edge=unit(p[[0,-1]]-p[[1,-2]])
    roll=p[[0,-1]]+.00143*edge
    xyz=np.concatenate((outer,roll[-1:],inner[::-1],roll[:1]),axis=0)
    f=np.vstack((shade,shade[-1:]*.726,shade[::-1]*.77,shade[:1]*.736))
    # Allocate the physical weave around each circumference and along the
    # two cut sides. The two turned edges keep the corresponding warp.
    ds=np.linalg.norm(np.diff(xyz,axis=1),axis=2)
    u=np.column_stack((np.zeros(len(ds)),np.cumsum(ds,axis=1)))
    u-=u[:,n//4,None]
    dv=np.linalg.norm(np.diff(xyz,axis=0),axis=2).mean(axis=1)
    v=np.broadcast_to(np.r_[.0,dv.cumsum()][:,None],u.shape)
    g.grid(xyz,colour(RED,f),.014,.896,around=True,uv=np.stack((u,v),axis=-1))
    join(g,g.first-n+np.arange(n),np.arange(n))


def sample(t,a,lift=.0):
    """Follow the cloth at actual seam positions, including the folded hem."""
    t,a,lift=np.broadcast_arrays(t,a,lift)
    right=drape(t,a+.0001)-drape(t,a-.0001)
    down=drape(t+.0001,a)-drape(t-.0001,a)
    return drape(t,a)+unit(np.cross(right,down))*lift[...,None]


def hood():
    g=YardGroup(HOOD,FADED_WOOL)
    a=(np.arange(176)*TAU/176)[None,:]
    t=np.linspace(.0,2.,157)[:,None]
    p=drape(t,a)
    facing=unit(np.cross(np.roll(p,-1,axis=1)-np.roll(p,1,axis=1),np.gradient(p,axis=0)))
    fading=.061*noise(p[:,:,0]*17.,p[:,:,2]*16.,51)
    fading+=.041*noise(24.*cos(a),t*36.,763)
    edge=ramp(abs(t-1.),.912,.988)
    splash=ramp(t+.027*sin(3.*a),1.836,1.99)*(.25+.143*cos(3.*a))
    shade=(.962+fading+.087*cos(6.*a+3.*t)+.151*edge)*(1.-splash)
    neckline(g,p,facing,shade,t)
    return close(g)


def sew():
    """Raised seams, folded edges, a frayed area under the patch and short stitches."""
    g=YardGroup(MEND,WOOL)
    rng=np.random.default_rng(336)
    for j,(v,count) in enumerate(((.018,253),(1.977,397))):
        a=np.linspace(-.023,TAU+.009,count)
        t=v+.0027*sin(9.*a+j)
        p=sample(t,a,.00182)
        stem(g,p,.00189,RED*(1.138 if j else .827),key=j+6,sides=10)
    t=np.linspace(.018,1.979,171)
    a=TAU*.25+.023*sin(5.*t)+.017*sin(8.1*t)
    p=sample(t,a,.00157)
    stem(g,p,.00172,RED*.68,sides=10,hint=X,key=82)
    for j,side in enumerate((.0,np.pi)):
        # A triangular insert flares each shoulder towards the lower hem.
        t=np.linspace(.841,1.98,113)
        for sign in (-1.,1.):
            a=side+sign*(t-.841)*(.379+.028*sin(3.5*t+.53*j))
            stem(g,sample(t,a,.00143),.00153,RED*.807,sides=8,key=53+j,hint=X)
    # Short irregular stitches disappear through the face of the wool.
    v=np.linspace(.513,1.954,89)[:,None]+rng.normal(.0,.00067,(89,1))
    t=v+np.array([-.0051,-.0039,.0,.0047,.0058])
    a=TAU*.25+.023*sin(5.*t)+.017*sin(8.1*t)
    a+=np.array([.014,.008,.0,-.009,-.015])
    points=sample(t,a,np.array([.00068,.00284,.00331,.00284,.00069]))
    for j,p in enumerate(points):
        stem(g,p,.000491,THREAD*rng.uniform(.479,.697),key=j,material=LINEN)
    # The cut piece follows the fold, including its hidden face and turned edges.
    a,t=section(.346,.327,.043,7,8,segments=4).T
    t+=.014*sin(a*19.)+.036*a
    a+=.181*t+.009*cos(16.*t)
    mid_t,mid_a=1.628,1.203
    r=np.r_[np.linspace(.069,.955,12),.987,1.,1.,.973,np.linspace(.943,.067,17)]
    lift=.00143+.00246*ramp(np.arange(len(r)),12.,15.)
    path=sample(mid_t+r[:,None]*t,mid_a+r[:,None]*a,lift[:,None])
    shade=.923+.096*cos(12.*r[:,None]+23.*t)+.114*sin(9.*a)+.11*r[:,None]
    # The construction rings are not the weave. Carry the offcut's two
    # straight yarn directions across the fold and the turned-under edges.
    r_uv=r.copy()
    r_uv[14]=1.008
    uv=np.stack((a*.283,t*.362),axis=-1)*r_uv[:,None,None]
    g.grid(path,colour((.109,.056,.033),shade),.016,.802,around=True,caps=True,uv=uv)
    g.charts[-1][-2:,:2]=uv[[0,-1]].mean(axis=1)
    # Catch the offcut and underlying fabric on both sides of each edge.
    for i in range(2):
        u=(a+(np.roll(a,-1)-a)*i*.5)[:,None]
        v=(t+(np.roll(t,-1)-t)*i*.5)[:,None]
        turn=rng.uniform(-.0072,.0147,(len(u),1))
        r=np.array([.941,.943,.956,.982,1.012,1.041,1.061])
        across=turn*np.linspace(-1.,1.,7)
        pts=sample(mid_t+v*r+across,mid_a+u*r+.5*across,
                   np.array([.00087,.00331,.00421,.00445,.00386,.00294,.00097]))
        for j,p in enumerate(pts):
            stem(g,p,.000587,THREAD*rng.uniform(.783,1.14),key=12+j+4*i,material=LINEN)
    return close(g)


def punch(g,xyz,u,rows):
    """Carry each punched opening through both broad faces and its full cut edge."""
    # Select matching square cells on both sides of the strap.
    n=len(u)
    edge=np.flatnonzero(u*np.roll(u,-1)<0.)
    if len(edge)!=2:
        raise ValueError("Expected one central cell on each broad face")
    keep=np.ones(len(g.faces[0]),dtype=bool)
    stock=xyz.reshape(-1,3)
    for j,row in enumerate(rows):
        ids=row*n+edge
        keep[ids]=False
        front,back=g.faces[0][ids]
        p=stock[front]
        index=np.linalg.norm(stock[back][None]-p[:,None],axis=2).argmin(1)
        back=back[index]
        centre=p.mean(axis=0)
        across=unit(p[1]-p[0])
        down=unit(p[3]-p[0])
        thickness=stock[back].mean(axis=0)-centre
        a=np.arange(24)*TAU/24-TAU*.375
        edge_radius=.00179 if j==2 else .00158
        r=edge_radius*np.array([1.227,1.04,.996,1.,1.026,1.173])[:,None]
        wear=1.42 if j==2 else 1.074
        line=centre+np.array([.0,.079,.188,.799,.928,1.])[:,None]*thickness
        ring=cos(a)[:,None]*across+wear*sin(a)[:,None]*down
        hole=line[:,None]+r[:,:,None]*ring
        start=g.first
        g.grid(hole,BROWN*.668,.041,.648,around=True)
        # Four quarter arcs face the four corners of the old cell.
        triangles=[]
        for corners,b,sign in ((front,start,1),(back,g.first-24,-1)):
            for i in range(4):
                l=corners[i]
                m=corners[(i+1)%4]
                circle=b+(i*6+np.arange(7))%24
                for k in range(6):
                    triangles.append([l if k<3 else m,circle[k+1],circle[k]][::sign])
                triangles.append([l,m,circle[3]][::sign])
        g.faces.append(np.array(triangles))
    g.faces[0]=g.faces[0][keep]


def belt():
    """The worn hole is longer under load. A single plate closes the heavier end."""
    g=YardGroup(BELT,HIDE)
    left=np.linspace(.514,.008,58)
    right=np.r_[np.linspace(.008,.353,48),np.arange(34)*.007+.362,.598,.601,.605,.607]
    angle=np.linspace(-np.pi*.5,np.pi*.5,21)
    # Broad leather turns across the head of the peg. Each end settles
    # into its own twist and the lighter tail curls near the tips.
    l=left/.514
    r=right/.607
    cx=HOOKS[1]
    lhs=np.stack((cx-.0166-.0287*l-.004*sin(3.*np.pi*l),
                  -.118-.0141*l-.0021*sin(8.*l),.0084-left),axis=-1)
    crown=np.stack((cx+.0166*sin(angle),-.118+.0*angle,.0084+.0166*cos(angle)),axis=-1)
    rhs=np.stack((cx+.0166+.018*r+.0104*sin(9.*r),
                  -.118+.018*r+.006*sin(7.*r)-.023*ramp(r,.881,1.),.0084-right),axis=-1)
    centre=np.concatenate((lhs,crown,rhs))
    roll=np.r_[ramp(l,.0,.906),.0*angle,.857*ramp(r,.0,.847)]
    d=unit(np.gradient(centre,axis=0))
    vec=.25*TAU*roll[:,None]
    z=unit(np.cross(d,cos(vec)*Y+sin(vec)*X))
    x=np.cross(z,d)
    u,v=section(.0243,.00346,.00053,3,2,segments=3).T
    s=np.linspace(.0,1.,len(centre))[:,None]
    taper=1.-.767*ramp(s,.959,1.)**1.57
    xyz=centre[:,None]+(taper*u)[:,:,None]*x[:,None]+v[None,:,None]*z[:,None]
    edge=ramp(abs(u),.0101,.0121)
    shade=(.916+.166*sin(u*751.+2.7*s)+.056*sin(18.*s))*(1.+.201*edge)
    g.grid(xyz,colour(BROWN,shade),.035+.043*edge,.621-.146*edge,around=True,caps=True)
    offset=len(lhs)+len(crown)+48
    punch(g,xyz,u,offset+np.arange(6)*4+3)
    close(g)
    return buckle(lhs[0])


def buckle(base):
    """The folded plate, integral loops, hinge, D frame, tongue and rivet heads."""
    g=YardGroup(BUCKLE,METAL)
    tin=np.array([.197,.169,.122])
    inside=np.array([.092,.075,.056])
    axle=base-.0047*Z
    # One thin plate wrapped over the axle, cut short each side of the tongue.
    for sign in (-1.,1.):
        x=sign*.0075
        a=np.linspace(.0,np.pi,21)
        p=axle+.00229*(-cos(a)[:,None]*Y-sin(a)[:,None]*Z)
        p=np.vstack((base+.027*Z-.00216*Y,base+.019*Z-.00216*Y,base-.00216*Y,p,
                     base+.00189*Y,base+.016*Z+.00196*Y,base+.021*Z+.00209*Y))
        d=unit(np.gradient(p,axis=0))
        u,v=section(.0101,.00123,.00029,3,1,segments=3).T
        across=unit(np.cross(d,X))
        shape=p[:,None]+(u+x)[:,None]*X+v[None,:,None]*across[:,None]
        g.grid(shape,tin*.769,.213,.47,around=True,caps=True)
    # Join the two plate leaves over the leather, with only the hinge slot open.
    for side in (-1.,1.):
        a,b=section(.0061,.00111,.00022,2,1,segments=3).T
        p=base+.0021*side*Y+np.array([.00062,.001,.016,.0187])[:,None]*Z
        shape=p[:,None]+a[:,None]*X+b[:,None]*Y
        g.grid(shape,tin*.772,.215,.473,around=True,caps=True)
    stem(g,[axle-.0158*X,axle+.0156*X],.00194,inside,key=7,sides=21,
         hint=Y,gloss=.221,rough=.532)
    arc=np.linspace(.0,np.pi,33)
    frame=axle+.0152*cos(arc)[:,None]*X-(.011+.014*sin(arc)[:,None])*Z
    frame=np.vstack((axle+.0146*X,axle+.0154*X-.003*Z,frame,
                     axle-.0154*X-.003*Z,axle-.0146*X))
    r=.0018+.00094*ramp((axle-frame)[:,2],.008,.024)
    stem(g,frame,r,tin*.911,key=8,sides=25,gloss=.264,rough=.438,hint=Y,oval=.868)
    a=np.linspace(.0,1.8*np.pi,20)
    p=axle+.00201*(-sin(a)[:,None]*Y+cos(a)[:,None]*Z)
    p=np.vstack((p,axle-.0017*Y-.0073*Z,axle-.0023*Y-.0228*Z,axle-.0037*Y-.0265*Z))
    stem(g,p,.00108,inside*1.336,key=33,sides=16,hint=X,gloss=.213,rough=.479)
    for sign in (-1.,1.):
        centre=base+sign*.00719*X+.0135*Z
        p=centre+np.array([-.0044,-.0041,-.0037,-.0028,-.0024,.0021,.0029,.0033])[:,None]*Y
        stem(g,p,[.00069,.00139,.00181,.00191,.00144,.00131,.00135,.00088],
             tin*1.18,key=73,sides=18,hint=X,gloss=.273,rough=.412)
    return close(g)


def make():
    rail()
    hood()
    sew()
    belt()
    # Cover the full hanging projection as well as the two peg heads.
    x,y,_=ORIGIN
    return [[x-.468,y-.284,x+.35,y+.093]]
