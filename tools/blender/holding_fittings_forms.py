"""Movable parish fittings. Work in church-local metres until object creation."""
import numpy as np

from aperture_craft import TAU, colour, cos, noise, ramp, section, sin
import holding_yard_surface as surface
from holding_routes import CHURCH, church_xy
from holding_yard_forms import IRON, RUST, X, Y, UP, rectangle
from holding_neighbours_forms import Group, turn

PARCHMENT, LATTEN = 29, 30
BRASS = np.array([.254, .137, .041])
OLD = np.array([.111, .052, .023])


class Place:
    def __init__(self, name, point, axes=(X, Y, UP)):
        self.name = name
        self.point = np.asarray(point, float)
        self.axes = np.asarray(axes, float)

    def child(self, name, point, axes):
        return Place(name, self.point+point @ self.axes, np.asarray(axes) @ self.axes)

    def world(self, local):
        local = self.point+np.asarray(local) @ self.axes
        local[:, 0], local[:, 1] = church_xy(local[:, 0], local[:, 1])
        local[:, 2] += CHURCH[2]
        return local

    def cover(self, boxes, length, depth, count=1):
        for i in range(count):
            x0, x1 = length*(i/count-.5), length*((i+1)/count-.5)
            corners = [[x, y, 0.] for x in (x0, x1) for y in (-depth*.5, depth*.5)]
            boxes.append(rectangle(self.world(corners), .011))


def strip(g, path, across, width, thickness, tint, key, family=surface.METAL,
          gloss=.082, rough=.658, fixed=False):
    """A forged strap over one or more corners. Width may vary between stations."""
    path = np.asarray(path)
    direction = np.gradient(path, axis=0)
    direction /= np.linalg.norm(direction, axis=1)[:, None]
    normal = np.cross(direction, across)
    normal /= np.linalg.norm(normal, axis=1)[:, None]
    broad = np.broadcast_to(across, normal.shape) if fixed else np.cross(normal, direction)
    widths = np.broadcast_to(width, len(path))
    profile = section(.032, thickness, min(.00092, .32*thickness), 2, 1, 3)
    u, v = profile.T
    pos = path[:, None]+broad[:, None]*(u*widths[:, None]/.032)[:, :, None]
    pos += normal[:, None]*v[:, None]
    variation = noise(u*243., np.arange(len(path))[:, None]*.742, key)
    g.grid(pos, colour(tint, .916+.246*variation), gloss, rough+.064*variation,
           around=True, caps=True, material=family)


def stud(g, p, normal, r, key, yellow=False):
    """Domed head with a flattened face. The shank enters the backing."""
    shape = np.array([[.44, -1.41], [.49, -.08], [.92, -.034], [1., .098],
                      [.917, .248], [.654, .462], [.38, .511]])*r
    turn(g, p, normal, shape, BRASS if yellow else IRON*1.13,
         LATTEN if yellow else surface.METAL, key, gloss=.171 if yellow else .101,
         rough=.531 if yellow else .597, sides=18, jitter=.029)
