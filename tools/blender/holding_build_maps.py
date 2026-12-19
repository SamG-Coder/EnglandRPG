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
    'plaster':(1664,1664,2.64,2.64,781,.903),
    'straw':(768,1024,1.226,1.785,982,.816),
    'timber':(1280,2048,.497,1.54,728,.853),
    'chalk':(1024,1024,.93,.93,319,.819),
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
    from holding_build_daub import plaster as coat
    return coat(f)


def shafts(f):
    """Bent, split culms with broken and pointed ends on a wrapping grid."""
    # Use a separate generator so the field of matted straw underneath can
    # continue through sparse patches of coarser exposed shafts.
    rng=np.random.default_rng(55476)
    height=np.zeros((f.h,f.w),'f')
    dark=np.zeros_like(height)
    pale=np.zeros_like(height)
    for i in range(29):
        count=112
        def vary(lo,hi):
            return rng.uniform(lo,hi,(count,1,1)).astype('f')
        x0,y0=vary(0.,f.w),rng.integers(0,f.h,(count,1,1))
        y=np.arange(208)[None,:,None]
        dx=np.arange(-3,4)[None,None,:]
        length=vary(33.,208.)
        t=y/length
        curve=t*(1.-t)*vary(-28.,28.)
        angle=vary(-.094,.094)+smooth(vary(-1.,.28))*vary(-.77,.77)
        centre=x0+y*angle+curve+.714*np.sin(9.417*t+vary(0.,6.28))
        x=np.floor(centre).astype('i')+dx
        # Straw was threshed and turned. Both ears and butts can show.
        along=np.where(vary(0.,1.)<.5,t,1.-t)
        node=smooth((.013-abs(along-vary(.05,.94)))*177.)
        taper=1.-vary(.0,.86)*smooth((along-.764)/.236)
        half=vary(.818,1.62)*taper+.481*node
        edge=smooth((.019-abs(t-.5)+.5)*31.)
        d=abs(x-centre)/np.maximum(.31,half)
        rim=smooth((1.449-d)*1.663)*edge
        body=rim*(.441+.559*np.sqrt(np.maximum(0.,1.-d*d)))
        broken=body*(1.-.708*smooth((d-.221)*4.)*smooth((along-.44)*4.))
        cleft=rim*smooth((.224-d)*7.1)*smooth((along-.537)*5.91)
        pos=(y0+y)%f.h,x%f.w
        np.maximum.at(height,pos,.00182*body+.00091*node*rim)
        np.maximum.at(pale,pos,broken*vary(.36,1.079)+.237*node*rim)
        np.maximum.at(dark,pos,.773*cleft+.366*rim*smooth((d-.741)*3.41))
    return height,pale,dark


def straw(f):
    # Pressed handfuls and split stems follow the rake. Leave longitudinal
    # fibres continuous across the occasional parted, projecting culms.
    bunch=f(11,5)
    fold=f(31,13)
    shift=.0076*f(7,10)+.00231*fold+.00111*f(54,15)
    mat=f(74,8,shift)
    stems=f(228,9,shift)
    rind=f(379,17,shift)
    split=f(628,33,shift)
    ends=f(231,167,shift)
    twist=f(512,432,shift)
    node=smooth((ends+.46*stems-.691)*5.54)
    crack=smooth((-stems-.57*rind-.55)*3.7)
    valley=smooth((-.66*mat-fold*.294-.424)*4.91)
    broken=f.cuts(1870,.87,2.22)
    shaft,pale,dark=shafts(f)
    raised=1.-.617*pale
    height=(.0031*bunch+.0035*fold+.0038*mat+.0023*stems+.00133*rind+.00115*split+
            .00043*twist+.00082*node-.0017*crack+.0007*broken+shaft-.0011*dark)
    intensity=(.953+.15*bunch+.196*fold+.264*mat-.307*valley+.372*pale-.37*dark+
               raised*(.368*stems+.222*rind+.142*split+.133*ends+.091*twist+
                       .204*node-.392*crack+.107*broken))
    warm=.077*bunch+.054*fold+.072*stems+.04*twist+.085*node+.169*pale-.136*valley
    return height,intensity,warm,.932+.067*stems+.047*twist-.115*node-.117*pale


def timber(f):
    from holding_wood import hardwood
    return hardwood(f)


def chalk(f):
    from holding_build_daub import chalk as coat
    return coat(f)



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
    # Thin ledges and broken lips where the rock parts along bedding.
    plate=f(12,7)
    lamina=f(49,16,.012*plate,.019*plate)
    fault=f(128,24,.013*lamina)
    chips=f(232,123)
    grit=f(382,326)
    dust=f.cuts(938,1.41,3.27)
    step=smooth((lamina+.34*fault-.006)*14.)
    split=smooth((plate+.43*lamina+.159*chips-.26)*23.)
    edge=smooth((.061-abs(plate+.43*lamina+.159*chips-.26))*16.)
    crust=smooth((.413*plate+f(24,26)+.273*grit-.64)*4.)
    z=(.0024*plate+.00067*lamina+.00052*fault+.00037*chips+.00024*grit+
       .0011*step+.00045*dust+.0017*split+.0008*crust-.00062*edge)
    intensity=(.98+.174*plate+.154*lamina+.15*fault+.098*chips+.133*grit+
               .178*dust-.099*step-.276*edge+.262*crust)
    warm=.137*fault-.153*lamina+.071*grit+.104*crust-.158*split
    return z,intensity,warm,.89+.05*lamina-.094*step+.047*chips+.12*crust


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
        # Record starts are whole 64-byte cache lines even for short scenes.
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
    # The 1280 × 2048 hewn stock replaces a 512 × 1024 three-plane record.
    hewn_delta=24*1024**2 if 'timber' in family else 0
    # Same wall chart scales with additional detail in three RGBA8 planes.
    wall_delta=(20_643_840 if 'plaster' in family else 0)+(9_437_184 if 'chalk' in family else 0)
    if cursor*4-offset>36_000_000+hewn_delta+wall_delta+shared:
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
