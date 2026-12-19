"""Measure ground-map sampling under a small horizontal image displacement.

Pass a full village JSON with its .bin and .maps siblings. This independent
CPU diagnostic projects terrain triangles, including the UV warp. Props,
occluders outside that terrain, transport and temporal reconstruction are
absent. The views use 1600 by 900 pixel centres and a 0.25 pixel probe.
"""
import argparse
import json
from pathlib import Path

import numpy as np


SIZE = 2048
RECORD = 2 + 3 * SIZE * SIZE
LUMA = np.array([.2126, .7152, .0722])
CODES = np.arange(256) / 255.
LINEAR = np.where(CODES <= .04045, CODES / 12.92, ((CODES + .055) / 1.055) ** 2.4)

# Name, eye, aim, horizontal degrees and a half-open rectangle in the image.
VIEWS = [
    ("Distant ridge", (-58., 145., 6.17), (72., 190., 5.8), 72, (240, 437, 1140, 454)),
    ("Manor grass", (-58., 145., 6.17), (72., 190., 5.8), 72, (211, 495, 849, 551)),
    ("Eastern slope", (22., -46., -5.78), (118., -47., -5.88), 62, (66, 396, 381, 422)),
    ("E1 approach", (34.233, -25.104, -7.12), (45.253, -23.572, -8.08), 76, (85, 575, 222, 658)),
    ("Yard gate", (6.88, 6.42, .01192), (-5.7, 11.42, 1.37), 78, (461, 704, 1111, 809)),
]


