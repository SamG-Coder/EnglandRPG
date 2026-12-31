"""Weigh the closed mesh of a sword as oriented tetrahedra about the grip.

    python tools/combat/inertia.py castile forfeit        prints what each mesh weighs
    python tools/combat/inertia.py --write forfeit        and puts it into the list
    python tools/combat/inertia.py --write practice-blade does it for the blade of wood

fixtures/arms/swords.json is that list, and the fight reads nothing else about a
sword. The steel has 7800 and a wooden grip with what covers it 810 kilograms to
the cubic metre. The outline is what blades, bodies and the ground meet. Where
the grip is long enough for a second fist, the row says where that one closes.

A blade that is wholly of wood has a list of its own, wasters.json. Its row says
how heavy that wood is, and how far up from the middle of the fist the origin of
its model lies.

The first sword keeps two things. Its mass is that of Royal Armouries IX.13,
which has lost iron in the ground, so the mesh only says how it is spread. Its
outline was fitted by hand, and every old fight depends on it.
"""
import argparse
import json
import struct
import zlib
from pathlib import Path

import numpy as np

ARMS = Path(__file__).resolve().parents[2] / "fixtures" / "arms"
LIFE = ARMS.parent / "life"
DENSITY = {"metal": 7800.0, "leather": 810.0, "wood": 810.0}
THROAT = 0.051
# How far above the pommel the middle of the lowest fist lies.
ROOM = 0.0505


def surfaces(path, up=0.0):
    raw = path.read_bytes()
    if raw[:4] != b"OB01":
        raise ValueError(f"{path} is no model")
    raw = zlib.decompress(raw[4:])
    at = 4
    for _ in range(struct.unpack_from("<I", raw)[0]):
        layer = raw[at:at + 16].rstrip(b"\0").decode()
        w, h = struct.unpack_from("<II", raw, at + 16)
        at += 24 + 12 * w * h
        nv, nt = struct.unpack_from("<II", raw, at)
        vertices = np.frombuffer(raw, "<f4", 16 * nv, at + 8).reshape(nv, 16)
        at += 8 + 64 * nv
        yield layer, vertices[:, :3] + [0, 0, np.float32(up)], np.frombuffer(raw, "<u4", 3 * nt, at).reshape(nt, 3)
        at += 12 * nt


def weigh(path, wood=None, up=0.0):
    """Mass, its centre and the tensor about that. `wood` is how heavy a blade
    wholly of wood is, and `up` how far its model lies from the hand."""
    mass, moment, second = 0.0, np.zeros(3), np.zeros((3, 3))
    for layer, points, ids in surfaces(path, up):
        triangle = points[ids].astype(float)
        dm = np.linalg.det(triangle) * ((wood or DENSITY[layer]) / 6)
        middle = triangle.sum(axis=1)
        mass += dm.sum()
        moment += dm @ middle * 0.25
        second += np.einsum("i,ijk,ijl->kl", dm / 20, triangle, triangle)
        second += np.einsum("i,ik,il->kl", dm / 20, middle, middle)
    centre = moment / mass
    spread = second - mass * np.outer(centre, centre)
    return mass, centre, np.eye(3) * np.trace(spread) - spread


