"""Measure surface movement, depth, visibility and pose trails in Village.

Input comes exclusively from --smoke-village with ENGLANDRPG_COMBAT_GUIDES
and ENGLANDRPG_COMBAT_POSES set. Motion is previous minus current jittered
trace position. Reproject the SAME world point into the previous camera
before taking the residual. Reproject samples into one reference view
before accumulating. No film, optical flow, or generated imagery needed.
"""
import argparse
import json
import struct
import zlib
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


def chunks(path):
    """Inflate a frame at a time even for long, high-resolution sequences."""
    z = zlib.decompressobj()
    buf = bytearray()
    with path.open("rb") as file:
        def read(n):
            while len(buf) < n:
                part = file.read(65536)
                if not part:
                    if not buf and z.eof:
                        return b""
                    raise ValueError("Truncated depth stream")
                buf.extend(z.decompress(part))
            data = bytes(buf[:n])
            del buf[:n]
            return data

        magic, w, h = struct.unpack("<4sII", read(12))
        if magic != b"EGD1" or not 0 < w * h <= 16777216:
            raise ValueError("Unknown or oversized depth stream")
        while head := read(8):
            index, count = struct.unpack("<II", head)
            camera = np.frombuffer(read(144), "<f4").reshape(9, 4)
            words = np.frombuffer(read(w * h * 2), "<u2").reshape(h, w)
            y, x = np.nonzero(words >> 13)
            if count != len(x):
                raise ValueError(f"Inconsistent actor count at {index}")
            layers = np.frombuffer(read(count), "u1")
            motion = np.frombuffer(read(count * 4), "<f2").reshape(-1, 2).astype(np.float32)
            yield Frame(index, camera, words, x, y, layers, motion)


def project(v, camera, size):
    eye, forward, right, up = camera
    delta = v - eye
    z = np.maximum(0.001, delta @ forward)
    x = (delta @ right) / ((right @ right) * z)
    y = (delta @ up) / ((up @ up) * z)
    return (np.stack([x, -y], axis=-1) + 1) * (size * 0.5) - 0.5


class Frame:
    def __init__(self, index, camera, words, x, y, layers, motion):
        self.index = index
        self.camera = camera[:4, :3].copy()
        self.size = np.array(words.shape[::-1], np.float32)
        self.depth = (words & 8191).astype(np.float32) * .002
        self.groups = (words >> 13).astype("u1")
        self.visible = self.groups[y, x]
        self.layers = layers
        self.px = np.stack([x, y], axis=-1).astype(np.float32)
        eye, forward, right, up = self.camera
        u, v = (2 * (self.px + camera[8, :2]) / self.size - 1).T
        ray = forward + u[:, None] * right - v[:, None] * up
        self.world = eye + ray * (self.depth[y, x] / np.linalg.norm(ray, axis=1))[:, None]
        previous = project(self.world, camera[4:8, :3], self.size) + .5 - camera[8, 2:]
        residual = previous - (self.px + motion)
        self.flow = np.linalg.norm(residual, axis=1)
        self.flow[(np.abs(motion) >= 16383).any(axis=1)] = 0
        if index == 0:
            self.flow.fill(0)
        if not np.isfinite(self.flow).all():
            raise ValueError(f"Nonfinite motion at {index}")

    def inspect(self, rows):
        """Classify contacts by first ray, not by overlap alone."""
        stats, surface = [], []
        w, h = self.size
        for row in rows:
            p = np.array(row["world"], dtype=np.float32).reshape(-1, 3)
            x, y = np.rint(project(p, self.camera, self.size)).astype(int).T
            valid = (x >= 0) & (x < w) & (y >= 0) & (y < h)
            p, x, y = p[valid], x[valid], y[valid]
            dz = np.linalg.norm(p - self.camera[0], axis=1) - self.depth[y, x]
            front = (self.groups[y, x] == 1 + row["actor"]) & (np.abs(dz) < .022)
            surface.append(p[front])
            # A skin pixel next to a contact is evidence of a potential
            # reveal. This is not a claim the full triangle is exposed.
            skin = self.px[(self.visible == 1 + row["actor"]) & (self.layers == 16)]
            mask = np.zeros_like(self.groups)
            if len(skin):
                mask[tuple(skin[:, ::-1].astype(int).T)] = 1
            nearby = cv2.dilate(mask, np.ones((5, 5), np.uint8))[y, x] > 0
            stats.append(dict(actor=row["actor"], inner=row["inner"], outer=row["outer"],
                              triangles=row["count"], points=len(row["world"]),
                              surface=int(front.sum()), near_skin=int((front & nearby).sum())))
        return stats, np.concatenate(surface) if surface else np.empty((0, 3), dtype=np.float32)


