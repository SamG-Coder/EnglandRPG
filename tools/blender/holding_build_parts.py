"""Parts for the Wharram holding hypothesis. All measurements in metres."""
from math import ceil

import numpy as np

from aperture_craft import Group, TAU, basis, colour, cos, mix, noise, ramp, section, sin, timber, tube

X, Y, Z = np.eye(3)
WALNUT = (.148, .083, .044)  # pigment only
OAK = (.213, .134, .078)
SMOKED = (.085, .048, .026)
BLEACHED = (.252, .174, .113)
IRON = (.057, .042, .033)
STRAW = (.312, .208, .113)
COARSE = 1.                  # how much larger the steps are in places of which fewer corners are asked


def fewer(n):
    """How many of the small pieces there are where fewer corners are asked."""
    return n if COARSE == 1. else max(4, round(n/COARSE))


def round_of(n):
    """Of how many sides a round piece is."""
    return n if COARSE == 1. else max(3, n//2)


def stick(g, p, q, r, tint, *, end=None, sides=9, gloss=.012, rough=.69):
    """Round pins, rods and individual exposed culms."""
    p,q=np.asarray(p),np.asarray(q)
    length,_,a,b=basis(q-p)
    sides=round_of(max(sides,6 if r<.006 else 12))
    phi=np.arange(sides)[:,None]*(TAU/sides)
    circle=a*cos(phi)+b*sin(phi)
    if r<.006:
        t=np.array([0.,.585,1.])[:,None]
        trim=np.array([.86,1.,.92])[:,None]
    else:
        c=min(.19,r*.23/length)
        t=np.array([0.,c*.26,c,.49,1.-c,1.-c*.26,1.])[:,None]
        trim=np.array([.846,.943,.999,1.,.999,.943,.846])[:,None]
        if COARSE>1.:
            t,trim=t[[0,2,4,6]],trim[[0,2,4,6]]
    radius=(r+t*((r if end is None else end)-r))*trim
    xyz=p+t[...,None]*(q-p)+radius[...,None]*circle
    g.grid(xyz,tint,gloss,rough,around=True,caps=True)


def rod(g, p, q, w, h, tint, axis=None, bevel=.16, gloss=.014, rough=.71):
    """Dress the smaller arrises, including the cut end of a strap."""
    p,q=np.asarray(p),np.asarray(q)
    length,_,a,b=basis(q-p,axis)
    radius=.5*min(w,h)*bevel
    uv=section(w,h,radius,2,2,segments=3)
    shape=uv[:,:1]*a+uv[:,1:]*b
    e=min(radius/length,.084)
    t=np.array([0.,e,.46,1.-e,1.])[:,None,None]
    fillet=np.array([.954,1.,1.,1.,.954])[:,None,None]
    xyz=p+t*(q-p)+fillet*shape
    g.grid(xyz,tint,gloss,rough,around=True,caps=True)


def station(a,b,cuts,step,lip=.017):
    """Force grid lines to the arrises so no triangle bridges an opening."""
    knots=np.unique(np.r_[a,b,np.asarray(cuts,float)])
    if knots[0]<a-1.e-6 or knots[-1]>b+1.e-6:
        raise ValueError("cut outside panel")
    running=[a]
    for l,r in zip(knots,knots[1:]):
        if r-l<1.e-4:
            continue
        n=max(1,ceil((r-l)/(step*COARSE)))
        if r-l>lip*3:
            running.extend(np.linspace(l+lip,r-lip,n+1))
        running.append(r)
    return np.asarray(running)


def skin(g,xyz,rgb,gloss,rough,keep,reverse=False,uv=None):
    """A continuous solid, including cheek returns around every cut-out.

    The first grid is the front face, the last grid the back. Only the
    free perimeter requires intermediate depth samples. Interior grid
    vertices outside the sheet are removed before the mesh is allocated.
    """
    layers,m,n,_=xyz.shape
    order=np.arange(m*n,dtype=int).reshape(m,n)
    first=np.stack((order[:-1,:-1],order[1:,:-1],order[1:,1:],order[:-1,1:]),axis=-1)
    surrounded=np.pad(keep,1,constant_values=False)
    neighbors=np.stack((surrounded[1:-1,:-2],surrounded[2:,1:-1],
                        surrounded[1:-1,2:],surrounded[:-2,1:-1]),axis=-1)
    boundary=keep[:,:,None]&~neighbors
    p=first[boundary]
    q=np.roll(first,-1,axis=-1)[boundary]
    add=m*n*np.arange(layers-1)[:,None]
    loop=np.stack([q+add,p+add,p+add+m*n,q+add+m*n],axis=-1).reshape(-1,4)
    front=first[keep]
    back=front[:,::-1]+(layers-1)*m*n
    faces=np.concatenate([front,back,loop])
    if reverse:
        faces=faces[:,::-1]
    alive=np.zeros(layers*m*n,bool)
    alive[faces]=True
    new=np.cumsum(alive,dtype=np.int32)-1
    g.faces.append(new[faces]+g.first)
    g.points.append(xyz.reshape(-1,3)[alive])
    attr=np.empty((layers,m,n,5),np.float32)
    attr[...,:3]=np.clip(rgb,.005,.88)
    attr[...,3]=np.clip(gloss,0.,.95)
    attr[...,4]=np.clip(rough,.13,.94)
    g.colours.append(attr.reshape(-1,5)[alive])
    if uv is not None:
        g.layout.append((g.first,np.broadcast_to(uv,(layers,m,n,2)).reshape(-1,2)[alive]))
    g.first+=int(alive.sum())


# A UV chart is kept beside each procedural island until bench.export()
# has emitted the point-domain records. No Blender loop-vertex duplication.
SKINS={}
ENDS={}
WOOD={"Paired crucks and ties","Rafters and purlins","Door and window linings",
      "Riven shutters","Hung leaves","Ridge binders","Revealed weave",
      "Verge stock","Smoke eye","Frame pins"}
COVERS={"Laid straw","Ridge roll"}
STONE={"Chalk core","Course work","Pad stones"}


class Piece(Group):
    def __init__(self,name,label):
        super().__init__(name+" | "+label)
        self.layout=[]
        self.ends=[]
        self.kind=('timber' if label in WOOD else 'straw' if label in COVERS else
                   'chalk' if label in STONE else 'plaster' if label=='Daub and washes' else
                   'straw' if label=='Loose straw' else 'stubble' if label=='Cut straw' else
                   'iron' if label=='Straps and bearings' else
                   'slate' if label=='Smoke cover' else None)
        self.label=label

    def grid(self,xyz,*args,**kwargs):
        xyz=np.asarray(xyz)
        start=self.first
        super().grid(xyz,*args,**kwargs)
        if self.kind!='timber':
            return self
        # Section arc length keeps knots and split fibres at the correct
        # scale over each arris, even along a curved or tapering member.
        from holding_yard_surface import chart as fibre
        mid=xyz.mean(axis=1)
        delta=mid[-1]-mid[0]
        if np.linalg.norm(delta)<1.e-7:
            raise ValueError("missing wood axis")
        chart=fibre(xyz,kwargs.get('around',False),timber=True)/np.array([.497,1.54])
        if kwargs.get("caps"):
            count=xyz.shape[1]
            # A solid stays manifold in Blender. On export each end gets
            # an independent chart and a sharp edge at the final cut.
            self.ends.extend([(start,self.first-2,count),
                              (self.first-2-count,self.first-1,count)])
            chart=np.vstack((chart,chart[:count].mean(0),chart[-count:].mean(0)))
        self.layout.append((start,chart))
        return self

    def object(self):
        obj=super().object()
        if self.ends:
            ENDS[obj.name]=self.ends
        return obj

    def remember(self):
        if self.kind is None:
            return
        if self.kind in ('chalk','iron','slate') or self.label=='Loose straw':
            xyz=np.concatenate(self.points)
            from holding_build_maps import SPEC
            scale=1.61 if self.kind=='straw' else SPEC[self.kind][2:4]
            u=xyz@np.array([.917,.824,.194])
            v=xyz@np.array([-.138,.254,.962])
            self.layout=[(0,np.stack((u,v),axis=1)/scale)]
        cursor=0
        for first,uv in self.layout:
            if first!=cursor:
                raise ValueError("incomplete material range "+self.name)
            cursor+=len(uv)
        if cursor!=self.first:
            raise ValueError("chart length mismatch "+self.name)
        SKINS[self.name]=(self.kind,np.concatenate([p[1] for p in self.layout]).astype("f"),
                          np.concatenate(self.points).astype("f"))


class Parts:
    def __init__(self, ground, spec):
        self.ground, self.spec = ground, spec
        self.x0, self.y0, self.x1, self.y1 = spec.bounds
        self.half = .5*(self.y1-self.y0)
        self.cy = (self.y0+self.y1)*.5
        self.z = spec.z
        self.barn = spec.barn
        self.pitch = spec.pitch
        self.top = self.z+spec.spring+self.half*self.pitch
        self.frames = spec.frames
        self.rng = np.random.default_rng(spec.seed)
        self.collisions = []
        self.groups = {}

    def group(self, label):
        if label not in self.groups:
            self.groups[label] = Piece(self.spec.name,label)
        return self.groups[label]

    def key(self):
        return int(self.rng.integers(1, 10000))

    def finish(self):
        for g in self.groups.values():
            if g.first:
                g.remember()
                obj = g.object()
                obj['holding_structure'] = self.spec.name
                obj['holding_material'] = g.kind or 'unassigned'
        return self.collisions

    def block(self, a, b, margin=0.):
        lo, hi = np.minimum(a, b)[:2], np.maximum(a, b)[:2]
        self.collisions.append([float(k) for k in np.r_[lo-margin, hi+margin]])

    def beam(self, g, p, q, w, h, axis, tint=OAK, cuts=12, bevel=.012, weather=.26,
             bend=None, knot=False, stain=False, faces=3):
        tint = colour(tint, self.rng.uniform(.79, 1.14))
        timber(g, p, q, w, h, self.key(), udir=axis, bevel=bevel,
               cuts=(max(6,round(cuts*1.21/COARSE)),max(3,faces+1),max(2,faces)) if COARSE==1. else
                    (max(4,round(cuts/COARSE)),1,1),
               tint=tint,weather=weather,wander=min(.005,min(w,h)*.034),
               knot=knot,outside=stain,crook=bend,segments=3 if COARSE==1. else 2)

    def under(self, radial):
        return self.top-self.pitch*radial


class Wall:
    """Coordinates along each wall, positive inwards and up from the floor."""
    def __init__(self, home, side):
        self.h, self.side = home, side
        self.long = side in 'NS'
        self.t = X if self.long else Y
        self.d = dict(N=-Y, S=Y, E=-X, W=X)[side]
        self.reverse = np.cross(self.t, self.d)[2] < 0.
        if self.long:
            self.a, self.b = home.x0+.053, home.x1-.053
            self.origin = np.array([0., home.y0 if side=='S' else home.y1, home.z])
        else:
            self.a, self.b = home.y0, home.y1
            self.origin = np.array([home.x1 if side=='E' else home.x0, 0., home.z])
        self.holes = sorted(home.spec.holes.get(side, ()), key=lambda item: item[1])

    def p(self, u, v, z):
        return (self.origin+np.asarray(u)[..., None]*self.t+
                np.asarray(v)[..., None]*self.d+np.asarray(z)[..., None]*Z)

    def plaster(self):
        """Wrap the jambs and gable with one rippled sheet per elevation."""
        h=self.h
        g=h.group("Daub and washes")
        key=h.key()
        study=h.spec.name in ("H01 House","H01 Barn","E1 House")
        close=(h.spec.name,self.side) in {("H01 House","S"),("H01 House","E"),
                                          ("H01 Barn","N"),("E1 House","N")}
        step=.043 if close else .046
        tangent=[]
        levels=[]
        openings=[]
        for kind,a,b,lo,hi in self.holes:
            e=a-.087,b+.087,max(.337,lo-.072),hi+.091
            tangent.extend(e[:2])
            levels.extend(e[2:])
            openings.append(e)
        under_hip=self.side=='E' and getattr(h.spec,'end_hip',False)
        gable=not self.long and not under_hip
        if gable:
            tangent.append(h.cy)
        # Keep the lower edge of the triangular part below both eaves.
        top=h.spec.spring+(-.176 if gable else .094)
        grid_u=station(self.a,self.b,tangent,step)
        grid_v=station(.337,top,levels,step)
        if gable:
            last=max(5,round(h.half*h.pitch/(1.25*step)))
            grid_v=np.r_[grid_v,top+np.linspace(.014,1.,last)]
        s=grid_u[None,:,None]
        r=grid_v[None,None,:]
        u=.5*(grid_u[:-1]+grid_u[1:])[:,None]
        v=.5*(grid_v[:-1]+grid_v[1:])[None,:]
        keep=np.ones((u.size,v.size),bool)
        for a,b,lo,hi in openings:
            keep &= ~((u>a)&(u<b)&(v>lo)&(v<hi))
        z=r+0.*s
        if gable:
            z=np.where(r>top,top+(r-top)*(h.under(abs(s-h.cy))-h.z+.055-top),r)
        w=noise(s*1.43,z*1.52,key)
        cloud=noise(s*3.9+.27*w,z*3.8,key+2)
        dust=noise(s*13.2,z*11.6+.4*cloud,key+3)
        grime=noise(s*2.18,z*1.27,key+4)
        curtain=noise(s*7.8,z*.60,key+5)
        # Slightly rounded plaster returns. A piece of returning wall hides
        # every end on the long elevations.
        margin=np.minimum(s-self.a,self.b-s)
        rounded=ramp(margin,.116,.016)
        depth=np.array([0.,.041,.961,1.])[:,None,None]
        face=.019*w+.011*cloud+.004*dust+.009*curtain
        d=.006+.268*depth+(2.*depth-1.)*face
        if not self.long:
            s=s+np.where(s>h.cy,-1.,1.)*(.018+.024*depth)*rounded
            d=d+.022*rounded
        exposed=wear(self,s,z,cloud,dust)
        d+=.109*exposed*(1.-depth)
        drip=ramp(z+.137*cloud+.156*w+.061*curtain,.949,.26)
        bleed=ramp(z+.069*cloud+.074*curtain,1.87,2.35)
        smoke=depth*ramp(z+.16*grime,1.60,3.22)
        if h.barn:
            smoke*=.12
        fill=ramp(.47*grime+.45*cloud+.25*dust,.274,.535)
        wash=mix(h.spec.wash,[.605,.526,.414],.66*fill)
        wash=mix(wash,[.158,.121,.077],.78*drip+.25*bleed*(1.-depth))
        wash=mix(wash,[.068,.037,.018],smoke*.857)
        wash=mix(wash,[.169,.103,.064],.88*exposed*(1.-depth))
        # Moisture darkens the lower clay and soil is carried up by feet.
        mark=ramp(z+.17*grime+.12*curtain+.063*dust,.79,.318)
        wash=mix(wash,[.144,.089,.051],mark*.59*(1.-depth))
        if h.spec.patch and self.side==h.spec.patch[0]:
            # An overlapping margin of fresh daub, still marked by stroking
            # and carried a little beyond the broken earlier coat.
            _,x,y,a,b=h.spec.patch
            rr=abs((s-x+.144*cloud+.084*w)/a)**3+abs((z-y+.114*grime+.077*cloud)/b)**3
            renewal=ramp(rr+.319*dust,1.303,.857)*(1.-depth)
            tool=noise(s*3.721+cloud,z*29.6+.77*w,key+67)
            d-=(.015+.004*tool)*renewal
            wash=mix(wash,colour(h.spec.wash,1.14+.136*tool+.074*cloud),
                     (.756-.221*mark)*renewal)
        if study:
            from holding_build_daub import surface
            d,wash=surface(self,s,z,depth,d,wash,exposed,key)
            modulation=1.+.108*w+.063*cloud+.052*dust+.042*curtain
        else:
            modulation=1.+.094*w+.099*cloud+.108*dust+.108*curtain
        if under_hip:
            # Turn the inner plaster round the blade as it rises off the pad.
            # Leave the outer face continuous against driven rain.
            t=ramp((z-.315)/(h.top-h.z-.621),0.,1.)
            offset=s-h.cy-.021*sin(np.pi*t)
            cheek=ramp(abs(offset),.183,.092)*ramp(depth,.20,.88)
            d+=cheek*(.187*depth+.006*w-d)
        rgb=colour(wash,modulation)
        xyz=self.p(s,d,z)
        # Offset and angle every coat. The low, slow displacement breaks
        # repeated drying cracks without changing the scale of straw grit.
        # Carry both coordinates around the full thickness of each reveal.
        a=key*.38917
        u=s+.71*d+.081*noise(s*.632,z*.73,key+12)+.022*w
        v=z+.69*d+.087*noise(s*.54,z*.67,key+19)+.039*grime
        uv=np.stack(np.broadcast_arrays((cos(a)*u-sin(a)*v)/2.64+(key*.67)%1.,
                                        (sin(a)*u+cos(a)*v)/2.64+(key*.313)%1.),axis=-1)
        skin(g,xyz,rgb,.009,.817+.057*dust,keep,self.reverse,uv)

    def build(self):
        h = self.h
        from holding_build_stone import masonry
        self.plaster()
        lattice(self)
        cursor=first=self.a
        for kind,a,b,lo,hi in self.holes:
            if lo<.15:
                masonry(self,first,a-.119)
                h.block(self.p(cursor,-.035,0.), self.p(a,.325,0.))
                cursor=b
                first=b+.119
        masonry(self,first,self.b)
        h.block(self.p(cursor,-.035,0.), self.p(self.b,.325,0.))


def wear(w,s,z,cloud,dust):
    """A worn patch of daub. Inside the return the wattle is still sound."""
    h=w.h
    patch=h.spec.spall
    if not patch or w.side!=patch[0]:
        return 0.
    _,x,y,a,b=patch
    rr=((s-x+.061*cloud)/a)**2+((z-y+.051*cloud+.039*dust)/b)**2
    return ramp(rr+.35*cloud+.34*dust,1.25,.48)


def lattice(w):
    """Rods disappear into sound plaster at both margins of the hollow."""
    h=w.h
    patch=h.spec.spall
    if not patch or w.side!=patch[0]:
        return
    _,x,y,a,b=patch
    g=h.group("Revealed weave")
    rng=np.random.default_rng(h.spec.seed+39)
    inc=.148
    n=int(np.ceil(1.37*a/inc))
    for i in range(-n,n+1):
        u=x+inc*i
        stick(g,w.p(u,.057,y-b-.091),w.p(u+.005,.054,y+b+.074),.0149,
              colour(WALNUT,rng.uniform(.68,1.02)),end=.0122)
    for index,v in enumerate(np.arange(y-b-.042,y+b+.056,.026)):
        key=index*.91+x
        u=np.linspace(-n*inc,n*inc,14*n+1)
        # Compress the woven rods against alternate sides of the stakes.
        # Include all bearing stations, even those hidden by sound daub.
        depth=.0555+.0211*cos(u*(np.pi/inc)+np.pi*index)
        z=v+.0033*sin(31*u+key)+.004*sin(7.2*u)
        p=w.p(u+x,depth,z)
        tangent=np.gradient(p,axis=0)
        tangent/=np.linalg.norm(tangent,axis=1,keepdims=True)
        out=np.cross(tangent,Z)
        out/=np.linalg.norm(out,axis=1,keepdims=True)
        phi=np.arange(12)[:,None]*(np.pi/6.)
        radius=rng.uniform(.0088,.0125)
        curve=p[:,None,:]+radius*(Z*cos(phi)+out[:,None,:]*sin(phi))
        g.grid(curve,colour(OAK,rng.uniform(.72,1.37)),.018,.815,around=True,caps=True)
