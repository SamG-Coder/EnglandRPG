"""Native surface for St Martin's tooled stone. Other maps are shared."""
from hashlib import sha256
from pathlib import Path
import struct
import numpy as np

from holding_build_maps import Field, encode, spans, smooth
from holding_church_parts import PERIODS

SPEC={'ashlar':(1536,1024,*PERIODS['ashlar'],15827,.891)}


def ashlar():
    """Close mineral flecks, pitting, faint tooling and fine bed divisions."""
    f=Field("ashlar",table=SPEC)
    clouds=f(7,9)
    grain=f(671,433)
    speck=f(1484,1017)
    du=.0073*f(7,19)
    dv=.0121*f(6,4)+.0024*f(21,22)
    patch=f(31,43,du,dv)
    bedding=f(23,228,du,dv)
    pockets=smooth(2.65*(patch+.34*clouds-.238))
    # Fine, discontinuous dressing marks. Crossing the seam advances by
    # a whole number of periods so the height and normal stay continuous.
    wave=np.sin(2.*np.pi*(161.*f.u-87.*f.v+19.*du+6.*dv))
    cuts=smooth((wave-.51)*2.)*smooth((f(31,43)+.071)*2.83)
    ooids=f.cuts(8612,1.58,.83)
    pits=f.cuts(2741,2.43,2.94)
    grains=smooth((grain-.452)*4.)
    scar=f.cuts(157,1.17,11.39)
    z=(.00121*clouds+.00072*patch+.00043*bedding+.000221*speck+
       .00033*grain+.00021*ooids-.00044*cuts-.00127*pits-
       .000631*scar-.00041*pockets*grains)
    intensity=(.991+.176*clouds+.111*patch+.063*bedding+.091*grain+
               .091*ooids+.036*speck-.278*pits-.084*cuts-.119*scar-.083*pockets)
    warmth=.075*clouds+.097*patch-.081*ooids+.112*pockets+.113*pits
    rough=np.clip(.769+.048*grain+.071*pockets-.053*cuts+.056*speck,.48,.95)
    return encode(f,z,intensity,warmth,rough)


def pack(path,data,charts,registered):
    """Map only the stone charts. The caller handles all published files."""
    mesh=Path(path).with_suffix('.bin')
    target=Path(path).with_suffix('.maps')
    n,m=data['vertices'],data['triangles']
    if mesh.stat().st_size!=n*64+m*12 or not charts:
        raise ValueError("incomplete church export")
    faces=np.memmap(mesh,'<u4','r',shape=(m,3),offset=n*64)
    ranges=spans(data,faces)
    del faces
    verts=np.memmap(mesh,'<f4','r+',shape=(n,16))
    offset=target.stat().st_size if data.get('maps') else 0
    if offset%4:
        raise ValueError("unaligned material record")
    pad=(-offset//4)%16
    address=offset//4+pad
    if int(np.float32(address))!=address:
        raise ValueError("inexact shader address for ashlar")
    w,h,dx,dy,_,gain=SPEC['ashlar']
    header=struct.pack('<II',w,h)
    planes,mean,rough=ashlar()
    tint=gain/mean
    for name,(kind,uv,pos) in charts.items():
        v=verts[ranges[name]]
        if (kind!='ashlar' or not np.array_equal(v[:,:3],pos) or
                not np.isfinite(uv).all() or uv.shape!=(len(v),2) or
                np.any(v[:,14]!=-1.) or np.any(v[:,11]!=0.) or
                np.any(v[:,15]!=0.) or np.max(v[:,8:11]*tint)>2.):
            raise ValueError("unexpected church vertex layout "+name)
    with target.open('ab' if offset else 'wb') as stream:
        stream.write(bytes(pad*4))
        stream.write(header)
        stream.write(planes)
    for name,(_,uv,_) in charts.items():
        v=verts[ranges[name]]
        v[:,12:14]=uv
        v[:,14]=address
        v[:,8:11]*=tint
        v[:,3]=np.minimum(.96,v[:,3]/rough)
    verts.flush()
    registered['ashlar']=dict(address=address,metres=(dx,dy),
                              tint=tuple(map(float,tint)),roughness=1./rough)
    data['maps']=True
    digest=sha256(header)
    digest.update(planes)
    print("Church map",target.stat().st_size-offset,"bytes,",len(charts),
          "charts, SHA-256",digest.hexdigest(),flush=True)
    return digest.hexdigest()
