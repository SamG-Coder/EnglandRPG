"""Check the deterministic glass paths against a finite-depth Fresnel sum.

    python -B tools/studio/dual_glass.py prepare ROOT --exe out/EnglandRPG.exe
    # Run both printed commands to record raw and coverage diagnostics.
    python -B tools/studio/dual_glass.py verify ROOT

The two lamps face opposite directions and have distinct spectra. Look
through the slab from each side, then miss both panels while still looking
along the direction a directional sun would have in an outdoor scene.

Append --edge to both commands with a fresh ROOT to test a pixel that
sees a panel directly on one half and through glass on the other.
"""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np

from check_dynamics import report, require

WIDTH, HEIGHT = 128, 80
IOR = 1.5
EDGE_X = .25
KEY = [[0, 3, 0], [.6, 0, 0], [0, 0, .6], [3, 1, .25]]
FILL = [[0, -1, 0], [-.6, 0, 0], [0, 0, .6], [.25, 1, 4]]


def scene(edge=False):
    vertices, faces = [], []

    def quad(center, u, v, lamp=0):
        normal = np.cross(u, v)
        normal /= np.linalg.norm(normal)
        offset = len(vertices)
        uv = [-1, 0] if lamp else [-2, IOR]
        for corner in (center-u-v, center+u-v, center+u+v, center-u+v):
            vertices.append([*corner, 0, *normal, 0, 0, 0, 0, lamp, 0, 0, *uv])
        faces.extend(((offset, offset+1, offset+2), (offset, offset+2, offset+3)))

    center = np.array([EDGE_X - 3. if edge else 0., 1., 0.])
    axes = np.diag([3., .1, 1.])
    for axis in range(3):
        for sign in (-1, 1):
            quad(center + sign*axes[axis], sign*axes[(axis+1) % 3], axes[(axis+2) % 3])
    for index, panel in enumerate((KEY, FILL), 1):
        quad(*np.array(panel[:3], float), lamp=index)
    header = dict(version=1, eye=[0, 0, 0], aim=[0, 1, 0], fov=10, light=KEY, fill=FILL,
                  vertices=len(vertices), triangles=len(faces),
                  parts=[dict(name="Slab", triangles=12), dict(name="Emitter", triangles=2),
                         dict(name="Fill", triangles=2)])
    return header, np.asarray(vertices, "<f4").tobytes() + np.asarray(faces, "<u4").tobytes()


def route(edge=False):
    def view(y, direction, lamps, x=0):
        return dict(time={}, eye=[x, y, 0], aim=[x, y+direction, 0], lamps=lamps)

    if edge:
        return [view(0, 1, [1, 0], EDGE_X), view(2, -1, [0, 1], EDGE_X)]
    steps = [view(y, direction, lamps) for y, direction in ((0, 1), (2, -1))
             for lamps in ([1, 0], [0, 1], [1, 1], [0, 0])]
    return steps + [view(0, 1, [1, 1], x=2), view(0, -1, [0, 1]), view(2, 1, [1, 0])]


def prepare(root, exe, edge):
    root.mkdir(parents=True, exist_ok=False)
    header, mesh = scene(edge)
    (root/"slab.bin").write_bytes(mesh)
    (root/"slab.json").write_text(json.dumps(header), encoding="utf8")
    (root/"route.json").write_text(json.dumps(route(edge)), encoding="utf8")
    for coverage in (0, 4):
        cmd = [exe, root/"slab.json", "--route", root/"route.json", "--sequence",
               root/f"analysis{coverage}", "--record", "analysis", "--temporal", "--samples", 1,
               "--width", WIDTH + int(edge), "--height", HEIGHT, "--depth", 4,
               "--seed", 1, "--coverage", coverage]
        print(subprocess.list2cmdline(list(map(str, cmd))))


def expected(step, depth):
    key, fill = [power*np.array(lamp[3]) for power, lamp in zip(step["lamps"], (KEY, FILL))]
    x, y, _ = step["eye"]
    forward = step["aim"][1] > y
    if x == 2:
        return np.zeros(3)
    if (y == 0) != forward:
        return key if forward else fill
    # The first interface is 0.9 metres along the optical axis. Recorded
    # ray lengths account for the exact subpixel offsets of the renderer.
    ci = np.clip(.9/depth, 0., 1.)
    ct = np.sqrt(1. - (1. - ci*ci)/(IOR*IOR))
    rs = (ci - IOR*ct)/(ci + IOR*ct)
    rp = (IOR*ci - ct)/(IOR*ci + ct)
    f = .5*(rs*rs + rp*rp)
    # Four vertices allow two transmissions, front reflection and one
    # internal reflection. The reciprocal eta factors cancel on exit.
    transmitted = (1. - f)**2
    reflected = f*(1. + transmitted)
    far, near = (key, fill) if forward else (fill, key)
    return transmitted[..., None]*far + reflected[..., None]*near


