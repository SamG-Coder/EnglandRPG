"""Shared BlenderCLI checks for the packed planting passes.

Keep this replay independent of the exporter and its fitting code. Checks
for smaller studies can still supply their own ground and obstacle sets.
"""
from hashlib import sha256

import numpy as np

import holding_charts
import holding_dale as dale
import holding_fields
import holding_green
import holding_loam
import holding_manor_ground
import holding_oven_ground
import holding_routes
from holding_dale_growth import PREFIX as DALE
from holding_flora import PREFIX as FLORA
from holding_ground import Ground
from holding_margins import BLADE
from holding_road_detail import PREFIX as CARTWAY
from holding_yard_check import array, check


def village_ground():
    """Replay the full Village with the common oven, East Row and manor."""
    g = holding_fields.apply(holding_routes.apply(Ground()))
    g = holding_oven_ground.apply(g, "common")
    g = holding_manor_ground.apply(holding_green.apply(g, ("E1",)))
    holding_loam.finish(g)
    return g


def replay_patches(patches, prefix):
    """Remove the pass being rebuilt and later grassland and road additions.

    The grazing, pasture and bank checks replay their original population
    budgets. Flora and dale contact are checked separately on the full pack.
    """
    return {k: v for k, v in patches.items() if not k.startswith((prefix, FLORA, DALE, CARTWAY))}


def prior_barriers(boxes):
    """Replay a planting pass with exactly the obstacles present at its turn.

    The exported collision array ends with one trunk box per TreeGen placement,
    in plant order. Only remove the dale suffix if every centre agrees. Actual
    clearance and coverage tests still run against all the exported boxes.
    """
    centres = np.array([[x, y] for _, x, y, _, _ in dale.NEAR+dale.FAR])
    n = len(centres)
    if 0 < n <= len(boxes):
        tail = np.asarray(boxes[-n:])
        if np.max(abs(.5*(tail[:, :2]+tail[:, 2:])-centres)) < 1.e-6:
            return boxes[:-n]
    return boxes


def world_points(transforms, vertices, *, min_determinant):
    """Reconstruct the affine transform independently in native precision."""
    x, y, z, angle, s, gx, gy = transforms.T.astype("f")
    co, si = s*np.cos(angle), s*np.sin(angle)
    matrix = np.zeros((len(x), 3, 3), "f")
    matrix[:, 0, 0], matrix[:, 0, 1] = co, -si
    matrix[:, 1, 0], matrix[:, 1, 1] = si, co
    matrix[:, 2, 0] = gx*co+gy*si
    matrix[:, 2, 1] = gy*co-gx*si
    matrix[:, 2, 2] = s
    check(np.min(np.linalg.det(matrix)) > min_determinant, "invalid instance transform")
    return vertices@matrix.transpose(0, 2, 1)+np.column_stack((x, y, z))[:, None, :]


def ground_clearance(ground, transforms, vertices, *, min_determinant=.4):
    """Height of each transformed witness above the exact exported triangle."""
    points = world_points(transforms, vertices, min_determinant=min_determinant)
    return points[:, :, 2]-ground.height(points[:, :, 0], points[:, :, 1])


def signature(v, f):
    digest = sha256(v.astype("<f4").tobytes())
    digest.update(f.astype("<u4").tobytes())
    return digest.digest()


def packed_points(obj, v, f, expected):
    uv = array(obj.data.attributes["holding_surface"].data, "vector", 3)
    short = obj.name.startswith(("Grazing | ", "Pasture | ")) and obj.name[-2:].isdigit()
    if short:
        check(np.all(uv[:, 2] == BLADE), "short grass uses non-blade material in "+obj.name)
    change = holding_charts.project(v, f.ravel(), uv[:, :2].astype(float))
    if change is not None:
        v, f = v[change[0]], change[1]
    if short:
        chart = uv[:, :2] if change is None else change[2]
        corners = chart[f.reshape(-1, 3)]
        a, b = corners[:, 1]-corners[:, 0], corners[:, 2]-corners[:, 0]
        check(np.min(abs(a[:, 0]*b[:, 1]-a[:, 1]*b[:, 0])) > 1.e-10,
              "collapsed blade chart in "+obj.name)
    if expected:
        check(signature(v, f) == expected[obj.name], "native mesh mismatch in "+obj.name)
    return len(v)
