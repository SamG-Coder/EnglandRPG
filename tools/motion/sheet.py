"""Sheets of a movement from the motion studio: pictures with the bones of a
chosen part of the body, the way its joints have gone and will go, and the
angles of its joints (docs/engineering/motion-studio.md).

Usage: python tools/motion/sheet.py FOLDER [--section legs] [--who 0]
           [--stage STAGE.json] [--acts NAME ...] [--csv]

FOLDER is what a list with "trace" has left: pictures, trace.json and trace.bin.
Sections are legs, right-leg, left-leg, arms, right-arm, left-arm, trunk, head
and all. It writes FOLDER/sheet-ACT-SECTION.jpg, and prints the numbers. Thigh,
trunk and head count from the upright, forward is plus. A sole with its toes up
is plus. The bands behind the curves are the level walk of
docs/engineering/gait.md.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

INK, SOFT, LINE, PAPER = (24, 24, 27), (96, 96, 104), (222, 222, 226), (250, 250, 250)
RIGHT, LEFT, MIDDLE = (37, 125, 224), (235, 104, 52), (120, 86, 214)
BONES = {
    'trunk': [('pelvis', 'waist'), ('waist', 'chest'), ('chest', 'neck'), ('right hip', 'left hip'), ('right shoulder', 'left shoulder')],
    'head': [('neck', 'head'), ('head', 'crown')],
}
for side in ('right', 'left'):
    BONES[f'{side}-leg'] = [(f'{side} {a}', f'{side} {b}') for a, b in (
        ('hip', 'knee'), ('knee', 'ankle'), ('ankle', 'heel'), ('heel', 'ball'), ('ball', 'toe'), ('ankle', 'ball'))]
    BONES[f'{side}-arm'] = [(f'{side} {a}', f'{side} {b}') for a, b in (
        ('shoulder', 'elbow'), ('elbow', 'wrist'), ('wrist', 'knuckles'))]
SECTIONS = {**{k: [k] for k in BONES}, 'legs': ['right-leg', 'left-leg'], 'arms': ['right-arm', 'left-arm'], 'all': list(BONES)}
TRAILS = {'leg': ('hip', 'knee', 'ankle', 'toe'), 'arm': ('elbow', 'wrist')}
ANGLES = {'leg': ('thigh', 'knee', 'sole'), 'arm': ('upper arm', 'elbow')}
# Walking on level ground, a value at every tenth of a stride from the heel on.
LEVEL = {'thigh': [24, 21, 12, 1, -10, -20, -12, 6, 20, 25], 'knee': [5, 18, 18, 11, 6, 11, 36, 61, 53, 17],
         'sole': [19, 1, -3, -3, -5, -27, -65, -65, -34, 9]}


def turned(q, v):
    """The vector v turned by each of the quaternions x, y, z, w."""
    u, w = q[..., :3], q[..., 3:]
    t = 2.*np.cross(u, np.broadcast_to(v, u.shape))
    return v+w*t+np.cross(u, t)


class Trace:
    def __init__(self, folder, who=0, stage=None):
        head = json.loads((folder/'trace.json').read_text(encoding="utf8"))
        rows = np.fromfile(folder/'trace.bin', '<f4').reshape(head['count'], -1)
        self.hz, self.pictures, joints = head['hz'], head['pictures'], head['joints']
        self.lens = rows[:, :7]
        at = 7
        for k, marks in enumerate(head['marks']):
            n = 3*len(marks)
            if k == who:
                names = [name for name, _ in marks]
                self.at = dict(zip(names, rows[:, at:at+n].reshape(len(rows), -1, 3).transpose(1, 0, 2)))
                self.turn = rows[:, at+n:at+n+4*joints].reshape(len(rows), joints, 4)
                self.joint = dict(marks)
            at += n+4*joints
        self.time = np.arange(len(rows))/self.hz
        self.land = None
        if stage:
            site = json.loads(stage.read_text(encoding='utf8'))['site']
            w, h = site['shape']
            self.land = np.array(site['height_mm']).reshape(h, w)*.001, np.array(site['lower']), site['pitch']
        self.angles = self.bend()

    def ground(self, p):
        """How high the stage is below these points."""
        if self.land is None:
            return np.zeros(len(p))
        z, low, pitch = self.land
        q = np.clip((p[:, :2]-low)/pitch, 0., np.array(z.shape[::-1])-1.001)
        x, y = q.astype(int).T
        a, b = (q % 1.).T
        return (z[y, x]*(1.-a)+z[y, x+1]*a)*(1.-b)+(z[y+1, x]*(1.-a)+z[y+1, x+1]*a)*b

    def bend(self):
        """The angles of the joints, seen from the side that he faces."""
        front = turned(self.turn[:, 0], np.array([0., -1., 0.]))
        front[:, 2] = 0.
        front /= np.linalg.norm(front, axis=1, keepdims=True)

        def lean(name):
            up = turned(self.turn[:, self.joint[name]], np.array([0., 0., 1.]))
            return np.degrees(np.arctan2(np.einsum('ij,ij->i', up, front), up[:, 2]))

        def between(a, b):
            return (a-b+180.) % 360.-180.

        out = {name: lean(name) for name in ('pelvis', 'chest', 'head')}
        for side in ('right', 'left'):
            thigh, shin, upper, fore = (-lean(f'{side} {n}') for n in ('hip', 'knee', 'shoulder', 'elbow'))
            out[f'{side} thigh'], out[f'{side} knee'] = thigh, between(thigh, shin)
            out[f'{side} sole'] = -lean(f'{side} ankle')
            out[f'{side} upper arm'], out[f'{side} elbow'] = upper, between(fore, upper)
        return out

    def seen(self, i, p, size):
        """Where these points are in picture i."""
        eye, way, fov = self.lens[i, :3], self.lens[i, 3:6], self.lens[i, 6]
        right = np.cross(way, (0., 0., 1.))
        right /= np.linalg.norm(right)
        up, d = np.cross(right, way), np.tan(np.radians(fov)/2.)
        q = p-eye
        z = np.maximum(q@way, 1e-3)
        w, h = size
        return np.stack([w/2.*(1.+q@right/z/d), h/2.-w/2.*(q@up/z/d)], -1)

    def soles(self, side):
        """How far the lowest point of a boot is above the ground."""
        marks = (self.at[f'{side} {n}'] for n in ('heel', 'ball', 'toe'))
        return np.min([p[:, 2]-self.ground(p) for p in marks], 0)

    def landings(self, side, a, b):
        """When this boot comes down for a new step."""
        up = self.soles(side)
        out, high = [], 0.
        for i in range(max(a, 1), min(b, len(up))):
            high = max(high, up[i])
            if up[i] < .012:
                if high > .03:
                    out.append(i)
                high = 0.
        return out


def font(size):
    return ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf', size)


def ink(part):
    return RIGHT if part.startswith('right') else LEFT if part.startswith('left') else MIDDLE


def drawn(trace, picture, i, parts):
    """The bones of these parts over a picture, and their joints' ways."""
    big = 2
    layer = Image.new('RGBA', (picture.width*big, picture.height*big))
    pen = ImageDraw.Draw(layer)
    size = layer.size

    def bones(part, colour, wide):
        for a, b in BONES[part]:
            p = trace.seen(i, np.stack([trace.at[a][i], trace.at[b][i]]), size)
            pen.line([tuple(q) for q in p], fill=colour, width=wide*big)

    for part in BONES:
        if part not in parts:
            bones(part, (255, 255, 255, 120), 1)
    reach = int(.45*trace.hz)
    span = np.arange(max(i-reach, 0), min(i+reach+1, len(trace.time)))
    for part in sorted(parts, key=lambda it: it.startswith('right')):
        colour = ink(part)
        side, _, kind = part.partition('-')
        names = [f'{side} {n}' for n in TRAILS[kind]] if kind else ['neck' if part == 'trunk' else 'crown']
        for name in names:
            p = trace.seen(i, trace.at[name][span], size)
            for own, light in ((span <= i, 235), (span >= i, 110)):
                if own.sum() > 1:
                    pen.line([tuple(q) for q in p[own]], fill=(*colour, light), width=2*big, joint='curve')
        bones(part, (*colour, 255), 4)
        for name in {n for pair in BONES[part] for n in pair}:
            x, y = trace.seen(i, trace.at[name][i][None], size)[0]
            r = 4*big
            pen.ellipse((x-r, y-r, x+r, y+r), fill=(255, 255, 255, 255), outline=(*colour, 255), width=big)
    layer = layer.resize(picture.size, Image.LANCZOS)
    return Image.alpha_composite(picture.convert('RGBA'), layer).convert('RGB')


