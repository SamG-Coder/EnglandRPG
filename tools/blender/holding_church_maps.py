"""Native surface for St Martin's tooled stone. Other maps are shared."""
from hashlib import sha256
from pathlib import Path
import struct
import numpy as np

from holding_detail import sample, relief
from holding_build_maps import Field, encode, spans, smooth

ASHLAR_METRES = (1.61, 1.14)
SPEC={'ashlar':(1536,1024,*ASHLAR_METRES,15827,.891)}


def _impressions(f, x, y, angle, long, short, strength):
    """Finite, slightly broken facets in metres, wrapping across both chart seams."""
    px, py = f.pitch
    image = np.zeros((f.h, f.w), 'f')
    # Leave room for a chipped lip and the centres' fractional texel offsets.
    pad = int(np.ceil(1.25*np.max(long + short)/min(px, py))) + 1
    offset = np.arange(-pad, pad+1)
    for start in range(0, len(x), 128):
        take = slice(start, start+128)

        def batch(v):
            return v[take, None, None].astype('f')

        ix = np.floor(batch(x)/px).astype('i') + offset[None, None, :]
        iy = np.floor(batch(y)/py).astype('i') + offset[None, :, None]
        dx = (ix.astype('f')+.5)*px - batch(x)
        dy = (iy.astype('f')+.5)*py - batch(y)
        c, s = np.cos(batch(angle)), np.sin(batch(angle))
        a = (dx*c + dy*s)/batch(long)
        b = (dy*c - dx*s)/batch(short)
        # The cutting edge is slightly bowed and the heel fades into the stone.
        b = b + .19*a*a
        radius = np.maximum(np.abs(a) + .26*np.abs(b), np.abs(b) + .11*np.abs(a))
        depth = smooth((1. - radius)*1.76) * (.8 - .32*b) * batch(strength)
        np.maximum.at(image, (iy % f.h, ix % f.w), depth)
    return image


def _dressing(f):
    """Short, overlapping chisel passes. Each pass has its own rake and pitch."""
    rng = f.rng
    count, n = 195, 5
    x, y = rng.random((2, count, 1)) * np.array(ASHLAR_METRES)[:, None, None]
    angle = rng.uniform(0., 2.*np.pi, (count, 1))
    spacing = rng.uniform(.007, .016, (count, 1))
    offset = spacing * (np.arange(n) + rng.uniform(-.22, .22, (count, n)))
    drift = rng.uniform(-.004, .004, (count, n))
    xx = x + drift*np.cos(angle) - offset*np.sin(angle)
    yy = y + drift*np.sin(angle) + offset*np.cos(angle)
    angles = angle + rng.uniform(-.14, .14, (count, n))
    length = rng.uniform(.014, .031, (count, 1)) * rng.uniform(.55, 1., (count, n))
    width = rng.uniform(.0022, .0053, (count, n))
    depth = rng.uniform(.43, 1., (count, 1)) * rng.uniform(.36, 1., (count, n))
    return _impressions(f, *(a.ravel() for a in (xx, yy, angles, length, width, depth)))


def _flecks(f, count, radius, aspect, clustered=False):
    rng = f.rng
    centres = rng.random((2, count)) * np.array(ASHLAR_METRES)[:, None]
    if clustered:
        # Secondary grains break away close to a larger pocket.
        parent = rng.integers(0, count, count)
        jitter = rng.normal(0., .009, (2, count))
        centres = np.concatenate((centres, centres[:, parent] + jitter), axis=1)
    x, y = centres
    angle = rng.uniform(0., 2.*np.pi, len(x))
    size = rng.uniform(.31, 1., len(x))*radius
    if clustered:
        size[count:] *= .61
    return _impressions(f, x, y, angle, size, size*rng.uniform(*aspect, len(x)),
                        rng.uniform(.55, 1., len(x)))


def _fields(f):
    """Mineral variation, relief in metres, and roughness on a single stone surface."""
    cloud = f(9, 7)
    du = .0018*f(37, 27) + .00064*f(151, 107)
    dv = .0026*f(39, 28) + .00089*f(157, 111)
    patch = f(36, 25, du, dv)
    granular = f(170, 121, du, dv)
    grit = f(531, 377, du, dv)
    grain = f(1419, 991)
    # Variable porosity in the matrix and torn edges on harder fragments.
    porous = smooth(.39 + .64*patch + .71*f(63, 45, du, dv))
    ragged = 1. + .63*grit + .52*granular
    cuts = _dressing(f)*(.88 + .36*granular + .34*grit)
    shell = _flecks(f, 490, .019, (.16, .64))
    shell = smooth(1.38*shell*ragged) * (.77 + .23*porous)
    iron = _flecks(f, 660, .012, (.33, .89))
    iron = smooth(1.24*iron*ragged) * (.52 + .48*porous)
    pores = _flecks(f, 1370, .0071, (.44, 1.), clustered=True)
    pores *= (.64 + .73*porous)*(.93 + .58*grit)
    pits = smooth(2.1*pores - .22)
    stain = smooth(2.87*pores) - .83*pits
    grit *= .72 + .67*porous
    # Traces of hard shell stand proud. Softer matrix can break out under
    # the blade. Pigment is a material property, independent of incident light.
    z = (.00121*cloud + .00095*patch + .00052*granular + .00041*grit +
         .00022*grain + .00105*shell - .0031*pits - .0028*cuts)
    pigment = (.056*cloud + .076*patch + .071*granular + .146*grit +
               .117*grain + .76*shell - .32*iron - .79*pits + .53*cuts)
    warmth = .066*cloud + .100*patch + .054*granular - .21*shell + .79*iron + .57*stain
    rough = .778 + .042*grit + .051*grain + .037*patch - .086*shell + .136*pits - .114*cuts
    # Keep inclusions within a bed of finer mineral grains. Their original
    # footprint was too prominent even after the masonry receded.
    matrix, ledge, grain_gloss = sample('stone', cloud.shape, warp=(du, dv))
    pores, speck, pit_gloss = sample('crust', cloud.shape, (2, 1))
    pigment = .34*pigment+.137*matrix+.077*pores-.16*pits+.123*cuts
    warmth = .36*warmth+.046*matrix-.048*pores
    z = .62*z + relief(ledge+.47*speck, f.pitch, .183)
    rough += .048*grain_gloss+.022*pit_gloss
    # Preserve the bulk stone colour as the distribution of inclusions varies.
    pigment += .952 - pigment.mean(dtype=float)
    pigment = np.clip(pigment, .18, 1.68)
    warmth += .022 - (pigment*warmth).mean(dtype=float)/pigment.mean(dtype=float)
    return z, pigment, warmth, np.clip(rough, .48, .97)


def ashlar():
    f = Field("ashlar", table=SPEC)
    return encode(f, *_fields(f))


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
