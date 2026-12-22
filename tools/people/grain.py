"""Noise, marks and chart tools for the paint of a person.

Everything random is a function of the rest position in millimetres, so charts
meet without a seam and a second run gives the same bytes.
"""

from concurrent.futures import ThreadPoolExecutor

import numpy as np
from exterior import HEIGHT, SIDE
from scipy import ndimage, sparse

# Optical density per unit of melanin and blood in linear RGB.
MELANIN = np.array([0.32, 0.55, 0.88], "f4")
BLOOD = np.array([0.07, 0.80, 0.56], "f4")
# Rows where the charts of the head, the eyes and the hands end.
HEAD, EYE_ROWS, HANDS = 1024, 1280, 3328
# A turn that sets the cells of the noise across every axis of the body.
ASKEW = np.array(((0.738, 0.490, -0.463), (-0.218, 0.823, 0.524), (0.638, -0.286, 0.715)), "f4")


def smooth(a, b, x):
    x = np.clip((x - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def bell(x, w):
    return np.exp(-np.square(x / w))


def linear(c):
    c = c.astype("f4") / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def encoded(c):
    c = np.clip(c, 0, 1)
    c = np.where(c <= 0.0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - 0.055)
    return (c * 255 + 0.5).astype(np.uint8)


def lay(uv, values, faces, size=(HEIGHT, SIDE)):
    """Interpolate vertex values at the texel centres of every charted face."""
    out = np.full((size[0] * size[1], values.shape[1]), np.nan, "f4")
    p = uv.astype("f8") * (size[1], size[0]) - 0.5
    a, b, c = (p[faces[:, k]] for k in range(3))
    lo = np.maximum(np.ceil(np.minimum(np.minimum(a, b), c) - 1e-4), 0).astype(np.int64)
    hi = np.floor(np.maximum(np.maximum(a, b), c) + 1e-4).astype(np.int64)
    span = np.maximum(np.minimum(hi, (size[1] - 1, size[0] - 1)) - lo + 1, 0)
    count = span[:, 0] * span[:, 1]
    det = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
    count[np.abs(det) < 1e-9] = 0
    ends = np.cumsum(count)
    first = 0
    while first < len(faces):
        last = int(np.searchsorted(ends, (ends[first - 1] if first else 0) + 4_000_000)) + 1
        k = np.repeat(np.arange(first, min(last, len(faces))), count[first:last])
        start = np.repeat(ends[first:last] - count[first:last], count[first:last])
        step = np.arange(len(k)) + (ends[first - 1] if first else 0) - start
        x, y = lo[k, 0] + step % span[k, 0], lo[k, 1] + step // span[k, 0]
        dx, dy = x - a[k, 0], y - a[k, 1]
        v = (dx * (c[k, 1] - a[k, 1]) - dy * (c[k, 0] - a[k, 0])) / det[k]
        w = ((b[k, 0] - a[k, 0]) * dy - (b[k, 1] - a[k, 1]) * dx) / det[k]
        hit = (v > -1e-4) & (w > -1e-4) & (v + w < 1.0001)
        k, v, w = k[hit], v[hit, None].astype("f4"), w[hit, None].astype("f4")
        f = faces[k]
        out[y[hit] * size[1] + x[hit]] = (
            (1 - v - w) * values[f[:, 0]] + v * values[f[:, 1]] + w * values[f[:, 2]]
        )
        first = last
    return out.reshape(*size, -1)


def parted(f):
    """Evaluate a function of many points in a few threads."""

    def run(p, *args, **more):
        size = 400_000
        if len(p) <= size:
            return f(p, *args, **more)
        starts = range(0, len(p), size)

        def part(k):
            each = [a[k : k + size] if np.ndim(a) and len(a) == len(p) else a for a in args]
            return f(p[k : k + size], *each, **more)

        with ThreadPoolExecutor(4) as pool:
            return np.concatenate(list(pool.map(part, starts)))

    return run


def words(cell, salt):
    """Two rows of products per axis. Any corner of a cell then costs little."""
    keys = np.array([0x9E3779B1, 0x85EBCA77, 0xC2B2AE3D], np.uint32)
    low = cell.astype(np.uint32) * keys
    low[:, 2] += np.uint32(salt * 0x27D4EB2F & 0xFFFFFFFF)
    return low, low + keys


def stirred(low, high, k):
    """Uniform 32 bit words for corner k of every cell."""
    h = (high if k & 1 else low)[:, 0] ^ (high if k & 2 else low)[:, 1]
    h = h ^ (high if k & 4 else low)[:, 2]
    h ^= h >> np.uint32(15)
    h *= np.uint32(0x2C1B3C6D)
    h ^= h >> np.uint32(12)
    h *= np.uint32(0x297A2D39)
    return h ^ h >> np.uint32(15)


@parted
def noise(p, size, salt):
    """Smooth noise with unit variance. The cells are size millimetres wide."""
    q = p / np.float32(size) + np.float32(1000)
    cell = np.floor(q)
    f = (q - cell).astype("f4")
    f = f * f * f * (f * (f * 6 - 15) + 10)
    low, high = words(cell.astype(np.int32), salt)
    v = [stirred(low, high, k).astype("f4") for k in range(8)]
    for axis in range(3):
        w = f[:, axis]
        v = [a + (b - a) * w for a, b in zip(v[::2], v[1::2], strict=True)]
    return (v[0] * np.float32(2.0 / 2**32) - 1) * np.float32(2.497)


def strewn(p, salt):
    """Places for the noise of blotches, turned askew and bent a little. Its
    cells would otherwise show on a face as upright rectangles."""
    p = p @ ASKEW.T
    return p + 0.7 * np.stack([noise(p, 3.3, salt + k) for k in range(3)], axis=1)


@parted
def spots(p, size, salt, share, radius, edge=0.35):
    """Scattered marks with ragged outlines, 0 to 1. share may vary by point."""
    ragged = np.stack([noise(p, radius[1] * 0.9, salt + 7 + k) for k in range(3)], axis=1)
    p = p + ragged * radius[1] * 0.22
    q = p / size + 1000.0
    base = np.floor(q - 0.5).astype(np.int32)
    out = np.zeros(len(p), "f4")
    low, high = words(base, salt)
    other = words(base, salt + 1)
    for k in range(8):
        cell = base + np.array([k & 1, k >> 1 & 1, k >> 2])
        h = stirred(low, high, k)
        place = np.stack([(h >> np.uint32(s) & np.uint32(1023)) / 1023.0 for s in (0, 10, 20)], 1)
        g = stirred(*other, k)
        chance = (g & np.uint32(0xFFFF)).astype("f4") / 65535
        big = (g >> np.uint32(16) & np.uint32(255)).astype("f4") / 255
        dark = 0.45 + 0.55 * (g >> np.uint32(24)).astype("f4") / 255
        r = radius[0] + (radius[1] - radius[0]) * big * big
        d = np.linalg.norm(q - cell - place.astype("f4"), axis=1) * size / r
        out = np.maximum(out, dark * (chance < share) * (1 - smooth(1 - edge, 1 + edge, d)))
    return out


def blurred(field, inside, sigma):
    """Blur one or several layers within the chart only."""
    layers = field[..., None] if field.ndim == 2 else field

    def one(k):
        a = np.where(inside, layers[..., k], 0) if k >= 0 else inside
        return ndimage.gaussian_filter(a.astype("f4"), sigma, mode="constant")

    with ThreadPoolExecutor(4) as pool:
        weight, *found = pool.map(one, range(-1, layers.shape[2]))
    out = np.stack(found, -1) / np.maximum(weight, 1e-6)[..., None]
    return out.reshape(field.shape)


def spread(image, inside, reach=12):
    """Continue the paint a little past every chart border."""
    distance, at = ndimage.distance_transform_edt(~inside, return_indices=True)
    near = ~inside & (distance <= reach)
    image[near] = image[at[0][near], at[1][near]]
    return near


def meshed(t, size):
    """Averages over the neighbours of each vertex, and which vertices have any."""
    a, b = np.r_[t[:, 0], t[:, 1], t[:, 2]], np.r_[t[:, 1], t[:, 2], t[:, 0]]
    ends = np.r_[a, b], np.r_[b, a]
    link = sparse.coo_matrix((np.ones(2 * len(a)), ends), (size, size)).tocsr()
    degree = np.asarray(link.sum(1)).ravel()
    return sparse.diags(1 / np.maximum(degree, 1)) @ link, degree > 0
