"""A small store of unthreshed cereal at the upper end of West Row.

The circular stone platform is a local comparison. This place, use, pole
and dressing are a reversible trial on the track and green terrain.
"""
import numpy as np

from aperture_craft import TAU, colour, cos, noise, ramp, sin
from holding_build_parts import X, Y, Z
from holding_yard_forms import cut_pole, stem
from holding_rick_stone import chalk, scree
from holding_yard_surface import BARK, CORD, EARTH, STONE, STRAW, YardGroup, chart
from holding_rick_straw import CUT, CULM

CENTRE=(8.26,61.02)
RADIUS=.75
NAME="Upper yard | "
PAD=NAME+"Rough chalk platform"
BED=NAME+"Packing and bedding"
POST=NAME+"Central pole"
STORE=NAME+"Inward sheaves"
COVER=NAME+"Weather straw"
TIES=NAME+"Twisted straw and ties"
CUTS=NAME+"Broken heels"
CORN=np.array([.417,.277,.116])
BIND=np.array([.259,.147,.051])


def out(a):
    return cos(a)[...,None]*X+sin(a)[...,None]*Y


def side(a):
    return -sin(a)[...,None]*X+cos(a)[...,None]*Y


def level(ground):
    """The uppermost bed stays level over a slightly uneven piece of ground."""
    a=TAU*np.arange(93)/93
    r=RADIUS*np.linspace(.0,1.,9)[:,None]
    z=ground.height(CENTRE[0]+r*cos(a),CENTRE[1]+r*sin(a))
    return float(z.max()+.119)


def footing(rock,earth,height,rng):
    """Set irregular large blocks in a ring, packing the low side with smaller chalk."""
    a=TAU*np.arange(121)/121
    radius=np.array([.616,.711,.707,.675,.512,.224,.041])[:,None]
    radius=radius+.022*cos(7.*a)+.011*sin(23.*a)
    radius[-1]=.04
    z=np.array([-.281,-.126,-.067,-.026,-.004,.003,.006])[:,None]
    p=radius[...,None]*out(a)+(z+.0047*sin(13.*a))[...,None]*Z
    earth.grid(p,colour((.217,.154,.094),.967+.091*cos(17.*a)),.015,.868,
               around=True,caps=True)
    widths=rng.uniform(.74,1.39,15)
    limits=np.r_[.0,TAU*widths.cumsum()/widths.sum()]
    for i,(l,r) in enumerate(zip(limits,limits[1:])):
        a=.5*(l+r)
        centre=(RADIUS-.123)*out(a)
        c=centre+out(a)*rng.uniform(-.009,.006)
        floor=height(*c[:2])
        low=max(floor-.046,-.179)
        high=rng.uniform(-.011,.016)
        if floor<-.173:
            low=rng.uniform(-.125,-.103)
            # Stagger the joints. The larger buried pieces climb through
            # the bank and lap the ends of two adjoining stones above.
            turn=a-(.284+.136*cos(i*2.36))*(r-l)
            b=out(turn)
            off=rng.uniform(.016,.025)+.009*sin(i*4.671)
            base=b*(np.linalg.norm(c)+off)+Z*(low-.039+.009*sin(i*.93))
            extent=(.122+.019*sin(2.87*i),.143+.041*cos(4.6*i),.074+.016*cos(i))
            shade=np.array([.368,.309,.237])*(.932+.178*sin(i*1.39))
            chalk(rock,base,b,extent,height,i+54,shade,35)
            # Small fragments pack the deeper seams below the left joint.
            side_angle=turn-.194+.031*cos(i+1.78)
            chip=out(side_angle)*(.739+.013*cos(i*.77))
            chip+=Z*(height(*chip[:2])+.034+.012*cos(4.45*i))
            size=(.057,.062+.018*sin(i*.917),.042+.011*cos(i*1.91))
            chalk(rock,chip,out(side_angle),size,height,140+i,shade*1.07,19)
        width=.50*(r-l)*(RADIUS-.084)
        hue=np.array([.417,.366,.282])*rng.uniform(.653,1.034)
        centre=c+Z*(low+high)*.5
        chalk(rock,centre,out(a),(.121,width,.5*(high-low)),height,i,hue,47,bow=True)
        for j in range(2):
            p=out(l+.018*j)*rng.uniform(.696,.726)
            z=height(*p[:2])+.01 if j else -.077
            chalk(rock,p+Z*z,out(l),(.043,.057,.049),height,32+i*7+j,hue*(.732+.13*j),23)
    # A shallow pad of laid straw fills the hollows over the compacted
    # centre. The first layer beds into it without leaving a tunnel.
    a=TAU*np.arange(109)/109
    section_r=np.array([.504,.607,.674,.684,.667,.597,.511,.163,.059])[:,None]
    section_z=np.array([-.031,-.022,-.008,.014,.024,.046,.061,.105,.117])[:,None]
    r=section_r+.012*cos(7.*a)+.012*sin(23.*a-.61)
    z=section_z+.009*sin(11.*a+.051)+.006*sin(27.*a)
    p=r[:,:,None]*out(a)+z[:,:,None]*Z
    light=.617+.081*sin(18.*a)+.121*cos(36.*a)+section_z*.83
    earth.grid(p,colour(CORN,light),.011,.871,around=True,caps=True,material=STRAW)
    # A few broken pieces outside the perimeter of the stand.
    for i in range(28):
        a=rng.uniform(.0,TAU)
        p=out(a)*rng.uniform(.741,1.033)
        r=rng.uniform(.008,.031)
        p+=Z*(height(*p[:2])+.119*r)
        chalk(rock,p,out(a),(r*1.149,r,r*.684),height,i+29,(.378,.316,.238),15)
    scree(rock,height)