def rigid(joint, v):
    q = np.array(joint[:3])
    return v + 2 * np.cross(q, np.cross(q, v) + joint[3] * v) + joint[4:]


def arm(poses, fit, actor):
    """Account for garment-specific splay when tracing anatomical centres."""
    height, spread = fit["stature"], fit.get("spread", 0.)
    socket = np.array([-.204, .019, 1.409 + .956 * height])
    elbow = np.array([-.220, .016, 1.111 + .674 * height])
    wrist = np.array([-.246, -.041, .854 + .478 * height])
    pitch = cv2.Rodrigues(np.array([np.deg2rad(1.8), 0., 0.]))[0]
    splay = pitch @ cv2.Rodrigues(np.array([0., spread, 0.]))[0] @ pitch.T
    bind = [socket + splay @ (v - socket) for v in [socket, elbow, wrist]]
    result = []
    for row in poses:
        pose = row[actor]
        loc = [rigid(pose["joints"][i + 5], x) for i, x in enumerate(bind)]
        world = [rigid(pose["facing"] + pose["root"], v) for v in loc]
        hilt = np.array(pose["hilt"]).reshape(4, 4)
        result.append(world + [hilt[3, :3], hilt[3, :3] + .746 * hilt[2, :3]])
    return np.array(result)


def place(frame, v, actor, height):
    """Track a conservative covered torso band, excluding head and hands."""
    is_skin = (frame.visible == actor + 1) & (frame.layers == 16)
    p = frame.world[is_skin]
    world = v["facing"] + v["root"]
    h = height["stature"]
    torso = v["joints"][2]
    origin = rigid(world, np.array(torso[4:]))
    axis = rigid(world, rigid(torso, np.array([0., 0., 1.]))) - origin
    z = (p - origin) @ axis - .88 * h
    keep = (z > .87) & (z < 1.423)
    for joint, sign in [(8, -1), (16, 1)]:
        # Broad rejection sphere around the hand, enlarged for splay.
        wrist = np.array([.246 * sign, -.041, .854 + .478 * h])
        world_hand = rigid(world, rigid(v["joints"][joint], wrist))
        keep &= np.linalg.norm(p - world_hand, axis=-1) > .25 + .55 * height.get("spread", 0.)
    return p[keep]


def stamps(canvas, points, amount=1.):
    x, y = np.rint(points).astype(int).T
    valid = (x >= 0) & (x < canvas.shape[1]) & (y >= 0) & (y < canvas.shape[0])
    value = amount if np.ndim(amount) == 0 else amount[valid]
    np.add.at(canvas, (y[valid], x[valid]), value)


def palette(t, colours):
    key = np.array(colours)
    u = np.clip(t, 0., 1.) * (len(key) - 1)
    a = np.minimum(u.astype("i"), len(key) - 2)
    return np.uint8(key[a] + (key[a + 1] - key[a]) * (u - a)[..., None])


DEPTH = [(16, 25, 41), (28, 78, 112), (50, 155, 159), (153, 219, 188), (255, 231, 165)]
FIRE = [(15, 25, 39), (70, 42, 104), (178, 44, 94), (243, 104, 58), (255, 192, 63), (255, 248, 181)]
NEUTRAL = [(17, 27, 40), (61, 82, 104), (129, 154, 164)]
PATH = [(80, 220, 202), (138, 201, 255), (240, 160, 73), (255, 219, 138), (255, 250, 233)]


def blur(a, radius):
    return cv2.GaussianBlur(a, (0, 0), radius)