def graph(trace, title, curves, span, marks, landed, size, band=None):
    """Angles over time. Thin upright lines are the pictures."""
    w, h = size
    out = Image.new('RGB', (w, h), PAPER)
    pen = ImageDraw.Draw(out)
    left, top, right, low = 46, 30, w-12, h-14
    a, b = span
    t = trace.time[a:b]
    values = np.concatenate([y[a:b] for _, y, _ in curves]+([np.array(band)] if band else []))
    lo, hi = np.floor(values.min()/20.)*20., np.ceil(values.max()/20.)*20.
    hi = max(hi, lo+40.)

    def px(s):
        return left+(s-t[0])/(t[-1]-t[0])*(right-left)

    def py(v):
        return low-(v-lo)/(hi-lo)*(low-top)

    pen.text((left, 6), title, INK, font(15))
    if band:
        # The level walk, stride for stride from each landing of the right boot.
        for i, j in zip(landed, landed[1:]):
            s = np.linspace(0., 1., 41)
            y = np.interp(s*10., np.arange(11), band+band[:1])
            x = px(trace.time[i]+s*(trace.time[j]-trace.time[i]))
            keep = (x >= left) & (x <= right)
            if keep.sum() > 1:
                x, y = x[keep], y[keep]
                over, under = ([(p, py(np.clip(v+o, lo, hi))) for p, v in zip(x, y)] for o in (4., -4.))
                pen.polygon(over+under[::-1], fill=(222, 229, 238))
    for v in np.arange(lo, hi+1., 20. if hi-lo <= 120. else 40.):
        pen.line((left, py(v), right, py(v)), fill=(150, 150, 156) if v == 0. else LINE)
        pen.text((left-8, py(v)), f'{v:.0f}', SOFT, font(12), anchor='rm')
    for i in marks:
        pen.line((px(trace.time[i]), top, px(trace.time[i]), low), fill=(205, 205, 210))
    for _, y, colour in curves:
        pen.line([(px(s), py(v)) for s, v in zip(t, y[a:b])], fill=colour, width=2, joint='curve')
    x = right
    for name, _, colour in reversed(curves):
        x -= pen.textlength(name, font(13))
        pen.text((x, 7), name, INK, font(13))
        pen.line((x-20, 16, x-6, 16), fill=colour, width=3)
        x -= 34
    return out


