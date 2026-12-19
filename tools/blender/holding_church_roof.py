"""Slate and boarded roofs, bell frame and trusses in local U,V,Z."""
from math import ceil, pi

import numpy as np

from aperture_craft import mix, noise
from holding_build_parts import rod, stick, skin
from holding_church_parts import (X, Y, Z, DARK, DRESS, OAK, SLATE, EAVE, RUST,
                                  courses, cord, column, oak, unit, colour)
from holding_church_envelope import (SOUTH, WEST, EAST, SOUTH_AISLE, NORTH_AISLE,
                                    START_NORTH, NAVE, TOWER_W, TOWER_E, TOWER_HALF,
                                    TOWER_HEIGHT, LATE_END, CHORD, APSE_R, RIDGE, FALL,
                                    nave, east)


def grid(a,b,size):
    return np.linspace(a,b,ceil((b-a)/size)+1)


def deck(f,xy,level,reverse=False):
    """The weathering course under the slates gives a continuous shadow."""
    g=f.group("Slate beds","slate")
    p=xy[None]+(level[None]+np.array([.293,.276,-.043,-.075])[:,None,None])[...,None]*Z
    dye=colour(EAVE,.934+.092*noise(p[...,0]*3.,p[...,1],19))
    skin(g,p,dye,.017,.77,np.ones(np.subtract(p.shape[1:3],1),bool),reverse)


def batch(f,cuts):
    """Lay each course in a distinct bond with small variations of gauge."""
    g=f.group("Stone slates","slate")
    rng=f.rng
    p,a,b,c=np.stack(cuts).transpose((1,0,2))
    cloud=noise(p[:,0]*.57,p[:,1]*.48,32)
    tone=.913+cloud*.118+rng.uniform(-.142,.151,len(p))
    mixin=mix(SLATE,[.101,.112,.128],rng.uniform(.083,.607,len(p)))
    dye=mix(mixin,[.256,.196,.133],.15+.11*cloud)
    courses(g,p,a,b,c,colour(dye,tone),rng,thin=True)


def divisions(rng,a,b,w):
    n=max(1,round((b-a)/w))
    weights=rng.uniform(.781,1.197,n)
    if n>2:
        weights[0]*=rng.uniform(.41,1.31)
    x=a+np.r_[0.,np.cumsum(weights)*(b-a)/sum(weights)]
    return zip((x[1:]+x[:-1])*.5,np.diff(x))


def slope(f,origin,axis,side,a,b,r0,r1,fall,*,boards=True):
    """A plain roof plane. The sign selects one side of a common ridge."""
    origin=np.asarray(origin)
    out=side*np.cross(Z,axis)
    normal=unit(Z+out*fall)
    down=out-Z*fall
    u=grid(a,b,.42)[:,None,None]
    r=grid(r0,r1,.39)[None,:,None]
    xy=origin+u*axis+r*out
    deck(f,xy,-fall*r[...,0],side<0)
    rng=f.rng
    pitch=.232/np.linalg.norm(down)
    cuts=[]
    beds=grid(r0,r1,pitch)
    stock=f.group("Riven roof boards","timber")
    for i,(r,s) in enumerate(zip(beds,beds[1:])):
        dr=s-r
        for x,w in divisions(rng,a,b,.307):
            h=rng.uniform(.334,.361)
            p=origin+(r+.456*dr)*down+x*axis+Z*h
            aa=axis*side*w*.495
            bb=down*dr*.669+normal*rng.uniform(.012,.021)
            cc=normal*rng.uniform(.012,.021)
            cuts.append((p,aa,bb,cc))
        if boards:
            # Longitudinal planks are carried by successive rafters.
            p=origin+.5*(s+r)*down-.079*Z
            for x,w in divisions(rng,a,b,3.071):
                rod(stock,p+(x-w*.496)*axis,p+(x+w*.496)*axis,
                    dr*np.linalg.norm(down)*.998,.047,DARK*rng.uniform(.864,1.304),
                    unit(down),bevel=.255)
    batch(f,cuts)


def ridge(f,p,q):
    """Short, separately bedded ridge sections and their stone roll."""
    a=q-p
    length=np.linalg.norm(a)
    g=f.group("Copings")
    for x,w in divisions(f.rng,0.,length,.548):
        lo=p+(x-w*.493)*a/length
        hi=p+(x+w*.493)*a/length
        tint=SLATE*f.rng.uniform(1.316,1.774)
        rod(g,lo,hi,.214,.134,tint,Z,bevel=.643)
        stick(g,lo+.106*Z,hi+.106*Z,.062,tint*1.173,sides=18)


