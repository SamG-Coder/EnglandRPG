"""Analytic building materials for the native path tracer.

Retain the large-scale geometry and point-domain colour from BlenderCLI.
Each tile adds periodic millimetre relief, pigment and roughness only. The
normal follows the same surface as the pigment. No light is stored here.
"""
from hashlib import sha256
from pathlib import Path
import struct

import numpy as np


# width, height, metres U/V, seed and retained proportion of vertex albedo
SPEC={
    'plaster':(1024,1024,2.64,2.64,781,.903),
    'straw':(768,1024,1.226,1.785,982,.816),
    'timber':(512,1024,.497,1.54,728,.853),
    'chalk':(512,512,.93,.93,319,.819),
    'iron':(384,384,.192,.192,678,.92),
    'slate':(384,384,.575,.575,479,.903),
}


def smooth(v):
    t=np.clip(v,0.,1.)
    return t*t*(3.-2.*t)


class Field:
    """A toroidal tile sampled at pixel centres."""
    def __init__(self,name,table=SPEC):
        w,h,dx,dy,seed,_=table[name]
        self.w,self.h=w,h
        self.pitch=(dx/w,dy/h)
        self.u=(np.arange(w,dtype='f')[None,:]+.5)/w
        self.v=(np.arange(h,dtype='f')[:,None]+.5)/h
        self.rng=np.random.default_rng(seed)

    def __call__(self,width,height=None,du=0.,dv=0.):
        height=height or width
        field=self.rng.uniform(-1.,1.,(height,width)).astype('f')
        x=(self.u+du)*width
        y=(self.v+dv)*height
        i=np.floor(x).astype('i')
        j=np.floor(y).astype('i')
        tx=smooth(x-i.astype('f'))
        ty=smooth(y-j.astype('f'))
        a,b=i%width,(i+1)%width
        c,d=j%height,(j+1)%height
        lo=field[c,a]*(1.-tx)+field[c,b]*tx
        hi=field[d,a]*(1.-tx)+field[d,b]*tx
        return lo*(1.-ty)+hi*ty

    def cuts(self,num,radius,length):
        """Scattered short split straw or angular stones crossing a tile boundary."""
        a=np.zeros((self.h,self.w),'f')
        d=int(radius+length+1.)
        offsets=np.arange(-d,d+1)
        rng=self.rng
        for start in range(0,num,256):
            m=min(256,num-start)
            shape=(m,1,1)
            def vary(lo,hi):
                return rng.uniform(lo,hi,shape).astype('f')
            x=rng.integers(0,self.w,shape)
            y=rng.integers(0,self.h,shape)
            tx=offsets[None,None,:]+vary(-.48,.48)
            ty=offsets[None,:,None]+vary(-.48,.48)
            angle=vary(0.,np.pi)
            c,s=np.cos(angle),np.sin(angle)
            along=np.maximum(0.,abs(tx*c+ty*s)-vary(.24,1.)*length)
            across=-s*tx+c*ty
            depth=np.sqrt(along*along+across*across)/vary(.73*radius,radius)
            marks=smooth((1.3-depth)*1.7)*vary(.38,1.)
            np.maximum.at(a,((y+offsets[None,:,None])%self.h,
                             (x+offsets[None,None,:])%self.w),marks.astype('f'))
        return a


def plaster(f):
    mud=f(12,16)
    palm=f(39,30)
    scrape=f(73,128)
    grog=f(223,256)
    grit=f(521,540)
    sand=f(943,972)
    lime=f.cuts(7000,1.24,1.27)
    stalk=f.cuts(1360,.83,8.4)
    # Interrupted, wandering drying checks follow the clay-rich islands.
    drift=.009*palm+.0037*scrape+.001*grog
    line=f(13,9,drift,-.017*mud+.0037*scrape)
    crack=smooth((.014-abs(line))*78.)*smooth((.09-mud-.35*palm)*1.61)
    hole=smooth((-grog-.33*grit-.56)*3.2)
    height=(.0023*palm+.0017*scrape+.0012*grog+.00092*grit+.00057*sand+
            .0013*lime+.0013*stalk-.00142*crack-.0019*hole)
    intensity=(1.+.12*mud+.095*palm+.121*scrape+.164*grog+.165*grit+.134*sand+
               .38*lime+.25*stalk-.318*crack-.26*hole)
    warm=.039*mud+.04*scrape+.042*grog+.17*stalk-.105*lime
    return height,intensity,warm,.91+.056*grit+.04*grog-.08*lime


def straw(f):
    # Continuous straw lengths keep the longitudinal grain. Shorter exposed
    # ends follow the same curve, with small displacements between courses.
    bunch=f(11,5)
    fold=f(31,13)
    shift=.006*f(7,10)+.00141*fold+.00091*f(54,15)
    stems=f(228,9,shift)
    rind=f(379,17,shift)
    split=f(628,33,shift)
    ends=f(231,167,shift)
    twist=f(512,432,shift)
    node=smooth((ends+.46*stems-.691)*5.54)
    crack=smooth((-stems-.57*rind-.55)*3.7)
    broken=f.cuts(2770,.87,3.22)
    height=(.0031*bunch+.0025*fold+.0022*stems+.00153*rind+.00115*split+
            .00057*twist+.00082*node-.0014*crack+.0007*broken)
    intensity=(1.+.14*bunch+.24*fold+.388*stems+.224*rind+.189*split+
               .171*ends+.184*twist+.23*node-.39*crack+.117*broken)
    warm=.067*bunch+.045*fold+.072*stems+.04*twist+.072*node
    return height,intensity,warm,.92+.07*stems+.054*twist-.11*node


