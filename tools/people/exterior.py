"""Import HumanGenProc's Full, covered rest draw. Keep every visible guide."""

import struct
from pathlib import Path

import cover
import numpy as np
from mesh import unit, vertex

HAIR = 1 << 25
SKIN = 1 << 19
EYES = 3 << 21
SIDE = 1024
HEIGHT = 8192
LOCAL_MAP = -3.0
# Metres. A quarter of a pixel in the closest review view.
STRAND_SLACK = 2e-5


def _header(source, fmt):
    n = struct.calcsize(fmt)
    block = source.read(n)
    if len(block) != n:
        raise ValueError("Truncated HumanGenProc record")
    return struct.unpack(fmt, block)


def read(path: Path):
    with path.open("rb") as src:
        magic, seed, pages, delta = _header(src, "<4sIIf")
        if magic != b"HGE2" or not 1 <= pages <= 512 or not abs(delta) < 0.35:
            raise ValueError("Expected a complete HumanGenProc HGE2 rest export")
        seen = set()
        for _ in range(pages):
            layer, count, size, flags = _header(src, "<4I")
            if not 3 <= count <= 4_000_000 or not 3 <= size <= 12_000_000 or size % 3:
                raise ValueError("Invalid exterior draw size")
            v = np.fromfile(src, "<f4", count * 12).reshape(count, 12)
            t = np.fromfile(src, "<u4", size).reshape(-1, 3)
            if t.size != size or t.max() >= count or not np.isfinite(v).all():
                raise ValueError("Invalid HumanGenProc draw")
            if (v[t, 3] == 0).any():
                raise ValueError("Index reaches a protected vertex")
            if layer == 0 and v[0, 3] == cover.TAG:
                cover.check(v, delta)
            elif layer == 0 and (
                count not in (8068, 12484)
                or size != {8068: 48384, 12484: 74880}[count]
                or (v[:, 3] != 10).any()
            ):
                raise ValueError("Missing or incomplete protected fitting shell")
            if flags > 3 or bool(flags & 2) != bool(layer & (SKIN | EYES)):
                raise ValueError("Wrong skin chart flags")
            if flags & 2:
                uv = np.fromfile(src, "<f4", count * 2).reshape(count, 2)
                invalid = (uv == -1).all(1)
                if not (invalid | ((uv > 0) & (uv < 1)).all(1)).all():
                    raise ValueError("Invalid skin chart")
                v = np.column_stack((v, uv))
            seen.add(layer)
            yield layer, v, t
        size = _header(src, "<2I")
        if (
            seen != {0, SKIN, 1 << 21, 1 << 22, HAIR}
            or size[0] != SIDE
            or size[1] != HEIGHT
            or src.tell() + SIDE * size[1] * 8 != path.stat().st_size
        ):
            raise ValueError(f"Incomplete exterior for seed {seed}")


def atlas(path):
    """The native pigment and roughness, and the tangent normal, per texel."""
    with path.open("rb") as src:
        src.seek(-8 - SIDE * HEIGHT * 8, 2)
        if _header(src, "<2I") != (SIDE, HEIGHT):
            raise ValueError("Incorrect exterior material size")
        return np.fromfile(src, np.uint8).reshape(HEIGHT, SIDE, 2, 4)


def detail_map(texels, target):
    """Turn native texels into V01 planes."""
    texels = texels.reshape(-1, 2, 4).copy()
    paint, normal = texels[:, 0], texels[:, 1]
    orm = np.full_like(paint, 255)
    orm[:, 1] = paint[:, 3]
    orm[:, 2] = 0
    paint[:, 3] = 255
    with target.open("wb") as out:
        out.write(struct.pack("<2I", SIDE, HEIGHT))
        for plane in (paint, normal, orm):
            plane.tofile(out)


def village(p):
    # Positive determinant. Studio X right, Y up and Z towards the camera.
    return p[:, (0, 2, 1)] * np.array([1, -1, 1], dtype="f")


def radial_frame(tangent, segments):
    """Parallel transport along each guide, including trimmed and reordered strands."""
    count = len(tangent)
    linked = np.zeros(count, bool)
    linked[segments + 1] = True
    order = np.arange(count)
    depth = order - np.maximum.accumulate(np.where(linked, 0, order))
    normal = np.empty_like(tangent)
    root = ~linked
    axis = np.eye(3, dtype="f")[np.argmin(abs(tangent[root]), axis=1)]
    normal[root] = unit(np.cross(tangent[root], axis))
    for k in range(1, depth.max() + 1):
        i = np.flatnonzero(depth == k)
        a, b = tangent[i - 1], tangent[i]
        half = unit(a + b)
        n = normal[i - 1]
        normal[i] = unit(n - 2 * half * (n * half).sum(1, keepdims=True))
    return normal, np.cross(tangent, normal)


def needed(centres, more):
    """Mark the points that hold each strand within STRAND_SLACK of its full curve.

    Most body hairs are a few millimetres long and almost straight. Their
    spare points would add about two million triangles to each man.
    `more` marks each point that its strand continues from.
    """
    centres = centres.astype(float)
    at = np.flatnonzero(more & ~np.append(False, more[:-1]))
    end = np.flatnonzero(more & ~np.append(more[1:], False)) + 1
    keep = np.zeros(len(more), bool)
    keep[at] = True
    while len(at):
        reach, going, step = at + 1, np.arange(len(at)), 2
        while len(going := going[at[going] + step <= end[going]]):
            first = at[going]
            chord = centres[first + step] - centres[first]
            size = np.maximum((chord * chord).sum(1), 1e-18)
            near = np.ones(len(going), bool)
            for i in range(1, step):
                p = centres[first + i] - centres[first]
                u = np.clip((p * chord).sum(1) / size, 0, 1)
                near &= ((p - chord * u[:, None]) ** 2).sum(1) <= STRAND_SLACK**2
            going = going[near]
            reach[going] = at[going] + step
            step += 1
        keep[reach] = True
        at, end = reach[reach < end], end[reach < end]
    return keep


