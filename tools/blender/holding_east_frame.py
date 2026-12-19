"""Three transverse frames and the extra fork below the south-west hip."""
import numpy as np
from aperture_craft import tube

from holding_build_parts import X,Y,Z,OAK,WALNUT,SMOKED,BLEACHED,rod,stick


def trusses(h):
    g=h.group("Paired crucks and ties")
    pins=h.group("Frame pins")
    pads=h.group("Pad stones")
    fork=h.stock("Gavel fork","Paired crucks and ties")
    peak=h.top-.294
    tie=h.spec.spring-.173
    collar=peak-.853
    foot=.304
    for j,x in enumerate(h.frames):
        offset=.122 if j<2 else -.121
        for direction in (-1.,1.):
            toe=X*x+direction*(h.half-.26)*Y+foot*Z
            head=X*x+.05*direction*Y+peak*Z
            h.block(toe-.113*X-.178*Y,toe+.113*X+.178*Y)
            rod(pads,toe-.184*Y-Z*.043,toe+.184*Y-Z*.043,.333,.121,
                [.306,.239,.151],X,.31)
            # The foot remains near the wall through the first metre.
            sweep=2.66+.14*np.sin(x*.342+j)
            def curve(t):
                return (toe[1]-head[1])*(t-t**sweep)*Y+.017*np.sin(t*4.6+j)*X
            h.beam(g,toe,head,.214,.231,X,WALNUT,40,.017,.211,curve,True,faces=6)
            for level in (tie,collar,peak-.064):
                t=(level-foot)/(peak-foot)
                pin=toe+(head-toe)*t+curve(t)
                stick(pins,pin-.173*X,pin+.181*X,.0169,BLEACHED,end=.0145,sides=18)
        for z,w,d,r in ((tie,.18,.211,h.half-.106),(collar,.157,.167,1.122)):
            p=X*(x+offset)+Z*z
            h.beam(g,p-r*Y,p+r*Y,w,d,X,SMOKED if z==collar else WALNUT,
                   26,.012,.134,knot=True,faces=5)
    p=X*(h.x0+.278)+foot*Z
    q=X*h.fork+Z*peak
    def bow(t):
        return (p-q)[0]*(t-t**2.49)*X+.027*np.sin(np.pi*t)*Y
    h.beam(fork,p,q,.236,.258,Y,WALNUT,43,.023,.206,bow,True,faces=6)
    h.block(p,p,.151)
    rod(pads,p-.186*X-.033*Z,p+.186*X-.033*Z,.351,.121,[.241,.211,.173],Y,.431)
    # Two cheeks rise either side of the short ridge carrier.
    for sign in (-1.,1.):
        angle=sign*.164*Y
        t=.822
        joint=p+(q-p)*t+bow(t)
        h.beam(fork,joint+angle*.29,q+angle+.098*Z,.099,.121,Y,SMOKED,16,.008,.133)
        start=p+(q-p)*.431+bow(.431)
        h.beam(fork,start,X*(h.x0+.147)+sign*1.457*Y+Z*tie,.115,.133,X,WALNUT,13)
        peg=q+angle+sign*.041*Z
        stick(pins,peg-.21*Y,peg+.207*Y,.0152,BLEACHED,sides=16)
    for t in (.404,.825,.937):
        joint=p+(q-p)*t+bow(t)
        stick(pins,joint-.169*Y,joint+.174*Y,.0175,BLEACHED,sides=16)


def ledgers(h):
    g=h.group("Rafters and purlins")
    pins=h.group("Frame pins")
    h.beam(g,(h.fork-.171,.0,h.top-.21),(h.x1+.244,.0,h.top-.218),
           .176,.172,Y,SMOKED,67,.014,.119,knot=True,faces=4)
    peak=X*h.fork+Z*(h.top-.133)
    for sign in (-1.,1.):
        p=Y*sign*(h.half-.155)+Z*(h.spec.spring-.019)
        h.beam(g,p+X*(h.x0+.04),p+X*(h.x1-.049),.187,.172,Y,WALNUT,64,
               .013,.184,knot=True,faces=4)
        # The jack rafters below the hip land on this pair of diagonal timbers.
        corner=X*(h.x0-.218)+Y*(h.half+.218)*sign+Z*(h.under(h.half+.218)-.112)
        h.beam(g,corner,peak,.158,.184,X+Y*sign,SMOKED,29,.019,.152,
               knot=True,faces=4)
        r=h.half*.439
        short=Y*r*sign+Z*(h.under(r)-.219)
        h.beam(g,short+(h.fork-r)*X,short+(h.x1+.194)*X,.166,.151,Y,SMOKED,51,
               .013,.083,knot=True,faces=4)
        for i,x in enumerate(h.frames):
            direction=-1 if i==2 else 1
            a=X*x+p-.031*Z
            b=X*(x+direction*1.357)+short
            h.beam(g,a,b,.112,.095,Z,SMOKED,16,.011,.164)
            brace=a-.796*Z-.129*Y*sign
            h.beam(g,brace,a+.778*X*direction,.129,.111,Y,WALNUT,13,.012,.15)
            stick(pins,brace-Y*.143,brace+Y*.141,.0153,BLEACHED,sides=16)
            if i!=2:
                h.block(brace,a+.778*X*direction,.079)
    for x in (h.x0+.142,h.x1-.144):
        y=h.half-.11
        p=x*X+(h.spec.spring-.145)*Z
        h.beam(g,p-y*Y,p+y*Y,.183,.181,X,OAK,31,.013,.17,knot=True,faces=4)


def rafters(h):
    g=h.group("Rafters and purlins")
    e=h.half+.24
    vent=h.spec.vent
    # Every side has complete pairs to the north-east, then successively
    # shorter members stopping just short of the centre of the hip.
    positions=np.linspace(h.fork-e+.318,h.x1-.061,25)
    for sign in (-1.,1.):
        coords=positions
        if sign<0.:
            coords=np.r_[coords[abs(coords-vent)>.476],vent-.414,vent+.414]
        for x in coords:
            r=max(.009,h.fork-x)
            a=np.array([x,e*sign,h.under(e)-.127])
            b=np.array([x+h.rng.uniform(-.017,.017),r*sign,h.under(r)-.123])
            h.beam(g,a,b,.088,.114,X,SMOKED,17,.014,.136,faces=3)
    for y in np.linspace(-2.092,2.092,11):
        r=max(.016,abs(y))
        a=np.array([h.fork-e,y,h.under(e)-.128])
        b=np.array([h.fork-r,y,h.under(r)-.13])
        h.beam(g,a,b,.094,.117,Y,SMOKED,17,.013,.131,faces=3)
    for r in np.arange(.106,h.half+.303,.254):
        z=h.under(r)-.022
        left=h.fork-r-.074
        right=h.x1+.231
        for sign in (-1.,1.):
            parts=[(left,right)]
            if sign<0. and .417<r<.987:
                parts=[(left,vent-.406),(vent+.406,right)]
            for a,b in parts:
                tube(g,[a,sign*r,z],[b,sign*r,z],.031,WALNUT,sides=13,key=h.key(),
                     bend=(.0,.015,-.012))
        tube(g,[left+.074,-r-.031,z],[left+.074,r+.025,z],.031,WALNUT,sides=13,
             key=h.key(),bend=(.012,.0,-.012))


def structure(h):
    trusses(h)
    ledgers(h)
    rafters(h)
