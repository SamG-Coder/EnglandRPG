"""Real hair for the light men who are looked at from a step away.

python tools/people/strands.py FULL_MAN OUT.npz

A light man keeps 6000 strands, each as broad as ten hairs, which look like wire at
the distance of a talk. The full men have 50,000 to 70,000 hairs of 0.11 mm on the
head, up to 20,000 in a beard and 2000 in the brows. This takes them off a full man
into a small file: for each hair where it grows on the map that all heads share, and
its bends from there. `grown` plants them on another head.

Lengths are millimetres on the Village axes over the sole of the first resident.
"""

import sys

import heads
import men
import numpy as np
from makehuman import Near
from scipy.interpolate import LinearNDInterpolator
from scipy.ndimage import minimum_filter
from scipy.spatial import cKDTree

RINGS = 7  # places along each hair in the file
KINDS = "head", "beard", "brow", "down"
MIDDLE = np.array((0.0, -15.0, 1615.0))  # of a head


def kinds(root, size):
    """What each hair belongs to, by where it grows and how long it is."""
    x, y, z = abs(root[:, 0]), root[:, 1], root[:, 2]
    head = (z > 1545) & ((y > -20) | (z > 1618) | ((x > 52) & (y > -66) & (z > 1566))) & (size > 3)
    beard = men.bearded(root) & (size > 0.7)
    brow = (size < 22) & (size > 2.5) & (y < -60) & (z > 1606) & (z < 1645) & (x < 60) & (x > 3)
    out = np.full(len(root), 3)
    out[head], out[beard & ~head], out[brow & ~beard] = 0, 1, 2
    return out


def taken(folder, out):
    """The hairs of a full man in a file."""
    _, forms = heads.woman(folder)
    body = forms[0]
    skin = np.unique(body.skin)
    skin = skin[body.mapped[skin] & (body.p[skin, 2] > 1430)]
    near = cKDTree(body.p[skin])
    mapped = np.flatnonzero(body.mapped)
    rows, columns = (np.full(len(body.p), np.nan) for _ in range(2))
    rows[mapped], columns[mapped] = body.at()
    parts = []
    for t in body.hair:
        lo, hi = heads.hairs(t)
        root = body.p[lo]
        size = np.linalg.norm(root - body.p[hi], axis=1)
        kind = kinds(root, size)
        use = np.flatnonzero((kind < 3) & (root[:, 2] > 1440))
        lo, hi, kind = lo[use], hi[use], kind[use]
        count = (hi - lo + 1) // 3
        bends = np.zeros((len(use), RINGS, 3), "f4")
        for n in np.unique(count):
            k = np.flatnonzero(count == n)
            ring = body.p[lo[k][:, None] + np.arange(3 * n)].reshape(len(k), n, 3, 3).mean(2)
            at = np.linspace(0, n - 1, RINGS)
            i = np.minimum(at.astype(int), max(n - 2, 0))
            share = (at - i)[None, :, None]
            bends[k] = ring[:, i] + share * (ring[:, np.minimum(i + 1, n - 1)] - ring[:, i])
        first = body.p[lo[:, None] + np.arange(3)]
        wide = np.linalg.norm(first - first.mean(1, keepdims=True), axis=2).mean(1)
        parts.append((kind, bends, wide, body.v[lo, 8:11]))
    kind, bends, wide, colour = (np.concatenate(k) for k in zip(*parts, strict=True))
    far, beside = near.query(bends[:, 0], workers=4)
    own = skin[beside]
    np.savez_compressed(
        out, kind=kind.astype("u1"), place=np.column_stack((rows[own], columns[own])).astype("f4"), skin=body.p[own].astype("f4"),
        root=bends[:, 0].astype("f4"), bends=np.round((bends - bends[:, :1]) / 0.005).clip(-32000, 32000).astype("i2"), wide=wide.astype("f4"), colour=colour.astype("f4"),
    )
    print(folder, {k: int((kind == i).sum()) for i, k in enumerate(KINDS[:3])}, f"at most {far.max():.1f} mm off the skin")