def tubes(v, t):
    # The Studio expands paired vertices in screen space. Build ray-visible
    # circular sections on the same centreline, with the exported SI radii.
    pairs = t.reshape(-1, 6)
    if (pairs[:, 0] % 2).any() or not np.all(pairs == pairs[:, :1] + [0, 1, 2, 2, 1, 3]):
        raise ValueError("Unexpected strand topology")
    if not np.array_equal(v[::2, :3], v[1::2, :3]):
        raise ValueError("Unpaired strand centres")
    more = np.zeros(len(v) // 2, bool)
    more[pairs[:, 0] // 2] = True
    keep = needed(v[::2, :3], more)
    source = v[::2][keep]
    segments = np.flatnonzero(more[keep]).astype(np.uint32)
    tangent = unit(village(source[:, 4:7]))
    right, up = radial_frame(tangent, segments)
    radius = abs(source[:, 7:8])
    radial = np.stack((right, -0.5 * right + 0.8660254 * up, -0.5 * right - 0.8660254 * up), axis=1)
    points = village(source[:, :3])[:, None] + radial * radius[:, None]
    verts = vertex(
        points.reshape(-1, 3),
        radial.reshape(-1, 3),
        source[:, 8:11].repeat(3, axis=0),
        source[:, 11].repeat(3),
        0.036,
    )
    band = np.array([[0, 1, 3], [3, 1, 4], [1, 2, 4], [4, 2, 5], [2, 0, 5], [5, 0, 3]], dtype="<u4")
    faces = (segments[:, None, None] * 3 + band).reshape(-1, 3)
    return verts, faces


def mapped_skin(v, t, uv, bare=None):
    # Each primitive has one material. Split only the chart perimeter,
    # keeping both copies at the very same rest position and normal.
    # bare holds the same vertices as they look outside the chart.
    st = uv[t]
    du, dv = st[:, 1] - st[:, 0], st[:, 2] - st[:, 0]
    mapped = (st[:, :, 0] >= 0).all(axis=1) & (du[:, 0] * dv[:, 1] > du[:, 1] * dv[:, 0])
    if not mapped.any():
        raise ValueError("Empty skin detail chart")
    plain = np.unique(t[~mapped])
    indices, faces = np.unique(t[mapped].ravel(), return_inverse=True)
    detail = v[indices].copy()
    detail[:, 8:11] *= 2
    detail[:, 3] = 1
    detail[:, 12:14] = uv[indices]
    detail[:, 14] = LOCAL_MAP
    corners = np.empty_like(t)
    corners[mapped] = faces.reshape(-1, 3)
    corners[~mapped] = len(detail) + np.searchsorted(plain, t[~mapped])
    return np.vstack((detail, (v if bare is None else bare)[plain])), corners


def eye_surface(result, v):
    tags = v[:, 3]
    lens = tags == 2
    # Clear shell. The rear surface meets fluid, the front meets air. Light
    # enters through the film of tears. The index used by keratometers gives
    # its reflection and the power of the whole cornea in one surface.
    result[lens, 3] = 0.0
    result[lens, 7:11] = 0.0
    result[lens, 12] = v[lens, 7]
    result[lens, 14:] = (-2.0, 1.3375)
    result[(tags == 3) | (tags == 6), 7] = 0.003
    # The wet bulbar film is thin relative to the sclera. Keep its
    # continuous colour chart and resolve the sheen in the coating lobe.
    result[tags == 5, 7] = 0.034
    result[tags == 255, 7] = 0.047
    mapped = v[:, 12] >= 0
    result[mapped, 12:14] = v[mapped, 12:14]
    result[mapped, 14] = LOCAL_MAP
    result[mapped, 8:11] *= 2
    result[mapped, 3] = 1


def exterior(path, *, stance=None, paint=None):
    for layer, source, faces in read(path):
        if layer == 0 and source[0, 3] == cover.TAG:
            # It is an item of its own, below everything that she wears.
            continue
        rest = source
        if stance is not None and layer in (SKIN, HAIR):
            source = stance.apply(source)
        if layer == HAIR:
            yield "hair", *tubes(source, faces)
            continue
        mask = source[:, 3] != 0
        v = source[mask]
        t = np.cumsum(mask, dtype=np.uint32)[faces] - 1
        result = vertex(village(v[:, :3]), village(v[:, 4:7]), v[:, 8:11], v[:, 11], 0.031)
        if layer == SKIN:
            result[:, 7] = 0.026
            bare = paint and paint.bare(result, rest, mask)
            yield "skin", *mapped_skin(result, t, v[:, 12:14], bare)
        else:
            if layer & EYES:
                eye_surface(result, v)
                if paint is not None:
                    paint.lids(result, v)
                # Keep the lid lining with the head, distinguishing it from
                # the mobile corneal shell without relying on colour or gloss.
                mobile = v[:, 3] != 255
                if np.any(mobile[t] != mobile[t[:, :1]]):
                    raise ValueError("The eye shares geometry with the lid")
                for keep, binding in [(~mobile, None), (mobile, "gaze")]:
                    if keep.any():
                        indices = np.cumsum(keep, dtype=np.uint32) - 1
                        yield ("eyes", binding), result[keep], indices[t[keep[t[:, 0]]]]
            else:
                yield "cloth", result, t