class Window:
    def __init__(self, key, start, end, arm_path, anchor, actor, side):
        self.key = key
        self.start, self.end = start, end
        self.anchor = anchor
        self.actor, self.side = actor, side
        self.camera = anchor.camera
        self.size = anchor.size
        self.tracks = project(arm_path[start:end+1, actor], self.camera, self.size)
        self.density, self.seams, self.exposure = np.zeros((3,) + anchor.depth.shape, np.float32)
        self.visible = 0

    def accumulate(self, frame, surface, reveals):
        if not self.start <= frame.index <= self.end:
            return
        # Integrate motion in reference-width pixels per frame at 60 Hz.
        # Static positions project to zero, even while the camera moves.
        focus = (frame.visible == self.actor + 1) | (frame.visible == self.actor + 3)
        ref = project(frame.world[focus], self.camera, self.size)
        stamps(self.density, ref, np.minimum(frame.flow[focus] * (853 / self.size[0]), 64))
        stamps(self.seams, project(surface, self.camera, self.size))
        p = reveals[self.actor]
        self.visible += len(p)
        stamps(self.exposure, project(p, self.camera, self.size))

    def panels(self):
        w, h = map(int, self.size)
        distance = self.anchor.depth
        mask = self.anchor.groups > 0
        near = max(.30, float(np.percentile(distance[mask], 1)) - .40)
        far = float(np.percentile(distance[mask], 99)) + .60
        norm = np.clip((far - distance) / (far - near), 0, 1)
        norm[distance == 0] = 0
        band = np.minimum(1, np.abs(distance * 10 - np.rint(distance * 10)) * 13)
        depth = palette(norm * (.89 + .11 * band), DEPTH)
        silhouette = palette(norm * mask, NEUTRAL)
        trail = (silhouette.astype(float) * .52).astype("u1")
        density = blur(self.density, max(.8, w / 700))
        amount = 1 - np.exp(-density * (0.84 / max(1, self.end - self.start + 1)))
        motion = np.maximum(trail, palette(amount, FIRE))
        for col in [1, 2, 4]:
            joint = self.tracks[:, col]
            for j in range(1, len(joint)):
                c = np.array(PATH[col])
                t = j / len(joint)
                rgb = tuple(map(int, (0.48 + .52 * t) * c))
                p0, p1 = (tuple(np.rint(pos).astype(int)) for pos in joint[j-1:j+1])
                cv2.line(motion, p0, p1, (12, 24, 38), max(2, round(w / 340)), cv2.LINE_AA)
                cv2.line(motion, tuple(np.rint(joint[j-1]).astype(int)),
                         tuple(np.rint(joint[j]).astype(int)), rgb, max(1, round(w / 820)), cv2.LINE_AA)
            for j in np.arange(0, len(joint), 5):
                cv2.circle(motion, tuple(np.rint(joint[j]).astype(int)), max(1, round(w / 570)),
                           PATH[col], -1, cv2.LINE_AA)
        seam = np.clip(blur(self.seams, max(1.35, w / 390)) * 2.5, 0, 1)
        leaks = np.clip(blur(self.exposure, max(1., w / 680)) * 2., 0, 1)
        issues = (silhouette * (1 - seam[..., None]) + np.array([38, 206, 216])*seam[..., None])
        issues = issues * (1 - leaks[..., None]) + np.array([255, 87, 88])*leaks[..., None]
        # Use the same crop for all three panels to keep the comparison registered.
        row, col = np.where(mask & (self.anchor.groups <= 6))
        cx, cy = (col.min() + col.max()) / 2, (row.min() + row.max()) / 2
        crop = min(w * .93, max(h * 1.18, np.ptp(col) * 1.28))
        left = int(np.clip(cx - crop / 2, 0, w - crop))
        side = min(h, int(crop * .764))
        top = int(np.clip(cy - side / 2, 0, h - side))
        def panel(v):
            data = np.uint8(v[top:top+side, left:left+int(crop)])
            return Image.fromarray(cv2.resize(data, (502, 386), interpolation=cv2.INTER_LINEAR))
        return [panel(v) for v in (depth, motion, issues)], near, far


