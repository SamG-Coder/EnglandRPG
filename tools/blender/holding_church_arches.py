"""Round and two-centred vaulting cuts, ring mouldings and camera-height detail."""
from math import pi
import numpy as np

from aperture_craft import TAU, colour, noise, ring, ramp
from holding_church_parts import (Z,DRESS,LIME,CARVE,RUST,DARK,OAK,
                                  column,cord,courses,stick,rod,oak,octants)
from holding_church_wall import Eye


def vault_point(w,e,sign,t,extra,depth):
    """Follow a voussoir from the springing to the vertical seam at the crown."""
    radii=e.centre+e.r+extra
    angle=t*np.arccos(np.clip(e.centre/radii,-1.,1.))
    s=e.s+sign*(radii*np.cos(angle)-e.centre)
    z=e.spring+radii*np.sin(angle)
    return w.p(s,depth,z)


def band(w,e,inner,outer,front,back,dye=DRESS,*,chamfer=.024,roll=False):
    """Cut radial beds in both orders, returning to the inside of the opening."""
    g=w.house.group("Radial dressings")
    length=(e.r+e.centre+outer)*e.angle
    count=max(3,round(length/.246))
    rng=w.house.rng
    chamfer=min(chamfer,(outer-inner)*.345,(back-front)*.331)
    a,b,c,d=inner,outer,front,back
    profile=np.array([[a,c+chamfer],[a+chamfer,c],[a+1.3*chamfer,c],
                      [b-chamfer,c],[b,c+chamfer],[b,d-chamfer],[b-chamfer,d],
                      [a+chamfer,d],[a,d-chamfer],[a,c+1.28*chamfer]])
    for sign in (-1,1):
        direction=(sign<0)!=w.reverse
        section=profile[::-1] if direction else profile
        for k in range(count):
            t=(k+np.array([.009,.047,.498,.956,.991])[:,None])/count
            # Slight recess at the bed. The core closes the joints behind.
            bevel=np.array([.0031,0.,-.0012,0.,.0029])[:,None]
            radius=section[None,:,0]
            depth=section[None,:,1]
            offset=(.5*(c+d)-depth)/(.5*(d-c))
            face=vault_point(w,e,sign,t,radius,depth+bevel*offset)
            shade=rng.uniform(.828,1.122)*(.994+.077*noise(face[...,0]*9.,
                                                        face[...,2]*11.,k))
            g.grid(face,colour(dye,shade),.021,.704,around=True,caps=True)
        # A continuous lime joint follows the arrises behind each ring.
        # Keep the chamfer visible, with a shallow recess on both faces.
        inset=np.minimum(.0055,.08*np.array([b-a,d-c]))
        centre=np.array([a+b,c+d])*.5
        bed=section+(centre-section)*(2.*inset/[b-a,d-c])
        stations=np.linspace(0.,1.,3*count+1)[:,None]
        points=vault_point(w,e,sign,stations,bed[None,:,0],bed[None,:,1])
        joints=w.house.group("Arch bedding","lime_mortar")
        joints.grid(points,LIME,.012,.835,around=True,caps=True)
        if roll:
            t=np.linspace(0.,1.,8*count+1)
            up=w.p(e.s,1.,0.)-w.p(e.s,0.,0.)
            for at,r in ((.50,.185),(.18,.042),(.84,.055)):
                path=vault_point(w,e,sign,t,inner+(outer-inner)*at,front)
                cord(g,path,(outer-inner)*r,CARVE,sides=14,up=up)


def chevron(w,e,lower,upper,front,teeth,thick=.022):
    g=w.house.group("Chevron fillets")
    up=w.p(e.s,1.,0.)-w.p(e.s,0.,0.)
    for sign in (-1,1):
        t=np.linspace(0.,1.,8*teeth+1)
        f=abs(2.*((t*teeth)%1.)-1.)
        path=vault_point(w,e,sign,t,lower+(upper-lower)*f,front)
        cord(g,path,thick,CARVE,up=up,sides=10)


def jamb(w,e,inner,outer,front,back,tint=DRESS):
    g=w.house.group("Jamb blocks")
    foot=max(-.093,e.sill-.032)
    amount=max(2,round((e.spring-foot)/.277))
    h=(e.spring-foot)/amount
    z=foot+(np.arange(amount)+.5)*h
    for sign in (-1,1):
        s=e.s+sign*(e.r+.5*(outer+inner))
        mid=.5*(front+back)
        d=w.p(s,mid,z)
        u=w.p(s+.5*(outer-inner),mid,z)-d
        if w.reverse:
            u=-u
        v=w.p(s,back,z)-d
        courses(g,d,u,v,Z*h*.497,tint,w.house.rng,.317)