def cut_map(g,offset,turn):
    """Turn the plane of the cut relative to the sweep of each group of stems."""
    indices,uv,_,end,rows,_=g.cuts[-1]
    n=len(indices)*rows
    c,s=cos(turn),sin(turn)
    m=np.array([[c,-s],[s,c]])
    face=g.charts[-1]
    edge=face[-2-n:-2,:2] if end else face[:n,:2]
    for p in (uv[:,:2],face[-2+end,:2],edge):
        p[:]=p@m+offset


def sheath(g,rng,root,top,radial,direction,width,tint,key):
    """A thin split skin projecting beyond the stalks and folding across them."""
    tip=top+radial*rng.uniform(.017,.043)
    turn=rng.uniform(.034,.071)*direction
    tip-=Z*rng.uniform(.0,.024)
    turn*=.664+.391*sin(key*2.711)
    bend=(.024+.011*cos(key*1.79))*radial
    p=np.stack((root,.176*root+.824*tip+.013*turn,
                tip+.24*bend+.148*turn,
                tip+.732*bend+.503*turn,tip+bend+turn))
    r=width*np.array([.67,.94,1.,.71,.19])
    stem(g,p,r,tint,hint=np.cross(radial,direction),key=key,oval=.211)


def hollow(g,base,top,radius,tint,phase):
    """The cut wall turns into a very short hollow at the end of a culm."""
    u=top-base
    u/=np.linalg.norm(u)
    across=np.cross(Z,u)
    across/=np.linalg.norm(across)
    up=np.cross(u,across)
    theta=TAU*np.arange(9)/9.+phase
    r=radius*np.array([1.11,1.,.959,.614,.586,.391])[:,None]
    p=np.array([.0,.914,1.,1.,.953,.87])[:,None,None]
    w=cos(theta)[:,None]*across+.831*sin(theta)[:,None]*up
    slant=u*(.744*sin(theta+.72)+.24*sin(3.*theta+phase))[:,None]
    shape=base+(top-base)*p+r[...,None]*(w+p*slant)
    light=np.array([.781,1.019,1.108,1.142,.772,.639])[:,None]
    lum=light*(1.+.092*sin(theta*2.+phase))
    g.grid(shape,colour(tint,lum),.011,.816,around=True,caps=True)


