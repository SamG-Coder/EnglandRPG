"""Write the small things that the living village can put anywhere.

src/scene/objects.rs reads them and assets/life/objects.json lists them. The
shapes are in metres about the place where a hand holds them. +Z runs along
whatever is long, away from the wrist of a closed hand.
"""
import struct
import sys
import zlib

import bmesh
import bpy
import numpy as np

LAYERS = ("wood", "straw", "stone", "metal", "ceramic", "glass", "bark", "linen", "wool",
          "leather", "leaves", "other")  # fmt: skip


def shell(name, rings, uv, rough=1.0, tint=1.0):
    """A closed skin through rings of points, with a flat face at both ends.

    rings is (rows, around, 3) in metres and uv is (rows, around + 1, 2). The
    map runs once round and is cut where it meets itself. A row can be given
    twice with other places on the map, such as round the edge of an end face.
    rough and tint scale the chart, as one number or at each point of rings.
    """
    rings, uv = np.asarray(rings, dtype=float), np.asarray(uv, dtype=float)
    count, around, _ = rings.shape
    if uv.shape != (count, around + 1, 2):
        raise ValueError(f"the map of {name} needs {(count, around + 1, 2)}, not {uv.shape}")
    # Blender sees each row once. What it makes goes back to both of a pair.
    fresh = np.append(True, np.abs(np.diff(rings, axis=0)).max(axis=(1, 2)) > 1e-9)
    single = np.cumsum(fresh) - 1
    first = np.flatnonzero(fresh)
    last = np.append(first[1:], count) - 1
    rows = len(first)
    i, j = np.meshgrid(np.arange(rows - 1), np.arange(around), indexing="ij")
    k = (j + 1) % around
    corners = [i * around + j, i * around + k, (i + 1) * around + k, (i + 1) * around + j]
    faces = np.stack(corners, axis=-1).reshape(-1, 4).tolist()
    faces += [list(range(around))[::-1], list(range((rows - 1) * around, rows * around))]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(rings[first].reshape(-1, 3).tolist(), [], faces)
    work = bmesh.new()
    work.from_mesh(mesh)
    if any(not edge.is_manifold for edge in work.edges):
        raise ValueError(f"open seam on {name}")
    bmesh.ops.recalc_face_normals(work, faces=work.faces[:])
    bmesh.ops.triangulate(work, faces=work.faces[:])
    if work.calc_volume(signed=True) <= 0:
        raise ValueError(f"{name} is inside out")
    work.to_mesh(mesh)
    work.free()
    mesh.update()
    normals = np.empty((rows * around, 3), dtype="<f4")
    mesh.vertices.foreach_get("normal", normals.ravel())
    corner = np.empty((len(mesh.polygons), 3), dtype="<i4")
    mesh.loops.foreach_get("vertex_index", corner.ravel())
    bpy.data.meshes.remove(mesh)
    row, column = np.divmod(corner, around)
    low, high = row.min(axis=1, keepdims=True), row.max(axis=1, keepdims=True)
    # Between two rows: the last of the lower pair and the first of the upper.
    # An end face takes the outermost of its pair.
    side = np.where(row == low, last[row], first[row])
    end = np.where(row == 0, first[row], last[row])
    row = np.where(low == high, end, side)
    # The face over the cut ends in the extra column.
    cut = (np.ptp(column, axis=1, keepdims=True) > 1) & (low != high)
    column = np.where(cut & (column == 0), around, column)
    triangles = (row * (around + 1) + column).astype("<u4")
    loop = np.append(np.arange(around), 0)
    vertices = np.zeros((count, around + 1, 16), dtype="<f4")
    vertices[:, :, :3] = rings[:, loop]
    vertices[:, :, 4:7] = normals.reshape(rows, around, 3)[single][:, loop]
    vertices[:, :, 3] = np.broadcast_to(rough, (count, around))[:, loop]
    vertices[:, :, 7] = 0.04
    vertices[:, :, 8:11] = np.broadcast_to(tint, (count, around, 3))[:, loop]
    vertices[:, :, 12:14] = uv
    vertices[:, :, 14] = -1
    return vertices.reshape(-1, 16), triangles


def noise(seed, h, w, sizes):
    """A field that repeats at its edges. sizes are lengths in texels (x, y)."""
    y, x = np.meshgrid(np.fft.fftfreq(h), np.fft.fftfreq(w), indexing="ij")
    white = np.fft.fft2(np.random.default_rng(seed).normal(size=(h, w)))
    value = np.fft.ifft2(white * np.exp(-2 * ((x * sizes[0]) ** 2 + (y * sizes[1]) ** 2))).real
    return value / value.std()


