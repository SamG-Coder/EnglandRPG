"""Trial east hip on the H01 barn. W1 pp. 315, 321, 330 and 341.

The lateral cruck is reported for some houses. Its application here,
the end frame, hip joints and disposition of straw remain hypotheses.
"""
import numpy as np

from holding_build_parts import (X, Y, Z, OAK, WALNUT, SMOKED, BLEACHED,
                                 rod, stick, tube, colour, skin, noise, mix,
                                 ramp, station, sin, cos)
from holding_build_roof import sample, bent
import holding_build_coat as coatwork


def stock(h,label):
    g=h.group(label)
    g.kind='timber'
    return g


def end_frame(h):
    """Finish the three paired crucks with a tied end and a longitudinal fork."""
    g=stock(h,"East posts and fork")
    pins=h.group("Frame pins")
    base=h.group("Pad stones")
    tie=h.z+h.spec.spring-.194
    peak=h.top-.29
    turn=h.x1-h.half
    foot=h.z+.315
    high=h.half-.254
    frame=h.frames[-1]
    for sign in (-1,1):
        p=np.array([frame,h.cy+sign*high,foot])
        q=p+.047*X+.067*sign*Y+(tie-foot+.042)*Z
        h.beam(g,p,q,.203,.228,X,WALNUT,24,.018,.224,
               lambda t:.019*sin(np.pi*t)*Y,True,faces=5)
        h.block(p-X*.123-Y*.153,p+X*.123+Y*.153)
        rod(base,p-Y*.197-Z*.041,p+Y*.197-Z*.041,.284,.105,
            (.342,.284,.197),X,.32)
        stick(pins,q-.165*X-.044*Z,q+.172*X-.044*Z,.017,BLEACHED,end=.015,sides=16)
    centre=np.array([frame+.038,h.cy,tie])
    h.beam(g,centre-(high+.152)*Y,centre+(high+.152)*Y,
           .211,.206,X,WALNUT,35,.016,.164,knot=True,faces=5)

    # The blade rises inside the wall thickness through head height.
    # It sweeps across the end bay above the tie to meet the ridge.
    toe=np.array([h.x1-.144,h.cy,foot])
    crown=np.array([turn,h.cy,peak-.016])
    def bow(t):
        return (toe-crown)[0]*(t-t**3.97)*X+.021*sin(np.pi*t)*Y
    def seat(t):
        return toe+t*(crown-toe)+bow(t)
    h.beam(g,toe,crown,.241,.249,Y,OAK,55,.019,.192,bow,True,faces=6)
    rod(base,toe-.159*X-.046*Z,toe+.143*X-.046*Z,.364,.131,
        (.259,.203,.132),Y,.39)
    for sign in (-1,1):
        # A short forked head holds the ridge against side movement.
        head=crown+.115*sign*Y+.157*Z-.058*X
        h.beam(g,seat(.853)+.052*sign*Y,head,.104,.126,Y,WALNUT,19,.01,.264)
    for sign in (-1,1):
        p=centre+sign*high*Y-.568*Z
        q=centre+sign*1.218*Y+.006*Z
        h.beam(g,p,q,.117,.143,X,WALNUT,17,.013,.207,
               lambda t:-.066*sin(t*np.pi)*Z,faces=4)
        for pos in (p+.031*Z,q-.037*Z):
            stick(pins,pos-.151*X,pos+.132*X,.0134,BLEACHED,sides=15)
    for a in ((tie-foot)/(crown[2]-foot),.887,.958):
        p=seat(a)
        stick(pins,p-.166*Y,p+.18*Y,.0169,BLEACHED,sides=17)
    p=crown-.044*X+.091*Z
    stick(pins,p-.204*Y,p+.205*Y,.015,BLEACHED,sides=16)
    carriers(h,turn,tie)
    rafters(h,turn)


