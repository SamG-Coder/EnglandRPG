"""Bearing frame, recesses and hung leaves of H01 and the nearby studies."""
import numpy as np
from aperture_craft import ring

from holding_build_parts import (X, Y, Z, WALNUT, OAK, BLEACHED, SMOKED, IRON,
                                 colour, sin, cos, stick, rod, tube, round_of)


def structure(h):
    """The paired blades bear on pads. Their ties support the two plates."""
    g = h.group("Paired crucks and ties")
    j = h.group("Frame pins")
    base = h.group("Pad stones")
    roof = h.group("Rafters and purlins")
    peak = h.top-.29
    tie = h.z+h.spec.spring-.194
    collar = peak-.78
    foot = h.z+.315
    high = h.half-.254
    # Different pieces have different sweeps but the shoulders and plate
    # positions come from the same layout. Curved work is never tiled.
    hip=getattr(h.spec,'end_hip',False)
    for index, x in enumerate(h.frames[:-1] if hip else h.frames):
        off = .106 if x<h.x1-.6 else -.106
        for sign in [-1,1]:
            fy = h.cy+sign*high
            p = np.array([x,fy,foot])
            q = np.array([x,h.cy+sign*.050,peak])
            curve = 2.43+.11*cos(index+h.spec.seed)
            def bend(t):
                return (fy-q[1])*(t-t**curve)*Y+.012*sin(np.pi*t)*X
            h.beam(g,p,q,.204,.246,X,WALNUT,37,.019,.12,bend,True,faces=6)
            h.block(p-X*.123-Y*.153,p+X*.123+Y*.153)
            rod(base,p-Y*.197-Z*.041,p+Y*.197-Z*.041,.284,.105,
                (.342,.284,.197),X,.32)
            for z in (tie, collar):
                t = (z-foot)/(peak-foot)
                center = p+(q-p)*t+bend(t)
                stick(j,center-X*.174,center+X*.174,.0165,BLEACHED,sides=10)
        for z,w,d,r in [(tie,.175,.174,h.half-.07),(collar,.148,.147,.955)]:
            h.beam(g,(x+off,h.cy-r,z),(x+off,h.cy+r,z),w,d,
                   X,SMOKED if z==collar else WALNUT,23,.015,.075,knot=True,faces=5)
        stick(j,q-X*.128-Z*.075,q+X*.128-Z*.075,.016,BLEACHED,sides=10)

    if hip:
        from holding_build_hip import end_frame
        end_frame(h)
        return

    # Ridge carrier and a pair of heavy side purlins, then knees and wind braces.
    h.beam(roof,(h.x0-.17,h.cy,peak+.074),(h.x1+.17,h.cy,peak+.078),.167,.169,
           Y,SMOKED,73,.016,.055,faces=4)
    for sign in (-1,1):
        r = h.half-.165
        h.beam(roof,(h.x0-.13,h.cy+sign*r,tie+.159),(h.x1+.13,h.cy+sign*r,tie+.159),
               .184,.164,Y,WALNUT,62,.013,.18,knot=True,faces=4)
        middle = h.half*.438
        py = h.cy+sign*middle
        z = h.under(middle)-.222
        h.beam(roof,(h.x0-.19,py,z),(h.x1+.19,py,z),.148,.164,Y,
               SMOKED if not h.barn else WALNUT,68,.016,.107,faces=4)
        for i,x in enumerate(h.frames):
            towards = 1 if i<len(h.frames)*.5 else -1
            if i not in (0,len(h.frames)-1):
                ss = sign*(high-.13)
                p = np.array([x,h.cy+ss,tie-.62])
                q = np.array([x+towards*.83,h.cy+sign*r,tie+.135])
                h.beam(roof,p,q,.094,.109,Y,WALNUT,9,.012,.1)
                h.block(p,q,.061)
            # Sway restraint inclined in the common rafter plane.
            if i in (0,len(h.frames)-1):
                p = np.array([x,h.cy+sign*(r-.09),tie+.222])
                q = np.array([x+1.60*towards,py,z])
                h.beam(roof,p,q,.092,.086,Z,WALNUT,14,.012,.16)
        count = round((h.x1-h.x0)/(.558 if h.barn else .481))
        for x in np.linspace(h.x0+.062,h.x1-.067,count+1):
            if h.spec.vent is not None and abs(x-h.spec.vent)<.42:
                continue
            rafter(h, x, sign)
        if h.spec.vent is not None:
            for x in (h.spec.vent-.414,h.spec.vent+.414):
                rafter(h, x, sign)
        # Lashable transverse laths. Leave clear the gap for rising smoke.
        for r in np.arange(.106,h.half+.245,.286 if not h.barn else .321):
            segments=[(h.x0-.247,h.x1+.247)]
            if sign==-1 and h.spec.vent is not None and .41<r<.97:
                segments=[(h.x0-.247,h.spec.vent-.408),(h.spec.vent+.408,h.x1+.247)]
            for a,b in segments:
                p = [a,h.cy+sign*r,h.under(r)-.022]
                q = [b,h.cy+sign*r,h.under(r)-.022]
                tube(roof,p,q,.030,WALNUT,sides=round_of(12),key=h.key(),bend=(0.,.017,-.014))