def chart(colour, rough, height, pitch, metal=0.0):
    """The three planes of a map. colour is sRGB from 0 to 255 as (h, w, 3).

    height is the relief in metres and pitch the metres that one texel spans
    along x and along y. It gives the normals.
    """
    h, w = height.shape
    slope = [(np.roll(height, 1, axis) - np.roll(height, -1, axis)) / (2 * step)
             for axis, step in zip((1, 0), pitch, strict=True)]  # fmt: skip
    unit = np.stack([*slope, np.ones_like(height)], axis=2)
    unit /= np.linalg.norm(unit, axis=2, keepdims=True)
    orm = np.stack([np.ones((h, w)), np.broadcast_to(rough, (h, w)),
                    np.broadcast_to(metal, (h, w))], axis=2)  # fmt: skip
    planes = []
    for plane in (np.broadcast_to(colour, (h, w, 3)), 127.5 * (1 + unit), 255 * orm):
        rgba = np.full((h, w, 4), 255, dtype=np.uint8)
        rgba[:, :, :3] = np.clip(np.round(plane), 0, 255)
        planes.append(rgba)
    return planes


def tidy(shells):
    """Round to what can be seen, which packs the file more tightly."""
    done = []
    for vertices, faces in shells:
        v = vertices.copy()
        v[:, :3] = np.round(v[:, :3] * 2e5) / 2e5
        v[:, 4:7] = np.round(v[:, 4:7] * 512) / 512
        v[:, 3] = np.round(v[:, 3] * 64) / 64
        v[:, 8:14] = np.round(v[:, 8:14] * 1024) / 1024
        done.append((v, faces))
    return done


def closed(points):
    """The map runs along the shape and ends where it began."""
    return np.concatenate([points, points[:, :1]], axis=1)


def wanted(models):
    """The names given before the target, in the order of models, or all."""
    names = sys.argv[1:-1]
    if unknown := [name for name in names if name not in models]:
        raise SystemExit(f"no such model: {', '.join(unknown)}. There are {', '.join(models)}")
    return [name for name in models if name in names] or list(models)


def write(dest, surfaces):
    """surfaces holds (layer, planes of its chart, shells) for each material.

    Without planes a surface has the chart of the one before.
    """
    # A tool that is started without its target has its own source here.
    if dest.suffix != ".bin":
        raise ValueError(f"where to? {dest} is no .bin")
    dest.parent.mkdir(parents=True, exist_ok=True)
    data = [struct.pack("<I", len(surfaces))]
    for layer, planes, shells in surfaces:
        h, w = planes[0].shape[:2] if planes else (0, 0)
        if layer not in LAYERS or planes and any(n & (n - 1) or not 16 <= n <= 2048 for n in (w, h)):
            raise ValueError(f"no such surface: {layer}, {w} by {h}")
        starts = np.cumsum([0, *(len(v) for v, _ in shells)])
        vertices = np.vstack([v for v, _ in shells]).astype("<f4")
        faces = np.vstack([t + s for (_, t), s in zip(shells, starts, strict=False)]).astype("<u4")
        if not np.isfinite(vertices).all() or np.linalg.norm(vertices[:, 4:7], axis=1).min() < 0.9:
            raise ValueError(f"bad normals on {layer}")
        if vertices[:, 3].min() < 0 or vertices[:, 3].max() > 1:
            raise ValueError(f"{layer} is rougher than its chart")
        data += [layer.encode().ljust(16, b"\0"), struct.pack("<II", w, h)]
        data += [plane.tobytes() for plane in planes or []]
        data += [struct.pack("<II", len(vertices), len(faces)), vertices.tobytes(), faces.tobytes()]
        size = np.ptp(vertices[:, :3], axis=0) * 1000
        print(f"{layer}: {len(vertices)} vertices, {len(faces)} triangles, "
              f"{size[0]:.0f} x {size[1]:.0f} x {size[2]:.0f} mm")  # fmt: skip
    # A game that is just being started reads the old model or the new one.
    fresh = dest.with_suffix(".new")
    fresh.write_bytes(b"OB01" + zlib.compress(b"".join(data), 9))
    fresh.replace(dest)
    print(dest, dest.stat().st_size, "bytes")


def volume(vertices, triangles):
    """Cubic metres inside a closed shell, for its weight."""
    a, b, c = (vertices[triangles[:, i], :3].astype(float) for i in range(3))
    return float((a * np.cross(b, c)).sum() / 6)