def apse(f):
    origin=CHORD*X+east(0)*Z
    rmax=APSE_R+.218
    rs=grid(.031,rmax,.207)[:,None,None]
    a=np.linspace(-pi*.5,pi*.5,81)[None,:,None]
    unit_r=X*np.cos(a)+Y*np.sin(a)
    deck(f,origin+rs*unit_r,-.655*rs[...,0])
    courses_out=[]
    beds=grid(.031,rmax,.193)
    g=f.group("Apse rafters","timber")
    for i,(r1,r2) in enumerate(zip(beds,beds[1:])):
        r=(r1+r2)*.5
        dr=r2-r1
        for a,w in divisions(f.rng,-pi*.5,pi*.5,min(.317/r,.528)):
            direction=X*np.cos(a)+Y*np.sin(a)
            normal=unit(Z+direction*.655)
            aa=np.cross(direction,Z)*w*max(.168,r)*.531
            bb=(direction-Z*.655)*dr*.693+normal*.016
            p=origin+(direction-Z*.655)*r+Z*f.rng.uniform(.329,.354)
            courses_out.append((p,aa,bb,normal*.018))
    batch(f,courses_out)
    for a in np.linspace(-pi*.5,pi*.5,23):
        direction=np.cos(a)*X+np.sin(a)*Y
        down=direction-Z*.655
        p=origin-Z*.171
        oak(f,g,p+down*.327,p+down*(rmax-.057),.13,.188,np.cross(Z,direction),
            OAK*f.rng.uniform(.693,1.058))
    column(g,origin,[(z,r) for z,r in ((-.68,.188),(-.559,.212),(-.423,.181),
             (-.402,.256),(-.357,.282),(-.301,.252),(-.007,.25))],DARK,56)
    column(f.group("Copings"),origin,[(.291,.258),(.415,.209),(.531,.127),(.552,.087)],DRESS,32)


def gable_cross(f):
    """Trial of the carved, bundled form found for the earlier east gable."""
    g=f.group("Carved cross")
    p=X*(EAST-.097)+Z*(RIDGE+.276)
    column(g,p,[(-.165,.18),(.013,.232),(.132,.228),(.218,.157),(.301,.12)],DRESS,48,8)
    for x,y in ((-.034,0.),(.024,-.039),(.024,.039)):
        a=p+X*x+Y*y
        stick(g,a+.197*Z,a+1.075*Z,.056,DRESS,sides=16)
        stick(g,a+.812*Z-.336*Y,a+.812*Z+.336*Y,.047,DRESS,sides=16)
    for axis,length in ((Z,.326),(Y,.369),(-Y,.369)):
        side=np.cross(axis,X)
        o=p+.812*Z
        for s in (-1,1):
            t=np.linspace(0.,1.,14)[:,None]
            path=o+axis*length*(.402+.606*t)+side*s*(.035+.068*t*t)-.041*X
            cord(g,path,.029+.012*np.sin(t[:,0]*pi),DRESS*1.074,13,X)
        stick(g,o+axis*.115,o+axis*length,.051,DRESS,end=.068,sides=20)
        for x in np.array([.62,.735])*length:
            stick(g,o+axis*x,o+axis*(x+.024),.089,DRESS*1.132,sides=24)


def tower_roof(f):
    """A low roof on the first tower, with no later parapet or spire."""
    centre=(TOWER_W+TOWER_E)*.5
    p=centre*X+(TOWER_HEIGHT+1.768)*Z
    g=f.group("Bell frame","timber")
    hx=(TOWER_E-TOWER_W)*.5+.192
    hy=TOWER_HALF+.181
    cuts=[]
    for axis,other,r1,r2 in ((X,Y,hx,hy),(-X,-Y,hx,hy),(Y,-X,hy,hx),(-Y,X,hy,hx)):
        fall=1.832/r1
        s=grid(.018,r1,.185)[:,None,None]
        x=np.linspace(-1.,1.,21)[None,:,None]
        deck(f,p+s*(axis+other*x*r2/r1),-fall*s[...,0])
        normal=unit(Z+axis*fall)
        beds=grid(.029,r1,.157)
        for r,u in zip(beds,beds[1:]):
            v=.5*(r+u)
            w=v*r2/r1
            for t,l in divisions(f.rng,-w,w,.271):
                a=-other*l*.539
                b=(axis-Z*fall)*(u-r)*.657+normal*.014
                q=p+v*(axis-Z*fall)+other*t+Z*f.rng.uniform(.329,.354)
                cuts.append((q,a,b,normal*.018))
        hip=axis*r1+other*r2-Z*1.832
        ridge(f,p+.358*Z,p+.358*Z+hip)
        oak(f,g,p-.183*Z,p+hip*.956-.183*Z,.183,.206,other,DARK)
    batch(f,cuts)
    column(f.group("Copings"),p,[(.301,.187),(.537,.134),(.599,.113),(.636,.047)],DRESS,48)


