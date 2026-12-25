"""What stands in the front of a house: its bays, doors, shops and windows.

Nobody shall find the same front twice in one picture, nor one that is only
turned round, so a front is drawn until it is unlike all those near it."""
import numpy as np

BRACES = ('down', 'both', 'up', None)


class Front:
    def __init__(self, posts, heights, rows, brace, every, coat):
        self.posts, self.heights, self.rows = posts, heights, rows
        self.brace, self.every, self.coat = brace, every, coat
        self.marks = [''.join(_mark(p) for p in row) for row in rows]
        # number and order of what it shows, to be read from either side
        self.signs = '|'.join(self.marks), '|'.join(m[::-1] for m in self.marks)


def _mark(p):
    wide = p['b']-p['a']
    return {'door': 'd', 'shop': 's'}.get(p['type']) or ('w' if wide < .8 else 'W' if wide < 1.3 else 'L')


def _steps(a, b):
    """How many marks must change to make one row of marks from another."""
    row = list(range(len(b)+1))
    for i, p in enumerate(a, 1):
        last, row[0] = row[0], i
        for j, q in enumerate(b, 1):
            last, row[j] = row[j], min(row[j]+1, row[j-1]+1, last+(p != q))
    return row[-1]


def unlike(f, g):
    """How different two fronts are. One changed window counts one half."""
    if f.signs[0] in g.signs:
        return 0.
    far = 1.2*abs(len(f.heights)-len(g.heights))+.8*abs(len(f.posts)-len(g.posts))
    for a, b in zip(f.marks, g.marks):
        far += .5*min(_steps(a, b), _steps(a, b[::-1])+.4)
    far += min(1., abs(sum(f.heights)-sum(g.heights))/.6)+.5*(f.coat != g.coat)+.35*(f.brace != g.brace)
    wide = [q.posts[-1]-q.posts[0] for q in (f, g)]
    return far+min(.8, abs(wide[0]-wide[1])/2.)+min(.4, abs(f.every-g.every)*3.)


def _shut(rng, kinds):
    return dict(shut=str(rng.choice(kinds)))


def below(rng, bays, shops, trade):
    """A door in one bay, and in the others what the house lives from."""
    out, door = [], rng.integers(len(bays))
    for i, (a, b) in enumerate(bays):
        a, b = a+.12, b-.12
        wide = b-a
        if i == door:
            d = min(rng.uniform(.88, 1.06), wide-.1)
            left = rng.random() < .5
            l = a+.05 if left else b-.05-d
            hi = rng.uniform(1.82, 2.0)
            own = [dict(type='door', a=l, b=l+d, lo=0., hi=hi)]
            l, r = (l+d+.12, b) if left else (a, l-.12)
            if trade and r-l > 1.25 and rng.random() < .55:
                own.append(dict(type='shop', a=l+.03, b=r-.03, lo=.86, hi=2.02, open=rng.random() < shops))
            elif r-l > .75 and rng.random() < .8:
                many = min(r-l, rng.uniform(.7, 1.2))
                l = l if left else r-many
                own.append(dict(type='window', a=l, b=l+many, lo=rng.uniform(.95, 1.15), hi=1.85,
                                **_shut(rng, ['closed', 'inside', 'open'])))
            out += own if left else own[::-1]
        elif trade and wide > 1.3 and rng.random() < .82:
            if wide > 2.9 and rng.random() < .5:
                cut = a+wide*rng.uniform(.42, .58)
                pairs = [(a+.05, cut-.09), (cut+.09, b-.05)]
            else:
                pairs = [(a+.05, b-.05)]
            out += [dict(type='shop', a=l, b=r, lo=.86, hi=2.02, open=rng.random() < shops) for l, r in pairs]
        elif wide > .9:
            mid, half = .5*(a+b), rng.uniform(.34, .56)
            out.append(dict(type='window', a=mid-half, b=mid+half, lo=rng.uniform(.95, 1.15), hi=1.85,
                            **_shut(rng, ['closed', 'inside'])))
    return out


def above(rng, bays, high):
    """The windows of a room over the street."""
    out, low = [], rng.uniform(.74, .96)
    top, shut = high-rng.uniform(.46, .60), ['closed', 'inside', 'open', 'inside', 'none']
    for a, b in bays:
        a, b = a+.13, b-.13
        wide, kind = b-a, rng.random()
        if wide < .75 or kind < .12:
            continue
        if kind < .52 or wide < 1.5:
            half = rng.uniform(.36, min(.74, .5*wide-.05))
            mid = .5*(a+b)+rng.uniform(-1., 1.)*max(0., min(.35, .5*wide-half-.05))
            spans = [(mid-half, mid+half)]
        elif kind < .74:
            # a long window in two lights with a post between them
            half = min(.5*wide-.03, rng.uniform(.85, 1.25))
            mid = .5*(a+b)
            spans = [(mid-half, mid-.075), (mid+.075, mid+half)]
        elif kind < .88:
            size = rng.uniform(.52, .66)
            spans = [(a+.08, a+.08+size), (b-.08-size, b-.08)]
        else:
            size = rng.uniform(.52, .72)
            spans = [(a+.1, a+.1+size) if rng.random() < .5 else (b-.1-size, b-.1)]
        how = _shut(rng, shut)
        lift = .28 if len(spans) == 1 and spans[0][1]-spans[0][0] < .7 else 0.
        out += [dict(type='window', a=l, b=r, lo=low+lift, hi=top, **how) for l, r in spans]
    return out


def draw(rng, wide, storeys, shops=.55, trade=True):
    n = max(1, int(round(wide/rng.uniform(2.5, 3.9))))
    share = np.cumsum(rng.uniform(.74, 1.28, n))
    posts = np.concatenate([[.11], .11+(wide-.22)*share/share[-1]])
    bays = list(zip(posts[:-1], posts[1:]))
    heights = [rng.uniform(2.36, 2.72)]+[rng.uniform(2.14, 2.52)-.08*i for i in range(storeys-1)]
    rows = [below(rng, bays, shops, trade)]+[above(rng, bays, h) for h in heights[1:]]
    coat = str(rng.choice(['white', 'buff', 'daub', 'ochre', 'rose'], p=[.44, .26, .17, .09, .04]))
    return Front(posts, heights, rows, BRACES[int(rng.choice(4, p=[.42, .22, .20, .16]))], rng.uniform(.46, .78), coat)


def choose(rng, near, *how, **more):
    """A front that stands nowhere in sight."""
    best, most = None, -1.
    for _ in range(40):
        it = draw(rng, *how, **more)
        gap = min((unlike(it, other) for other in near), default=9.)
        if gap > most:
            best, most = it, gap
        if gap > 2.4:
            break
    return best, most
