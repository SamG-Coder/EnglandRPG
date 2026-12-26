"""Houses along the streets of town.py: which stand where, side by side.

A house is one of a few widths and may be a little larger or smaller, so that a
row fills its side of the street without a gap. The kinds are chosen later, in
build.py, so that nobody sees one twice."""
import numpy as np
from PIL import Image, ImageDraw

import plan
import town

CELL = .25
WIDTHS = np.array([4.8, 5.3, 5.8, 6.3, 6.8, 7.3])
DITCH = 23.5                     # how far the ditch reaches before the walls
DEEP = 5.9                       # from the front to the back of a house
LEAST, MOST = .955, 1.05         # how much smaller or larger one may be


class Sheet:
    """A map of yes and no over the whole city."""

    def __init__(self, polygons=()):
        self.size = tuple(np.round((town.UPPER-town.LOWER)/CELL).astype(int))
        self.image = Image.new('1', [int(q) for q in self.size])
        self.draw(polygons)

    def draw(self, polygons, value=1):
        pen = ImageDraw.Draw(self.image)
        for q in polygons:
            pen.polygon([tuple((np.asarray(p, float)-town.LOWER)/CELL-.5) for p in q], fill=value)
        self.grid = np.asarray(self.image).T
        return self

    def at(self, p):
        i = np.floor((np.asarray(p, float)-town.LOWER)/CELL).astype(int)
        on = ((i >= 0) & (i < self.size)).all(-1)
        i = np.clip(i, 0, np.array(self.size)-1)
        return np.where(on, self.grid[i[..., 0], i[..., 1]], True)


def rectangle(a, d, wide, deep, less=0.):
    """The ground of a house whose front begins at a and runs along d."""
    back = np.array([-d[1], d[0]])
    return [tuple(np.asarray(a)+d*s+back*t) for s, t in ((less, less), (wide-less, less), (wide-less, deep-less),
                                                       (less, deep-less))]


def fill(rng, room):
    """Widths of houses that fill so many metres, and how much each is scaled."""
    if room < WIDTHS[0]*LEAST:
        return [], 1.
    best = None
    for _ in range(40):
        own, left = [], room
        while left > WIDTHS[0]*LEAST and len(own) < 60:
            some = WIDTHS[WIDTHS*LEAST <= left]
            # The last two have to come out even.
            if left < 2.*WIDTHS[-1]:
                pairs = [(abs(left-w), (w, )) for w in some]+[(abs(left-u-w), (u, w)) for u in some for w in some]
                own += list(min(pairs)[1])
                break
            own.append(float(rng.choice(some)))
            left -= own[-1]
        scale = room/sum(own)
        if best is None or abs(scale-1.) < abs(best[1]-1.):
            best = own, scale
        if LEAST <= scale <= MOST and rng.random() < .5:
            break
    own, scale = best
    return own, scale


def shut():
    """Ground that no house may stand on: open streets, churches, closes, the
    bank behind the wall, and the water."""
    own = [np.asarray(q) for q in town.WALLS.values()]
    known = [np.asarray(plan.WALL_NW), np.asarray(plan.WALL_SE)]
    sheet = Sheet(town.walk(gates=False))
    sheet.draw([town.church(row) for row in town.CHURCHES]+list(town.CLOSES.values()))
    sheet.draw([town.band(line, town.BANK) for line in own+known])
    # Their ditch is broader than the bank.
    for line in own+known:
        out, _ = town.sides(line, 2.*DITCH)
        sheet.draw([list(map(tuple, line))+list(map(tuple, out[::-1]))])
    # Nor beside the barbicans.
    for at, out in town.BARS.values():
        c = np.array(at, float)+15.*np.array(out, float)/np.hypot(*out)
        sheet.draw([[(c[0]+27.*np.cos(a), c[1]+27.*np.sin(a)) for a in np.arange(24)*np.pi/12]])
    sheet.draw([town.band(town.OUSE, town.OUSE_HALF+3.), town.band(town.FOSS, np.array(town.FOSS_HALF)+3.)])
    return sheet


def rows(seed=1368, taken=()):
    """Every house, and the garden walls where none stands. taken are grounds of
    houses that stand already."""
    sheet = shut().draw(taken)
    houses, walls = [], []
    for number, (name, kind, wide, line) in enumerate(town.STREETS):
        how = town.KINDS[kind]
        for hand, side in zip('LR', town.sides(line, wide)):
            rng = np.random.default_rng([seed, number, ord(hand)])
            side = side if hand == 'L' else side[::-1]
            new = []
            for a, b in zip(side[:-1], side[1:]):
                long = float(np.linalg.norm(b-a))
                if long < 1.:
                    continue
                d = (b-a)/long
                back = np.array([-d[1], d[0]])
                s = np.arange(0., long, .25)+.125
                deep = np.array([.8, 1.4, 2.2, 3.2, 4.2, 5.2])
                free = ~sheet.at(a+s[:, None, None]*d+deep[None, :, None]*back).any(1)
                # The edge of a street on the sheet is up to half a metre rough.
                # A wall may stand where there is no room for a house.
                thin = ~sheet.at(a+s[:, None, None]*d+deep[None, :1, None]*back).any(1)
                edge = np.flatnonzero(np.diff(np.concatenate([[0], free.view('i1'), [0]])))
                filled = np.zeros(len(s), bool)
                for i, j in zip(edge[::2], edge[1::2]):
                    start, stop = i*.25, min(j*.25, long)
                    for u, v in _pieces(rng, start, stop, how['gaps']):
                        own, scale = fill(rng, v-u)
                        if not own or not .9 < scale < 1.12:
                            continue
                        at = u
                        for w in own:
                            new.append(dict(row=number, name=name, kind=kind, at=a+d*at, along=d, wide=w, scale=scale))
                            at += w*scale
                        filled[(s > u) & (s < v)] = True
                gap = thin & ~filled
                edge = np.flatnonzero(np.diff(np.concatenate([[0], gap.view('i1'), [0]])))
                walls += [(a+d*i*.25, a+d*min(j*.25, long)) for i, j in zip(edge[::2], edge[1::2])
                          if j-i > 1]
            sheet.draw([rectangle(h['at'], h['along'], h['wide']*h['scale'], DEEP*h['scale']) for h in new])
            houses += new
    return houses, walls, sheet


def _pieces(rng, start, stop, gaps):
    """The parts of a side that have houses. Between them lie gardens."""
    if gaps >= 1.:
        return []
    if gaps <= 0. or stop-start < 16.:
        return [(start, stop)]
    out, at = [], start
    while at < stop-WIDTHS[0]:
        long = rng.uniform(14., 34.)
        end = min(stop, at+long)
        if stop-end < 7.:
            end = stop
        out.append((at, end))
        at = end+max(3., long*gaps/(1.-gaps)*rng.uniform(.5, 1.5))
    return out