def timber(f):
    flow=f(4,6)
    tool=f(8,57)
    ripple=f(13,18)
    warp=.011*flow+.004*ripple+.001*tool
    knots=np.zeros((f.h,f.w),'f')
    # Shearing near the heart of each knot bends all the fibres together.
    for i in range(4):
        u,v=f.rng.uniform(.08,.92,2)
        x=((f.u-u+.5)%1.-.5)/f.rng.uniform(.021,.044)
        y=((f.v-v+.5)%1.-.5)/f.rng.uniform(.015,.034)
        r=x*x+y*y
        warp-=.041*x*np.exp(-r*.41)
        knots+=.527*smooth((.92-r)*1.63)+.24*np.exp(-((r-1.22)*2.31)**2)
    long=f(86,5,warp)
    rays=f(238,14,warp)
    edge=f(405,38,warp)
    pores=f(434,308,warp)
    hard=(.5+.5*np.cos(2.*np.pi*((f.u+warp)*57.+.31*f(14,5))))**5
    split=smooth((-long-.46*rays-.824)*6.)*smooth((.45-flow)*1.58)
    height=(.0014*flow+.00076*tool+.00053*long+.00031*rays+.00026*edge+
            .00021*pores-.00094*split-.00122*knots+.00028*hard)
    intensity=(1.+.166*flow+.161*tool+.267*long+.16*rays+.176*edge+
               .182*pores-.469*split-.843*knots-.249*hard)
    warm=.076*flow+.038*tool+.063*long+.038*pores-.08*knots
    return height,intensity,warm,.873+.068*tool+.068*rays-.104*hard


def chalk(f):
    bed=f(16)
    chip=f(55)
    grain=f(170)
    pores=f(431)
    mineral=f.cuts(807,1.94,3.12)
    void=smooth((-grain-.61*pores-.702)*3.24)
    height=.0029*bed+.0019*chip+.0011*grain+.00094*pores+.0018*mineral-.0037*void
    intensity=1.+.155*bed+.207*chip+.155*grain+.187*pores+.327*mineral-.39*void
    warm=.055*bed+.06*grain-.133*mineral
    return height,intensity,warm,.941+.064*chip-.05*mineral



def iron(f):
    # Hammer marks survive in the dark oxide. Smaller scuffs cut through to
    # cooler metal around the rivet heads and the hand-worn catches.
    faces=f(17,21)
    scale=f(69,58)
    pits=f(201,216)
    fine=f(331,317)
    rust=smooth((.67*faces+.59*scale+.41*pits-.294)*2.63)
    score=f.cuts(510,.82,3.21)
    z=.00032*faces+.00018*scale+.00011*pits+.000068*fine-.000089*score-.00017*rust
    gain=1.+.208*faces+.216*scale+.232*pits+.144*fine+.56*rust+.46*score
    warm=.61*rust-.086*score-.104*scale
    return z,gain,warm,.761+.164*rust+.068*scale-.108*score


def slate(f):
    lamina=f(49,16)
    fault=f(128,24,.013*lamina)
    chips=f(232,123)
    grit=f(382,326)
    dust=f.cuts(938,1.41,3.27)
    step=smooth((lamina+.34*fault-.006)*14.)
    z=.00063*lamina+.00047*fault+.00024*chips+.00028*grit+.0014*step+.00047*dust
    intensity=1.+.161*lamina+.181*fault+.12*chips+.153*grit+.22*dust-.085*step
    warm=.149*fault-.14*lamina+.062*grit
    return z,intensity,warm,.901+.069*lamina-.102*step+.043*chips


def quantize(v):
    return np.rint(255.*np.clip(v,0.,1.)).astype('u1')


def tile(name):
    f=Field(name)
    fields={'plaster':plaster,'chalk':chalk,'timber':timber,'straw':straw,
            'iron':iron,'slate':slate}
    return encode(f, *fields[name](f))


def encode(f, z, intensity, warm, rough):
    """Pack a physical height in metres, pigment variations and roughness."""
    out=np.full((3,f.h,f.w,4),255,'u1')
    means=[]
    # Decode the stored values using the same law as visibility.glsl before
    # compensating the coarse colour. The texture carries no baked shadows.
    for i,c in enumerate((.43,.08,-.661)):
        v=np.clip(.548*intensity*(1.+c*warm),.028,1.)
        out[0,:,:,i]=quantize(1.055*v**(1./2.4)-.055)
        s=out[0,:,:,i].astype('f')/255.
        means.append(np.mean(((s+.055)/1.055)**2.4,dtype=float))
    u=(np.roll(z,1,1)-np.roll(z,-1,1))/(2.*f.pitch[0])
    v=(np.roll(z,1,0)-np.roll(z,-1,0))/(2.*f.pitch[1])
    limit=np.maximum(1.,np.hypot(u,v)/.83)
    u,v=u/limit,v/limit
    inverse=1./np.sqrt(1.+u*u+v*v)
    for i,channel in enumerate((u*inverse,v*inverse,inverse)):
        out[1,:,:,i]=quantize(.5+.5*channel)
    out[2,:,:,1]=quantize(rough)
    out[2,:,:,2]=0
    return out,np.asarray(means),float(out[2,:,:,1].mean()/255.)


