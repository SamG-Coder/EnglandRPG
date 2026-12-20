"""Check the two-panel fixture independently of Vulkan, DLSS and the GPU.

Offline CI from the repository root with BlenderCLI and its bundled NumPy

    blender.exe tools/studio/room.py out/room_lab/v4 --control
    blender.exe tools/studio/verify_room.py out/room_lab/v4/room.json
    blender.exe tools/studio/room.py out/room_lab/v5
    blender.exe tools/studio/verify_room.py out/room_lab/v5/room.json

The first command produces the JSON, indexed binary, physical maps and editable
Blender file. The second reads the actual native buffers, with no re-export.
Use a fresh directory for each fixture. The commands require no downloads.
On Windows, CPython 3.11+ and NumPy can also use the verified Embree backend
for both full 1600 x 900 grids instead of the default 400 x 225 camera probes.

    python -B tools/studio/verify_room.py out/room_lab/v5/room.json --full --embree D:/BlenderCLR/install/blender.shared
"""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import sys

import numpy as np


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load(path):
    h = json.loads(path.read_text(encoding="utf8"))
    n, m = h["vertices"], h["triangles"]
    sizes = {p["name"]: p["triangles"] for p in h["parts"]}
    require(h["version"] == 1 and h["maps"] and len(sizes) == len(h["parts"]) and
            min(sizes.values()) > 0 and sum(sizes.values()) == m, "bad part layout")
    binary = path.with_suffix(".bin")
    require(binary.stat().st_size == 64 * n + 12 * m, "bad buffer size")
    v = np.memmap(binary, "<f4", "r", shape=(n, 16))
    f = np.memmap(binary, "<u4", "r", offset=64 * n, shape=(m, 3))
    require(f.max() < n and np.isfinite(v).all() and (v[:, 15] == 0.).all() and
            (v[:, 14] >= -1.).all(), "expected opaque native surfaces")
    require(np.allclose(np.linalg.norm(v[:, 4:7], axis=1), 1., atol=2.e-5), "invalid normals")
    maps = np.memmap(path.with_suffix(".maps"), "<u4", "r")
    words = 0
    for start in np.unique(v[v[:, 14] >= 0., 14]):
        at = int(start)
        require(at == start and words <= at < words + 16 and not maps[words:at].any(),
                "bad material offset")
        w, height = map(int, maps[at:at + 2])
        require(min(w, height) > 0, "empty material")
        words = at + 2 + 3 * w * height
    require(words == len(maps), "missing or extra material data")
    end = 0
    parts = {}
    for name, count in sizes.items():
        parts[name] = f[end:end + count]
        end += count
        tag = {"Emitter": 1, "Fill": 2}.get(name, 0)
        require((v[parts[name], 11] == tag).all(), f"wrong light membership on {name}")
    return h, v, f, parts


def check_rig(h, v, parts):
    if "fires" in h:
        expected = ([.36, -2.46, 1.39], [.70, 1.15, 1.07], 74, [-.20, -2.15, 1.29], [.53, 1.12, 1.03])
    else:
        expected = ([.14, -2.22, 1.44], [0., 1.10, 1.12], 56, [-.42, -1.84, 1.32], [.08, 1.04, 1.17])
    camera_track = (h["eye"], h["aim"], h["fov"], h["track"]["eye_end"], h["track"]["aim_end"])
    require(camera_track == expected, "camera track changed")
    # Both source rectangles must coincide with the sampled parallelograms.
    for name, key in (("Emitter", "light"), ("Fill", "fill")):
        center, u, w, power = np.array(h[key])
        panel = v[parts[name]]
        require(len(panel) == 2 and (panel[..., 14] == -1.).all(), f"bad {name} panel")
        signs = ((-1, -1), (1, -1), (1, 1), (-1, 1))
        corners = np.array([center + i * u + j * w for i, j in signs])
        xyz = panel[..., :3]
        distance = np.linalg.norm(xyz[..., None, :] - corners, axis=-1)
        masks = sorted((1 << distance.argmin(axis=-1)).sum(axis=1).tolist())
        a, b, c = xyz.transpose(1, 0, 2)
        require(distance.min(axis=-1).max() < 1.e-5 and masks in ([7, 13], [11, 14])
                and (np.cross(b - a, c - a) @ np.cross(u, w) > 0.).all()
                and np.allclose(panel[..., 8:11], power), f"{name} sampling mismatch")
    require(h["light"][3][0] > h["light"][3][2] and h["fill"][3][0] < h["fill"][3][2],
            "expected a warm key and cool fill")
    require(h["portal"] == dict(center=[-2.16, .185, 1.895], half_size=[.745, .745], thickness=.12)
            and h["track"]["light_delta"] == [0., .72, -.34] and h["track"]["power_end"] == 1.,
            "aperture or light travel changed")
    moving = {p["name"]: p["motion"] for p in h["parts"] if "motion" in p}
    if "fires" in h:
        motion = moving.pop("J01 | Ewer")
        require(motion == dict(axis=[0, 0, 1], pivot=[0, 0, 0], degrees=0,
                               translation=[.23, .19, 0.], channel="prop"), "unexpected jug path")
        jug = v[parts["J01 | Ewer"].ravel(), :3]
        lo, hi = jug.min(axis=0), jug.max(axis=0) + motion["translation"]
        for name, faces in parts.items():
            if name == "J01 | Ewer":
                continue
            points = v[faces.ravel(), :3]
            overlap = np.minimum(hi, points.max(axis=0)) - np.maximum(lo, points.min(axis=0))
            require(overlap.min() < 1.e-6, f"jug sweep intersects {name}")
    require(moving == {"Shutter": dict(axis=[0, 0, 1], pivot=[0, 0, 0], degrees=0,
                                       translation=[0., 1.805, 0.])}, "unexpected rigid motion")
    return np.array(moving["Shutter"]["translation"])


