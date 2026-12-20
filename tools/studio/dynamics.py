"""Deterministic 60 Hz paths for the native two-light room.

Use the same simulated instant and camera in a live replay and in
independently converged frames. No renderer is launched by this script.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import subprocess

import numpy as np

HZ = 60
WIDTH, HEIGHT = 1600, 900
# Endpoints, peaks, first stationary frames and recovery frames.
MARKS = {
    "held": (0, 4, 16, 40, 59),
    "shake": (63, 74, 88, 101, 119),
    "jolt": (120, 123, 127, 135, 146),
    "stop": (150, 151, 154, 158, 179),
    "object": (181, 198, 210, 234, 249, 266),
    "combined": (273, 286, 300, 318, 344, 359),
    "shutter": (364, 380, 390, 412, 443),
    "fire": (450, 451, 454, 466, 480, 503, 539),
    "restore": (540, 541, 544, 548, 570, 599),
}
KEYS = sorted(k for segment in MARKS.values() for k in segment)
MOVING = MARKS["object"][1:-1]


def ease(t):
    return 0.5 - 0.5 * math.cos(math.pi * min(max(t, 0.), 1.))


def shake(k):
    """Lateral and vertical displacement in metres, yaw and pitch in degrees."""
    if 60 <= k < 120 or 270 <= k < 360:
        t = (k - (60 if k < 120 else 270)) / HZ
        a = 2 * math.pi * t
        return (.012*math.sin(a*3), .006*math.sin(a*5), .62*math.sin(a*7), .39*math.sin(a*11))
    if 120 <= k < 150:
        t = (k - 120) / HZ
        r = math.exp(-7*t)
        return (.09*r*math.cos(t*36), -.035*r*math.cos(t*52),
                -7.0*r*math.cos(t*46), 2.6*r*math.cos(t*61))
    return 0., 0., 0., 0.


def camera(scene, k):
    eye = np.asarray(scene["eye"], dtype=float)
    d = np.asarray(scene["aim"]) - eye
    d /= np.linalg.norm(d)
    right = np.cross(d, (0, 0, 1))
    right /= np.linalg.norm(right)
    up = np.cross(right, d)
    x, z, yaw, pitch = shake(k)
    origin = eye + x*right + z*up
    ray = d + right*math.tan(math.radians(yaw)) + up*math.tan(math.radians(pitch))
    return {"eye": origin.tolist(), "aim": (origin + ray).tolist(), "fov": scene["fov"]}


def frame(scene, k):
    # Only the intended variable moves in each single-factor interval.
    # Keep fire time fixed in the shake and object tests.
    prop = 0.
    if 180 <= k < 360:
        prop = ease(1 - abs(k % 90 - 45) / 45)
    lamp = ease((k - 270)/90) if k < 450 else 0.
    shutter = ease((k - 360)/62)
    if k >= 540:
        shutter = 0.
    hearth = 450 <= k < 540
    time = dict(light=lamp, rigid=shutter,
                wind=1.5 + (k-450)/HZ if hearth else 1.5)
    return dict(time=time, lamps=[0., 0.] if hearth else [1., 1.],
                fire_power=1., prop=prop, cut=k == 0, **camera(scene, k))


def routes(scene):
    if not scene.get("fill") or not scene.get("fires"):
        raise ValueError("expected a two-panel studio with a working hearth")
    if not any(p.get("motion", {}).get("channel") == "prop" for p in scene["parts"]):
        raise ValueError("missing moving prop")
    live = [frame(scene, k) for k in range(600)]
    # Repeated poses share one high-sample measurement.
    sparse = []
    slots = {}
    for k in KEYS:
        sample = dict(live[k], cut=True)
        if sample not in sparse:
            sparse.append(sample)
        slots[k] = sparse.index(sample)
    return live, sparse, slots


def command(exe, scene, root, label, nee, bounce, spp):
    order = label if label in ("reference", "previous") else "motion"
    common = [exe, scene, "--route", root/(order + ".json"), "--sequence", root/label,
              "--width", WIDTH, "--height", HEIGHT, "--depth", 10,
              "--nee", nee, "--bounce-nee", bounce, "--filmic", "--exposure", 2.3]
    if order != "motion":
        common += ["--record", "reference", "--seed", 48001, "--samples", spp, "--batch", 8]
    else:
        common += ["--temporal", "--dlss", "quality", "--record", "movie", "--seed", 1]
        if label != "movie":
            common += ["--keyframes", ",".join(map(str, KEYS))]
    return list(map(str, common))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("scene", type=Path)
    p.add_argument("root", type=Path)
    p.add_argument("--exe", default="out/EnglandRPG.exe")
    p.add_argument("--nee", type=int, default=2)
    p.add_argument("--bounce", type=int, default=1)
    p.add_argument("--spp", type=int, default=1024)
    args = p.parse_args()
    scene = json.loads(args.scene.read_bytes())
    live, sparse, slots = routes(scene)
    previous = [dict(live[k - 1], cut=True) for k in MOVING]
    args.root.mkdir(parents=True, exist_ok=True)
    for filename, data in (("motion", live), ("reference", sparse), ("frames", slots),
                           ("previous", previous)):
        with (args.root / (filename + ".json")).open("x", encoding="utf8") as f:
            json.dump(data, f, allow_nan=False, separators=(",", ":"))
    for label in ("live", "reference", "previous", "movie"):
        print(subprocess.list2cmdline(command(args.exe, args.scene, args.root, label,
                                               args.nee, args.bounce, args.spp)))


if __name__ == "__main__":
    main()