def heel(g,centre,radial,tangent,width,i,tint):
    """Tight knots of severed straw and separate ends in the open spaces."""
    rng=np.random.default_rng(13072+i)
    for j in range(7):
        theta=j*2.39996+.799*i+rng.uniform(-.17,.24)
        d=np.sqrt((j+rng.uniform(.087,.821))/7.)
        offset=tangent*(width*d*cos(theta))-Z*(.099*d*sin(theta))
        width0=rng.uniform(.011,.028)
        reach=rng.uniform(.008,.036)+.008*sin(13.*theta+i)
        root=centre+.709*offset-.104*radial
        top=centre+offset+reach*radial
        turn=theta+.81
        a=cos(turn)*tangent+sin(turn)*Z
        b=-sin(turn)*tangent+cos(turn)*Z
        # Some stems break off short of the lip and expose the flanks of
        # others beside them. Pull the outer shoulder into separate teeth.
        angle=TAU*np.arange(13)/13.+theta
        crush=rng.uniform(.348,.647)
        pos=cos(angle)[:,None]*a+crush*sin(angle)[:,None]*b
        w=width0*rng.uniform(.742,1.193,len(angle))
        w*=1.+.226*cos(4.*angle+3.71*i)+.179*sin(5.*angle-1.07*j)
        length=.008*cos(3.*angle+i)+rng.uniform(-.007,.007,len(angle))
        length+=.007*sin(angle+turn)
        travel=np.array([.0,.544,.741,1.,1.])[:,None,None]
        spread=np.array([.821,1.046,1.064,.944,.458])[:,None,None]
        p=top+radial*np.dot(root-top,radial)*(1.-travel)+(w[:,None]*pos)*spread
        p[0]=root+(w[:,None]*pos)*spread[0]
        p[-2:]+=radial*length[:,None]*spread[-2:]
        p[1]+=a*rng.uniform(-.003,.003)
        p[-1]+=radial*rng.uniform(-.008,.012,(len(angle),1))
        shade=tint*rng.uniform(.732,1.109)
        lum=rng.uniform(.798,1.139,p.shape[:2])
        g.grid(p,colour(shade,lum),.014,.834,around=True,caps=True,
               end_rows=(0,1),cap_material=(None,CUT))
        cut_map(g,rng.uniform(-.117,.117,2),turn)
        for k in range(6):
            angle=rng.uniform(.0,TAU)
            shift=cos(angle)*a+sin(angle)*b*.671
            start=root+shift*((.518+.014*k)*width0)
            w=width0*rng.uniform(.221,1.381)
            head=top+shift*w+radial*rng.uniform(.014,.047)
            head+=Z*rng.uniform(-.007,.009)
            r=rng.uniform(.0011,.00273)
            hue=tint*rng.uniform(.706,1.328)
            if k==0:
                hollow(g,start,head,r,hue,turn)
            elif k==1:
                shear=rng.uniform(-1.,1.)
                fold=cos(shear)*a+sin(shear)*b
                sheath(g,rng,start,head,radial,fold,r*1.692,hue,i+j)
            else:
                path=[start,head]
                if k<4:
                    path.insert(1,.359*start+.641*head+.007*shift)
                stem(g,path,np.linspace(r*1.141,r*.778,len(path)),hue,hint=Z,
                     key=i*331+j*41+k,oval=rng.uniform(.448,.98))
        # A second, broader strip turns across the lower face of the tuft.
        sheath(g,rng,root,top,radial,-b,rng.uniform(.0017,.0048),tint*.917,i*71+j)