@contextmanager
def intersector(xyz, faces, library):
    if library:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from embree_cpu import CPU, Mesh
        cpu = CPU(library)
        try:
            mesh = Mesh(cpu, xyz, faces)
            try:
                yield lambda eye, rays: mesh.trace(eye, rays, near=.0002)[:2]
            finally:
                mesh.close()
        finally:
            cpu.close()
    else:
        from mathutils.bvhtree import BVHTree
        tree = BVHTree.FromPolygons(xyz, faces, all_triangles=True)

        def cast(eye, rays):
            # Step off the source plane. Return distance in ray parameters,
            # just like the unnormalised ray interface in the Embree check.
            lengths = np.linalg.norm(rays, axis=1)
            values = []
            for start, ray in zip(eye + .0002 * rays, rays):
                _, _, face, dist = tree.ray_cast(start, ray)
                values.append((-1, np.inf) if face is None else (face, dist))
            index, dist = np.array(values).T
            return index.astype(int), dist / lengths + .0002
        yield cast


def camera(h, cast, parts, full):
    width, height = (1600, 900) if full else (400, 225)
    x, y = np.meshgrid((np.arange(width) + .5) * 2. / width - 1.,
                       (height - 1. - 2. * np.arange(height)) / width)
    sizes = np.array([len(t) for t in parts.values()])
    for step, suffix in ((h, ""), (h["track"], "_end")):
        eye = np.array(step["eye" + suffix])
        forward = np.array(step["aim" + suffix]) - eye
        forward /= np.linalg.norm(forward)
        right = np.cross(forward, [0., 0., 1.])
        right /= np.linalg.norm(right)
        plane = x[..., None] * right + y[..., None] * np.cross(right, forward)
        direction = forward + np.tan(np.radians(h["fov"]) / 2.) * plane
        faces, _ = cast(eye, direction.reshape(-1, 3))
        require(faces.min() >= 0, "a camera ray escaped the room")
        hits = np.bincount(np.searchsorted(sizes.cumsum(), faces, side="right"), minlength=len(parts))
        for name, count in zip(parts, hits):
            if name in ("Emitter", "Fill", "Shutter"):
                require(count == 0, f"visible {name}")
            elif name.startswith(("Grey ", "Roughness ")):
                require(count > 90, f"missing comparison sample {name}")
    print(f"Two {width} x {height} camera grids fully enclosed, panels offscreen")


def visibility(h, cast):
    # The hearth moves the frame post to the western edge of the return.
    edge = 1.24 if "fires" in h else 1.55
    x, z = np.meshgrid(np.linspace(-.16, edge, 120), np.linspace(1.15, 2., 60))
    target = np.column_stack((x.ravel(), np.full(x.size, 2.), z.ravel()))
    fractions = []
    for key, time in (("light", 0.), ("light", .5), ("light", 1.), ("fill", 0.)):
        center, u, w, _ = np.array(h[key])
        center += time * np.array(h["track"]["light_delta"])
        for i in (-.99, 0., .99):
            for j in (-.99, 0., .99):
                p = center + i * u + j * w
                _, t = cast(p, target - p)
                fractions.append(np.mean(np.abs(t - 1.) < 1.e-5))
    return np.array(fractions).reshape(4, 9)


