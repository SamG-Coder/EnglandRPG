"""The light forms of a fitted man for a crowd, one from near and one from afar.

blender --background --python tools/people/light.py -- FOLDER OUT [bare]

Reads what he wears in FOLDER (resident.json) and writes the same man to OUT
twice, with fewer faces and a share of his hair, each strand wider by as much
as it stands for. Every point follows the joints alone, there is no cloth to
solve, and whatever his clothes hide is left out. The game shows one of the two
by how far away he is, see docs/production/more-people.md.

`bare` leaves the skin below the linen on a woman's head whole, because
linen.py lays that anew.
"""

import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rings
import tresses
from cape import shares
from unsewn import unsewn

# How many faces he has in each form, and of the hair on his head so many
# strands of so many pieces.
FORMS = {"near": (150_000, 6000, 5), "far": (42_000, 2000, 3)}
# So many faces of each surface are enough to find out what shows.
LOOK = 90_000
# Wider by the root of what a strand stands for would leave gaps, and by all of
# it would hide the skin between them. Most strands lie over others.
COVER = 0.62
# The share of the faces that each garment gets, by its slot.
SHARES = {
    "body": 0.50,
    "cote": 0.17,
    "mantle": 0.10,
    "shirt": 0.05,
    "hood": 0.08,
    "boots": 0.08,
    "hose": 0.08,
    "apron": 0.05,
    "hat": 0.04,
    "coif": 0.03,
    "veil": 0.08,
    "wimple": 0.08,
    "ends": 0.01,
    "aketon": 0.09,
    "mail": 0.26,
    "aventail": 0.09,
    "helmet": 0.09,
    "mail-strap": 0.02,
    "mail-buckle": 0.01,
}
# The mark of cloth that has a map of threads. The hairs of a fur have none.
MAPPED = -3
# The faces of his eyes, by the mark that each part has in uv.z: the clear front
# as it is, the ball with the iris, and the rims of the lids with what lies
# behind the iris. From afar the clear front is thinner than a pixel.
EYES = {"near": {-2: 10_000, -3: 7000, -1: 3000}, "far": {-3: 900, -1: 500}}
# The padding under mail keeps so many metres within it. Both are drawn in under
# the girdle and thinned, each in its own way, and it came through at the waist.
WITHIN = 0.02
# and its sleeves so far, and what of it shows between them.
CUFF, GAPS = 0.012, (0.0, 0.030, 0.029, 0.028)
# The armpit of a mail shirt and the end of its sleeve, above the ground.
ARMPIT, ELBOW = 1.22, 1.035
# The share of the faces that the largest pieces of these get by themselves, and
# how large such a piece is beside the largest.
MAIN = {"helmet": 0.6, "mail-strap": 0.75, "aketon": 0.72, "boots": 0.75}
LARGE = 0.2
# Clothes that lose more of their surface than this leaves are no longer whole.
WHOLE = 0.7
# How far out the strap over the mail goes when each link is a plate.
LOOSER = 0.006
GOLDEN = np.pi * (3 - 5**0.5)


def read(folder, item):
    raw = np.memmap(folder / (item["asset"] + ".bin"), np.uint8, "r")
    n = item["vertices"]
    v = np.frombuffer(raw[: 64 * n], "<f4").reshape(n, 16)
    t = np.frombuffer(raw[64 * n :], "<u4").reshape(-1, 3)
    parts, at = [], 0
    for s in item["sections"]:
        parts.append((s["layer"], s.get("binding"), t[at : at + s["triangles"]]))
        at += s["triangles"]
    return v, parts


def compact(v, t):
    ids, t = np.unique(t, return_inverse=True)
    return v[ids], t.reshape(-1, 3)


# Whatever a corner carries goes through Blender in pairs, because it only
# keeps the seams of layers with two numbers.
PAIRS = ((12, 13), (4, 5), (6, 3), (8, 9), (10, 7), (15, 11))
# Clothes have no use for this number, so it says how much of a corner belongs
# to a sleeve.
SLEEVE = 15


def meets(colour, place, count):
    """The places where cloths of two dyes meet."""
    low, high = np.full((count, 3), np.inf), np.full((count, 3), -np.inf)
    np.minimum.at(low, place, colour)
    np.maximum.at(high, place, colour)
    return (high - low).max(1) > 0.05


