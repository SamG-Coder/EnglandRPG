"""Laid and bundled long straw, with the length of each culm along chart V.

The same periodic material runs over roofs, bound crops, bedding and dry
field fragments. Relief and stalk dimensions use metres. The source data
contain no incident light, cast shadows or view-dependent terms.
"""
import numpy as np

from holding_build_maps import smooth


def handfuls(f):
    """Groups of culms that bend, split and change colour together."""
    rng = f.rng
    count = 128

    def vary(lo, hi):
        return rng.uniform(lo, hi, (count, 1, 1)).astype('f')

    px, py = f.pitch
    top = np.zeros((f.h, f.w), 'f')
    pigment = np.zeros_like(top)
    grain = np.zeros_like(top)
    weights = np.zeros_like(top)
    blend = .0011
    # Keep a margin for the ragged ends and the sub-texel offset of each axis.
    rows = np.arange(int(np.ceil(.265*1.11/py)))[None, :, None]
    pad = int(np.ceil(.0095/px))+1
    offsets = np.arange(-pad, pad+1)[None, None, :]
    for _ in range(30):
        length = vary(.061, .265)
        radius = vary(.003, .0095)
        centre = vary(0., f.w)
        base = rng.integers(f.h, size=(count, 1, 1))
        t = rows.astype('f')*py/length
        drift = vary(-.107, .107)
        bend = vary(-.019, .019)
        centre = centre+(length*drift+bend*(1.-t))*t/px
        cols = np.floor(centre).astype('i')+offsets
        u = ((cols-centre)*px/radius).astype('f')
        # Keep individual culms visible within each bulge. The tips
        # separate into lengths that vary over the width of the group.
        pitch = vary(.0028, .005)
        s = u*radius/pitch
        split = np.sin(6.28*(s+.14*np.sin(t*vary(3., 9.)+vary(0., 6.28))))
        # Average the thin longitudinal grooves over a whole source texel.
        split *= np.sinc(px/pitch)
        rake = np.sin(6.28*(s*.628+vary(0., 1.)))
        end = np.where(vary(-1., 1.) > 0., 1.-t, t)+.053*rake+.036*split
        depth = smooth((1.-end)*8.74)*smooth((end+.014)*9.31)
        taper = 1.-vary(.1, .72)*smooth((end-.36)*1.56)
        body = np.sqrt(np.maximum(.0, 1.-(u/taper)**2))*depth
        height = body*(1.+.118*split+.046*rake)*vary(.68, 1.157)*radius
        # Preserve the actual top surface. Blend neighbouring strands
        # within about a millimetre of it to avoid stair steps in pigment.
        pos = (base+rows) % f.h, cols % f.w
        np.maximum.at(top, pos, height)
        w = np.expm1(height/blend)
        np.add.at(weights, pos, w)
        np.add.at(pigment, pos, w*(vary(-1., 1.)+.234*split+.1*rake))
        np.add.at(grain, pos, w*split)
    weights += np.expm1(.0014/blend)
    return top, pigment/weights, grain/weights


def shafts(f):
    """Bent, split culms with broken and pointed ends on a wrapping grid."""
    # Use a separate generator so the field of matted straw underneath can
    # continue through sparse patches of coarser exposed shafts.
    rng = np.random.default_rng(55476)
    height = np.zeros((f.h, f.w), 'f')
    dark = np.zeros_like(height)
    pale = np.zeros_like(height)
    count = 112
    y = np.arange(208)[None, :, None]
    dx = np.arange(-3, 4)[None, None, :]

    def vary(lo, hi):
        return rng.uniform(lo, hi, (count, 1, 1)).astype('f')

    for _ in range(48):
        x0, y0 = vary(0., f.w), rng.integers(0, f.h, (count, 1, 1))
        length = vary(33., 208.)
        t = y/length
        curve = t*(1.-t)*vary(-28., 28.)
        angle = vary(-.094, .094)+smooth(vary(-1., .28))*vary(-.77, .77)
        centre = x0+y*angle+curve+.714*np.sin(9.417*t+vary(0., 6.28))
        x = np.floor(centre).astype('i')+dx
        # Straw was threshed and turned. Both ears and butts can show.
        along = np.where(vary(0., 1.) < .5, t, 1.-t)
        node = smooth((.013-abs(along-vary(.05, .94)))*177.)
        taper = 1.-vary(.0, .86)*smooth((along-.764)/.236)
        half = vary(.713, 1.317)*taper+.481*node
        edge = smooth((.019-abs(t-.5)+.5)*31.)
        d = abs(x-centre)/np.maximum(.31, half)
        rim = smooth((1.449-d)*1.663)*edge
        body = rim*(.441+.559*np.sqrt(np.maximum(0., 1.-d*d)))
        broken = body*(1.-.708*smooth((d-.221)*4.)*smooth((along-.44)*4.))
        cleft = rim*smooth((.224-d)*7.1)*smooth((along-.537)*5.91)
        pos = (y0+y)%f.h, x%f.w
        np.maximum.at(height, pos, .00182*body+.00091*node*rim)
        np.maximum.at(pale, pos, broken*vary(.36, 1.079)+.237*node*rim)
        np.maximum.at(dark, pos, .773*cleft+.366*rim*smooth((d-.741)*3.41))
    return height, pale, dark


def straw(f):
    # Pressed handfuls and split stems follow the rake. Leave longitudinal
    # fibres continuous across the occasional parted, projecting culms.
    bunch = f(11, 5)
    fold = f(31, 13)
    shift = .0076*f(7, 10)+.00231*fold+.00111*f(54, 15)
    mat = f(74, 8, shift)
    stems = f(228, 9, shift)
    rind = f(379, 17, shift)
    split = f(628, 33, shift)
    ends = f(231, 167, shift)
    twist = f(512, 432, shift)
    node = smooth((ends+.46*stems-.691)*5.54)
    crack = smooth((-stems-.57*rind-.55)*3.7)
    valley = smooth((-.66*mat-fold*.294-.424)*4.91)
    broken = f.cuts(1870, .87, 2.22)
    shaft, pale, dark = shafts(f)
    raised = 1.-.617*pale
    height = (.0031*bunch+.0035*fold+.0038*mat+.0023*stems+.00133*rind+.00115*split+
              .00043*twist+.00082*node-.0017*crack+.0007*broken+shaft-.0011*dark)
    intensity = (.953+.192*bunch+.259*fold+.264*mat-.307*valley+.783*pale-.601*dark+
                 raised*(.368*stems+.222*rind+.142*split+.133*ends+.091*twist+
                         .204*node-.392*crack+.107*broken))
    warm = .077*bunch+.054*fold+.072*stems+.04*twist+.085*node+.169*pale-.136*valley
    rough = .939+.067*stems+.047*twist-.115*node-.117*pale

    # Individual split shafts eventually become smaller than one pixel.
    # The larger coherent bunches retain their grain at that distance.
    top, pigment, grain = handfuls(f)
    bundle = np.minimum(1., top/.0076)
    variation = .29*np.tanh(pigment*1.71)+.476*(bundle-.5)+.134*grain
    variation -= variation.mean()
    shift = .993*(intensity-intensity.mean())+2.*variation
    value = 1.005+.779*np.tanh(shift/.825)
    warmth = .72*warm+.026*variation+.016*bundle
    return .711*height+.801*top, value, warmth, rough-.091*variation
