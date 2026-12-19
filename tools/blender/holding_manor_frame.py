"""Full-height crucks and open arch collars for the two threshing floors."""
import numpy as np

from aperture_craft import tube
from holding_build_parts import (X,Y,Z,OAK,WALNUT,BLEACHED,SMOKED,
                                 rod,stick,colour,sin,cos)


def frame(h,index,x):
    g=h.group("Paired crucks and ties")
    j=h.group("Frame pins")
    pads=h.group("Pad stones")
    arch=h.stock("Arch braces and spandrels","Paired crucks and ties")
    peak=h.top-.336
    collar=peak-1.872
    heel=h.half-.324
    # End pairs carry the gable frame. The collars project into the bay.
    hand=-1 if index==len(h.frames)-1 else 1
    offset=hand*.116
    for sign in (-1.,1.):
        toe=X*x+Y*heel*sign+Z*.459
        head=X*x+Y*.079*sign+Z*peak
        sweep=2.174+.066*cos(3.*index+.47*sign)
        def curve(t):
            return sign*(heel-.079)*(t-t**sweep)*Y+.016*sin(t*np.pi*1.43)*X
        def at(z):
            t=(z-toe[2])/(peak-toe[2])
            return toe+(head-toe)*t+curve(t)
        h.beam(g,toe,head,.291,.318,X,WALNUT,48,.022,.173,curve,True,faces=6)
        h.block(toe-X*.163-Y*.21,toe+X*.163+Y*.21)
        rod(pads,toe-.263*Y-.127*Z,toe+.263*Y-.127*Z,
            .47,.281,[.287,.238,.161],X,.341)
        # Arch braces shorten the collar's free span and keep the floor
        # open to the swing of the flail. The upper joint bears from below.
        spring=at(2.361)+X*offset
        apex=X*(x+offset)+sign*.111*Y+Z*(collar-.071)
        def bow(t):
            return (2.161*sign*Y+1.805*Z)*t*(1.-t)
        h.beam(arch,spring,apex,.184,.247,X,OAK,31,.016,.151,bow,True,faces=5)
        for t in (.444,.754):
            p=spring+(apex-spring)*t+bow(t)
            # Vertical members close part of the spandrel. Retract the
            # outermost one to meet the sweeping cruck, clear of the roof.
            top=min(collar,h.under(abs(p[1]))-.343)
            if top>p[2]+.108:
                q=p+(top-p[2])*Z
                h.beam(arch,p,q,.128,.132,X,SMOKED,11,.016,.089)
        # The wall plate and both purlins are seated on projecting blocks.
        for r,width in ((h.half-.168,.213),(2.608,.167),(1.322,.143)):
            z=h.under(r)-.238 if r<3. else h.spec.spring-.036
            p=at(z-.136)
            q=X*x+Y*sign*(r+.145)+Z*(z-.137)
            h.beam(g,p-Y*sign*.143,q,width,.167,X,WALNUT,8,.014,.183,faces=3)
            if r>3.:
                h.beam(g,at(z-.819),q-sign*.211*Y,.136,.152,X,WALNUT,12,.011,.156)
        for z in (2.429,3.212,collar,peak-.101):
            p=at(z)
            stick(j,p-X*.241,p+X*.24,.0218,BLEACHED,end=.0181,sides=15)
        for t in (.431,.722):
            p=apex+(spring-apex)*t+bow(1.-t)
            stick(j,p-X*.129,p+X*.136,.0178,BLEACHED,end=.0157,sides=14)
        p=sign*Y*.624+(x+offset)*X+Z*(collar+.027)
        h.beam(g,p,at(collar+1.158)+offset*X,.146,.131,X,WALNUT,12,.013,.112)
    p=(x+offset)*X+Z*collar
    h.beam(g,p-Y*2.076,p+Y*2.076,.193,.241,X,OAK,23,.019,.172,knot=True,faces=5)
    # The two blade tips share a short yoke, with the ridge stock above.
    p=(x-.049*hand)*X+(peak+.062)*Z
    h.beam(g,p-.426*Y,p+.426*Y,.233,.206,X,WALNUT,14,.019,.137,knot=True,faces=4)
    for y in (-.137,.153):
        q=p+Y*y
        stick(j,q-X*.163,q+X*.168,.0191,BLEACHED,sides=16)


