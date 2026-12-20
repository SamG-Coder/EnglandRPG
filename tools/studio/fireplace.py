"""Stone hearth bay, using the village's authored hot and cold fuel groups.

The west return hides the fire from the plain plaster at (.80, 2., 1.20).
The opposing stone cheek at (3.3025, 1.30, .62) sees the flame directly.
Both remain in view from the wide camera. Coordinates are in metres.
"""
import numpy as np

from joinery import FRAME, LIME, OAK, bench, block, finish, pin
from holding_inside import hearth


STONE = ((.421, .358, .265), .84, .017, "chalk")
BED = ((.136, .119, .095), .91, .012, "slate")
SOOT = ((.057, .047, .038), .91, .008, "chalk")
ORIGIN = (2.52, 1.425, .19)


def surround():
    rng = np.random.default_rng(807)
    # Deep returns, with smaller dressed blocks projecting from the mortar
    # bed. Each inside face is continuous along the full depth of the bay.
    for x, width in ((1.722, .206), (3.445, .270)):
        block("Hood | Mortar core", (x, 1.391, .677), (width, 1.418, 1.034), BED, 0.)
        edges = [.19, .353, .558, .706, .921, 1.105]
        for index, (lo, hi) in enumerate(zip(edges, edges[1:])):
            front = rng.uniform(.612, .635)
            seam = 1.022 if index % 2 else 1.201
            block("Hood | Quoin", (x, .5 * (front + seam), .5 * (lo + hi)),
                  (width + .021, seam - front - .003, hi - lo - .004),
                  STONE, rng.uniform(.008, .015), scale=rng.uniform(.91, 1.13))
            block("Hood | Return", (x, .5 * (seam + 2.10), .5 * (lo + hi)),
                  (width + .015, 2.10 - seam - .003, hi - lo - .004),
                  STONE, .006, scale=.37 + .13 * np.cos(index * 1.7))
        for y, z, depth, height in ((.621, .992, .185, .078), (.591, 1.074, .228, .078)):
            block("Hood | Corbel", (x, y, z), (width + .045, depth, height),
                  STONE, .016, scale=1.04)
    block("Hood | Fireback", (2.719, 2.16, 1.46), (2.102, .12, 3.08), SOOT, 0.)
    block("Hood | Bressummer", (2.60, .748, 1.196), (2.005, .402, .181), FRAME, .012)
    block("Hood | Mantel", (2.60, .742, 1.334), (2.097, .526, .096), OAK, .015)
    block("Hood | Mantel bead", (2.60, .518, 1.279), (2.051, .038, .042), FRAME, .012)
    for x in (1.711, 1.821, 3.361, 3.493):
        pin("Hood | Pin", (x, .547, 1.195), .017)
    # Raked, lime-rendered chimney breast over the oak and deep throat.
    verts = [(x, y, z) for a, b, front, z in ((1.674, 3.556, .725, 1.382),
                                             (2.028, 3.202, 1.422, 2.568))
             for x, y in ((a, front), (b, front), (b, 2.10), (a, 2.10))]
    faces = [(3, 2, 1, 0), (4, 5, 6, 7)]
    faces.extend((i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4))
    breast = bench.mesh("Hood | Raked breast", verts, faces)
    edge = breast.modifiers.new("Soft arris", "BEVEL")
    edge.width, edge.segments, edge.harden_normals = .019, 5, True
    finish(breast, LIME, scale=.82)
    block("Hood | Upper stack", (2.615, 1.761, 2.784), (1.174, .678, .432), LIME, .008)


def masonry():
    surround()
    block("Floor | Wall fillet", (3.61, -.35, -.025), (.079, 4.7, .05), OAK, .002)
    block("Hearth | Raised bed", (2.609, 1.264, .095), (2.02, 1.678, .19), BED, .009)
    for i in range(5):
        block("Hearth | Front flag", (1.801 + .404 * i, .461, .091), (.400, .104, .175),
              STONE, .011, scale=.61 + .094 * np.sin(i * 3.9))
    # This exact native bed has charred splits, scattered powder, clinker,
    # an iron-blackened cooking pot, exposed ember cores and heat fissures.
    hearth([], *ORIGIN, key=71, power=1.)
    x, y, z = ORIGIN
    return [[x + .166, y - .158, z + .095, 1.]]