def sill(w,e):
    """A projecting drip and a broad inner sill follow the splayed wall."""
    depth=np.array([-.142,-.119,-.097,.041,.207,.431,
                    w.thick-.071,w.thick+.039,w.thick+.061])[:,None]
    sizes=np.array([.852,.967,1.,1.,.997,1.,.992,.97,.871])[:,None]
    profile=octants(.197)
    if not w.reverse:
        profile=profile[::-1]
    s=e.s+profile[None,:,0]*(e.r+.201)*sizes
    z=e.sill-.044+.077*profile[None,:,1]*sizes-.024*ramp(depth,.187,-.11)
    pts=w.p(s,depth,z)
    tint=colour(DRESS,.981+.065*noise(s*8.,depth*9.,w.salt))
    w.house.group("Jamb blocks").grid(pts,tint,.021,.781,around=True,caps=True)


def traceries(w,e):
    """Two subsidiary pointed lights and a small upper foil.

    Reserved for the optional later chancel and north-east chapel.
    """
    width=.5*(e.r-.116)
    off=.5*(e.r+.021)
    spring=e.spring-.074
    small=max(width,.487*e.rise)
    near=.071
    far=.299
    g=w.house.group("Window mullions")
    rod(g,w.p(e.s,.185,e.sill),w.p(e.s,.185,spring+.013),
        .141,.181,DRESS,w.axis,.714)
    for side in (-1.,1.):
        light=Eye(e.s+off*side,width,spring,small,e.sill)
        band(w,light,-.012,.088,near,far,DRESS,chamfer=.022,roll=True)
        for s in (-1.,1.):
            t=np.linspace(.23,.723,23)
            path=vault_point(w,light,s,t,-.041*np.sin((t-.23)*pi/.493),near+.059)
            cord(g,path,.027,CARVE,12,w.inside)
    centre=e.spring+.69*e.rise
    radius=.146*e.rise
    t=np.linspace(.0,pi*2.-.009,72)
    for d,r in ((.127,.051),(.171,.072),(.221,.049)):
        rad=radius*(1.+.149*np.cos(4.*t))
        path=w.p(e.s+rad*np.cos(t),d,centre+rad*np.sin(t))
        cord(g,path,min(r,e.r*.091),DRESS,12,w.inside)


def window(w,e,grille=True):
    thick=w.thick
    for inside in (False,True):
        a,b=(thick-.163,thick+.042) if inside else (-.064,.153)
        band(w,e,-.012,.187,a,b,chamfer=.046)
        jamb(w,e,-.012,.187,a,b)
    sill(w,e)
    if not grille:
        return
    if e.r>=.418:
        traceries(w,e)
    iron=w.house.group("Window ferramenta","iron")
    bottom=e.sill+.029
    high=e.spring+e.rise
    count=max(1,round((high-bottom)/.51))
    bars=np.linspace(bottom+.255,high-.255,count)
    for z in bars:
        x=e.cover(z) if z>e.spring else None
        left,right=e.span if x is None else x
        stick(iron,w.p(left-.033,.187,z),w.p(right+.033,.187,z),
              .0135,RUST,sides=10,gloss=.172,rough=.481)
    if e.r>.212:
        for u in np.linspace(*e.span,2+max(1,round((2*e.r)/.32)))[1:-1]:
            stick(iron,w.p(u,.207,bottom),w.p(u,.207,e.at(u)+.028),
                  .0093,RUST,sides=12,gloss=.181,rough=.527)
            for z in bars:
                if z>e.at(u):
                    continue
                p=w.p(u,.182,z)
                rod(iron,p-.032*Z,p+.032*Z,.037,.011,RUST*1.23,w.axis,gloss=.17)
                stick(iron,p-.019*w.inside,p+.042*w.inside,.0087,
                      RUST*1.66,sides=14,gloss=.243,end=.0074)


def leaf_capital(church,p,scale,phase,petals):
    """A separately cut leaf spray with its edge turning out below the abacus."""
    g=church.group("Foliage carving")
    for index in range(petals):
        a=TAU*index/petals+phase
        v=np.array([np.cos(a),np.sin(a),0.])
        u=np.cross(Z,v)
        t=np.linspace(0.,1.,12)[:,None]
        angle=np.arange(10)[None,:]*(TAU/10)
        fold=np.maximum(0.,t-.72)/.28
        radius=.88+.466*t+.204*fold
        dx=.356*np.sin(t*pi*.822+.09)*np.sin(angle)
        dy=radius+.074*np.cos(angle)+.078*np.sin(angle)**2
        dz=-.39+1.06*t-.166*fold*fold
        # Columns around the local positive tangent turn from the visible
        # face towards the left edge of each carved leaf.
        sheet=p+scale*(dx[...,None]*u+dy[...,None]*v+dz[...,None]*Z)
        g.grid(sheet,colour(CARVE,.983+.066*np.cos(angle)),.021,.727,around=True,caps=True)
        path=p+scale*((radius+.088)*v+dz*Z)
        cord(g,path,scale*.042,CARVE,sides=8,up=u)


