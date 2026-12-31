"""The rooms of a house for somebody who goes in.

From the street door a passage leads past the shop into the hall behind it, where
the household lives: a hearth below a hood of plaster, stairs to the chamber over
the shop, windows and a door to the yard. A house without an open shop has one
room from the street to the yard. Upstairs there is one chamber over all of it, open
to the rafters if no other storey lies above. docs/history/york.md says what that
rests on.

`Plan` settles where everything is, in the axes of the house, and draws nothing.
`build` draws it into the mesh, which all copies of a front share. What a household
has in it comes with each copy, see household.py."""
import numpy as np

import kit
import stone
from floor import FINER
from kit import UP
from weather import noise, smooth

X, Y = np.array([1., 0., 0.]), np.array([0., 1., 0.])
FLOOR = .21                      # of every house, a hand above the street
SILL = .22                       # what a wall counts its heights from
INNER = .24                      # from the face of a wall to where its timbers end
SHOP = 1.72                      # from the street to the wall behind a shop
THICK = .11                      # of the walls between the rooms
WAY = .80                        # so wide is every way through a house. The map of the ground
                                 # has turned cells of an eighth of a metre, which take some of it
STEP = .205, .20                 # how high and how long a step of the stairs is
LADDER = .155                    # with shorter steps nobody could go down them on his feet
STAIR = .86                      # how wide they are
LANDING = .62                    # the last of them lies level with the boards above
BOARDS = .02                     # these lie so high over the top of the storey below
PASS = .74                       # and one needs so much to come off the landing
HEARTH = 1.02, .84               # along the wall and out from it
SHAFT = .46, .28                 # how far its hood stands out from the wall under the ceiling, and half its width


