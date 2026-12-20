"""Bent turf leaves, small broken stems and raised crowns.

The physical chart spans 6.144 m. Clusters share a heading, age and lateral
bend. The leaf tips taper to fractional coverage in the pigment map. Their
height ranks in normal alpha control where each ground material
emerges along the worn fringe. These materials carry no view or sun terms.
"""
import numpy as np

from holding_detail import sample, relief as surface_relief
from holding_ground_detail import PERIOD, SIZE as BASE, _encode, _noise, _plane, _smooth

# Rasterise at half pitch for edge antialiasing. The export is one
# ordinary 2048-square V01 chart, including its normals and roughness.
SIZE = 2*BASE
PITCH = PERIOD/SIZE

# Keep the change in the diffuse target distinct from normalising the tile.
# Zero cover leaves the original soil pigment exactly intact.
RETAINED = np.array([.904, .859, .835], 'f')


def pigment(weight):
    """Multiplier for the linear ground tint, with one weight per vertex."""
    return 1.+np.asarray(weight, 'f')[..., None]*(RETAINED-1.)


def _expand(a):
    """Reconstruct the understorey at the higher grid's texel centres."""
    for axis in (0, 1):
        x = np.moveaxis(a, axis, 0)
        y = np.empty((2*len(x), *x.shape[1:]), 'f')
        y[0::2] = .75*x+.25*np.roll(x, 1, 0)
        y[1::2] = .75*x+.25*np.roll(x, -1, 0)
        a = np.moveaxis(y, 0, axis)
    return a


def _average(a):
    return .25*((a[0::2, 0::2]+a[0::2, 1::2])+(a[1::2, 0::2]+a[1::2, 1::2]))


def _box(x, r):
    """Low-pass a repeating tile without changing its period."""
    for axis in (1, 0):
        a = np.moveaxis(x, axis, 0)
        z = np.pad(a, ((r+1, r), (0, 0)), mode='wrap').cumsum(0, dtype=float)
        x = np.moveaxis(((z[2*r+1:]-z[:-2*r-1])/(2*r+1)).astype('f'), 0, axis)
    return x


def _rank(height):
    """Encode area quantiles as bytes 1 through 254. Leave 255 unassigned."""
    order = np.argsort(height, axis=None, kind='stable')
    out = np.empty(height.size, 'u1')
    out[order] = 1+np.arange(height.size, dtype='u4')*254//height.size
    return out.reshape(height.shape)


def _canopy(rng, flow, dry, gaps, tuft):
    """Rasterise overlapping leaf ribbons onto the periodic turf chart.

    Millimetre relief, blade maturity and roughness must all come from
    the uppermost leaf at each crossing. Rank by crest height, then pack
    the winning blade's coverage, maturity and longitudinal pigment.
    """
    top = np.zeros(SIZE*SIZE, 'u8')
    # Resolve tapered edges at sub-texel intervals. Keep the whole blade's
    # hue coherent, including the transition from sheath to dry tip.
    # Match the widths of holding_short_turf's section meshes. Feet
    # overlap but the tips rarely cover a whole texel at this pitch.
    families = ((15600, 7, .092, .00323),
                (22600, 5, .065, .00244),
                (1660, 3, .126, .00169))
    for groups, count, length_m, half_m in families:
        reach, width = length_m/PITCH, half_m/PITCH
        t = np.linspace(0., 1., 1+int(1.24*reach), dtype='f')
        taper = (.78+.22*_smooth(t*5.))*(1.-.93*t**2.4)
        for base in range(0, groups, 192):
            m = min(192, groups-base)
            i, j = rng.integers(0, SIZE, (2, m))

            def draw(a, b):
                return rng.uniform(a, b, (m*count, 1)).astype('f')

            def repeat(x):
                return np.repeat(x, count).astype('f')[:, None]

            strong = repeat(tuft[j, i])
            age = repeat(dry[j, i]) + draw(-.29, .34) + .17-.32*strong
            old = _smooth((age-.155)*1.65+.49*t*t)
            if length_m > .115:
                old = .7+.3*old
            # Alternate the two sides of each crown. Individual fans open
            # out, whereas fallen straw tends to follow the surrounding lay.
            angle = repeat(2.83*flow[j, i]+rng.uniform(-1.52, 1.52, m))
            spread = np.tile(np.linspace(-1., 1., count, dtype='f'), m)[:, None]
            angle += spread*repeat(rng.uniform(.74, 2.66, m))+draw(-.28, .28)
            length = reach*draw(.59, 1.06)*(.72+.31*strong)
            curl = length*draw(-.35, .35)
            u = length*(t+.22*t*(1.-t))
            v = curl*(4.*t*(1.-t))*(.76+.43*t)
            co, si = np.cos(angle), np.sin(angle)
            x = repeat(i)+draw(-2.83, 2.83)+co*u-si*v
            y = repeat(j)+draw(-2.83, 2.83)+si*u+co*v
            a, b = np.floor(x+.5).astype('i4'), np.floor(y+.5).astype('i4')
            fx, fy = x-a.astype('f'), y-b.astype('f')
            r = draw(.63, 1.)*width*taper
            vigour = (1.-.91*repeat(gaps[j, i]))*(.67+.33*strong)
            arch = vigour*draw(.39, .87)*(.24+.76*_smooth(t*2.4))*(1.-.39*t**3)
            value = draw(.49, 1.)*(.24+.76*_smooth(t*2.21))
            extent = int(width+1.)
            for dy in range(-extent, extent+1):
                for dx in range(-extent, extent+1):
                    distance = np.hypot(fx-dx, fy-dy)
                    opacity = np.clip(r+.58-distance, 0., 1.)*vigour
                    take = opacity > .02
                    if not take.any():
                        continue
                    # The folded midrib shares the curved centreline with
                    # the pigment. Lower margins reveal the blade below.
                    ridge = np.maximum(0., 1.-distance/(r+.18))
                    height = (arch+.112*ridge)*opacity

                    def byte(field):
                        return np.rint(field[take]*255.).astype('u8')

                    score = (byte(height) << 32) | (byte(opacity) << 24)
                    score |= (byte(old) << 16) | (byte(value) << 8) | byte(ridge)
                    index = ((b[take]+dy) % SIZE)*SIZE+(a[take]+dx) % SIZE
                    np.maximum.at(top, index, score)
    return [((top.reshape(SIZE, SIZE) >> k) & 255).astype('f')/255.
            for k in (32, 24, 16, 8, 0)]


