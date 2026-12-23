"""What carries each place of his skin, and poses to try it.

Each place is first given to one joint, by planes and outlines that follow the
anatomy. Then the shares spread over the skin like heat, far on the trunk and
hardly at all at the hooves, so that nothing folds hard and horn stays stiff.
"""
import json
from pathlib import Path

import numpy as np
import scipy.sparse as sp
import torch

import pony
from field import read

FILE = Path(__file__).resolve().parents[2] / "assets/life/beasts/pony.json"


class Skeleton:
    def __init__(self, path=FILE):
        data = json.loads(path.read_text(encoding="utf-8"))
        joints = data["joints"]
        self.names = [j["name"] for j in joints]
        self.by = [self.names.index(j["by"]) if "by" in j else -1 for j in joints]
        self.at = np.array([j["at"] for j in joints], float)
        # What a whole turn is of a lid or an ear, as its axis with the degrees.
        self.whole = {j["name"]: np.array(j["turn"], float) for j in joints if "turn" in j}
        # So many metres from its root a hair goes with this joint alone.
        self.hair = {j["name"]: j["hair"] for j in joints if "hair" in j}
        self.points = {p["name"]: (self[p["by"]], np.array(p["at"], float)) for p in data["points"]}

    def __getitem__(self, name):
        return self.names.index(name)


def head_axes(p):
    """How far down the face and in from it a place lies, on the head as it was drawn."""
    q = pony.NAPE + (p - pony.NAPE) / pony.HEAD
    y, z = q[:, 1] - pony.POLL[0], q[:, 2] - pony.POLL[1]
    return y * pony.ALONG[0] + z * pony.ALONG[1], y * pony.DEEP[0] + z * pony.DEEP[1]


def beyond(p, point, normal):
    """In front of a plane that is seen edge on in the side view."""
    return (p[:, 1] - point[0]) * normal[0] + (p[:, 2] - point[1]) * normal[1] > 0


def inside(p, outline):
    """Within an outline in the side view."""
    y, z = p[:, 1], p[:, 2]
    a = np.asarray(outline, float)
    b = np.roll(a, -1, 0)
    hit = np.zeros(len(p), bool)
    for (y0, z0), (y1, z1) in zip(a, b):
        over = (z0 > z) != (z1 > z)
        hit ^= over & (y < (y1 - y0) * (z - z0) / (z1 - z0 + 1e-30) + y0)
    return hit


def bend(k, joint, child=None):
    """The plane that halves the angle between two bones."""
    j = k[joint]
    before = k.at[j] - k.at[k.by[j]]
    after = (k.at[k[child]] - k.at[j]) if child else before
    n = before[1:] / np.linalg.norm(before[1:]) + after[1:] / np.linalg.norm(after[1:])
    return k.at[j][1:], n / np.linalg.norm(n)


SHOULDER = [(-0.40, 1.21), (-0.33, 1.15), (-0.285, 1.02), (-0.285, 0.88), (-0.315, 0.74), (-0.34, 0.62), (-0.37, 0.30),
            (-0.30, -0.10), (-0.75, -0.10), (-0.60, 0.40), (-0.615, 0.66), (-0.67, 0.74), (-0.69, 0.86), (-0.655, 0.98),
            (-0.585, 1.09), (-0.50, 1.19)]  # fmt: skip
THIGH = [(0.196, 0.655), (0.186, 0.82), (0.29, 0.96), (0.36, 1.06), (0.47, 1.10), (0.57, 1.07), (0.70, 1.00), (0.80, 0.80),
         (0.80, -0.10), (0.30, -0.10), (0.40, 0.45), (0.34, 0.62)]  # fmt: skip


def root_of_neck(p):
    """How far a place lies in front of the line where the neck leaves the trunk.

    Above, that line keeps clear of the withers, which stay up when he grazes.
    """
    line = np.interp(p[:, 2], [0.80, 0.93, 1.07, 1.22, 1.40], [-0.80, -0.70, -0.605, -0.560, -0.545])
    return 0.85 * (line - p[:, 1])