class Plan:
    """Where the walls, doors, windows, stairs and the hearth of a ground floor are."""

    def __init__(self, rng, wide, deep, row, high, storeys, jetty=0., above=(), over=0.):
        self.wide, self.deep, self.high, self.storeys = wide, deep, high, storeys
        self.row, self.jetty, self.over = row, jetty, over
        # the windows of the chamber. Without an open one it has one to the yard.
        self.above = [p for p in above if p['type'] == 'window']
        self.dark = all(p.get('shut') == 'closed' for p in self.above)
        self.x0, self.x1, self.y0, self.y1 = INNER, wide-INNER, INNER, deep-INNER
        doors = [p for p in row if p['type'] == 'door']
        self.door = doors[0] if doors else None
        self.doors = doors
        self.shops = [p for p in row if p['type'] == 'shop' and p.get('open')]
        # their rooms, as shops.Shop has them
        self.rooms = [(max(p['a']-.10, .13), min(p['b']+.10, wide-.13)) for p in self.shops]
        self.ways = [self.way_out(p) for p in self.shops]
        self.back = SHOP+THICK if self.shops else INNER
        self.walls = self.partitions()
        self.settle(rng)

    def way_out(self, p):
        """From which side whoever sells comes to his board: -1 for the left, 1 for
        the right, 0 through the wall behind him. A shop that has another one between
        it and the street door has its door in the back."""
        mid = .5*(p['a']+p['b'])
        if not self.doors:
            return 0
        door = min((.5*(q['a']+q['b']) for q in self.doors), key=lambda x: abs(x-mid))
        side = int(np.sign(door-mid))
        edge = p['b']+.10 if side > 0 else p['a']-.10
        for q in self.shops:
            if q is not p and min(edge, door) < .5*(q['a']+q['b']) < max(edge, door):
                return 0
        return side

    def partitions(self):
        """The walls round the shops, as rectangles, with their doorways cut out."""
        out = []
        for (l, r), side in zip(self.rooms, self.ways):
            back = [(l-THICK, r+THICK)] if side else [(l-THICK, l+.12), (l+.94, r+THICK)]
            out += [(max(a, .12), SHOP, min(b, self.wide-.12), SHOP+THICK) for a, b in back]
            for s, x in ((-1, l), (1, r)):
                if x < .3 or x > self.wide-.3:
                    continue                 # there the wall of the house stands
                a, b = (x-THICK, x) if s < 0 else (x, x+THICK)
                spans = [(.12, .40), (1.22, SHOP+THICK)] if s == side else [(.12, SHOP+THICK)]
                out += [(a, y0, b, y1) for y0, y1 in spans]
        return out

    def settle(self, rng):
        """The stairs in the corner away from the street door, the door to the yard
        where the passage ends, the hearth where neither is, windows between them."""
        w = self.wide
        x = .5*(self.door['a']+self.door['b']) if self.door else .3*w
        self.side = 1 if x < .5*w else -1       # where the stairs go up
        self.level = SILL+self.high+BOARDS
        self.steps = int(np.ceil((self.level-FLOOR)/STEP[0]))
        self.run = min((self.steps-1)*STEP[1]+LANDING, w-2*INNER-1.30)
        self.tread = (self.run-LANDING)/max(self.steps-1, 1)
        self.stairs = None
        if self.storeys > 1:
            a, b = (self.x1-self.run, self.x1) if self.side > 0 else (self.x0, self.x0+self.run)
            self.stairs = (a, self.y1-STAIR, b, self.y1)
        # the yard door, .92 wide, clear of the stairs and near the line of the passage
        half, free = .46, (self.x0+.02, self.x1-.02)
        if self.stairs:
            free = (free[0], self.stairs[0]-.10) if self.side > 0 else (self.stairs[2]+.10, free[1])
        x = float(np.clip(x, free[0]+half, free[1]-half))
        self.yard = dict(type='door', a=x-half, b=x+half, lo=0., hi=1.84, yard=True)
        # the hearth at the end wall away from the stairs, or that under them if the
        # other one has the door
        deep = self.y1-self.back
        long, out = HEARTH
        room = deep-(STAIR if self.stairs else 0.)
        near = -self.side                       # the end where the doors are
        # Its hood goes up through the chamber, and there one comes off the landing.
        y = self.back+.5*long+.10 if self.stairs else self.back+.5*deep
        y = float(np.clip(y, self.back+.5*long+.10, self.y1-.5*long-.05))
        off = self.stairs is None or self.stairs[1]-(y+SHAFT[1]) > PASS
        self.fire = None
        for end in (self.side, near):
            inner = self.x1 if end > 0 else self.x0
            box = (inner-out, y-.5*long, inner, y+.5*long) if end > 0 else (inner, y-.5*long, inner+out, y+.5*long)
            clear = self.yard['a']-.05 > box[2] or self.yard['b']+.05 < box[0] or box[3] < self.y1-1.0
            # nor does it stand before the door of a shop
            clear &= not any(not side and l+.05 < box[2] and l+1.01 > box[0] and box[1] < self.back+.8 for (l, _), side in zip(self.rooms, self.ways))
            over = self.stairs and box[3] > self.stairs[1]-.05 and box[2] > self.stairs[0] and box[0] < self.stairs[2]
            # nor so near the foot of the stairs that nobody comes between them
            if self.stairs and end != self.side:
                foot = self.stairs[0]-box[2] if self.side > 0 else box[0]-self.stairs[2]
                clear &= np.hypot(max(foot, 0.), max(self.stairs[1]-box[3], 0.)) > PASS+.06
            # nor at the end of the passage from the street
            if self.shops:
                clear &= not any(p['a']-.35 < box[2] and p['b']+.35 > box[0] for p in self.doors)
            if clear and not over and (off or end != self.side) and (not self.shops or box[1] > self.back+.04):
                self.fire, self.fire_end = box, end
                break
        self.windows = self.lights(rng)

    def lights(self, rng):
        """Windows to the yard: where the back wall is free."""
        taken = [(self.yard['a']-.16, self.yard['b']+.16)]
        out, top = [], min(self.high-.52, 1.92)
        spans, at = [], self.x0+.12
        for a, b in sorted(taken)+[(self.x1-.12, self.x1)]:
            spans.append((at, a))
            at = b
        for a, b in spans:
            if self.stairs:
                # over the stairs it would be hidden, but beside their foot it is not
                foot = self.stairs[0] if self.side > 0 else self.stairs[2]
                a, b = (a, min(b, foot+.75)) if self.side > 0 else (max(a, foot-.75), b)
            if b-a < .62:
                continue
            wide = min(b-a, rng.uniform(.80, 1.24))
            mid = rng.uniform(a+.5*wide, b-.5*wide)
            out.append(dict(type='window', a=mid-.5*wide, b=mid+.5*wide, lo=.84, hi=top, shut=str(rng.choice(['none', 'open']))))
        return out

    def behind(self):
        """What is in the back wall, counted from its left as one sees it from the
        yard."""
        return sorted((dict(p, a=self.wide-p['b'], b=self.wide-p['a']) for p in [self.yard, *self.windows]), key=lambda p: p['a'])

    def shaft(self):
        """What the hood takes of the chamber."""
        if not self.fire:
            return None
        a, b, c, e = self.fire
        y = .5*(b+e)
        return (c-SHAFT[0], y-SHAFT[1], c, y+SHAFT[1]) if self.fire_end > 0 else (a, y-SHAFT[1], a+SHAFT[0], y+SHAFT[1])

    def chamber(self):
        """Where one can stand above: the storey reaches out over the street."""
        return self.x0, INNER-self.jetty, self.x1, self.y1

    # what the game asks

    def free(self):
        """The floor, and the way over the thresholds, as rectangles."""
        out = [(self.x0, self.y0, self.x1, self.y1)]
        out += [(p['a']+.065, -1.10, p['b']-.065, self.y0+.05) for p in self.doors]
        return out

    def shut(self):
        """What of it one cannot walk through: walls, stairs and the hearth."""
        out = [tuple(q) for q in self.walls]
        out += [q for q in (self.stairs, self.fire) if q]
        return out

    def solid(self, h):
        """The same walls with their height, for hands, looks and the lens."""
        w, d, top = self.wide, self.deep, SILL+h.high[0]
        out = [np.array(q, float) for q in ((0., -.04, -1.1, w, .18, top), (0., d-.18, -1.1, w, d+.04, top),
                                            (-.02, 0., -1.1, .18, d, top), (w-.18, 0., -1.1, w+.02, d, top),
                                            (0., 0., -1.1, w, d, FLOOR-.02), (0., 0., top-.10, w, d, top+.10))]
        import house
        for p in self.doors:
            out = house.shut(out, np.array([p['a']+.06, -.3, FLOOR-.02, p['b']-.06, .4, SILL+p['hi']]))
        q = self.yard
        out = house.shut(out, np.array([q['a']+.06, d-.4, FLOOR-.02, q['b']-.06, d+.3, SILL+q['hi']]))
        for p in self.shops:
            out = house.shut(out, np.array([p['a']+.05, -.3, SILL+p['lo'], p['b']-.05, .4, SILL+p['hi']]))
        out += [np.array([a, b, FLOOR-.02, c, e, top]) for a, b, c, e in self.walls]
        if self.stairs:
            out = house.shut(out, np.array([self.stairs[0], self.stairs[1], top-.2, self.stairs[2], self.stairs[3], top+.2]))
            # the walls of the chamber. Over them lies the roof or the next storey.
            j, high = self.jetty, top+self.over
            out += [np.array(q, float) for q in ((0., -j-.04, top, w, .16-j, high), (0., d-.16, top, w, d+.04, high), (-.02, -j, top, .16, d, high),
                                                 (w-.16, -j, top, w+.02, d, high), (0., -j, top-.10, w, .02, top+.10))]
            q = self.shaft()
            out += [np.array([*q[:2], top, *q[2:], high])] if q else []
        return out

    def openings_above(self):
        """The same for the chamber."""
        z, y = SILL+self.high, -self.jetty-.05
        hole = lambda p, y: [.5*(p['a']+p['b']), y, z+.5*(p['lo']+p['hi']), .5*(p['b']-p['a'])-.06, 0., .5*(p['hi']-p['lo'])]
        out = [hole(p, y) for p in self.above if p.get('shut') != 'closed']
        if self.dark:
            out.append(hole(dict(a=.5*self.wide-.45, b=.5*self.wide+.45, lo=.9, hi=self.over-.55), self.deep+.05))
        a, b, c, e = self.stairs
        return out+[[.5*(a+c), .5*(b+e), z, .5*(c-a), 0., .05]]

    def openings(self):
        """Where the light of the house comes from: the middle, half its width along
        the wall and half its height."""
        out = []
        hole = lambda p, y: [.5*(p['a']+p['b']), y, SILL+.5*(p['lo']+p['hi']), .5*(p['b']-p['a'])-.06, 0., .5*(p['hi']-p['lo'])]
        out += [hole(p, self.deep+.05) for p in self.windows]
        out += [hole(p, -.05) for p in self.row if p['type'] == 'window' and p.get('shut') != 'closed']
        out += [hole(dict(p, lo=0.), -.05) for p in self.doors]
        return out+[hole(p, -.05) for p in self.shops]


