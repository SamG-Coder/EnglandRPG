"""E1 broken plinth and spliced sills, pivot thresholds and screened passage."""
import numpy as np

from holding_build_parts import (X,Y,Z,OAK,WALNUT,BLEACHED,SMOKED,Wall,rod,
                                 stick,skin,lattice,colour,mix,noise,ramp)
from holding_build_frame import opening,plank
from holding_oven_stone import facing
from holding_yard_surface import STONE,EARTH


def base(w,a,b,height):
    """Raise the most exposed return and the downhill bed of the wall."""
    h=w.h
    p=w.p(a,.132,.0)
    q=w.p(b,.132,.0)
    side=np.cross(Z,w.t)
    body=h.craft("Packed earth",EARTH)
    stone=h.craft("Raised chalk beds",STONE)
    depth=.397 if height>.591 else .373
    level=Z*(height*.5-.071)
    rod(body,p+level,q+level,depth-.053,height+.109,[.162,.128,.084],side,.114)
    hue=np.array([.934,.927,.873]) if w.side!="N" else np.array([1.,.976,.953])
    facing(stone,h.rng,p,b-a,depth,w.t,side,-.131,height,hue,.251)
    # Occasional dark, hard blocks below high bearing loads. In the road
    # wall one end of the horizontal sill has been cut back and renewed.
    g=h.stock("Spliced sill","Door and window linings")
    i=h.stock("Reused stone","Pad stones")
    pins=h.group("Frame pins")
    old=w.side=="N" and a<-.1
    for u in ((a+.26,b-.33) if b-a>1.84 else ((a+b)*.5,)):
        point=w.p(u,.117,height-.097)
        rod(i,point-w.t*.184,point+w.t*.184,depth+.013,.181,[.262,.169,.091],
            w.d,.391)
    def timber(u,v,z,tint,d):
        p=w.p(u,.128,z)
        q=w.p(v,.128,z)
        h.beam(g,p,q,.349,d,w.d,tint,max(13,int((v-u)*6)),.013,.388,
               knot=True,stain=True,faces=5)
    if old:
        joint=b-.86
        timber(a,joint-.319,height+.055,WALNUT,.163)
        timber(joint+.316,b,height+.054,OAK,.17)
        timber(joint-.336,joint+.329,height+.096,WALNUT,.081)
        timber(joint-.338,joint+.331,height+.009,OAK,.094)
        for off in (-.193,.161):
            p=w.p(joint+off,.073,height+.046)
            stick(pins,p-Z*.109,p+Z*.106,.0195,BLEACHED,end=.0176,sides=16)
            p=w.p(joint+off,.0,height+.083)
            stick(pins,p-w.d*.066,p+w.d*.103,.0166,BLEACHED,sides=16)
    else:
        timber(a,b,height+.047,OAK if w.side=="E" else WALNUT,.162)


def pivot(w,a,b,hi):
    """An open boarded door on a wooden heel between a pad and a lintel."""
    h=w.h
    lining=h.group("Door and window linings")
    pad=h.group("Pad stones")
    pins=h.group("Frame pins")
    front=w.side=="N"
    for pos in (a-.062,b+.062):
        h.beam(lining,w.p(pos,.136,.003),w.p(pos,.136,hi+.123),.129,.333,
               w.t,WALNUT,29,.014,.279,knot=True,stain=True,faces=6)
        for z in (.176,hi+.083):
            p=w.p(pos,.136,z)
            stick(pins,p-.192*w.d,p+.181*w.d,.0147,BLEACHED,end=.0132,sides=17)
    h.beam(lining,w.p(a-.243,.135,hi+.079),w.p(b+.211,.135,hi+.079),
           .397,.168,w.d,OAK,24,.017,.321,knot=True,stain=True,faces=6)
    h.beam(lining,w.p(a-.19,.137,-.026),w.p(b+.193,.137,-.026),
           .382,.106,w.d,BLEACHED,24,.012,.527,knot=True,stain=True,faces=6)
    entry=a-.053 if front else b+.052
    d=.319 if front else -.033
    axis=w.p(entry,d,.071)
    along=w.d if front else -w.d
    centre=w.p(entry,d,.016)
    rod(pad,centre-.144*w.d,centre+.153*w.d,.245,.095,[.279,.219,.147],
        w.t,.535)
    # The top of the heel is captured through the wider overhanging block.
    p=w.p(entry,d,hi+.032)
    rod(lining,p-.132*w.t,p+.174*w.t,.226,.096,OAK,w.d,.317)
    length=b-a+.043
    plank(h,axis,along,length,hi-.096,False,-1 if front else 1,"door")
    # A swaged section on the lower leg of the staple bears on the
    # inside of the drop ring. Model actual contact even at rest.
    n=np.cross(Z,along)
    bearing=axis+along*(length-.161)+Z*(.49*(hi-.096)+.026)-n*.07
    stick(h.group("Straps and bearings"),bearing-.011*n,bearing+.013*n,
          .00982,[.067,.05,.033],end=.00957,sides=19,gloss=.253,rough=.391)
    h.block(axis,axis+length*along,.084)
    # The upright stop is recessed on the closing side of the return.
    pos=b-.008 if front else a+.008
    d=.237 if front else .041
    rod(lining,w.p(pos,d,.026),w.p(pos,d,hi),.039,.046,SMOKED,w.t,.391)


