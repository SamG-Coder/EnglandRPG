"""The roads of the carriers on the way north, for the game: assets/life/north-routes.json.

    python tools/highlands/north_routes.py FOLDER YORK.json CASTLE.json

FOLDER is that of north_scene.py. Simon Tait drives from before Bootham Bar to the
yard by the Tay, and Bethoc goes with her ponies from there over the pass to the
gate of the castle. The fares are those of carriage.py, the lines the road of
north.py, bent aside where something stands too near to it. The words stand here."""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
ROOT = HERE.parent.parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import carriage  # noqa: E402
import north  # noqa: E402
import routes  # noqa: E402
import strone  # noqa: E402

ABOUT = ("The carriers on the road north, in the form of routes.json. They do not go by the week: whoever wants to go with them finds them at the nearer end of their road, and they set out "
         "with him between the two hours 'between'. A leg with 'on' goes on from the halt of the one before it, and whoever has paid for that has paid for both. 'fare' is in pence for the "
         "whole way in one direction. With 'by' pony the driver goes ahead on foot, and 'his' is the one that the guest rides. The days that lie between the places are not counted here, "
         "see stages.json. Made by tools/highlands/north_routes.py, so change it there. The basis says E for evidence, R for reconstruction and C for something we decided.")

# How far beyond the middle of a lock a place shows them, in metres.
BEYOND = 50.
# The room to each side that a cart and a pony need, and metres between two points.
ROOM = dict(cart=1.15, pony=1.0)
STEP = 2.5
# Where they stop, in metres along north.line(): on the way north and on the way home.
CROSS, FERRY, YARD, HUT = (1165., 1179.), (1721., 1735.), (2430., 2434.), (3040., 3052.)
PONIES = (2446., 2441.)


class Way:
    """The whole road in the metres of the castle, from Bootham Bar to the gate."""

    def __init__(self, folder, york, castle):
        files = {name: folder/name/f'{name}.json' for name in north.NAMES}|{'urquhart': castle}
        site = {name: json.loads(Path(file).read_text())['site'] for name, file in files.items()}
        self.names = ['york', *north.NAMES, 'urquhart']
        self.zero = {name: np.array(json.loads((folder/name/'zero.json').read_text())) for name in self.names[:-1]}|{'urquhart': np.zeros(3)}
        street = np.array([np.array(p)+off*np.array([.65, .76]) for p, off in carriage.BOOTHAM])+self.zero['york'][:2]
        road = north.line()
        self.points = np.concatenate([street[:-1], road[10:]])
        self.metres = np.concatenate([[0.], np.cumsum(np.linalg.norm(np.diff(self.points, axis=0), axis=1))])
        self.metres -= self.metres[len(street)-1]-5.
        boxes = [self.shut(site[name]['barriers'], name) for name in self.names[1:]]
        lane = json.loads((folder/'york'/'lane-n.json').read_text())
        own = json.loads(Path(york).read_text())['site']['barriers']
        self.street = self.opened(own, lane['open'])+np.tile(self.zero['york'][:2], 2)
        self.boxes = np.concatenate(boxes)
        # The hurdles in the gate of the dyke stand aside for whoever comes with a horse.
        middle = .5*(self.boxes[:, :2]+self.boxes[:, 2:])
        self.boxes = self.boxes[np.hypot(*(middle-strone.MARCH_GATE).T) > 3.2]

    def reach(self, name):
        """From where to where a place shows the road."""
        i = self.names.index(name)
        low = north.LOCKS[i-1]-BEYOND if i else self.metres[0]
        return low, (north.LOCKS[i]+BEYOND if i < len(north.LOCKS) else self.metres[-1])

    def shut(self, boxes, name):
        """What stands there, without the walls at the two ends."""
        boxes = np.array(boxes, float)+np.tile(self.zero[name][:2], 2)
        middle = .5*(boxes[:, :2]+boxes[:, 2:])
        far = np.linalg.norm(middle[:, None]-self.points[None, ::8], axis=-1)
        s = self.metres[::8][far.argmin(1)]
        low, high = self.reach(name)
        near = (far.min(1) < 12.) & (s > low+.5) & (s < high-.5)
        return self.high(boxes[near])

    @staticmethod
    def high(boxes, small=.13):
        """Without what is no larger than a hand and stands alone: an axle goes over it."""
        size = np.prod(boxes[:, 2:]-boxes[:, :2], axis=1)
        whole = size.copy()
        for i in np.where(size < small)[0]:
            touches = (boxes[:, :2] < boxes[i, 2:]+.01).all(1) & (boxes[:, 2:] > boxes[i, :2]-.01).all(1)
            whole[i] = size[touches].sum()
        return boxes[whole >= small]

    @staticmethod
    def opened(boxes, holes):
        """The walls of York without those that the lane has opened."""
        boxes, holes = np.array(boxes, float), np.array(holes, float)
        low, high = holes.min(0)[:2], holes.max(0)[2:]
        near = (boxes[:, 2] > low[0]-2.) & (boxes[:, 0] < high[0]+2.) & (boxes[:, 3] > low[1]-2.) & (boxes[:, 1] < high[1]+2.)
        out = [*boxes[~near]]
        for x0, y0, x1, y1 in boxes[near]:
            # in strips as wide as the holes are
            for y in np.arange(y0, y1-.01, .25):
                row = holes[(holes[:, 1] < y+.13) & (holes[:, 3] > y+.12)]
                left = [(x0, x1)]
                for a, _, b, _ in row:
                    left = [q for u, v in left for q in ((u, min(v, a)), (max(u, b), v)) if q[1]-q[0] > .02]
                out += [(u, y, v, min(y+.25, y1)) for u, v in left]
        return np.array(out)

    def line(self, by):
        """The way of the first hoof, with a point every few metres."""
        last = YARD[1]+20. if by == 'cart' else self.metres[-1]
        t = np.arange(self.metres[0], last+.01, STEP)
        own = np.stack([np.interp(t, self.metres, self.points[:, k]) for k in (0, 1)], 1)
        # York has nothing behind its lane, so its walls count only as far as it shows the road.
        first = t < self.reach('york')[1]+2.
        for on, boxes in ((first, self.street), (t > north.LOCKS[0]-BEYOND, self.boxes)):
            q = own[on]
            near = np.zeros(len(boxes), bool)
            for i in range(0, len(q), 200):
                by_x, by_y = (np.maximum(np.maximum(boxes[None, :, k]-q[i:i+200, k, None], q[i:i+200, k, None]-boxes[None, :, k+2]), 0.) for k in (0, 1))
                near |= (np.hypot(by_x, by_y) < ROOM[by]+2.5).any(0)
            own[on] = carriage.goes_round(q, boxes[near], ROOM[by], 1500, .9*ROOM[by], keeps=True) if near.any() else q
        return t, own

    def leg(self, by, line, first, last):
        """The stretches of a leg between two marks, northward or southward."""
        t, p = line
        out = []
        names = self.names if last > first else self.names[::-1]
        for name in names:
            low, high = self.reach(name)
            low, high = max(low, min(first, last)), min(high, max(first, last))
            if high-low < 5.:
                continue
            on = np.concatenate([[low], t[(t > low+.5) & (t < high-.5)], [high]])
            q = np.stack([np.interp(on, t, p[:, k]) for k in (0, 1)], 1)-self.zero[name][:2]
            out.append(dict(place=name, line=np.round(q if last > first else q[::-1], 2).tolist()))
        return out