def truss(f,u,v0,v1,peak,fall,tie,major,bare=False):
    stock=f.group("Roof framing","timber")
    pegs=f.group("Frame tenons","timber")
    tint=OAK*f.rng.uniform(.741,1.127)
    o=X*u
    p=o+Z*(peak-.19)
    for v in (v0,v1):
        q=p+Y*v-abs(v)*fall*Z
        if major:
            oak(f,stock,p-.061*Z,q-.061*Z,.209,.298,X,tint)
        else:
            rod(stock,p,q,.137,.207,tint,X)
    if bare or not major:
        return
    reach=(peak-tie-.197)/fall
    for sign in (-1.,1.):
        a=o+Y*reach*sign*.479+Z*tie
        b=o+Y*reach*sign*.836+Z*(tie+.164*fall*reach)
        oak(f,stock,a,b,.149,.198,X,tint*.944)
        for pt in (a,b):
            stick(pegs,pt-.127*X,pt+.129*X,.024,DARK,end=.021)
    oak(f,stock,o+Y*-reach+Z*tie,o+Y*reach+Z*tie,.233,.253,X,tint)
    for sign in (-1.,1.):
        pt=o+Y*reach*.957*sign+Z*tie
        for q in (pt,pt-.096*Y*sign):
            stick(pegs,q-.134*X,q+.134*X,.023,DARK)


def verge(f,p,q,out):
    """Break the cut roof edge into pegged boards below the projecting slates."""
    g=f.group("Roof edges","timber")
    pegs=f.group("Eave pins","iron")
    along=unit(q-p)
    up=unit(np.cross(along,out))
    if up[2]<0.:
        up=-up
    size=np.linalg.norm(q-p)
    slope=1./up[2]
    for a,w in divisions(f.rng,0.,size,2.286):
        mid=p+along*a+out*.009
        l=mid-.499*w*along
        r=mid+.499*w*along
        tone=DARK*f.rng.uniform(.847,1.346)
        for h,height in ((.039,.213),(.219,.155)):
            rod(g,l+Z*h,r+Z*h,.047,height/slope,tone,out,.169)
        rod(g,l+.274*Z+.014*out,r+.274*Z+.014*out,.053,.037/slope,OAK*.741,out,.279)
        for v in (-.395,.395):
            point=mid+along*w*v
            for h in (.049,.196):
                stick(pegs,point+Z*h-.026*out,point+Z*h+.031*out,
                      .0111,RUST,end=.0088,sides=9,gloss=.18)


def edges(f,west,east_nave,end):
    def along(a,b,v,level):
        verge(f,X*a+v*Y+level*Z,X*b+v*Y+level*Z,np.sign(v)*Y)
    def across(x,a,b,level,out):
        verge(f,X*x+Y*a+Z*level(a),X*x+Y*b+Z*level(b),out)
    for a,b in ((west,SOUTH[0]-2.212),(SOUTH[0]+2.212,east_nave)):
        v=SOUTH_AISLE-.241
        along(a,b,v,nave(v))
    along(west,START_NORTH-.129,NAVE+.223,nave(NAVE+.223))
    along(START_NORTH-.129,east_nave,NORTH_AISLE+.218,nave(NORTH_AISLE+.218))
    across(START_NORTH-.129,NAVE+.223,NORTH_AISLE+.218,nave,-X)
    for sign in (-1,1):
        end_nave=NORTH_AISLE+.218 if sign>0 else SOUTH_AISLE-.241
        end_west=NAVE+.223 if sign>0 else end_nave
        across(west,sign*(TOWER_HALF-.047),end_west,nave,-X)
        across(east_nave,0.,end_nave,nave,X)
        ch_v=sign*(APSE_R+.218)
        along(EAST-.151,end,ch_v,east(ch_v))
        door=4.317*Z+SOUTH[0]*X+(SOUTH_AISLE-1.103)*Y
        verge(f,door,door+2.272*(sign*X-Z*.557),-Y)
        p=door+2.272*(sign*X-Z*.557)
        verge(f,p,p+1.374*Y,sign*X)
        if not f.early:
            across(end,0.,ch_v,east,X)
    # A narrow split off-cut closes the apex joint at the projecting door.
    peak=4.317*Z+SOUTH[0]*X+(SOUTH_AISLE-1.151)*Y
    g=f.group("Roof edges","timber")
    rod(g,peak-.103*Z,peak+.304*Z,.141,.058,DARK*.793,X,.343)
    for z in (-.021,.201):
        p=peak+z*Z
        stick(g,p-.037*Y,p+.104*Y,.013,OAK,sides=14)
    if f.early:
        rs=APSE_R+.218
        a=np.linspace(-pi*.5,pi*.5,27)
        for u,v in zip(a,a[1:]):
            p=X*CHORD+Z*east(rs)
            unit0=X*np.cos(u)+Y*np.sin(u)
            unit1=X*np.cos(v)+Y*np.sin(v)
            verge(f,p+unit0*rs,p+unit1*rs,unit(unit0+unit1))
    else:
        along(EAST-.124,10.482,8.468,6.653-.391*8.468)
        across(10.482,3.93,8.468,lambda y:6.653-.391*y,X)


