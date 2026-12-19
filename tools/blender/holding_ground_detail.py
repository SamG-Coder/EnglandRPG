"""Pack opaque, repeating ground materials after the BlenderCLI export.

Broad colour, compaction and slope are already present in the indexed ground.
Each V01 record adds millimetre relief and variation. Passing the generated
ground also packs a second, contiguous turf record. Neither contains camera,
shadow, irradiance or occlusion data.
"""
from hashlib import sha256
from pathlib import Path
import struct

import numpy as np

from holding_ground import Ground


SIZE = 2048
PERIOD = 6.144
PITCH = PERIOD/SIZE


def _noise(rng, count):
    """Smooth periodic noise. A texel centre is half a step into the tile."""
    field = rng.uniform(-1., 1., (count, count)).astype("f")
    x = (np.arange(SIZE, dtype="f")+.5)*(count/SIZE)
    i = x.astype(np.int32)
    j = (i+1) % count
    t = x-i.astype("f")
    t = t*t*(3.-2.*t)
    u = field[:, i]*(1.-t)+field[:, j]*t
    return u[i]*(1.-t[:, None])+u[j]*t[:, None]


def _smooth(t):
    a = np.clip(t, 0., 1.)
    return a*a*(3.-2.*a)


def _inclusions(rng, concentration):
    """Partly buried flints, pale chips, small hollows and bent dry fibres.

    Work in texel units on a torus. One shape crosses an atlas boundary as
    easily as a mesh edge. Each mark has its own shape, tilt and exposure.
    """
    light = np.zeros((SIZE, SIZE), "f")
    dark = np.zeros_like(light)
    fibre = np.zeros_like(light)
    bump = np.zeros_like(light)
    for family, count, lo, hi in (
        ("pore", 16_000, .8, 2.4),
        ("flint", 5_000, 1.2, 5.5),
        ("chalk", 26_000, 1.1, 3.3),
        ("chalk", 3_100, 3.3, 7.6),
        ("chalk", 280, 7.6, 12.8),
        ("fibre", 5_800, 4., 15.),
    ):
        pad = int(np.ceil(hi*1.25+1.5))
        y, x = np.mgrid[-pad:pad+1, -pad:pad+1].reshape(2, -1)
        size = 384
        for start in range(0, count, size):
            n = min(size, count-start)

            def draw(a, b):
                return rng.uniform(a, b, (n, 1)).astype("f")

            i, j = rng.integers(0, SIZE, (2, n, 1))
            density = concentration[j, i]
            accept = draw(0., 1.) < .86+.59*density
            angle = draw(0., 2.*np.pi)
            c, s = np.cos(angle), np.sin(angle)
            du, dv = x.astype("f")+draw(-.5, .5), y.astype("f")+draw(-.5, .5)
            a = draw(lo, hi)
            u = (du*c+dv*s)/a
            v = dv*c-du*s
            amount = draw(.47, 1.)*accept
            if family == "fibre":
                width = draw(.31, .81)
                v += (u*u-.4)*draw(-1.22, 1.22)
                mask = _smooth(width+.53-abs(v))*_smooth((1.-abs(u))*a)
                gain = mask*amount
                height = gain*draw(.00025, .00072)
                pigment = fibre
            else:
                # A clipped facet and off-centre crown break the circular
                # outline of the long axis. Subtexel edges are antialiased.
                b = a*draw(.42, .97)
                v = v/b+.20*u*u*draw(-1., 1.)
                edge = np.maximum(np.sqrt(u*u+v*v),
                                  np.maximum(abs(.75*u+.93*v), -.99*u+.58*v))
                mask = _smooth((1.-edge)*np.maximum(1., b)+.47)
                gain = amount*mask
                if family == "pore":
                    height = -.0009*gain
                    pigment = dark
                else:
                    lid = np.clip(1.-.40*edge+draw(-.29, .29)*u, 0., 1.)
                    height = gain*lid*np.minimum(.0048, a*PITCH*.28)
                    pigment = light if family == "chalk" else dark
            points, pixels = np.nonzero(gain > 0.)
            row = (j[points, 0]+y[pixels]) % SIZE
            col = (i[points, 0]+x[pixels]) % SIZE
            np.maximum.at(pigment, (row, col), gain[points, pixels])
            np.add.at(bump, (row, col), height[points, pixels])
    return light, dark, fibre, bump


def _encode(v):
    return np.rint(255.*np.clip(v, 0., 1.)).astype("u1")


