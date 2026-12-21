"""Reconstruct a plain English sword for the Village in BlenderCLI.

Dimensions, taper, fuller, cross and pommel based on Royal Armouries IX.13.
Grip covering, individual sections and in-use surface finish are conjectural.
Coordinates are mm about the centre of a closed hand. +Z points to the tip.
"""
from pathlib import Path
import struct
import sys

import bmesh
import bpy
import numpy as np

THROAT, LENGTH = 51, 695
TAU = np.pi * 2


def surface(name, rings, texcoords, polish):
    """Build a closed shell. Keep the welded normals across the UV seam."""
    count, around, _ = rings.shape
    faces = []
    for i in range(count - 1):
        for j in range(around):
            a, b = i * around + j, i * around + (j + 1) % around
            faces.append((a, b, b + around, a + around))
    faces += [tuple(reversed(range(around))), tuple(range((count - 1) * around, count * around))]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata((rings.reshape(-1, 3) * 0.001).tolist(), [], faces)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    if any(not e.is_manifold for e in bm.edges):
        raise ValueError(f"Open seam on {name}")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    if bm.calc_volume(signed=True) <= 0:
        raise ValueError(f"Invalid winding on {name}")
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    points = np.empty((count * around, 3), dtype="<f4")
    normals = np.empty_like(points)
    mesh.vertices.foreach_get("co", points.ravel())
    mesh.vertices.foreach_get("normal", normals.ravel())
    triangles = np.empty((len(mesh.polygons), 3), dtype="<u4")
    mesh.loops.foreach_get("vertex_index", triangles.ravel().view("<i4"))
    v = np.zeros((count, around, 16), dtype="<f4")
    v[:, :, :3] = points.reshape(count, around, 3)
    v[:, :, 4:7] = normals.reshape(count, around, 3)
    v[:, :, 3] = polish
    v[:, :, 7] = 0.04
    v[:, :, 8:11] = 1
    v[:, :, 12:14] = texcoords
    v[:, :, 14] = -1
    bpy.data.meshes.remove(mesh)
    return v.reshape(-1, 16), triangles


def blade():
    # The broad shallow fuller feathers out at two thirds. Preserve a fine
    # edge land and a rounded end rather than singular zero-area triangles.
    profile = np.array([[-1, 0], [-0.995, 0.08], [-0.942, 0.23], [-0.41, 0.92],
                        [-0.33, 1.00], [-0.26, 0.96], [-0.16, 0.88], [0, 0.85],
                        [0.16, 0.88], [0.26, 0.96], [0.33, 1], [0.41, 0.92],
                        [0.942, 0.23], [0.995, 0.08], [1, 0]])
    profile = np.concatenate([profile, profile[-2:0:-1] * [1, -1]])
    rows, chart, rough = [], [], []
    for z in [-5, 0, *range(3, 690, 5), 690, 693, 694.8, 695]:
        x, y = profile.T
        scale = np.interp(z, [0, 452, 616, 685, 695], [22, 12.3, 7.45, 1.9, 0.17])
        thickness = np.interp(z, [0, 280, 550, 685, 695], [3.45, 2.80, 2.27, 0.76, 0.12])
        blend = np.clip((z - 365) / 97, 0, 1)
        hollow = np.clip(1 - (x / 0.32) ** 2, 0, 1) * 0.24
        web = (abs(y) - hollow) * (1 - blend) + (1 - abs(x)) * blend
        rows.append(np.column_stack((x * scale, np.sign(y) * thickness * web, x * 0 + z + THROAT)))
        chart.append(np.column_stack((0.5 + x * scale / 56, x * 0 + z / 196)))
        rough.append(0.58 + 0.35 * (1 - x * x))
    return surface("Hollow ground blade", np.array(rows), np.array(chart), np.array(rough))


def cross():
    # Sweep a lightly broken hexagon through a shallow down-curve.
    q = np.arange(6) * TAU / 6
    p = np.column_stack((np.sin(q), np.cos(q)))
    section = np.array([v * (1 - s) + p[(i + j) % 6] * s for i, v in enumerate(p)
                        for j, s in [(-1, 0.12), (-1, 0.022), (1, 0.022), (1, 0.12)]])
    y, z = section.T
    rows, chart = [], []
    for x in [-91, -90.8, -90, *range(-88, 89, 2), 90, 90.8, 91]:
        u = abs(x) / 91
        r = np.interp(u, [0, 0.20, 0.34, 0.984, 0.997, 1], [8, 7.6, 6.2, 4.7, 4.39, 3.6])
        rows.append(np.column_stack((y * 0 + x, r * y, THROAT - 5 + r * 0.86 * z + u ** 1.84 * 16)))
        chart.append(np.column_stack((x / 56 + 0 * y, 0.20 + z / 16)))
    return surface("Slender hexagonal cross", np.array(rows), np.array(chart), 1.)