def tell(trace, act, a, b):
    """The numbers of a movement."""
    at, q = trace.at['pelvis'][a:b], trace.angles
    speed = np.linalg.norm(np.diff(at[:, :2], axis=0), axis=1).sum()/((b-a-1)/trace.hz)
    lines = [f'{act}: {speed:.2f} m/s']
    down = sorted((i, side) for side in ('right', 'left') for i in trace.landings(side, a, b))
    if len(down) > 2:
        beat = np.diff([i for i, _ in down]).mean()/trace.hz
        lines[0] += f', {60./beat:.0f} steps a minute of {speed*beat:.2f} m'
    lines.append(', '.join(f'{k} {q[k][a:b].min():.0f} to {q[k][a:b].max():.0f}' for k in (
        'pelvis', 'chest', 'head', 'right thigh', 'right knee', 'left knee', 'right sole')))
    if down:
        lines.append('knee as a boot comes down: '+' '.join(f'{q[f"{side} knee"][i]:.0f}' for i, side in down))
    low = min(trace.soles(s)[a:b].min() for s in ('right', 'left'))
    lines.append(f'the lowest point of a boot is {1000.*low:.0f} mm over the ground')
    hips = at[:, 2]-trace.ground(at)
    lines.append(f'hips {hips.min():.3f} to {hips.max():.3f} m over the ground')
    jolts = {k: np.abs(np.diff(q[k][a:b], 2)).max()*trace.hz**2/1000. for k in ('pelvis', 'chest', 'right knee', 'left knee')}
    lines.append('hardest jolts in thousand degrees a second a second: '+', '.join(f'{k} {v:.0f}' for k, v in jolts.items()))
    print('\n   '.join(lines))


