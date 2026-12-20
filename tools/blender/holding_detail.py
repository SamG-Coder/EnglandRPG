"""Measured small-scale variation in the existing material charts.

The three signed fields describe log luminance, integrable height and
roughness. They travel through the same periodic coordinates. Relief is
in metres before the exporter's tangent derivatives, so a warped fibre
also bends its specular response. None of these channels carries lighting.
See tools/materials/bake.py and assets/surfaces/README.md.
"""
from pathlib import Path

import numpy as np

BANK = Path(__file__).resolve().parents[2]/'assets'/'surfaces'


def _shrink(samples, axis, footprint):
    """Integrate source texels along a single chart axis before decimation."""
    while footprint > 1.45 and samples.shape[axis] % 2 == 0:
        a = np.moveaxis(samples, axis, 0)
        samples = np.moveaxis(.5*(a[::2]+a[1::2]), 0, axis)
        footprint *= .5
    return samples


def _addresses(x, n):
    x = x*n-.5
    at = np.floor(x).astype('i')
    return at % n, (at+1) % n, x-at.astype('f')


def sample(name, shape, repeats=(1, 1), warp=(0., 0.)):
    """Return three unit-scale fields on a periodic height-by-width grid.

    Repeats are integers. Warp is a displacement in *destination* UVs.
    Integer wraps on the chart therefore remain exact even at a knot.
    """
    h, w = shape
    rx, ry = repeats
    if rx <= 0 or ry <= 0 or int(rx) != rx or int(ry) != ry:
        raise ValueError('surface samples require whole positive repeats')
    with np.load(BANK/(name+'.npz'), allow_pickle=False) as archive:
        src = archive['field'].astype('f')/6.
    src = _shrink(src, 1, src.shape[1]*ry/h)
    src = _shrink(src, 2, src.shape[2]*rx/w)
    du, dv = warp
    u = ((np.arange(w, dtype='f')[None, :]+.5)/w+du)*rx
    v = ((np.arange(h, dtype='f')[:, None]+.5)/h+dv)*ry
    x, right, fx = _addresses(u, src.shape[2])
    y, down, fy = _addresses(v, src.shape[1])
    out = np.empty((3, h, w), 'f')
    for target, plane in zip(out, src):
        top = plane[y, x]*(1.-fx)+plane[y, right]*fx
        bottom = plane[down, x]*(1.-fx)+plane[down, right]*fx
        target[:] = top+(bottom-top)*fy
        target -= target.mean(dtype=float)
        target /= max(.28, target.std(dtype=float))
    return out


def relief(height, pitch, rms):
    """Set the slope budget on the destination lattice, without embossing RGB."""
    xx = (np.roll(height, 1, 1)-np.roll(height, -1, 1))/(2.*pitch[0])
    yy = (np.roll(height, 1, 0)-np.roll(height, -1, 0))/(2.*pitch[1])
    scale = np.sqrt(np.mean(xx*xx+yy*yy, dtype=float))
    return height*np.float32(rms/max(scale, 1.e-7))