def floor(h, plan):
    """Trodden earth: dark where people go, grey with ash before the fire."""
    w, d = h.wide, h.deep
    x, y = np.meshgrid(np.linspace(.10, w-.10, int(w/.17)), np.linspace(.02, d-.10, int(d/.17)), indexing='ij')
    p = np.stack([x, y, 0.*x], -1)
    flat = p.reshape(-1, 3)
    slow, mid, fine = (noise(flat+h.shift, size, seed).reshape(x.shape) for size, seed in ((1.6, 61), (.5, 62), (.17, 63)))
    wall = np.minimum(np.minimum(x-.24, w-.24-x), np.minimum(y-.24, d-.24-y))
    trod = smooth(wall/.55)
    p[..., 2] = FLOOR+.012*(slow-.5)+.007*(mid-.5)+.006*np.exp(-np.maximum(wall, 0.)/.16)-.004*trod
    n = np.cross(np.gradient(p, axis=0), np.gradient(p, axis=1))
    tone = np.array([.150, .114, .078])*(.72+.55*mid+.25*(fine-.5))[..., None]
    tone = tone*(1.-.30*trod*(.6+.8*fine))[..., None]
    if plan.fire:
        a, b, c, e = plan.fire
        far = np.hypot(np.maximum(np.maximum(a-x, x-c), 0.), np.maximum(np.maximum(b-y, y-e), 0.))
        tone = tone+(np.array([.125, .115, .105])-tone)*(.7*np.exp(-(far/(.42+.3*mid))**2))[..., None]
    i, j = np.meshgrid(np.arange(x.shape[0]-1), np.arange(x.shape[1]-1), indexing='ij')
    a, m = (i*x.shape[1]+j).ravel(), x.shape[1]
    h.mesh.add(p, kit.unit(n), FINER*p[..., :2], tone, 'loam',
               np.concatenate([np.stack([a, a+m, a+m+1], 1), np.stack([a, a+m+1, a+1], 1)]), np.clip(.95-.2*trod, .5, .95))


