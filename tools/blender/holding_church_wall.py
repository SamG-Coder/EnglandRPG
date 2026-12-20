"""Pierced mass walls, individual course work and rounded apse walls."""
from dataclasses import dataclass
from math import ceil, pi

import numpy as np

from aperture_craft import colour, mix, noise, ramp
from holding_build_parts import skin, station
from holding_church_parts import X, Y, Z, ASH, BED, LIME, WASH, courses, triple


@dataclass(frozen=True)
class Eye:
    """Clear width, springing and arch rise before fitting the surround."""
    s: float
    r: float
    spring: float
    rise: float
    sill: float = -.20
    border: float = .219

    @property
    def centre(self):
        return (self.rise**2-self.r**2)/(2.*self.r)

    @property
    def span(self):
        return self.s-self.r,self.s+self.r

    @property
    def angle(self):
        return np.arctan2(self.rise,self.centre)

    def at(self,s):
        v=np.abs(s-self.s)+self.centre
        return self.spring+np.sqrt(np.maximum(0.,(self.centre+self.r)**2-v*v))

    def cover(self,z):
        """Extent of the surrounding band in a given horizontal bed."""
        if z<self.sill-.095:
            return None
        h=max(0.,z-self.spring)
        radius=self.centre+self.r+self.border*.723
        if h>=radius:
            return None
        spread=np.sqrt(radius*radius-h*h)-self.centre
        return None if spread<=.0 else (self.s-spread,self.s+spread)

    def stations(self,n):
        v=np.linspace(0.,self.angle,n+1)
        u=np.maximum(0.,(self.r+self.centre)*np.cos(v)-self.centre)
        u[-1]=0.
        return np.r_[self.s-u[:-1],self.s+u[::-1]]