def thin(v, t, faces, parted=False):
    """Fewer faces of the same surface. Seams of the map and of the normals
    stay. A coat of two dyes needs a clean line between them, except in a form
    so small that nobody sees it."""
    if len(t) <= faces:
        return v, t
    lined = v[t[:, 0], 14]
    places, weld = np.unique(np.round(v[:, :3], 6), axis=0, return_inverse=True)
    w = weld.reshape(-1)[t]
    whole = (w[:, 0] != w[:, 1]) & (w[:, 1] != w[:, 2]) & (w[:, 0] != w[:, 2])
    t, w, lined = t[whole], w[whole], lined[whole]
    mesh = bpy.data.meshes.new("thin")
    mesh.from_pydata(places, [], w)
    mesh.update()
    for k, pair in enumerate(PAIRS):
        layer = mesh.uv_layers.new(name=str(k), do_init=False)
        layer.data.foreach_set("uv", v[t.reshape(-1)][:, pair].astype("f4").reshape(-1))
    kinds = np.unique(lined)
    mesh.polygons.foreach_set("material_index", np.searchsorted(kinds, lined).astype("i4"))
    body = bpy.data.objects.new("thin", mesh)
    bpy.context.collection.objects.link(body)
    less = body.modifiers.new("less", "DECIMATE")
    less.ratio, less.use_collapse_triangulate = faces / len(t), True
    line = meets(v[t.reshape(-1), 8:11], w.reshape(-1), len(places))
    if parted and line.sum() < faces / 20:
        # Points with a weight of nothing stay where they are.
        group = body.vertex_groups.new(name="free")
        group.add(np.flatnonzero(~line).tolist(), 1.0, "REPLACE")
        less.vertex_group = group.name
    done = body.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    done.calc_loop_triangles()
    count = len(done.loop_triangles)
    loops, corner, kind = (np.empty(n, "i4") for n in (3 * count, len(done.loops), count))
    done.loop_triangles.foreach_get("loops", loops)
    done.loops.foreach_get("vertex_index", corner)
    done.loop_triangles.foreach_get("material_index", kind)
    at = np.empty(3 * len(done.vertices), "f4")
    done.vertices.foreach_get("co", at)
    out = np.zeros((3 * count, 16), "<f4")
    out[:, :3] = at.reshape(-1, 3)[corner[loops]]
    for k, pair in enumerate(PAIRS):
        uv = np.empty(2 * len(done.loops), "f4")
        done.uv_layers[k].data.foreach_get("uv", uv)
        out[:, pair] = uv.reshape(-1, 2)[loops]
    out[:, 14] = np.repeat(kinds[kind], 3)
    size = np.linalg.norm(out[:, 4:7], axis=1, keepdims=True)
    out[:, 4:7] /= np.maximum(size, 1e-6)
    out[:, 7:] = np.clip(out[:, 7:], v[:, 7:].min(0), v[:, 7:].max(0))
    out[:, 3] = np.clip(out[:, 3], 0, 1)
    out[:, 11] = 0
    body.to_mesh_clear()
    bpy.data.objects.remove(body)
    bpy.data.meshes.remove(mesh)
    out, t = np.unique(np.round(out, 6), axis=0, return_inverse=True)
    return out.astype("<f4"), t.reshape(-1, 3)


COATS = ("cote", "aketon", "mail")
# What hangs over the coat and has no sleeves, and what sits on his head.
OVER = ("mantle", "apron", "ends")
WORN = ("coif", "hat", "helmet")
# What lies over the ends of his hair and moves with his shoulders.
HANGS = ("aventail",)
# The linen on a woman's head goes with her head above and her shoulders below.
LINEN = ("veil", "wimple")