def outline(path, wood=None, up=0.0):
    """Widths, contact balls and far corners, all of them read off the mesh."""
    wanted = "wood" if wood else "metal"
    steel = next(points for layer, points, _ in surfaces(path, up) if layer == wanted).astype(float)
    x, y, z = steel.T
    # The cross of a wooden one is thicker.
    throat = 0.062 + up if wood else THROAT
    blade = (abs(x) < 0.04) & (z > throat)
    tip = z.max()
    rows = np.unique(np.round(z[blade], 5))
    half = np.array([abs(x[blade & (abs(z - row) < 2e-5)]).max() for row in rows])
    thick = np.array([abs(y[blade & (abs(z - row) < 2e-5)]).max() for row in rows])
    along = (rows - throat) / (tip - throat)
    whole = along > 0.02  # The cross still covers the first of it.
    places = np.linspace(0.02, 1, 197)
    width = np.interp(places, along[whole], half[whole])

    def best(fits):
        return min(fits, key=lambda fit: ((fit[0] - width) ** 2).sum())[1]

    def bent(knee):
        first = np.polyfit(places[places < knee], width[places < knee], 1)
        root, narrow = np.polyval(first, 0), np.polyval(first, knee)
        end = narrow * (1 - 0.99 * (places - knee) / (1 - knee))
        shape = np.where(places < knee, np.polyval(first, places), end)
        return shape, [[0, knee, root, root - narrow], [knee, 1 - knee, narrow, 0.99 * narrow]]

    def tapered(power):
        a = (1 - places**power)[:, None] * np.stack([np.ones_like(places), -places], axis=1)
        (wide, less), *_ = np.linalg.lstsq(a, width, rcond=None)
        return a @ [wide, less], (wide, less / wide, power)

    taper = best([bent(knee) for knee in np.arange(0.8, 0.99, 0.005)])
    wide, less, power = best([tapered(power) for power in range(3, 31)])
    root, end = np.interp([0.02, 0.95], along[whole], thick[whole])

    knob = z < -0.0505
    radius, deep = abs(x[knob]).max(), abs(y[knob]).max()
    middle = z[knob & (abs(x) > 0.98 * radius)].mean()
    left = middle + radius + ROOM
    span = abs(x).max()
    arm = abs(x) > 0.97 * span
    level, slim = (z[arm].max() + z[arm].min()) / 2, np.ptp(z[arm]) / 2
    inner = (abs(x) > 0.017) & (abs(x) < 0.03) & (z < throat + 0.004) & (z > 0.03)
    flat = throat + 0.6 * (tip - throat)

    def pair(place):
        return [[-place[0], *place[1:]], place]

    return {
        **({"left": left} if left < -0.09 else {}),
        "steel": [throat, tip],
        "taper": taper,
        "girth": [0.95 * wide, less, root, (root - end) / 0.95],
        "blunt": power,
        "knobs": [
            [0, 0, middle - radius + deep, deep],
            *pair([radius - 0.0096, 0, middle, 0.009]),
            [0, 0, -0.017, 0.012],
            *pair([span - slim, 0, level, slim]),
            *pair([0.019, 0, (z[inner].max() + z[inner].min()) / 2, np.ptp(z[inner]) / 2]),
            [0, 0, flat, np.interp(0.6, along[whole], thick[whole])],
            [0, 0, tip - 0.001, 0.0015],
        ],
        "ends": [
            [-0.5 * radius, deep, middle - 0.5 * radius],
            [0.5 * radius, -deep, middle - 0.5 * radius],
            *pair([span, 0, level]),
            [0, 0, 0.4],
            [0, 0, tip],
        ],
    }


def tidy(value, digits):
    if isinstance(value, list):
        return [tidy(v, digits) for v in value]
    return value if isinstance(value, int) else round(float(value), digits)


def text(rows):
    """One line for each figure, and one for each ball and corner."""
    out = []
    for row in rows:
        lines = []
        for key, value in row.items():
            if key in ("knobs", "ends"):
                value = "[\n" + ",\n".join(f"      {json.dumps(v)}" for v in value) + "\n    ]"
            else:
                value = json.dumps(value)
            lines.append(f'    "{key}": {value}')
        out.append("  {\n" + ",\n".join(lines) + "\n  }")
    return "[\n" + ",\n".join(out) + "\n]\n"


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    cli.add_argument("--write", action="store_true")
    cli.add_argument("ids", nargs="+")
    asked = cli.parse_args()
    listed = ARMS / "swords.json"
    wooden = json.loads((ARMS / "wasters.json").read_text(encoding="utf-8"))
    if any(row["id"] in asked.ids for row in wooden):
        listed = ARMS / "wasters.json"
    rows = json.loads(listed.read_text(encoding="utf-8"))
    for name in asked.ids:
        row = next((row for row in rows if row["id"] == name), None)
        if row is None:
            rows.append(row := {"id": name, "model": name})
        wood = {key: row[key] for key in ("wood", "up") if key in row}
        file = (LIFE if wood else ARMS) / f"{row['model']}.bin"
        mass, centre, tensor = weigh(file, **wood)
        first = row is rows[0] and not wood
        share = row["mass"] / mass if first else 1.0
        across = (tensor[0, 0] + tensor[1, 1]) / 2
        found = {"mass": mass * share, "centre": centre[2],
                 "transverse": across * share, "axial": tensor[2, 2] * share}  # fmt: skip
        found = {key: tidy(v, digits) for (key, v), digits in zip(found.items(), (4, 6, 7, 8), strict=True)}
        print(f"{name}: {found}, the mesh alone {mass:.4f} kg, {centre[2] - THROAT:.4f} m from the cross")
        print(tensor * share)
        if asked.write:
            row.update(found)
            if not first:
                row.update({k: tidy(v, 5) for k, v in outline(file, **wood).items()})
    if asked.write:
        listed.write_text(text(rows), encoding="utf-8", newline="\n")