def carriers(h,turn,tie):
    g=stock(h,"Ridge, plates and hips")
    pegs=h.group("Frame pins")
    angles=stock(h,"End bay and wind braces")
    high=h.half-.165
    plate=tie+.159
    seat=h.top-.216
    h.beam(g,(h.x0-.17,h.cy,seat),(turn+.099,h.cy,seat+.005),
           .174,.181,Y,SMOKED,72,.015,.102,knot=True,faces=5)
    for sign in (-1,1):
        y=h.cy+sign*high
        h.beam(g,(h.x0-.13,y,plate),(h.x1-.082,y,plate),.187,.168,Y,
               WALNUT,62,.013,.172,knot=True,faces=5)
    for sign in (-1,1):
        r=h.half+.134
        p=np.array([turn+r,h.cy+sign*r,h.under(r)-.162])
        q=np.array([turn-.018,h.cy+sign*.019,h.top-.157])
        h.beam(g,p,q,.182,.211,X-sign*Y,WALNUT,41,.019,.179,
               lambda t:-.023*sin(t*np.pi)*Z,True,faces=5)
        pin=np.array([turn+high,h.cy+sign*high,plate+.033])
        stick(pegs,pin-.166*Z,pin+.177*Z,.016,BLEACHED,sides=16)
    r=h.half*.438
    z=h.under(r)-.219
    for sign in (-1,1):
        y=h.cy+sign*r
        h.beam(g,(h.x0-.19,y,z),(turn+r+.043,y,z),.153,.171,Y,
               WALNUT,67,.016,.114,knot=True,faces=4)
    y=high+.011
    end=np.array([turn+high,h.cy,plate+.009])
    h.beam(g,end-y*Y,end+y*Y,.186,.162,X,WALNUT,33,.014,.157,knot=True,faces=5)
    mid=np.array([turn+r,h.cy,z])
    h.beam(g,mid-(r+.054)*Y,mid+(r+.054)*Y,.152,.169,X,OAK,21,.014,.23,faces=4)

    # Brace the terminal fork to the inner purlins. The last paired
    # principal truss takes the opposite end of the shorter bay.
    for sign in (-1,1):
        for i,x in enumerate(h.frames[:-1]):
            towards=1 if i<2 else -1
            if i:
                p=np.array([x,h.cy+sign*(h.half-.384),tie-.62])
                q=np.array([x+towards*.83,h.cy+sign*high,tie+.135])
                h.beam(angles,p,q,.094,.109,Y,WALNUT,14,.012,.1)
                h.block(p,q,.061)
            if i in (0,2):
                p=np.array([x,h.cy+sign*(high-.086),tie+.203])
                q=np.array([x+towards*1.60,h.cy+sign*r,z])
                h.beam(angles,p,q,.097,.092,Z,WALNUT,16,.012,.16)
        a=end+1.653*sign*Y
        b=np.array([turn-.612,h.cy+sign*r,z])
        h.beam(angles,a,b,.123,.131,Z,WALNUT,23,.012,.155,faces=4)


def rafters(h,turn):
    """A jack crosses its plate and meets a hip. The common pairs meet the ridge."""
    g=stock(h,"Common and jack rafters")
    e=h.half+.247
    count=round((h.x1-h.x0-.414)/.502)
    for sign in (-1,1):
        for x in np.linspace(h.x0+.062,h.x1-.408,count+1):
            r=max(.019,x-turn)
            start=(x,h.cy+sign*e,h.under(e)-.119)
            end=(x+h.rng.uniform(-.023,.023),h.cy+sign*r,h.under(r)-.122)
            h.beam(g,start,end,.092,.113,X,WALNUT,16,.014,.116,faces=3)
    for y in np.linspace(-1.864,1.864,9):
        r=max(.012,abs(y))
        start=(turn+e,h.cy+y,h.under(e)-.119)
        end=(turn+r,h.cy+y,h.under(r)-.125)
        h.beam(g,start,end,.095,.117,Y,WALNUT,16,.016,.142,faces=3)
    g=stock(h,"End and side laths")
    for r in np.linspace(.102,e-.094,10):
        z=h.under(r)-.021
        for sign in (-1,1):
            y=h.cy+r*sign
            tube(g,(h.x0-.247,y,z),(turn+r+.012,y,z),.032,WALNUT,
                 sides=13,key=h.key(),bend=(0.,.013,-.012))
        tube(g,(turn+r,h.cy-r-.012,z),(turn+r,h.cy+r+.012,z),.032,WALNUT,
             sides=13,key=h.key(),bend=(.01,0.,-.014))


