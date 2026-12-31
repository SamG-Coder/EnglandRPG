"""Build a measured lighting and movement room in BlenderCLI.

The room is a development instrument. It has a surveyed level deck with
fine half-metre registration marks, two area sources and chamfered rails.
Run blender.exe tools/blender/showroom.py fixtures/arms/showroom.json.
"""
import json
import struct
import sys
from pathlib import Path

import bmesh
import numpy as np


SIZE = 256
TIMBER = 2 + 3 * SIZE * SIZE
KEY = [[-3.6, -2.1, 4.7], [1.67, 0, 0], [0, -1.5, 0], [12.1, 11.44, 10.3]]
FILL = [[4.7, 2.6, 2.85], [0, -1.8, 0], [0, 0, 1.45], [5.2, 5.6, 6.2]]


def relief(file, wood):
    rng = np.random.default_rng(701 + int(wood))
    n = SIZE
    y, x = np.meshgrid(np.fft.fftfreq(n), np.fft.fftfreq(n), indexing="ij")

    def band(u, v):
        signal = np.fft.fft2(rng.normal(size=(n, n)))
        scale = np.exp(-10 * ((x*u)**2 + (y*v)**2))
        q = np.fft.ifft2(signal * scale).real
        return q / q.std()

    if wood:
        large = band(14, 3.2)
        small = band(6, .6)
        grain = np.sin(.46 * large + np.arange(n)[:, None] * 2 * np.pi / 8)
        relief = .096 * small + .052 * grain
        texture = .104 * large + .069 * small + .079 * grain
    else:
        large = band(19, 19)
        small = band(3.5, 3.5)
        relief = .074 * band(.8, .8) + .017 * large
        texture = .025 * large + .024 * small + .24 * relief
    dx, dy = [np.roll(relief, 1, d) - np.roll(relief, -1, d) for d in [1, 0]]
    ones = np.ones_like(x)
    slope = np.stack([dx, dy, ones], 2)
    slope /= np.linalg.norm(slope, axis=2, keepdims=True)
    file.write(struct.pack("<II", n, n))
    for plane in (np.repeat((.805 + texture)[:, :, None], 3, 2), .5 + .5 * slope,
                  np.stack([ones, .82 + .042 * small, ones * 0], 2)):
        rgba = np.full((n, n, 4), 255, np.uint8)
        rgba[:, :, :3] = np.clip(np.rint(255 * plane), 0, 255)
        file.write(rgba.tobytes())


def box(size, bevel):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, verts=bm.verts[:], vec=size)
    if bevel:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=2, affect="EDGES")
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.normal_update()
    for f in bm.faces:
        yield [tuple(v.co) for v in f.verts], tuple(f.normal)
    bm.free()


def build(path):
    path.parent.mkdir(exist_ok=True, parents=True)
    parts, data, faces = [], [], []

    def begin(name, role="surface"):
        parts.append(dict(name=name, triangles=0, role=role))

    def polygon(points, normal, colour, material=-1, elevation=0, rough=.9):
        first = len(data)
        axis = np.argmax(np.abs(normal))
        for p in points:
            x, y, z = p
            uv = [(y, z), (x, z), (x, y)][axis]
            u, v = (uv[0] * .6, uv[1] * 1.63) if material == TIMBER else uv
            data.append((*p, rough, *normal, .038, *colour, elevation, u, v, material, 0))
        for i in range(2, len(points)):
            faces.append((first, first + i - 1, first + i))
            parts[-1]["triangles"] += 1

    def member(p, size, colour, material, bevel=.006):
        for points, normal in box(size, bevel):
            polygon(np.array(points) + p, normal, colour, material)

    def quad(c, a, b, colour, material, elevation=0, rough=.92):
        c, a, b = np.array(c), np.array(a), np.array(b)
        n = np.cross(a, b)
        polygon([c-a-b, c+a-b, c+a+b, c-a+b], n / np.linalg.norm(n),
                colour, material, elevation, rough)

    begin("Ground | level deck")
    quad([0, 0, 0], [6, 0, 0], [0, 8, 0], [.216, .224, .211], 0)
    begin("Registration | scale")
    for axis in range(2):
        for i in range(-11, 12):
            c = i * .5
            wide = i % 2 == 0
            long = 5.98
            thickness = .003 if wide else .0015
            a, b = (long, thickness) if axis else (thickness, long)
            pos = (0, c) if axis else (c, 0)
            pigment = [.43, .356, .225] if wide else [.106, .112, .119]
            quad([*pos, .0004 + axis * .0002], [a, 0, 0], [0, b, 0], pigment, -1)
    begin("Shell | lime")
    clay = [.61, .579, .516]
    for s in [-1, 1]:
        quad([0, s*8, 2.65], [s*6.02, 0, 0], [0, 0, 2.66], clay, 0)
        quad([s*6, 0, 2.65], [0, -s*8.02, 0], [0, 0, 2.66], clay, 0)
    quad([0, 0, 5.3], [0, 8, 0], [6, 0, 0], [.48, .46, .42], 0)
    begin("Frame | oak")
    oak = [.31, .177, .084]
    for s in [-1, 1]:
        for z, h in [(.104, .20), (1.16, .076), (3.86, .14)]:
            member([0, s*7.944, z], (11.96, .101, h), oak, TIMBER)
            member([s*5.944, 0, z], (.101, 15.97, h), oak, TIMBER)
        for x in range(-5, 6, 2):
            member([x, s*7.868, 2.65], (.16, .156, 5.3), oak, TIMBER, .009)
        for y in range(-7, 8, 2):
            member([s*5.868, y, 2.65], (.156, .16, 5.3), oak, TIMBER, .009)
    for y in range(-7, 8, 2):
        member([0, y, 5.109], (11.84, .18, .32), oak, TIMBER, .014)
    for i, panel in enumerate([KEY, FILL]):
        begin("Light | " + ["silk", "bounce"][i], ["emitter", "fill"][i])
        quad(*panel, -1, i+1)
    doc = dict(version=1, eye=[0, -.88, 1.6], aim=[0, 1.1, 1.53], fov=64,
               light=KEY, fill=FILL, vertices=len(data), triangles=len(faces),
               parts=parts, maps=True)
    with path.with_suffix(".bin").open("wb") as file:
        file.write(np.array(data, "<f4").tobytes())
        file.write(np.array(faces, "<u4").tobytes())
    with path.with_suffix(".maps").open("wb") as file:
        relief(file, False)
        relief(file, True)
    path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("Showroom", len(data), "vertices", len(faces), "triangles")


if __name__ == "__main__":
    target = Path(sys.argv[-1])
    if target.suffix != ".json":
        raise SystemExit(__doc__)
    build(target)