def ceiling(h, plan):
    """Joists from the street to the yard on a beam in the middle, with the boards
    of the floor above on them."""
    m, rng, w, d = h.mesh, h.rng, h.wide, h.deep
    top = SILL+h.high[0]
    smoked = lambda k: h.oak(k)*[.74, .70, .65]
    hole = plan.stairs
    x = np.linspace(.2, w-.2, max(2, int(round((w-.4)/.42))+1))
    back = np.full(len(x), d-.10)
    if hole:
        # they end on a trimmer where the stairs go up
        back[(x > hole[0]-.05) & (x < hole[2]+.05)] = hole[1]-.04
    k = len(x)
    a = np.stack([x, np.full(k, .12), np.full(k, top-.070)], 1)
    b = np.stack([x, back, np.full(k, top-.070)], 1)
    kit.beams(m, a, b, .150*rng.uniform(.88, 1.12, k), .105, smoked(k), rng, cuts=4, edge=.012, hewn=.005, caps=False)
    y = plan.back+.10 if plan.shops else .52*d
    kit.beams(m, [[.1, y, top-.235]], [[w-.1, y, top-.235]], .20, .21, smoked(1), rng, cuts=9, edge=.016, hewn=.008, checks=2.)
    if hole:
        kit.beams(m, [[hole[0]-.04, hole[1]-.05, top-.075], ], [[hole[2]+.04, hole[1]-.05, top-.075]], .10, .14, smoked(1), rng, cuts=4, edge=.012, hewn=.004)
    cut = np.linspace(.08, d-.08, int(d/.24)+1)
    half = .5*np.diff(cut)-.003
    mid = .5*(cut[1:]+cut[:-1])
    rows, sizes = [], []
    for c, e in zip(mid, half):
        spans = [(.08, w-.08)]
        if hole and c+e > hole[1]:
            spans = [(.08, hole[0]), (hole[2], w-.08)]
        for l, r in spans:
            if r-l > .03:
                rows.append([.5*(l+r), c, top-.018])
                sizes.append([.5*(r-l), e, .010])
    kit.boxes(m, rows, sizes, smoked(len(rows))*1.15, rng, bevel=.003, kind='timber', lay=0)


def walls(h, plan):
    """The sides of the shops that look into the house."""
    m, rng = h.mesh, h.rng
    top = SILL+h.high[0]-.10
    lime = h.coat*[.80, .76, .70]
    for a, b, c, e in plan.walls:
        along = c-a > e-b
        # which sides one can see: not those towards the shop
        if along:
            faces = [((c, e, FLOOR-.03), -X, c-a)]
        elif any(abs(a-r) < .02 for _, r in plan.rooms):
            faces = [((c, b, FLOOR-.03), Y, e-b)]
        else:
            faces = [((a, e, FLOOR-.03), -Y, e-b)]
        for o, u, long in faces:
            if long > .04:
                kit.panels(m, [o], u, UP, long, top-FLOOR+.03, lime*rng.uniform(.95, 1.03), rng, h.waves, size=.24)
        ends = np.array([[a, .5*(b+e)], [c, .5*(b+e)]] if along else [[.5*(a+c), b], [.5*(a+c), e]])
        for x, y in ends:
            if .2 < x < h.wide-.2 and y > .3:
                kit.beams(m, [[x, y, FLOOR-.05]], [[x, y, top+.06]], .115, .125, h.oak(1)*.9, rng, up=X, cuts=3, edge=.010, hewn=.004)


def lined(h, plan, front, back, high):
    """The inner sides of walls of stone: lime on them, and the sides of their holes."""
    m, rng, w, d = h.mesh, h.rng, plan.wide, plan.deep
    lime, deep, low = h.coat*[.86, .82, .75], INNER-.09, FLOOR-.03
    top = SILL+high-.06
    sides = (((w-deep, deep, 0.), -X, Y, w-2.*deep, [(w-deep-p['b'], w-deep-p['a'], p) for p in front], .17-deep),
             ((deep, d-deep, 0.), X, -Y, w-2.*deep, [(w-p['b']-deep, w-p['a']-deep, p) for p in back], .20-deep),
             ((deep, deep, 0.), Y, X, d-2.*deep, [], 0.), ((w-deep, d-deep, 0.), -Y, -X, d-2.*deep, [], 0.))
    for o, u, n, long, holes, thick in sides:
        o = np.array(o)
        cuts = np.unique(np.clip([0., long, *(q for a, b, _ in holes for q in (a, b))], 0., long))
        for a, b in zip(cuts[:-1], cuts[1:]):
            if b-a < .02:
                continue
            hole = next((p for l, r, p in holes if l < .5*(a+b) < r), None)
            spans = [(low, top)] if hole is None else [(low, SILL+hole['lo']), (SILL+hole['hi'], top)]
            for z0, z1 in spans:
                if z1-z0 > .03:
                    kit.panels(m, [o+u*a+UP*z0], u, UP, b-a, z1-z0, lime*rng.uniform(.97, 1.03), rng, h.waves, size=.24)
        # the sides of each hole, as deep as the wall
        for l, r, p in holes:
            z0, z1, back_ = max(SILL+p['lo'], low), SILL+p['hi'], -n*.22
            for q0, q1 in (((l, z0), (l, z1)), ((r, z1), (r, z0)), ((l, z1), (r, z1)), ((r, z0), (l, z0))):
                c = [o+u*q0[0]+UP*q0[1], o+u*q1[0]+UP*q1[1]]
                quad = np.array([c[0], c[1], c[1]+back_, c[0]+back_])
                kit.flat(m, quad, lime*.92, 'lime_mortar')
                kit.flat(m, quad[::-1], lime*.92, 'lime_mortar')