class Donor:
    """The hairs of one kind from a file, in random order."""

    def __init__(self, path, kind, count, seed=1):
        with np.load(path) as f:
            own = np.flatnonzero(f["kind"] == KINDS.index(kind))
            own = np.random.default_rng(seed).permutation(own)[: count or None]
            self.place, self.skin, self.root = (f[k][own].astype(float) for k in ("place", "skin", "root"))
            self.bends = self.root[:, None] + 0.005 * f["bends"][own].astype(float)
            self.wide, self.colour = f["wide"][own].astype(float), f["colour"][own].astype(float)
            self.whole = int((f["kind"] == KINDS.index(kind)).sum())

    def some(self, keep):
        for name in ("place", "skin", "root", "bends", "wide", "colour"):
            setattr(self, name, getattr(self, name)[keep])
        return self

    @property
    def size(self):
        return np.linalg.norm(self.bends[:, -1] - self.bends[:, 0], axis=1)


def moved(donor, body):
    """The hairs on the same places of another head, with their roots on its skin."""
    here = LinearNDInterpolator(np.column_stack(body.at()), body.p[body.mapped])(donor.place)
    shift = here - donor.skin
    # The map ends at the crown. There a hair goes as those around it do.
    good = np.isfinite(shift[:, 0]) & (np.linalg.norm(donor.root - donor.skin, axis=1) < 3.0) & (np.linalg.norm(shift, axis=1) < 30)
    if not good.all():
        far, beside = cKDTree(donor.root[good]).query(donor.root[~good], 24, workers=4)
        weight = 1.0 / (far + 2.0) ** 2
        shift[~good] = (shift[good][beside] * weight[..., None]).sum(1) / weight.sum(1, keepdims=True)
    line = donor.bends + shift[:, None]
    near = Near(body.p, body.skin)
    f, w, _ = near(line[:, 0], None, 5)
    foot = (w[..., None] * body.p[near.t[f]]).sum(1)
    n = (w[..., None] * near.n[near.t[f]]).sum(1)
    n *= np.sign(((foot - MIDDLE) * n).sum(1).mean())
    line += (foot - line[:, 0] - 0.12 * n)[:, None]
    # No hair goes through the skin: what lies below it comes up beside its root.
    for k in range(1, RINGS):
        deep = ((line[:, k] - foot) * n).sum(1)
        line[:, k] += np.clip(0.25 + 0.02 * k - deep, 0, 1.5)[:, None] * n * (np.linalg.norm(line[:, k] - foot, axis=1) < 9)[:, None]
    return line


def reach(folder, man, body, slots=("coif", "hat")):
    """How far a cloth on the head lies from its middle, by degrees down and round."""
    a = np.linspace(0, 1, 9)
    share = np.array([(1 - x - y, x, y) for x in a for y in a if x + y <= 1.0001])
    out = np.full((181, 360), np.inf)
    for item in man["items"]:
        if item["slot"] in slots and bool(item.get("far")) == body.far:
            cloth = heads.Body(folder, item, body.stature)
            row, column, far = seen(np.einsum("sk,fkj->fsj", share, cloth.p[cloth.t]).reshape(-1, 3))
            np.minimum.at(out, (row, column), far)
    return minimum_filter(out, (3, 3), mode=("nearest", "wrap"))


def seen(p):
    p = p - MIDDLE
    far = np.linalg.norm(p, axis=-1)
    row = np.degrees(np.arccos(np.clip(p[..., 2] / np.maximum(far, 1e-9), -1, 1))).astype(int)
    return row, (np.degrees(np.arctan2(p[..., 1], p[..., 0])) + 180).astype(int) % 360, far


def under(line, cloth):
    """Hairs that begin below a cloth are gone, and the others stay inside of it."""
    row, column, far = seen(line)
    edge = cloth[row, column]
    keep = ~(np.isfinite(edge[:, 0]) & (far[:, 0] < edge[:, 0] + 1.0))
    room = np.minimum(1.0, np.where(np.isfinite(edge), (edge - 1.6) / far, 1.0))
    room = np.minimum.accumulate(np.where(far > 60, room, 1.0), axis=1)
    return MIDDLE + room[..., None] * (line - MIDDLE), keep


