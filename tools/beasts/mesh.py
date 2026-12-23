"""From the distance field to a closed mesh, and pictures of a mesh for judging a pose."""
import numpy as np
import torch
from PIL import Image

from field import read


def surface(field):
    """Triangles where the field is zero, for both halves of the body."""
    from skimage.measure import marching_cubes

    # Inside is negative, and the faces look outwards.
    v, t, _, _ = marching_cubes(read(field.value), 0.0, gradient_direction="descent")
    p = np.stack([np.interp(v[:, i], np.arange(len(a)), read(a)) for i, a in enumerate(field.axes)], 1)
    middle = v[:, 0] < 1e-6
    p[middle, 0] = 0
    other = np.where(middle, np.arange(len(p)), np.cumsum(~middle) - 1 + len(p))
    both = np.concatenate([p, p[~middle] * [-1, 1, 1]])
    return both, np.concatenate([t, other[t][:, ::-1]])


def reduce(p, t, count):
    """Fewer triangles where the body is smooth. The head and the hooves keep theirs."""
    import fast_simplification

    p, t = fast_simplification.simplify(p.astype(np.float32), t.astype(np.int32), target_count=count, agg=4)
    used, t = np.unique(t, return_inverse=True)
    p, t = np.asarray(p, float)[used], t.reshape(-1, 3)
    return p, t[area(p, t) > 1e-12]


def halve(p, t, near=0.0006):
    """His left half, cut clean along the middle."""
    p = p.copy()
    p[np.abs(p[:, 0]) < near, 0] = 0
    sign = np.sign(p[:, 0]).astype(int)
    s = sign[t]
    keep = [t[(s.min(1) >= 0) & (s.max(1) > 0)]]
    over = t[(s.min(1) < 0) & (s.max(1) > 0)]
    # The corner that is alone on its side comes first.
    s = sign[over]
    alone = np.where((s > 0).sum(1) == 1, np.argmax(s > 0, 1), np.argmax(s < 0, 1))
    a, b, c = (over[np.arange(len(over)), (alone + i) % 3] for i in range(3))
    ends = np.sort(np.concatenate([np.stack([a, b], 1), np.stack([a, c], 1)]), 1)
    key, which = np.unique(ends[:, 0].astype(np.int64) * len(p) + ends[:, 1], return_inverse=True)
    u, v = p[key // len(p)], p[key % len(p)]
    share = u[:, :1] / np.where(u[:, :1] == v[:, :1], 1, u[:, :1] - v[:, :1])
    cut = u + (v - u) * np.clip(share, 0, 1)
    cut[:, 0] = 0
    ab, ac = len(p) + which[: len(over)], len(p) + which[len(over) :]
    ab, ac = np.where(sign[b] == 0, b, ab), np.where(sign[c] == 0, c, ac)
    first = sign[a] > 0
    keep += [np.stack([a, ab, ac], 1)[first], np.stack([ab, b, ac], 1)[~first & (sign[b] > 0)], np.stack([ac, b, c], 1)[~first & (sign[c] > 0) & (sign[b] > 0)],
             np.stack([ab, c, ac], 1)[~first & (sign[b] <= 0) & (sign[c] > 0)]]
    p, t = np.concatenate([p, cut]), np.concatenate(keep)
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 2] != t[:, 0])]
    t = t[area(p, t) > 1e-12]
    used, t = np.unique(t, return_inverse=True)
    return p[used], t.reshape(-1, 3)


def split(p, t, longest):
    """Cut every edge in two that is longer than this, until there is none.

    On a wide smooth place the largest triangles would show at the border of a low light.
    """
    while True:
        e = np.sort(t[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 3, 2), 2)
        key, which = np.unique(e[..., 0].astype(np.int64) * len(p) + e[..., 1], return_inverse=True)
        which = which.reshape(-1, 3)
        a, b = key // len(p), key % len(p)
        cut = np.linalg.norm(p[a] - p[b], axis=1) > longest
        # Only the longest edge of a triangle is worth a cut, or thin ones would come out of it.
        size = np.linalg.norm(p[a] - p[b], axis=1)[which]
        want = np.zeros(len(key), bool)
        want[which[np.arange(len(t)), size.argmax(1)]] = True
        cut &= want
        if not cut.any():
            return p, t
        new = np.full(len(key), -1)
        new[cut] = np.arange(cut.sum()) + len(p)
        p = np.concatenate([p, (p[a[cut]] + p[b[cut]]) / 2])
        m = new[which]
        count = (m >= 0).sum(1)
        out = [t[count == 0]]
        for turn in range(3):
            i, j, k = (np.arange(3) + turn) % 3
            one = (count == 1) & (m[:, i] >= 0)
            out += [np.stack([t[one, i], m[one, i], t[one, k]], 1), np.stack([m[one, i], t[one, j], t[one, k]], 1)]
            two = (count == 2) & (m[:, k] < 0)
            u, v, w, x, y = t[two, i], t[two, j], t[two, k], m[two, i], m[two, j]
            out += [np.stack([x, v, y], 1), np.stack([u, x, y], 1), np.stack([u, y, w], 1)]
        three = count == 3
        q, x = t[three], m[three]
        out += [np.stack([q[:, 0], x[:, 0], x[:, 2]], 1), np.stack([x[:, 0], q[:, 1], x[:, 1]], 1), np.stack([x[:, 2], x[:, 1], q[:, 2]], 1), x]
        t = np.concatenate(out)


