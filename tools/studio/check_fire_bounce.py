"""Measure the isolated hearth in four existing, equal-seed raw references.

    blender.exe tools/studio/check_fire_bounce.py out/holding/look
    python -B tools/studio/check_fire_bounce.py out/holding/look --embree D:/BlenderCLR/install/blender.shared

Read labFlameDepth{1,2,4,10}/report.json and 00000.bin plus the sibling
labFlameDepth{n}-route.json files. No renderer, network or output files.
Depth is the maximum number of surface interactions. A difference of
successive means estimates the contribution added by the longer paths.
The reported luminance is scene-linear, before exposure and tone mapping.
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_room import check_rig, intersector, load, require


DEPTHS = (1, 2, 4, 10)
SIZE = (800, 450)
Y = np.array([.2126, .7152, .0722])
STEP = dict(time=dict(light=0, rigid=0, wind=1.5), fire_power=1, prop=0, lamps=[0, 0],
            cut=True, eye=None, aim=None, fov=None)
# World centre, constant coordinate, half extents on the other two axes, mesh.
PROBES = {
    "plaster": ((.80, 2., 1.20), 1, (.125, .075), "Lime | Rear receiver"),
    "stone": ((3.3025, 1.30, .62), 0, (.068, .038), "Hood | Return.007"),
}


def unit(v):
    return v / np.linalg.norm(v)


def camera_axes(scene):
    eye = np.asarray(scene["eye"])
    forward = unit(scene["aim"] - eye)
    right = unit(np.cross(forward, [0., 0., 1.]))
    up = np.cross(right, forward)
    tangent = np.tan(.5 * np.radians(scene["fov"]))
    return np.array([eye, forward, tangent * right, tangent * SIZE[1] / SIZE[0] * up])


def capture(args, depth, scene):
    base = args.directory / f"{args.prefix}{depth}"
    report = json.loads((base / "report.json").read_text(encoding="utf8"))
    route = json.loads(base.with_name(base.name + "-route.json").read_text(encoding="utf8"))
    require(route == [STEP], f"{base} expected one stationary fire-only pose")
    contract = dict(version=1, width=SIZE[0], height=SIZE[1], render_size=list(SIZE),
                    mode="Reference", reconstruction="Offline reference", primary_nee=2,
                    bounce_nee=1, temporal=False, filter=False, coverage=0, warmup=0,
                    samples=args.samples, seed=args.seed, depth=depth, display=0, power=1.)
    for key, expected in contract.items():
        require(report[key] == expected, f"{base} expected {key}={expected}")
    require(Path(report["scene"]).resolve() == args.scene.resolve()
            and all(report["as"][k] == scene[k] for k in ("vertices", "triangles")),
            f"{base} different room geometry")
    frame, = report["frames"]
    step = dict(STEP, time=dict(STEP["time"], camera=0), gain=None)
    require(frame["step"] == step, f"{base} unexpected pose or light controls")
    for key in ("light", "fill"):
        panel = np.asarray(frame[key])
        require(np.allclose(panel[:3, :3], scene[key][:3], atol=1.e-6, rtol=0.)
                and np.all(panel[3] == 0.), f"{base} panel {key} not isolated")
    axes = np.array(frame["axes"])[:, :3]
    require(np.allclose(axes, camera_axes(scene), atol=2.e-6, rtol=0.),
            f"{base} camera vectors differ from the authored camera")
    rays = frame["rays"]
    expected = SIZE[0] * SIZE[1] * args.samples
    require(rays == report["ray_totals_for_captured_frames"] and rays[1] > 0
            and expected <= rays[0] <= depth * expected, f"{base} unexpected traced ray count")
    raw = base / "00000.bin"
    require(raw.stat().st_size == SIZE[0] * SIZE[1] * 16, f"{raw} expected RGBA32F")
    film = np.fromfile(raw, "<f4").reshape(SIZE[1], SIZE[0], 4).astype(float)
    require(np.isfinite(film).all() and (film >= 0.).all(), f"{raw} invalid radiance")
    luminance = film[..., :3] @ Y
    # For n nonnegative samples, mean² <= mean(square) <= n * mean².
    # Allow for float32 accumulation. A conventional opacity channel fails.
    square = luminance ** 2
    require(np.all(film[..., 3] >= square * .9995)
            and np.all(film[..., 3] <= args.samples * square * 1.0005),
            f"{raw} invalid second moments")
    return axes, luminance, film[..., 3]


def project(axes, point, fixed, half, mesh, parts, cast):
    eye, forward, right, up = axes
    delta = point - eye
    ndc = np.array([delta @ right / (right @ right), -delta @ up / (up @ up)])
    center = .5 * np.asarray(SIZE) * (1. + ndc / (delta @ forward))
    x, y = np.meshgrid(*[(np.arange(n) + .5) * 2. / n - 1. for n in SIZE])
    rays = forward + x[..., None] * right - y[..., None] * up
    with np.errstate(divide="ignore", invalid="ignore"):
        t = delta[fixed] / rays[..., fixed]
        world = eye + rays * t[..., None]
    coords = [i for i in range(3) if i != fixed]
    mask = (t > 0.) & (abs((world - point)[..., coords]) <= half).all(axis=-1)
    require(mask.sum() > 100, f"too few projected pixels on {mesh}")
    # The pixel centre and all four corners must hit the intended receiver
    # at the projected range. Test the actual triangles before using the film.
    ends = np.cumsum([len(p) for p in parts.values()])
    index = list(parts).index(mesh)
    for a, b in ((0, 0), (-1, -1), (-1, 1), (1, -1), (1, 1)):
        ray = rays[mask] + a * right / SIZE[0] + b * up / SIZE[1]
        face, dist = cast(eye, ray)
        require((face >= 0).all() and (np.searchsorted(ends, face, side="right") == index).all()
                and np.max(abs(dist * ray[:, fixed] - delta[fixed])) < 1.e-5,
                f"probe includes a silhouette or bevel on {mesh}")
    return center, mask, world[mask]


def check_sight(cast, scene, patches):
    fire, = np.asarray(scene["fires"])
    require(np.allclose(fire, [2.686, 1.267, .285, 1.]), "unexpected hearth")
    # Sample the bounds of fire_grid.glsl, including its top corners.
    side = np.linspace(-.25, .25, 5)
    grid = np.array(np.meshgrid(side, side, np.linspace(-.04, .76, 11))).reshape(3, -1).T
    for origin in fire[:3] + grid:
        _, t = cast(origin, patches["plaster"][2] - origin)
        require((t < .9999).all(), "plaster sees the fire volume directly")
    origin = fire[:3] + [0., 0., .235]
    _, t = cast(origin, patches["stone"][2] - origin)
    require(np.allclose(t, 1., atol=1.e-5), "stone lost its view of the flame")


def measure(patch, films, samples):
    center, mask, _ = patch
    rows = []
    previous = 0.
    for depth, (_, image, moment) in zip(DEPTHS, films):
        signal = image[mask]
        mean = float(signal.mean())
        # Nominal sampling error of this mean, assuming independent samples
        # and pixels. The nested depth runs share seeds and are correlated.
        variance = np.maximum(0., moment[mask] - signal ** 2)
        error = np.sqrt(variance.sum() / (samples - 1)) / signal.size
        rows.append(dict(depth=depth, mean=mean, added=mean - previous,
                         median=float(np.median(signal)), p99=float(np.quantile(signal, .99)),
                         peak=float(signal.max()), peak_fraction=float(signal.max() / signal.sum()) if mean else 0.,
                         nominal_error=float(error),
                         positive=int(np.count_nonzero(signal))))
        previous = mean
    require(all(row["added"] > 0. for row in rows[1:]), "no additional indirect energy")
    return dict(center=center.tolist(), pixels=int(mask.sum()), depths=rows,
                indirect_fraction=1. - rows[0]["mean"] / previous)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("--scene", type=Path, default=Path("out/room_lab/v5/room.json"))
    p.add_argument("--prefix", default="labFlameDepth")
    p.add_argument("--samples", type=int, default=2048)
    p.add_argument("--seed", type=int, default=20501)
    p.add_argument("--embree", type=Path, help="trusted absolute Embree directory for CPython")
    args = p.parse_args()
    require(args.samples > 1, "moments need at least two samples")
    scene, vertices, faces, parts = load(args.scene)
    check_rig(scene, vertices, parts)
    films = [capture(args, depth, scene) for depth in DEPTHS]
    axes = films[0][0]
    require(all(np.array_equal(f[0], axes) for f in films), "unmatched cameras")
    with intersector(vertices[:, :3], faces, args.embree) as cast:
        patches = {name: project(axes, *spec, parts, cast) for name, spec in PROBES.items()}
        check_sight(cast, scene, patches)
    result = {name: measure(patch, films, args.samples) for name, patch in patches.items()}
    require(result["plaster"]["depths"][0]["positive"] == 0, "direct energy on shielded wall")
    require(result["stone"]["depths"][0]["positive"] == result["stone"]["pixels"],
            "missing direct energy on visible stone")
    for patch in result.values():
        require(patch["depths"][1]["positive"] == patch["pixels"], "incomplete bounce coverage")
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
