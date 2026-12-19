"""Generate a single uncut 12 s walk for the native aperture and elder test.

The JSON is a list of ordinary replay steps. It contains no rendered data.
The same track is sampled at any frame count, without duplicating frame zero.
"""
import argparse
import json
from pathlib import Path

import numpy as np


SECONDS = 12
FOV = 62.
# Uniform periodic cubic B-spline controls every 0.75 seconds. Keep one
# horizontal lens angle throughout. Yaw starts at +Y and turns towards +X.
# Columns are X, Y in metres, yaw and pitch in degrees, shutter fraction.
KEYS = Path(__file__).resolve().parents[1] / "fixtures/aperture/walk.json"
CONTROLS = np.asarray(json.loads(KEYS.read_text(encoding="utf8")), dtype=float)
if CONTROLS.shape != (16, 5) or not np.isfinite(CONTROLS).all():
    raise ValueError("invalid native walk controls")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sample(phase):
    t = phase * len(CONTROLS)
    i = np.floor(t).astype(int)
    u = t - i
    weights = np.stack([(1-u)**3, 4-6*u**2+3*u**3,
                        1+3*u+3*u**2-3*u**3, u**3], axis=1) / 6
    keys = CONTROLS[(i[:, None] + np.arange(-1, 3)) % len(CONTROLS)]
    return (weights[:, :, None] * keys).sum(axis=1)


def room(path):
    """Read the same indexed vertices and groups as src/footing.rs."""
    meta = json.loads(path.read_text(encoding="utf8"))
    points, faces = meta["vertices"], meta["triangles"]
    payload = path.with_suffix(".bin")
    require(payload.stat().st_size == 64*points + 12*faces, "unexpected vertex layout")
    vertices = np.fromfile(payload, "<f4", count=points*16).reshape(-1, 16)[:, :3].astype(float)
    triangles = np.fromfile(payload, "<u4", offset=points*64).reshape(-1, 3)
    require(triangles.max() < points, "invalid index")
    cursor, blocks, floor, shutter = 0, [], None, False
    for part in meta["parts"]:
        end = cursor + part["triangles"]
        tri = triangles[cursor:end]
        cursor = end
        name = part["name"]
        if name.startswith("Floor | trodden earth"):
            grid = vertices[tri[0, 0]:tri[0, 0]+161*167].reshape(167, 161, 3)
            require(np.allclose(grid[:, :, 0], np.linspace(grid[0, 0, 0], grid[-1, -1, 0], 161),
                                atol=1e-6, rtol=0), "unexpected floor columns")
            require(np.allclose(grid[:, :, 1], np.linspace(grid[0, 0, 1], grid[-1, -1, 1], 167)[:, None],
                                atol=1e-6, rtol=0), "unexpected floor rows")
            expected = (np.arange(166)[:, None] * 161 + np.arange(160) + int(tri[0, 0]))
            require(np.array_equal(tri.reshape(166, 160, 6), expected[:, :, None] + [0, 1, 162, 0, 162, 161]),
                    "unexpected floor topology")
            floor = grid
        elif name.startswith("Shutter | three boards"):
            # Conservatively bound every angle, even between the 33 poses.
            m = part["motion"]
            require(m["axis"] == [0, 0, 1] and m["translation"] == [0, 0, 0], "unexpected hinge")
            center = np.array(m["pivot"][:2])
            offsets = vertices[np.unique(tri), :2] - center
            a = np.radians(np.linspace(0, m["degrees"], 33))
            c, s = np.cos(a), np.sin(a)
            swept = np.stack((offsets @ [c, -s], offsets @ [s, c]), axis=-1) + center
            pad = np.linalg.norm(offsets, axis=1).max() * (1-np.cos(a[1]/2)) + .0001
            blocks.append((swept.min((0, 1))-pad, swept.max((0, 1))+pad))
            shutter = True
        elif name != "Emitter" and not name.startswith("Margins |"):
            require("motion" not in part, "unknown moving part")
            # Retain triangles reaching the player's height. Propagate the
            # lowest connected vertex label to bound disconnected parts.
            low = tri[(vertices[tri, 2] <= 1.85).any(axis=1)]
            ids, local = np.unique(low, return_inverse=True)
            local = local.reshape(-1, 3)
            parent = np.arange(len(ids))
            for _ in range(64):
                label = parent[local].min(axis=1)
                if np.all(parent[local] == label[:, None]):
                    break
                np.minimum.at(parent, local, label[:, None])
                parent = parent[parent]
            else:
                raise ValueError(f"could not separate {name}")
            for key in np.unique(parent):
                xy = vertices[ids[parent == key], :2]
                blocks.append((xy.min(axis=0), xy.max(axis=0)))
    require(floor is not None and shutter and cursor == faces, "use the aperture or grain scene")
    return floor, np.asarray(blocks)