def longitudinal(h,group,p,q,w,d,tint):
    """Join long runs above a truss with overlapping, pegged lap shoulders."""
    pins=h.group("Frame pins")
    p,q=np.asarray(p),np.asarray(q)
    centers=[p[0],h.frames[2],h.frames[4],h.frames[6],q[0]]
    for i,(start,end) in enumerate(zip(centers,centers[1:])):
        a=p+(start-p[0]+(.314 if i else 0.))*X
        b=p+(end-p[0]-(.314 if i<3 else 0.))*X
        h.beam(group,a,b,w,d,Y,tint,max(17,int((end-start)*5.7)),.014,.173,
               knot=True,faces=4)
        if i:
            point=p+X*(start-p[0])
            for sign in (-1.,1.):
                z=sign*Z*.244*d
                h.beam(group,point-.328*X+z,point+.328*X+z,w*.993,d*.52,Y,
                       tint,7,.007,.139)
            for shift in (-.168,.173):
                joint=point+X*shift
                stick(pins,joint-Z*.641*d,joint+Z*.658*d,.0184,BLEACHED,sides=14)


def wind_braces(h):
    g=h.stock("Wind braces","Rafters and purlins")
    j=h.group("Frame pins")
    for side in (-1.,1.):
        for i,(left,right) in enumerate(zip(h.frames,h.frames[1:])):
            for k,(a,b) in enumerate(((3.78,2.628),(2.583,1.353))):
                hand=1 if (i+k)%2 else -1
                x=left if hand>0 else right
                length=min(2.181,.562*(right-left))
                p=X*x+side*Y*a+(h.under(a)-.231)*Z
                q=X*(x+length*hand)+side*Y*b+(h.under(b)-.242)*Z
                def bend(t):
                    return (.599*Y*side-.54*Z)*t*(1.-t)
                h.beam(g,p,q,.116,.139,Z,WALNUT,14,.013,.137,bend,True,faces=3)
                stick(j,q-.114*Z,q+.131*Z,.0161,BLEACHED,sides=14)


def structure(h):
    for i,x in enumerate(h.frames):
        frame(h,i,x)
    g=h.group("Rafters and purlins")
    left,right=h.x0-.182,h.x1+.183
    longitudinal(h,g,[left,.0,h.top-.204],[right,.0,h.top-.204],.206,.187,SMOKED)
    for side in (-1.,1.):
        for r,w in ((h.half-.168,.221),(2.608,.193),(1.322,.181)):
            z=h.under(r)-.238 if r<3. else h.spec.spring-.036
            p=np.array([left,r*side,z])
            longitudinal(h,g,p,p+X*(right-left),w,w*.97,WALNUT)
        # Common rafters and the transverse laths that carry the thatch.
        r=h.half+.281
        for x in np.linspace(h.x0+.042,h.x1-.041,54):
            p=(x,r*side,h.under(r)-.121)
            q=(x+h.rng.uniform(-.023,.027),side*.019,h.top-.127)
            h.beam(g,p,q,.103,.124,X,SMOKED,15,.014,.141,faces=2)
        for i,r in enumerate(np.arange(.081,h.half+.371,.298)):
            joints=[left-.104,*h.frames[(1 if i%2 else 2):-1:2],right+.106]
            for a,b in zip(joints,joints[1:]):
                p=np.array([a-.042,side*r,h.under(r)-.024])
                tube(g,p,p+(b-a+.079)*X,.0291,colour(OAK,.761),sides=12,
                     key=h.key(),bend=(0.,.015,-.009))
    wind_braces(h)