def owners(p, k):
    """The one joint that each place goes with before anything is spread."""
    own = np.zeros(len(p), int)
    x = np.abs(p[:, 0])
    y, z = p[:, 1], p[:, 2]
    # The flank below stays with the ribs. So no more than three joints meet at the thigh.
    own[(y > 0.27) & ((z > 0.95) | (y > 0.42))] = k["croup"]
    # The skin below the neck comes up out of the breast, so it goes with the trunk for a while.
    neck = root_of_neck(p) > 0.064 * np.interp(z, [0.70, 0.80, 1.00, 1.15], [0, 1, 1, 0])
    own[neck] = k["neck-1"]
    for name in ("neck-2", "neck-3"):
        own[neck & beyond(p, *bend(k, name, {"neck-2": "neck-3", "neck-3": "head"}[name]))] = k[name]
    skull = beyond(p, (-0.945, 1.32), (-0.970, -0.2425)) & ((z > 1.32) | (y < -0.947))
    own[skull] = k["head"]
    s, d = head_axes(p)
    line = np.interp(s, [0.095, 0.14, 0.20, 0.30, 0.45, 0.48, 0.512, 0.54, 0.60], [0.120, 0.185, 0.205, 0.165, 0.1095, 0.1125, 0.1135, 0.1125, 0.107])
    jaw = skull & (d > line) & (s > 0.095)
    own[jaw] = k["jaw"]
    own[skull & ~jaw & (s > 0.455)] = k["muzzle"]
    own[jaw & (s > 0.468)] = k["chin"]
    for side, sign in (("right", -1), ("left", 1)):
        here = p[:, 0] * sign > 0
        q = pony.NAPE + (p * [sign, 1, 1] - pony.NAPE) / pony.HEAD - pony.EAR
        along = q @ pony.EAR_WAY
        off = np.linalg.norm(q - along[:, None] * pony.EAR_WAY, axis=1)
        own[here & (along > 0.004) & (off < 0.045)] = k[f"ear-{side}"]
        # The fore limb. Between the legs the breast stays with the trunk.
        fore = here & inside(p, SHOULDER) & ((x > 0.085) | (z < 0.66))
        own[fore] = k[f"blade-{side}"]
        for name, child in (("shoulder", "elbow"), ("elbow", "knee"), ("knee", "fore-fetlock"), ("fore-fetlock", "fore-coffin")):
            own[fore & beyond(p, *bend(k, f"{name}-{side}", f"{child}-{side}"))] = k[f"{name}-{side}"]
        # The hind limb. The point of the hock goes with the cannon bone, not with the gaskin.
        # The belly between the legs stays with the trunk.
        hind = here & inside(p, THIGH) & ((x > 0.060) | (z < 0.74)) & ((x > 0.14) | (y > 0.30))
        own[hind] = k[f"hip-{side}"]
        # The gaskin draws the skin along from 4 cm above the stifle.
        point, normal = bend(k, f"stifle-{side}", f"hock-{side}")
        own[hind & beyond(p, point - 0.04 * normal, normal)] = k[f"stifle-{side}"]
        own[hind & beyond(p, (0.605, 0.497), (0.852, -0.524)) & (z < 0.60)] = k[f"hock-{side}"]
        own[hind & beyond(p, *bend(k, f"hind-fetlock-{side}", f"hind-coffin-{side}"))] = k[f"hind-fetlock-{side}"]
        for limb, end, (toe, heel, _, slope) in ((fore, "fore", pony.FORE), (hind, "hind", pony.HIND)):
            front, rear = pony.crown(toe, heel, slope)
            n = np.array([(rear - front)[1], -(rear - front)[0]])
            own[limb & beyond(p, front, n / np.linalg.norm(n))] = k[f"{end}-coffin-{side}"]
    # The tail from the first joint that stands free of the rump.
    bone = np.array([k.at[k[f"tail-{i}"]] for i in range(1, 7)])
    dock = (x < 0.045) & (y > 0.655 - 0.9 * np.maximum(z - 1.07, 0)) & (z > 0.80) & (z < 1.16)
    level = np.clip(np.searchsorted(-bone[:, 2], -z), 1, 6)
    own[dock] = np.array([k["tail-1"] + i for i in range(6)])[level[dock] - 1]
    return own


def regions(own, k):
    """Coarse parts of the body by number: 0 the trunk, 1 the head, the ears, the tail, then each limb."""
    names = np.array(k.names)[own]
    out = np.zeros(len(own), int)
    for name, number in {"head": 1, "jaw": 1, "muzzle": 1, "chin": 1, "lid": 1, "ear-right": 2, "ear-left": 3, "tail": 4}.items():
        out[np.char.startswith(names, name)] = number
    parts = ("blade shoulder elbow", "knee fore-fetlock", "fore-coffin", "hip", "stifle", "hock hind-fetlock", "hind-coffin")
    for s, side in enumerate(("right", "left")):
        for j, part in enumerate(parts):
            for name in part.split():
                out[names == f"{name}-{side}"] = 10 + 10 * s + j
    return out