def standards(h, cast, v, parts):
    samples = [(f"Grey {code:02d}", code / 100., .85, 0.) for code in (3, 9, 18, 36, 72)]
    samples += [(f"Roughness {r:.3f}", .18, r, .56) for r in (.075, .19, .39, .68)]
    targets = []
    for name, pigment, roughness, gloss in samples:
        vertices = v[parts[name].ravel()]
        require(np.allclose(vertices[:, 8:11], pigment) and np.all(vertices[:, 14] == -1.)
                and np.allclose(vertices[:, 3], roughness) and np.allclose(vertices[:, 7], gloss),
                f"unexpected calibration material on {name}")
        xyz = vertices[:, :3]
        point = .5 * (xyz.max(axis=0) + xyz.min(axis=0))
        point[1] = xyz[:, 1].min()
        targets.append(point)
    for key in ("light", "fill"):
        center, u, w, _ = np.array(h[key])
        grid = np.linspace(-.99, .99, 7)
        for i in grid:
            for j in grid:
                eye = center + i * u + j * w
                _, t = cast(eye, np.asarray(targets) - eye)
                require(np.allclose(t, 1., atol=.0001), f"{key} misses a calibration centre")
    print("All nine reference centres see both panels at all 49 points")


def closed_edges(cast, parts):
    # Aim from outside the panel toward the top and bottom of the reveal.
    # Grazing rays can get around a closed shutter separated from its stop.
    start = sum(len(t) for t in list(parts.values())[:list(parts).index("Shutter")])
    for edge, sign in ((2.633, -1.), (1.157, 1.)):
        for y in (-.42, .42):
            for slope in (10.6, 11., 11.4):
                eye = np.array([-2.305, y, edge - sign * .085 * slope])
                dz = sign * np.linspace(slope - .05, slope + .05, 50)
                rays = np.column_stack((np.ones(50), np.zeros(50), dz))
                index, _ = cast(eye, rays)
                require(np.all((index >= start) & (index < start + len(parts["Shutter"]))),
                        "grazing ray bypassed closed shutter")
    print("Closed shutter blocks 600 grazing rays from outside the reveal")


def hearth(h, cast, parts):
    require(np.allclose(h["fires"], [[2.686, 1.267, .285, 1.]], atol=1.e-6), "fire moved")
    for label in ("Exposed ember cores", "Heat fissures", "Cleft wood and brush ends"):
        require(f"Hearth | {label}" in parts, f"missing {label}")
    fire = np.array(h["fires"][0][:3])
    indirect = np.array([.80, 2., 1.20])
    direct = np.array([3.3025, 1.30, .62])
    flame = fire + [0., 0., .235]
    for eye in (h["eye"], h["track"]["eye_end"]):
        _, t = cast(np.array(eye), np.stack([indirect, direct, flame]) - eye)
        require(np.allclose(t[:2], 1., atol=.0001) and t[2] > 1., "occluded test target")
    # Probe the entire bounds from fire_grid.glsl, including the top corners.
    side = np.linspace(-.25, .25, 5)
    grid = np.array(np.meshgrid(side, side, np.linspace(-.04, .76, 11))).reshape(3, -1).T
    _, fraction = cast(indirect, fire + grid - indirect)
    require(np.all(fraction < 1.), "plaster has a direct view of the flame")
    _, fraction = cast(direct, (flame - direct)[None])
    require(fraction[0] > 1., "hearth cheek lost sight of the flame")
    print("Plaster shielded at", indirect, "and directly lit stone at", direct)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", type=Path)
    parser.add_argument("--embree", type=Path, help="trusted absolute Embree directory")
    parser.add_argument("--full", action="store_true", help="probe 1600 x 900 at each endpoint")
    args = parser.parse_args()
    h, v, faces, parts = load(args.scene)
    delta = check_rig(h, v, parts)
    vertices = v[:, :3].copy()
    with intersector(vertices, faces, args.embree) as cast:
        camera(h, cast, parts, args.full)
        standards(h, cast, v, parts)
        if "fires" in h:
            hearth(h, cast, parts)
        opened = visibility(h, cast)
    vertices[np.unique(parts["Shutter"])] += delta
    with intersector(vertices, faces, args.embree) as cast:
        closed_edges(cast, parts)
        closed = visibility(h, cast)
    key = opened[:3].mean(axis=1)
    require(.4 < key[0] < .7 and (np.diff(key) > .05).all(), "missing moving slat shadows")
    require(not closed[:3].any(), "warm light leaked through closed shutter")
    require(opened[3].mean() > .9 and np.array_equal(opened[3], closed[3]), "fill changed")
    print("Rear wall visibility at three key positions", key.round(4),
          "closed 0, unchanged fill", round(opened[3].mean(), 4))


if __name__ == "__main__":
    main()