def source(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    n, m = data["vertices"], data["triangles"]
    binary = path.with_suffix(".bin")
    v = np.memmap(binary, "<f4", "r", shape=(n, 16))
    tris = np.memmap(binary, "<u4", "r", offset=n * 64, shape=(m, 3))
    start = 0
    for part in data["parts"]:
        if part["name"].startswith("Ground |"):
            break
        start += part["triangles"]
    else:
        raise ValueError("missing village terrain")
    f = tris[start:start + part["triangles"]]
    first = f.min()
    ground = v[first:f.max() + 1]
    address = int(ground[0, 14])
    if (address < 0 or not (ground[:, 14] == address).all()
            or not ((ground[:, 15] <= -1.) & (ground[:, 15] >= -2.)).all()):
        raise ValueError("expected one paired opaque ground material")
    raw = np.memmap(path.with_suffix(".maps"), "<u4", "r", offset=address * 4,
                    shape=(2, RECORD))
    if not (raw[:, :2] == SIZE).all():
        raise ValueError("both records must be 2048 square")
    maps = raw[:, 2:].view("u1").reshape(2, 3, SIZE, SIZE, 4)
    if not (maps[:, 0, :, :, 3] == 255).all():
        raise ValueError("ground albedo has nonopaque pixels")
    return ground, np.int32(f - first), maps


def quantize(v):
    return np.floor(np.clip(v, 0., 255.) + .5).astype("u1")


def reference(tile):
    """Compare each size against unrounded block sums from the source."""
    first = SIZE // 8
    blocks = np.empty((3, first, first, 4))
    for plane in range(3):
        for channel in range(4):
            values = tile[plane, :, :, channel]
            if plane == 0 and channel < 3:
                values = LINEAR[values]
            blocks[plane, :, :, channel] = values.reshape(first, 8, first, 8).sum(
                axis=(1, 3), dtype=float)
    mean = blocks[0, :, :, :3].sum((0, 1)) / (SIZE * SIZE)
    levels = {0: tile}
    for level in range(3, 12):
        side = SIZE >> level
        k = first // side
        count = (SIZE // side) ** 2
        total = blocks.reshape(3, side, k, side, k, 4).sum((2, 4))
        record = total / count
        rgb = record[0, :, :, :3]
        rgb[:] = 255. * np.where(rgb <= .0031308, 12.92 * rgb,
                                 1.055 * rgb ** (1. / 2.4) - .055)
        vector = total[1, :, :, :3] * 2. - 255. * count
        length = np.linalg.norm(vector, axis=2)
        vector[length == 0.] = [0., 0., 1.]
        record[1, :, :, :3] = 127.5 * (1. + vector / np.maximum(1., length[:, :, None]))
        levels[level] = quantize(record)
    return levels, mean


def verify_tail(path, pair):
    """The optional raw little-endian dump begins at the first size word."""
    raw = np.memmap(path, "<u4", "r")
    offset = 0
    for level in range(3, 12):
        side = SIZE >> level
        index = level - 3
        if offset != 4 * index + 8 * (256 ** 2 - side ** 2):
            raise ValueError(f"unexpected level offset at {side} square")
        for i, levels in enumerate(pair):
            if not np.array_equal(raw[offset:offset + 2], [side, side]):
                raise ValueError(f"incorrect header at word {offset}")
            end = offset + 2 + 3 * side ** 2
            got = raw[offset + 2:end].view("u1").reshape(3, side, side, 4)
            if not np.array_equal(got, levels[level]):
                raise ValueError(f"unexpected pixels in map {i} at {side} square")
            offset = end
    if offset != len(raw):
        raise ValueError("trailing words after turf at 1 square")
    print(f"Verified {offset:,} filtered V01 words")


def cross(a, b):
    return a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]


def hits(screen, depth, faces, rect):
    """Rasterize the nearest terrain in one unobstructed sample region."""
    x0, y0, x1, y1 = rect
    code = np.zeros(len(screen), "u1")
    for i, low, high in ((0, x0, x1), (1, y0, y1)):
        code |= (screen[:, i] < low).astype("u1") << (2 * i)
        code |= (screen[:, i] > high).astype("u1") << (2 * i + 1)
    code[depth < .05] = 15
    valid = (code[faces[:, 0]] & code[faces[:, 1]] & code[faces[:, 2]]) == 0
    tri = faces[valid]
    tri = tri[(depth[tri] > .05).all(axis=1)]
    points = screen[tri]
    # Generate candidates from triangle bounds clipped to the small region.
    lo = np.maximum(np.floor(points.min(axis=1)).astype(int), [x0, y0])
    hi = np.minimum(np.ceil(points.max(axis=1)).astype(int), [x1, y1])
    sx, sy = np.maximum(0, hi - lo).T
    count = sx * sy
    ids = np.repeat(np.arange(len(tri)), count)
    j = np.arange(len(ids)) - np.repeat(count.cumsum() - count, count)
    sample = lo[ids] + np.column_stack((j % sx[ids], j // sx[ids])) + .5
    a, b, c = points[ids].transpose((1, 0, 2))
    u, v, d = b - a, c - a, sample - a
    area = cross(u, v)
    with np.errstate(divide="ignore", invalid="ignore"):
        wu, wv = cross(d, v) / area, cross(u, d) / area
        w = np.column_stack((1. - wu - wv, wu, wv))
    inside = (w >= 0.).all(axis=1) & (area != 0.)
    w, sample = w[inside], sample[inside]
    u, v, area = u[inside], v[inside], area[inside]
    tri = tri[ids[inside]]
    distances = depth[tri]
    z = 1. / (w / distances).sum(axis=1)
    pixel = sample[:, 0].astype(int) + 1600 * sample[:, 1].astype(int)
    order = np.argsort(z)
    take = order[np.unique(pixel[order], return_index=True)[1]]
    if not len(take):
        raise ValueError("sample window misses the ground")
    # Differentiate screen barycentrics before perspective division.
    u, v = u[take], v[take]
    dx = np.column_stack((u[:, 1] - v[:, 1], v[:, 1], -u[:, 1]))
    dy = np.column_stack((v[:, 0] - u[:, 0], -v[:, 0], u[:, 0]))
    gradient = np.stack([dx, dy], axis=1) / area[take, None, None]
    return tri[take], z[take], distances[take], w[take], gradient


def projected_span(corners, rays, forward, focal):
    """Mirror the shader's inverse projection in float32 for a CPU cross-check."""
    a, b, c = corners.astype("f").transpose(1, 0, 2)
    s, t = b[:, 12:14] - a[:, 12:14], c[:, 12:14] - a[:, 12:14]
    ab, ac = b[:, :3] - a[:, :3], c[:, :3] - a[:, :3]
    det = cross(s, t)[:, None]
    du = (t[:, 1:] * ab - s[:, 1:] * ac) * np.sign(det)
    dv = (s[:, :1] * ac - t[:, :1] * ab) * np.sign(det)
    d, forward = rays.astype("f"), forward.astype("f")
    distance = np.linalg.norm(d, axis=1, keepdims=True)
    d /= distance

    def dot(a, b):
        return (a * b).sum(axis=1, keepdims=True)

    cosine = np.maximum(1.e-4, dot(forward, d))
    u = du - d * (dot(du, forward) / cosine)
    v = dv - d * (dot(dv, forward) / cosine)
    x, y, z = dot(u, u), dot(v, v), dot(u, v)
    major = .5 * (x + y + np.sqrt((x - y) ** 2 + 4. * z * z))
    width = 2. * cosine * distance * np.float32(800. / focal) / 1600.
    return (SIZE * abs(det) * width / np.sqrt(np.maximum(major, 1.e-30)))[:, 0]


def project(vertices, faces, eye, aim, degrees, rect):
    forward = np.subtract(aim, eye)
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, [0., 0., 1.])
    right /= np.linalg.norm(right)
    down = np.cross(forward, right)
    focal = 800 / np.tan(np.deg2rad(degrees / 2.))
    p = (vertices[:, :3] - eye) @ np.column_stack((right, down, forward))
    screen = [800., 450.] + focal * p[:, :2] / np.maximum(.05, p[:, 2:])
    tri, depth, dist, w, grad = hits(screen, p[:, 2], faces, rect)
    corners = vertices[tri].astype(float)
    hit = np.einsum("ij,ijk->ik", w / dist * depth[:, None], corners)
    relative = SIZE * (corners[:, :, 12:14] - hit[:, None, 12:14])
    # The quotient rule gives both local derivatives in texels/pixel.
    jac = (grad / dist[:, None, :]) @ relative * depth[:, None, None]
    axes = np.linalg.svd(jac, compute_uv=False)
    span = projected_span(corners, hit[:, :3] - eye, forward, focal)
    error = abs(span / axes[:, 1] - 1.)
    if not np.isfinite(error).all() or error.max() > 1.e-5:
        raise ValueError("inconsistent ground footprint projections")
    switches = np.count_nonzero((span > 5.) != (axes[:, 1] > 5.))
    return hit, jac, axes, depth, depth / (.003 * focal), error.max(), switches


def taps(pair, level, uv, cover):
    side = SIZE >> level
    at = side * uv - .5
    start = np.floor(at).astype(int)
    d, e = (at - start).T
    filtered = np.zeros((len(uv), 6))
    for layer, fraction in zip(pair, (1. - cover, cover)):
        tile = layer[level]
        for i, j, gain in ((0, 0, (1. - d) * (1. - e)), (1, 0, d * (1. - e)),
                           (0, 1, (1. - d) * e), (1, 1, d * e)):
            x = (start[:, 0] + i) % side
            y = (start[:, 1] + j) % side
            weight = (gain * fraction)[:, None]
            filtered[:, :3] += weight * LINEAR[tile[0, y, x, :3]]
            filtered[:, 3:] += weight * (tile[1, y, x, :3] / 127.5 - 1.)
    return filtered


def probe(pair, uv, cover, span, original):
    """Fade from the original to two interpolated levels at 5–12 texels."""
    fade = np.clip((span - 5.) / 7., 0., 1.)
    fade = fade ** 2 * (3. - 2. * fade)
    lod = np.clip(np.log2(np.maximum(span, 1.)), 3., 11.)
    result = original * (1. - fade[:, None])
    for level in range(3, 12):
        weight = fade * np.maximum(0., 1. - abs(lod - level))
        active = weight > 0.
        if active.any():
            filtered = taps(pair, level, uv[active], cover[active])
            result[active] += weight[active, None] * filtered
    return result


def motion(a, b, pigment):
    luminance = ((a[:, :3] - b[:, :3]) * pigment).sum(axis=1)
    n, m = a[:, 3:], b[:, 3:]
    dot = (n * m).sum(axis=1) / (np.linalg.norm(n, axis=1) * np.linalg.norm(m, axis=1))
    angle = np.rad2deg(np.arccos(np.clip(dot, -1., 1.)))
    return 100. * np.sqrt(np.mean(luminance ** 2)), np.median(angle)


def report(vertices, faces, pair, means, name, *view):
    hit, jac, axes, depth, approx, error, switches = project(vertices, faces, *view)
    cover = -1. - hit[:, 15]
    mean = means[0] + cover[:, None] * (means[1] - means[0])
    pigment = hit[:, 8:11] * LUMA
    pigment /= (pigment * mean).sum(axis=1)[:, None]
    # Isolate the sample phase. Keep the triangle, projected derivatives,
    # broad colour and mix at the original pixel centre for both probes.
    uv = hit[:, 12:14]
    points = (uv, uv + .25 * jac[:, 0] / SIZE)
    raw = [taps(pair, 0, p, cover) for p in points]
    changes = [motion(*raw, pigment)]
    for span in (axes[:, 1], approx):
        result = [probe(pair, p, cover, span, original)
                  for p, original in zip(points, raw)]
        changes.append(motion(*result, pigment))
    minor, major = np.median(axes, axis=0)[::-1]
    print(f"{name:15} {len(hit):6} {np.median(depth):6.1f}  "
          f"{minor:6.1f} {major:7.1f} {np.median(approx):6.1f}  " +
          "   ".join(f"{rms:6.2f} {deg:5.2f}" for rms, deg in changes))
    return len(hit), error, switches


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", type=Path)
    parser.add_argument("--tail", type=Path, help="optional raw tail without table prefix or padding")
    args = parser.parse_args()
    vertices, faces, maps = source(args.scene)
    pair, means = zip(*(reference(tile) for tile in maps))
    if args.tail:
        verify_tail(args.tail, pair)
    print("Terrain only. Median depth in metres and spans in texels per pixel.")
    print("For each method, RMS pigment change (%) and median normal angle (degrees).")
    print("View             count  depth   minor   major  scale         raw       Jacobian       scalar")
    checks = [report(vertices, faces, pair, means, *view) for view in VIEWS]
    hits, errors, switches = zip(*checks)
    print(f"CPU float32 projection over {sum(hits):,} hits, max relative span error "
          f"{max(errors):.3g}, {sum(switches)} changes at the 5-texel threshold.")


if __name__ == "__main__":
    main()