def sweep(h,rline):
    """One course passes from the south rake around both corners to the north.

    The two straight haunches carry progressively more of the turn towards
    the foot. Keep a small, real opening at the very top for the folded cap.
    """
    r=rline[None,:]
    turn=h.x1-h.half
    low=h.x0-.331
    arc=.211*r
    end=r-arc
    a=np.linspace(.0,1.,398)[:,None]
    t=np.linspace(-1.,1.,124)[:,None]
    mid=np.linspace(.0,np.pi*.5,28)[:,None]
    # Stretch only the last part of each side round the supported hip.
    fan=ramp(a,.731,1.)
    x=low+a*(turn-low)+fan*end
    y=-r+np.zeros_like(x)
    # Texture width follows the fold, with a longer course opening into
    # the turn. Reserve the true down-slope direction on the straight ends.
    rr=.612*r+.388*1.914
    run=.789*rr
    width=run+np.pi*.5*.211*rr
    su=(a-1.)*(turn-low)+(fan-1.)*1.531-2.145+fan*(2.145-width)
    cu=-run-(np.pi*.5-mid)*.211*rr
    cx=turn+end+arc*sin(mid)
    cy=-end-arc*cos(mid)
    mx=turn+r+np.zeros_like(t)
    my=t*end
    def fold(a,b,c,s=1.):
        return np.concatenate((a,b[1:],c[1:],s*b[-2::-1],s*a[-2::-1]))
    x=fold(x,cx,mx)
    y=fold(y,cy,my,-1.)
    u=fold(su,cu,t*run,-1.)
    dx=fold(np.zeros_like(a),sin(mid),np.ones_like(t))
    dy=fold(-np.ones_like(a),-cos(mid),np.zeros_like(t),-1.)
    out=dx*X+dy*Y
    length=np.hypot(np.diff(x[:,-1]),np.diff(y[:,-1]))
    axis=np.r_[.0,length.cumsum()]
    return x,y,u,out,axis


def covering(h):
    """A continuous skin turns at both corners. Fold the top and trim one gable."""
    g=h.group("Laid straw")
    key=h.key()
    e=h.half+h.spec.drip
    rline=station(.117,e,[],.047)
    x,y,across,out,axis=sweep(h,rline)
    u=np.array([1.,.948,.877,.763,.659,.521,.438,.32,.234,.132,.063,.0])[:,None,None]
    r=rline[None,None,:]
    s=axis[None,:,None]
    roll=noise(s*2.143,r*1.172,key)
    bundle=noise(s*6.84+.419*roll,r*1.35,key+1)
    stems=noise(s*23.73+.76*bundle,r*2.111,key+7)
    broken=noise(s*33.12+u*1.41,r*15.137+u*10.82,key+8)
    edge=ramp(r,e-.416,e)
    tide=noise(s*.69,r*.91,key+14)
    washed=noise(s*4.13+.31*bundle,r*1.81,key+17)
    dried=ramp(.583*tide+.451*washed-.17*stems,-.344,.519)
    rip=.018*roll+.026*bundle+.009*stems-.046*dried
    fade=ramp(np.minimum(s,axis[-1]-s),.284,0.)
    fall=.051*sin(.884*s+key)+.029*roll+.017*bundle+.007*broken
    drape=edge*(.066*u+fall)
    z=h.under(r)+.013*roll+u*(.435+rip)-edge*(.044*u+.373*fall)
    # At the rounded arris a heavier bedding sits over the diagonal hip.
    # Crest the fold a little above the eaves, with the toes still turned down.
    corner=(out[:,0]*out[:,1])**2*4.
    z+=corner[:,None]*(.034*r+.035*u)
    left=x-.021*fade*roll
    xyz=left[...,None]*X+(h.cy+y[...,None])*Y+z[...,None]*Z
    xyz+=drape[...,None]*out[:,None,:]
    lower=mix(SMOKED,[.248,.161,.083],.491+.222*stems+.075*roll)
    worn=mix(h.spec.straw,[.135,.104,.072],.21+.673*dried)
    heel=mix([.182,.113,.063],[.493,.329,.191],.28+.421*u+.147*bundle)
    tint=mix(worn,heel,ramp(u,.989,.863))
    tint=mix(lower,tint,ramp(u,.0,.373))
    gain=.887+.184*roll+.177*stems+.161*broken+.194*bundle
    gain*=1.-.186*dried-.29*edge*ramp(.847*washed+.383*tide,-.332,.413)
    dye=colour(tint,gain)
    depth=.427*(1.-u)/np.hypot(1.,h.pitch)
    uv=np.stack(((across+.009*bundle+.011*roll+.734*depth)/1.226,
                 (r*np.hypot(1.,h.pitch)+.022*roll+.032*bundle+.723*depth)/1.785),axis=-1)
    coatwork.dress(h,s,r,key,e,u,xyz,dye)
    keep=np.ones((len(axis)-1,len(rline)-1),bool)
    skin(g,xyz,dye,.015,.879,keep,True,uv)
    coatwork.tufts(h,key,axis,rline,xyz[0],dye[0])
    fringe(h,key,axis,xyz[::-1,:,-1].transpose(1,0,2),out)
    west_gable(h,key,axis,rline,xyz[0])
    cap(h)