def seen(surfaces, slots, bare=False):
    """For each surface the faces from which some way leads out past all others.
    Bare, the linen on a head hides nothing."""

    def tree(which):
        points = np.concatenate([surfaces[k][0][:, :3] for k in which])
        start = np.cumsum([0] + [len(surfaces[k][0]) for k in which])
        faces = np.concatenate([surfaces[k][1] + s for k, s in zip(which, start)])
        return BVHTree.FromPolygons(points.tolist(), faces.tolist(), all_triangles=True)

    k = np.arange(20)
    z = 1 - (k + 0.5) / 20
    r = np.sqrt(1 - z * z)
    ways = np.stack([r * np.cos(GOLDEN * k), r * np.sin(GOLDEN * k), z], 1)
    everything = tree([k for k, slot in enumerate(slots) if not (bare and slot in LINEN)])
    kept = []
    for (v, t), slot in zip(surfaces, slots):
        p = v[t][:, :, :3]
        n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        side = np.where(abs(n[:, :1]) < 0.9, [[1.0, 0, 0]], [[0, 1.0, 0]])
        x = np.cross(n, side)
        x /= np.linalg.norm(x, axis=1, keepdims=True)
        y = np.cross(n, x)
        middle = p.mean(1) + 2e-4 * n

        def free(past, among, some):
            out = np.zeros(len(t), bool)
            for a, b, c in some:
                left = np.flatnonzero(among & ~out)
                to = a * x[left] + b * y[left] + c * n[left]
                hit = (past.ray_cast(Vector(o), Vector(d), 2.5)[0] for o, d in zip(middle[left], to))
                out[left] = [h is None for h in hit]
            return out

        out = np.ones(len(t), bool)
        # Skin and linen under a sleeve could be seen from the opening alone,
        # and would come through the cloth as he moves.
        if slot in ("body", "shirt"):
            open_ = ("body", slot, *LINEN) if bare else ("body", slot)
            over = [k for k, other in enumerate(slots) if other not in open_]
            out = free(tree(over), out, ways[ways[:, 2] > 0.7])
        out = free(everything, out, ways)
        # Clothes slip: whoever touches a face that shows stays as well.
        _, weld = np.unique(np.round(v[:, :3], 5), axis=0, return_inverse=True)
        w = weld.reshape(-1)[t]
        for _ in range(2):
            near = np.zeros(w.max() + 1, bool)
            near[w[out]] = True
            out = near[w].any(1)
        kept.append(out)
    return kept


def sleeves(v, t, stature):
    """Mark the sleeves of a garment. Where an armhole sits low, one of them is
    found only from further down."""
    first = None
    for low in (0.0, 0.02, 0.04, 0.06, 0.08, 0.10):
        marked, sides = marked_below(v, t, 1.10 + 0.674 * stature - low)
        if first is None:
            first = marked
        if sides == 0:
            break
        if sides == 2:
            return marked
    return first


def marked_below(v, t, cut):
    """The garment with its sleeves marked, and on how many sides it has one:
    what hangs together below the armpit, and from there on up a share that
    changes little from corner to corner."""
    places, weld = np.unique(np.round(v[:, :3], 5), axis=0, return_inverse=True)
    weld = weld.reshape(-1)
    w = weld[t]
    below = w[(places[:, 2] < cut)[w].any(1)]
    name = np.arange(len(places))
    while True:
        new = name.copy()
        np.minimum.at(new, below.reshape(-1), name[below].min(1).repeat(3))
        new = new[new]
        if (new == name).all():
            break
        name = new
    used = np.unique(below)
    part, count = np.unique(name[used], return_inverse=True)
    middle = np.bincount(count, places[used, 0]) / np.bincount(count)
    top = np.full(len(part), -np.inf)
    np.maximum.at(top, count, places[used, 2])
    share = (np.clip((abs(places[:, 0]) - 0.165) / 0.03, 0, 1)).astype("f4")
    arm = (abs(middle) > 0.15) & (top >= cut)
    sides = int((arm & (middle > 0)).any()) + int((arm & (middle < 0)).any())
    # The facing of a cuff and the stitches are pieces of their own. They go
    # with whatever is nearest.
    large = np.flatnonzero((top >= cut)[count])
    near = KDTree(len(large))
    for k in large:
        near.insert(places[used[k]], count[k])
    near.balance()
    order = np.argsort(count, kind="stable")
    for own in np.split(order, np.flatnonzero(np.diff(count[order])) + 1):
        if top[count[own[0]]] < cut:
            arm[count[own[0]]] = arm[near.find(places[used[own]].mean(0))[1]]
    share[used] = arm[count]
    slab = (places[:, 2] < cut + 0.08)[w].any(1)
    edge = np.concatenate([w[slab][:, [a, b]] for a, b in ((0, 1), (1, 2), (2, 0))])
    loose = np.ones(len(places), bool)
    loose[used] = False
    size = np.maximum(np.bincount(edge.reshape(-1), minlength=len(places)), 1)
    loose &= np.bincount(edge.reshape(-1), minlength=len(places)) > 0
    for _ in range(60):
        total = np.bincount(edge[:, 0], share[edge[:, 1]], len(places))
        total += np.bincount(edge[:, 1], share[edge[:, 0]], len(places))
        share[loose] = (total / size)[loose]
    v = v.copy()
    v[:, SLEEVE] = share[weld]
    return v, sides