def sheaf(g,a,radius,z,width,i,rng):
    """Compress the waist. Keep the cut heels outwards and the heads towards the post."""
    radial,tangent=out(a),side(a)
    start=radius*radial+z*Z
    # At the centre the heads turn past the pole and overlap their neighbours.
    lean=rng.uniform(.157,.229)
    axis=-radial+lean*Z
    n=43
    u=TAU*np.arange(n)/n
    s=np.array([.0,.047,.163,.394,.463,.544,.716,.861,.951,1.])
    v=np.array([1.,1.032,.919,.682,.591,.632,.726,.68,.414,.172])
    r=v[:,None]*(1.+.082*cos(4.*u+i)+.047*sin(u*7.+2.*s[:,None]+i))
    r*=1.+.063*sin(11.*u-i*1.31)
    r*=1.+.043*sin(13.*u+1.27*i)*ramp(s[:,None],.39,.0)
    r*=1.+.052*sin(19.*u+.91*i)*ramp(s[:,None],.271,.0)
    r[0]*=.976+.037*sin(u*3.+.5*i)
    dy=r*width*cos(u)
    dz=-r*rng.uniform(.098,.121)*sin(u)+dy*.13*sin(4.7*i)
    step=s*radius
    line=start+axis*step[:,None]+.127*tangent*s[:,None]**1.38
    p=line[:,None]+dy[:,:,None]*tangent+dz[:,:,None]*Z
    # The clipped face is a broken section through many stalks. Its
    # relief follows tangles and torn-away patches at several scales.
    cuts=.017*cos(u+.32*i)+.011*sin(8.*u-.64*i)+.0083*cos(3.*u+i)
    cuts+=.0064*cos(19.*u+i*3.91)
    cuts+=.009*sin(13.*u-.74*i)+.0047*sin(5.*u+.43*i)
    p+=radial*(ramp(s[:,None],.244,.0)*cuts)[:,:,None]
    w=np.array([.064,.189,.331,.476,.604,.756,.862,.94])[:,None]
    q=start+w[:,:,None]*(p[0]-start)
    rag=noise(w*cos(u)*6.21,w*sin(u)*4.12,i+135)
    grit=noise(w*cos(u)*15.7,w*sin(u)*11.89,i+267)
    splinter=.026*rag+.017*grit+.0112*sin(u*6.+w*15.+i)*w
    q+=radial*(splinter*ramp(w,.014,.213)*ramp(w,1.016,.80))[:,:,None]
    gain=.817+.169*cos(6.*u+1.3*i)+.117*sin(19.*u+7.*s[:,None])
    tint=CORN*rng.uniform(.731,1.017)
    tint*=np.array([.837,.859,.991])**ramp(z,.452,.091)
    cross=.821+.088*cos(7.*u+w*29.+i)+.183*grit+.185*rag
    # Measure the outer stalks along the shaft only. Including the cut
    # cross-section would compress their metre chart around the perimeter.
    uv=np.zeros((len(p)+len(q),n,2))
    uv[len(q):]=chart(p,True).reshape(len(p),n,2)
    g.grid(np.vstack((q,p)),colour(tint,np.vstack((cross,gain))),.013,.843,
           around=True,caps=True,uv=uv,end_rows=(len(w),0),cap_material=(CUT,None))
    cut_map(g,np.array([.127*cos(i*2.63),.125*sin(i*1.411)]),i*1.276)
    # Individual stalks turn under a binding and project unevenly from the cut.
    for j in range(11):
        angle=j*2.39996+rng.uniform(-.129,.216)
        outward=tangent*width*cos(angle)-Z*.111*sin(angle)
        off=rng.uniform(.571,1.122)
        tip=start+off*outward+radial*rng.uniform(.034,.092)
        tip+=rng.uniform(-.026,.022)*tangent
        mid=start+.957*off*outward+.022*axis
        root=line[2]+outward*(off*.467)
        if j%3:
            path=np.stack((root,mid,tip))
        else:
            path=np.stack((line[4]+outward*.359,line[3]+outward*.745,
                           line[2]+outward*1.061,mid,tip))
        stem(g,path,rng.uniform(.00137,.00306),tint*rng.uniform(.601,1.25),
             key=i+j,hint=Z)
    heel(g,start,radial,tangent,width,i,tint)
    angle=np.linspace(-.042,TAU+.095,17)[:,None]
    band=line[4]+.612*(tangent*width*cos(angle)-.103*Z*sin(angle))
    # Offset the two overlapping ends by a finger width along the grain.
    band+=axis*(.0067*sin(3.*angle+i)+.021*(angle/TAU-.5))
    stem(g,band,.00512,BIND,key=74+i,hint=radial,material=CORD)

