"""Another woman with a full body, for somebody whose face is seen from near.

python tools/people/veiled.py FOLDER NAME LIGHT [DYE]

FOLDER holds a copy of a full woman in a kirtle, such as Ellen, and is changed in
place. NAME is a head of casts.py, and LIGHT the folder of a light woman with
wimple and veil. She gets the head by heads.py and her own linen by linen.py, with
three times as many faces along each side as a light woman has. Hair that lies
under the veil is left out, which is nearly all of it, and her kirtle gets another
dye of crowd.py. The light form is good enough for a street, but its lips and lids
have too few corners for a talk.
"""

import json
import shutil
import sys
from pathlib import Path

import crowd
import heads
import linen
import numpy as np
from wardrobe.headwear import MIDDLE

FINE = 3
#: Hair shows so many degrees behind the edge of the veil, above this height in
#: millimetres, and so far to the side.
BEHIND, LOW, SIDE = 14.0, 1575.0, 84.0


def save(path, *parts):
    path.unlink()
    with path.open("xb") as f:
        for part in parts:
            part.tofile(f)


def told(folder, man):
    path = folder / "resident.json"
    path.unlink()
    path.write_text(json.dumps(man))


def around(p):
    """Degrees from the crown down, and round from the face."""
    d = p - MIDDLE
    down = np.degrees(np.arccos(np.clip(d[:, 2] / np.linalg.norm(d, axis=1), -1.0, 1.0)))
    return down, np.degrees(np.arctan2(d[:, 0], -d[:, 1]))


def edge(folder, veil, h):
    """How far down the veil begins, for each degree round the head."""
    p = 1000.0 * linen.corners(folder, veil)[0][:, :3].astype(float) - [0.0, 0.0, h]
    down, turn = around(p[p[:, 2] > 1560.0])
    far = np.zeros(361)
    np.maximum.at(far, np.rint(turn).astype(int) + 180, down)
    while (far == 0.0).any():
        far = np.where(far > 0.0, far, np.maximum(np.roll(far, 1), np.roll(far, -1)))
    return far


def combed(folder, body, veil, h):
    """Leaves out the hair that nobody sees."""
    v, t = linen.corners(folder, body)
    last = body["sections"][-1]
    assert last["layer"] == "hair", "her hair comes last"
    hair = t[-last["triangles"] :]
    p = 1000.0 * v[hair, :3].astype(float).mean(1) - [0.0, 0.0, h]
    down, turn = around(p)
    kept = down > edge(folder, veil, h)[np.rint(turn).astype(int) + 180] - BEHIND
    kept &= (p[:, 2] > LOW) & (np.abs(turn) < SIDE)
    ids, t = np.unique(np.concatenate((t[: -len(hair)], hair[kept])), return_inverse=True)
    t = t.reshape(-1, 3)
    save(folder / (body["asset"] + ".bin"), v[ids].astype("<f4"), t.astype("<u4"))
    last["triangles"] = int(kept.sum())
    body["vertices"], body["triangles"] = len(ids), len(t)


def main(folder, name, light, dye="dark-grey"):
    folder, light = Path(folder), Path(light)
    heads.main(folder, name)
    man = json.loads((folder / "resident.json").read_text())
    for item in json.loads((light / "resident.json").read_text())["items"]:
        if item["slot"] in ("veil", "wimple") and not item.get("far"):
            shutil.copy(light / (item["asset"] + ".bin"), folder)
            man["items"].append(item)
    told(folder, man)
    linen.lay(folder, 3, fine=FINE)
    man = json.loads((folder / "resident.json").read_text())
    for item in man["items"]:
        if item.get("far"):
            (folder / (item["asset"] + ".bin")).unlink()
        if item["slot"] in ("veil", "wimple"):
            # It lies on her as it is, and hangs from no pattern. No part of it
            # goes with her arms.
            item.pop("fabric", None)
            for section in item["sections"]:
                section["binding"] = "sewn"
    man["items"] = [item for item in man["items"] if not item.get("far")]
    worn = {item["slot"]: item for item in man["items"]}
    combed(folder, worn["body"], worn["veil"], 1000.0 * man["motion"].get("stature", 0.0))
    v, t = linen.corners(folder, worn["cote"])
    v = crowd.dyed(v.copy(), "madder", dye)
    save(folder / (worn["cote"]["asset"] + ".bin"), v.astype("<f4"), t.astype("<u4").copy())
    told(folder, man)


if __name__ == "__main__":
    main(*sys.argv[1:])