def mirror(p, t):
    """Both halves, the left one first, and the number of the image of each corner on the left."""
    middle = p[:, 0] <= 0
    twin = np.where(middle, np.arange(len(p)), np.cumsum(~middle) - 1 + len(p))
    return np.concatenate([p, p[~middle] * [-1, 1, 1]]), np.concatenate([t, twin[t][:, ::-1]]), twin


def area(p, t):
    return np.linalg.norm(np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]), axis=1) / 2


def normals(p, t):
    n = np.zeros_like(p)
    f = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
    for i in range(3):
        np.add.at(n, t[:, i], f)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-20)


def raster(corners, size, depth=None):
    """The triangle over each pixel and the shares of its corners there.

    `corners` are triangles in pixels. With `depth` (one value for each corner, larger is
    nearer) the nearest triangle wins, otherwise any one of them.
    """
    w, h = size
    face = np.full(w * h, -1, np.int64)
    share = np.zeros((w * h, 3), np.float32)
    best = np.full(w * h, -np.inf, np.float32)
    low = np.floor(corners.min(1) - 0.5).astype(int).clip(0)
    high = np.ceil(corners.max(1) + 0.5).astype(int)
    high = np.minimum(high, [w, h])
    span = (high - low).max(1)
    a, b, c = corners[:, 0], corners[:, 1], corners[:, 2]
    whole = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
    good = (np.abs(whole) > 1e-12) & ((high - low).min(1) > 0)
    size_class = np.where(good, np.ceil(np.log2(np.maximum(span, 1))), -1).astype(int)
    for k in range(size_class.max() + 1):
        n = 1 << k
        gy, gx = np.mgrid[0:n, 0:n].reshape(2, -1)
        ids = np.flatnonzero(size_class == k)
        for part in np.array_split(ids, max(1, len(ids) * n * n // 4_000_000)):
            x, y = low[part, 0:1] + gx, low[part, 1:2] + gy
            px, py = x + 0.5, y + 0.5
            A, B, C, W = a[part], b[part], c[part], whole[part, None]
            u = ((B[:, :1] - px) * (C[:, 1:] - py) - (B[:, 1:] - py) * (C[:, :1] - px)) / W
            v = ((C[:, :1] - px) * (A[:, 1:] - py) - (C[:, 1:] - py) * (A[:, :1] - px)) / W
            inside = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6) & (x < w) & (y < h)
            i, j = np.nonzero(inside)
            at = y[i, j] * w + x[i, j]
            s = np.stack([u[i, j], v[i, j], 1 - u[i, j] - v[i, j]], 1)
            z = np.zeros(len(at)) if depth is None else (s * depth[part[i]]).sum(1)
            order = np.argsort(z, kind="stable")
            at, s, z, i = at[order], s[order], z[order], i[order]
            nearer = z > best[at]
            at, s, z, i = at[nearer], s[nearer], z[nearer], i[nearer]
            best[at], share[at], face[at] = z, s, part[i]
    return face.reshape(h, w), share.reshape(h, w, 3)


def picture(p, t, n, eye, to, fov, size=(900, 700), tone=0.62, path=None):
    """A grey picture of a mesh, lit from behind the viewer's left shoulder."""
    from look import camera

    eye, to = np.asarray(eye, float), np.asarray(to, float)
    f = (to - eye) / np.linalg.norm(to - eye)
    r = np.cross(f, [0, 0, 1.0])
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    q = p - eye
    far = np.maximum(q @ f, 1e-3)
    s = size[1] / 2 / np.tan(np.radians(fov) / 2)
    flat = np.stack([size[0] / 2 + (q @ r) / far * s, size[1] / 2 - (q @ u) / far * s], 1)
    face, share = raster(flat[t], size, -far[t])
    image = np.full((size[1], size[0]), 0.80)
    y, x = np.nonzero(face >= 0)
    k, w = t[face[y, x]], share[y, x][..., None]
    m = (n[k] * w).sum(1)
    m /= np.linalg.norm(m, axis=1, keepdims=True)
    light = -f * 0.55 - r * 0.45 + np.array([0, 0, 0.75])
    light /= np.linalg.norm(light)
    lit = np.clip(m @ light, 0, 1)
    colour = (tone if np.isscalar(tone) else (tone[k] * w[..., 0]).sum(1)) * (0.80 * lit + 0.26 + 0.14 * m[:, 2])
    image[y, x] = colour
    out = Image.fromarray((np.sqrt(np.clip(image, 0, 1)) * 255).astype(np.uint8))
    if path:
        out.save(path)
    return out