def stairs(h, plan):
    """Steps of plank between two strings, steep as a ladder, and a landing at the
    top from where one steps aside into the chamber."""
    if not plan.stairs:
        return
    m, rng = h.mesh, h.rng
    a, b, c, e = plan.stairs
    top, n = plan.level, plan.steps
    way, foot = (1., a) if plan.side > 0 else (-1., c)
    flight = plan.run-LANDING
    high, long = (top-FLOOR)/n, flight/(n-1)
    s = np.arange(1, n)
    oak = h.oak(n)*1.15
    x = foot+way*(s-.5)*long
    kit.beams(m, np.stack([x, 0*x+b+.05, FLOOR+s*high-.018], 1), np.stack([x, 0*x+e-.03, FLOOR+s*high-.018], 1),
              long+.045, .036, oak[1:], rng, cuts=3, edge=.008, hewn=.003)
    end = foot+way*flight
    for y in (b+.03, e-.02):
        kit.beams(m, [[foot-way*.02, y, FLOOR+.02]], [[end, y, top-.06]], .045, .25, h.oak(1), rng, cuts=5, edge=.008, hewn=.004)
    # the landing: three planks on a bearer
    x = end+way*LANDING*(np.arange(3)+.5)/3.
    kit.beams(m, np.stack([x, 0*x+b, 0*x+top-.017], 1), np.stack([x, 0*x+e, 0*x+top-.017], 1), LANDING/3.-.004, .034, h.oak(3)*1.1, rng, cuts=3, edge=.006, hewn=.002)
    kit.beams(m, [[end+way*.05, b, top-.09]], [[end+way*.05, e, top-.09]], .10, .11, h.oak(1), rng, cuts=2, edge=.010, hewn=.003)
    # a rail for the hand on the open side, as far as the ceiling lets it go
    kit.beams(m, [[foot+way*.05, b+.03, FLOOR]], [[foot+way*.05, b+.03, FLOOR+1.05]], .07, .07, h.oak(1), rng, up=X, cuts=3, edge=.008)
    t = min((top-.20-FLOOR-1.02)/(top-FLOOR), .9)
    kit.rods(m, [[foot+way*.05, b+.03, FLOOR+1.02]], [[foot+way*flight*t, b+.03, FLOOR+1.02+t*(top-FLOOR)]], .022, h.oak(1), 'timber', 9)
    # the sides of the opening in the floor above
    low, z = SILL+h.high[0]-.14, top-.004
    ends = ((a, b), (c, b)), ((a, e), (a, b)), ((c, b), (c, e))
    for p, q in ends:
        kit.flat(m, [[*p, low], [*q, low], [*q, z], [*p, z]], h.tone*.55, 'timber')


def chamber(h, plan):
    """The room above: boards, a rail round the stairs, the shaft of the hood, and
    the rafters, or the joists of a third storey."""
    if not plan.stairs:
        return
    m, rng, w, d, j = h.mesh, h.rng, h.wide, h.deep, plan.jetty
    a, b, c, e = plan.stairs
    top = plan.level
    cut = np.linspace(-j+.06, d-.08, int((d+j)/.235)+1)
    rows, sizes = [], []
    # one row is sawn to the edge of the opening
    cut = np.sort(np.append(cut[abs(cut-b) > .03], b))
    for y0, y1 in zip(cut[:-1], cut[1:]):
        for l, r in [(.08, a), (c, w-.08)] if y1 > b+.01 else [(.08, w-.08)]:
            if r-l > .03:
                rows.append([.5*(l+r), .5*(y0+y1), top-.011])
                sizes.append([.5*(r-l), .5*(y1-y0)-.0025, .011])
    kit.boxes(m, rows, sizes, h.oak(len(rows))*np.exp(rng.normal(.10, .07, (len(rows), 1))), rng, bevel=.003, kind='timber', lay=0)
    # the rail leaves the landing open
    way, foot = (1., a) if plan.side > 0 else (-1., c)
    end = foot+way*(plan.run-LANDING)
    dark = lambda k=1: h.oak(k)*.95
    posts = np.array([[foot-way*.03, b-.03], [.5*(foot+end), b-.03], [end, b-.03], [foot-way*.03, e-.06]])
    kit.beams(m, np.column_stack([posts, np.full(4, top-.10)]), np.column_stack([posts, np.full(4, top+.94)]), .075, .075, dark(4), rng, up=X, cuts=3, edge=.009, hewn=.003)
    for z, thick in ((.92, .07), (.48, .05)):
        for p, q in ((posts[0], posts[2]), (posts[0], posts[3])):
            kit.beams(m, [[*p, top+z]], [[*q, top+z]], thick, thick*.8, dark(), rng, cuts=3, edge=.008, hewn=.003)
    shaft(h, plan)
    if h.storeys > 2:
        z = SILL+h.high[0]+h.high[1]
        x = np.linspace(.2, w-.2, max(2, int(round((w-.4)/.44))+1))
        k = len(x)
        kit.beams(m, np.stack([x, np.full(k, .14-j), np.full(k, z-.070)], 1), np.stack([x, np.full(k, d-.10), np.full(k, z-.070)], 1),
                  .150*rng.uniform(.88, 1.12, k), .105, dark(k)*.85, rng, cuts=3, edge=.012, hewn=.005, caps=False)
        kit.beams(m, [[.1, .5*(d-j), z-.235]], [[w-.1, .5*(d-j), z-.235]], .20, .21, dark(), rng, cuts=6, edge=.016, hewn=.008)
    else:
        rafters(h, plan)