def distance(points, others):
    """How far each point is from the nearest of the others."""
    tree = KDTree(len(others))
    for k, p in enumerate(others):
        tree.insert(p, k)
    tree.balance()
    return np.array([tree.find(p)[2] for p in points])


def cinch(v, girdle):
    """Draw a coat in under the girdle that was fitted over it."""
    middle = np.r_[girdle[:, :2].min(0) + girdle[:, :2].max(0)] / 2
    bins = 48
    turn = lambda p: np.arctan2(p[:, 1] - middle[1], p[:, 0] - middle[0])
    k = np.floor((turn(girdle) + np.pi) / (2 * np.pi) * bins).astype(int) % bins
    far = np.linalg.norm(girdle[:, :2] - middle, axis=1)
    top, inner = np.full(bins, np.nan), np.full(bins, np.nan)
    for b in range(bins):
        own = k == b
        if own.any():
            top[b] = girdle[own, 2].max()
            inner[b] = far[own & (girdle[:, 2] > top[b] - 0.03)].min()
    whole = np.flatnonzero(~np.isnan(top))
    at = (turn(v) + np.pi) / (2 * np.pi) * bins - 0.5
    top = np.interp(at, whole, top[whole], period=bins)
    inner = np.interp(at, whole, inner[whole], period=bins)
    away = np.maximum(0, np.maximum(v[:, 2] - top, top - 0.03 - v[:, 2]) - 0.012)
    off = v[:, :2] - middle
    size = np.linalg.norm(off, axis=1)
    less = np.minimum(1, (inner - 0.003 + 0.45 * away) / np.maximum(size, 1e-6))
    v = v.copy()
    v[:, :2] = middle + off * np.where(away < 0.12, less, 1)[:, None]
    return v


def drawn(v, girdle):
    """The coat with its waist under the girdle, and the sleeves as they are."""
    return np.where(v[:, SLEEVE, None] > 0.5, v, cinch(v, girdle))


def rooted(v, t, high):
    """Where each strand begins and ends, and those that show from afar."""
    first = t[::6, 0]
    begins = np.flatnonzero(np.r_[True, first[1:] != first[:-1] + 3])
    ends = np.r_[begins[1:], len(first)]
    root = v[first[begins], :3]
    tip = v[first[ends - 1] + 3, :3]
    shows = (root[:, 2] > high) & (np.linalg.norm(tip - root, axis=1) > 0.004)
    return first, begins, ends, np.flatnonzero(shows)


def dense(count):
    """How much of a full head of hair so many strands are."""
    return min(1, count / 40_000)


def locks(v, grown, rng, strands, pieces):
    """The strands that show from a few steps away, fewer and wider."""
    first, begins, ends, who = grown
    if not len(who):
        return None
    if tresses.long(v, grown):
        return tresses.plaited(v, grown, rng, pieces > 3)
    # Brows are few hairs, and gaps show in them from close by.
    brow = pieces > 3 and len(who) < 2500
    pieces = min(pieces, 3) if brow else pieces
    take = min(len(who), max(450 if brow else 200, int(strands * dense(len(who)))))
    wide = max(1.0, COVER * len(who) / take)
    points, faces, count = [], [], 0
    tube = np.array([0, 1, 3, 3, 1, 4, 1, 2, 4, 4, 2, 5, 2, 0, 5, 5, 0, 3])
    for s in rng.choice(who, take, replace=False):
        rings = first[begins[s]] + 3 * np.arange(ends[s] - begins[s] + 1)
        pick = np.unique(np.linspace(0, len(rings) - 1, min(len(rings), pieces + 1)).round().astype(int))
        own = v[(rings[pick][:, None] + np.arange(3)).reshape(-1)].copy()
        middle = own[:, :3].reshape(-1, 3, 3).mean(1).repeat(3, 0)
        own[:, :3] = middle + wide * (own[:, :3] - middle)
        points.append(own)
        faces.append((count + 3 * np.arange(len(pick) - 1)[:, None] + tube).reshape(-1, 3))
        count += len(own)
    return np.concatenate(points), np.concatenate(faces).astype("<u4")


