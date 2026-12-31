"""Draws a man whom the engine has kept for the motion studio without a stage
(src/people/cloth/audit/studio.rs), so that strain.py can judge him, and tells
what he touches.

Usage: python tools/motion/bench.py FOLDER ACTS [--from DEGREES] [--up DEGREES]
           [--at right-elbow] [--wide .9] [--things THINGS.json] [--pictures 8]

ACTS are names with their seconds, as "opens:0-1.5,bites:4.4-10.3". The lens looks
from so many degrees to the left of the way he faces and from so far above.
THINGS.json names boxes, {"bottle": [[x, y, z], [x, y, z]]}, or {"round": [x, y],
"wide": radius, "from": z, "to": z} in the metres of the room, and the bench says
of each how near his skin comes to it, when and with which part. Something that he
holds is {"wide": radius, "from": x, "to": x, "moves": [FILE, which]}, a cylinder
along its own X, and FILE has where it is in every recorded picture: a list of
things, each a matrix of 16 numbers by its columns.
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from sheet import Trace
from strain import Figure, joint_name, turned

SIZE = 960, 720
FOV = 40.
# The colours of his skin and of what stands about, blue first.
SKIN, THING, BACK = np.array([150., 175., 225.]), (120, 150, 90), (92, 104, 88)


def lens(figure, trace, i, o):
    """Where the eye is and the way it looks in picture i."""
    k = figure.rows[i]['picture']
    ahead = turned(figure.faces_to[i], np.array([0., -1., 0.]))
    turn, up = np.arctan2(ahead[1], ahead[0])+np.radians(o.from_), np.radians(o.up)
    off = np.array([np.cos(turn)*np.cos(up), np.sin(turn)*np.cos(up), np.sin(up)])
    at = np.mean([trace.at[name][k] for name in o.at.replace('-', ' ').split(',')], 0)
    return at+off*o.wide/np.tan(np.radians(FOV)/2.)/2., -off


def draws(trace, k, p, faces, things):
    """The far faces first and the near ones over them."""
    pic = np.empty((SIZE[1], SIZE[0], 3), np.uint8)
    pic[:] = BACK
    at = trace.seen(k, p, SIZE)
    a, b, c = (p[faces[:, j]] for j in range(3))
    n = np.cross(b-a, c-a)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    to = trace.lens[k, :3]-(a+b+c)/3.
    far = np.linalg.norm(to, axis=1)
    front = (n*to).sum(1)/far
    flat = at[faces]
    inside = ((flat > -50.) & (flat < np.array(SIZE)+50.)).all((1, 2))
    order = np.flatnonzero(inside)
    order = order[np.argsort(-far[order])]
    light = np.clip(.42+.45*np.abs(front)+.25*n[:, 2], .15, 1.15)
    # The inner side of his skin is red.
    tone = np.where(front[:, None] > 0., SKIN, [40., 40., 235.])*light[:, None]
    corners = np.round(flat*16.).astype(np.int32)
    boxes = [(np.linalg.norm(trace.lens[k, :3]-mid), hull, name) for name, mid, hull in things]
    boxes.sort(key=lambda it: -it[0])
    for f in order:
        while boxes and boxes[0][0] > far[f]:
            box(pic, trace, k, boxes.pop(0))
        cv2.fillConvexPoly(pic, corners[f], np.minimum(tone[f], 255.).tolist(), cv2.LINE_AA, 4)
    for it in boxes:
        box(pic, trace, k, it)
    return pic


def box(pic, trace, k, it):
    _, points, name = it
    at = trace.seen(k, points, SIZE).astype(np.float32)
    hull = cv2.convexHull(at).round().astype(np.int32)
    if np.abs(hull).max() < 20000:
        cv2.fillConvexPoly(pic, hull, THING, cv2.LINE_AA)
        cv2.polylines(pic, [hull], True, (40, 50, 30), 1, cv2.LINE_AA)


class Thing:
    def __init__(self, name, form, folder=Path()):
        self.name = name
        self.round = isinstance(form, dict)
        self.moves = None
        if self.round:
            self.mid, self.wide, self.low, self.high = np.array(form.get('round', [0., 0.])), form['wide'], form['from'], form['to']
            if 'moves' in form:
                file, which = form['moves']
                every = np.array(json.loads((folder/file).read_text(encoding="utf8")))
                # Its X is the axis of the cylinder, which is Z here.
                self.moves = every[:, which].reshape(-1, 4, 4).transpose(0, 2, 1)[:, :3][:, :, [1, 2, 0, 3]]
        else:
            self.a, self.b = np.array(form, float)

    def off(self, p, k=0):
        """How far the points are outside of it in recorded picture k, below zero inside."""
        if self.moves is not None:
            m = self.moves[k]
            p = (p-m[:, 3])@m[:, :3]
        if self.round:
            side = np.linalg.norm(p[:, :2]-self.mid, axis=1)-self.wide
            q = np.stack([side, np.maximum(self.low-p[:, 2], p[:, 2]-self.high)], 1)
        else:
            q = np.maximum(self.a-p, p-self.b)
        return np.linalg.norm(np.maximum(q, 0.), axis=1)+np.minimum(q.max(1), 0.)

    def points(self, k=0):
        if self.round:
            t = np.linspace(0., 2.*np.pi, 24, endpoint=False)
            ring = self.mid+self.wide*np.stack([np.cos(t), np.sin(t)], 1)
            all_ = np.concatenate([np.c_[ring, np.full(24, z)] for z in (self.low, self.high)])
            return all_ if self.moves is None else all_@self.moves[k][:, :3].T+self.moves[k][:, 3]
        return np.array([[x, y, z] for x in (self.a[0], self.b[0]) for y in (self.a[1], self.b[1]) for z in (self.a[2], self.b[2])])


def main():
    p = argparse.ArgumentParser()
    p.add_argument('folder', type=Path)
    p.add_argument('acts')
    p.add_argument('--from', dest='from_', type=float, default=-120.)
    p.add_argument('--up', type=float, default=20.)
    p.add_argument('--at', default='right-shoulder')
    p.add_argument('--wide', type=float, default=.9)
    p.add_argument('--things', type=Path)
    p.add_argument('--pictures', type=int, default=8)
    o = p.parse_args()
    figure, trace = Figure(o.folder, 0), Trace(o.folder)
    head = json.loads((o.folder/'trace.json').read_text(encoding="utf8"))
    rows = np.fromfile(o.folder/'trace.bin', '<f4').reshape(head['count'], -1)
    things = [Thing(*it, o.folder) for it in json.loads(o.things.read_text(encoding="utf8")).items()] if o.things else []
    seconds = np.array([row['picture'] for row in figure.rows])/head['hz']
    pictures, near = {}, {it.name: [] for it in things}
    for i in range(len(figure.rows)):
        world = figure.world(i, figure.corners(i))
        for it in things:
            off = it.off(world, figure.rows[i]['picture'])
            k = int(off.argmin())
            near[it.name].append((off[k], seconds[i], joint_name(figure.joints[k]), int((off < 0.).sum())))
    for part in o.acts.split(','):
        name, _, span = part.partition(':')
        a, b = map(float, span.split('-'))
        own = np.flatnonzero((seconds >= a) & (seconds <= b))
        for n, i in enumerate(own[np.linspace(0, len(own)-1, min(o.pictures, len(own))).round().astype(int)]):
            k = figure.rows[i]['picture']
            eye, way = lens(figure, trace, i, o)
            rows[k, :7] = trace.lens[k] = [*eye, *way, FOV]
            shown = [(it.name, it.points(k).mean(0), it.points(k)) for it in things]
            pic = draws(trace, k, figure.world(i, figure.corners(i)), figure.faces, shown)
            cv2.imwrite(str(o.folder/f'{name}~{n:02d}.png'), pic)
            pictures[f'{name}~{n:02d}'] = int(k)
    head['pictures'] = pictures
    rows.tofile(o.folder/'trace.bin')
    (o.folder/'trace.json').write_text(json.dumps(head), encoding="utf8")
    for name, all_ in near.items():
        off, at, part, inside = min(all_)
        also = sum(it[0] < .01 for it in all_)
        print(f'{name}: {1e3*off:.0f} mm at {at:.2f} s, {part}, {inside} corners inside; nearer than 10 mm in {also} of {len(all_)} pictures')


if __name__ == '__main__':
    main()