def rafter(h,x,sign):
    r=h.half+.237
    start=(x,h.cy+sign*r,h.under(r)-.118)
    end=(x+h.rng.uniform(-.034,.034),h.cy+sign*.025,h.top-.134)
    h.beam(h.group("Rafters and purlins"),start,end,.092,.113,X,
           WALNUT if h.barn else SMOKED,13,.018,.072,faces=2)


def opening(w,kind,a,b,lo,hi):
    h=w.h
    frame=h.group("Door and window linings")
    window=lo>.15
    for pos in (a-.061,b+.061):
        h.beam(frame,w.p(pos,.139,lo-.042),w.p(pos,.139,hi+.055),
               .125,.309,w.t,OAK,23,.011,.34,knot=True,stain=True,faces=5)
    h.beam(frame,w.p(a-.221,.141,hi+.073),w.p(b+.217,.141,hi+.073),.337,.153,
           w.d,WALNUT,25,.015,.26,knot=True,faces=5)
    if window:
        h.beam(frame,w.p(a-.18,.136,lo-.060),w.p(b+.18,.136,lo-.060),
               .354,.129,w.d,BLEACHED,19,.011,.54,faces=5)
        # A rebate at the inner stops, set back from the rain.
        for j in (a+.013,b-.013):
            rod(frame,w.p(j,.247,lo),w.p(j,.247,hi),.035,.038,WALNUT,w.t)
        turn=(1 if h.key()%2==0 else -1)
        if kind=='half':
            turn=-1
        if kind=='shut':
            turn=1 if w.reverse else -1
        pivot=(b if turn>0 else a)+.023*turn
        theta={'half':2.553,'shut':.0}.get(kind,2.924)
        along=-turn*w.t*cos(theta)-w.d*sin(theta)
        plank(h,w.p(pivot,-.048,lo+.018),along,(b-a)+.028,hi-lo-.034,
              True,turn,kind=kind)
        for f in (.17,.805):
            hinge(w,w.p(pivot,-.048,lo+.018),f*(hi-lo-.034),turn)
        return
    # A single broad worn threshold. The floor is the trodden ground mesh.
    h.beam(frame,w.p(a-.22,.145,-.020),w.p(b+.22,.145,-.020),
           .348,.098,w.d,BLEACHED,21,.016,.41,faces=4)
    if kind in ('shut','back'):
        # Hung on the outer face, closed or thrown back against the wall.
        shut=kind=='shut'
        along=w.t if shut else np.cos(.17)*w.t-np.sin(.17)*w.d
        axis=w.p(a-.05 if shut else b+.05,-.041,.058)
        plank(h,axis,along,b-a+.1,hi-.083,False,1,kind=kind)
        rod(h.group("Pad stones"),axis-Z*.042-w.d*.117,axis-Z*.042+w.d*.117,.187,.091,
            (.387,.302,.207),w.t,.44)
        h.block(axis,axis+along*(b-a+.1),.05)
        return
    leaves=[(b+.05,1)] if kind!='pair' else [(a-.05,-1),(b+.05,1)]
    for u,hand in leaves:
        direction = 1 if kind!='outer' else -1
        axis=w.p(u,.307 if direction==1 else -.034,.058)
        length=(b-a)/len(leaves)+.045
        plank(h,axis,w.d*direction,length,hi-.083,False,hand,kind=kind)
        ctr=axis-Z*.042
        rod(h.group("Pad stones"),ctr-w.d*.117,ctr+w.d*.117,.187,.091,
            (.387,.302,.207),w.t,.44)
        h.block(axis,axis+w.d*direction*length,.075)


