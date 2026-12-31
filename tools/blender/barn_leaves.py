"""The four leaves of the south doors of the tithe barn as things of their own, so
that they can stand open and be shut.

    blender.exe -b --factory-startup -P tools/blender/barn_leaves.py -- VILLAGE fixtures/life

VILLAGE is the prepared village without the ending of its file. They are taken out
of it as they hang there, open, and get the chart of hewn oak and iron instead of
the large maps of the village. tools/way/wharram.py takes them out of sight there.

The origin of each is the axis of its hinges at the height of the threshold, and it
is written as it stands open. barn-leaf-1 hangs at the left of the west door for
somebody outside, barn-leaf-2 at its right, barn-leaf-3 and barn-leaf-4 in the same
way at the east door. It prints where each hinge is and by how many degrees the leaf
has to turn to be shut. Those numbers stand in the scenes of assets/story/scenes.
"""
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import hewn  # noqa: E402
import objects  # noqa: E402

#: The box round each leaf in the village: from and to, east and north.
BOXES = {
    1: ((-53.40, 124.85), (-51.45, 125.50)), 2: ((-53.40, 121.40), (-51.15, 122.25)),
    3: ((-43.65, 122.75), (-41.50, 123.35)), 4: ((-43.65, 125.70), (-41.80, 126.50)),
}
PARTS = "North Manor barn | Hung leaves", "North Manor barn | Straps and bearings", "North Manor barn | Frame pins"
#: The pins of the battens reach so far, and beyond that they hold the frame.
PINS = {1: ((-53.30, 124.85), (-51.70, 125.50)), 2: ((-53.00, 121.40), (-51.35, 122.25)), 3: ((-43.00, 122.75), (-41.50, 123.35)), 4: ((-43.32, 125.70), (-41.90, 126.50))}
#: What goes further into the wall than this is the spike that carries a hinge. It stays there, and nobody sees it.
SPIKE = 0.055
FLOOR = 4.10  # metres above the zero of the village
GAP = 0.012  # between two leaves that are shut


class Village:
    def __init__(self, path):
        self.bin = Path(path).with_suffix(".bin")
        head = json.loads(Path(path).with_suffix(".json").read_text(encoding="utf-8"))
        self.count, self.rows, start = head["vertices"], {}, 0
        for row in head["parts"]:
            self.rows[row["name"]] = start, row["triangles"]
            start += row["triangles"]
        maps = json.loads(Path(path).with_suffix(".surfaces.json").read_text(encoding="utf-8"))["maps"]
        words = np.memmap(Path(path).with_suffix(".maps"), "<u4", "r")
        self.maps = {}
        for name in ("timber", "endgrain", "iron"):
            at, (w, h) = maps[name]["address"], maps[name]["texels"]
            colour = np.array(words[at + 2 : at + 2 + w * h]).view("u1").reshape(-1, 4)[:, :3]
            self.maps[at] = name, np.array(maps[name]["metres"]), linear(colour).mean(axis=0)

    def part(self, name):
        start, count = self.rows[name]
        faces = np.array(np.memmap(self.bin, "<u4", "r", offset=self.count * 64 + 12 * start, shape=(count, 3)))
        low, high = int(faces.min()), int(faces.max()) + 1
        return np.array(np.memmap(self.bin, "<f4", "r", offset=low * 64, shape=(high - low, 16))), faces - np.uint32(low)


def linear(colour):
    c = np.asarray(colour) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def pieces(vertices, faces):
    """A number for each face: those that hang together have the same."""
    _, same = np.unique(np.round(vertices[:, :3], 4), axis=0, return_inverse=True)
    own = same.reshape(-1)[faces]
    label = np.arange(own.max() + 1)
    while True:
        least = label[own].min(axis=1)
        new = label.copy()
        for corner in range(3):
            np.minimum.at(new, own[:, corner], least)
        new = new[new]
        if (new == label).all():
            return label[own[:, 0]]
        label = new


def fold(value, wide):
    """Goes there and back inside of a field that is so wide."""
    t = np.asarray(value) / wide % 2
    return wide * np.minimum(t, 2 - t)


