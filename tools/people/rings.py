"""Mail for the light forms of a man. A shirt has some twenty thousand links,
each with a hundred faces. To thin them as one surface leaves nothing but
splinters, so every link is drawn anew: from near as a flat ring that is lit
like a round wire, from afar as one small plate."""

import numpy as np

#: How links.py lays out one link: so many steps round the ring with so many
#: points each, the outer and the inner one of the front first, and the rivet.
STEPS, SIDES, RIVET = 12, 4, 6
LINK = STEPS * SIDES + RIVET
#: So many corners has a ring from near.
CORNERS = 6
#: The wire is wider, because its flanks are left out, and the ring as large as
#: a round one.
WIDER, LARGER = 1.3, 1.045
#: Half a plate, along the row and across it, in shares of the ring's radius.
#: Neighbours touch.
PLATE = 0.92, 0.74
#: How far the light on a plate turns towards its corners, as on the wires, and
#: how dark it is for the gaps between them.
TURNS, DARK = 0.75, 0.72


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def wires(v):
    """The links of a whole sheet, six corners each. Returns the points and the
    faces, one link after the other."""
    if len(v) % LINK:
        raise ValueError("This is not a sheet of whole links")
    front = v.reshape(-1, LINK, 16)[:, : STEPS * SIDES].reshape(-1, STEPS, SIDES, 16)
    ring = front[:, :: STEPS // CORNERS, :2].copy()
    centre = front[..., :3].mean((1, 2))[:, None, None]
    middle = ring[..., :3].mean(2, keepdims=True)
    wide = middle + WIDER * (ring[..., :3] - middle)
    ring[..., :3] = centre + LARGER * (wide - centre)
    k = np.arange(CORNERS)
    a, b = 2 * k, 2 * ((k + 1) % CORNERS)
    faces = np.concatenate([np.stack((a, b, a + 1), 1), np.stack((b, b + 1, a + 1), 1)])
    p = ring[0].reshape(-1, 16)
    flat = np.cross(p[faces[:, 1], :3] - p[faces[:, 0], :3], p[faces[:, 2], :3] - p[faces[:, 0], :3])
    if (flat * p[faces[:, 0], 4:7]).sum() < 0:
        faces = faces[:, ::-1]
    n = len(ring)
    faces = faces + (np.arange(n) * 2 * CORNERS)[:, None, None]
    return ring.reshape(-1, 16), faces.reshape(-1, 3).astype("<u4")


def whole(shows):
    """A link stays as it is if any of its faces shows."""
    return shows.reshape(-1, 2 * CORNERS).any(1).repeat(2 * CORNERS)


def plates(v, t):
    """One plate for each link of `wires`, as it leans."""
    ring = v[t.reshape(-1, 6 * CORNERS)]
    centre = ring[..., :3].mean(1)
    face = np.cross(ring[:, 1, :3] - ring[:, 0, :3], ring[:, 2, :3] - ring[:, 0, :3])
    out = unit(face)
    # A row runs level round him, and only its links lean.
    level = np.cross([0.0, 0.0, 1.0], out)
    flat = np.linalg.norm(level, axis=1, keepdims=True) < 0.2
    along = unit(np.where(flat, np.cross([0.0, 1.0, 0.0], out), level))
    up = np.cross(out, along)
    size = np.linalg.norm(ring[..., :3] - centre[:, None], axis=2).mean(1)
    corner = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]]) * PLATE
    way = corner[:, :1, None] * along + corner[:, 1:, None] * up
    w = np.repeat(ring.mean(1)[:, None], 4, 1)
    w[..., 12:15] = ring[:, :1, 12:15]
    w[..., :3] = (centre + way * size[:, None]).transpose(1, 0, 2)
    w[..., 4:7] = unit(out + TURNS * way).transpose(1, 0, 2)
    w[..., 7:11] *= DARK
    faces = np.array([[0, 1, 2], [0, 2, 3]]) + (np.arange(len(w)) * 4)[:, None, None]
    return w.reshape(-1, 16).astype("<f4"), faces.reshape(-1, 3).astype("<u4")