def shaft(church,p,r,spring,*,simple=False,carved=False):
    """A dressed pier with turned base and octagonal abacus."""
    g=church.group("Shafts and capitals")
    radius=r*.892 if simple else r
    p=np.asarray(p,dtype=float)
    wide=r*1.285
    plinth=[(-.051,wide-.014),(.047,wide),(.136,wide),(.187,wide-.054)]
    if r<.2:
        plinth=[(-.024,wide-.007),(.031,wide),(.087,wide),(.116,wide-.021)]
    column(g,p,plinth,DRESS,32,4)
    toe=plinth[-1][0]
    lower=[(toe-.02,1.143),(toe,1.213),(toe+r*.122,1.239),
           (toe+r*.198,1.211),(toe+r*.243,1.188),(toe+r*.256,1.114),
           (toe+r*.299,1.115),(toe+r*.332,1.048),(toe+r*.421,1.015),
           (toe+r*.453,1.095),(toe+r*.512,1.106),(toe+r*.592,.981)]
    column(g,p,[(z,q*radius) for z,q in lower],DRESS)
    neck=spring-1.054*r
    foot=lower[-1][0]-.019
    count=max(2,round((neck-foot)/.353))
    for i in range(count):
        z=foot+i*(neck-foot)/count
        top=foot+(i+1)*(neck-foot)/count
        dye=colour(DRESS,church.rng.uniform(.852,1.077))
        column(g,p,[(z,radius-.005),(z+.012,radius),(top-.012,radius),
                    (top,radius-.004)],dye,36 if r<.22 else 56)
    upper=[(neck-.021,.96),(neck,1.059),(neck+.078*r,1.074),
           (neck+.129*r,1.039),(neck+.158*r,.985),(neck+.207*r,.975),
           (neck+.419*r,1.022),(neck+.527*r,1.104),(neck+.649*r,1.216),
           (neck+.736*r,1.295),(neck+.774*r,1.30)]
    column(g,p,[(z,q*radius) for z,q in upper],CARVE)
    block=[(-.348,1.183),(-.288,1.286),(-.266,1.356),(-.217,1.384),
           (-.131,1.394),(-.107,1.307),(-.077,1.438),(-.018,1.444),(0.,1.381)]
    column(g,p,[(spring+z*r,q*radius) for z,q in block],DRESS,48,8)
    if carved:
        leaf_capital(church,p+(neck+.254*r)*Z,r,.175,8)


def portal(w,e):
    """Three recessed orders. Chevron and isolated flowers are interpretations."""
    g=w.house.group("Outer hood")
    for i,(lo,hi,near,far) in enumerate([
            (-.012,.192,.527,.951),(.176,.437,.252,.844),(.414,.739,-.026,.778)]):
        band(w,e,lo,hi,near,far,chamfer=.034,roll=i==1)
        jamb(w,e,lo,hi,near+.033,far)
        for side in (-1,1):
            p=w.p(e.s+side*(e.r+lo+.074),near+.008,0.)
            shaft(w.house,p,.093 if i==0 else .128,e.spring,carved=i>0)
    chevron(w,e,.469,.679,-.028,12,.031)
    chevron(w,e,.505,.712,-.025,12,.014)
    band(w,e,.719,.852,-.078,.139,CARVE,chamfer=.033,roll=True)
    inside=w.p(e.s,1.,0.)-w.p(e.s,0.,0.)
    for sign in (-1,1):
        for t in np.linspace(.057,.941,8):
            p=vault_point(w,e,sign,t,.793,-.119)
            for angle in np.arange(6)*pi/3.:
                axis=w.axis*np.cos(angle)+Z*np.sin(angle)
                stick(g,p+axis*.009,p+axis*.057,.014,CARVE,sides=10,end=.009)
            stick(g,p-inside*.015,p+inside*.034,.021,DRESS,sides=12)


def leaf(church,axis,along,width,height):
    """A hung, boarded leaf carried inside the doorway."""
    g=church.group("Door stock","timber")
    iron=church.group("Hinges and staples","iron")
    n=np.cross(Z,along)
    count=round(width/.133)
    spacing=width/count
    for j in range(count):
        p=axis+(j+.5)*spacing*along
        oak(church,g,p,p+height*Z,spacing-.0018,.059,along,OAK,23)
    stick(g,axis-Z*.078,axis+(height+.10)*Z,.049,DARK,sides=16)
    for h in (.176,.525,.851):
        p=axis+height*h*Z
        oak(church,g,p+.067*n,p+.067*n+along*(width-.025),.073,.127,n,DARK,13)
        rod(iron,p-.037*n,p-.037*n+along*width*.821,.016,.055,RUST,n,.33,.211,.384)
        stick(iron,p-Z*.076,p+Z*.076,.061,RUST,sides=20,gloss=.184)
        for f in np.linspace(.061,.791,6):
            nail=p+along*(width*f)
            stick(iron,nail-n*.058,nail-n*.013,.0128,RUST,sides=12,gloss=.25)
    centre=axis+(width-.149)*along-n*.088+height*.442*Z
    ring(iron,centre,n,.071,.024,.052,RUST,36)
    stick(iron,centre+.061*Z-n*.021,centre+.061*Z+n*.127,.0134,RUST,sides=16)
    for a,b in zip(np.linspace(0.,width,8),np.linspace(0.,width,8)[1:]):
        church.bounds(axis+along*a,axis+along*b,.091)