def receding(root, much):
    """The hairs at the front that a line of hair so many millimetres higher has lost."""
    front = root[:, 1] < -30
    bins = np.linspace(-80, 80, 17)
    low = np.array([np.quantile(root[front & (abs(root[:, 0] - b) < 7), 2], 0.03) if (front & (abs(root[:, 0] - b) < 7)).sum() > 30 else np.nan for b in bins])
    ok = np.isfinite(low)
    base = np.interp(root[:, 0], bins[ok], low[ok])
    deep = much * (0.45 + 0.75 * np.exp(-(((abs(root[:, 0]) - 46) / 17) ** 2)))
    return front & (root[:, 2] - base < deep * np.random.default_rng(5).uniform(0.7, 1.2, len(root)))


def browed(line, r, up=0.0, thin=1.0, tilt=0.0, arch=0.0, gap=0.0, long=1.0, scar=0.0):
    """Brows of another form: `up` millimetres higher, as thick as this share, their outer
    ends `tilt` degrees higher, `arch` millimetres more of a bow, `gap` farther from the
    middle and as long as this share. `scar` is the breadth of a gap through the left one."""
    root = line[:, 0]
    side = np.sign(root[:, 0])
    x = abs(root[:, 0])
    bins = np.linspace(6, 60, 19)
    middle = np.array([np.median(root[abs(x - b) < 4, 2]) if (abs(x - b) < 4).sum() > 8 else np.nan for b in bins])
    ok = np.isfinite(middle)
    axis = np.interp(x, bins[ok], middle[ok])
    first, last = np.quantile(x, 0.02), np.quantile(x, 0.98)
    s = np.clip((x - first) / (last - first), 0, 1)
    new_x = first + gap + (x - first) * long
    z = axis + (root[:, 2] - axis) * thin + up + np.tan(np.radians(tilt)) * (x - (first + last) / 2) + arch * (np.sin(np.pi * np.clip(s * 1.05, 0, 1)) ** 1.5 - 0.45)
    shift = np.column_stack((side * new_x - root[:, 0], 0 * x, z - root[:, 2]))
    keep = np.ones(len(line), bool)
    if scar:
        keep = ~((side > 0) & (abs(x - 0.35 * (root[:, 2] - axis) - (first + 0.62 * (last - first))) < scar * r.uniform(0.35, 0.65, len(x))))
    return line + shift[:, None], keep


def laid(line, body):
    """Hairs whose roots were moved, on the skin again."""
    near = Near(body.p, body.skin)
    f, w, _ = near(line[:, 0], None, 5)
    foot = (w[..., None] * body.p[near.t[f]]).sum(1)
    return line + (foot - line[:, 0])[:, None]


def cut_round(line, rim):
    """Hair cut off along a line round the head: `rim` holds heights by how far back."""
    high = np.interp(line[..., 1], *rim)
    under_ = line[..., 2] < high
    first = np.where(under_.any(1), under_.argmax(1), RINGS)
    ends = np.clip(first - 0.5, 0, RINGS - 1)
    at = np.linspace(0, 1, RINGS)[None] * ends[:, None]
    return again(line, at), ends > 0.6


def again(line, at):
    """Places along hairs at these numbers of their bends."""
    i = np.minimum(at.astype(int), line.shape[1] - 2)
    row = np.arange(len(line))[:, None]
    return line[row, i] + (at - i)[..., None] * (line[row, i + 1] - line[row, i])