def exterior(h):
    for side in "SENW":
        w=Wall(h,side)
        # A hip closes the south-west end at eave level. Only the opposite
        # return has a tall gable continuing up to the crown.
        if side=="W":
            w.long=True
        w.plaster()
        lattice(w)
        cursor=first=w.a
        for kind,a,b,lo,hi in w.holes:
            if lo>.15:
                opening(w,kind,a,b,lo,hi)
            else:
                pivot(w,a,b,hi)
                base(w,first,a-.119,.487 if side=="N" else .716)
                h.block(w.p(cursor,-.063,.0),w.p(a,.347,.0))
                first=b+.119
                cursor=b
        height={"S":.657,"W":.708,"N":.382,"E":.431}[side]
        base(w,first,w.b,height)
        h.block(w.p(cursor,-.063,.0),w.p(w.b,.347,.0))


def screen(h):
    """A low daub partition on a timber sill with an offset hall opening."""
    frame=h.stock("Screen frame","Paired crucks and ties")
    face=h.stock("Screen infill","Daub and washes")
    pins=h.group("Frame pins")
    x=h.frames[1]
    h.beam(frame,(x,-2.051,2.142),(x,2.059,2.142),.173,.153,X,OAK,25,.012,.223,
           knot=True,faces=5)
    for j,(l,r) in enumerate(((-2.018,.049),(1.302,2.012))):
        h.block((x-.089,l),(x+.089,r))
        for v in (l+.056,r-.056):
            p=x*X+v*Y
            h.beam(frame,p-.037*Z,p+2.173*Z,.148,.116,X,WALNUT,26,.011,.211,
                   knot=True,faces=4)
            for z in (.161,2.099):
                at=p+z*Z
                stick(pins,at-.09*X,at+.086*X,.012,BLEACHED,sides=15)
        for level in (.083,1.79):
            p=x*X+level*Z
            h.beam(frame,p+l*Y,p+r*Y,.131,.122,X,OAK,16,.011,.179,knot=True)
        # Break the longer expanse of daub with a single set-in stud.
        if j==0:
            p=x*X-.981*Y
            h.beam(frame,p+.087*Z,p+1.782*Z,.139,.092,X,SMOKED,17,.012,.16)
        u=np.linspace(l+.086,r-.084,max(21,round((r-l)/.033)))[None,:,None]
        z=np.linspace(.051,1.78,53)[None,None,:]
        d=np.array([-.055,-.048,.043,.056])[:,None,None]
        patch=noise(u*5.68,z*3.63,754)
        grit=noise(u*22.7,z*19.1,233)
        spread=d*(1.+.144*patch+.079*grit)
        xyz=(x+spread)[...,None]*X+u[...,None]*Y+z[...,None]*Z
        smoke=ramp(z+.191*patch+.14*grit,.811,1.987)
        wash=mix([.317,.256,.167],[.129,.086,.051],.73*smoke)
        uv=np.stack(np.broadcast_arrays(u+.621*d,z+.433*d),axis=-1)/2.64
        keep=np.ones((u.size-1,z.size-1),bool)
        skin(face,xyz,colour(wash,1.+.122*patch+.159*grit),.012,.857,keep,True,uv)
        # A short open panel passes a little light at the top of the
        # store partition, beneath the tie and clear of the entrance.
        for v in np.linspace(l+.151,r-.15,max(4,round((r-l)/.123))):
            p=x*X+v*Y
            stick(frame,p+1.808*Z,p+2.127*Z,.022,WALNUT,end=.018,sides=15)