def spans(data,faces):
    start=0
    result={}
    last=0
    for part in data['parts']:
        end=start+part['triangles']
        ids=faces[start:end]
        name=part['name']
        first=int(ids.min())
        nxt=int(ids.max())+1
        if first!=last or nxt<=first or nxt>data['vertices']:
            raise ValueError("unexpected part indexing "+name)
        result[name]=slice(first,nxt)
        start,last=end,nxt
    if start!=data['triangles'] or last!=data['vertices']:
        raise ValueError("incomplete part ranges")
    return result


def pack(path,data,charts,registered=None):
    from holding_endgrain import CHARTS
    """Append records at actual sidecar word addresses, retaining the terrain."""
    target=Path(path).with_suffix('.maps')
    mesh=Path(path).with_suffix('.bin')
    n,m=data['vertices'],data['triangles']
    if mesh.stat().st_size!=n*64+m*12 or not charts:
        raise ValueError("incomplete structure export")
    faces=np.memmap(mesh,'<u4','r',shape=(m,3),offset=n*64)
    ranges=spans(data,faces)
    del faces
    verts=np.memmap(mesh,'<f4','r+',shape=(n,16))
    offset=target.stat().st_size if data.get('maps') else 0
    if offset%4:
        raise ValueError("unaligned terrain material")
    materials={}
    digest=sha256()
    family={}
    for name,(kind,uv,pos) in charts.items():
        span=ranges[name]
        v=verts[span]
        if (not np.array_equal(v[:,:3],pos) or not np.isfinite(uv).all() or
                uv.shape!=(len(v),2) or np.any(v[:,14]!=-1.) or
                np.any(v[:,11]!=0.) or np.any(v[:,15]!=0.)):
            raise ValueError("unexpected vertex layout "+name)
        if name in CHARTS:
            cut=CHARTS[name]
            side=np.ones(len(v),bool)
            side[cut]=False
            family.setdefault('endgrain',[]).append((span.start+cut,uv[cut]))
            family.setdefault(kind,[]).append((span.start+np.flatnonzero(side),uv[side]))
        else:
            family.setdefault(kind,[]).append((span,uv))
    # Share the cut-straw record with the yard. Every family stays bound
    # in a buildings-only export as well as in the integrated village.
    table=dict(SPEC)
    shared=0
    for kind in ('stubble','endgrain'):
        if kind in family:
            import holding_craft_maps as craft
            table[kind]=craft.SPEC[kind]
            shared+=12*table[kind][0]*table[kind][1]+64
    cursor=offset//4
    for kind in table:
        if kind not in family:
            continue
        if cursor>=2**24 or kind not in SPEC:
            cursor=(cursor+15)//16*16
        if int(np.float32(cursor))!=cursor:
            raise ValueError("inexact shader address")
        width,height,_,_,_,gain=table[kind]
        planes,mean,rough=tile(kind) if kind in SPEC else craft.tile(kind)
        head=struct.pack("<II",width,height)
        materials[kind]=(cursor,head,planes,gain/mean,rough)
        digest.update(head)
        digest.update(planes)
        cursor+=2+3*width*height
    if cursor*4-offset>36_000_000+shared:
        raise ValueError("building texture budget exceeded")
    for name,entries in family.items():
        tint=materials[name][3]
        for span,uv in entries:
            v=verts[span]
            if np.max(v[:,8:11]*tint)>2.:
                raise ValueError("building colour out of range")
    with target.open('ab' if offset else 'wb') as f:
        for cursor,head,planes,_,_ in materials.values():
            f.write(bytes(cursor*4-f.tell()))
            f.write(head)
            f.write(planes)
    for kind,entries in family.items():
        address,_,_,tint,rough=materials[kind]
        for span,uv in entries:
            v=verts[span]
            v[:,12:14]=uv
            v[:,14]=address
            v[:,8:11]*=tint
            v[:,3]=np.minimum(.96,v[:,3]/rough)
            if not isinstance(span,slice):
                verts[span]=v
    verts.flush()
    if registered is not None:
        registered.clear()
        for name,(address,_,_,tint,rough) in materials.items():
            registered[name]=dict(address=address,metres=table[name][2:4],
                                  tint=tuple(float(v) for v in tint),roughness=1./rough)
    data['maps']=True
    print("Building maps",target.stat().st_size-offset,"bytes,",
          sum(len(uv) for rows in family.values() for _,uv in rows),
          "vertices, SHA-256",digest.hexdigest(),flush=True)
    return digest.hexdigest()