def leaf(village, own_box, pins, means):
    """Its corners as an object has them, in the place where it hangs."""
    found = []
    for name in PARTS:
        (x0, y0), (x1, y1) = pins if name == PARTS[2] else own_box
        vertices, faces = village.part(name)
        label = pieces(vertices, faces)
        for piece in np.unique(label):
            own = faces[label == piece]
            use, own = np.unique(own, return_inverse=True)
            v = vertices[use].astype(float)
            mid = 0.5 * (v[:, :2].min(axis=0) + v[:, :2].max(axis=0))
            if not (x0 < mid[0] < x1 and y0 < mid[1] < y1) or name == PARTS[2] and np.ptp(v[:, 0]) > 0.3:
                continue
            own = own.reshape(-1, 3)
            for address in np.unique(v[:, 14]):
                kind, metres, mean = village.maps[int(address)]
                on = v[:, 14] == address
                at = v[on, 12:14] * metres
                at = at - at.min(axis=0)
                wide = np.ptp(at, axis=0)
                if kind == "timber":
                    v[on, 12:14] = hewn.along(at[:, 1], (at[:, 0] - 0.5 * wide[0]) * min(1.0, 0.17 / max(wide[0], 1e-6)), 0.13 * piece)
                elif kind == "endgrain":
                    v[on, 12:14] = hewn.across(*((at - 0.5 * wide) * np.minimum(1.0, 0.13 / np.maximum(wide, 1e-6))).T)
                else:
                    v[on, 12:14] = hewn.iron_at(0.004 + fold(at[:, 1], 0.37), 0.004 + fold(at[:, 0], 0.086))
                v[on, 8:11] = np.clip(v[on, 8:11] * mean / means[kind], 0.01, 1.98)
            v[:, 14], v[:, 15], v[:, 7] = -1, 0, 0.04
            v[:, 4:7] /= np.maximum(np.linalg.norm(v[:, 4:7], axis=1, keepdims=True), 1e-9)
            found.append((v, own.astype("<u4"), name))
    return found


def main():
    village, folder = Village(sys.argv[-2]), Path(sys.argv[-1])
    chart = hewn.atlas(712)
    look = linear(chart[0][:, :, :3])
    means = {"timber": look[24:792].mean(axis=(0, 1)), "endgrain": look[850:960, 40:180].mean(axis=(0, 1)), "iron": look[812:965, 244:860].mean(axis=(0, 1))}
    leaves = {k: leaf(village, box, PINS[k], means) for k, box in BOXES.items()}
    pairs = {}
    for k, found in leaves.items():
        # The pins of the hinges say where it turns: they are the iron nearest to the wall.
        wood = np.concatenate([v[:, :3] for v, _, name in found if name == PARTS[0]])
        out = -1.0 if k < 3 else 1.0
        inner = wood[wood[:, 0] * -out > np.quantile(wood[:, 0] * -out, 0.985)]
        pairs[k] = inner[:, :2].mean(axis=0), wood
    for k, found in leaves.items():
        other = {1: 2, 2: 1, 3: 4, 4: 3}[k]
        hinge, wood = pairs[k]
        across = pairs[other][0] - hinge
        far = wood[np.linalg.norm(wood[:, :2] - hinge, axis=1).argmax(), :2] - hinge
        turn = np.degrees(np.arctan2(across[1], across[0]) - np.arctan2(far[1], far[0]))
        turn = (turn + 180) % 360 - 180
        long = np.linalg.norm(wood[:, :2] - hinge, axis=1).max()
        shells = []
        for v, faces, _ in found:
            v = v.copy()
            v[:, :3] -= [*hinge, FLOOR]
            if (v[:, 0] * (1.0 if k < 3 else -1.0)).max() > SPIKE:
                continue
            shells.append(hewn.packed(v, faces))
        objects.write(folder / f"barn-leaf-{k}.bin", [("wood", chart, shells)])
        print(f"barn-leaf-{k}: hinge {hinge[0]:.3f} {hinge[1]:.3f}, {long:.3f} m long, the other hinge {np.linalg.norm(across):.3f} m away, shut at {turn:.1f} degrees")


if __name__ == "__main__":
    main()