def store(g,rng):
    """Stagger the butt joins on each successive course."""
    i=0
    for k,count in enumerate((14,15,15,16,16,17)):
        base=.706+.022*k
        offset=.217*k+.041*cos(k*5.)
        for j in range(count):
            a=offset+(j+rng.uniform(-.121,.113))*TAU/count
            r=base+.021*sin(a*3.+k)+rng.uniform(-.021,.026)
            z=.077+.178*k+.012*cos(2.*a+1.07*k)+rng.uniform(-.012,.013)
            sheaf(g,a,r,z,3.19*r/count,i,rng)
            i+=1


def mantle(a,t):
    """A steep weather layer, overhanging the open cut ends by a hand width."""
    a,t=np.broadcast_arrays(a,t)
    r=.087+.877*(1.-t)**.954
    taper=ramp(t,1.,.53)
    cluster=.61*cos(17.*a+1.2*t)+.76*sin(24.*a+1.6*t)
    nest=noise(12.*cos(a)+1.34*t,16.*sin(a)+.47*t,2734)
    tuft=noise(43.*cos(a)+2.13*t,46.*sin(a)-1.78*t,98)
    dark=noise(3.7*cos(a)+t*3.7,5.8*sin(a)-t*.92,81)
    rise=(.0144*cluster+.0191*nest+.0127*tuft+.024*cos(4.*a+.793*t))*taper
    r+=rise+.0047*sin(9.*a)
    z=1.061+1.022*t+.043*dark*ramp(t,.52,.0)+.024*sin(4.*a+.471)*taper
    z+=.017*sin(31.*a+.25)*ramp(t,.28,.0)+.018*cos(87.*a)*ramp(t,.144,.0)
    centre=.027*t[...,None]*Y+.024*t[...,None]*X
    p=centre+r[...,None]*out(a)+z[...,None]*Z
    light=.902+.089*cluster+.112*tuft+.229*dark+.065*nest-.084*t
    return p,light


def dress(g,rng):
    a=TAU*np.arange(267)/267
    t=np.r_[.0,.013,np.linspace(.032,.934,41),.956,.971,.984,1.][:,None]
    p,light=mantle(a,t)
    # Turn the lip inward under the last layer, leaving daylight between
    # separate wisps. The short interior slope sits across the upper sheaves.
    inward=np.array([.46,.151,.087,.035,.009])[:,None,None]
    dip=np.array([.029,.033,.018,.027,.013])[:,None,None]
    section=p[:1]-inward*out(a)+dip*Z
    under=(.61+.27*inward[:,:,0])*light[:1]
    hue=np.vstack((under,light))
    g.grid(np.vstack((section,p)),colour((.368,.246,.111),hue),
           .016,.876,around=True,caps=True)
    # Fine sprays vary both in direction and length. Seat every tuft below
    # the weather layer so its attached end remains covered from overhead.
    count=887
    start=rng.uniform(.126,.993,count)
    low=np.maximum(.0,start-rng.uniform(.061,.277,count))
    low[:522]=.0
    start[:522]=rng.uniform(.129,.234,522)
    u=np.array([.0,.24,.49,.733,1.])
    a=rng.uniform(.0,TAU,count)[:,None]
    a=a+u*rng.normal(.0,.019,count)[:,None]
    t=start[:,None]+(low-start)[:,None]*u
    p,light=mantle(a,t)
    offset=np.array([-.039,-.003,.0071,.0088,.007])
    p+=(out(a)+Z)*offset[None,:,None]
    p+=Z*(low[:,None,None]==.0)*u[None,:,None]**3*rng.uniform(-.099,-.016,count)[:,None,None]
    for i,(f,lum) in enumerate(zip(p,light[:,2])):
        r=rng.uniform(.00113,.00365)
        stem(g,f,r*np.array([1.,1.,.94,.873,.664]),CORN*lum*rng.uniform(.591,1.162),
             hint=side(a[i,0]),key=25+i,oval=.742)
    # Gather the final wisps around the head of the pole.
    for i in range(85):
        a=i*TAU/85.
        root=mantle(a,.894)[0]-.008*out(a)
        middle=mantle(a,.969)[0]+.006*out(a)
        waist=mantle(a,.998)[0]
        tip=waist+out(a)*rng.uniform(-.009,.058)+Z*rng.uniform(.046,.148)
        stem(g,np.stack((root,middle,waist,tip)),rng.uniform(.00241,.00583),
             CORN*rng.uniform(.526,1.119),key=i,hint=side(a),oval=.766)