def edge_target(k, coverage, glass, through):
    # The optical axis lies exactly in the slab side plane. Rays on either
    # half keep the sign of their transverse velocity under refraction.
    # An odd width centres this plane on a pixel. Seed 1 puts the primary
    # offset at .25 then .75, on the glass side in both camera directions.
    mid = glass.shape[1] // 2
    cols = np.arange(glass.shape[1])
    inside = cols <= mid if k == 0 else cols >= mid
    require(np.all(glass == inside), f"step {k} unexpected glass silhouette")
    direct = np.array((KEY if k == 0 else FILL)[3])
    goal = np.where(inside[None, :, None], through, direct)
    if coverage:
        # Four of the eight AA rays hit the panel directly. The Fresnel
        # change within this pixel is below the absolute test tolerance.
        goal[:, mid] = .5*(goal[:, mid] + direct)
    return goal


def check_raw(raw, glass, goal, label):
    # This film contains a single stochastic choice per interface. Compare
    # its mean with the same finite sum before subpixel coverage is applied.
    if not np.any(goal):
        require(not np.any(raw), f"{label} raw light leak")
    elif np.any(glass):
        delta = raw[glass] - goal[glass]
        uncertainty = delta.std(axis=0) / np.sqrt(len(delta))
        require(np.all(np.abs(delta.mean(axis=0)) <= 6*uncertainty + 2.e-5),
                f"{label} raw transport disagrees with Fresnel sum")
    else:
        require(np.all(raw == goal), f"{label} directly visible lamp")


def verify(root, coverage, edge):
    folder = root/f"analysis{coverage}"
    h = report(folder)
    steps = route(edge)
    width = WIDTH + int(edge)
    require(Path(h["scene"]).resolve() == (root/"slab.json").resolve()
            and h["mode"] == "Analysis" and h["temporal"] and h["samples"] == 1
            and h["depth"] == 4 and h["coverage"] == coverage and h["display"] == 0
            and h["render_size"] == [width, HEIGHT] and h["seed"] == 1
            and len(h["frames"]) == len(steps),
            f"{folder} wrong experiment")
    maximum = 0.
    for k, (frame, step) in enumerate(zip(h["frames"], steps)):
        for name in ("eye", "aim", "lamps"):
            require(frame["step"][name] == step[name], f"{folder} step {k} wrong {name}")
        data = np.fromfile(folder/f"{k:05d}.bin", "<f4")
        require(data.size == width*HEIGHT*17, f"{folder} step {k} wrong capture size")
        raw, image, hit, guide = data[:width*HEIGHT*16].reshape(4, HEIGHT, width, 4)
        require(np.all(guide[:, :, 3] > 0.), f"{folder} step {k} missing primary")
        glass = (hit.view("<u4")[:, :, 2] & 0x10000) != 0
        goal = expected(step, guide[:, :, 3].astype(float))
        check_raw(raw[:, :, :3], glass, goal, f"{folder} step {k}")
        if edge:
            goal = edge_target(k, coverage, glass, goal)
        else:
            require(np.all(glass == (k < 9)), f"{folder} step {k} wrong surface")
        error = np.abs(image[:, :, :3] - goal).max()
        require(error < 2.e-5, f"{folder} step {k} linear RGB error {error:.8g}")
        maximum = max(maximum, error)
    print(f"{folder} passed {len(steps)} frames, peak linear RGB error {maximum:.4g}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "verify"))
    parser.add_argument("root", type=Path)
    parser.add_argument("--edge", action="store_true", help="test a half-covered panel")
    parser.add_argument("--exe", type=Path, default=Path("out/EnglandRPG.exe"))
    args = parser.parse_args()
    if args.action == "prepare":
        prepare(args.root, args.exe, args.edge)
    else:
        header, mesh = scene(args.edge)
        require(json.loads((args.root/"slab.json").read_bytes()) == header
                and (args.root/"slab.bin").read_bytes() == mesh
                and json.loads((args.root/"route.json").read_bytes()) == route(args.edge),
                "unexpected slab fixture")
        for coverage in (0, 4):
            verify(args.root, coverage, args.edge)


if __name__ == "__main__":
    main()