def tubes(line, wide, colour, pieces, like, start):
    """Corners and faces of hairs as tubes with three sides that end thin."""
    n = pieces + 1
    line = again(line, np.tile(np.linspace(0, RINGS - 1, n), (len(line), 1)))
    way = np.gradient(line, axis=1)
    way /= np.maximum(np.linalg.norm(way, axis=2, keepdims=True), 1e-9)
    side = np.cross(way, np.where(abs(way[..., 2:]) < 0.9, (0, 0, 1.0), (1.0, 0, 0)))
    side /= np.maximum(np.linalg.norm(side, axis=2, keepdims=True), 1e-9)
    other = np.cross(way, side)
    a = 2 * np.pi * np.arange(3) / 3
    out = np.cos(a)[:, None] * side[:, :, None] + np.sin(a)[:, None] * other[:, :, None]
    thin = np.interp(np.linspace(0, 1, n), (0, 0.6, 1), (1.0, 0.92, 0.45))
    p = line[:, :, None] + (wide[:, None] * thin)[..., None, None] * out
    v = np.tile(like, (p.shape[0] * n * 3, 1))
    v[:, 4:7] = out.reshape(-1, 3)
    v[:, 8:11] = np.repeat(colour, 3 * n, 0)
    tube = (3 * np.arange(pieces)[:, None] + np.array((0, 1, 3, 3, 1, 4, 1, 2, 4, 4, 2, 5, 2, 0, 5, 5, 0, 3))).reshape(-1)
    t = (start + 3 * n * np.arange(len(line))[:, None] + tube).reshape(-1, 3)
    return p.reshape(-1, 3), v, t.astype("<u4")


def shaded(body, roots, colour, much, wide=2.6):
    """Skin takes a little of the colour of the hair that grows out of it."""
    own = np.flatnonzero(body.mapped)
    if not len(roots):
        return
    count = cKDTree(roots).query_ball_point(body.p[own], wide, return_length=True, workers=4)
    share = much * np.clip(count / max(np.quantile(count[count > 0], 0.7), 1), 0, 1)
    old = body.v[own, 8:11]
    # The map below keeps its light, so the colour can only be a share of what is there.
    tone = np.array(colour) / max(np.max(colour), 1e-3)
    body.v[own, 8:11] = old * (1 - share[:, None] * (1 - 0.45 * tone))


#: How many hairs of each kind the two forms have, in how many pieces, and how much
#: broader each is for those that are left out.
NEAR = {"head": (34_000, 6, 1.35), "beard": (13_000, 3, 1.12), "brow": (2200, 3, 1.05)}
FAR = {"head": (2600, 3, 6.0), "beard": (700, 2, 4.0), "brow": (240, 2, 2.6)}


def split(folder, copies=3, thin=0.56, apart=0.42, brows=1.45):
    """Each strand of a woman's hair as several finer ones beside each other, so that her
    plaits and her parting keep their form. Her brows get softer in the same way."""
    man, forms = heads.woman(folder)
    r = np.random.default_rng(3)
    for body in forms:
        if body.far:
            continue
        lo, hi = heads.hairs(body.hair[-1])
        root, size = body.p[lo], np.linalg.norm(body.p[lo] - body.p[hi], axis=1)
        kind = kinds(root, size)
        lash = (size < 22) & (root[:, 1] < -60) & (root[:, 2] < 1613) & (kind != KINDS.index("brow"))
        hair = body.hair[-1]
        faces = {n: None for n in np.unique(hi - lo + 1)}
        for which, many, small, wide, light in ((np.flatnonzero(~lash & (kind != 2)), copies, thin, apart, 1.0), (np.flatnonzero(kind == 2), 3, 0.62, 0.75, brows)):
            for n in faces:
                k = which[(hi - lo + 1)[which] == n]
                if not len(k):
                    continue
                own = lo[k][:, None] + np.arange(n)
                w = body.p[own].reshape(len(k), -1, 3, 3)
                middle = w.mean(2, keepdims=True)
                rings = w.shape[1]
                tube = (3 * np.arange(rings - 1)[:, None] + np.array((0, 1, 3, 3, 1, 4, 1, 2, 4, 4, 2, 5, 2, 0, 5, 5, 0, 3))).reshape(-1)
                colour = body.v[own, 8:11] * light
                p, v, t = [body.p], [body.v], [body.t]
                count = len(body.v)
                for copy in range(many):
                    # The first takes the place of the old one.
                    off = r.normal(0, wide, (len(k), 1, 1, 3)) + r.normal(0, 0.25 * wide, (len(k), rings, 1, 3))
                    new = (middle + off * (1.0 if copy else 0.35) + small * (w - middle)).reshape(len(k), n, 3)
                    if copy == 0:
                        body.p[own] = new
                        body.v[own, 8:11] = np.clip(colour * r.uniform(0.8, 1.2, (len(k), 1, 1)), 0, 1)
                        continue
                    more = body.v[own].copy()
                    more[..., 8:11] = np.clip(colour * r.uniform(0.75, 1.3, (len(k), 1, 1)), 0, 1)
                    p.append(new.reshape(-1, 3))
                    v.append(more.reshape(-1, 16))
                    t.append((count + n * np.arange(len(k))[:, None] + tube).reshape(-1, 3))
                    count += n * len(k)
                body.changed(np.concatenate(p), np.concatenate(v), np.concatenate(t).astype(hair.dtype))
        body.save()
    heads.told(folder, man)