def fringe(h,key,s,ends,out):
    """A pressed, uneven face of transverse cuts with projecting heels."""
    rng=np.random.default_rng(key+419)
    g=h.group("Cut straw")
    t=np.linspace(.0,1.,ends.shape[1])
    edge=mix(ends[:,:1],ends[:,-1:],t)
    x=s[:,None]
    lump=noise(x*7.29,t*1.13+.048*x,key+22)
    breakage=noise(x*19.723,t*6.17,key+34)
    split=noise(x*35.3,t*13.71,key+8)
    nick=noise(x*11.91,t*3.21+.471*breakage,key+38)
    tip=ramp(.519*nick-.513*breakage+.713*split,.056,.671)
    lip=(.033+.011*lump+.0075*breakage+.004*split+.016*tip)*(.51+.49*sin(np.pi*t))
    d=np.array([1.,.664,.12,-1.163])[:,None,None]
    xyz=edge+(lip*d)[...,None]*out[:,None,:]
    damp=ramp(t+.091*breakage,.617,.029)
    tone=.994+.296*lump+.266*breakage+.204*split+.189*tip-.362*damp
    base=mix(h.spec.straw,[.171,.123,.084],.553)
    dye=colour(base,tone)
    uv=np.stack(((x+.004*lump+.003*split+.624*lip*d)/.292,
                 (edge[...,2]+.004*breakage+.002*split+.866*lip*d)/
                 (.292*np.hypot(h.pitch,1.))),axis=-1)
    skin(g,xyz,dye,.013,.894,np.ones((len(x)-1,len(t)-1),bool),False,uv)
    # An actual fibre either leaves the cut edge singly or in a small
    # group. Interpolate the turned direction through both corners.
    def roots(stations,depth):
        outward=np.column_stack([np.interp(stations,s,k) for k in out.T])
        side=np.cross(outward,Z)
        return sample(s,t,xyz[0],stations,depth),outward,side
    count=round(s[-1]*17.38)
    a=rng.uniform(.035,s[-1]-.035,count)
    f=rng.uniform(.068,.918,count)
    p,d,b=roots(a,f)
    reach=np.array([-.052,.0,.051,.089])*rng.uniform(.634,1.328,(count,1))
    fall=.873*d-.956*Z+b*rng.uniform(-.374,.374,(count,1))
    path=p[:,None,:]+reach[...,None]*fall[:,None,:]
    path[:,0]-=.048*d
    path[:,2]+=.007*Z
    w=rng.uniform(.0037,.0119,count)
    coatwork._sprays(h.group("Laid straw"),colour(base,.73+.37*f),
                     path,w,w*rng.uniform(.37,.61,count),rng)
    loose=h.group("Loose straw")
    count=round(s[-1]*25.46)
    a=np.repeat(rng.uniform(.031,s[-1]-.031,count),4)
    a+=rng.uniform(-.019,.019,len(a))
    f=np.repeat(rng.uniform(.053,.926,count),4)+rng.uniform(-.044,.044,len(a))
    p,d,b=roots(a,f)
    length=np.repeat(rng.uniform(.021,.096,count),4)[:,None]*rng.uniform(.661,1.381,(len(a),1))
    q=p+length*(.653*d-.88*Z)+rng.uniform(-.017,.017,(len(a),1))*b
    for toe,end in zip(p-.049*d+.034*Z,q):
        stick(loose,toe,end,rng.uniform(.0015,.0033),colour(base,rng.uniform(.649,1.556)),
              sides=6,end=.00116)