def cord(g,p,radius,hint,key):
    """Follow two strands through the twist with their own physical fibre charts."""
    d=np.gradient(p,axis=0)
    n=np.cross(d,hint)
    n/=np.linalg.norm(n,axis=1)[:,None]
    b=np.cross(n,d)
    b/=np.linalg.norm(b,axis=1)[:,None]
    length=np.r_[.0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
    angle=(length*TAU/.081+.72*key)[:,None]
    for j in range(2):
        shift=radius*.684*(1-2*j)*(cos(angle)*n+sin(angle)*b)
        stem(g,p+shift,radius,BIND*(.844+.202*j),key=key+j,hint=hint)


def fasten(g):
    """Lay three long retainers across the cover, tucking the lower ends."""
    for i,a in enumerate((-.146,1.183,2.094)):
        t=np.linspace(.0,.982,103)
        for sign in (0.,np.pi):
            turn=a+sign+.072*sin(4.2*t+i+.01)+.211*t*t
            p=mantle(turn,t)[0]+.0067*(out(turn)+Z)
            p=np.vstack((p[0]-.146*out(turn[0])-.029*Z,p))
            cord(g,p,.00537,side(a),i+31)
    a=np.linspace(-.166,TAU*2.+.437,114)
    t=.986+.011*sin(a*.5)+.0067*a/TAU
    t=np.minimum(.999,t)
    p=mantle(a,t)[0]+.00837*out(a)+(.0112*a/TAU)[:,None]*Z
    cord(g,p,.0061,Z,51)


def spill(g,height,rng):
    for i in range(107):
        a=rng.normal(-.39,.832) if i%4 else rng.uniform(.0,TAU)
        mid=out(a)*rng.uniform(.757,1.261)
        t=np.array([-.5,-.13,.27,.5])
        p=mid+t[:,None]*out(a+rng.normal(.0,.673))*rng.uniform(.047,.321)
        p[1]+=.008*side(a)
        p[2]-=.004*side(a)
        r=rng.uniform(.00117,.00269)
        p[:,2]=height(p[:,0],p[:,1])+r*np.array([.467,1.41,1.798,.413])
        stem(g,p,r,CORN*rng.uniform(.63,1.037),hint=Z,key=i)


def make(ground):
    """Keep a reversible addition outside the isolated three-house terrain."""
    if not hasattr(ground,"green"):
        return []
    z=level(ground)
    x,y=CENTRE

    def height(u,v):
        return ground.height(u+x,v+y)-z

    rng=np.random.default_rng(81411)
    rock=YardGroup(PAD,STONE)
    earth=YardGroup(BED,EARTH)
    pole=YardGroup(POST,BARK)
    sheaves=YardGroup(STORE,CULM)
    coat=YardGroup(COVER,STRAW)
    ties=YardGroup(TIES,CORD)
    loose=YardGroup(CUTS,CULM)
    footing(rock,earth,height,rng)
    cut_pole(pole,np.array([.0,.0,-.342]),np.array([.024,.027,2.285]),
             .044,128,sides=36)
    store(sheaves,rng)
    dress(coat,rng)
    fasten(ties)
    spill(loose,height,rng)
    for g in (rock,earth,pole,sheaves,coat,ties,loose):
        g.points=[np.concatenate(g.points)+np.array([x,y,z])]
        g.object()
    boxes=[]
    # Multiple narrow boxes keep a round walking line at the loaded edge.
    intervals=np.linspace(-1.02,1.02,13)
    for a,b in zip(intervals,intervals[1:]):
        w=np.sqrt(max(0.,1.02**2-min(abs(a),abs(b))**2))
        boxes.append([x+a,y-w,x+b,y+w])
    return boxes
