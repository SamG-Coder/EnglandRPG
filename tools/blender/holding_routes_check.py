"""BlenderCLI contact and material checks for the churchyard. No render."""
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench
from holding_ground import Ground
from holding_routes import apply
from holding_yard_check import check, geometry, seated


def main():
    bench.reset()
    ground = apply(Ground())
    boxes = np.asarray(ground.boundary())
    parts = [geometry(obj) for obj in bpy.context.scene.objects]
    check(len(parts) == 3, "expected gates, revetment and woven boundary")
    sections = seated(ground, parts)
    count = sum(len(faces) for _, faces in parts)
    check(count < 105_000 and len(ground.triangles)-len(ground.base.triangles) <= 300_000,
          "recheck route detail budget")
    check(np.isfinite(boxes).all() and (boxes[:, :2] < boxes[:, 2:]).all(),
          "invalid boundary collider")
    for walk in (ground.road, ground.south, ground.north, ground.bank):
        x, y, _ = walk.at(np.arange(0., walk.length, .05))
        dx = np.maximum(np.maximum(boxes[:, 0]-x[:, None], x[:, None]-boxes[:, 2]), 0.)
        dy = np.maximum(np.maximum(boxes[:, 1]-y[:, None], y[:, None]-boxes[:, 3]), 0.)
        check((dx*dx+dy*dy).min() > .86**2, "restricted gate or approach")
    print(f"BOUNDARY PASS  {count:,} triangles, {len(boxes)} rectangles, "
          f"{sections} supported sections")


if __name__ == "__main__":
    main()
