"""Make a horse, step by step: `make.py body WORK`, then the others.

    body   the skin as a mesh, and what carries each place of it
    bend   grey pictures of poses that ask much of the skin
"""
import sys
import time
from pathlib import Path

import numpy as np
import torch

import look
import mesh
import pony
import rig

TRIANGLES = 380_000
START = time.time()


def say(*what):
    print(f"{time.time() - START:6.1f} s ", *what, flush=True)


def smooth_normals(field, p):
    """Which way the skin faces, from the field and not from the triangles."""
    s = look.Sampler(field)
    n = s.normal(torch.tensor(p, dtype=torch.float32), 0.0012).numpy().astype(float)
    n[:, 0] = np.where(np.abs(p[:, 0]) < 1e-6, 0, n[:, 0])
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)


def body(work):
    f = pony.body(0.005, 0.00125)
    say("field", list(f.value.shape))
    p, t = mesh.reduce(*mesh.surface(f), TRIANGLES)
    say("mesh", len(p), "places", len(t), "triangles")
    n = smooth_normals(f, p)
    flat = mesh.normals(p, t)
    # Deep in a fold the field can look the wrong way.
    n = np.where((n * flat).sum(1, keepdims=True) > 0.2, n, flat)
    k = rig.Skeleton()
    w, own = rig.weigh(p, t, k)
    say("weights")
    np.savez(work / "body.npz", p=p, t=t.astype(np.int32), n=n, own=own, w=w.astype(np.float32))
    for name, (j, at) in k.points.items():
        d = look.Sampler(f)(torch.tensor(at[None], dtype=torch.float32))
        print(f"  {name:18} {k.names[j]:20} {float(d) * 1000:7.1f} mm from the skin")
    print("  withers", round(float(p[np.abs(p[:, 1] + 0.40) < 0.03][:, 2].max()), 4), " length",
          round(float(np.ptp(p[(p[:, 2] < 1.2) & (p[:, 2] > 0.75) & (p[:, 1] > -0.85)][:, 1])), 3))  # fmt: skip


def left_right(**turns):
    return {name.replace("_", "-"): t for name, t in turns.items()}


POSES = {
    "stand": ({}, {}),
    "graze": ({"neck-1": (47, 0, 0), "neck-2": (22, 0, 0), "neck-3": (12, 0, 0), "head": (-46, 0, 0)}, {}),
    "flank": ({"neck-1": (8, 0, 36), "neck-2": (0, 0, 42), "neck-3": (0, 0, 42), "head": (0, 0, 34)}, {}),
    "canter-1": ({
        "blade-left": (-14, 0, 0), "shoulder-left": (-24, 0, 0), "elbow-left": (-8, 0, 0), "fore-fetlock-left": (-12, 0, 0),
        "blade-right": (13, 0, 0), "shoulder-right": (22, 0, 0), "elbow-right": (12, 0, 0), "fore-fetlock-right": (-35, 0, 0),
        "hip-left": (30, 0, 0), "stifle-left": (-16, 0, 0), "hock-left": (22, 0, 0), "hind-fetlock-left": (-20, 0, 0),
        "hip-right": (-30, 0, 0), "stifle-right": (24, 0, 0), "hock-right": (-26, 0, 0),
    }, {}),
    "canter-2": ({
        "blade-left": (-9, 0, 0), "shoulder-left": (-22, 0, 0), "elbow-left": (-50, 0, 0), "knee-left": (105, 0, 0),
        "fore-fetlock-left": (55, 0, 0), "fore-coffin-left": (20, 0, 0),
        "hip-left": (-24, 0, 0), "stifle-left": (48, 0, 0), "hock-left": (-62, 0, 0), "hind-fetlock-left": (45, 0, 0),
        "hind-coffin-left": (15, 0, 0),
    }, {}),
    "blink": ({"lid-left-upper": (0, 0, 0), "jaw": (12, 0, 0), "ear-left": (0, 0, -60), "ear-right": (25, 0, 0)}, {}),
}  # fmt: skip


def lid_turns(k, share):
    """Both lids of the left eye closed so far. They turn about the line of the slit."""
    from scipy.spatial.transform import Rotation

    top, low = pony.LIDS.upper + 3, pony.LIDS.lower - 12
    out = {}
    for name, angle in (("upper", top + 9), ("lower", -(low - 6))):
        a = pony.LIDS.a * np.radians(angle * share)
        # Turning about the slit from the rear corner to the front moves the brow side outwards and down.
        sign = np.sign(np.cross(pony.LIDS.a, pony.LIDS.u) @ -pony.LIDS.g) or 1
        out[f"lid-left-{name}"] = Rotation.from_rotvec(a * -sign).as_euler("xyz", degrees=True)
    return out


def bend(work, names):
    d = np.load(work / "body.npz")
    k = rig.Skeleton()
    hold = rig.three(d["w"].astype(float))
    folder = work.parent / "grey"
    folder.mkdir(exist_ok=True)
    for name in names or POSES:
        turns, moves = POSES[name]
        if name == "blink":
            turns = turns | lid_turns(k, 1.0)
        spin, shift = rig.pose(k, turns, moves)
        p, n = rig.follow(d["p"], d["n"], hold, spin, shift)
        j, at = k.points["muzzle"]
        muzzle = rig.turned(spin[j], at) + shift[j]
        say(name, "muzzle at", muzzle.round(3))
        views = {"stand": ("left",), "blink": ("head", "eye"), "graze": ("left", "front-quarter"), "flank": ("front-quarter", "above", "left"),
                 }.get(name, ("left", "right", "front-quarter", "back-quarter"))  # fmt: skip
        for view in views:
            eye, to, fov = look.VIEWS[view]
            if name in ("graze", "flank", "canter-1", "canter-2"):
                fov *= 1.12
            mesh.picture(p, d["t"], n, eye, to, fov, (900, 700), path=folder / f"bend-{name}-{view}.png")


if __name__ == "__main__":
    step, work = sys.argv[1], Path(sys.argv[2])
    work.mkdir(parents=True, exist_ok=True)
    {"body": body, "bend": lambda w: bend(w, sys.argv[3:])}[step](work)