def font(size, bold=False):
    for name in (["segoeuib.ttf", "DejaVuSans-Bold.ttf"] if bold else ["segoeui.ttf", "DejaVuSans.ttf"]):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def chart(path, windows, captured, label):
    step = 455
    image = Image.new("RGB", (1596, 215 + step * len(windows)), (9, 16, 27))
    draw = ImageDraw.Draw(image)
    muted = (158, 181, 195)

    def text(x, y, msg, size=17, colour=muted, bold=False):
        draw.text((x, y), msg, font=font(size, bold), fill=colour)

    text(33, 19, "England RPG    /    Sword movement and garment contact", 31, (235, 240, 238), True)
    text(34, 67, f"{label}     ·     {captured} frames     ·     60 Hz simulation     ·     Camera motion and sample jitter removed", 18)
    for i, (title, info) in enumerate([
        ("First-hit depth", "Warm is near   /   contours every 10 cm"),
        ("Motion over time", "Blue elbow    •    Amber wrist    •    White sword tip"),
        ("Garment visibility", "Cyan near-surface contact    •    Red skin in test band")
    ]):
        text(34 + 513*i, 110, title, 22, (229, 239, 242), True)
        text(34 + 513*i, 144, info, 16)
    for i, window in enumerate(windows):
        y = 181 + i * step
        panels, near, far = window.panels()
        for col, panel in enumerate(panels):
            image.paste(panel, (34 + col * 513, y))
        text(35, y + 394, f"Frame {window.key}     /     {far:.2f} m", 16)
        image.paste(Image.fromarray(palette(np.linspace(0., 1., 173)[None, :].repeat(10, axis=0), DEPTH)), (221, y + 403))
        text(402, y + 394, f"{near:.2f} m", 16)
        hand = ["Player", "Opponent"][window.actor]
        text(548, y + 394, f"{hand}     /     {window.start}–{window.end}     /     low", 16)
        image.paste(Image.fromarray(palette(np.linspace(0., 1., 138)[None, :].repeat(10, axis=0), FIRE)), (838, y + 403))
        text(983, y + 394, "high", 16)
        text(1061, y + 394, f"{window.visible:,} skin samples in test band, including collar", 16)
    text(35, image.height-38, "Traces mark every fifth pose, including hidden positions.  Heat follows the named actor and sword.  Contacts use a 22 mm depth tolerance.  Skin samples count each frame.", 15)
    image.save(path)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("fits", nargs=2, type=Path)
    cli.add_argument("--contacts", nargs="*", type=Path, default=[])
    cli.add_argument("--window", action="append", nargs=4, type=int, metavar=("START","KEY","END","ACTOR"))
    cli.add_argument("--label", default="Village")
    args = cli.parse_args()
    cv2.setNumThreads(1)
    root = args.folder
    poses = [json.loads(line) for line in (root/"poses.ndjson").read_text(encoding="utf8").splitlines()]
    fits = [json.loads(p.read_bytes())["motion"] for p in args.fits]
    paths = np.stack([arm(poses, fit, i) for i, fit in enumerate(fits)], axis=1)
    contacts = defaultdict(list)
    for src in args.contacts:
        for line in src.read_text(encoding="utf8").splitlines():
            row = json.loads(line)
            contacts[row["frame"]].append(row)
    ranges = args.window or [(16,47,66,0), (94,123,144,0), (308,340,359,1)]
    for begin, key, end, actor in ranges:
        if not 0 <= begin <= key <= end < len(poses) or actor not in (0,1):
            raise ValueError("Bad pose range")
    source = root/"guides.egd"
    anchors = {}
    for frame in chunks(source):
        if any(key == frame.index for _, key, _, _ in ranges):
            anchors[frame.index] = frame
        if frame.index >= max(row[1] for row in ranges):
            break
    windows = [Window(key, start, end, paths, anchors[key], actor, args.contacts)
               for start, key, end, actor in ranges]
    stats = []
    for f in chunks(source):
        i = f.index
        if i != len(stats):
            raise ValueError("Missing frame")
        checks, surface = f.inspect(contacts[i])
        reveals = [place(f, poses[i][a], a, fit) for a, fit in enumerate(fits)]
        motion = []
        for g in (1, 2, 3, 4):
            v = f.flow[f.visible == g]
            motion.append([float(a) for a in np.percentile(v, [50,95,99])] if len(v) else None)
        stats.append(dict(frame=i, covered_skin=list(map(len, reveals)), contact=checks,
                          motion_px=motion, tracks=paths[i].tolist()))
        for window in windows:
            window.accumulate(f, surface, reveals)
    if len(stats) != len(poses):
        raise ValueError("Pose and guide counts differ")
    (root/"analysis.json").write_text(json.dumps(stats, separators=(",", ":")), encoding="utf-8")
    chart(root/"zones.png", windows, len(stats), args.label)
    print(root/"zones.png")
    for name, a in zip(("player","opponent"), np.array([s["covered_skin"] for s in stats]).T):
        print(name, "visible samples", int(a.sum()), "peak frame", int(a.argmax()), "pixels", int(a.max()))


if __name__ == "__main__":
    main()
