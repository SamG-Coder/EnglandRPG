"""Pivoted ledged leaves, floor sockets and ironwork on the barn portals."""
from copy import copy

import numpy as np

from aperture_craft import ring
from holding_build_parts import (Z,IRON,OAK,BLEACHED,SMOKED,WALNUT,colour,
                                 sin,cos,rod,stick)


def eye(h,axis,n,along,width,height):
    g=h.group("Straps and bearings")
    p=axis+along*(width-.172)-.087*n+Z*(.476*height)
    ring(g,p,n,.062,.014,.047,IRON,sides=38)
    for z in (.036,.079):
        q=p+Z*z
        stick(g,q-n*.022,q+n*.092,.0116,IRON,sides=15,gloss=.193)
        stick(g,q+n*.044,q+n*.051,.019,IRON,sides=16,gloss=.228)
    stick(g,p-n*.022+.031*Z,p-n*.022+.086*Z,.0114,IRON,sides=16,gloss=.194)


def leaf(w,axis,along,hand,length,height,field):
    """Each board is dressed and wedged separately on two or three ledges."""
    h=w.h
    wood=h.group("Hung leaves")
    hinge=h.group("Straps and bearings")
    pins=h.group("Frame pins")
    n=np.cross(Z,along)
    width=.056 if field else .064
    count=max(6,round(length/.204))
    boards=h.rng.uniform(.741,1.217,count)
    boards*=length/boards.sum()
    centers=np.cumsum(boards)-.5*boards
    for j,(b,u) in enumerate(zip(boards,centers)):
        foot=h.rng.uniform(-.009,.008)
        head=h.rng.uniform(-.007,.019)
        p=axis+(u-.011)*along
        h.beam(wood,p+foot*Z,p+Z*(height+head),b-.0023,width,
               along,colour(OAK,.889+.137*cos(1.461*j+hand)),24,.006,.52,
               knot=True,stain=True,faces=4)
    # A stout dressed heel is visible between the boards and the pivot.
    rod(wood,axis+.019*Z,axis+Z*(height-.013),.117,.119,WALNUT,along,.351)
    stick(wood,axis-Z*.067,axis+Z*(height+.104),.0419,SMOKED,sides=20)
    levels=(.177,.792) if field else (.116,.504,.879)
    for i,t in enumerate(levels):
        p=axis+Z*(t*height)
        rear=p+n*(width*.5+.037)
        h.beam(wood,rear+.016*along,rear+along*(length-.031),
               .079,.155,n,WALNUT,13,.011,.29,knot=True,faces=3)
        for u in centers:
            q=p+u*along
            stick(pins,q-.042*n,q+.121*n,.012,BLEACHED,end=.0099,sides=12)
        if not field and i==1:
            continue
        band=p-n*(width*.5+.004)
        reach=length*(.591 if i else .743)
        rod(hinge,band,band+along*reach,.012,.049,IRON,n,.391,.212,.469)
        for j in range(4):
            q=band+along*(.067+j*(reach-.128)/3.)
            stick(hinge,q-.014*n,q+.027*n,.0109,IRON,
                  end=.0079,sides=13,gloss=.231,rough=.42)
        q=band+along*(reach-.021)
        stick(hinge,q-.009*n,q+.008*n,.0361,IRON,sides=17,gloss=.214)
        stick(hinge,p-Z*.056,p+Z*.056,.0794,IRON,sides=22,gloss=.189)
    eye(h,axis,n,along,length,height)
    h.bar(axis,axis+length*along,.118)


def entry(w,kind,l,r,high,stopped):
    h=w.h
    g=h.group("Door and window linings")
    pi=h.group("Frame pins")
    pad=h.group("Pad stones")
    field=kind=="field"
    for pos in (l-.108,r+.108):
        h.beam(g,w.p(pos,.136,.042),w.p(pos,.136,high+.246),
               .221,.398,w.t,WALNUT,27,.019,.293,knot=True,stain=True,faces=5)
        for z in (.19,high+.089):
            p=w.p(pos,.143,z)
            stick(pi,p-.241*w.d,p+.22*w.d,.0191,BLEACHED,end=.0168,sides=15)
        q=w.p(pos,.123,.036)
        rod(pad,q-.26*w.d,q+.241*w.d,.28,.142,[.282,.237,.153],w.t,.391)
    h.beam(g,w.p(l-.449,.122,high+.112),w.p(r+.46,.122,high+.112),.426,.24,
           w.d,WALNUT,31,.016,.261,knot=True,stain=True,faces=5)
    if stopped:
        # The same old pivoted doors precede each stopping. Dress them
        # off-stage to advance only the shared carpentry random stream.
        # The jambs above remain in the scene in both arrangements.
        h=copy(h)
        h.groups,h.other,h.collisions={},{},[]
        w=copy(w)
        w.h=h
    # Keep the high threshold free of a projecting step for a laden cart.
    p=w.p(l-.129,.164,-.026)
    q=w.p(r+.129,.164,-.026)
    h.beam(g,p,q,.411,.12,w.d,colour(BLEACHED,.782),21,.015,.537,
           knot=True,stain=True,faces=4)
    for hand in ((1.,) if field else (-1.,1.)):
        u=(r if hand>0 else l)+.062*hand
        angle=h.rng.uniform(.083,.314)
        axis=w.p(u,-.078,.096)
        along=-w.d*cos(angle)+w.t*hand*sin(angle)
        length=(r-l)/(1 if field else 2)+.068
        foot=axis-.076*Z
        rod(pad,foot-.134*w.d,foot+.246*w.d,.238,.102,[.289,.231,.16],w.t,.412)
        cap=axis+Z*(high-.045)
        rod(g,cap-.164*w.t,cap+.168*w.t,.241,.128,OAK,w.d,.369)
        for z in (.21,high-.471):
            # A dog-leg fixed on the post wraps around the hanging stile.
            p=w.p(u,-.083,z)
            q=w.p(u+.103*hand,-.064,z)
            metal=h.group("Straps and bearings")
            rod(metal,p,q,.021,.055,IRON,w.d,.383,.19,.433)
            stick(metal,p-.047*Z,p+.039*Z,.083,IRON,sides=20,gloss=.166)
            stick(metal,q-.021*w.d,q+.119*w.d,.013,IRON,sides=15,gloss=.198)
        leaf(w,axis,along,hand,length,high-.135,field)