def small(folder, out, name, times):
    """The map with half its width and height, so many times."""
    raw = np.fromfile(folder / (name + ".maps"), "<u4")
    w, h = map(int, raw[:2])
    planes = raw[2:].view("u1").reshape(3, h, w, 4).astype("f4") / 255
    planes[0, :, :, :3] **= 2.2
    for _ in range(times):
        if min(w, h) <= 64:
            break
        planes = 0.25 * sum(planes[:, i::2, j::2] for i in (0, 1) for j in (0, 1))
        w, h = w // 2, h // 2
    planes[0, :, :, :3] **= 1 / 2.2
    with (out / (name + ".maps")).open("wb") as f:
        np.array([w, h], "<u4").tofile(f)
        (planes * 255).round().astype("u1").tofile(f)


def uncovered(folder, man, t):
    """The hair that nothing on the head hides, by the lists of the fitting."""
    gone = np.zeros(t.max() + 1, bool)
    for item in man["items"]:
        if item["slot"] in (*WORN, *HANGS, *LINEN) and item.get("covers"):
            for a, b in np.fromfile(folder / (item["asset"] + ".cover"), "<u4").reshape(-1, 2):
                gone[a:b] = True
    # Linen can hide the rest of a strand. A piece of it goes as a whole.
    ring = t[::6, 0]
    return t[np.repeat(~(gone[ring] | gone[ring + 3]), 6)]


def surfaces(folder, man, stature):
    """What he wears and his skin, his eyes and his hair, each as it is."""
    solid, hair, eyes = {}, [], []
    hers = any(item["asset"].endswith("-kirtle") for item in man["items"])
    # Left and right have the same leather and wool.
    both = {"hose-left": "hose", "hose-right": "hose", "boot-left": "boots", "boot-right": "boots"}
    for item in man["items"]:
        if not item.get("worn", True) or item["slot"] == "braies":
            continue
        slot = both.get(item["slot"], item["slot"])
        v, parts = read(folder, item)
        for layer, binding, t in parts:
            if layer == "hair":
                hair.append((v, uncovered(folder, man, t)))
            elif layer == "eyes":
                for mark in np.unique(v[t[:, 0], 14]):
                    eyes.append((binding, int(mark), *compact(v, t[v[t[:, 0], 14] == mark])))
            elif item.get("fabric") == "mail":
                v, t = rings.wires(v)
                v[:, SLEEVE] = 0
                if slot in COATS:
                    # Its links do not hang together. They follow the padding.
                    under = np.concatenate([it[2] for it in solid["aketon"]])
                    v[:, SLEEVE] = held(*facing(v), under, stature).repeat(2 * rings.CORNERS)
                solid.setdefault(slot, []).append((item, layer, v, t))
            elif not (item["slot"] == "body" and layer == "cloth"):
                own, t = compact(v, unsewn(v, t) if hers and slot != "body" else t)
                if slot == "shirt" or slot in COATS:
                    own = sleeves(own, t, stature)
                if slot == "mantle" or item["asset"].endswith("-gown"):
                    # The skins of a lining and the fur of an edge keep their
                    # colours without the single hairs. Buttons shine and stay.
                    mark, shine = own[t[:, 0], 14], own[t[:, 0], 7]
                    own, t = compact(own, t[(mark == MAPPED) | (shine > 0.2) & (slot != "mantle")])
                parted = item["asset"].startswith("parted")
                if slot in OVER:
                    # It hangs from his shoulders or his waist and does not
                    # follow the arm beside it.
                    own[:, SLEEVE] = 0
                solid.setdefault(slot, []).append((item, layer, *thin(own, t, LOOK, parted)))
    coat = [v for slot in COATS for *_, v, _ in solid.get(slot, [])]
    if coat:
        coat = np.concatenate(coat)
        if mantle := [v for *_, v, _ in solid.get("mantle", [])]:
            # It lies between the hood and his left sleeve, and hangs still.
            coat = np.concatenate([coat[(coat[:, 0] < 0) | (coat[:, SLEEVE] <= 0.5)], *mantle])
        for *_, v, _ in solid.get("hood", []):
            v[:, SLEEVE] = shares(v[:, :3], coat[:, :3], coat[:, SLEEVE], distance)
    return solid, hair, eyes