def planted(folder, plan, store):
    """Takes the hair of a light man away and gives him that of `plan`: for each kind
    the donor and what is known of it."""
    man, forms = heads.woman(folder)
    for body in forms:
        lo, hi = heads.hairs(body.hair[-1])
        root, size = body.p[lo], np.linalg.norm(body.p[lo] - body.p[hi], axis=1)
        kind = kinds(root, size)
        like = np.median(body.v[np.unique(body.hair[-1])], axis=0)
        # Of the coarse ones only the lashes stay, and what no donor has been named for.
        x, y, z = abs(root[:, 0]), root[:, 1], root[:, 2]
        lash = (size < 22) & (y < -60) & (z > 1580) & (z < 1613) & (x < 60) & (kind != KINDS.index("brow"))
        named = np.isin(kind, [KINDS.index(k) for k in plan])
        men.kept(body, ~lash & (named | (kind == 3)), lo, hi)
        cloth = reach(folder, man, body)
        for name, known in plan.items():
            count, pieces, broad = (FAR if body.far else NEAR)[name]
            known = dict(known)
            share = known.pop("share", 1.0)
            donor = Donor(store / f"{known.pop('of')}.npz", name, 0)
            keep = known.pop("keep", None)
            if keep is not None:
                donor.some(keep(donor.root, donor.size))
            if "receding" in known:
                donor.some(~receding(donor.root, known["receding"]))
            donor.some(slice(0, int(count * share)))
            line = moved(donor, body)
            if "cut" in known:
                line = line[:, :1] + known["cut"] * (line - line[:, :1])
            ok = np.ones(len(line), bool)
            if name == "head":
                line, ok = under(line, cloth)
                if "rim" in known:
                    line, whole = cut_round(line, known["rim"])
                    ok &= whole
            if name == "brow" and "shape" in known:
                line, ok = browed(line, np.random.default_rng(2), **known["shape"])
                line = laid(line, body)
            line, wide = line[ok], donor.wide[ok] * broad * known.get("wide", 1.0)
            r = np.random.default_rng(7)
            tone = donor.colour[ok] / np.median(donor.colour, axis=0)
            tone = np.clip(tone.mean(1, keepdims=True), 0.45, 1.9)
            colour = tone * np.array(known["colour"])
            grey = r.random(len(line)) < known.get("grey", 0.0)
            colour[grey] = np.array((0.40, 0.38, 0.34)) * r.uniform(0.75, 1.2, (grey.sum(), 1))
            p, v, t = tubes(line, wide, np.clip(colour, 0.003, 0.9), pieces, like, len(body.v))
            body.changed(np.concatenate((body.p, p)), np.concatenate((body.v, v.astype(body.v.dtype))), np.concatenate((body.t, t)))
            shaded(body, line[:, 0], known["colour"], known.get("shade", {"head": 0.55, "beard": 0.42, "brow": 0.26}[name]))
        body.save()
    heads.told(folder, man)


if __name__ == "__main__":
    taken(*sys.argv[1:])
