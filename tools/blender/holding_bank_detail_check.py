"""Check bank leaf maps and optional native charts on the CPU."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import holding_bank_detail as detail
from holding_bank_plants import GROUPS
import holding_craft_maps as craft


def check(condition, message):
    if not condition:
        raise ValueError(message)


def _maps(scene, inventory):
    total = 0
    for code, label in detail.FAMILY.items():
        check(craft.FAMILY[code] == label, f"Material registration collision at {code}")
        w, h, width, length, _, _ = detail.SPEC[label]
        tile = craft.tile(label)[0]
        check(tile.shape == (3, h, w, 4), "Unexpected physical map layout")
        total += tile.nbytes
        if scene:
            info = inventory["maps"][label]
            with scene.with_suffix(".maps").open("rb") as f:
                f.seek(info["address"]*4)
                check(struct.unpack("<II", f.read(8)) == (w, h), "Invalid map address")
                data = f.read(tile.nbytes)
            check(sha256(data).hexdigest() == info["sha256"], "Stale surface inventory")
            # Allow the last quantisation bit to vary across NumPy builds.
            actual = np.frombuffer(data, "u1").reshape(tile.shape)
            check(np.abs(actual.astype("i2")-tile).max() <= 1, "Unexpected map content")
            tile = actual
        check(np.all(tile[0, :, :, 3] == 255), "Unexpected cutout on a solid leaf")
        retained = 193 if code == detail.BANK_BLADE else 255
        check(np.all(tile[2, :, :, 3] == retained), f"Unexpected diffuse split on {label}")
        normal = tile[1, :, :, :3]/127.5-1.
        check(abs(np.linalg.norm(normal, axis=-1)-1.).max() < .007, "Bad tangent normals")
        check(normal[..., 2].min() > .8 and normal[..., :2].std() > .03, "Invalid relief")
        check(np.ptp(tile[2, :, :, 1]) > 45, "Uniform roughness")
        colour = ((tile[0, :, :, :3]/255.+.055)/1.055)**2.4
        gain = (colour/colour.mean((0, 1))) @ [.2126, .7152, .0722]
        u = abs((np.arange(w)+.5)/w-.5)*width
        rib = gain[:, u < .0003].mean()/gain[:, (u > .0025) & (u < .0055)].mean()
        check(1.12 < rib < 1.65, "Centre rib missing or overbright")
        # Contrast must survive box filtering to a few mm at a walking distance.
        dx, dy = round(.002*w/width), round(.002*h/length)
        nx, ny = w//dx, h//dy
        coarse = gain[:ny*dy, :nx*dx].reshape(ny, dy, nx, dx).mean((1, 3))
        check(.08 < coarse.std() < .18, "Weak or excessive broad contrast")
        print(f"{label}, mean rib ratio {rib:.3f}, 2 mm gain deviation {coarse.std():.3f}")
    check(total <= 6*1024**2, "Map budget exceeded")


def _targets():
    leaf, blade = detail.FAMILY[detail.BANK_LEAF], detail.FAMILY[detail.BANK_BLADE]
    expected = {
        "Pond | brooklime at wet toes": leaf,
        "Pond | water mint and spent heads": leaf,
        "Pond | sedge fans and bent tips": blade,
        "Pond | bank grasses and grazed tufts": blade,
    }
    for label, count, _ in GROUPS:
        if label != "Rush sprays":
            for i in range(count):
                key = f"Banks | {label} {i+1:02d}"
                expected[key] = leaf if label in ("Brooklime", "Curled dock") else blade
    return expected


def _packed(path, inventory, baseline):
    data = json.loads(path.read_bytes())
    n = data["vertices"]
    vertices = np.memmap(path.with_suffix(".bin"), "<f4", "r", 0, (n, 16))
    faces = np.memmap(path.with_suffix(".bin"), "<u4", "r", 64*n, (data["triangles"], 3))
    expected = _targets()
    for label in detail.FAMILY.values():
        users = {k for k, v in inventory["parts"].items() if label in v["materials"]}
        check(users == {k for k, v in expected.items() if v == label}, "Unexpected users of "+label)

    first = 0
    checked = 0
    for part in data["parts"]:
        name = part["name"]
        tri = faces[first:first+part["triangles"]]
        first += len(tri)
        if name not in expected:
            continue
        label = expected[name]
        address = inventory["maps"][label]["address"]
        f = tri[vertices[tri[:, 0], 14] == address]
        check(len(f) == inventory["parts"][name]["materials"][label], "Wrong mapped face count")
        for start in range(0, len(f), 65536):
            v = vertices[f[start:start+65536]].astype(float)
            check(np.all(v[:, :, 14] == address) and np.all(v[:, :, 15] == 0.),
                  "Inconsistent coating on "+name)
            check(v[:, :, 12].min() > 0. and v[:, :, 12].max() < 1., "Wrapped U on "+name)
            a, b, c = v[:, :, :3].transpose(1, 0, 2)
            geom = np.cross(b-a, c-a)
            normal = np.einsum("ik,ijk->ij", geom, v[:, :, 4:7])
            check(normal.min() > 0., "Inverted shading normal on "+name)
            p, q, r = v[:, :, 12:14].transpose(1, 0, 2)
            uv = abs((q[:, 0]-p[:, 0])*(r[:, 1]-p[:, 1])-(q[:, 1]-p[:, 1])*(r[:, 0]-p[:, 0]))
            metres = np.prod(inventory["maps"][label]["metres"])
            ratio = uv*metres/np.linalg.norm(geom, axis=1)
            check(ratio.min() > .155 and ratio.max() < 6.5, "Distorted chart on "+name)
        checked += len(f)
    print(f"{len(expected)} mesh groups, {checked:,} coated triangles")
    if baseline:
        old = json.loads(baseline.read_bytes())["site"]["patches"]
        check(old == data["site"]["patches"], "Changed patch placements")
        previous = json.loads(baseline.with_suffix(".surfaces.json").read_bytes())
        cost = [sum(inventory["parts"][k][key]-previous["parts"][k][key] for k in expected)
                for key in ("vertices", "triangles")]
        check(cost[0] <= 80000 and cost[1] <= 150000, "Leaf geometry budget exceeded")
        print(f"Placements matched, added {cost[0]:,} vertices and {cost[1]:,} triangles")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--scene", type=Path, help="Full village with the new bank maps")
    parser.add_argument("--baseline", type=Path, help="Earlier full export to compare with --scene")
    args = parser.parse_args()
    if args.baseline and not args.scene:
        parser.error("--baseline requires --scene")
    inventory = json.loads(args.scene.with_suffix(".surfaces.json").read_bytes()) if args.scene else {}
    _maps(args.scene, inventory)
    if args.scene:
        _packed(args.scene, inventory, args.baseline)
    print("BANK DETAIL PASS")


if __name__ == "__main__":
    main()