def wheel():
    # Turned rim and shallow dished circular faces, with a peened tang.
    half = [(0, 20.6), (4.6, 20.6), (5.8, 20.4), (6.6, 19.9), (7, 19.1),
            (7.1, 17.7), (7, 16.3), (6.8, 15.9), (6.4, 15.5), (6.3, 15),
            (6.4, 13.5), (7.5, 11), (9.6, 7.9), (10.3, 6), (10.6, 3), (10.6, 0.2)]
    profile = [(-y, r) for y, r in half[:0:-1]] + half
    q = np.arange(80) * TAU / 80
    rows, chart = [], []
    for y, r in profile:
        x, z = r * np.cos(q), r * np.sin(q)
        rows.append(np.column_stack((x, x * 0 + y, z - 70.9)))
        chart.append(np.column_stack((x / 56, z / 196)))
    return surface("Small wheel pommel", np.array(rows), np.array(chart), 0.97)


def handle():
    # Oval hardwood core, cord under a worn leather cover, eased shoulders.
    q = np.arange(40) * TAU / 40
    rows, chart = [], []
    for z in np.linspace(-54, 42, 156):
        r = np.interp(z, [-54, -51, -49, -41, -19, 18, 37, 39.5, 42],
                      [8, 9.9, 10.6, 10.1, 11.7, 11.3, 11.95, 11.87, 10.4])
        binding = (np.cos(TAU * z / 5.7 + q) + 1) / 2
        radius = r + 0.41 * binding ** 1.6
        x, y = 1.22 * radius * np.cos(q), radius * np.sin(q)
        rows.append(np.column_stack((x, y, x * 0 + z)))
        chart.append(np.column_stack((np.sin(q) / 2, x * 0 + z / 52)))
    return surface("Leather grip", np.array(rows), np.array(chart), 1.)


def material(file, metal):
    # Seamless physical grain with separate roughness and tangent slopes.
    w, h = 128, 512 if metal else 128
    rng = np.random.default_rng(1368 + int(metal))
    def band(sx, sy):
        y, x = np.meshgrid(np.fft.fftfreq(h), np.fft.fftfreq(w), indexing="ij")
        white = np.fft.fft2(rng.normal(size=(h, w)))
        value = np.fft.ifft2(white * np.exp(-12 * ((x*sx)**2 + (y*sy)**2))).real
        return value / value.std()
    cloud = band(9, 11)
    grain = band(0.6, 21) if metal else band(0.7, 0.7)
    if metal:
        colour = [196, 199, 201] * (1 + 0.023 * cloud + 0.017 * grain)[:, :, None]
        rough = 0.353 + 0.033 * cloud + 0.031 * grain
        height = 0.009 * cloud + 0.012 * grain
    else:
        colour = [79, 50, 32] * (1 + 0.092 * cloud + 0.071 * grain)[:, :, None]
        rough = 0.585 + 0.048 * cloud + 0.043 * grain
        height = 0.146 * grain + 0.054 * cloud
    slope = [np.roll(height, 1, d) - np.roll(height, -1, d) for d in [1, 0]]
    unit = np.stack([*slope, np.ones_like(height)], axis=2)
    unit /= np.linalg.norm(unit, axis=2, keepdims=True)
    orm = np.stack([np.ones_like(rough), rough, np.full_like(rough, float(metal))], axis=2)
    file.write(struct.pack("<II", w, h))
    for plane in (colour, 127.5 * (1 + unit), 255 * orm):
        rgba = np.full((h, w, 4), 255, dtype=np.uint8)
        rgba[:, :, :3] = np.clip(np.round(plane), 0, 255)
        file.write(rgba.tobytes())


def make(dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("wb") as file:
        file.write(b"SW01")
        for steel, parts in [(True, [blade(), cross(), wheel()]), (False, [handle()])]:
            material(file, steel)
            base = 0
            indices = []
            for v, t in parts:
                indices.append(t + base)
                base += len(v)
            vertices = np.vstack([v for v, _ in parts])
            faces = np.vstack(indices)
            if not np.isfinite(vertices).all() or np.linalg.norm(vertices[:, 4:7], axis=1).min() < 0.9:
                raise ValueError("Bad surface frame")
            file.write(struct.pack("<II", len(vertices), len(faces)))
            file.write(vertices.astype("<f4").tobytes())
            file.write(faces.astype("<u4").tobytes())
            print("Steel" if steel else "Leather", len(vertices), "vertices", len(faces), "triangles")


if __name__ == "__main__":
    make(Path(sys.argv[-1]))