def sheet(trace, folder, act, section, cut):
    parts = SECTIONS[section]
    names = sorted(n for n in trace.pictures if n.partition('~')[0] == act)
    at = [trace.pictures[n] for n in names]
    pictures = []
    for name, i in zip(names, at):
        pic = drawn(trace, Image.open(folder/f'{name}.png').convert('RGB'), i, parts)
        w = int(pic.height*cut)
        pictures.append(pic.crop(((pic.width-w)//2, 0, (pic.width+w)//2, pic.height)))
    cols, wide = min(len(pictures), 8), 300
    high = round(wide*pictures[0].height/pictures[0].width)
    rows = -(-len(pictures)//cols)
    margin = int(.5*trace.hz)
    a, b = max(at[0]-margin, 0), min(at[-1]+margin, len(trace.time))
    kinds = [k for k in ('leg', 'arm') if any(p.endswith(k) for p in parts)]
    q, landed = trace.angles, trace.landings('right', a-trace.hz, b+trace.hz)
    per = 3 if kinds else 1
    size = wide*cols//per, 210
    graphs = []
    for kind in kinds:
        for angle in ANGLES[kind]:
            own = [side for side in ('left', 'right') if f'{side}-{kind}' in parts]
            curves = [(side, q[f'{side} {angle}'], ink(side)) for side in own]
            graphs.append(graph(trace, f'{angle.capitalize()}, degrees', curves, (a, b), at, landed, size, LEVEL.get(angle)))
    if not kinds or section == 'all':
        curves = [('hips', q['pelvis'], (150, 150, 156)), ('chest', q['chest'], MIDDLE), ('head', q['head'], (27, 150, 110))]
        graphs.append(graph(trace, 'Lean forward, degrees', curves, (a, b), at, [], size))
    out = Image.new('RGB', (wide*cols, 40+rows*high+-(-len(graphs)//per)*size[1]), PAPER)
    pen = ImageDraw.Draw(out)
    pen.text((12, 8), f'{act}, {section}', INK, font(20))
    for k, pic in enumerate(pictures):
        x, y = wide*(k % cols), 40+high*(k//cols)
        out.paste(pic.resize((wide, high), Image.LANCZOS), (x, y))
        pen.text((x+8, y+4), f'{(at[k]-at[0])/trace.hz:.2f} s', (255, 255, 255), font(15), stroke_width=2, stroke_fill=INK)
    for k, g in enumerate(graphs):
        out.paste(g, (size[0]*(k % per), 40+rows*high+size[1]*(k//per)))
    out.save(folder/f'sheet-{act}-{section}.jpg', quality=90)
    return at[0], at[-1]+1


def main():
    p = argparse.ArgumentParser()
    p.add_argument('folder', type=Path)
    p.add_argument('--section', default='legs', choices=SECTIONS)
    p.add_argument('--who', type=int, default=0)
    p.add_argument('--stage', type=Path)
    p.add_argument('--acts', nargs='*')
    p.add_argument('--cut', type=float, default=.8, help='breadth of a picture against its height')
    p.add_argument('--csv', action='store_true', help='write trace.csv with every angle and place as well')
    o = p.parse_args()
    trace = Trace(o.folder, o.who, o.stage)
    order = sorted(trace.pictures, key=trace.pictures.get)
    for act in o.acts or dict.fromkeys(n.partition('~')[0] for n in order):
        tell(trace, act, *sheet(trace, o.folder, act, o.section, o.cut))
    if o.csv:
        names = ['seconds', *trace.angles, *(f'{n} {a}' for n in trace.at for a in 'xyz')]
        rows = np.column_stack([trace.time, *trace.angles.values(), *trace.at.values()])
        np.savetxt(o.folder/'trace.csv', rows, '%.4f', ',', header=','.join(names), comments='')


if __name__ == '__main__':
    main()