def width(p, own, k):
    """How far the shares of two neighbours reach into each other, in metres."""
    z = p[:, 2]
    w = np.interp(z, [0.0, 0.055, 0.085, 0.15, 0.36, 0.50, 0.70, 0.86, 1.0], [0.002, 0.003, 0.009, 0.016, 0.022, 0.030, 0.045, 0.062, 0.070])
    names = np.array(k.names)[own]
    s, _ = head_axes(p)
    skull = np.isin(names, ["head", "jaw", "muzzle", "chin"])
    w = np.where(skull, np.interp(s, [0.0, 0.10, 0.40, 0.46], [0.040, 0.026, 0.020, 0.012]), w)
    w = np.where(np.char.startswith(names, "ear"), 0.009, w)
    w = np.where(np.char.startswith(names, "tail"), 0.022, w)
    w = np.where(np.char.startswith(names, "neck"), 0.065, w)
    # At the flank and all over the thigh the skin has to give way far.
    w = w + 0.036 * np.exp(-(((p[:, 1] - 0.30) / 0.07) ** 2 + ((z - 0.91) / 0.175) ** 2))
    w = w + 0.077 * np.exp(-(((p[:, 1] - 0.44) / 0.10) ** 2 + ((z - 0.755) / 0.18) ** 2))
    # A neck that goes down takes the skin of the breast and of the shoulders with it, but not the withers.
    off = np.abs(root_of_neck(p))
    low = np.interp(z, [0.60, 0.72, 1.05, 1.20], [0, 1, 1, 0])
    far = np.where(np.char.startswith(names, "neck"), 0.088, 0.110)
    return np.maximum(w, far * np.interp(off, [0.05, 0.24], [1, 0]) * low)


def runner(p, t, reach):
    """Lets numbers on the skin run into each other over so many metres."""
    from scipy.sparse.linalg import splu

    n = len(p)
    rows, cols, vals = [], [], []
    mass = np.zeros(n)
    for i in range(3):
        a, b, c = t[:, i], t[:, (i + 1) % 3], t[:, (i + 2) % 3]
        u, v = p[a] - p[c], p[b] - p[c]
        cross = np.linalg.norm(np.cross(u, v), axis=1)
        cot = np.clip((u * v).sum(1) / np.maximum(cross, 1e-14), 0.02, 20) / 2
        rows += [a, b]
        cols += [b, a]
        vals += [cot, cot]
        np.add.at(mass, a, cross / 6)
    link = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(n, n))
    hold = np.maximum(mass, 1e-12) / reach**2
    system = sp.diags(np.asarray(link.sum(1)).ravel() + hold) - link
    solved = splu(system.tocsc(), permc_spec="MMD_AT_PLUS_A", diag_pivot_thresh=0.0, options={"SymmetricMode": True})
    return lambda x: solved.solve(hold[:, None] * x)


def hollows(p, n, t, reach=0.035):
    """How deep the skin lies below its surroundings in shares of `reach`. Ridges are below zero."""
    return ((runner(p, t, np.full(len(p), reach))(p) - p) * n).sum(1) / reach


def shares(w):
    w = np.clip(w, 0, None)
    return w / w.sum(1, keepdims=True)


def fewer(w):
    """Take the fourth share off all of them, so that three are left."""
    return shares(w - np.sort(w, 1)[:, -4:-3])


def lids(p, k, w):
    """The skin over the ball of the eye goes with the lids, all of it at the slit and none at the fold."""
    for side, sign in (("right", -1), ("left", 1)):
        q = (pony.NAPE + (p * [sign, 1, 1] - pony.NAPE) / pony.HEAD) - pony.EYE
        far = np.linalg.norm(q, axis=1)
        near = (far < 0.034) & (q @ pony.LIDS.g > -0.006)
        g, a, u = q[near] @ pony.LIDS.g, q[near] @ pony.LIDS.a, q[near] @ pony.LIDS.u
        across = np.degrees(np.arctan2(a, g))
        high = np.degrees(np.arcsin(np.clip(u / far[near], -1, 1)))
        top, low = (read(v) for v in pony.LIDS.edges(torch.tensor(across)))
        middle = (top + low) / 2
        # The lids end at the two corners, and the skin stays with the head farther out.
        ends = np.clip((across + pony.LIDS.rear + 6) / 16, 0, 1) * np.clip((pony.LIDS.front + 4 - across) / 16, 0, 1)
        out = np.clip((0.0335 - far[near]) / 0.006, 0, 1)
        for name, above, room in (("upper", high - top, 24), ("lower", low - high, 20)):
            mine = (high >= middle) if name == "upper" else (high < middle)
            share = np.clip(1 - np.maximum(above, 0) / room, 0, 1)
            share = share * share * (3 - 2 * share) * ends * out * mine
            j = np.flatnonzero(near)
            w[j] *= (1 - share)[:, None]
            w[j, k[f"lid-{side}-{name}"]] += share
    return w


def breath(p, k, w):
    """The lower ribs and the belly swell when he draws breath."""
    x, y, z = np.abs(p[:, 0]), p[:, 1], p[:, 2]
    along = np.exp(-((y / 0.15) ** 2) ** 1.3)
    up = 1 / (1 + np.exp((z - 1.00) / 0.055))
    share = 0.85 * along * up * w[:, k["trunk"]]
    w[:, k["belly"]] += share
    w[:, k["trunk"]] -= share
    return w


