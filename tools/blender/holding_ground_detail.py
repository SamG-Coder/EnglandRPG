"""Pack an opaque, repeating ground material after the BlenderCLI export.

Broad colour, compaction and slope are already present in the indexed ground.
The three V01 planes add millimetre relief and mineral variation. They contain
no camera, shadow, irradiance or occlusion data.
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


def material():
    rng = np.random.default_rng(13680903)
    patch = _noise(rng, 21)
    chalk, flint, straw, z = _inclusions(rng, patch)
    clod = _noise(rng, 81)
    fines = _noise(rng, 231)
    grit = _noise(rng, 527)
    sand = _noise(rng, 1193)
    # Small, unevenly broken crumbs over a granular matrix. Heights are in m.
    z += .00114*clod+.00104*fines+.00082*grit+.00059*sand
    z += .00086*_smooth((.67*fines+.68*grit+.28*sand-.28)*2.9)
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
    gain = (1.+.084*patch+.14*clod+.132*fines+.13*grit+.175*sand
            +.53*chalk-.46*flint+.32*straw)
    gains = []
    for channel, mineral, stem in ((0, -.045, .105), (1, .006, .024), (2, .104, -.21)):
        tint = .612*gain*(1.+mineral*(chalk+.27*patch)+stem*straw)
        colour, mean = _plane(tint)
        gains.append(mean)
        maps[0, :, :, channel] = colour
    maps[2, :, :, 1] = _encode(.944+.072*sand-.119*chalk-.19*flint-.07*straw)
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


def apply(path, data):
    """Modify only the ground's material fields and emit its V01 sidecar."""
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
    compensated = v[:, 8:11]/mean
    if np.min(compensated) < 0. or np.max(compensated) > 2.:
        raise ValueError("Compensated ground colour outside the native range")
    header = struct.pack("<II", SIZE, SIZE)
    digest = sha256(header)
    digest.update(maps)
    with target.open("wb") as f:
        f.write(header)
        f.write(maps)
    v[:, 12], v[:, 13], v[:, 14] = u, w, 0.
    v[:, 8:11] = compensated
    v[:, 3] = np.minimum(1., v[:, 3]/rough)
    vertices.flush()
    data["maps"] = True
    print("GROUND MAP", target, SIZE, "vertices", len(v),
          "next word", target.stat().st_size//4, "SHA-256", digest.hexdigest())
    return digest.hexdigest()