def roofs(f):
    west=WEST-.207
    east_nave=EAST+.186
    half_t=TOWER_HALF-.047
    o=RIDGE*Z
    for sign in (-1,1):
        slope(f,o,X,sign,TOWER_E-.093,east_nave,0.,half_t+.011,FALL)
        slope(f,o,X,sign,west,east_nave,half_t,NAVE+.223,FALL)
        if sign<0:
            slope(f,o,X,sign,west,east_nave,NAVE+.21,-SOUTH_AISLE+.241,FALL)
        else:
            slope(f,o,X,sign,START_NORTH-.129,east_nave,NAVE+.21,NORTH_AISLE+.218,FALL)
        end=CHORD+.012 if f.early else LATE_END+.22
        slope(f,east(0.)*Z,X,sign,EAST-.151,end,0.,APSE_R+.218,.655)
        slope(f,4.317*Z+SOUTH[0]*X,Y,sign,SOUTH_AISLE-1.103,SOUTH_AISLE+1.314,
              0.,2.272,.557)
    ridge(f,o+TOWER_E*X+.383*Z,o+east_nave*X+.383*Z)
    ridge(f,Z*(east(0)+.367)+(EAST-.151)*X,Z*(east(0)+.367)+end*X)
    ridge(f,Z*4.679+SOUTH[0]*X+(SOUTH_AISLE-1.103)*Y,Z*4.679+SOUTH[0]*X+(SOUTH_AISLE+1.211)*Y)
    if f.early:
        apse(f)
    else:
        slope(f,Z*6.653,X,1,EAST-.124,10.482,3.93,8.468,.391)
    # Rafter pairs are spaced by bay. Stop short of the tower.
    n=23
    for i,u in enumerate(np.linspace(TOWER_E+.189,EAST-.276,n)):
        truss(f,u,SOUTH_AISLE-.135,(NAVE if u<START_NORTH else NORTH_AISLE)+.118,
              RIDGE,FALL,6.339,i%5==1)
    stock=f.group("Roof framing","timber")
    for x in np.linspace(WEST+.213,TOWER_E-.227,5):
        for v in (SOUTH_AISLE-.133,NAVE+.135):
            r=np.sign(v)*half_t
            rod(stock,x*X+r*Y+Z*(nave(r)-.191),x*X+v*Y+Z*(nave(v)-.191),.154,.207,OAK,X)
    for i,u in enumerate(grid(EAST+.265,end-.19,.619)):
        truss(f,u,-APSE_R-.117,APSE_R+.117,east(0.),.655,5.438,i%5==2)
    for v,a,b,h in ((0.,TOWER_E,east_nave,nave),
                    (2.294,WEST,east_nave,nave),(-2.294,WEST,east_nave,nave),
                    (-6.884,WEST,east_nave,nave),(7.386,START_NORTH,east_nave,nave),
                    (0.,EAST,end,east),(2.786,EAST,end,east),(-2.786,EAST,end,east)):
        z=h(v)-.316
        oak(f,stock,a*X+v*Y+z*Z,b*X+v*Y+z*Z,.188,.211,Y,DARK,steps=31)
    tower_roof(f)
    gable_cross(f)
    edges(f,west,east_nave,end)
