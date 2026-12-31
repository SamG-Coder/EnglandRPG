"""The pail of pail.py as somebody carries it: full, with its handle upright.

    blender.exe -b --factory-startup -P tools/blender/pail_carried.py -- fixtures/life

Origin and size are those of the pail, which stands on the middle of its bottom.
All three parts keep their places to each other. The middle of the handle, where
the hand closes, is GRASP above the ground and runs along X. The water stands
50 mm below the rim.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))
import farm_wood as wood  # noqa: E402
import objects  # noqa: E402
import pail  # noqa: E402

GRASP = pail.HINGE + pail.GRIP  # 0.425 m


def main():
    pail.WATER = pail.HIGH - 0.050
    handle = pail.handle()
    for v, _ in handle:
        v[:, 2] += pail.HINGE
    parts = [("wood", wood.atlas(), pail.pail()), ("metal", None, handle), ("other", pail.dark_water(), pail.water())]
    objects.write(Path(sys.argv[-1]) / "pail-carried.bin", [(layer, chart, wood.packed(shells)) for layer, chart, shells in parts])
    print("the hand is", GRASP, "above the ground")


if __name__ == "__main__":
    main()