def say(after, line):
    return dict(after=after, line=line)


def main():
    folder, york, castle = (Path(it) for it in sys.argv[1:4])
    way = Way(folder, york, castle)
    lines = {by: way.line(by) for by in ('cart', 'pony')}
    end = way.metres[-1]-9.
    gate = end, end-4.
    day = [['sunrise', -.5], ['sunset', -1.]]

    def legs(by, *rows):
        return [dict(to=to, **({'on': True} if on else {}), between=day, said=[say(*it) for it in said], stretches=way.leg(by, lines[by], first, last)) for to, on, first, last, said in rows]
    start = way.metres[0]
    simon = dict(id='north', driver='simon-tait', horses=['carrier'], wears=['halter', 'bridle'], days=[], rests=.1, fare=36, pace=1.25, legs=legs(
        'cart',
        ('the cross before Durham', False, start, CROSS[0], [(14., 'Hold on to the rail. Bootham has more holes than houses.'), (210., 'The forest of Galtres. Keep your purse under your shirt.'),
                                                             (1150., 'That is the cross. Agnes lets a bed there, and she waters nothing but the horses.')]),
        ('the Tweed', True, CROSS[0], FERRY[0], [(30., 'Durham lies behind the hill. You can hear the bells when the wind is right.'), (520., 'There is the ferry house. The bridge has been down all my life.')]),
        ('the Tay', True, FERRY[0], YARD[0], [(22., "The warden's men look for bows, corn, armour and English money."), (150., 'Lift your feet. It is no deeper than the axle, most days.'),
                                              (660., 'Perth. This is as far as a cart goes. From here it is ponies, and Bethoc has them.')]),
        ('the Tweed', False, YARD[1], FERRY[1], [(20., 'Home, then. She smells her own stable from here.'), (640., 'The Tweed again. The beer gets better on the other side.')]),
        ('the cross before Durham', True, FERRY[1], CROSS[1], [(500., 'There is the cross. Half of the way.')]),
        ('York', True, CROSS[1], start+3., [(800., 'Galtres again. Half a day, and you sleep in your own bed.'), (1160., 'There she is. You can smell the Ouse from here.')])),
                 basis='C. R a carter with a cart of his own, for a common carrier with a fixed road is not proved before about 1420, and carts went as far as Perth (docs/history/highland-road.md)')
    bethoc = dict(id='mounth', driver='bethoc', by='pony', horses=['bethocs'], his='garron', wears=['halter', 'blanket'], days=[], rests=.1, fare=12, pace=1.05, legs=legs(
        'pony',
        ('the hut on the Mounth', False, PONIES[0], HUT[0], [(30., 'The cart stays here. From here it is ponies.'), (330., 'No house for two days, but one. Let her choose where she puts her feet.'),
                                                             (570., 'There is the hut. Gilleoin has a fire, and he will talk all night.')]),
        ('Castle Urquhart', True, HUT[0], gate[0], [(40., 'This is the top. Everything runs north from here.'), (700., 'Down there is the loch. It never freezes.'), (1200., 'There is the castle.')]),
        ('the hut on the Mounth', False, gate[1], HUT[1], [(20., 'South it is. Keep behind me.'), (1200., 'The hut again. He has nobody to talk to since we left.')]),
        ('the Tay', True, HUT[1], PONIES[1], [(40., 'Down there it is warmer.'), (580., 'My yard. The boy has seen us already.')])),
                  basis='R small horses carried people and loads over the hills (docs/history/highland-road.md). C Bethoc, her ponies and her words')
    for route in (simon, bethoc):
        for leg in route['legs']:
            print(route['id'], leg['to'], [(it['place'], len(it['line'])) for it in leg['stretches']])
    routes.write('north-routes.json', dict(about=ABOUT, routes=[simon, bethoc]))


if __name__ == '__main__':
    main()