def shaft(h, plan):
    """The hood goes on through the chamber as a shaft of plaster."""
    q = plan.shaft()
    if not q:
        return
    a, b, c, e = q
    low = plan.level-.03
    high = SILL+h.high[0]+h.high[1]-(.02 if h.storeys > 2 else -.75)
    tone = h.coat*[.80, .75, .68]
    p = lambda x, y, z: np.array([x, y, z])
    wall, out = (c, a) if plan.fire_end > 0 else (a, c)
    faces = [[(out, e), (out, b)], [(wall, e), (out, e)], [(out, b), (wall, b)]]
    for u, v in faces if plan.fire_end > 0 else [f[::-1] for f in faces]:
        sheet(h.mesh, np.array([p(*u, low), p(*v, low), p(*v, high), p(*u, high)]), tone*h.rng.uniform(.95, 1.04), h, 6)
    # It hangs on a frame: a post at each free corner, and rails between them and the wall.
    rng, dark = np.random.default_rng([1368, 71, int(1e3*(a+b))]), h.oak(1)*.86
    into = .018*np.sign(wall-out)
    corner = [(out+into, b+.018), (out+into, e-.018)]
    foot, head = low+.03, min(high, plan.level+h.high[1]+.6)
    for q in corner:
        kit.beams(h.mesh, [[*q, foot]], [[*q, head]], .105, .105, dark*rng.uniform(.9, 1.1), rng, up=X, cuts=4, edge=.012, hewn=.005, wander=.006)
    for z in (.10, 1.02, 1.94):
        for u, v in ((corner[0], corner[1]), (corner[0], (wall, b+.018)), (corner[1], (wall, e-.018))):
            kit.beams(h.mesh, [[*u, plan.level+z]], [[*v, plan.level+z]], .095, .075, dark*rng.uniform(.88, 1.1), rng, cuts=3, edge=.010, hewn=.004)



def party(mesh, h, plan, corners, rng, there, above=True):
    """Walls inside a house along the ground that belongs to a neighbour, whose own
    walls stand behind them. there gives a point of the house in the city, above says
    whether they go on through the chamber."""
    import house
    x0, x1, y1 = .13, h.wide-.13, h.deep-.13
    top = SILL+h.high[0]-.02
    floors = [(.13, FLOOR-.03, lambda y: 0*y+top)]
    if plan.stairs and above:
        t = np.tan(house.PITCH)
        roof = lambda y: h.low+np.minimum(y+h.out+house.EAVE, h.deep+house.EAVE-y)*t-.20
        over = SILL+h.high[0]+h.high[1]-.02
        floors.append((.13-plan.jetty, plan.level-.02, roof if h.storeys < 3 else lambda y: 0*y+over))
    lime = h.coat*[.78, .74, .68]
    for a, b in zip(corners, np.roll(corners, -1, 0)):
        d = unit(b-a)
        n = np.array([d[1], -d[0]])                  # out of the polygon, into the room
        a, b = a+n*.06-d*.06, b+n*.06+d*.06
        for y0, low, high in floors:
            s = np.linspace(0., 1., 161)
            p = a+(b-a)*s[:, None]
            on = np.flatnonzero((p[:, 0] > x0) & (p[:, 0] < x1) & (p[:, 1] > y0) & (p[:, 1] < y1))
            if len(on) < 4 or np.hypot(*(p[on[-1]]-p[on[0]])) < .08:
                continue
            u, v = p[on[0]], p[on[-1]]
            m = max(2, int(np.ceil(np.hypot(*(v-u))/.35))+1)
            q = u+(v-u)*np.linspace(0., 1., m)[:, None]
            z = np.maximum(high(q[:, 1]), low+.5)
            k = 8
            r = np.linspace(0., 1., k)[None]
            at = np.stack([np.repeat(q[:, :1], k, 1), np.repeat(q[:, 1:], k, 1), low+(z[:, None]-low)*r], -1)
            flat = at.reshape(-1, 3)
            at = at+(h.waves(flat).reshape(m, k)*.6)[..., None]*np.append(n, 0.)
            tone = lime*np.exp(rng.normal(0., .02, (m, k, 1)))
            i, j = np.meshgrid(np.arange(m-1), np.arange(k-1), indexing='ij')
            c = (i*k+j).ravel()
            long = np.repeat(np.hypot(*(q-u).T)[:, None], k, 1)
            f = np.concatenate([np.stack([c, c+k, c+k+1], 1), np.stack([c, c+k+1, c+1], 1)])
            world = np.array([there(w) for w in at.reshape(-1, 3)])
            way = there(np.append(n, 0.))-there(np.zeros(3))
            mesh.add(world, np.broadcast_to(kit.unit(way), world.shape), np.stack([long, at[..., 2]], -1), tone, 'render', turned(world, f, way), .9)


def boarded(mesh, h, plan, rng, there):
    """A wall of planks round stairs into which a neighbour's house reaches. The room
    above is nobody's concern then."""
    a, b, c, e = plan.stairs
    top = SILL+h.high[0]-.03
    foot = a if plan.side > 0 else c
    out = -1. if plan.side > 0 else 1.
    oak = np.array(h.tone)*.95
    for p, q, n in (((a-.04 if plan.side > 0 else a, b-.05), (c+.04 if plan.side < 0 else c, b-.05), (0., -1.)), ((foot+out*.05, b-.05), (foot+out*.05, e), (out, 0.))):
        p, q, n = (np.array(v, float) for v in (p, q, n))
        long = float(np.hypot(*(q-p)))
        cut = np.append(0., np.cumsum(rng.uniform(.8, 1.2, max(2, int(round(long/.21))))))
        cut *= long/cut[-1]
        mid = p+(q-p)*(.5*(cut[1:]+cut[:-1])/long)[:, None]
        k = len(mid)
        ends = [np.array([there([*w, z]) for w in mid]) for z in (FLOOR-.03, top)]
        way = there([*n, 0.])-there([0., 0., 0.])
        kit.beams(mesh, ends[0], ends[1], np.diff(cut)-.003, .028, kit.paint(oak, rng, k, .12, .015), rng, up=way, cuts=4, edge=.004, wander=.001, hewn=.002, checks=.6)
        for z in (.55, 1.75):
            x, y = (there([*(v+n*.020), FLOOR+z]) for v in (p, q))
            kit.beams(mesh, [x], [y], .10, .028, kit.paint(oak, rng, 1), rng, up=way, cuts=3, edge=.006, hewn=.002)