def clearance(xy, grid, blocks):
    """Bound the curve and every straight chord, including the loop join.

    The four spline weights are nonnegative and sum to one. The box of each
    run of four controls therefore contains the entire corresponding arc.
    Also enclose chords for low-rate players that interpolate replay steps.
    """
    offsets = np.arange(len(CONTROLS))[:, None] + np.arange(-1, 3)
    keys = CONTROLS[offsets % len(CONTROLS), :2]
    next_xy = np.roll(xy, -1, axis=0)
    lo = np.vstack((keys.min(1), np.minimum(xy, next_xy)))
    hi = np.vstack((keys.max(1), np.maximum(xy, next_xy)))
    distance = min((lo-grid[0, 0, :2]).min(), (grid[-1, -1, :2]-hi).min())
    for a, b in blocks:
        sep = np.maximum(np.maximum(a-hi, lo-b), 0.)
        distance = min(distance, np.linalg.norm(sep, axis=1).min())
    require(distance >= .2205, f"shoulder contact with {distance:.5f} m clearance")
    return distance


def support(xy, grid):
    start = grid[0, 0, :2]
    scale = np.array([160, 166]) / (grid[-1, -1, :2] - start)
    z = grid[:, :, 2]
    heights = np.zeros(len(xy))
    for dy in [-.08, 0., .08]:
        for dx in [-.08, 0., .08]:
            point = (xy + [dx, dy] - start) * scale
            x, y = np.floor(point).astype(int).T
            u, v = point.T - [x, y]
            heights += (z[y, x] * (1 - np.maximum(u, v))
                        + z[y, x+1] * np.maximum(0., u-v)
                        + z[y+1, x] * np.maximum(0., v-u)
                        + z[y+1, x+1] * np.minimum(u, v))
    return heights / 9.


def route(scene, frames, preroll=0):
    require(12 <= frames <= 65536, "use 12 to 65536 frames")
    require(0 <= preroll <= min(frames//3, 65536-frames), "use up to four seconds of preroll")
    grid, blocks = room(scene)
    seconds = SECONDS * np.arange(-preroll, frames) / frames
    phase = np.remainder(seconds / SECONDS, 1.)
    track = sample(phase)
    xy = track[:, :2]
    clearance_m = clearance(xy[preroll:], grid, blocks)
    eye = np.column_stack((xy, 1.6 + support(xy, grid)))
    yaw, pitch = np.radians(track[:, 2:4]).T
    forward = np.column_stack((np.sin(yaw)*np.cos(pitch), np.cos(yaw)*np.cos(pitch), np.sin(pitch)))
    lamp = .5 + .47 * np.sin(2*np.pi*phase + .5)
    shutter = track[:, 4]
    # Almost identical crown deflection at 5.69 and 17.69 s on V01. Wind
    # keeps running at one second per second. Leaves have independent phases.
    wind = 5.69 + seconds
    dt = SECONDS / frames
    positions = eye[preroll:]
    directions = forward[preroll:]
    segments = np.linalg.norm(np.roll(positions, -1, axis=0) - positions, axis=1)
    dots = (directions * np.roll(directions, -1, axis=0)).sum(1)
    angles = np.degrees(np.arccos(np.clip(dots, -1, 1)))
    require(segments.max() <= 1.25*dt, "faster than manual motion")
    require(angles.max() <= 25.*dt, "camera turns too fast")
    require(np.all((shutter >= 0.) & (shutter <= 1.)), "invalid shutter motion")
    require(np.all(np.isfinite(eye)), "invalid camera position")
    print(f"{frames} frames at {1/dt:g} fps. Travel {segments.sum():.3f} m. "
          f"Nearest obstruction at least {clearance_m:.3f} m. "
          f"Peak speed {segments.max()/dt:.3f} m/s, peak turn {angles.max()/dt:.2f} deg/s.")
    if preroll:
        print(f"Discard the first {preroll} frames of {frames+preroll} after rendering.")
    return [dict(time=dict(light=lamp[i], rigid=shutter[i], wind=wind[i]),
                 eye=eye[i].tolist(), aim=(eye[i]+forward[i]).tolist(), fov=FOV)
            for i in range(len(seconds))]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="new route JSON")
    parser.add_argument("--scene", type=Path, default=Path("out/grain/grain.json"))
    parser.add_argument("--preroll", type=int, default=0, help="earlier poses for video history, in frames")
    rate = parser.add_mutually_exclusive_group()
    rate.add_argument("--frames", type=int)
    rate.add_argument("--fps", type=int, default=50)
    args = parser.parse_args()
    steps = route(args.scene, args.frames if args.frames is not None else SECONDS*args.fps, args.preroll)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf8") as dst:
        json.dump(steps, dst, separators=(",", ":"), allow_nan=False)
        dst.write("\n")
