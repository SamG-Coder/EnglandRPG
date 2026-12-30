"""What people do on the stage of the motion studio, one act after another, as
a list that the game plays (docs/engineering/motion-studio.md).

Usage: python tools/motion/acts.py LAYOUT.json ACT [ACT ...] > LIST.json

An act is a name with what it needs, like `slope-20-up`, `slope-20-down-run`,
`level`, `level-run`, `across-20`, `broken`, `steps-up`, `steps-down`, `pool`,
`turn`, `about-20-down`, `stop`, `start`, `back`, `strafe-left`, `draw`,
`guard`, `parry`, `swing-right`, `swing-left`, `swing-over`, `swing-under`, `click`, `fists`, `fall`.
`hit-right` and the like is the swing at a man who stands near enough, and
`combo:24` four clicks one after the other at him.
Everything is done with the keys and the mouse of the player. Whatever comes
after a colon is the number of pictures in the sheet, as in `level:12`.
"""
import json
import math
import sys
from pathlib import Path

# From his right side, so that he goes from left to right before the green.
SIDE = dict(man=0, **{'from': [-4.3, 0., 1.15]}, at=.90, fov=38.)
FRONT = dict(man=0, **{'from': [0., -4.3, 1.25]}, at=.90, fov=38.)
STRIDE = dict(walk=1.1, run=.75)
OTHER = 'york-peter-drax'
SWORD = dict(kind='castile', count=1, worn=.6)
# The whole bodies are kept in one of so many pictures, for strain.py.
BODIES = 4
# How far the mouse goes in counts, right and up, and in how many seconds.
SWINGS = dict(right=([260, 40], .35), left=([-160, 30], .3), over=([30, 420], .55), under=([40, -240], .4), click=([4, -6], .06))
# When he clicks in a row of them, in seconds.
ROW = [.1, .55, 1., 1.45]