def _plane(channel):
    # Decode exactly as the native bilinear colour sampler will before
    # compensating the tint. This preserves mean linear reflectance.
    v = np.clip(channel, .015, 1.)
    srgb = _encode(np.where(v <= .0031308, 12.92*v, 1.055*v**(1./2.4)-.055))
    q = srgb.astype("f")/255.
    mean = np.mean(np.where(q <= .04045, q/12.92, ((q+.055)/1.055)**2.4), dtype=float)
    return srgb, mean


def _normal_planes(z):
    maps = np.full((3, SIZE, SIZE, 4), 255, "u1")
    # Periodic central differences, with +V north in the texture frame.
    du = (np.roll(z, 1, 1)-np.roll(z, -1, 1))/(2.*PITCH)
    dv = (np.roll(z, 1, 0)-np.roll(z, -1, 0))/(2.*PITCH)
    # Suppress only the steepest overlapping fragments before normalising.
    slope = np.maximum(1., np.sqrt(du*du+dv*dv)/.76)
    du, dv = du/slope, dv/slope
    inv = 1./np.sqrt(1.+du*du+dv*dv)
    for i, component in enumerate((du*inv, dv*inv, inv)):
        maps[1, :, :, i] = _encode(.5+.5*component)
    return maps


def _crumbs(rng, patch, clod, fines, grit):
    """Irregular scales of drying clay, 3–14 cm across with broken rims.

    The jittered cell field wraps at both edges. Warp the sampling position
    before comparing distances, so joins and corners weather together.
    """
    count = 72
    grain = rng.uniform(.05,.95,(count,count,2)).astype('f')
    seed = rng.uniform(-1.,1.,(count,count)).astype('f')
    cp = ((np.arange(SIZE,dtype='f')+.5)*(count/SIZE))
    colour = np.empty_like(patch)
    fissure = np.empty_like(patch)
    relief = np.empty_like(patch)
    for start in range(0,SIZE,128):
        r = slice(start,start+128)
        u = cp[None,:]+.138*clod[r]+.051*fines[r]+.019*grit[r]
        v = cp[r,None]+.167*fines[r]+.04*grit[r]+.33*patch[r]
        x,y = np.floor(u).astype('i'),np.floor(v).astype('i')
        u -= x
        v -= y
        first = second = np.full_like(u,10.)
        age = np.zeros_like(u)
        for j in (-1,0,1):
            for i in (-1,0,1):
                k = (y+j)%count,(x+i)%count
                a,b = np.moveaxis(grain[k],-1,0)
                d = (a+i-u)**2 + (b+j-v)**2
                second = np.minimum(second,np.maximum(first,d))
                age = np.where(d<first,seed[k],age)
                first = np.minimum(first,d)
        # Fill shallow joints with fines. Only fragments of the pattern
        # survive within patches that have degassed and dried out.
        seam = np.sqrt(second)-np.sqrt(first)
        exposed = _smooth(.26+.81*patch[r]+.84*clod[r]+.43*fines[r])
        dark = exposed*_smooth(1.17-10.4*seam+.29*grit[r])
        rim = exposed*_smooth(5.7*seam)
        colour[r] = age*(.28+.72*exposed)
        fissure[r] = dark
        relief[r] = .0038*rim*(.6+.34*age)-.0027*dark
    return colour,fissure,relief


def material():
    """Crushed chalk, occasional flint and short fibres in packed soil."""
    rng = np.random.default_rng(13680903)
    patch = _noise(rng, 21)
    chalk, flint, straw, z = _inclusions(rng, patch)
    clod = _noise(rng, 81)
    fines = _noise(rng, 231)
    grit = _noise(rng, 527)
    sand = _noise(rng, 1193)
    shard, seam, relief = _crumbs(rng,patch,clod,fines,grit)
    # Small, unevenly broken crumbs over a granular matrix. Heights are in m.
    z += relief+.00158*clod+.00119*fines+.00091*grit+.00061*sand
    z += .00095*_smooth((.67*fines+.68*grit+.28*sand-.28)*2.9)
    maps = _normal_planes(z)
    gain = (1.+.107*patch+.121*clod+.124*fines+.161*grit+.187*sand
            +.71*chalk-.49*flint+.47*straw+.23*shard-.41*seam)
    gains = []
    for channel, mineral, stem in ((0, -.045, .105), (1, .006, .024), (2, .104, -.21)):
        tint = .528*gain*(1.+mineral*(chalk+.46*patch+.65*shard)+stem*straw)
        colour, mean = _plane(tint)
        gains.append(mean)
        maps[0, :, :, channel] = colour
    maps[2, :, :, 1] = _encode(.933+.064*sand-.156*chalk-.21*flint-.07*straw
                              +.057*shard-.094*seam)
    maps[2, :, :, 2] = 0
    return maps, np.asarray(gains, "f"), float(np.mean(maps[2, :, :, 1])/255.)


