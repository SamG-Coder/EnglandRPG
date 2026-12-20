"""Bent turf leaves, small broken stems and raised crowns.

The physical chart spans 6.144 m. Clusters share a heading, age and lateral
bend. The leaf tips taper to fractional coverage in the pigment map. Their
height ranks in normal alpha control where each ground material
emerges along the worn fringe. These materials carry no view or sun terms.
"""
import numpy as np

from holding_detail import sample, relief as surface_relief
from holding_ground_detail import PITCH, SIZE, _encode, _noise, _plane, _smooth

# Keep the change in the diffuse target distinct from normalising the tile.
# Zero cover leaves the original soil pigment exactly intact.
RETAINED = np.array([.904, .859, .835], 'f')


def pigment(weight):
    """Multiplier for the linear ground tint, with one weight per vertex."""
    return 1.+np.asarray(weight, 'f')[..., None]*(RETAINED-1.)


def _linear(tile):
    code = tile[0, :, :, :3].astype('f')/255.
    return np.where(code <= .04045, code/12.92, ((code+.055)/1.055)**2.4)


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


def _fan(rng, flow, dry, clusters, blades, length, radius, span, twist):
    """Rasterise each family of curved, tapered leaves onto a torus."""
    live = np.zeros(SIZE*SIZE, 'f')
    dead = live.copy()
    t = np.linspace(0., 1., int(1.17*length)+1, dtype='f')
    belly = 4.*t*(1.-t)
    taper = (.78+.21*_smooth(7.*t))*(1.-.74*t*t)
    for k in range(0, clusters, 350):
        batches = min(clusters-k, 350)
        n = batches*blades
        i, j = rng.integers(0, SIZE, (2, batches))

        def draw(low, high):
            return rng.uniform(low, high, (n, 1)).astype('f')

        def group(a):
            return np.repeat(a, blades).astype('f')[:, None]

        base = group(1.62*flow[j, i]+rng.uniform(-1.25, 1.25, batches))
        angle = base+draw(-span, span)
        reach = draw(.47, 1.)*length
        curl = draw(-twist, twist)*reach
        x0, y0 = group(i)+draw(-1.55, 1.55), group(j)+draw(-1.55, 1.55)
        c, s = np.cos(angle), np.sin(angle)
        x = x0+c*(reach*t)-s*(curl*belly)
        y = y0+s*(reach*t)+c*(curl*belly)
        rad = radius*draw(.62, 1.14)*taper
        fading = group(dry[j, i]+rng.uniform(-.15, .20, batches))+draw(-.23, .17)
        seed = _smooth((fading-.26)*1.82+.86*t*t)
        ripeness = draw(.58, .98)*(.64+.39*_smooth(2.*t))
        extent = int(radius*1.14+1.1)
        home = np.floor(x+.5).astype('i4')
        row = np.floor(y+.5).astype('i4')
        fx, fy = x-home.astype('f'), y-row.astype('f')
        # Samples overlap along the stem. Limit the transverse extent to
        # the rim of the widest blade plus the partial outer texel.
        for dy in range(-extent, extent+1):
            for dx in range(-extent, extent+1):
                a, b = home+dx, row+dy
                u, v = fx-dx, fy-dy
                d = np.sqrt(u*u+v*v)
                alpha = np.clip(rad+.60-d, 0., 1.)*ripeness
                off = ((b % SIZE)*SIZE+a % SIZE).ravel()
                np.maximum.at(live, off, (alpha*(1.-seed)).ravel())
                np.maximum.at(dead, off, (alpha*seed).ravel())
    return live.reshape(SIZE, SIZE), dead.reshape(SIZE, SIZE)