def weigh(p, t, k):
    own = owners(p, k)
    reach = width(p, own, k)
    run, settle = runner(p, t, 0.75 * reach), runner(p, t, 0.3 * reach)
    w = breath(p, k, shares(run(run(np.eye(len(k.names))[own]))))
    # The engine knows three joints for each place. Where more meet, the skin would crumple
    # if the others were just left out, so what is left settles again and again.
    for _ in range(14):
        w = shares(settle(fewer(w)))
    return lids(p, k, w), own


def handed(root, go, pairs):
    """Shares along hairs. The two joints that carry a root hand over to those of the hair.

    `go` says how much of it they have given away at each ring. The stronger one
    gives first, so that never more than three joints carry a ring.
    """
    share = np.stack([root[:, a] for a, _ in pairs], 1)
    order = np.argsort(-share, 1)
    pick = np.take_along_axis(share, order, 1)
    pick = pick[:, :2] - pick[:, 2:3] if len(pairs) > 2 else pick
    pick = pick / pick.sum(1, keepdims=True)
    out = np.zeros(go.shape + (root.shape[1],))
    left, (n, ring) = go.copy(), np.indices(go.shape)
    for i in range(2):
        a, b = np.array(pairs)[order[:, i]].T
        over = np.minimum(left, pick[:, i : i + 1])
        out[n, ring, a[:, None]] += pick[:, i : i + 1] - over
        out[n, ring, b[:, None]] += over
        left -= over
    return out


def three(w):
    """The three strongest joints of each place, as the engine keeps them.

    The fourth share is taken off all of them, so that a joint comes in and
    goes out without a step.
    """
    order = np.argsort(-w, axis=1)[:, :4]
    share = np.take_along_axis(w, order, 1)
    order, share = order[:, :3], share[:, :3] - share[:, 3:]
    share /= share.sum(1, keepdims=True)
    hold = np.zeros(len(w), dtype=[("joint", "u1", 4), ("weight", "<u2", 2)])
    first = np.round(share[:, :2] * 65535)
    first[:, 1] = np.minimum(first[:, 1], 65535 - first[:, 0])
    hold["weight"] = first
    hold["joint"][:, :3] = order
    # An unused third or second place names the first joint, so that nobody reads a stranger.
    hold["joint"][:, 1] = np.where(first[:, 1] > 0, order[:, 1], order[:, 0])
    hold["joint"][:, 2] = np.where(first.sum(1) < 65535, order[:, 2], order[:, 0])
    return hold


def product(a, b):
    """Quaternions as x, y, z, w."""
    ax, ay, az, aw = np.moveaxis(a, -1, 0)
    bx, by, bz, bw = np.moveaxis(b, -1, 0)
    return np.stack([aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
                     aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz], -1)  # fmt: skip


def turned(q, v):
    u, w = q[..., :3], q[..., 3:]
    return v + 2 * np.cross(u, np.cross(u, v) + w * v)


def pose(k, turns, moves=None):
    """Where each joint goes. Turns are degrees about X, Y and Z, in this order."""
    from scipy.spatial.transform import Rotation

    spin, shift = np.zeros((len(k.names), 4)), np.zeros((len(k.names), 3))
    for i, name in enumerate(k.names):
        q = Rotation.from_euler("xyz", turns.get(name, (0, 0, 0)), degrees=True).as_quat()
        o = k.at[i] - turned(q, k.at[i]) + np.asarray((moves or {}).get(name, (0, 0, 0)), float)
        if k.by[i] >= 0:
            b = k.by[i]
            o, q = turned(spin[b], o) + shift[b], product(spin[b], q)
        spin[i], shift[i] = q / np.linalg.norm(q), o
    return spin, shift


def follow(p, n, hold, spin, shift):
    """Skin under a pose, as the card does it: a blend of unit dual quaternions."""
    dual = 0.5 * product(np.concatenate([shift, np.zeros((len(shift), 1))], 1), spin)
    j = hold["joint"][:, :3].astype(int)
    w = hold["weight"].astype(float) / 65535
    w = np.concatenate([w, 1 - w.sum(1, keepdims=True)], 1)
    a, b = spin[j], dual[j]
    sign = np.where((a * a[:, :1]).sum(2) < 0, -1, 1) * w
    q, d = (a * sign[..., None]).sum(1), (b * sign[..., None]).sum(1)
    size = np.linalg.norm(q, axis=1, keepdims=True)
    q, d = q / size, d / size
    move = 2 * (q[:, 3:] * d[:, :3] - d[:, 3:] * q[:, :3] + np.cross(q[:, :3], d[:, :3]))
    return turned(q, p) + move, turned(q, n)
