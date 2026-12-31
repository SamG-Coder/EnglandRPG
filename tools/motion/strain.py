"""Warns when a body or its clothes deform strangely in the motion studio
(docs/engineering/motion-studio.md).

Usage: python tools/motion/strain.py FOLDER [--who 0] [--most 24] [--keep]

FOLDER is what a list with "trace" and "bodies" has left. The skin and the
clothes are cut into patches of a few centimetres, and each one is compared
with how it was fitted:

stretched   it is drawn out much longer than it was
squeezed    it is pushed together to a small part of its breadth
thin        the limb between it and the other side has lost its thickness
swollen     or has far more of it than before
folded      it is bent in itself, as at a sharp crease or a ledge
inside out  it faces the other way than the bones below it
sags        in the middle of a limb it is not where the bone there would hold it
jumps       it leaves the place on its bones from one picture to the next
comes out   another part of his skin lies in the same place and faces the same
            way, so that it comes through from inside, as at a pinched pit
turned over single faces of the skin show their inner side, as at a sharp ledge

Fingers, eyes and mouth are too small for that and are left out, and so is what
something else covers. It prints a warning for each place with the act, the time
and the worst value, and writes them to FOLDER/strain.json. Of each act that it
warns of it draws FOLDER/strain-ACT.jpg: the worst kept picture, and beside it
the same one with every patch that is near its limit (yellow) or far beyond it
(red). It ends with 1 if it warns. The bodies take much room and go afterwards
unless --keep says otherwise.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from sheet import Trace

# How large a patch is, in metres, and how many corners it needs.
PATCH = .026
LEAST = 8
# So many corners tell how a patch lies, even if it has far more of them.
ENOUGH = 24
# From here on a patch is strange: the first one for skin and whatever lies
# close to it, the second one for cloth that hangs by itself. A thigh that swings
# fast draws the skin beside it along with 2 m/s, and that is no jump yet.
LIMITS = {
    'stretched': (2.4, 2.8),
    'squeezed': (.11, .06),
    'thin': (.55, None),
    'swollen': (1.8, None),
    'folded': (.60, None),
    'inside out': (110., None),
    'sags': (.08, None),
    'jumps': (2.4, 4.),
    'comes out': (.12, None),
    'turned over': (.12, None),
}
LOW = ('squeezed', 'thin')
UNITS = {
    'stretched': '{:.2f} times as long', 'squeezed': '{:.2f} of its breadth', 'thin': '{:.2f} of its thickness',
    'swollen': '{:.2f} times as thick', 'folded': 'bent in itself by {:.0%} of its size',
    'inside out': 'turned by {:.0f} degrees against its bones', 'sags': '{:.2f} m beside its bone', 'jumps': '{:.1f} m/s beside its bones',
    'comes out': 'another skin in {:.0%} of it', 'turned over': '{:.0%} of its faces show their inner side',
}
# Two places of the skin that are so far apart on the fitted man and so near to
# each other now lie in the same place. Skin that only touches faces the other way.
APART = .035
THROUGH = .003
ALIKE = .35

# The edge of a hem is a patch too, one or two millimetres wide. How much
# broader such a strip becomes says nothing about the cloth. In metres.
STRIP = .0018
# So many patches side by side make a place. Fewer are no more than a stray
# corner or two.
TOGETHER = 3
# A patch belongs to a finger or to the face if more of it than this does.
SMALL = .1
# Whatever lies so far outside of a patch covers it.
COVERS = .03
# Where skin has to go round a sharp corner it is drawn out and folds, and still
# looks right. There only a stretch beyond another limit counts. Each place says
# how far it is from the middle of him and how far below his shoulder joint. The
# fitted skin joins arm and trunk 20 cm below the shoulder, which is too low, so
# the few faces in the pit of a raised arm have the longest way of all.
SPOTS = {
    'the pit of an arm': ((.13, .26), (.08, .25), 12.),
    'the point of an elbow': ((.18, .32), (.25, .37), 3.6),
    'the front of a shoulder': ((.10, .26), (-.07, .08), 3.6),
}
# Between two joints a limb goes with its bone. How high the upper and the lower
# end of each one are on a man of whom the shoulder joint is where the last line
# says, and what that grows by when he is so much taller. In metres.
BONES = {'upper arm': ((1.409, .956), (1.111, .674)), 'forearm': ((1.111, .674), (.854, .478)),
         'thigh': ((.876, .696), (.486, .414)), 'shin': ((.486, .414), (.090, .060))}
SHOULDER = BONES['upper arm'][0]
# That part of the way from the upper end to the lower one is its middle.
MIDDLE = (.58, .80)
JOINTS = ['hips', 'waist', 'chest', 'neck', 'head']
LIMB = ['shoulder', 'upper arm', 'forearm', 'hand', 'thigh', 'shin', 'foot', 'toes']
BODY = [*JOINTS, *(f'right {n}' for n in LIMB), *(f'left {n}' for n in LIMB)]


def joint_name(j):
    if j < len(BODY):
        return BODY[j]
    if j < len(BODY)+30:
        return ('right' if j < len(BODY)+15 else 'left')+' fingers'
    return 'face'


def turned(q, v):
    """The vectors v turned by the quaternions x, y, z, w."""
    u, w = q[..., :3], q[..., 3:]
    t = 2.*np.cross(u, v)
    return v+w*t+np.cross(u, t)


def total(group, values, count):
    """The sum of the rows of each group."""
    flat = values.reshape(len(values), -1)
    out = np.stack([np.bincount(group, flat[:, k], count) for k in range(flat.shape[1])], 1)
    return out.reshape(count, *values.shape[1:])


class Patches:
    """The surfaces of one man in pieces of a few centimetres, as fitted."""

    def __init__(self, rest, faces, joints, pieces):
        normal = np.zeros_like(rest)
        a, b, c = (rest[faces[:, k]] for k in range(3))
        flat = np.cross(b-a, c-a)
        for k in range(3):
            normal += np.stack([np.bincount(faces[:, k], flat[:, x], len(rest)) for x in range(3)], 1)
        normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-12)
        piece = np.concatenate([np.full(p['corners'], k) for k, p in enumerate(pieces)])
        cell = np.floor(rest/PATCH).astype(np.int64)
        # The two sides of a fold or of a thin garment are two patches.
        side = np.abs(normal).argmax(1)*2+(np.take_along_axis(normal, np.abs(normal).argmax(1)[:, None], 1)[:, 0] > 0.)
        key = np.stack([piece, side, *cell.T], 1)
        _, own, count = np.unique(key, axis=0, return_inverse=True, return_counts=True)
        own = own.reshape(-1)
        good = count >= LEAST
        number = np.where(good, np.cumsum(good)-1, -1)
        own = number[own]
        # Of each patch every so manieth corner.
        order = np.argsort(own, kind='stable')
        turn = np.empty(len(own), int)
        turn[order] = np.arange(len(own))-np.searchsorted(own[order], own[order])
        many = np.bincount(own+1, minlength=2)[own+1]
        self.keep = np.flatnonzero((own >= 0) & (turn % np.maximum(many//ENOUGH, 1) == 0))
        self.own = own[self.keep]
        self.count = n = int(good.sum())
        self.size = np.bincount(self.own, minlength=n).astype(float)
        p = rest[self.keep]
        self.middle = total(self.own, p, n)/self.size[:, None]
        self.normal = total(self.own, normal[self.keep], n)
        self.normal /= np.maximum(np.linalg.norm(self.normal, axis=1, keepdims=True), 1e-9)
        self.piece = np.zeros(n, int)
        self.piece[self.own] = piece[self.keep]
        votes = np.zeros((n, 64))
        np.add.at(votes, (self.own, np.minimum(joints[self.keep], 63)), 1.)
        self.joint = votes.argmax(1)
        self.small = votes[:, len(BODY):].sum(1) > SMALL*self.size
        # The lining of the mouth goes with the lips next to it.
        face = np.flatnonzero(votes[:, len(BODY)+30:].any(1))
        if len(face):
            self.small |= cKDTree(self.middle[face]).query(self.middle)[0] < 1.5*PATCH
        # Two ways along the surface, and where each corner lies on them.
        aside = np.where(np.abs(self.normal[:, 2:]) < .8, [[0., 0., 1.]], [[1., 0., 0.]])
        u = np.cross(aside, self.normal)
        u /= np.linalg.norm(u, axis=1, keepdims=True)
        self.along = np.stack([u, np.cross(self.normal, u)], 1)
        off = p-self.middle[self.own]
        self.flat = np.einsum('nij,nj->ni', self.along[self.own], off)
        square = total(self.own, self.flat[:, :, None]*self.flat[:, None, :], n)
        self.undo = np.linalg.inv(square+1e-9*np.eye(2))
        self.spread = np.sqrt(np.trace(square, axis1=1, axis2=2)/self.size)
        self.rough = self.leaves(off, total(self.own, off[:, :, None]*self.flat[:, None, :], n)@self.undo)
        self.breadth = np.sqrt(np.linalg.eigvalsh(square)[:, 0]/self.size)
        self.strip = self.breadth < STRIP
        self.other, self.thick = self.opposite()
        pairs = cKDTree(self.middle).query_pairs(1.8*PATCH, output_type='ndarray')
        a, b = pairs[self.piece[pairs[:, 0]] == self.piece[pairs[:, 1]]].T
        self.beside = coo_matrix((np.ones(len(a)), (a, b)), (n, n)).tocsr()

    def leaves(self, off, form):
        """How far the corners are from a flat patch, against its size."""
        rest = off-np.einsum('nij,nj->ni', form[self.own], self.flat)
        return np.sqrt(total(self.own, (rest**2).sum(1, keepdims=True), self.count)[:, 0]/self.size)/self.spread

    def opposite(self):
        """The patch on the other side of the same limb, and how far it is."""
        other, thick = np.full(self.count, -1), np.zeros(self.count)
        for piece in np.unique(self.piece):
            ids = np.flatnonzero(self.piece == piece)
            for part in np.array_split(ids, max(len(ids)//400, 1)):
                away = self.middle[ids][None]-self.middle[part][:, None]
                deep = -np.einsum('abk,ak->ab', away, self.normal[part])
                beside = np.linalg.norm(away+deep[..., None]*self.normal[part][:, None], axis=2)
                facing = self.normal[part]@self.normal[ids].T
                fits = (deep > .03) & (deep < .24) & (beside < .5*PATCH) & (facing < -.6)
                deep = np.where(fits, deep, np.inf)
                k = deep.argmin(1)
                found = np.isfinite(deep[np.arange(len(part)), k])
                other[part[found]], thick[part[found]] = ids[k[found]], np.linalg.norm(away[np.arange(len(part)), k], axis=1)[found]
        return other, thick

    def within(self, shoulder, spot):
        """Which of them lie there."""
        aside, below = np.abs(self.middle[:, 0]), shoulder-self.middle[:, 2]
        (a, b), (c, d), _ = spot
        return (aside > a) & (aside < b) & (below > c) & (below < d)

    def between(self, shoulder):
        """Which of them lie on the middle of a limb."""
        taller = (shoulder-SHOULDER[0])/SHOULDER[1]
        out = np.zeros(self.count, bool)
        for name, ends in BONES.items():
            top, low = (a+b*taller for a, b in ends)
            down = (top-self.middle[:, 2])/(top-low)
            own = np.isin(self.joint, [BODY.index(f'{side} {name}') for side in ('right', 'left')])
            out |= own & (down > MIDDLE[0]) & (down < MIDDLE[1])
        return out

    def under(self):
        """Which other piece lies over a patch, one row for each of them."""
        out = np.zeros((self.piece.max()+1, self.count), bool)
        for k in range(len(out)):
            over = np.flatnonzero(self.piece == k)
            own = np.flatnonzero(self.piece != k)
            for part in np.array_split(own, max(len(own)//400, 1)):
                away = self.middle[over][None]-self.middle[part][:, None]
                high = np.einsum('abk,ak->ab', away, self.normal[part])
                beside = np.linalg.norm(away-high[..., None]*self.normal[part][:, None], axis=2)
                out[k, part] = ((high > .001) & (high < COVERS) & (beside < PATCH)).any(1)
        return out

    def posed(self, corners, bones):
        """What each measure is for each patch in this picture."""
        p = corners[self.keep]
        middle = total(self.own, p, self.count)/self.size[:, None]
        off = p-middle[self.own]
        form = total(self.own, off[:, :, None]*self.flat[:, None, :], self.count)@self.undo
        folded = self.leaves(off, form)-self.rough
        a, b = form[:, :, 0], form[:, :, 1]
        aa, bb, ab = (a*a).sum(1), (b*b).sum(1), (a*b).sum(1)
        half, root = (aa+bb)/2., np.sqrt(((aa-bb)/2.)**2+ab**2)
        long, short = np.sqrt(half+root), np.sqrt(np.maximum(half-root, 0.))
        normal = np.cross(a, b)
        normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-9)
        own = bones[self.joint]
        bone = turned(own[:, :4], self.normal)
        # Where it is beside the place that its main bone alone would give it.
        off = turned(own[:, :4]*[-1., -1., -1., 1.], middle-own[:, 4:])-self.middle
        against = np.degrees(np.arccos(np.clip((normal*bone).sum(1), -1., 1.)))
        thick = np.ones(self.count)
        has = self.other >= 0
        thick[has] = np.linalg.norm(middle[self.other[has]]-middle[has], axis=1)/self.thick[has]
        return dict(middle=middle, normal=normal, stretched=long, squeezed=short, thin=thick, swollen=thick,
                    folded=folded, beside=off, sags=np.linalg.norm(off, axis=1), **{'inside out': against})


class Skin:
    """All his corners, for what a patch is too coarse for."""

    def __init__(self, figure, patches):
        kinds = np.concatenate([np.full(p['corners'], not p['cloth'] and 'balls' not in p['name']) for p in figure.pieces])
        self.rest, self.count = figure.rest, patches.count
        self.faces = figure.faces[kinds[figure.faces].all(1)]
        self.joints = figure.joints
        # The patch next to each corner and to each face.
        tree = cKDTree(patches.middle)
        self.own = np.where(kinds, tree.query(self.rest)[1], -1)
        self.skin = np.flatnonzero(kinds)
        self.of_face = self.own[self.faces[:, 0]]
        self.has = np.maximum(np.bincount(self.own[self.skin], minlength=self.count), 1)
        self.shows = np.maximum(np.bincount(self.of_face, minlength=self.count), 1)
        # Ears and toes are finer than a patch and always have a little of it.
        self.stood = np.zeros((2, self.count))
        self.stood = np.stack(self.posed(self.rest))

    def across(self, p):
        a, b, c = (p[self.faces[:, k]] for k in range(3))
        return np.cross(b-a, c-a)

    def posed(self, corners):
        """How much more of each patch than on the fitted man another skin lies in, and which share of its
        faces is turned over against the patch that it lies in."""
        flat = self.across(corners)
        normal = np.zeros_like(self.rest)
        for k in range(3):
            normal += np.stack([np.bincount(self.faces[:, k], flat[:, x], len(self.rest)) for x in range(3)], 1)
        normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-12)
        near = cKDTree(corners[self.skin]).query_pairs(THROUGH, output_type='ndarray')
        a, b = self.skin[near[:, 0]], self.skin[near[:, 1]]
        apart = np.linalg.norm(self.rest[a]-self.rest[b], axis=1) > APART
        alike = (normal[a]*normal[b]).sum(1) > ALIKE
        both = np.unique(np.concatenate([a[apart & alike], b[apart & alike]]))
        mean = total(self.of_face, flat, self.count)
        turned_over = (flat*mean[self.of_face]).sum(1) < 0.
        now = (np.bincount(self.own[both], minlength=self.count)/self.has,
               np.bincount(self.of_face[turned_over], minlength=self.count)/self.shows)
        return [np.maximum(a-b, 0.) for a, b in zip(now, self.stood)]


class Figure:
    """The bodies that a list has kept."""

    def __init__(self, folder, who):
        head = json.loads((folder/'figure.json').read_text(encoding="utf8"))
        self.steps, self.rows, men = head['steps'], head['rows'], head['men']
        rest = np.memmap(folder/'figure-rest.bin', np.uint8, 'r')
        at = 0
        for k, man in enumerate(men):
            n, f = man['corners'], man['faces']
            if k == who:
                self.rest = np.frombuffer(rest[at:at+12*n].tobytes(), '<f4').reshape(-1, 3).astype(float)
                self.faces = np.frombuffer(rest[at+12*n:at+12*(n+f)].tobytes(), '<u4').reshape(-1, 3).astype(np.int64)
                self.joints = np.frombuffer(rest[at+12*(n+f):at+12*(n+f)+n].tobytes(), np.uint8)
                self.pieces, self.shoulder, self.who = man['pieces'], man['shoulder'], k
                self.first = sum(m['corners'] for m in men[:k])
            at += 13*n+12*f
        whole = sum(m['corners'] for m in men)
        self.data = np.memmap(folder/'figure.bin', '<i2', 'r', shape=(len(self.rows), whole, 3))
        # For each man where his feet are, the way he faces, and then the turn
        # of each of his joints and where it has moved its own zero.
        bones = np.fromfile(folder/'figure-bones.bin', '<f4').reshape(len(self.rows), len(men), -1)[:, who]
        self.feet, self.faces_to = bones[:, :3], bones[:, 3:7]
        self.bones = bones[:, 7:].reshape(len(bones), head['joints'], 7).astype(float)

    def corners(self, i):
        """Where they are in the space of his own bones."""
        return self.data[i, self.first:self.first+len(self.rest)]/self.steps

    def world(self, i, p):
        return turned(self.faces_to[i], p)+self.feet[i]

    def shows(self, i):
        """Which pieces one sees of him in this picture."""
        wears = self.rows[i]['wears'][self.who]
        return np.array([not wears >> 31 & 1 and wears & p['item'] == p['item'] and not wears & p['under'] for p in self.pieces])


def place_name(patches, ids):
    """Where on the body this is, and on which piece."""
    joints = np.bincount(patches.joint[ids])
    j = int(joints.argmax())
    n = patches.normal[ids].mean(0)
    k = int(np.abs(n[:2]).argmax())
    side = ('left' if n[0] > 0. else 'right') if k == 0 else ('back' if n[1] > 0. else 'front')
    return f'{joint_name(j)}, {side}, {patches.middle[ids, 2].mean():.2f} m up'


def groups(patches, ids):
    """Those that lie side by side belong together."""
    if not len(ids):
        return []
    _, part = connected_components(patches.beside[ids][:, ids], directed=False)
    return [ids[part == k] for k in range(part.max()+1)]


def heat(folder, trace, figure, patches, act, i, much, path):
    """A picture, and beside it the same with every patch that is near its
    limit or beyond it. Those on his other side are small."""
    name = next(n for n, k in trace.pictures.items() if k == figure.rows[i]['picture'] and n.partition('~')[0] == act)
    raw = Image.open(folder/f'{name}.png').convert('RGB')
    pic = raw.copy()
    pen = ImageDraw.Draw(pic, 'RGBA')
    now = patches.posed(figure.corners(i), figure.bones[i])
    k = figure.rows[i]['picture']
    at = trace.seen(k, figure.world(i, now['middle']), pic.size)
    to = trace.lens[k, :3]-figure.world(i, now['middle'])
    front = (turned(figure.faces_to[i], now['normal'])*to).sum(1) > 0.
    for m in np.argsort(much):
        if much[m] < .7:
            continue
        x, y = at[m]
        r = 4 if front[m] else 2
        colour = (255, int(220*np.clip(2.-much[m], 0., 1.)), 0, 235 if front[m] else 110)
        pen.ellipse((x-r, y-r, x+r, y+r), fill=colour)
    both = Image.new('RGB', (2*raw.width, raw.height))
    both.paste(raw)
    both.paste(pic, (raw.width, 0))
    both.save(path, quality=92)


def beyond(kind, value, limit):
    """How far a value is beyond its limit, one at the limit itself."""
    return limit/np.maximum(value, 1e-3) if kind in LOW else value/limit


def look(folder, who=0):
    """All warnings of one man, the worst ones first, his patches, how far
    beyond its limit each one is at the worst, of each act the kept picture with
    most of them, and how far his skin is drawn out at each of the SPOTS."""
    head = json.loads((folder/'trace.json').read_text(encoding="utf8"))
    figure = Figure(folder, who)
    patches = Patches(figure.rest, figure.faces, figure.joints, figure.pieces)
    skin = Skin(figure, patches)
    cloth = np.array([p['cloth'] for p in figure.pieces])[patches.piece]
    # The balls are stuck on, and what is small moves by itself.
    ball = np.array(['balls' in p['name'] for p in figure.pieces])[patches.piece]
    counts = ~ball & ~patches.small
    under = patches.under()
    between = patches.between(figure.shoulder)
    spots = {name: (patches.within(figure.shoulder, spot), spot[2]) for name, spot in SPOTS.items()}
    kept = set(head['pictures'].values())
    acts = act_spans(head)
    found, before, worst, shows, drawn = {}, None, {}, {}, {}
    # The thickness of a limb means nothing if the skin across from here is at
    # one of these spots.
    across = np.any([own for own, _ in spots.values()], 0)[patches.other] | (patches.other < 0)
    for i, row in enumerate(figure.rows):
        k = row['picture']
        act = next((name for name, a, b in acts if a <= k <= b), None)
        if act is None:
            before = None
            continue
        now = patches.posed(figure.corners(i), figure.bones[i])
        worn = figure.shows(i)
        shown = worn[patches.piece] & counts & ~under[worn].any(0)
        here = np.zeros(patches.count)
        off = now['beside']
        now['jumps'] = np.zeros(patches.count)
        # Between two acts he is set down somewhere else.
        if before is not None and act == before[2] and k-before[0] <= .2*head['hz']:
            now['jumps'] = np.linalg.norm(off-before[1], axis=1)*head['hz']/max(k-before[0], 1)
        before = k, off, act
        now['comes out'], now['turned over'] = skin.posed(figure.corners(i))
        for kind, (close, loose) in LIMITS.items():
            limit = np.where(cloth, np.nan if loose is None else loose, close)
            much = np.nan_to_num(beyond(kind, now[kind], limit))
            if kind in ('thin', 'swollen'):
                much[across] = 0.
            if kind in ('stretched', 'squeezed', 'folded'):
                much[patches.strip] = 0.
            if kind == 'sags':
                much[~between] = 0.
            much[~shown] = 0.
            for name, (own, most) in spots.items():
                much[own] = now[kind][own]/most*(shown & ~patches.strip)[own] if kind == 'stretched' else 0.
                if kind == 'stretched':
                    drawn[name] = max(drawn.get(name, 0.), now[kind][own & shown & ~patches.strip].max(initial=0.))
            top = worst.setdefault((act, kind), np.zeros(patches.count))
            np.maximum(top, much, out=top)
            np.maximum(here, much, out=here)
            for own in groups(patches, np.flatnonzero(much > 1.)):
                if len(own) < TOGETHER:
                    continue
                k0 = own[much[own].argmax()]
                name = act, kind, figure.pieces[patches.piece[k0]]['name'].split(' | ')[1], place_name(patches, own).rsplit(',', 1)[0]
                it = found.setdefault(name, dict(act=act, kind=kind, much=0., pictures=[], piece=name[2]))
                it['pictures'].append(k)
                if much[own].max() > it['much']:
                    it.update(much=float(much[own].max()), value=float(now[kind][k0]), picture=k, where=place_name(patches, own),
                              patches=len(own), at=figure.world(i, now['middle'][own]).round(4).tolist())
        if k in kept and (here > 1.).sum() > (shows[act][1] > 1.).sum() if act in shows else k in kept:
            shows[act] = i, here
    order = sorted(found.values(), key=lambda it: -it['much'])
    for it in order:
        it['seconds'] = (it['picture']-next(a for name, a, _ in acts if name == it['act']))/head['hz']
        it['lasts'] = len(it['pictures'])
    return order, patches, worst, figure, shows, drawn


def act_spans(head):
    """From the first to the last picture of each act that is kept."""
    spans = {}
    for name, i in head['pictures'].items():
        act = name.partition('~')[0]
        a, b = spans.get(act, (i, i))
        spans[act] = min(a, i), max(b, i)
    return [(name, a, b) for name, (a, b) in sorted(spans.items(), key=lambda it: it[1])]


def tell(warnings, most):
    for it in warnings[:most]:
        print(f"WARNING {it['act']} at {it['seconds']:.2f} s: {it['piece']}, {it['where']}: {it['kind']}, "
              f"{UNITS[it['kind']].format(it['value'])} ({it['patches']} patches, {it['lasts']} pictures)")
    if len(warnings) > most:
        print(f'and {len(warnings)-most} more')
    if not warnings:
        print('Nothing deforms strangely.')


def main():
    p = argparse.ArgumentParser()
    p.add_argument('folder', type=Path)
    p.add_argument('--who', type=int, default=0)
    p.add_argument('--most', type=int, default=24)
    p.add_argument('--keep', action='store_true', help='leave figure.bin there')
    o = p.parse_args()
    warnings, patches, _, figure, shows, drawn = look(o.folder, o.who)
    tell(warnings, o.most)
    print('allowed: '+', '.join(f'{name} drawn out {much:.1f} times' for name, much in drawn.items()))
    (o.folder/'strain.json').write_text(json.dumps(dict(who=o.who, warnings=warnings)), encoding="utf8")
    trace = Trace(o.folder, o.who)
    for act in {it['act'] for it in warnings} & set(shows):
        i, much = shows[act]
        heat(o.folder, trace, figure, patches, act, i, much, o.folder/f'strain-{act}.jpg')
    if not o.keep:
        del figure
        for name in ('figure.bin', 'figure-bones.bin', 'figure-rest.bin'):
            (o.folder/name).unlink()
    sys.exit(bool(warnings))


if __name__ == '__main__':
    main()