def finish(source):
    """Add the folded leaves to the existing low rosettes and soil breaks."""
    if source.shape != (3, SIZE, SIZE, 4) or source.dtype != np.uint8:
        raise ValueError('expected the original opaque turf tile')
    rng = np.random.default_rng(13680923)
    flow = _noise(rng, 9)+.47*_noise(rng, 21)
    lay = _noise(rng, 43)+.41*_noise(rng, 83)
    dry = .55*_noise(rng, 19)+.39*_noise(rng, 62)+.18*_noise(rng, 157)
    block = .71*_noise(rng, 67)+.56*_noise(rng, 158)+.30*_noise(rng, 318)
    fans, spent = _fan(rng, flow, dry, 5460, 5, 41., 1.81, .743, .221)
    shoots, tips = _fan(rng, flow, dry, 13760, 5, 34., .93, .94, .252)
    old = _linear(source)
    patch = .64*block+.38*lay
    gold = _smooth(.06+.95*dry+.29*block)
    green = np.clip(.90*fans+.56*shoots-.37*spent, 0., 1.)
    straw = np.clip(.80*spent+1.02*tips-.21*shoots, 0., 1.)
    height = .0062*fans+.0036*shoots+.0032*spent+.0034*tips+.0019*patch
    # Suppress broad ridges in the fringe. Retain ridges across the individual
    # folded leaves, between the crowns and beside the exposed hard ground.
    relief = height-.85*_box(height, 19)+.0011*block+.0006*_noise(rng, 578)
    relief += .0005*(old[..., 1]-_box(old[..., 1], 4))
    scatter = .953+.145*patch+.054*dry
    # Old, curved stems bridge gaps between the standing blades. Vary
    # their exposure over the same patches as the living crowns. Keep the
    # registered colour, slope and roughness together as the soil emerges.
    warp = (.011*lay+.003*flow, -.009*flow+.004*lay)
    mat, mat_z, mat_r = sample('grass', old.shape[:2], (2, 2), warp)
    litter, litter_z, litter_r = sample('hay', old.shape[:2], (2, 2), warp)
    old_grass = _smooth(.48+.68*dry+.26*lay)
    dry_stems = _smooth((litter-.39)*.71)*(.31+.69*old_grass)
    rich = _smooth((mat-.59)*.74)*(1.-dry_stems)
    scatter *= np.exp(.246*mat+.219*litter-.058*block)
    leaf = surface_relief(mat_z+.78*litter_z, (PITCH, PITCH), .318)
    relief = .51*relief+leaf+.002*dry_stems+.0014*rich
    output = source.copy()
    means = np.empty(3, 'f')
    for k, live, withered, shift in (
            (0, .213, .947, .113), (1, .497, .787, .010), (2, .233, .529, .041)):
        channel = old[:, :, k]
        average = np.float32(channel.mean(dtype=float))
        # Subdue the earlier broad brush-like greens between the leaves.
        val = (.32*channel+.68*average)*(.91+.115*gold)+shift*gold
        val += .55*(live-val)*rich+.58*(withered-val)*dry_stems
        val += (live-val)*green*.46
        val += (withered-val)*straw*.54
        val *= scatter
        val -= .62*(_box(val, 23)-average)
        val += .053*(tips-_box(tips, 8))
        val = np.maximum(.014, val)
        val *= RETAINED[k]*np.mean(channel, dtype=float)/np.mean(val, dtype=float)
        output[0, :, :, k], means[k] = _plane(val)
    # Combine gradients in the existing chart frame. Limit steep overlap
    # normals before quantisation, as on the adjacent packed ground.
    n = source[1, :, :, :3].astype('f')/127.5-1.
    xy = n[:, :, :2]/np.maximum(n[:, :, 2:], .25)
    for k, axis in enumerate((1, 0)):
        slope = (np.roll(relief, 1, axis)-np.roll(relief, -1, axis))/(2.*PITCH)
        xy[:, :, k] = .43*xy[:, :, k]+slope
    xy /= np.maximum(1., np.linalg.norm(xy, axis=-1, keepdims=True)/.76)
    out = np.dstack([xy, np.ones_like(height)])
    out /= np.linalg.norm(out, axis=-1, keepdims=True)
    output[1, :, :, :3] = _encode(.5+.5*out)
    output[1, :, :, 3] = _rank(relief)
    rough = source[2, :, :, 1].astype('f')/255.
    delta = .041*straw-.061*green+.023*patch+.029*mat_r+.024*litter_r
    output[2, :, :, 1] = _encode(rough+delta-np.mean(delta))
    return output, means, float(np.mean(output[2, :, :, 1])/255.)