def _fibres(rng, clusters, leaves, length, width, flow, *, twist=.19):
    """Rasterise tufts of curved, tapering blades on a seamless torus.

    Walk each blade in subtexel steps. Four samples around the centreline
    give thin tips without the area cost of diagonal bounding boxes.
    """
    tile = np.zeros(SIZE*SIZE, "f")
    t = np.linspace(0., 1., 1+int(1.38*length), dtype="f")
    bend = 4.*t*(1.-t)
    taper = (1.-.66*t**2)*(.74+.26*_smooth(5.*t))
    for first in range(0, clusters, 768):
        n = min(clusters-first, 768)
        i, j = rng.integers(0, SIZE, (2, n))

        def draw(lo, hi):
            return rng.uniform(lo, hi, (n*leaves, 1)).astype("f")

        # Neighbouring stems tend to travel together. Each crown has a
        # different opening angle and each tip departs from that bearing.
        direction = flow[j, i]*2.08+rng.uniform(-1.87, 1.87, n).astype("f")
        angle = np.repeat(direction, leaves)[:, None]+draw(-1.12, 1.12)
        c, s = np.cos(angle), np.sin(angle)
        size = length*draw(.37, 1.)
        u, v = size*t, size*draw(-twist, twist)*bend
        x = np.repeat(i, leaves).astype("f")[:, None]+draw(-1.8, 1.8)+u*c-v*s
        y = np.repeat(j, leaves).astype("f")[:, None]+draw(-1.8, 1.8)+u*s+v*c
        a, b = np.floor(x).astype("i4"), np.floor(y).astype("i4")
        x -= a.astype("f")
        y -= b.astype("f")
        radius = width*draw(.56, 1.)*taper+.54
        amount = draw(.37, 1.)*(.78+.22*t)
        for dx, dy in ((0, 0), (1, 0), (1, 1), (0, 1)):
            d = np.sqrt((x-dx)**2+(y-dy)**2)
            weight = amount*_smooth((radius-d)*1.46)
            index = ((b+dy) % SIZE)*SIZE+(a+dx) % SIZE
            np.maximum.at(tile, index, weight)
    return tile.reshape((SIZE, SIZE))


def splash(ground, drift):
    """Darker earth and a little live turf in breaks along the drip line.

    Affect only the surface of the chosen patches. Keep cover lookup,
    traffic, planting tests and the terrain itself independent of this.
    """
    from holding_ground import _noise, _smooth, _tint
    x, y = ground.xyz[:, :2].T
    influence = drift(x, y)
    ids = np.flatnonzero(influence > 0.)
    if not len(ids):
        return
    x, y, weight = x[ids], y[ids], influence[ids]
    veil = _noise(x, y, .234, 4213)
    grit = _noise(x+.043*veil, y, .079, 5308)
    moss = _smooth(-.87, .6, grit+.71*veil)
    # Use the measured colour/roughness mixture of the two native ground
    # tiles for this amount of turf. No precomputed contact shadow.
    top = ground.surface[ids]
    soil = _tint([.069, .047, .027], [.117, .108, .041], moss)
    top[:, :3] = _tint(top[:, :3], soil, weight*(.73+.13*moss))
    top[:, 4] += weight*(.727+.133*moss-top[:, 4])
    ground.surface[ids] = top
    turf = ground.sward[ids]
    ground.sward[ids] += weight*np.maximum(0., .282+.541*moss-turf)


def sward_material():
    """Low grazed regrowth, darker runners and loose cut grass over roots."""
    rng = np.random.default_rng(13680512)
    flow = _noise(rng, 26)
    roots = _fibres(rng, 24000, 3, 14., .82, flow, twist=.34)
    fresh = _fibres(rng, 53000, 4, 22., .91, flow)
    spent = _fibres(rng, 23500, 2, 29., .71, flow, twist=.25)
    soil = _noise(rng, 96)
    clump = _noise(rng, 253)
    leaf = _noise(rng, 590)
    grit = _noise(rng, 1351)
    # A raised rib of green growth, with flat brown stems pressed between.
    live = fresh*(.91+.09*clump)
    dry = spent*(1.-.64*fresh)
    base = roots*(1.-.82*fresh)*(1.-.64*spent)
    z = (.00176*soil+.0016*clump+.00082*leaf+.00048*grit+
         .0031*live+.00187*dry+.00093*base)
    maps = _normal_planes(z)
    gain = .507*(.82+.135*soil+.19*clump+.133*leaf+.162*grit+.082*flow
                 +.58*live+.77*dry-.4*base)
    gains = []
    for channel, green, stem, root in (
            (0, -.14, .25, .19), (1, .11, .009, -.14), (2, -.09, -.053, -.10)):
        tint = gain*(1.+green*live+stem*dry+root*base)
        colour, mean = _plane(tint)
        gains.append(mean)
        maps[0, :, :, channel] = colour
    maps[2, :, :, 1] = _encode(.964+.041*grit-.128*live-.065*dry+.015*base)
    maps[2, :, :, 2] = 0
    return maps, np.asarray(gains, "f"), float(np.mean(maps[2, :, :, 1])/255.)


