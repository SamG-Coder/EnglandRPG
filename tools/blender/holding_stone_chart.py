"""Metric maps for closed stone courses with bevelled rims and fan caps."""
import numpy as np


def _unit(v):
    lengths = np.linalg.norm(v, axis=-1, keepdims=True)
    if np.any(lengths < 1.e-10):
        raise ValueError("collapsed dressed-stone chart")
    return v / lengths


def _paving(rings, xy):
    """Keep the walking surface at scale and continue over its chipped edge."""
    top = xy[:, -1]
    tangent = _unit(np.roll(top, -1, axis=1) - top)
    outward = np.stack((tangent[..., 1], -tangent[..., 0]), axis=-1)
    mitre = _unit(outward + np.roll(outward, 1, axis=1))
    radial = _unit(top - top.mean(axis=1, keepdims=True))
    # Blend towards a radial extension so a narrow bevel doesn't fan out.
    direction = .5*(mitre + radial)
    widths = np.linalg.norm(np.diff(rings, axis=1), axis=-1)
    # Turn back at the bottom bevel, where the paving meets its bedding.
    widths[:, 0] *= -1.
    offset = np.zeros(rings.shape[:-1])
    offset[:, :-1] = np.cumsum(widths[:, ::-1], axis=1)[:, ::-1]
    return top[:, None] + direction[:, None]*offset[..., None]


def _block(xy, z):
    """Wrap two connected pairs of faces along the measured perimeter."""
    count, layers, n = z.shape
    edge = np.linalg.norm(np.roll(xy, -1, axis=2) - xy, axis=-1)
    # Reverse at opposing corners. The two runs share their endpoints.
    # Split a small perimeter mismatch between the slightly chipped halves.
    corner = n//8
    runs = np.roll(edge, -corner, axis=2).reshape(count, layers, 2, n//2)
    length = runs.sum(axis=-1, keepdims=True)
    if np.any(length < 1.e-10):
        raise ValueError("collapsed dressed-stone perimeter")
    half = length.mean(axis=2, keepdims=True)
    runs *= half / length
    walk = np.cumsum(runs, axis=-1) - runs - .5*half
    walk[:, :, 1] *= -1.
    s = np.roll(walk.reshape(z.shape), corner, axis=2)
    return np.stack((s, z), axis=-1)


def course_chart(rings, centres, span, rise, thin):
    """Return metres, with the two end centres in the same order as row()."""
    up = _unit(rise)
    across = _unit(np.cross(up, span))
    frame = np.stack((np.cross(across, up), across, up), axis=-1)
    xyz = np.einsum("bmni,bij->bmnj", rings - centres[:, None, None], frame)
    xy = xyz[..., :2]
    uv = _paving(rings, xy) if thin else _block(xy, xyz[..., 2])
    ends = uv[:, [0, -1]].mean(axis=2)
    if not thin:
        # Preserve projected area on a planar bed. With the ring laid
        # flat, its centre sits 2*area/perimeter away from the edge.
        caps = xy[:, [0, -1]]
        following = np.roll(caps, -1, axis=2)
        perimeter = np.linalg.norm(following - caps, axis=-1).sum(axis=2)
        area2 = (caps[..., 0]*following[..., 1] - caps[..., 1]*following[..., 0]).sum(axis=2)
        ends[..., 1] += (area2 / perimeter)*[-1., 1.]
    return np.concatenate((uv.reshape(len(uv), -1, 2), ends), axis=1)


def place_courses(uv, layout, period):
    """Anchor each stone at the two cap centres of its existing chart."""
    for start, blocks in layout:
        count, stride, _ = blocks.shape
        target = uv[start:start + count*stride].reshape(blocks.shape)
        anchor = target[:, -2:].mean(axis=1, keepdims=True)
        target[:] = anchor + blocks/period
