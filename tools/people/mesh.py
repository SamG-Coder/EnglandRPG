"""The native Village vertex layout, in local metres, Z up, front towards -Y."""

import shutil
import tempfile
from pathlib import Path

import numpy as np


def unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-16)


def vertex(points, normals, colour, roughness, specular):
    v = np.zeros((len(points), 16), dtype="<f4")
    v[:, :3] = points
    v[:, 3] = roughness
    v[:, 4:7] = unit(normals)
    v[:, 7] = specular
    v[:, 8:11] = np.clip(colour, 0, 1)
    v[:, 14] = -1
    return v


def write_item(folder: Path, slot, name, parts):
    """Stream one complete item. Indices are local to this item alone."""
    target = folder / (name + ".bin")
    count = triangles = 0
    sections = []
    with tempfile.TemporaryFile(dir=folder) as indices, target.open("wb") as output:
        for layer, v, t in parts:
            layer, binding = layer if isinstance(layer, tuple) else (layer, None)
            if v.shape[1:] != (16,) or t.shape[1:] != (3,) or not len(t):
                raise ValueError("Empty mesh or invalid layout")
            if not np.isfinite(v).all() or t.max() >= len(v) or t.min() < 0:
                raise ValueError("Invalid item geometry")
            gloss = v[:, [3, 7]]
            if gloss.min() < 0 or gloss.max() > 1 or v[:, 8:11].min() < 0:
                raise ValueError("Roughness, reflection or tint outside the engine's range")
            v.astype("<f4", copy=False).tofile(output)
            (t.astype("<u4") + count).tofile(indices)
            count += len(v)
            triangles += len(t)
            if (
                not sections
                or sections[-1]["layer"] != layer
                or sections[-1].get("binding") != binding
            ):
                sections.append(dict(layer=layer, triangles=0))
                if binding is not None:
                    sections[-1]["binding"] = binding
            sections[-1]["triangles"] += len(t)
        indices.seek(0)
        shutil.copyfileobj(indices, output, length=2**20)
    return dict(slot=slot, asset=name, vertices=count, triangles=triangles, sections=sections)
