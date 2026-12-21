"""Integrate the Blender sword as oriented tetrahedra about the grip.

The measured overall mass constrains the combined inertia. The distribution
between metal and the wooden core with its wrapping is an estimate.
"""
import argparse
import struct
from pathlib import Path

import numpy as np


def properties(path):
    mass = 0.
    moment = np.zeros(3)
    second = np.zeros((3, 3))
    with path.open("rb") as file:
        if file.read(4) != b"SW01":
            raise ValueError("Expected a SW01 blade")
        for density in (7800., 810.):
            w, h = struct.unpack("<II", file.read(8))
            file.seek(12*w*h, 1)
            nv, nt = struct.unpack("<II", file.read(8))
            vertices = np.fromfile(file, "<f4", 16 * nv).reshape(nv, 16)
            ids = np.fromfile(file, "<u4", 3 * nt).reshape(nt, 3)
            triangle = vertices[ids, :3].astype(float)
            dm = np.linalg.det(triangle) * (density / 6)
            points = triangle.sum(axis=1)
            mass += dm.sum()
            moment += dm @ points * .25
            second += np.einsum("i,ijk,ijl->kl", dm / 20, triangle, triangle)
            second += np.einsum("i,ik,il->kl", dm / 20, points, points)
        if file.read():
            raise ValueError("Trailing geometry")
    centre = moment / mass
    cov = (second / mass - np.outer(centre, centre)) * .745
    inertia = np.eye(3) * np.trace(cov) - cov
    return centre, inertia


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("file", nargs="?", type=Path, default=Path("fixtures/arms/IX13.bin"))
    cm, tensor = properties(cli.parse_args().file)
    print("Centre relative to grip (m)", cm)
    print("Inertia at mass centre (kg m²)")
    print(tensor)
