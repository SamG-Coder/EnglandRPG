"""Fit a verified HumanGenProc exterior for a Village character review."""

import argparse
import json
import math
import shutil
import struct
import tempfile
from pathlib import Path

import cover
import numpy as np
import review
import skin as living
import fair
import woman
from exterior import SKIN, detail_map, exterior, read, village
from mesh import write_item
from rig.plant import Plant
from rig.stance import Stance
from rig.steps import schedule
from wardrobe import braies, coverage, dress, loose

from footing import contact


# Below the first age nothing is added to a skin. At the second it is all there.
AGES = (30, 65)


def fit(path, scene, folder, centre, yaw, bind=False, walk=False, wear=(), age=AGES[0]):
    with path.open("rb") as f:
        raw = f.read(16)
        if len(raw) != 16:
            raise ValueError("Missing HGE2 header")
        _, seed, _, delta = struct.unpack("<4sIIf", raw)
    skin = liner = None
    for layer, v, t in read(path):
        if layer == SKIN:
            fitted_skin = v[np.unique(t)]
            skin = fitted_skin[:, :3]
        if layer == 0:
            liner, faces = v, t
    if skin is None or liner is None:
        raise ValueError("Missing skin or fitted lining")
    if not math.isfinite(yaw) or not np.isfinite(centre).all():
        raise ValueError("Invalid position or yaw")
    who = woman.known(seed)
    if (who is not None) != (liner[0, 3] == cover.TAG):
        raise ValueError("The cover belongs to a woman")
    if who and not walk:
        raise ValueError("A woman is always fitted dressed and with --walk")
    if who and not dress.gown(wear):
        raise ValueError("Choose a kirtle")
    if wear and (not walk or not who and len(liner) != braies.TOP + 5):
        raise ValueError("A simulated wardrobe requires --walk and the short fitting")
    sole = village(skin)
    sole = sole[sole[:, 2] < sole[:, 2].min() + 0.025]
    origin, gaps = contact(scene, sole, centre, yaw)
    ground = Plant.solve(scene, origin, yaw, skin)
    spread = dress.spread(wear)
    inset = who.inset if who else (0.0, 0.0)
    pose = None if bind else Stance(delta * 1000.0, splay=Stance.splay + spread, support=ground, inset=inset)
    # Prepare the short garment directly on the opaque lining. The longer
    # Studio cover remains available as a separate, protected fitting mode.
    name = f"english-{seed}"
    years = float(np.clip(((who.age if who else age) - AGES[0]) / (AGES[1] - AGES[0]), 0, 1))
    if who:
        # Hers show later: hardly at 35 and clearly from 55 on.
        years **= 1.3
    paint = living.repaint(path, years, who.clear if who else 0.0)
    body = write_item(folder, "body", name, exterior(path, stance=pose, paint=paint))
    detail_map(paint.texels, folder / (name + ".maps"))
    body["surface"] = True
    items = [body]
    if who:
        items.append(cover.item(folder, liner, faces, pose))
    elif len(liner) == braies.TOP + 5:
        items.append(braies.make(folder, liner, dynamic=walk, loose=loose.FITS["braies"]))
    resident = dict(version=1, origin=origin, yaw=yaw, items=items)
    if walk:
        if pose is None:
            raise ValueError("A walk requires a fitted stance")
        planted = village(pose.apply(fitted_skin)[:, :3]).astype(float)
        footwear = dress.fit(folder, items, planted * 1000.0, delta * 1000.0, wear, inset)
        if wear:
            coverage.fit(folder, items)
        sole_z = -0.011
        if footwear is not None:
            planted, sole_z = footwear
            origin, gaps = contact(scene, planted, centre, yaw)
            resident["origin"] = origin
        resident["motion"] = schedule(scene, origin, yaw, planted, delta, sole_z=sole_z)
        if spread:
            resident["motion"]["spread"] = math.radians(spread)
        if who:
            resident["motion"]["inset"] = [0.001 * k for k in inset]
        review.walking(folder, resident, delta)
    review.write(folder, resident, delta)
    (folder / "resident.json").write_text(json.dumps(resident, indent=2) + "\n")
    if who:
        fair.paint(folder, who)
    shutil.copyfile(Path(__file__).with_name("MODEL-CREDIT.txt"), folder / "MODEL-CREDIT.txt")
    return resident, gaps


def prepare(source, scene, dest, centre, yaw, **choices):
    if dest.exists():
        raise FileExistsError(f"Choose a new directory. {dest} already exists")
    dest.parent.mkdir(parents=True, exist_ok=True)
    # Do not replace the working character on export or fit failure.
    with tempfile.TemporaryDirectory(prefix=".fitting-", dir=dest.parent) as tmp:
        folder = Path(tmp) / "prepared"
        folder.mkdir()
        result = fit(source, scene, folder, centre, yaw, **choices)
        folder.rename(dest)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path, help="covered Full HGE2 rest export")
    p.add_argument("output", type=Path, help="new fitting directory")
    p.add_argument("--scene", type=Path, default=Path("out/holding/village.json"))
    p.add_argument("--centre", nargs=2, metavar=("X", "Y"), type=float, default=(2.55, 10.9))
    p.add_argument("--yaw", type=float, default=1.16, help="world heading in radians")
    pose = p.add_mutually_exclusive_group()
    pose.add_argument(
        "--walk", action="store_true", help="plan alternating steps on the actual ground triangles"
    )
    pose.add_argument(
        "--bind", action="store_true", help="inspect the rest pose before hand and toe fitting"
    )
    p.add_argument(
        "--wear",
        nargs="+",
        choices=dress.CHOICES,
        default=(),
        help="additional fitted pieces, ordered from the body out",
    )
    p.add_argument(
        "--age", type=int, default=AGES[0], help="years that show in folds and marks of his skin"
    )
    args = p.parse_args()
    try:
        resident, gaps = prepare(
            args.source,
            args.scene,
            args.output,
            args.centre,
            args.yaw,
            bind=args.bind,
            walk=args.walk,
            wear=args.wear,
            age=args.age,
        )
    except (OSError, ValueError) as exc:
        p.error(str(exc))
    print(args.output / "resident.json")
    for item in resident["items"]:
        print(f"{item['slot']}  {item['vertices']:,} vertices  {item['triangles']:,} triangles")
    print("Heel and forefoot gaps before toe fitting in mm", (gaps * 1e3).round(2).tolist())


if __name__ == "__main__":
    main()