def turned(p, faces, way):
    """The same faces, all looking the same way."""
    n = np.cross(p[faces[:, 1]]-p[faces[:, 0]], p[faces[:, 2]]-p[faces[:, 0]])
    wrong = n@way < 0.
    faces = faces.copy()
    faces[wrong] = faces[wrong][:, ::-1]
    return faces


def unit(v):
    return v/max(np.hypot(*v[:2]), 1e-9)


def rafters(h, plan):
    """The roof from below: rafters in pairs with collars, ties over the posts."""
    import house
    m, rng, w, d, j = h.mesh, h.rng, h.wide, h.deep, plan.jetty
    front, mid = -h.out, .5*(d-h.out)
    t = np.tan(house.PITCH)
    k = max(2, int(round(w/.62))+1)
    x = np.linspace(.16, w-.16, k)
    oak = lambda k: h.oak(k)*.86
    for y0, s in ((front-house.EAVE, 1.), (d+house.EAVE, -1.)):
        a = np.stack([x, np.full(k, y0+s*.40), np.full(k, h.low+.40*t-.125)], 1)
        b = np.stack([x, np.full(k, mid-s*.02), np.full(k, h.ridge-.15)], 1)
        kit.beams(m, a, b, .105, .115, oak(k), rng, up=X, cuts=2, edge=.010, hewn=.004, caps=False)
    z = h.eaves+.55*(h.ridge-h.eaves)
    half = (h.ridge-.15-z)/t
    kit.beams(m, np.stack([x, np.full(k, mid-half), np.full(k, z)], 1), np.stack([x, np.full(k, mid+half), np.full(k, z)], 1), .10, .11, oak(k), rng,
              up=X, cuts=1, edge=.010, hewn=.004, caps=False)
    line = h.posts[1:-1]
    if len(line):
        n = len(line)
        kit.beams(m, np.stack([line, np.full(n, front+.03), np.full(n, h.eaves-.10)], 1), np.stack([line, np.full(n, d-.03), np.full(n, h.eaves-.10)], 1), .19, .21,
                  oak(n), rng, cuts=6, edge=.016, hewn=.008, bow=np.tile([[0., 0., .06]], (n, 1)))
    # the gables from within
    for x0, u in ((.135, -Y), (w-.135, Y)):
        o = np.array([x0, mid, h.eaves-.02])
        kit.flat(m, [o-u*(mid-front), o+u*(mid-front), o+UP*((mid-front)*t+.02)], h.coat*[.74, .70, .64], 'render')