class Wall:
    """S and N use local east as length. E and W use local north."""
    def __init__(self,church,side,plane,a,b,thick,top,*,foot=-.16,face=True,sheltered=False):
        self.house=church
        self.side=side
        self.axis=X if side in "NS" else Y
        self.inside=dict(S=Y,N=-Y,W=X,E=-X)[side]
        self.origin=(Y if side in "NS" else X)*plane
        self.reverse=np.cross(self.axis,self.inside)[2]<0.
        self.a,self.b=a,b
        self.thick,self.foot=thick,foot
        self.top=top if callable(top) else lambda s: np.zeros_like(s)+top
        self.face=face
        self.sheltered=sheltered
        self.salt=church.key()
        self.holes=[]
        self.stone_min=foot
        self.window_lights=()
        self.flare=[]

    def splayed(self,s,d,z):
        # The narrow jamb and ironwork stand in the outer fifth of the
        # wall. Widen the return towards the room, keeping a continuous
        # lining. The taper dies away before another opening or a roof.
        s=np.asarray(s)
        if not self.flare:
            return s
        depth=np.clip((np.asarray(d)-.211)/(self.thick-.211),0.,1.)
        free=ramp(self.top(s)-z,.016,.332)
        shift=0.
        for eye,limit in self.flare:
            distance=np.abs(s-eye.s)
            edge=np.clip((s-eye.s)/eye.r,-1.,1.)
            taper=np.clip(1.-(distance-eye.r)/limit,0.,1.)
            shift+=edge*taper*min(.472,.601*limit)*ramp(z,eye.sill-.382,eye.sill-.091)
        return s+depth*free*shift

    def p(self,s,d,z):
        s=self.splayed(s,d,z)
        return (self.origin+s[...,None]*self.axis+
                np.asarray(d)[...,None]*self.inside+np.asarray(z)[...,None]*Z)

    def barrier(self,a,b,front=-.091,back=None):
        back=self.thick+.031 if back is None else back
        if b>a:
            self.house.bounds(self.p(a,front,0.),self.p(b,back,0.))

    def wall(self,holes=()):
        self.holes=sorted(holes,key=lambda k:k.s)
        for eye in self.window_lights:
            limits=[.954,eye.s-self.a-eye.r-.013,self.b-eye.s-eye.r-.013]
            limits.extend(.49*(abs(other.s-eye.s)-other.r-eye.r)
                          for other in self.holes if other!=eye)
            limit=min(limits)
            if limit>.176:
                self.flare.append((eye,limit))
        self.lining()
        cursor=self.a
        if self.foot<1.82:
            for hole in self.holes:
                if hole.sill<.18:
                    self.barrier(cursor,hole.span[0])
                    cursor=hole.span[1]
            self.barrier(cursor,self.b)
        if self.face:
            self.stones()
        return self

    def lining(self):
        """Share the full wall grid at every jamb, sill and arch.

        A splayed reveal bends strongly just below its sill. Closing separate
        strips there leaves a wedge even when their end coordinates agree.
        Follow the sill and arch as rows of one continuous solid instead.
        """
        cursor=self.a
        stations=[]
        openings=[]
        for hole in self.holes:
            a,b=hole.span
            if a<cursor-.0001 or b>self.b+.0001:
                raise ValueError(f"intersecting opening at {self.side} {self.origin} {a} {b}")
            if a>cursor+.002:
                stations.extend(station(cursor,a,[],.347)[:-1])
            start=len(stations)
            stations.extend(hole.stations(22 if hole.r>.65 else 14)[:-1])
            openings.append((start,len(stations),hole))
            cursor=b
        stations.extend(station(cursor,self.b,[],.347) if self.b>cursor+.002 else [cursor])
        s=np.asarray(stations)
        top=self.top(s)
        bottom=np.full_like(s,self.foot)
        bands=[]
        holes=np.zeros(len(s)-1,bool)
        doors=np.zeros_like(holes)
        if openings:
            head=np.full_like(s,np.nan)
            sill=np.full_like(s,np.nan)
            for i,j,hole in openings:
                u=s[i:j+1]
                head[i:j+1]=hole.at(u)
                holes[i:j]=True
                if hole.sill>self.foot+.03:
                    sill[i:j+1]=hole.sill
                else:
                    doors[i:j]=True
                    sill[i:j+1]=.5*(self.foot+head[i:j+1])

            def row(height):
                # Carry the two edge heights across each pier in proportion
                # to the available height, including beneath a pitched roof.
                known=np.isfinite(height)
                ratio=(height[known]-self.foot)/(top[known]-self.foot)
                return self.foot+np.interp(s,s[known],ratio)*(top-self.foot)

            if np.any(holes & ~doors):
                bands.append((row(sill),doors))
            bands.append((row(head),holes))
        bands.append((top,np.zeros_like(holes)))
        rows=[bottom[:,None]]
        keep=[]
        lo=bottom
        for hi,cut in bands:
            span=hi-lo
            if np.min(span)<.016:
                raise ValueError(f"opening out of height at {self.side} {self.origin}")
            n=max(3,ceil(np.max(span)/.329))
            v=np.r_[.014,np.linspace(.044,.956,n+1),.986,1.]
            rows.append(lo[:,None]+v*span[:,None])
            keep.append(np.broadcast_to(~cut[:,None],(len(s)-1,len(v))))
            lo=hi
        h=np.concatenate(rows,axis=1)[None,:,:]
        u=s[None,:,None]
        z=.21*noise(s[None,:,None]*3.23,h*2.8,self.salt)+.48*noise(u,h,self.salt+1)
        rise=ramp(h+.157*z,1.39,.026)
        f=np.array([0.,.024,.211/self.thick,.466,.783,.975,1.] if self.flare else
                   [0.,.024,.975,1.])[:,None,None]
        # A shallow lime joint stays near the arris. The lowest bed kicks
        # out slightly where the wall broadens above the buried footing.
        tide=ramp(h+.131*z,.678,.206)
        front=-.004-.031*tide if self.face else .018
        if self.sheltered:
            front=-.016
        d=front+(self.thick-front)*f+.0036*z
        # The porous foot of a lime coat takes up ground moisture in
        # patches. Keep most of the lit wall clean and reflective.
        damp=ramp(h+.165*z,.612,.081)
        raw=mix(WASH,[.287,.204,.112],np.clip(.56*damp+.11*rise+.084*z,0.,1.))
        mortar=mix(LIME,BED,.36*rise) if self.sheltered else mix([.301,.262,.201],BED,rise)
        pigment=mix(mortar,raw,ramp(f,.14,.827)) if self.face else raw
        dye=colour(pigment,1.+.148*z)
        pts=self.p(u,d,h)
        g=self.house.group("Renders and reveals","limewash")
        skin(g,pts,dye,.012,.81,np.concatenate(keep,axis=1),self.reverse)

    def stones(self):
        # Keep the dressed beds level. In the older ranges vary the bond
        # and set some pairs of smaller ashlars one above the other.
        from holding_church_openings import TOWER_W,TOWER_E,TOWER_HALF,SOUTH_AISLE
        tower=((self.side in "EW" and self.origin[0] in (TOWER_W,TOWER_E)) or
               (self.side in "NS" and abs(self.origin[1])==TOWER_HALF))
        old_south=self.side=="S" and self.origin[1]<=SOUTH_AISLE
        rng=np.random.default_rng(331+self.salt)
        setter=np.random.default_rng(1824+self.salt)
        z=self.stone_min
        top=max(self.top(np.linspace(self.a,self.b,121)))
        blocks=[]
        course=0
        while z<top-.038:
            height=min(float(rng.uniform(.197,.298)),top-z)
            if top-z-height<.064:
                height=top-z
            centre=z+height*.5
            gaps=[]
            for hole in self.holes:
                cut=hole.cover(centre)
                if cut is not None:
                    gaps.append(cut)
            lo=self.a
            for a,b in sorted(gaps)+[(self.b,self.b)]:
                stop=min(a,self.b)
                span=stop-lo
                if span>.069:
                    n=max(1,round(span/rng.uniform(.378,.568)))
                    widths=rng.uniform(.609,1.53,n)
                    # A longer return alternates with a shorter one at
                    # exposed corners. Keep firm blocks against each jamb.
                    # Leave partial beds cut by the raking gable alone.
                    full=np.min(self.top(np.linspace(lo,stop,9)))>=z+height-.0001
                    if full and n>=3:
                        widths*=setter.uniform(.739,1.277,n)
                        widths[0]=(1.57 if course%2 else 1.066) if lo==self.a else 1.137
                        widths[-1]=(.994 if course%2 else 1.581) if stop==self.b else 1.123
                    split=-1
                    chance=.493 if tower or old_south else .304
                    if full and n>3 and height>.229 and setter.random()<chance:
                        split=int(setter.integers(1,n-2))
                        widths[split:split+2]*=.717
                    widths*=span/widths.sum()
                    offset=lo
                    for i,w in enumerate(widths):
                        if i==split:
                            width=w+widths[i+1]
                            u=offset+.5*width
                            head=min(self.top(np.asarray(offset)),
                                     self.top(np.asarray(offset+width)))
                            if width<.817 and head>z+height+.073:
                                h=height*setter.uniform(.403,.588)
                                blocks.append((u,width,z+h*.5,h))
                                blocks.append((u,width,z+(height+h)*.5,height-h))
                                offset+=width
                                continue
                            split=-1
                        if split>=0 and i==split+1:
                            continue
                        u=offset+.5*w
                        cap=float(self.top(np.asarray(u)))
                        dh=min(height,cap-z)
                        if dh>.068:
                            blocks.append((u,w,z+dh*.5,dh))
                        offset+=w
                lo=max(lo,b)
            z+=height
            course+=1
        if not blocks:
            return
        s,w,z,h=np.asarray(blocks).T
        n=len(z)
        patch=noise(s*.617,z*.891,28+self.salt)
        run=noise(s*1.806,z*.943,571+self.salt)
        reuse=ramp(.687*patch+.456*run+.497*setter.uniform(-1.,1.,n),.057,.719)
        reuse*=ramp(z,10.32,4.829) if tower else (.844 if old_south else .626)
        age=.66 if tower else (.571 if old_south else .408)
        drift=.016*np.sin(s*.496+self.salt)+.009*noise(s*.983,z*.421,self.salt)
        z+=drift
        tide=ramp(z+.216*run,.821,.146)
        d=.069-.019*tide+rng.uniform(-.018,.009,n)-.013*reuse
        if self.sheltered:
            # The pointed bed of the crossing wall is only a few
            # millimetres behind the stones, including at floor level.
            d=.068+.005*run+.0017*sin_band(s,z,self.salt)
            tide=0.
        corners=self.p(s,d,z)
        angle=.0078*np.cos(.496*s+self.salt)+setter.uniform(-.007,.007,n)
        joint=setter.uniform(.0031,.0073,n)+.0024*reuse
        edge=np.maximum(.37*w,.5*w-joint)
        u=self.p(s+edge,d,z+angle*edge)-corners
        v=self.p(s,d+.099+.017*tide,z)-corners
        t=np.maximum(.386*h,.5*h-joint*.83)[:,None]*Z
        if self.reverse:
            u=-u
        salt=rng.uniform(-.189,.194,n)
        repair=ramp(patch+.306*noise(s*.964,z*1.625,self.salt),.238,.629)
        hues=mix(ASH,[.467,.425,.365],.258+.243*sin_band(s,z,self.salt)+salt)
        if self.sheltered:
            # Work from neighbouring beds in the same quarry. Indoor
            # masonry has no rain streaks, moss or splash weathering.
            buff=.49+.37*patch+.23*run+.63*salt
            stone=mix([.434,.394,.338],[.597,.464,.323],np.clip(buff,0.,1.))
            stone=mix(stone,[.314,.231,.162],.23*ramp(z+.32*patch,.83,.15))
            courses(self.house.group("Coursed stone"),corners,u,v,t,stone,rng)
            return
        ash=mix(hues,[.338,.204,.119],(rng.random(n)<.109)*.731)
        ash=mix(ash,[.218,.169,.131],.573*reuse)
        ash=mix(ash,[.491,.427,.339],.493*repair)
        # Local splash and mineral staining interrupt several beds. Small
        # areas of better sheltered masonry survive alongside recent repairs.
        streak=ramp(noise(s*3.2+.318*patch,z*.371,self.salt+1)+.34*run,.162,.704)
        damp=ramp(z+.582*patch+.334*run,1.479,.126)
        crown=ramp(self.top(s)-z+.26*run,.781,.046)
        streak*=.437+.563*ramp(patch,-.608,.611)
        sill=np.zeros(n)
        for light in self.holes:
            if light.sill<.29:
                continue
            dist=abs(abs(s-light.s)-light.r-.115)
            sill=np.maximum(sill,ramp(dist,.419,.037)*ramp(light.sill-z,-.04,.191)*
                            ramp(light.sill-z,1.857,.217))
        stain=np.clip(.416*streak+.449*damp+.537*sill+.267*crown+.122*reuse,0.,.81)
        ash=mix(ash,[.124,.101,.067],stain*(1.-.233*repair))
        lime=ramp(.72*run-.268*patch+.316*salt,.217,.69)
        ash=mix(ash,[.178,.174,.084],.57*lime*damp)
        courses(self.house.group("Coursed stone"),corners,u,v,t,ash,rng,age)


def sin_band(s,z,key):
    return .7*np.sin(s*.88+key*.58)+.41*np.cos(z*4.38+key*.78)


class Apse(Wall):
    """Arc length from the centre of the east face. Positive towards north."""
    def __init__(self,church,x,radius,thick,top):
        super().__init__(church,'E',x,-radius*pi*.5,radius*pi*.5,thick,top)
        self.r=radius
        self.x=x

    def p(self,s,d,z):
        a=self.splayed(s,d,z)/self.r
        return triple(self.x+(self.r-d)*np.cos(a),(self.r-d)*np.sin(a),z)

    def barrier(self,a,b,front=-.091,back=None):
        back=self.thick+.031 if back is None else back
        u=np.linspace(a,b,max(2,ceil((b-a)/.35)+1))
        for x,y in zip(u,u[1:]):
            p=self.p(np.array([x,y,x,y]),np.array([front,front,back,back]),0.)
            self.house.bounds(p.min(axis=0),p.max(axis=0))