def west_gable(h,key,s,rline,coat):
    stock=h.group("Verge stock")
    loose=h.group("Loose straw")
    rng=np.random.default_rng(key+78)
    x=h.x0-.236
    e=rline[-1]
    for sign in (-1,1):
        h.beam(stock,(x,h.cy+sign*(e-.061),h.under(e-.061)-.058),
               (x,h.cy,h.top-.059),.093,.114,X,WALNUT,21,.014,.37,faces=3)
        a=rng.uniform(.027,.094,154)
        if sign>0:
            a=s[-1]-a
        r=rng.uniform(.259,e-.331,len(a))
        p=sample(s,rline,coat,a,r)
        q=p+rng.uniform(.076,.278,(len(a),1))*(sign*Y-h.pitch*Z)
        q[:,0]=h.x0-.331-rng.uniform(.012,.069,len(a))
        for start,end in zip(p-.054*Z,q):
            stick(loose,start,end,rng.uniform(.0024,.0041),
                  colour(h.spec.straw,rng.uniform(.61,1.177)),sides=6,end=.0012)


def cap(h):
    """A low, weathered fold returning into the head of the end courses."""
    g=h.group("Ridge roll")
    key=h.key()
    turn=h.x1-h.half
    a=h.x0-.327
    b=turn+.561
    xline=station(a,b,[],.027)
    yline=station(-.527,.528,[.0],.023)
    x=xline[None,:,None]
    y=yline[None,None,:]
    depth=np.array([1.,.878,.521,.142,.0])[:,None,None]
    end=ramp(x,b-.719,b)
    hand=noise(x*2.93,y*3.59,key)
    stalk=noise(x*22.14,y*7.43,key+1)
    fine=noise(x*13.43,y*4.92,key+7)
    fold=ramp(abs(y),.315,.531)
    fall=.013*hand+.017*stalk+.021*sin(x*1.76+key)
    across=y+.027*sin(x*.886)+.012*cos(x*2.173)+fold*(.016*fine+.021*stalk)
    cut=x+end*(.014*hand+.017*stalk-.641*y*y)
    cut=cut-ramp(x,a+.118,a)*(.029*fine+.025+.018*(4.*depth*(1.-depth)))
    rise=np.sqrt(np.sqrt(y**4+np.maximum(cut-turn,.0)**4)+.0061)
    # The underside of the crown closes the narrow gap at the ridge.
    # The binding rods are partly covered by the final turn of straw.
    crest=h.top+.509+fall-h.pitch*rise-.135*ramp(rise,.291,.497)
    z=crest-(1.-depth)*(.212+.367*ramp(rise,.448,.154))
    xyz=np.stack(np.broadcast_arrays(cut,h.cy+across,z),axis=-1)
    weather=ramp(.561*hand+.394*fine-.237*stalk,-.48,.486)
    tint=mix(h.spec.straw,[.124,.096,.068],.458+.423*weather)
    dye=colour(tint,.852+.186*fine+.217*stalk+.129*hand)
    chart=np.stack(np.broadcast_arrays((x+.137*depth+.013*stalk)/1.226,
               (y*1.349+.267*depth+.017*hand)/1.785),axis=-1)
    skin(g,xyz,dye,.015,.854,np.ones((len(xline)-1,len(yline)-1),bool),False,chart)
    rods=h.group("Ridge binders")
    rng=np.random.default_rng(key+1368)
    for sign in (-1,1):
        lo=a+.074
        while lo<turn+.139:
            hi=min(turn+.329,lo+rng.uniform(.832,1.552))
            xs=np.linspace(lo,hi,23)
            offset=(.291+.041*sin(2.463*xs+sign)+.014*sin(7.381*xs))*sign
            p=sample(xline,yline,xyz[0],xs,offset)
            p[:,2]+=.005+.007*sin(xs*4.178)
            bent(rods,p,.0147,colour(WALNUT,rng.uniform(.815,1.218)))
            count=max(1,round((hi-lo)/.428))
            for centre in np.linspace(lo+.095,hi-.08,count):
                u=np.linspace(-1.,1.,13)
                xs=centre+u*.044
                y=(.291+.041*sin(2.463*xs+sign)+.014*sin(7.381*xs)+.08*u)*sign
                line=sample(xline,yline,xyz[0],xs,y)
                line[:,2]+=.032-.108*u*u
                bent(rods,line,.0084,colour(OAK,rng.uniform(.713,.974)))
            lo=hi-.039
