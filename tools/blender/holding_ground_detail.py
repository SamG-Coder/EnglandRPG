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
from holding_detail import sample, relief


SIZE = 2048
PERIOD = 6.144
PITCH = PERIOD/SIZE


def _noise(rng, count, side=SIZE):
    """Smooth periodic noise. A texel centre is half a step into the tile."""
    field = rng.uniform(-1., 1., (count, count)).astype("f")
    x = (np.arange(side, dtype="f")+.5)*(count/side)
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
    """Partly buried chalk, loam crumbs, small hollows and bent dry fibres.

    Work in texel units on a torus. One shape crosses an atlas boundary as
    easily as a mesh edge. Each mark has its own shape, tilt and exposure.
    """
    cut_rng = np.random.default_rng(211368)
    fracture = .75*_noise(cut_rng, 1147)+.46*_noise(cut_rng, 507)
    light = np.zeros((SIZE, SIZE), "f")
    dark = np.zeros_like(light)
    fibre = np.zeros_like(light)
    bump = np.zeros_like(light)
    pressed = np.zeros_like(light)
    for family, count, lo, hi in (
        ("pore", 29_000, .62, 1.8),
        ("earth", 19_200, .91, 3.62),
        ("chalk", 22_000, .79, 2.81),
        ("chalk", 1_875, 2.85, 5.34),
        ("chalk", 235, 5.34, 8.4),
        ("fibre", 3_230, 4., 13.),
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
            if family == "chalk":
                chance = (.125+.864*density)*(.68 if lo > 5. else 1.)
            elif family == "earth":
                chance = .92-.46*density
            elif family == "fibre":
                chance = .91-.52*density
            else:
                chance = .74
            accept = draw(0., 1.) < chance
            angle = draw(0., 2.*np.pi)
            c, s = np.cos(angle), np.sin(angle)
            du, dv = x.astype("f")+draw(-.5, .5), y.astype("f")+draw(-.5, .5)
            a = draw(lo, hi)
            u = (du*c+dv*s)/a
            v = dv*c-du*s
            amount = draw(.47, 1.)*accept
            if family == "fibre":
                width = draw(.43, .95)
                v += (u*u-.4)*draw(-1.22, 1.22)
                mask = _smooth(width+.53-abs(v))*_smooth((1.-abs(u))*a)
                gain = mask*amount
                height = gain*draw(.00025, .00072)
                pigment = fibre
            else:
                # Break two arrises across the grain of a loosened flake.
                # The fractured lips meet its own inclined upper plane.
                b = a*draw(.4, .94)
                v = v/b+.168*u*u*draw(-1., 1.)
                edge = np.sqrt(u*u+v*v)
                if family == "chalk":
                    cut = np.maximum(abs(.68*u+v*draw(.57, 1.18)), -.94*u+.72*v)
                    edge = np.maximum.reduce((.962*edge, cut, u+draw(-.97, -.15)*v,
                                              draw(-.66, .12)*u-v))
                    # Some thicker pieces have a partial split where the
                    # exposed face has broken away from a smaller flake.
                    if lo > 2.8:
                        split = u+draw(-.48, .48)+v*draw(-.52, .52)
                        nick = _smooth(1.16-abs(split)*a)*_smooth(
                            (v+draw(-.66, 1.))*b)*draw(.0, 1.)
                        edge += np.maximum(.0, 1.-edge)*nick*.86
                    # Crumbling edges interrupt even the larger faces.
                    grit = fracture[(j+y) % SIZE, (i+x) % SIZE]
                    edge += (.019+.704/b)*grit*_smooth(2.*edge-.65)
                mask = _smooth((1.-edge)*np.maximum(1., b)+.47)
                gain = amount*mask
                if family == "pore":
                    height = -.00151*gain
                    pigment = dark
                elif family == "earth":
                    height = gain*(1.-.53*edge)*np.minimum(.0056, a*PITCH*.42)
                    pigment = dark
                else:
                    plane = .77+draw(-.35, .35)*u+draw(-.31, .31)*v
                    shoulder = 1.72-1.29*edge+draw(-.19, .19)*v
                    ridge = np.maximum(.09, np.minimum(plane, shoulder))
                    height = mask*ridge*np.minimum(.0087, a*PITCH*.36)
                    gain = np.minimum(1., gain*(1.24+.19*ridge+.21*grit))
                    if lo > 2.8:
                        # Bury one edge of a chip and work fine
                        # earth back into its split. The depressed collar
                        # and its darker silt follow the same outline.
                        bury = _smooth(.36+.75*u-.28*v+.26*grit)
                        bevel = _smooth(2.75*(edge-.52))
                        loss = .24*bevel+.33*bury+.26*nick
                        height *= 1.-.79*loss
                        gain *= 1.-.68*loss
                        collar = _smooth(1.13-abs(edge-.97)*5.9)
                        collar *= (.11+.84*bury)*accept
                        k, p = np.nonzero(collar > 0.)
                        rc = (j[k, 0]+y[p]) % SIZE, (i[k, 0]+x[p]) % SIZE
                        np.maximum.at(pressed, rc, collar[k, p])
                    pigment = light
            points, pixels = np.nonzero(gain > 0.)
            row = (j[points, 0]+y[pixels]) % SIZE
            col = (i[points, 0]+x[pixels]) % SIZE
            np.maximum.at(pigment, (row, col), gain[points, pixels])
            if family == "pore":
                np.minimum.at(bump, (row, col), height[points, pixels])
            else:
                np.maximum.at(bump, (row, col), height[points, pixels])
    return light, np.maximum(dark, .92*pressed), fibre, bump-.00305*pressed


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
    """Weathered chalk in silty earth, with discontinuous dry crust."""
    rng = np.random.default_rng(13680903)
    patch = _noise(rng, 21)
    marl = _noise(rng, 12)
    clod = _noise(rng, 81)
    fines = _noise(rng, 231)
    grit = _noise(rng, 527)
    sand = _noise(rng, 1193)
    # Group small fragments around the exposed, fractured beds. In
    # denser soil leave occasional streaks of pale chalk meal instead.
    exposed = _smooth(.44+.83*patch+.67*marl+.65*clod+.32*fines)
    chalk, earth, straw, raised = _inclusions(rng, exposed)
    shard, seam, crust = _crumbs(rng, patch-.41*marl, clod, fines, grit)
    powder = _smooth(.14+.42*patch+.71*clod+.56*fines+.35*grit+.29*sand)
    meal = exposed*powder
    loam = _smooth(.03-.48*marl-.61*patch+.53*clod+.37*fines+.43*grit)
    # The compacted bed keeps its fine mineral structure. Loose material
    # gathers in patches, and stops at the exposed tops of chalk chips.
    bare = 1.-chalk
    warp = (.007*patch+.012*marl, .014*patch-.007*marl)
    fleck, bed, drag = sample('path', bare.shape, (2, 2), warp)
    rind, lump, powder_gloss = sample('clod', bare.shape, (3, 3), warp)
    loose = _smooth(.26+.39*clod-.16*patch-.41*marl+.19*fines)*bare
    layer = bed+.52*lump*loose
    bump = relief(layer, (PITCH, PITCH), .241)*bare
    # Keep larger faces as distinct planes. The matrix no longer rises
    # through a broken chip, nor do their heights add at overlaps.
    z = .00227*clod+.00146*fines+.00165*marl
    z += (.00071*grit+.00033*sand+.52*crust+.00125*powder)*bare+raised+bump
    maps = _normal_planes(z)
    # Relief above the broader bed, normalised to a local depth interval.
    lift = .00071*grit+.00033*sand+.00125*(powder-.33)+raised+bump
    maps[1, :, :, 3] = np.clip(_encode(.5+lift/.013), 1, 254)
    value = (1.+.053*patch+.041*marl+.089*clod+.071*fines+.064*grit+
             .064*sand+.063*shard-.193*seam-.45*earth+.112*meal-.102*loam)
    value *= np.exp(.223*fleck+.312*loose*rind)
    # Allow more room in the blue channel to retain the cooler chalk
    # against the warmer soil after per-channel vertex compensation.
    gains = []
    for i, base, lime, dry, humus in ((0, .257, .934, .644, .027),
                                     (1, .238, .929, .518, -.056),
                                     (2, .176, .911, .286, -.11)):
        body = base*value*(1.+humus*(loam-1.48*meal-.51*shard))
        facet = lime*(.775+.044*patch+.079*grit+.081*sand+.068*rind)
        tint = body+(facet-body)*chalk
        tint += (dry-tint)*straw
        maps[0, :, :, i], mean = _plane(tint)
        gains.append(mean)
    maps[2, :, :, 1] = _encode(.934+.06*sand-.088*chalk-.106*earth-.07*straw
                              +.036*shard-.123*seam-.09*loam+.036*drag+.031*loose*powder_gloss)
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
        direction = flow[j, i]*2.08+rng.uniform(-.94, .94, n).astype("f")
        angle = np.repeat(direction, leaves)[:, None]+draw(-.67, .67)
        c, s = np.cos(angle), np.sin(angle)
        size = length*draw(.37, 1.)
        u, v = size*t, size*draw(-twist, twist)*bend
        x = np.repeat(i, leaves).astype("f")[:, None]+draw(-1.8, 1.8)+u*c-v*s
        y = np.repeat(j, leaves).astype("f")[:, None]+draw(-1.8, 1.8)+u*s+v*c
        a, b = np.floor(x).astype("i4"), np.floor(y).astype("i4")
        x -= a.astype("f")
        y -= b.astype("f")
        radius = width*draw(.56, 1.)*taper+.54
        amount = draw(.53, 1.)*(.67+.33*np.sqrt(t))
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


def _rosettes(rng, exposed):
    """A few broad, folded leaves at the level of the grazed turf.

    Use a local frame per blade. Width peaks beyond the middle, and
    each blade has a slightly different bend, tilt and raised midrib.
    """
    green, height = np.zeros_like(exposed), np.zeros_like(exposed)
    dy, dx = np.mgrid[-29:30, -29:30].reshape(2, -1)
    x, y = dx.astype("f"), dy.astype("f")
    for _ in range(24):
        n = 32
        origin = rng.integers(0, SIZE, (2, n))
        j, i = np.repeat(origin, 6, axis=1)
        phase = np.repeat(rng.uniform(-np.pi, np.pi, n), 6)
        size = np.repeat(rng.uniform(.56, 1., n), 6)

        def draw(lo, hi):
            return rng.uniform(lo, hi, (n*6, 1)).astype("f")

        angle = (phase+np.arange(n*6)%6*2.4)[:, None].astype("f")+draw(-.44, .44)
        c, s = np.cos(angle), np.sin(angle)
        length = size[:, None].astype("f")*draw(15., 27.)
        t = np.clip((c*x+s*y)/length, .0, 1.)
        curve = 4.*t*(1.-t)
        width = draw(1.3, 2.9)*(.23+.87*curve)*(.55+.66*t)
        v = c*y-s*x+draw(-2.3, 2.3)*curve
        u = c*x+s*y
        opacity = _smooth(.61+width-abs(v))*_smooth(u+.52)*_smooth(length-u+.52)
        ridge = _smooth(1.18-abs(v))
        strength = draw(.41, 1.)*(1.-.83*exposed[j, i, None])
        gain = strength*opacity*(.81+.19*ridge+.11*curve)
        lift = opacity*(.0012+.0027*curve+.0013*ridge)
        k, p = np.nonzero(gain > .025)
        rc = (j[k]+dy[p]) % SIZE, (i[k]+dx[p]) % SIZE
        np.maximum.at(green, rc, gain[k, p])
        np.maximum.at(height, rc, (lift*strength)[k, p])
    return green, height


def sward_material():
    """Broken greensward with short crowns, wiry runners and dry blades."""
    from holding_sward import finish
    rng = np.random.default_rng(13680512)
    bend = _noise(rng, 17)
    flow = .98*bend+.47*_noise(rng, 53)
    soil = _noise(rng, 91)
    clump = _noise(rng, 244)
    leaf = _noise(rng, 596)
    grit = _noise(rng, 1341)
    wash = _noise(rng, 26)
    # Leave small windows onto darker soil. Retain pale broken stems and
    # fine runners between groups of live blades, including at their toes.
    earth = _smooth(.003+.68*wash+.68*soil+.623*clump+.21*leaf)
    roots = _fibres(rng, 29800, 3, 14., .85, flow, twist=.37)
    green = _fibres(rng, 38600, 4, 24., .97, flow, twist=.156)
    spent = _fibres(rng, 14500, 3, 33., .95, flow, twist=.14)
    broad, ridge = _rosettes(rng, earth)
    fresh = green*(1.-.89*earth)*(.94+.12*clump)
    dry = spent*(1.-.74*fresh)*(.83+.25*bend)
    base = roots*(1.-.83*fresh)*(1.-.58*dry)
    z = (.00332*soil+.00219*clump+.00104*leaf+.000679*grit-.00233*earth+
         .00398*fresh+.00259*dry+.00173*base+ridge)
    maps = _normal_planes(z)
    # Colours are separately compensated for the broad vertex tint. Wet
    # earth and old runners stay warm, with cooler green at the crowns.
    gain = .96+.151*soil+.163*clump+.172*leaf+.189*grit+.076*bend
    for channel, mat, soil_rgb, root, straw, blade, crown in (
            (0, .37, .285, .22, .773, .449, .399),
            (1, .384, .227, .169, .61, .642, .651),
            (2, .346, .275, .201, .601, .372, .38)):
        body = mat+(soil_rgb-mat)*earth
        body += (root-body)*base
        body += (straw-body)*dry
        body += (blade-body)*fresh
        body += (crown-body)*broad
        maps[0, :, :, channel], _ = _plane(gain*body)
    maps[2, :, :, 1] = _encode(.963+.04*grit-.155*fresh-.073*dry+.013*base
                              -.121*earth-.145*broad)
    maps[2, :, :, 2] = 0
    return finish(maps)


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
    # Vary the lay across a field without extra taps or per-frame jitter.
    # The broad, non-commensurate bends offset repeated crowns. Derivatives
    # stay small so the paired soil and turf retain their metre scale.
    x, y = v[:, 0], v[:, 1]
    u = (.8*x+.6*y+.061*np.sin(.87*x+.42*y)+.074*np.sin(.36*y)
         +.316*np.sin(.202*x-.134*y)+.029*np.cos(.945*x+1.77*y))/PERIOD
    w = (.8*y-.6*x+.054*np.sin(.99*y-.35*x)+.082*np.cos(.43*x)
         +.293*np.cos(.167*x+.221*y)+.023*np.sin(2.04*x-.51*y))/PERIOD
    maps, mean, rough = material()
    paint = v[:, 8:11]
    paired = ground is not None
    if paired:
        from holding_sward import pigment
        weight = np.asarray(ground.sward, "f")
        if (len(weight) != len(v) or not np.array_equal(ground.xyz, v[:, :3])
                or not np.all((weight >= 0.) & (weight <= 1.))):
            raise ValueError("Ground material weights must belong to this mesh")
        turf, mean2, rough2 = sward_material()
        paint = paint*pigment(weight)
        # The tint and roughness modulate the sampled mixture at a point.
        # Compensate them for the mean values of that same mixture.
        mean = mean+(mean2-mean)*weight[:, None]
        rough = rough+(rough2-rough)*weight
    compensated = paint/mean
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