def narrower(v):
    """The padding without its sleeves, drawn in round the upright through him."""
    trunk = v[:, SLEEVE] <= 0.5
    middle = np.r_[v[trunk, :2].min(0) + v[trunk, :2].max(0)] / 2
    off = v[:, :2] - middle
    size = np.maximum(np.linalg.norm(off, axis=1), 1e-6)
    less = WITHIN * np.clip(1 - v[:, SLEEVE], 0, 1) / size
    v = v.copy()
    v[:, :2] -= off * np.minimum(less, 0.5)[:, None]
    # It lies on his shoulders, where the mail is above it.
    v[:, 2] -= 0.5 * WITHIN * np.clip((v[:, 2] - 1.3) / 0.1, 0, 1) * (1 - v[:, SLEEVE])
    return v


def facing(v):
    """The middle of every link and the way it faces."""
    link = v.reshape(-1, 2 * rings.CORNERS, 16)
    a, b, c = link[:, 0, :3], link[:, 2, :3], link[:, 4, :3]
    out = np.cross(b - a, c - a)
    return link[..., :3].mean(1), rings.unit(out * np.sign((out * link[:, 0, 4:7]).sum(1))[:, None])


def alike(points, ways, others, theirs, count):
    """The nearest of the others that face the same way, how far each is, and
    which of them do so. The inside of a sleeve and the flank beside it lie
    closer together than two links of the same row."""
    tree = KDTree(len(others))
    for i, p in enumerate(others):
        tree.insert(p, i)
    tree.balance()
    found = [tree.find_n(p, 8 * count) for p in points]
    near = np.array([[it[1] for it in own] for own in found])
    far = np.array([[it[2] for it in own] for own in found])
    same = (theirs[near] * ways[:, None]).sum(2) > 0.3
    order = np.argsort(np.where(same, far, far + 1), axis=1, kind="stable")[:, :count]
    return (np.take_along_axis(it, order, 1) for it in (near, far, same))


def held(middle, out, padding, stature):
    """How far each link follows the arm: as the padding does behind it. Below
    the armpit it belongs to the sleeve or to the flank, never to both, and
    below the end of the sleeve to the flank."""
    near, far, same = alike(middle, out, padding[:, :3], rings.unit(padding[:, 4:7]), 4)
    weight = np.where(same | ~same.any(1, keepdims=True), 1 / np.maximum(far, 1e-3) ** 2, 0)
    share = (weight * padding[near, SLEEVE]).sum(1) / weight.sum(1)
    share = np.where(middle[:, 2] < ARMPIT + stature, share > 0.5, share)
    return np.where(middle[:, 2] < ELBOW + stature, 0, share)


def behind(v, mail, stature):
    """The padding under the mail: its sleeves a little farther in than the
    links of theirs, and dark, for it fills the gaps between them."""
    middle, out = facing(np.concatenate(mail))
    near, far, same = alike(v[:, :3], rings.unit(v[:, 4:7]), middle, out, 6)
    n = rings.unit(out[near].mean(1))
    deep = ((middle[near] - v[:, None, :3]) * n[:, None]).sum(2).mean(1)
    aside = np.linalg.norm(v[:, :3] + deep[:, None] * n - middle[near[:, 0]], axis=1)
    under = (far[:, 0] < 0.05) & (aside < 0.008) & same[:, 0]
    under &= (v[:, SLEEVE] < 0.5) | (v[:, 2] > ELBOW + stature)
    v = v.copy()
    arm = under & (v[:, SLEEVE] > 0.5)
    v[arm, :3] -= (n * np.clip(CUFF - deep, 0, CUFF)[:, None])[arm]
    v[under, 7:11] = GAPS
    return v


