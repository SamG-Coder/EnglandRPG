"""Measure thatch and slate sampling in projected village geometry.

The CPU probe keeps the original opaque roof triangles, camera and packed maps.
It measures changes under a quarter-display-pixel displacement before transport,
sky occlusion, reconstruction and display. Trees and other scene groups are
absent. An optional raw tail begins at its first size word and has no padding.
With --captures, separately compare matched native 1600 × 900 PNGs from the
192-frame-per-view daylight runs. This measures stationary camera output with
wind running. Geometry, lighting and reconstruction all contribute.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from check_ground_filter import LINEAR, LUMA, hits, quantize


def tile(path, info):
    w, h = info["texels"]
    raw = np.memmap(path.with_suffix(".maps"), "<u4", "r", offset=4 * info["address"],
                    shape=(2 + 3 * w * h,))
    if tuple(raw[:2]) != (w, h) or hashlib.sha256(raw[2:]).hexdigest() != info["sha256"]:
        raise ValueError("material inventory differs from the packed map")
    out = raw[2:].view("u1").reshape(3, h, w, 4)
    if not np.all(out[0, :, :, 3] == 255):
        raise ValueError("expected opaque albedo")
    return out


def reduce_even(field):
    h, w, channels = field.shape
    return field.reshape(h // 2, 2, w // 2, 2, channels).sum((1, 3))


def weights(old, new):
    # Exact overlap in units of 1/new input texels. The odd tail of the
    # 1664-square plaster record, for example, starts at 13 cells across.
    left = np.arange(new)[:, None] * old
    start = np.arange(old)[None, :] * new
    return np.maximum(0, np.minimum(left + old, start + new) - np.maximum(left, start))


def reference(source):
    """Reference V01 levels. Average in linear space, delaying quantization."""
    _, h, w, _ = source.shape
    if (h | w) & 1:
        raise ValueError("expected even source dimensions for the village probe")
    sums = np.empty((h // 2, w // 2, 11))
    for j in range(11):
        layer, k = divmod(j + int(j >= 3), 4)
        a = source[layer, :, :, k]
        value = LINEAR[a] if layer == 0 else a.astype(float)
        if j == 8:
            value **= 2
        sums[:, :, j] = reduce_even(value[:, :, None])[:, :, 0]
    result = {0: source}
    count = 4
    for level in range(1, max(h, w).bit_length()):
        a, b = max(1, h >> level), max(1, w >> level)
        if (a, b) != sums.shape[:2]:
            rows, cols = sums.shape[:2]
            if rows % 2 == cols % 2 == 0:
                sums = reduce_even(sums)
                count *= 4
        rows, cols = sums.shape[:2]
        if (rows, cols) == (a, b):
            field, n = sums, count
        else:
            field = np.einsum("ri,ijk,cj->rck", weights(rows, a), sums,
                              weights(cols, b), optimize=True)
            n = h * w
        mean = field / n
        encoded = np.full((3, a, b, 4), 255, "u1")
        rgb = mean[:, :, :3]
        encoded[0, :, :, :3] = quantize(255. * np.where(
            rgb <= .0031308, 12.92 * rgb, 1.055 * rgb ** (1. / 2.4) - .055))
        v = field[:, :, 3:6] * 2. - 255. * n
        length = np.linalg.norm(v, axis=-1, keepdims=True)
        v[length[:, :, 0] == 0.] = [0., 0., 1.]
        encoded[1, :, :, :3] = quantize(127.5 * (1. + v / np.maximum(1., length)))
        encoded[1, :, :, 3] = quantize(mean[:, :, 6])
        mean[:, :, 8] = np.sqrt(mean[:, :, 8])
        encoded[2] = quantize(mean[:, :, 7:])
        result[level] = encoded
    return result


def verify_tail(raw, levels, first):
    offset = 0
    for level in range(first, len(levels)):
        expected = levels[level]
        _, h, w, _ = expected.shape
        if tuple(raw[offset:offset + 2]) != (w, h):
            raise ValueError(f"incorrect header at level {level}")
        end = offset + 2 + 3 * w * h
        got = raw[offset + 2:end].view("u1").reshape(expected.shape)
        if not np.array_equal(got, expected):
            raise ValueError(f"unexpected bytes at level {level}")
        offset = end
    if offset != len(raw):
        raise ValueError("trailing surface words")
    return offset


# Daylight captures in the 1600 × 900 walking sequence. Each rectangle
# samples a face clear of foliage or the ends of the main roof profile.
CAMERAS = {
    47: ((6.88, 6.42, .0119173), (-.92464817, .36750722, .09982104), 78.),
    191: ((3.43, 8.83, .72), (-.97917765, .19930162, .03859993), 78.),
    527: ((-5.72, 9.28, 1.45), (-.46151769, .88497207, -.06185286), 74.),
    1679: ((-57.09, -240.7, -10.822), (.15942672, .98177951, -.10340222), 78.),
}
ROOF = ("Laid straw", "Cut straw", "Loose straw", "Ridge roll")
VIEWS = (
    ("hip", 47, "straw", "H01 Barn", ROOF, (142, 171, 283, 234)),
    ("pitch", 47, "straw", "H01 House", ROOF, (889, 287, 995, 333)),
    ("gate", 191, "straw", "H01 House", ROOF, (1020, 209, 1116, 253)),
    ("heel", 191, "stubble", "H01 Barn", ROOF, (38, 241, 244, 273)),
    ("near", 527, "straw", "H01 House", ROOF, (110, 4, 332, 61)),
    ("eave", 527, "stubble", "H01 House", ROOF, (671, 97, 914, 152)),
    ("slates", 1679, "slate", "St Martin's", ("Stone slates", "Slate beds"), (1007, 73, 1219, 158)),
    ("board", 1679, "timber", "St Martin's", ("Roof edges",), (1105, 208, 1276, 227)),
    ("ashlar", 1679, "ashlar", "St Martin's", ("Coursed stone",), (1246, 276, 1372, 388)),
    ("gable", 191, "plaster", "H01 House", ("Daub and washes",), (1223, 224, 1332, 361)),
    ("base", 527, "chalk", "H01 House", ("Course work", "Chalk core"), (481, 618, 632, 671)),
)


def meshes(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    n, m = data["vertices"], data["triangles"]
    src = np.memmap(path.with_suffix(".bin"), "<f4", "r", shape=(n, 16))
    tri = np.memmap(path.with_suffix(".bin"), "<u4", "r", shape=(m, 3), offset=n * 64)
    spans = {}
    i = 0
    for part in data["parts"]:
        j = i + part["triangles"]
        spans[part["name"]] = tri[i:j]
        i = j
    if i != m:
        raise ValueError("incomplete triangle ranges")

    def read(prefix, groups):
        vertices, indices, at = [], [], 0
        for group in groups:
            f = spans[prefix + " | " + group]
            start = int(f.min())
            v = src[start:int(f.max()) + 1]
            vertices.append(v)
            indices.append((f - start + at).astype("i"))
            at += len(v)
        return np.concatenate(vertices), np.concatenate(indices)

    return read


def dot(a, b):
    return np.sum(a * b, axis=-1)


def unit(a):
    return a / np.maximum(1.e-30, np.linalg.norm(a, axis=-1, keepdims=True))


def camera(frame, vertices):
    eye, d, degrees = CAMERAS[frame]
    forward = unit(np.asarray(d))
    right = unit(np.cross(forward, [0., 0., 1.]))
    down = np.cross(forward, right)
    focal = 800. / np.tan(np.deg2rad(degrees * .5))
    p = (vertices[:, :3] - eye) @ np.stack((right, down, forward), axis=1)
    screen = [800., 450.] + focal * p[:, :2] / np.maximum(.05, p[:, 2:])
    return eye, forward, focal, screen, p[:, 2]


def projected(corners, rel, forward, focal, size):
    """Float32 inverse projection, with exactly the two source dimensions."""
    a, b, c = corners.astype("f").transpose((1, 0, 2))
    ab, ac = b[:, :3] - a[:, :3], c[:, :3] - a[:, :3]
    u, v = b[:, 12:14] - a[:, 12:14], c[:, 12:14] - a[:, 12:14]
    det = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
    x = (v[:, 1:] * ab - u[:, 1:] * ac) * np.sign(det)[:, None]
    y = (u[:, :1] * ac - v[:, :1] * ab) * np.sign(det)[:, None]
    rays = rel.astype("f")
    distance = np.linalg.norm(rays, axis=1)
    d = rays / distance[:, None]
    forward = forward.astype("f")
    view = np.maximum(1.e-4, dot(forward, d))
    w, h = np.asarray(size, "f")
    dx = (x - d * (dot(x, forward) / view)[:, None]) * h
    dy = (y - d * (dot(y, forward) / view)[:, None]) * w
    j, k, l = dot(dx, dx), dot(dy, dy), dot(dx, dy)
    major = .5 * (j + k + np.sqrt((j - k) ** 2 + 4. * l * l))
    width = distance * view * np.float32(800. / focal) / 800.
    span = w * h * np.abs(det) * width / np.sqrt(np.maximum(major, 1.e-30))
    axis = np.where((j >= k)[:, None], np.column_stack((-l, major - k)),
                    np.column_stack((major - j, -l)))
    axis = unit(axis / np.maximum(major, 1.e-30)[:, None])
    area = np.abs(dot(forward, np.cross(dx, dy)))
    ratio = np.minimum(6., major * np.minimum(1., span) / np.maximum(area, 1.e-30))
    return span, ratio, axis, x, y, unit(np.cross(ab, ac))


def phase(screen, depth, f, rect, v, address, offset):
    points = screen - [offset, 0.]
    tri, z, dist, w, grad = hits(points, depth, f, rect)
    key = v[tri, 14]
    if (key != key[:, :1]).any():
        raise ValueError("triangle mixes surface records")
    take = key[:, 0] == address
    indices = tri[take]
    corners = v[indices].astype(float)
    if (corners[:, :, 15] != 0.).any() or (corners[:, 0, 11] >= .5).any():
        raise ValueError("expected opaque sloped material")
    ij = np.einsum("ij,ijk->ik", w[take], points[indices]).astype(int)
    pixel = ij[:, 0] + 1600 * ij[:, 1]
    if len(pixel) < 200 or len(np.unique(pixel)) != len(pixel):
        raise ValueError(f"inadequate projected sample count {len(pixel)} at {rect}")
    values = np.einsum("ij,ijk->ik", w[take] / dist[take] * z[take, None], corners)
    relative = corners[:, :, 12:14] - values[:, None, 12:14]
    jac = ((grad[take] / dist[take, None, :]) @ relative) * z[take, None, None]
    return pixel, values, jac, corners


def sample(level, uv):
    _, h, w, _ = level.shape
    coord = uv * [w, h] - .5
    xy = np.floor(coord).astype(int)
    dx, dy = (coord - xy).T
    result = np.zeros((len(uv), 7))
    for i, j, k in ((0, 0, (1. - dx) * (1. - dy)), (1, 0, dx * (1. - dy)),
                    (0, 1, (1. - dx) * dy), (1, 1, dx * dy)):
        x, y = (xy[:, 0] + i) % w, (xy[:, 1] + j) % h
        result[:, :3] += LINEAR[level[0, y, x, :3]] * k[:, None]
        result[:, 3:6] += (level[1, y, x, :3] / 127.5 - 1.) * k[:, None]
        result[:, 6] += level[2, y, x, 1] / 255. * k
    return result


def surface(levels, uv, span):
    lod = np.minimum(len(levels) - 1, np.log2(np.maximum(1., span)))
    result = np.zeros((len(uv), 7))
    for i, level in levels.items():
        weight = 1. - abs(lod - i)
        use = weight > 0.
        if use.any():
            result[use] += weight[use, None] * sample(level, uv[use])
    return result


def smooth(a, b, value):
    t = np.clip((value - a) / (b - a), 0., 1.)
    return t * t * (3. - 2. * t)


def basis(plane, normal, ray, u, v):
    """Orient the interpolated tangent frame as in materialAt."""
    ng = np.where((dot(plane, ray) > 0.)[:, None], -plane, plane)
    n = unit(normal)
    n = np.where((dot(n, ng) < 0.)[:, None], -n, n)
    t = smooth(.15, .35, dot(n, ng))[:, None]
    n = unit(ng + t * (n - ng))
    tangent = unit(u - n * dot(n, u)[:, None])
    side = np.cross(n, tangent)
    return ng, n, tangent, side * np.sign(dot(side, v))[:, None]


def change(a, b, values, frame):
    """Freeze geometry, mixture and camera to isolate the texture response."""
    ng, n, du, dv = frame

    def decode(tex):
        pigment = np.minimum(1., tex[:, :3] * values[:, 8:11])
        direction = unit(du * tex[:, 3:4] + dv * tex[:, 4:5] + n * tex[:, 5:6])
        t = smooth(.15, .35, dot(direction, ng))[:, None]
        return pigment @ LUMA, unit(n + t * (direction - n)), tex[:, 6] * values[:, 3]

    y0, n0, r0 = decode(a)
    y1, n1, r1 = decode(b)
    luminance = 100. * np.sqrt(np.mean((y0 - y1) ** 2)) / y0.mean()
    angle = np.degrees(np.arccos(np.clip(dot(n0, n1), -1., 1.)))
    return luminance, np.median(angle), np.sqrt(np.mean((r0 - r1) ** 2))


def pair(span, ratio, axis):
    """Return the mip width and symmetric offsets in source texels."""
    width = np.maximum(1., span)
    reach = .225 * width * ratio * smooth(1.5, 2.25, ratio)
    return width * (1. + smooth(3., 5., ratio) / 3.), axis * reach[:, None]


def check_wrapping():
    """Exhaust both repeated neighbours for every supported source side."""
    for size in range(1, 8193):
        lo = np.arange(-1, size, dtype=np.int32)
        hi = lo + 1
        if not (np.array_equal((lo + size) % size, np.where(lo < 0, size - 1, lo))
                and np.array_equal((hi + size) % size, np.where(hi >= size, 0, hi))):
            raise ValueError(f"opaque repeat mismatch at size {size}")


def check_pairs():
    """Synthetic UV charts include mirrored axes, a resolved pixel and a grazing view."""
    short, long, angle = np.meshgrid([.25, 1., 4.], [1., 1.5, 1.8, 2.25, 3., 5., 6., 40.],
                                     np.arange(16) * np.pi / 8.)
    short = short.ravel()
    long = long.ravel() * np.maximum(1., short)
    direction = np.column_stack((np.cos(angle.ravel()), np.sin(angle.ravel())))
    perpendicular = direction[:, ::-1].copy()
    perpendicular[::2, 0] *= -1.
    perpendicular[1::2, 1] *= -1.
    corners = np.zeros((len(long), 3, 16))
    corners[:, 1, 0] = corners[:, 2, 1] = 1. / 800.
    corners[:, :, 2] = 1.
    forward = np.array([0., 0., 1.])
    for size in ((768, 1024), (1024, 768)):
        corners[:, 1, 12:14] = direction * long[:, None] / size
        corners[:, 2, 12:14] = perpendicular * short[:, None] / size
        span, ratio, axis, *_ = projected(corners, corners[:, 0, :3], forward, 800., size)
        width, delta = pair(span, ratio, axis)
        expected = np.minimum(6., long / np.maximum(1., short))
        target_width, target_delta = pair(short, expected, direction)
        delta *= np.sign(dot(delta, direction))[:, None]
        np.testing.assert_allclose(span, short, rtol=2.e-6)
        np.testing.assert_allclose(width, target_width, rtol=2.e-6)
        np.testing.assert_allclose(delta, target_delta, rtol=2.e-6, atol=3.e-6)
        if np.any(delta[long <= 1.] != 0.) or np.any(width[long <= 1.] > 1.000002):
            raise ValueError("resolved chart changed")


def paired(levels, uv, width, delta):
    first = surface(levels, uv - delta, width)
    take = np.any(delta != 0., axis=1)
    second = surface(levels, uv[take] + delta[take], width[take])
    first[take] = .5 * (first[take] + second)
    return first


def area_average(source, uv, jac):
    """Integrate the unfiltered, bilinear source on a 32 × 32 pixel grid."""
    grid = (np.indices((32, 32)).reshape(2, -1).T + .5) / 32. - .5
    result = np.empty((len(uv), 7))
    for i in range(0, len(uv), 32):
        chunk = slice(i, i + 32)
        points = uv[chunk, None, :] + grid @ jac[chunk]
        field = sample(source, points.reshape(-1, 2))
        result[chunk] = field.reshape(-1, len(grid), 7).mean(axis=1)
    return result


def metrics(changes):
    return "  ".join(f"{y:5.2f} {deg:5.2f} {r:.3f}" for y, deg, r in changes)


def report(read, maps, levels, name, frame, material, prefix, groups, rect, compare_area):
    """Trace the face at the reference pixel and again after a small move."""
    v, f = read(prefix, groups)
    eye, forward, focal, screen, depth = camera(frame, v)
    record = maps[material]
    size = np.asarray(record["texels"])
    inputs = screen, depth, f, rect, v, record["address"]
    pixel, values, jac, corners = phase(*inputs, .0)
    other, moved, _, _ = phase(*inputs, .25)
    _, a, right = np.linalg.svd(jac * size)
    span, ratio, axis, du, dv, plane = projected(corners, values[:, :3] - eye, forward, focal, size)
    width, delta = pair(span, ratio, axis)
    # An independent SVD of the direct mapping. Either sign represents
    # the same axis and interchanges the two symmetric taps.
    expected_ratio = np.minimum(6., a[:, 0] / np.maximum(1., a[:, 1]))
    expected_width, expected_delta = pair(a[:, 1], expected_ratio, right[:, 0])
    error = np.maximum(abs(span / a[:, 1] - 1.), abs(width / expected_width - 1.))
    gap = np.minimum(np.linalg.norm(delta - expected_delta, axis=1),
                     np.linalg.norm(delta + expected_delta, axis=1))
    gap /= np.maximum(1., np.linalg.norm(expected_delta, axis=1))
    if not np.isfinite(error + gap).all() or error.max() > 1.e-4 or gap.max() > 2.e-4:
        raise ValueError(f"inconsistent projected footprint {name} {error.max()} {gap.max()}")
    axes = basis(plane, values[:, 4:7], values[:, :3] - eye, du, dv)
    uv = values[:, 12:14]
    points = (uv, uv + .25 * jac[:, 0])
    methods = ([sample(levels[0], p) for p in points],
               [surface(levels, p, span) for p in points],
               [paired(levels, p, width, delta / size) for p in points])
    movement = [change(first, second, values, axes) for first, second in methods]
    # Retrace a physical move to quantify the cases a texture filter cannot
    # repair. Depth jumps are measured against 1.5 projected pixel widths.
    _, i, j = np.intersect1d(pixel, other, return_indices=True)
    z = (values[i, :3] - eye) @ forward
    jump = abs((values[i, :3] - moved[j, :3]) @ forward) > 1.5 * z / focal
    # On neighbouring faces the original planar prediction can fail due
    # to a UV split, an occluder or a change in curvature. Wrap both axes.
    uv_error = points[1][i] - moved[j, 12:14]
    texels = np.linalg.norm((uv_error - np.rint(uv_error)) * size, axis=1)
    outside = 100. * (1. - len(i) / len(pixel))
    major, minor = np.median(a, axis=0)
    print(f"{name:7} {material:8} {len(pixel):6}  {minor:5.1f} {major:6.1f} " +
          f"{100. * (ratio > 1.5).mean():4.1f}  {metrics(movement)}" +
          f"   {outside:4.1f} {100. * jump.mean():4.1f} {100. * (texels > 1.).mean():5.1f}")
    if compare_area:
        use = np.random.default_rng(frame).choice(len(uv), min(512, len(uv)), replace=False)
        target = area_average(levels[0], uv[use], jac[use])
        local = tuple(v[use] for v in axes)
        area = [change(target, first[use], values[use], local) for first, _ in methods]
        print(f"   area reference ({len(use):3} pixels){'':13}{metrics(area)}")
    return len(pixel), error.max(), gap.max()


# Daylight barn and lane blocks of the fixed-camera play comparison.
# Include the small lane eave with visible projecting tips and a sky control.
BLOCKS = (
    (((3.394, 7.688, .721), (-.93212855, -.32116383, .16730252), 63.), {
        "barn hip": (710, 242, 926, 363), "barn cut": (780, 392, 1026, 424),
        "barn wall": (778, 553, 983, 695), "sky": (611, 45, 732, 130),
    }),
    (CAMERAS[47], {
        "lane hip": (165, 171, 264, 208), "lane pitch": (889, 287, 995, 333),
        "lane cut": (830, 378, 875, 389), "gable": (1050, 328, 1110, 421),
    }),
)


def compare(scene, paths):
    from PIL import Image

    a, b = [json.loads((p / "report.json").read_text(encoding="utf-8")) for p in paths]
    for key in ("scene", "width", "height", "render_size", "reconstruction", "samples", "seed",
                "keyframes", "warmup", "depth", "curve", "exposure", "reinhard", "temporal"):
        if a[key] != b[key]:
            raise ValueError(f"unmatched {key}")
    if Path(a["scene"]).resolve() != scene.resolve() or (a["width"], a["height"]) != (1600, 900):
        raise ValueError("expected the requested scene at 1600 × 900")
    for i, (p, q) in enumerate(zip(a["frames"], b["frames"], strict=True)):
        if any(p[k] != q[k] for k in ("axes", "light", "step")):
            raise ValueError(f"unmatched view, light or step at frame {i}")

    print("PNG code values (0-255), before and after. RMS pair difference on frames 0,1.")
    print("Late RMS variation about the pixel mean, then mean and spatial SD of that image.")
    print("Late frames 79,95,119,143,159,175,191 after each camera cut, with matched wind.")
    for (eye, forward, degrees), regions in BLOCKS:
        right = unit(np.cross(forward, [0., 0., 1.])) * np.tan(np.deg2rad(degrees * .5))
        target = (eye, forward, right, np.cross(right, forward) * 900 / 1600)
        starts = [i for i, f in enumerate(a["frames"]) if
                  np.allclose(np.asarray(f["axes"])[:, :3], target, atol=1.e-5, rtol=0.)]
        if not starts or starts != list(range(starts[0], starts[0] + 192)):
            raise ValueError(f"expected a fixed 192-frame view from {eye}")
        frames = [starts[i] for i in (0, 1, 79, 95, 119, 143, 159, 175, 191)]
        if not set(frames).issubset(a["keyframes"]):
            raise ValueError(f"missing keyframes for view from {eye}")
        for path in paths:
            data = {name: [] for name in regions}
            for i in frames:
                with Image.open(path / f"{i:05d}.png") as im:
                    if im.size != (1600, 900):
                        raise ValueError(f"unexpected PNG dimensions on frame {i}")
                    for name, rect in regions.items():
                        data[name].append(np.asarray(im.crop(rect).convert("RGB")) @ LUMA)
            print(f"{path.name} from frame {starts[0]}")
            for name, samples in data.items():
                first, second, *rest = samples
                mean = np.mean(rest, axis=0)
                pair = np.sqrt(np.mean((first - second) ** 2))
                temporal = np.sqrt(np.mean((np.stack(rest) - mean) ** 2))
                print(f"{name:11} {pair:6.3f} {temporal:5.3f} {mean.mean():7.3f} {mean.std():6.3f}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", type=Path)
    parser.add_argument("--tail", nargs=2, metavar=("MATERIAL", "FILE"))
    parser.add_argument("--first-level", type=int, choices=(1, 2), default=1,
                        help="level of the first record in the optional dump")
    parser.add_argument("--view", choices=[v[0] for v in VIEWS], action="append")
    parser.add_argument("--reference", action="store_true",
                        help="compare to 32 x 32 bilinear samples over a local planar pixel")
    parser.add_argument("--captures", type=Path, nargs=2, metavar=("BEFORE", "AFTER"),
                        help="paired native daylight capture folders (requires Pillow)")
    args = parser.parse_args()
    check_pairs()
    check_wrapping()
    if args.captures:
        compare(args.scene, args.captures)
    maps = json.loads(args.scene.with_suffix(".surfaces.json").read_text(encoding="utf-8"))["maps"]
    if args.tail:
        key, dump = args.tail
        levels = reference(tile(args.scene, maps[key]))
        n = verify_tail(np.memmap(dump, "<u4", "r"), levels, args.first_level)
        print(f"Verified {key} tail, {n:,} words")
    read = meshes(args.scene)
    print("Median texels/display pixel and percentage using two taps.")
    print("Raw, isotropic and anisotropic RMS luma change (%),")
    print("median mapped normal angle (degrees), and RMS roughness change.")
    print("Retraced percentages leaving the material, jumping in depth, or missing UV by >1 texel.")
    print("view    material   hits  minor  major    %        raw            isotropic" +
          "           anisotropic      out    z    uv")
    results = []
    previous = None
    for view in VIEWS:
        name, _, key, *_ = view
        if args.view and name not in args.view:
            continue
        if previous != key:
            levels = reference(tile(args.scene, maps[key]))
            previous = key
        results.append(report(read, maps, levels, *view, args.reference))
    counts, errors, gaps = zip(*results)
    print(f"{sum(counts):,} hits, largest relative float32 width error {max(errors):.3g}, " +
          f"offset error {max(gaps):.3g} relative to max(1 texel, offset length)")


if __name__ == "__main__":
    main()