def plank(h,axis,along,length,height,small,hand,kind):
    group=h.group("Riven shutters" if small else "Hung leaves")
    metal=h.group("Straps and bearings")
    n=np.cross(Z,along)
    depth=.029 if small else .046
    count=max(3,round(length/(.139 if small else .184)))
    widths=h.rng.uniform(.79,1.22,count)
    widths*=length/sum(widths)
    shift=-.006
    for i,width in enumerate(widths):
        p=axis+along*(shift+.5*width)
        delta=h.rng.uniform(-.006,.008)
        h.beam(group,p,p+Z*(height+delta),width-.0022,depth,
               along,BLEACHED if h.barn else OAK,18 if small else 33,
               .003,.48,knot=True,stain=True,faces=5)
        shift+=width
    radius=.023 if small else .043
    stick(group,axis-Z*.042,axis+Z*(height+.079),radius,WALNUT,sides=12)
    for f in (.17,.805):
        p=axis+Z*(height*f)
        depth2=.037 if small else .061
        brace=n*(depth+depth2)*.5
        h.beam(group,p+brace+along*.016,p+brace+along*(length-.024),depth2,
               .069 if small else .123,n,WALNUT,12,.006,.27,faces=3)
        face=p-n*(depth*.5+.0042)
        rod(metal,face,face+along*length*.65,.010,.036 if small else .052,IRON,n,.32,.19,.48)
        for dist in (.074,.324,.565):
            tip=face+along*(dist*length)
            stick(metal,tip-n*.011,tip+n*.007,.008 if small else .011,IRON,gloss=.21)
        stick(metal,p-Z*.054,p+Z*.054,radius+.008,IRON,sides=12,gloss=.19)
    if not small:
        door_pull(metal,axis,n,along,length,height,depth)
    # Carved sliding bar and two stands on the hand side.
    side=(.48 if small else .535)*height
    base=axis+along*(length-.071)+Z*side+n*(.5*depth+.033)
    rod(group,base-along*min(.344,length*.52),base+along*.043,.027,.047,
        BLEACHED,n,.38)
    for dist in (.023,min(.243,length*.36)):
        at=base-along*dist
        rod(metal,at+n*.019-Z*.041,at+n*.019+Z*.041,.016,.02,IRON,along,.3,.23,.39)
        for s in (-1,1):
            stick(metal,at+Z*(s*.041)+n*.02,at+Z*(s*.041)-n*.042,.008,IRON)


def hinge(w,axis,z,hand):
    """A pintle fixed into the outside of the shutter lining."""
    iron=w.h.group("Straps and bearings")
    foot=axis+Z*z
    back=foot+w.d*.068+w.t*(.058*hand)
    # The dog-leg enters the reveal before turning up into the hinge sleeve.
    stick(iron,foot-Z*.069,back-Z*.069,.0092,IRON,sides=14,gloss=.174,rough=.46)
    stick(iron,foot-Z*.077,foot+Z*.073,.0093,IRON,sides=14,gloss=.182,rough=.45)
    for z1 in (-.054,.047):
        p=back-Z*.067+z1*Z
        stick(iron,p+w.d*.014,p-w.d*.039,.0094,IRON,sides=12,gloss=.21,rough=.422)
    rod(iron,back-Z*.141-w.d*.028,back-w.d*.028,.042,.012,IRON,w.t,.45,.217,.402)


def door_pull(g,axis,n,along,length,height,depth):
    """A forged drop-ring crossing a fixed staple, opposite the sliding bar."""
    p=axis+along*(length-.161)+Z*(.49*height)-n*(.5*depth+.047)
    ring(g,p,n,.048,.012,.035,IRON,sides=32)
    # The lower arm passes through the opening and bears on the inner rim.
    ctr=p+Z*.0472
    for z in (-.018,.018):
        stick(g,ctr+Z*z+n*.078,ctr+Z*z-n*.017,.0062,IRON,gloss=.21,rough=.42)
        stick(g,ctr+Z*z+n*.047,ctr+Z*z+n*.041,.0125,IRON,gloss=.21,rough=.43)
    stick(g,ctr-Z*.021-n*.017,ctr+Z*.021-n*.017,.0067,IRON,gloss=.23,rough=.37)