def shown(solid, stature, bare=False):
    """Leave out what his clothes hide, and draw the coat in."""
    flat = [(slot, *it) for slot, every in solid.items() for it in every]
    girdle = [v for slot, _, _, v, _ in flat if slot == "girdle"]
    coated = any(it[0] in COATS for it in flat)
    covered = any(it[0] == "mantle" for it in flat)
    for k, (slot, item, layer, v, t) in enumerate(flat):
        if slot in COATS and girdle:
            flat[k] = slot, item, layer, drawn(v, girdle[0]), t
        if slot == "shirt" and coated:
            # At the cuffs and at the neck, whose slit reaches lower in front.
            # The rest is under the coat.
            neck = np.where(v[t, 1].max(1) < 0.0, 1.2, 1.36) + stature
            shows = (v[t, SLEEVE].min(1) > 0.5) | (v[t, 2].min(1) > neck)
            flat[k] = slot, item, layer, *compact(v, t[shows])
        if covered and (slot in COATS or slot == "body"):
            # A mantle hangs over his left arm. Nothing here keeps it outside of
            # the arm when that swings, so the arm goes.
            under = (v[t, 0].min(1) > 0.195) & (v[t, 2].max(1) < 1.2 + stature)
            flat[k] = slot, item, layer, *compact(flat[k][3], t[~under])
        if slot == "aketon" and any(it[0] == "mail" for it in flat):
            mail = [it[3] for it in flat if it[0] in COATS and it[1].get("fabric") == "mail"]
            flat[k] = slot, item, layer, behind(narrower(flat[k][3]), mail, stature), flat[k][4]
        if slot in ("body", "shirt") and any(it[0] == "mail" for it in flat):
            # One sees through the links as far as the padding, which is drawn in.
            v, t = flat[k][3:]
            under = (abs(v[t, 0]).max(1) < 0.2) & (v[t, 2].max(1) < 1.4 + stature)
            under &= v[t, 2].min(1) > 0.85 + stature
            flat[k] = slot, item, layer, *compact(v, t[~under])
    free = seen([(v, t) for *_, v, t in flat], [it[0] for it in flat], bare)
    if any(it[0] == "mail" for it in flat):
        # The arms hide his flanks and the strap round him only while they hang.
        aside = [(it[3][it[4], 2].max(1) < ARMPIT + stature) & (it[0] in ("mail", "mail-strap")) for it in flat]
        free = [f | a for f, a in zip(free, aside)]
    free = [
        rings.whole(f) if it[1].get("fabric") == "mail" else f for it, f in zip(flat, free)
    ]
    flat = [
        (slot, item, layer, *compact(v, t[f]))
        for (slot, item, layer, v, t), f in zip(flat, free)
        if f.any()
    ]
    return flat, girdle


def apart(v, t):
    """The large pieces of a surface, each of which hangs together, and the rest."""
    places, weld = np.unique(np.round(v[:, :3], 5), axis=0, return_inverse=True)
    w = weld.reshape(-1)[t]
    name = np.arange(len(places))
    while True:
        new = name.copy()
        np.minimum.at(new, w.reshape(-1), name[w].min(1).repeat(3))
        new = new[new]
        if (new == name).all():
            break
        name = new
    a, b, c = (places[w[:, k]] for k in range(3))
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    size = np.bincount(name[w[:, 0]], area)
    own = size[name[w[:, 0]]] > LARGE * size.max()
    return compact(v, t[own]), compact(v, t[~own])


def surface(v, t):
    """How much surface these faces have, in square metres."""
    a, b, c = (v[t[:, k], :3] for k in range(3))
    return np.linalg.norm(np.cross(b - a, c - a), axis=1).sum() / 2


def looser(v):
    """A strap a little farther out round the upright through him."""
    middle = (v[:, :2].min(0) + v[:, :2].max(0)) / 2
    off = v[:, :2] - middle
    v = v.copy()
    v[:, :2] += LOOSER * off / np.maximum(np.linalg.norm(off, axis=1), 1e-6)[:, None]
    return v


def join(parts):
    sizes = np.cumsum([0] + [len(v) for v, _ in parts])
    return np.concatenate([v for v, _ in parts]), np.concatenate(
        [t + s for (_, t), s in zip(parts, sizes)]
    )