def finish(source):
    """Resolve subtexel grass coverage in linear light to the paired map."""
    if source.shape != (3, BASE, BASE, 4) or source.dtype != np.uint8:
        raise ValueError('expected the original opaque turf tile')
    rng = np.random.default_rng(13680923)

    def field(count):
        return _noise(rng, count, SIZE)

    flow = field(9)+.47*field(21)
    lay = field(43)+.41*field(83)
    dry = .52*field(19)+.39*field(62)+.16*field(157)
    block = .71*field(67)+.56*field(158)+.30*field(318)
    tuft = _smooth(.54+.64*field(24)+.65*lay+.32*block-.13*dry)
    gaps = _smooth(-.12+.47*field(28)+.51*block+.36*field(119)-.35*tuft)
    crest, opacity, age, value, ridge = _canopy(rng, flow, dry, gaps, tuft)
    patch = .43*block+.35*lay
    # The understorey changes with the crown density. Warp only at low
    # frequencies so the map's local scale never turns over.
    warp = (.0008*lay+.002*flow, -.0018*flow+.00055*lay)
    mat, mat_z, mat_r = sample('grass', tuft.shape, (2, 2), warp)
    litter, litter_z, litter_r = sample('hay', tuft.shape, (2, 2), warp)
    del warp, flow
    straw = _smooth(.38+.68*dry-.19*tuft)*_smooth((litter-.29)*.62)
    scatter = np.exp(.196*mat+.079*litter+.14*patch+.052*dry)
    mat_height = surface_relief(mat_z+.45*litter_z, (PITCH, PITCH), .16)
    del mat, mat_z, litter, litter_z, lay, block
    relief = (.0048*crest+.009*tuft+.0017*patch+.00085*straw+
              mat_height*(1.-.79*opacity)-.0043*gaps)
    del mat_height, crest

    output = source.copy()
    means = np.empty(3, 'f')
    for k, fresh, faded, earth in (
            (0, .472, .97, .297), (1, .896, .872, .213), (2, .394, .787, .246)):
        code = source[0, :, :, k].astype('f')/255.
        old = np.where(code <= .04045, code/12.92, ((code+.055)/1.055)**2.4)
        average = np.float32(old.mean(dtype=float))
        mat_colour = .34*_expand(old)+.31*average
        mat_colour += (earth-mat_colour)*gaps
        mat_colour += (faded-mat_colour)*straw*.46
        blade = (fresh+(faded-fresh)*age)*value*(.787+.295*ridge)
        val = mat_colour*scatter*(1.-opacity)+blade*opacity
        val *= 1.+.142*dry-.157*tuft
        val -= .19*(_box(val, 72)-average)
        val = np.maximum(.014, val)
        val *= RETAINED[k]*average/np.mean(val, dtype=float)
        output[0, :, :, k], means[k] = _plane(_average(np.clip(val, .015, 1.)))
    del scatter, mat_colour, blade, val, dry, tuft, gaps
    # Gloss follows the unworn rib. Dry tips and flattened litter have
    # broader lobes. Keep the same variation in the lower levels.
    mat_rough = .849+.064*mat_r+.036*litter_r+.049*patch+.07*straw
    blade_rough = .611+.211*age-.073*ridge+.121*(1.-value)
    surface = np.clip(mat_rough+(blade_rough-mat_rough)*opacity, .44, .98)
    output[2, :, :, 1] = _encode(_average(surface))
    del mat_r, litter_r, patch, straw, mat_rough, blade_rough, surface, age, ridge, value

    # Folded blades, raised groups and ground relief share one tangent
    # frame. Renormalise after downsampling, keeping the slope bounded.
    slopes = []
    for k, axis in enumerate((1, 0)):
        slope = (np.roll(relief, 1, axis)-np.roll(relief, -1, axis))/(2.*PITCH)
        xy = source[1, :, :, k].astype('f')-127.5
        slopes.append(slope+(.30-.26*opacity)*_expand(xy/(source[1, :, :, 2].astype('f')-127.5)))
    x, y = slopes
    r = np.maximum(1., np.sqrt(x*x+y*y)/.76)
    inv = 1./np.sqrt(x*x+y*y+r*r)
    coarse = np.empty((BASE, BASE, 3), 'f')
    for k, component in enumerate((x, y, r)):
        unit = component*inv
        coarse[:, :, k] = _average(unit)
    coarse /= np.linalg.norm(coarse, axis=-1, keepdims=True)
    output[1, :, :, :3] = _encode(.5+.5*coarse)
    # Resolve height along the same four samples as pigment and slope.
    output[1, :, :, 3] = np.rint(_average(_rank(relief).astype('f'))).astype('u1')
    return output, means, float(np.mean(output[2, :, :, 1])/255.)
