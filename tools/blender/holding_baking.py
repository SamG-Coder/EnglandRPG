"""H01 bread work beside the east opening. All lengths and poses are in metres."""
import numpy as np
from mathutils import Matrix

from holding_yard_forms import OAK, PALE, UP, X, Y, rod
from holding_yard_surface import YardGroup, TIMBER
from holding_neighbours_forms import ELM, Group, Site, stock
from holding_baking_wear import board
from holding_baking_vessel import trough
from holding_baking_meal import batch
from holding_baking_linen import linen
from holding_baking_sieve import sieve

# At rest +X is the bearer's left, +Y points towards the bearer and +Z up.
# The three movable groups share this origin on the flattened underside.
STATION = (-4.798, 15.806)
HEIGHT = .742
PREFIX = "H01 bread work | "
CARRY = "H01 trough"
NAMES = ("Hollowed trough and end grips", "Folded dough and loose meal",
         "Linen at the far lip")
LEFT, RIGHT = 1., -1.
AXES = np.array([Y, -X, UP])
GRIP_Z = .131
STANDOFF = .574
LIFT = .216
CARRY_OFFSET = .420
HAND_CLEARANCE = (.426, .216, .186)


def frame(point, axes):
    pose = np.eye(4)
    pose[:3, :3] = np.asarray(axes).T
    pose[:3, 3] = point
    return pose


def rest(ground):
    """World from trough. Premultiply every local hand pose by this matrix."""
    x, y = STATION
    return frame([x, y, float(ground.height(x, y))+HEIGHT], AXES)


def grip(side):
    """Local pose at the wood centreline. +X outward, +Y along lip, +Z up."""
    if side not in (LEFT, RIGHT):
        raise ValueError("Use LEFT or RIGHT")
    return frame([.333*side, .0, GRIP_Z], (side*X, side*Y, UP))


def carry_frames(ground):
    """Rigid transforms in row-major arrays, acting on column vectors."""
    return dict(name=CARRY, parts=[PREFIX+n for n in NAMES],
                world_from_trough=rest(ground).tolist(),
                trough_from_left=grip(LEFT).tolist(), trough_from_right=grip(RIGHT).tolist(),
                stance=[STATION[0]-STANDOFF, STATION[1]], lift=LIFT,
                forward=CARRY_OFFSET, half_width=HAND_CLEARANCE[0],
                half_depth=HAND_CLEARANCE[1], height=HAND_CLEARANCE[2])


class Part(YardGroup):
    """Retain a common local origin for each separately textured moving piece."""

    def __init__(self, title, base, family=TIMBER):
        super().__init__(PREFIX+title, family)
        self.pose = base

    def object(self):
        obj = super().object()
        obj.matrix_world = Matrix(self.pose.tolist())
        obj["holding_pickup"] = CARRY
        obj["holding_local_left"] = grip(LEFT).ravel().tolist()
        obj["holding_local_right"] = grip(RIGHT).ravel().tolist()
        return obj


def stand(site, boxes):
    """A low trestle-height work surface. The top is clear between the pins."""
    g = Group(site, "Single broad board on splayed legs")
    t = site.top
    board(g, np.array([-.138, .0, t-.031]), 1.218, .462, .062, 716, ELM*.956)
    # Irregular splay on the two pairs of legs and pegs visible in the end rails.
    for side in (-1, 1):
        x = -.138+.482*side
        for hand in (-1, 1):
            y = .161*hand
            stock(g, [x+.032*side, y+.036*hand, -.009], [x, y, t-.051],
                  .078, .072, 679+side+28*hand, OAK*.762, X)
            rod(g, [x, y, t-.094], [x, y, t+.0001], .0101,
                PALE*.437, end=.0097, key=132+hand, sides=22, steps=8)
            rod(g, [x-.043, y, t-.11], [x+.043, y, t-.11],
                .0076, PALE*.389, key=244+side, sides=18)
            stock(g, [x-.249*side, y, t-.061], [x+.009*side, y, t-.284],
                  .056, .048, 513+hand, ELM*.71, Y)
        stock(g, [x, -.186, t-.093], [x, .186, t-.093],
              .067, .072, 42+side, OAK*.91)
        stock(g, [x+.024*side, -.174, .224], [x+.024*side, .174, .224],
              .084, .059, 102+side, OAK*.704)
    stock(g, [-.726, .0, .224], [.45, .0, .224], .053, .055, 624, OAK*.893)
    for sign in (-1., 1.):
        x = -.138+.55*sign
        stock(g, [x-.005*sign, .0, .165], [x+.003*sign, .0, .285],
              .021, .038, 343, PALE*.684, X)
    g.object()
    site.box(boxes, -.747, -.231, .471, .231)


def make(ground):
    site = Site(ground, *STATION, -X, "H01 bread work", HEIGHT)
    boxes = []
    stand(site, boxes)
    base = rest(ground)
    wood = trough(Part(NAMES[0], base))
    dough = batch(Part(NAMES[1], base), wood)
    linen(Part(NAMES[2], base), wood, dough)
    sieve(site)
    return boxes