def write(out, form, flat, girdle, hair, eyes, high):
    """The items of one form, for the manifest, and the maps that they need."""
    faces, strands, pieces = FORMS[form]
    rng = np.random.default_rng(1368)
    items, names = [], set()
    for slot in dict.fromkeys(it[0] for it in flat):
        own = [it for it in flat if it[0] == slot]
        # Without a coat over it a shirt is as much of him as that.
        bare = slot == "shirt" and not any(it[0] in COATS for it in flat)
        budget = SHARES.get("cote" if bare else slot, 0.05) * faces
        total = sum(len(t) for *_, t in own)
        source = own[0][1]
        parted = source["asset"].startswith("parted")
        if slot == "helmet" and form == "far":
            # So few faces do not keep its linen lining inside of the steel.
            dull = [(v[t, 7].max(1) < 0.05) & (v[t, 8].min(1) > 0.12) for *_, v, t in own]
            own = [(*it[:3], *compact(it[3], it[4][~d])) for it, d in zip(own, dull)]
        if slot == "mail-strap" and form == "far":
            # The plates lie flat where the links lean.
            own = [(*it[:3], looser(it[3]), it[4]) for it in own]
        sizes = [budget * len(it[4]) / total for it in own]
        if slot in MAIN:
            # The rings and wires of its rim, or its stitches, are so many small
            # pieces that hardly a face would be left for the rest: a helmet
            # became a cone, a strap cut through him in straight lines, and a
            # quilted coat hung before him like a board.
            own = [(*it[:3], *part) for it in own for part in apart(*it[3:])]
            sizes = [share * size for size in sizes for share in (MAIN[slot], 1 - MAIN[slot])]
        if source.get("fabric") == "mail":
            links = rings.plates if form == "far" else lambda v, t: (v, t)
            less = [(layer, *links(v, t)) for _, _, layer, v, t in own]
        else:
            less = [
                (layer, *thin(v, t, int(size), parted)) for (_, _, layer, v, t), size in zip(own, sizes)
            ]
            left = sum(surface(*it[1:]) for it in less) / sum(surface(*it[3:]) for it in own)
            if left < WHOLE and slot != "body":
                raise ValueError(f"{slot} {form}: only {left:.0%} of it is left")
        if slot == "body":
            parts = [(layer, None, v, t) for layer, v, t in less]
            every = EYES[form]
            total = {mark: sum(len(t) for _, m, _, t in eyes if m == mark) for mark in every}
            parts += [
                ("eyes", binding, *thin(v, t, every[mark] * len(t) // total[mark]))
                for binding, mark, v, t in eyes
                if mark in every
            ]
            # Hair and beard together have no more strands than a full head.
            grown = [(v, rooted(v, t, high)) for v, t in hair]
            share = strands / max(1, sum(dense(len(it[-1])) for _, it in grown))
            strands = [locks(v, it, rng, share, pieces) for v, it in grown]
            strands = [it for it in strands if it]
            if strands:
                parts.append(("hair", None, *join(strands)))
        else:
            # One part for the two sides.
            v, t = join([it[1:] for it in less])
            if girdle and slot in COATS:
                v = drawn(v, girdle[0])
            binding = "head" if slot in WORN else None
            if slot in ("shirt", "hood", *HANGS, *OVER, *COATS):
                binding = "sewn"
            parts = [(less[0][0], binding, v, t)]
        name = f"{slot}-{form}"
        sections = [
            {"layer": layer, "triangles": len(t)} | ({"binding": binding} if binding else {})
            for layer, binding, _, t in parts
        ]
        v, t = join([it[2:] for it in parts])
        with (out / (name + ".bin")).open("wb") as f:
            v.astype("<f4").tofile(f)
            t.astype("<u4").tofile(f)
        item = {"slot": slot, "asset": name, "vertices": len(v), "triangles": len(t)}
        item["sections"] = sections
        if form == "far":
            item["far"] = True
        if source.get("fabric") == "mail":
            item["link"] = 4 if form == "far" else 2 * rings.CORNERS
        for key in ("fabric", "spread"):
            if source.get(key) is not None:
                item[key] = source[key]
        chart = source.get("swatch") or (source["asset"] if source.get("surface") else None)
        if chart:
            item["swatch"] = chart
            names.add(chart)
        items.append(item)
        print("LIGHT", form, slot, [(s["layer"], s["triangles"]) for s in sections], len(v))
    return items, names


def main(folder, out, bare=""):
    folder, out = Path(folder), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    man = json.loads((folder / "resident.json").read_text())
    stature = man["motion"]["stature"]
    solid, hair, eyes = surfaces(folder, man, stature)
    flat, girdle = shown(solid, stature, bare == "bare")
    items, names = [], set()
    for form in FORMS:
        own, charts = write(out, form, flat, girdle, hair, eyes, 1.46 + stature)
        items += own
        names |= charts
    for name in names:
        small(folder, out, name, 1)
    left = {k: man[k] for k in ("version", "origin", "yaw", "motion")}
    (out / "resident.json").write_text(json.dumps(left | {"light": True, "items": items}))


main(*sys.argv[sys.argv.index("--") + 1 :])
