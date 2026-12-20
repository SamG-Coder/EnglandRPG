"""Native metric maps for dressed stone, render, paving and lime bedding."""
import numpy as np

from holding_detail import sample, relief
from holding_build_maps import Field, encode, pack as pack_maps, smooth

ASHLAR_METRES = (1.61, 1.14)
SPEC = {
    'ashlar': (2048, 1536, *ASHLAR_METRES, 15827, .938),
    'limewash': (2048, 1536, 2.29, 1.7175, 13581, .976),
    'flagstone': (2048, 1280, 1.97, 1.23125, 17381, .963),
    'lime_mortar': (512, 512, .37, .37, 57287, .935),
}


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
    pigment = .27*pigment+.052*matrix+.02*pores-.104*pits+.098*cuts+.074*patch
    warmth = .36*warmth+.046*matrix-.048*pores
    z = .62*z + relief(ledge+.36*speck, f.pitch, .094)
    rough += .048*grain_gloss+.022*pit_gloss
    # Preserve the bulk stone colour as the distribution of inclusions varies.
    pigment += .952 - pigment.mean(dtype=float)
    pigment = np.clip(pigment, .18, 1.68)
    warmth += .022 - (pigment*warmth).mean(dtype=float)/pigment.mean(dtype=float)
    return z, pigment, warmth, np.clip(rough, .48, .97)


def ashlar():
    f = Field("ashlar", table=SPEC)
    return encode(f, *_fields(f))


def limewash():
    """Thin lime coats over hand-floated render, at metre scale."""
    f = Field('limewash', table=SPEC)
    du, dv = .012*f(9, 11), .016*f(13, 7)
    float_marks = f(17, 35, du, dv)
    lifts = f(33, 23, du, dv)
    # Rounded ridges where the next trowel stroke picked up a damp lip.
    lip = np.exp(-73.*(float_marks + .16*lifts - .29)**2)
    show = smooth(.39 + .57*f(9) + .41*lifts + .25*f(84, 87, du, dv))
    dust, relief_map, gloss = sample('wash', show.shape, (2, 2), (du, dv))
    grain = f(397, 303)
    holes = smooth(-1.19 + 1.71*grain + .46*show + .31*dust)
    height = (.0012*float_marks + .001*show + .00048*lip - .0011*holes
              + relief(relief_map, f.pitch, .073)*(.7+.6*show))
    # Keep the pull of each float visible at normal walking distance.
    height += .00085*lip + .00091*f(91, 110, du, dv)
    value = 1. + .053*lifts - .171*show + .073*lip + .052*dust - .18*holes
    warm = .036*show + .022*float_marks
    rough = .804 + .043*gloss + .056*show - .048*lip + .06*holes
    return encode(f, height, value, warm, np.clip(rough, .58, .96))


def flagstone():
    """Fine laminae pass beneath the traffic polish. Keep chips rough."""
    f = Field('flagstone', table=SPEC)
    du, dv = .008*f(9, 8), .009*f(14, 11)
    matrix, z, sheen = sample('stone', (f.h, f.w), warp=(du, dv))
    bed = f(13, 23, du, dv)
    wear = smooth(.52+.37*f(12, 11)+.32*bed+.16*z)
    pores = smooth(.66*f(292, 197)+.21*sheen-.21*matrix-.13)*(1.-.61*wear)
    # A worn slab retains low undulation, while polish rounds micro-facets.
    z = (.00087*bed + .00052*f(33, 16, du, dv) - .0007*pores
         + relief(z, f.pitch, .075)*(1.-.72*wear))
    value = 1. + .09*matrix + .10*bed - .18*pores - .045*wear
    warmth = .029*bed + .032*matrix
    rough = .469-.162*wear+.034*sheen+.18*pores
    return encode(f, z, value, warmth, np.clip(rough, .274, .67))


def mortar():
    """Fine aggregate and a few open voids in a sandy lime bed."""
    f = Field('lime_mortar', table=SPEC)
    sand = f(191)
    pores = smooth(1.64*f(90)+.66*sand-.81)
    wave = f(29, 39)
    z = .00093*wave+.00034*sand-.0018*pores
    return encode(f, z, 1.+.081*wave+.103*sand-.27*pores, .034*wave,
                  .812+.053*sand+.112*pores)


def pack(path,data,charts,registered):
    generators = {'ashlar': ashlar, 'limewash': limewash,
                  'flagstone': flagstone, 'lime_mortar': mortar}
    return pack_maps(path, data, charts, registered, spec=SPEC,
                     make_tile=lambda kind: generators[kind](), budget=106*1024**2)