def _target(data, triangles):
    start, match = 0, []
    for part in data["parts"]:
        end = start+part["triangles"]
        if end <= start or end > len(triangles):
            raise ValueError("Invalid part range for the ground export")
        if part["name"] == Ground.mesh_name:
            match.append((start, end))
        start = end
    if start != len(triangles) or len(match) != 1:
        raise ValueError("Expected one complete indexed holding surface")
    a, b = match[0]
    used = np.unique(triangles[a:b])
    if used[-1] >= data["vertices"] or len(used) != int(used[-1])-int(used[0])+1:
        raise ValueError("Non-contiguous ground vertices")
    for other in (triangles[:a], triangles[b:]):
        if np.any((other >= used[0]) & (other <= used[-1])):
            raise ValueError("The ground shares vertices with another part")
    return slice(int(used[0]), int(used[-1])+1)


def apply(path, data, ground=None):
    """Write the native V01 records. Omit ground for a single soil record."""
    stem = Path(path)
    mesh = stem.with_suffix(".bin")
    target = stem.with_suffix(".maps")
    if data.get("maps"):
        raise ValueError("Apply ground detail only to an untextured bench export")
    n, m = data["vertices"], data["triangles"]
    if n < 3 or m < 1 or mesh.stat().st_size != n*64+m*12:
        raise ValueError("Invalid BlenderCLI mesh length")
    triangles = np.memmap(mesh, "<u4", "r", offset=n*64, shape=(m, 3))
    span = _target(data, triangles)
    del triangles
    vertices = np.memmap(mesh, "<f4", "r+", shape=(n, 16))
    v = vertices[span]
    if (not np.isfinite(v).all() or np.any(v[:, 14] != -1.) or
            np.any(v[:, 15] != 0.) or np.any(v[:, 11] != 0.)):
        raise ValueError("The ground must be unmapped, opaque and non-emissive")
    # Rotate the tile relative to the lane. Warp both axes a little, keeping
    # the Jacobian positive. The renderer wraps at the tap, after interpolation.
    x, y = v[:, 0], v[:, 1]
    u = (.8*x+.6*y+.061*np.sin(.87*x+.42*y)+.074*np.sin(.36*y))/PERIOD
    w = (.8*y-.6*x+.054*np.sin(.99*y-.35*x)+.082*np.cos(.43*x))/PERIOD
    maps, mean, rough = material()
    paired = ground is not None
    if paired:
        weight = np.asarray(ground.sward, "f")
        if (len(weight) != len(v) or not np.array_equal(ground.xyz, v[:, :3])
                or not np.all((weight >= 0.) & (weight <= 1.))):
            raise ValueError("Ground material weights must belong to this mesh")
        turf, mean2, rough2 = sward_material()
        # The tint and roughness modulate the sampled mixture at a point.
        # Compensate them for the mean values of that same mixture.
        mean = mean+(mean2-mean)*weight[:, None]
        rough = rough+(rough2-rough)*weight
    compensated = v[:, 8:11]/mean
    if np.min(compensated) < 0. or np.max(compensated) > 2.:
        raise ValueError("Compensated ground colour outside the native range")
    header = struct.pack("<II", SIZE, SIZE)
    digest = sha256(header)
    digest.update(maps)
    with target.open("wb") as f:
        f.write(header)
        f.write(maps)
        if paired:
            # Consecutive records. The shader derives the second word offset
            # from the first header. No alignment padding belongs in between.
            f.write(header)
            f.write(turf)
            digest.update(header)
            digest.update(turf)
    if paired:
        # A strictly negative tag keeps both materials opaque. The signed
        # weight interpolates across the existing mesh without split seams.
        v[:, 15] = -1.-weight
        data["sward"] = True
    v[:, 12], v[:, 13], v[:, 14] = u, w, 0.
    v[:, 8:11] = compensated
    v[:, 3] = np.minimum(1., v[:, 3]/rough)
    vertices.flush()
    data["maps"] = True
    print("GROUND MAP", target, SIZE, "vertices", len(v),
          "next word", target.stat().st_size//4, "SHA-256", digest.hexdigest())
    return digest.hexdigest()