def hearthstone(rng):
    """A floor of tiles set on edge with a kerb, against a back of stone. The wall is
    at x zero and the room beyond it, the middle at y zero. All hearths are copies of
    a few of these."""
    m = kit.Mesh()
    half = .5*HEARTH[0]
    sooty = stone.LIME*[.30, .26, .225]
    for p, q in (((.80, -half+.05), (.80, half-.05)), ((0., -half+.05), (.80, -half+.05)), ((0., half-.05), (.80, half-.05))):
        p, q = np.array(p), np.array(q)
        long = np.hypot(*(q-p))
        d = np.append((q-p)/long, 0.)
        s = 0.
        while s < long-.04:
            w = min(rng.uniform(.13, .24), long-s)
            kit.boxes(m, [[*(p+(q-p)*(s+.5*w)/long), .03]], [.5*w-.005, .055, .058+rng.uniform(-.010, .010)], kit.paint(sooty, rng, 1, .2, .03), rng,
                      np.stack([d, np.cross(UP, d), UP], 1), .016, 'limestone', small=True)
            s += w
    x, y = np.meshgrid(np.arange(.04, .76, .030), np.arange(-half+.13, half-.10, .155), indexing='ij')
    x, y = x.ravel(), y.ravel()+np.where(np.arange(x.size)//x.shape[1] % 2, .07, 0.)
    x, y = x[y < half-.14], y[y < half-.14]
    warm = kit.paint([.26, .115, .065], rng, len(x), .22, .05)
    ash = np.exp(-((x-.40)/.26)**2-(y/.28)**2)[:, None]
    kit.boxes(m, np.stack([x, y, .018+rng.normal(0., .003, len(x))], 1), [.0125, .072, .024],
              warm+(np.array([.085, .078, .072])-warm)*.85*ash, rng, bevel=.004, kind='clay', small=True)
    stone.wall(m, [.125, -half+.02, -.02], Y, X, 2.*half-.04, 1.18, rng, start=0., course=(.13, .22), block=(.18, .42), tone=sooty*1.1, spread=.2)
    # its sides and its top, where it stands before the timbers
    for y in (-half+.02, half-.02):
        kit.flat(m, [[0., y, 0.], [.12, y, 0.], [.12, y, 1.16], [0., y, 1.16]], sooty*.8, 'lime_mortar')
    kit.flat(m, [[0., -half+.02, 1.16], [.125, -half+.02, 1.16], [.125, half-.02, 1.16], [0., half-.02, 1.16]], sooty*.8, 'lime_mortar')
    v, _ = m.arrays()
    v[v[:, 12] == kit.KIND['lime_mortar'], 6:9] = sooty*.62
    return m


def hood(h, plan):
    """Over the hearth a hood of plaster on timber leads the smoke away, and a pot
    can hang below it."""
    if not plan.fire:
        return
    m, rng = h.mesh, h.rng
    a, b, c, e = plan.fire
    end, top = plan.fire_end, SILL+h.high[0]
    wall = c if end > 0 else a
    out = -end
    # it stands on two brackets
    low, high = FLOOR+1.72, top-.02
    f0, f1, b1, e1 = wall+out*.92, wall+out*SHAFT[0], b+.5*(e-b)-SHAFT[1], b+.5*(e-b)+SHAFT[1]
    plaster = lambda: h.coat*[.66, .60, .53]*rng.uniform(.93, 1.05)
    for q in ([(f0, b), (f0, e), (f1, e1), (f1, b1)], [(wall, b), (f0, b), (f1, b1), (wall, b1)], [(f0, e), (wall, e), (wall, e1), (f1, e1)]):
        p = np.array([[*q[0], low], [*q[1], low], [*q[2], high], [*q[3], high]])
        # from the room and from below, where one stoops to the fire
        sheet(m, p if end < 0 else p[[1, 0, 3, 2]], plaster(), h)
        inner = np.array([wall, .5*(b+e), low])+(p-[wall, .5*(b+e), low])*[.86, .86, 1.]
        sheet(m, inner if end > 0 else inner[[1, 0, 3, 2]], plaster()*.16, h, 4)
    dark = lambda: h.oak(1)*[.62, .56, .50]
    for p, q in (((f0, b, low), (f0, e, low)), ((wall, b, low), (f0, b, low)), ((wall, e, low), (f0, e, low))):
        kit.beams(m, [p], [q], .12, .13, dark(), rng, cuts=4, edge=.010, hewn=.004)
    for y in (b, e):
        kit.beams(m, [[wall+out*.03, y, low-.62]], [[wall+out*.70, y, low-.05]], .09, .10, dark(), rng, up=Y, cuts=4, edge=.009, hewn=.003)
    x, y = wall+out*.40, .5*(b+e)
    iron = [.052, .048, .044]
    kit.rods(m, [[x, y-.42, low+.10]], [[x, y+.42, low+.10]], .012, iron, 'iron', 7, .6)
    kit.rods(m, [[x, y, low+.10]], [[x, y, FLOOR+.92]], .006, iron, 'iron', 6, .6)


def sheet(mesh, p, tone, h, n=7):
    """A plastered face between four corners, laid by hand."""
    s, t = np.meshgrid(np.linspace(0., 1., n), np.linspace(0., 1., n), indexing='ij')
    s, t = s[..., None], t[..., None]
    q = (p[0]*(1-s)+p[1]*s)*(1-t)+(p[3]*(1-s)+p[2]*s)*t
    way = kit.unit(np.cross(p[1]-p[0], p[3]-p[0]))
    q = q+h.waves(q.reshape(-1, 3)).reshape(n, n, 1)*way
    normal = kit.unit(np.cross(np.gradient(q, axis=0), np.gradient(q, axis=1)))
    long = np.linalg.norm(p[1]-p[0]), np.linalg.norm(p[3]-p[0])
    soot = 1.-.45*smooth(1.1-1.6*t)*noise(q.reshape(-1, 3)+h.shift, .35, 74).reshape(n, n, 1)
    i, j = np.meshgrid(np.arange(n-1), np.arange(n-1), indexing='ij')
    a = (i*n+j).ravel()
    mesh.add(q, normal, np.concatenate([s*long[0], t*long[1]], -1), tone*soot, 'render',
             np.concatenate([np.stack([a, a+n, a+n+1], 1), np.stack([a, a+n+1, a+1], 1)]), .92)


def smoke(h, plan):
    """What the fire has left on the ceiling and the upper walls."""
    if not plan.fire:
        return
    v, _ = h.mesh.arrays()
    top = SILL+h.high[0]
    p = v[:, :3]
    on = (p[:, 0] > .05) & (p[:, 0] < h.wide-.05) & (p[:, 1] > plan.back-.02) & (p[:, 1] < h.deep-.05) & (p[:, 2] > 1.1) & (p[:, 2] < top)
    q = p[on].astype(float)
    at = np.array([.5*(plan.fire[0]+plan.fire[2]), .5*(plan.fire[1]+plan.fire[3])])
    near = np.exp(-np.hypot(*(q[:, :2]-at).T)/2.4)
    cloud = noise(q+h.shift, .9, 64)
    dark = near*smooth((q[:, 2]+.8*(cloud-.5)-1.3)/1.3)
    v[on, 6:9] *= (1.-dark[:, None]*[.58, .62, .66]).astype('f4')


def build(h, plan):
    """All of it. Its random numbers are its own, so the rest of a house does not
    change with it."""
    kept, h.rng = h.rng, np.random.Generator(h.hand.bit_generator.jumped())
    floor(h, plan)
    ceiling(h, plan)
    walls(h, plan)
    stairs(h, plan)
    hood(h, plan)
    smoke(h, plan)
    chamber(h, plan)
    h.rng = kept