class Stage:
    def __init__(self, layout):
        self.rows = {row['name']: row for row in layout['rows']}
        self.run, self.steps = 6., []

    def shots(self, name, count, seconds, after=0.):
        self.steps.append(dict(pictures=[[f'{name}~{i:02}', round(after+i*seconds/count, 4)] for i in range(count)]))

    def go(self, name, start, at, end, pace, count, lens=SIDE, y=0., seconds=None):
        """He sets out at one place, and from another one on he is taken."""
        toward = 100. if end > start else -100.
        self.steps += [{'stand': [[start, y], [start+toward, y]]}, {'lens': lens}, {'wait': .5}]
        after = 0.
        if pace == 'run':
            # He slows down before each place that he runs to.
            far = abs(at-start)
            after = far/4.+.5 if far > 2. else (far/2.)**.5
        else:
            self.steps.append({pace: [at, y]})
        self.shots(name, count, seconds or STRIDE[pace], after)
        self.steps += [{pace: [end, y]}, {'wait': .4}]

    def held(self, name, keys, count, seconds, lens=SIDE, before=.0, x=0., look=100.):
        self.steps += [{'stand': [[x, 0.], [x+look, 0.]]}, {'lens': lens}, {'wait': .6}]
        if before:
            self.steps.append({'hold': [keys, before]})
        self.shots(name, count, seconds)
        self.steps += [{'hold': [keys, seconds]}, {'wait': .8}]

    def act(self, text):
        name, _, count = text.partition(':')
        count = int(count or 8)
        words = name.split('-')
        pace = 'run' if words[-1] == 'run' else 'walk'
        kind, rest = words[0], words[1:]
        if kind == 'level':
            self.go(name, -8., -3., 7., pace, count)
        elif kind == 'slope':
            a, b = self.rows[f'slope-{rest[0]}']['at']
            on = 2.2
            if rest[1] == 'up':
                self.go(name, a-2.5, a+on, b, pace, count)
            else:
                self.go(name, b-self.run-1.2, b-self.run+on, b+2.2, pace, count)
        elif kind == 'about':
            # He goes that way over the bank, and in the middle of it back again.
            a, b = self.rows[f'slope-{rest[0]}']['at']
            x, way = a+3.2, 1. if rest[1] == 'up' else -1.
            z = 3.2*math.tan(math.radians(float(rest[0])))
            lens = dict(eye=[x, -4.6, z+1.25], to=[x, 0., z+.75], fov=50.)
            self.steps += [{'stand': [[x-way*1.1, 0.], [x+way*100., 0.]]}, {'lens': lens}, {'wait': .5}, {'hold': ['W', .75]}]
            self.shots(name, count, 1.6)
            self.steps += [{'hold': ['S', 1.6]}, {'wait': .8}]
        elif kind in ('across', 'broken'):
            row = self.rows['-'.join(words[:2]) if kind == 'across' else kind]
            a, b = row['at']
            self.go(name, a-1.5, a+2.2, b+1., pace, count)
        elif kind == 'steps':
            row = self.rows['steps']
            a, b = row['at']
            long = row['tread']*row['count']
            if rest[0] == 'up':
                self.go(name, a-1.8, a+.1, a+long+.8, pace, count, seconds=1.6)
            else:
                self.go(name, b-long-1.4, b-long-.2, b+1., pace, count, seconds=1.6)
        elif kind == 'pool':
            a, b = self.rows['pool']['at']
            # The lens stays over the water, which he looks up at from the bottom.
            high = dict(SIDE, **{'from': [-4.6, 0., 3.4]}, at=1.5, fov=46.)
            self.go(name, a-1.5, a+1.5, b+.8, pace, count, lens=high, seconds=9.)
        elif kind == 'stop':
            self.held(name, 'W', count, 1.4, before=1.2)
        elif kind == 'start':
            self.held(name, 'W^' if pace == 'run' else 'W', count, 1.2)
        elif kind == 'back':
            self.held(name, 'S', count, 1.1, before=1.)
        elif kind == 'strafe':
            self.held(name, 'D' if rest[:1] == ['right'] else 'A', count, 1.1, FRONT, before=.8)
        elif kind == 'turn':
            # He sets out the other way than he stands.
            self.steps += [{'stand': [[0., 0.], [100., 0.]]}, {'lens': SIDE}, {'look': [-100., 1., 1.5]}, {'wait': .3}]
            self.shots(name, count, 1.2)
            self.steps += [{'hold': ['W', 1.2]}, {'wait': .5}]
        elif kind in ('draw', 'guard', 'parry', 'swing', 'click', 'hit', 'combo', 'fists', 'fall'):
            self.fight(name, kind, rest, count)
        else:
            raise SystemExit(f'no act {name!r}')

    def fight(self, name, kind, rest, count):
        """He stands before the other man, sword in hand or with his fists."""
        armed = kind != 'fists'
        near = 1.5 if kind in ('hit', 'combo') else 2.4
        if kind == 'click':
            rest = ['click']
        self.steps += [{'state': {'man': {'sword': SWORD if armed else None, 'drawn': False}}},
                       {'stand': [[0., 0.], [3., 0.]]}, {'bring': [OTHER, [near, 0.], [0., 0.]]},
                       {'lens': dict(SIDE, **{'from': [-4.6, .6, 1.2]}, fov=42.)}, {'wait': .6}]
        if kind == 'draw':
            self.shots(name, count, 1.8)
            self.steps += [{'press': 'Z'}, {'wait': 2.}]
        else:
            # On guard he keeps his front to the other man.
            self.steps += [{'press': 'Z'}, {'wait': 2.}, {'press': 'Q'}, {'wait': .8}]
            if kind == 'guard':
                self.shots(name, count, 2.4)
                self.steps += [{'hold': ['W', .4]}, {'hold': ['S', .5]}, {'hold': ['A', .5]}, {'hold': ['D', .5]}, {'wait': .6}]
            elif kind == 'parry':
                self.shots(name, count, 1.4)
                self.steps += [{'play': dict(seconds=1., guard=True)}, {'wait': .6}]
            elif kind == 'combo':
                self.shots(name, count, 2.4)
                self.steps += [{'play': dict(seconds=2.2, strokes=[[at, .06, [4., -6.]] for at in ROW])}, {'wait': .8}]
            elif kind == 'fall':
                # It is the other one who falls, and gets up again: `--who 1`.
                # He may turn as he falls, so the lens keeps its place.
                self.steps += [{'lens': dict(eye=[2.6, -4.6, 1.5], to=[2.6, 0., .7], fov=50.)}, {'wait': .3}]
                self.shots(name, count, 9.)
                self.steps += [{'fell': [OTHER, False]}, {'wait': 9.2}]
            else:
                way = SWINGS[rest[0]] if armed else ([120, 30], .2)
                self.shots(name, count, 1.6)
                self.steps += [{'wait': .1}, {'strike': list(way)}, {'wait': 1.4}]
        self.steps += [{'press': 'Z'}, {'wait': 1.6}, {'bring': [OTHER, [-11., -6.], [0., -6.]]}]


def main(layout, *names):
    stage = Stage(json.loads(Path(layout).read_text(encoding='utf8')))
    for name in names:
        stage.act(name)
    print(json.dumps(dict(hz=60, trace=2, bodies=BODIES, steps=[{'hour': 12.5}, {'state': {'man': {'sword': None}}}, {'bring': [OTHER, [-11., -6.], [0., -6.]]}, *stage.steps])))


if __name__ == '__main__':
    main(*sys.argv[1:])
