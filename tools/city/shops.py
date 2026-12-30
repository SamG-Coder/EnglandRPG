"""The shops of York behind their counters.

Every open shop gets the room of one trade: limed walls close behind the front,
a shelf or a rail with goods, the tools, a bench with something half done on it,
and goods on the board over the street. What stands there are copies of the
pieces in stock.py, so many shops cost little. Which trade sits where, and what
of it is where, is drawn for each shop by itself, and no shop has the trade of
one that can be seen beside it. docs/history/york.md says what is evidence."""
import numpy as np

import furniture as made
import kit
import signs
import stock
import street
import tackle
import wares
import within
from furniture import X, Y
from kit import OAK, UP

FLOOR = within.FLOOR             # of a house, see House.plinth
BEHIND = .45                     # how far from the board he stands who sells
SILL = .22                       # what Face counts its heights from
BENCH = .86
PLASTER = .016                   # so far back that no wave of it covers the timber
HANGS = .030                     # just before the posts
APART, SIGHT = 16., 36.          # metres within which no trade, or seldom, comes twice

DYES = wares.DYES
LIME = np.array([.83, .80, .73])  # washed anew, as white as it gets
dyed = lambda make: lambda rng, k: make(rng, DYES[k % len(DYES)])
plain = lambda make, *args: lambda rng, k: make(rng, *args)


def middle(make):
    """The same with its middle over the origin."""
    def drawn(rng, k):
        v, _ = (mesh := make(rng)).arrays()
        v[:, 0] -= .5*(v[:, 0].min()+v[:, 0].max())
        return mesh
    return drawn


FOLDED = .060, .092, .074, .100, .066, .086, .070, .096     # how high each lies
BOWLS = [(1, .150, .42), (3, .100, .62), (5, .085, .62), (2, .120, .50), (6, .068, .70), (2, .100, .62, True), (1, .110, .80), (4, .075, .55, True)]
WARE = [('jar', 'buff'), ('jar', 'grey'), ('jar', 'red'), ('pan', 'red'), ('pan', 'buff'), ('pan', 'olive')]

# how many there are of it, half its width and depth, and what makes one
# what hangs from the butcher's hooks
MEAT = 'side', 'haunch', 'hung shoulder', 'hung shank', 'bare hook'
STOCK = {
    'side': (3, .18, .10, plain(stock.side)),
    'haunch': (3, .12, .09, plain(stock.haunch)),
    'hung shoulder': (3, .11, .09, lambda rng, k: stock.hooked(stock.shoulder(rng))),
    'hung shank': (3, .09, .08, lambda rng, k: stock.hooked(stock.shank(rng, (1., .72, .86)[k]))),
    'bare hook': (1, .05, .03, plain(stock.bare)),
    'joint': (6, .125, .10, lambda rng, k: stock.joint(rng, (.060, .078, .092, .070, .100, .084)[k])),
    'shoulder': (3, .21, .12, plain(stock.shoulder)),
    'ribs': (3, .14, .14, plain(stock.ribs)),
    'chops': (3, .15, .07, plain(stock.chops)),
    'shank': (4, .19, .085, lambda rng, k: stock.shank(rng, (1., .64, .86, .74)[k])),
    'puddings': (2, .09, .06, plain(stock.puddings)),
    'chopping block': (2, .28, .28, plain(stock.chopping)),
    'cutting': (2, .33, .20, plain(stock.cutting)),
    'brine tub': (1, .33, .33, plain(stock.brine)),
    'brown loaf': (6, .115, .115, lambda rng, k: stock.loaf(rng, False, k % 4, (1., 1.12, 1.)[k % 3])),
    'long loaf': (3, .165, .10, lambda rng, k: stock.loaf(rng, False, (3, 1, 0)[k], (1.5, 1.35, 1.62)[k])),
    'loaves': (4, .20, .20, plain(stock.loaves)),
    'white loaf': (6, .078, .078, lambda rng, k: stock.loaf(rng, True, (2, 0, 1, 2, 3, 1)[k], (1., 1.1, 1.25)[k % 3])),
    'white loaves': (3, .14, .14, plain(stock.loaves, True)),
    'batch': (2, .48, .20, plain(stock.batch)),
    'dough trough': (1, .50, .28, plain(stock.trough)),
    'peel': (2, .12, .36, plain(stock.peel)),
    'flour': (2, .28, .28, plain(stock.flour)),
    'sieve': (1, .20, .20, plain(stock.sieve)),
    'scales': (2, .32, .10, plain(stock.scales)),
    'low shoes': (5, .15, .14, lambda rng, k: stock.shoes(rng, .085+.02*(k % 3))),
    'high shoes': (4, .16, .14, lambda rng, k: stock.shoes(rng, .17+.045*(k % 3))),
    'lasts': (2, .14, .10, plain(stock.lasts)),
    'hide': (4, .40, .06, plain(stock.hide)),
    'rolled hides': (2, .14, .32, plain(stock.rolled)),
    'shoemaking': (2, .31, .20, middle(stock.shoemaking)),
    'folded cloth': (8, .165, .20, lambda rng, k: stock.folded(rng, DYES[k % len(DYES)], FOLDED[k])),
    'bolt': (6, .066, .28, dyed(stock.bolt)),
    'drape': (6, .30, .08, dyed(stock.drape)),
    'measuring': (3, .62, .21, lambda rng, k: stock.measuring(rng, DYES[(1, 3, 6)[k]])),
    'cloak': (5, .24, .10, lambda rng, k: stock.gown(rng, DYES[k % len(DYES)], k % 2 == 0)),
    'coat': (4, .35, .14, lambda rng, k: stock.cote(rng, DYES[(5, 1, 3, 6)[k]], 1 if k == 2 else 2)),
    'sewing': (3, .47, .20, lambda rng, k: stock.sewing(rng, DYES[(3, 1, 0)[k]])),
    'bits': (2, .48, .14, plain(stock.bits)),
    'spurs': (2, .45, .14, plain(stock.spurs)),
    'ironware': (4, .25, .17, plain(stock.ironware)),
    'anvil': (2, .33, .24, plain(stock.anvil)),
    'tool rack': (3, .41, .06, plain(stock.rack)),
    'girdles': (4, .42, .14, plain(stock.girdles)),
    'coiled girdle': (6, .065, .075, plain(stock.coil)),
    'studding': (2, .42, .16, plain(stock.studding)),
    'purse': (3, .13, .08, lambda rng, k: wares.scrip(rng, stock.HIDES[(0, 4, 2)[k]])),
    'candle rod': (3, .34, .03, lambda rng, k: stock.rod(rng, (.0095, .0080, .0105)[k])),
    'drying candles': (2, .42, .24, plain(stock.drying)),
    'tallow vat': (1, .34, .30, plain(stock.vat)),
    'candles': (4, .062, .15, plain(stock.candles)),
    'cord': (3, .095, .095, plain(stock.cord)),
    'wax': (2, .17, .12, plain(stock.wax)),
    'jug': (6, .11, .11, lambda rng, k: stock.jug(rng, (.070, .092, .108, .080, .114, .086)[k], ('green', 'buff', 'olive', 'buff', 'green', 'olive')[k])),
    'crock': (6, .10, .10, lambda rng, k: stock.crock(rng, (.088, .066, .096, .080, .102, .072)[k], *WARE[k])),
    'big crock': (3, .16, .16, lambda rng, k: stock.crock(rng, .15, *WARE[k])),
    'crate': (1, .44, .38, middle(stock.crate)),
    'bowls': (8, .125, .125, lambda rng, k: stock.bowls(rng, *BOWLS[k])),
    'dish': (2, .12, .12, plain(wares.dish)),
    'ladles': (2, .09, .09, plain(stock.ladles)),
    'lathe': (2, .66, .50, plain(stock.lathe)),
    'roughouts': (2, .25, .24, plain(stock.roughouts)),
    'knives': (3, .37, .06, plain(stock.knives)),
    'sheaths': (2, .09, .05, plain(stock.sheaths)),
    'cutlery': (3, .24, .16, plain(stock.cutlery)),
    'grindstone': (1, .40, .28, plain(stock.whetstone)),
    'hafting': (2, .25, .18, plain(stock.hafting)),
    'bench': (3, .57, .25, plain(stock.bench, 1.12)),
    'long bench': (3, .78, .26, plain(stock.bench, 1.55, .54)),
    'shelf': (3, .48, .14, plain(made.shelf, .94, .28)),
    'long shelf': (3, .70, .14, plain(made.shelf, 1.38, .28, 'elm')),
    'stool': (4, .18, .18, plain(made.stool)),
    'chest': (3, .48, .24, lambda rng, k: made.chest(rng, .92, .42, .46, ('clamped', 'boarded', 'bound')[k])),
    'cask': (2, .27, .27, lambda rng, k: street.cask(rng, .72, .25)),
    'tub': (2, .30, .30, plain(made.tub)),
    'basket': (2, .23, .23, plain(street.basket, .30, .22)),
    'block': (2, .19, .19, lambda rng, k: tackle.block(rng, .42+.07*k, .165+.012*k)),
    'broom': (2, .14, .36, lambda rng, k: made.leaning(made.broom(rng), [0., -.32, 0.], [0., -.05, 1.42])),
    'tallies': (3, .10, .06, plain(stock.reel)),
    'straw': (2, .50, .40, plain(street.litter, 110)),
    'cuttings of hide': (2, .70, .40, plain(stock.offcuts, stock.HIDES)),
    'cuttings of cloth': (2, .70, .40, plain(stock.offcuts, DYES, .75, 60, (.010, .045), 'wool')),
}

# Made by hand and sold by the piece: these stand mixed, in all their sizes.
MIXED = {'jug': (.80, 1.10), 'crock': (.76, 1.14), 'bowls': (.84, 1.06), 'dish': (.80, 1.05), 'brown loaf': (.84, 1.06), 'long loaf': (.84, 1.03),
         'white loaf': (.84, 1.08), 'joint': (.88, 1.05), 'shank': (.90, 1.04), 'shoulder': (.88, 1.04), 'ribs': (.90, 1.04), 'chops': (.90, 1.04), 'wax': (.62, 1.04), 'cord': (.80, 1.05)}


class Shop:
    """One open shop, in the axes of its house: x along the front, y inwards
    from it and z up."""

    def __init__(self, city, h, p, origin, along, trade, rng, size=1.):
        # The copies of a house may be a little larger or smaller than it.
        self.size = size
        self.city, self.h, self.p, self.rng = city, h, p, rng
        a = kit.unit(np.asarray(along, float)[:2])
        self.turn = np.array([[a[0], -a[1]], [a[1], a[0]]])
        self.yaw, self.origin = float(np.arctan2(a[1], a[0])), np.asarray(origin, float)
        self.left, self.right = max(p['a']-.10, .13), min(p['b']+.10, h.wide-.13)
        self.deep = min(rng.uniform(1.50, 1.90), h.deep-.6)
        self.top = SILL+h.high[0]-.02
        self.mesh, self.trade, self.last = kit.Mesh(), trade, {}
        self.taken, self.sells = [], None
        mid = .5*(self.left+self.right)
        door = min(getattr(h, 'doors', ()), default=mid, key=lambda x: abs(x-mid))
        self.side = int(np.sign(door-mid))
        self.start = .40 if self.side else self.left+.12
        self.stop = self.start+.82
        self.back = self.left+.12 if self.side else self.stop+.09
        self.display = False
        # Two open boards can be only a stud apart. Allow for the plaster
        # of the next room behind the reveal without moving either board.
        self.partition = self.left if self.side < 0 else self.right
        self.space = .73
        # Where one can go into the house its plan has the wall behind the shop, and
        # says from where one comes in.
        self.plan = getattr(h, 'plan', None)
        if self.plan:
            k = min(range(len(self.plan.shops)), key=lambda k: abs(self.plan.shops[k]['a']-p['a']))
            self.side, self.deep = self.plan.ways[k], within.SHOP
            self.start = .40 if self.side else self.left+.12
            self.stop = self.start+.82
            self.back = self.left+.12 if self.side else self.stop+.09
            self.partition = self.left if self.side < 0 else self.right
        elif self.side:
            for other in getattr(h, 'shops', ()):
                gap = other['a']-self.partition if self.side > 0 else self.partition-other['b']
                if gap > 0.:
                    self.space = min(self.space, gap-.13)
            if self.space < .09:
                self.partition -= self.side*(.09-self.space)
                self.space = .09
        self.joiner = np.random.Generator(rng.bit_generator.jumped())

    # places

    def put(self, name, x, y, z, turn=0., scale=1., slope=0.):
        """A copy of a piece. No kind comes twice in a row in one shop. slope is
        how much what it lies on rises towards the back."""
        many, _, _, make = STOCK[name]
        k = int(self.rng.integers(many))
        if many > 1 and k == self.last.get(name):
            k = (k+1) % many
        self.last[name] = k
        if self.display:
            # In a narrow room with a rear door the goods turn onto the right wall.
            x, y, turn = self.right+y-self.deep, self.deep-x, turn-.5*np.pi
        lean = np.array(self.h.tilt)*max(z-.2, 0.)
        at = np.append(self.turn@(np.array([x, y])+lean), z)*self.size+self.origin
        title = f'Shop {name} {k+1}'
        self.city.prototype(title, lambda: wares.righted(make(self.city.lone(title), k))).append(
            [*at, self.yaw+turn, scale*self.size, *(self.turn@np.array([0., slope]))])

    def free(self, x, y, half, deep, keep=.02):
        """Whether the floor is still empty there, and if so it is no longer."""
        if self.display:
            x, y, half, deep = self.right+y-self.deep, self.deep-x, deep, half
        box = np.array([x-half, y-deep, x+half, y+deep])
        if self.sells is not None and self.blocks(box):
            return False
        return self.reserve(box, keep)

    def reserve(self, box, keep=.02):
        if box[0] < self.left+.02 or box[2] > self.right-.02 or box[1] < .03 or box[3] > self.deep:
            return False
        for q in self.taken:
            if (box[:2] < q[2:]-keep).all() and (q[:2] < box[2:]-keep).all():
                return False
        self.taken.append(box)
        return True

    def blocks(self, box):
        """Would a loose piece shut the door?"""
        if self.side:
            by = box[0] < self.partition+.22 if self.side < 0 else box[2] > self.partition-.22
            return by and box[1] < self.stop and box[3] > self.start
        return box[3] > self.deep-.24 and box[0] < self.stop

    def seller(self, side=.25):
        """Where he stands who sells: behind the board and as near to its middle
        as the floor allows, or behind the bench if that stands at the front.
        His place is kept before anything loose is put on the floor."""
        if self.sells is not None:
            return self.sells
        mid, wide = .5*(self.left+self.right), .5*(self.right-self.left)-side-.03
        for y in np.arange(BEHIND, self.deep-side, .05):
            for x in sorted(np.arange(-wide, wide+.01, .05), key=abs):
                if self.free(mid+x, y, side, side):
                    self.sells, self.kept = np.array([mid+x, y]), self.taken[-1]
                    return self.sells
        return None

    def floor(self, name, where='back', loose=True):
        """Something on the floor at a wall, where there is room for it."""
        self.seller()
        rng, (_, half, deep, _) = self.rng, STOCK[name]
        for _ in range(12):
            if where == 'back':
                x, y, turn = rng.uniform(self.left+half, max(self.left+half+.01, self.right-half)), self.deep-deep-.03, 0.
                room = half, deep
            else:
                side = -1. if rng.random() < .5 else 1.
                x = self.left+deep+.04 if side < 0. else self.right-deep-.04
                y, turn = rng.uniform(.75, max(.76, self.deep-half)), -side*.5*np.pi
                room = deep, half
            # Only the potter's crate is allotted before his bench. Reserve
            # its original place even if the threshold must be left empty.
            w, d = room
            box = np.array([x-w, y-d, x+w, y+d])
            blocked = self.blocks(box)
            if blocked and name != 'crate':
                continue
            if self.reserve(box):
                if blocked:
                    return False
                self.put(name, x, y, FLOOR, turn+(rng.uniform(-.25, .25) if loose else 0.))
                return True
        return False

    def row(self, names, x0, x1, y, z, depth, slope=0., gone=.12, back=False, loose=.12):
        """Fill a board from x0 to x1 with goods, kind by kind, row behind row.
        Here and there one has been sold. The number there is given back."""
        rng, x, name, left, there, used = self.rng, x0, None, 0, 0, {}
        while True:
            if left <= 0 or x+2.*STOCK[name][1] > x1:
                # the kinds of which there is least so far, and not the last one again
                fit = [n for n in names if x+2.*STOCK[n][1] <= x1]
                fit = [n for n in fit if n != name] or fit
                fit = [n for n in fit if used.get(n, 0) <= min(used.get(m, 0) for m in fit)]
                if not fit:
                    return there
                name = fit[int(rng.integers(len(fit)))]
                used[name] = used.get(name, 0)+1
                two = 4.*STOCK[name][2] <= depth+.03
                left = int(rng.integers(1, 2 if two else 3) if name in MIXED else rng.integers(2, 6))
            _, half, deep, _ = STOCK[name]
            rows = max(1, int((depth+.03)//(2.*deep)))
            pitch = depth/rows
            for r in range(rows):
                if rng.random() < gone:
                    continue
                q = y+(r+.5)*pitch if not back else y+depth-(r+.5)*pitch
                full = half < .13 and deep < .13 and abs(half-deep) < .012
                turn = rng.uniform(0., 6.28) if full else rng.normal(0., loose)
                there += 1
                q += rng.uniform(-.8, .8)*max(.5*pitch-deep, 0.)
                self.put(name, x+half+rng.normal(0., .009), q+rng.normal(0., .008), z+slope*(q-y), turn, rng.uniform(*MIXED.get(name, (.93, 1.04))), slope)
            x += 2.*half+rng.uniform(.004, .040)+rng.uniform(.04, .13)*(rng.random() < .2)
            left -= 1

    def counter(self, names, gone=.15):
        """Goods on the board that is let down over the street."""
        p = self.p
        out = p['drop']-.05
        there = p['a']+.15, p['b']-.15, -.05-out, SILL+p['lo']-.004-.03*(out+.02), out, .03
        if self.row(names, *there, gone) < 2:
            self.row(names, *there, 0.)

    def shelves(self, names, x, rows=(1.22, 1.62), long=False, gone=.12):
        """Boards on the back wall with goods on them."""
        name = 'long shelf' if long else 'shelf'
        half = STOCK[name][1]
        for z in rows:
            z = FLOOR+z+self.rng.uniform(-.03, .03)
            self.put(name, x, self.deep-HANGS, z)
            self.row(names, x-half+.03, x+half-.02, self.deep-.29, z, .27, gone=gone, back=True)

    def wall(self, name, x, z):
        self.put(name, x, self.deep-HANGS, FLOOR+z)

    def beside(self, name, z, side=None, y=None):
        """Something on a side wall. The side is given back."""
        rng, half = self.rng, STOCK[name][1]
        side = side or (-1. if rng.random() < .5 else 1.)
        if self.side:
            side = -self.side
        elif self.right-self.back < 1.6:
            side = -1.
        y = y if y is not None else rng.uniform(min(.55+half, self.deep-half-.1), self.deep-half-.08)
        self.put(name, self.left+HANGS if side < 0. else self.right-HANGS, y, FLOOR+z, -side*.5*np.pi)
        return side

    def bench(self, work, stool=.5):
        """The bench, in the light of the front, along a wall or free in the
        room, and the work on it."""
        rng, wide = self.rng, self.right-self.left
        name = 'long bench' if wide > 2.1 and rng.random() < .6 else 'bench'
        _, half, deep, _ = STOCK[name]
        top = FLOOR+BENCH
        if self.sells is not None:
            # the bench is placed first, and he beside it
            self.taken = [q for q in self.taken if q is not self.kept]
            self.sells = None
        way = rng.choice(['front', 'side', 'free'], p=[.5, .25, .25])
        if way == 'side' and (wide < 1.9 or 2.*half > self.deep-.5) or way == 'free' and self.deep < 1.85:
            way = 'front'
        slack = max(.5*wide-half-.06, 0.)
        if way == 'side':
            side = -1. if rng.random() < .5 else 1.
            x, y, turn = self.left+deep+.05 if side < 0. else self.right-deep-.05, .5*self.deep-.1, -side*.5*np.pi
            if side == self.side:
                x, turn = self.left+self.right-x, -turn
            self.free(x, y, deep, half)
        else:
            q, turn = rng.uniform(-slack, slack), 0.
            if way == 'front' and 2.*slack > .56:
                # against a wall, so that there is room to sell beside it
                q = np.copysign(slack, q)
            x = .5*(self.left+self.right)+q
            y = .13+deep if way == 'front' else rng.uniform(1., 1.15)
            self.free(x, y, half, deep)
        self.put(name, x, y, FLOOR, turn)
        self.seller()
        spin = np.array([[np.cos(turn), -np.sin(turn)], [np.sin(turn), np.cos(turn)]])
        spare = half-STOCK[work][1]-.04
        s = rng.uniform(-spare, spare) if spare > 0. else 0.
        self.put(work, *(np.array([x, y])+spin@[s, 0.]), top, turn+rng.normal(0., .05))
        if rng.random() < stool:
            q = np.array([x, y])+spin@[rng.uniform(-.3, .3), (1. if way == 'front' else -1.)*(deep+.24)]
            if self.free(*q, .18, .18):
                self.put('stool', *q, FLOOR, rng.uniform(0., 6.28))
        # what is left of the bench has something else on it
        return (np.array([x, y]), spin, half, s, STOCK[work][1], top, turn)

    def also(self, bench, name):
        """One more thing on the bench, beside the work."""
        at, spin, half, s, busy, top, turn = bench
        wide = STOCK[name][1]
        for side in self.rng.permutation([-1., 1.]):
            q = s+side*(busy+wide+.02)
            if abs(q)+wide < half+.02:
                self.put(name, *(at+spin@[q, self.rng.uniform(-.06, .08)]), top, turn+self.rng.uniform(-.6, .6))
                return

    def rail(self, names, y, z, chance=.8, clear=0.):
        """A pole from wall to wall with things hung on it. clear leaves its
        middle free."""
        rng = self.rng
        wood = made.wood('oak', rng)
        kit.rods(self.mesh, [[self.left-.02, y, z]], [[self.right+.02, y, z+rng.uniform(-.012, .012)]], .017, wood, 'bark', 9, rng=rng)
        x = self.back if not self.side and y > .5 else self.left+.06
        mid, deck, last = .5*(self.left+self.right), [], ''
        while True:
            # each thing once before one comes again, and never beside its like
            deck = deck or [names[k] for k in rng.permutation(len(names))]
            name = deck.pop(next((k for k, q in enumerate(deck) if q != last), 0))
            last = name
            half = STOCK[name][1]
            if x+2.*half > self.right-.04:
                return
            if rng.random() < chance and abs(x+half-mid) > clear:
                meat = name in MEAT
                self.put(name, x+half, y+.01, z-.052 if meat else z+.012, rng.normal(0., .38 if meat else .10), rng.uniform(.80, 1.06) if meat else rng.uniform(.92, 1.05))
            x += 2.*half+rng.uniform(.02, .16)

    # the room itself

    def shell(self):
        """Limed walls close behind the front, with their timbers."""
        h, rng, m = self.h, self.rng, self.mesh
        high, deep, a, b = self.top-FLOOR, self.deep, self.left, self.right
        lime = LIME*rng.uniform(.95, 1.02)*[1., rng.uniform(.98, 1.), rng.uniform(.94, 1.)]
        cut = .5*deep+rng.uniform(-.15, .15)
        for x, turned in ((a, False), (b, True)):
            opening = self.side == (1 if turned else -1)
            if opening:
                x = self.partition
            for q0, q1 in ((0., cut), (cut, deep)):
                o = [x, q1 if turned else q0, FLOOR]
                first = len(m.parts)
                kit.panels(m, [o], -Y if turned else Y, UP, q1-q0, high, lime*rng.uniform(.97, 1.02), rng, h.waves, size=.36)
                if opening:
                    # Keep the draws for both panels: the trade uses the same
                    # stream. Gather each panel and its cracks to its jamb.
                    l, r = (0., self.start) if not q0 else (self.stop, deep)
                    for v in m.parts[first:]:
                        v[:, 1] = l+(v[:, 1]-q0)*(r-l)/(q1-q0)
        # posts, a rail and the beams under the floor above
        oak = lambda k: h.oak(k)*.9
        n = max(2, int(round((b-a)/1.15))+1)
        x = np.linspace(a+.05, b-.05, n)+np.append(np.append(0., rng.normal(0., .05, n-2)), 0.)
        # hardly thicker than the plaster, so that nothing hung on them is cut
        if not self.side:
            x = np.linspace(self.stop, b-.05, n)
        rows = [[q, deep+.012, .5*(FLOOR+self.top)] for q in x]
        for side, q in ((-1, a-.008), (1, b+.008)):
            # In the pierced wall this upright doubles the near jamb.
            rows.append([self.partition if self.side == side else q, self.start if self.side == side else cut,
                         .5*(FLOOR+self.top)])
        half = [[.055, .035, .5*high]]*n+[[.030, .055, .5*high]]*2
        kit.boxes(m, rows, half, oak(n+2), rng, bevel=.006, kind='timber', lay=2)
        z = FLOOR+rng.uniform(.88, 1.02)
        edge = a if self.side else self.stop
        kit.boxes(m, [[.5*(edge+b), deep+.018, z]], [[.5*(b-edge), .030, .045]], oak(1), rng, bevel=.005, kind='timber', lay=0)
        k = max(2, int(round((b-a)/.62)))
        x = a+(b-a)*(np.arange(k)+.5)/k
        # The front is all the light there is, so the ceiling is limed as well,
        # beams and all, and so is the wall over the opening.
        kit.boxes(m, [[q, .5*deep, self.top-.05] for q in x], [[.050, .5*deep, .060]]*k, lime*rng.uniform(.86, .96, (k, 1)), rng, bevel=.007, kind='timber', lay=1)
        z = self.top-.004
        kit.flat(m, [[a, 0., z], [a, deep+PLASTER, z], [b, deep+PLASTER, z], [b, 0., z]], lime*.95, 'render')
        low = SILL+self.p['hi']+.16
        if z-low > .05:
            kit.flat(m, [[b, .15, low], [a, .15, low], [a, .15, z], [b, .15, z]], lime*.95, 'render')
        self.doorway(lime)
        if not self.side:
            kit.panels(m, [[a, deep+PLASTER, FLOOR]], X, UP, self.start-a, high, lime, self.joiner, h.waves)
            a = self.stop
        # A pole and its hanging goods stay level below the settling ceiling.
        self.shell_count = m.count
        # what shines by its fire after dark is the back wall. See house.lamplight
        tall_, wide = .5*high, .5*(b-a)
        share = (float(np.clip(np.round(tall_/wide*5.)/5., .4, 2.)) if self.side else
                 np.ceil(tall_/wide*5.)/5.)
        v = int(rng.integers(2))
        name = f'Shop wall {share:.1f} {v+1}'
        self.city.roles[name] = 'lit_room'
        size = max(wide, tall_/share)
        centre = np.array([.5*(a+b), deep+PLASTER])+np.array(h.tilt)*(self.top-size*share-.2)
        self.city.prototype(name, lambda: back_wall(share, self.city.lone(name))).append(
            [*(np.append(self.turn@centre, self.top-size*share)*self.size+self.origin), self.yaw, size*self.size,
             0., 0.])

    def doorway(self, lime):
        """A low threshold, two jambs and a ledged door into the passage.
        Work in the plane of the partition with the shop in front of it."""
        m, rng = self.mesh, self.joiner
        l, r = self.start, self.stop
        if self.side:
            o, u, n = self.partition*X+l*Y, Y, -self.side*X
        else:
            o, u, n = l*X+(self.deep+PLASTER)*Y, X, -Y
        wide, head = r-l, FLOOR+1.86
        at = lambda s, z, d=0.: o+s*u+z*UP+d*n
        axes = np.stack([u, n, UP], 1)
        oak = getattr(self.h, 'tone', OAK)
        kit.boxes(m, [at(x, .5*(self.top+FLOOR)) for x in (0., wide)],
                  [.06, .072, .5*(self.top-FLOOR)], kit.paint(oak, rng, 2), rng, axes, .009, 'timber', lay=2)
        # Where one goes through, the sill lies in the floor.
        low = -.032 if self.plan else .026
        kit.boxes(m, [at(wide*.5, head+.068), at(wide*.5, FLOOR+low)],
                  [[wide*.5, .081, .072], [wide*.5, .10, .034]], kit.paint(oak, rng, 2), rng, axes, .008, 'timber', lay=0)
        lintel = [at(0., head+.08), at(wide, head+.08), at(wide, self.top), at(0., self.top)]
        kit.flat(m, lintel[::-1] if self.side > 0 else lintel, lime*.84, 'render')
        if self.plan:
            return
        # Another board can share this partition. In that case the leaf
        # opens into this room and one sees only the dark reveal behind it.
        space = self.space
        for s in (0., wide):
            q = [at(s, FLOOR), at(s, FLOOR, -space), at(s, head, -space), at(s, head)]
            kit.flat(m, q if (s == 0.) != (self.side > 0) else q[::-1], lime*.043, 'render')
        q = [at(0., FLOOR, -space), at(wide, FLOOR, -space), at(wide, head, -space), at(0., head, -space)]
        kit.flat(m, q[::-1] if self.side > 0 else q, [.016, .012, .009], 'timber')
        ceiling = [at(0., head), at(wide, head), q[2], q[3]]
        kit.flat(m, ceiling if self.side > 0 else ceiling[::-1], oak*.5, 'timber')
        # Swing from the near jamb. Leave a clear view past the latch edge.
        angle = .98 if not self.side else rng.uniform(.28, .40) if space > .65 else -.22
        along = np.cos(angle)*u-np.sin(angle)*n
        face = np.sin(angle)*u+np.cos(angle)*n
        hinge = at(.055, 0., -.008)
        axes = np.stack([along, face, UP], 1)
        step = (wide-.12)/4.
        kit.boxes(m, [hinge+(i+.5)*step*along+UP*(FLOOR+.967) for i in range(4)],
                  [.5*step-.002, .018, .894], kit.paint([.24, .13, .06], rng, 4, .16), rng, axes, .003, 'timber', lay=2)
        kit.boxes(m, [hinge+along*.295+face*.022+UP*z for z in (.47, 1.59)],
                  [.295, .005, .023], [.064, .056, .049], rng, axes, .002, 'iron')

    def done(self, mesh):
        """Its own timbers lean as the house does and join its row."""
        v, _ = self.mesh.arrays()
        self.h.sink(v[:self.shell_count])
        v[:, :2] += np.maximum(v[:, 2:3]-.2, 0.)*np.array(self.h.tilt)
        v[:, :3] *= self.size
        mesh.join(self.mesh.placed(self.origin, self.turn[:, 0]))


def back_wall(tall, rng, white=1.):
    """Limewash two metres wide, seen from -y."""
    mesh = kit.Mesh()
    shift = rng.uniform(0., 90., 3)
    waves = lambda p: .012*(stock.noise(p+shift, .55, 71)-.5)+.005*(stock.noise(p+shift, .19, 72)-.5)
    kit.panels(mesh, [[-1., 0., -tall]], X, UP, 2., 2.*tall, LIME*white*rng.uniform(.96, 1.01), rng, waves, size=.16)
    return mesh


# the trades

def spread(s, *units):
    """Units for the back wall side by side: how wide each is, and what draws it
    round a middle. Those for which there is no room are left out."""
    rng = s.rng
    left, right = s.back, s.right-.12
    turn = not s.side and right-left < 1.45
    if turn:
        left, right = .04, s.deep-.08
    units = [units[i] for i in rng.permutation(len(units))]
    use, wide = [], 0.
    for w, draw in units:
        if wide+w <= right-left:
            use.append((w, draw))
            wide += w
    if not use:
        return
    slack = (right-left-wide)/(len(use)+1)
    x = left+slack
    for w, draw in use:
        s.display = turn
        draw(x+.5*w+rng.uniform(-.4, .4)*slack)
        s.display = False
        x += w+slack


def some(s, *things, most=3):
    """A few of these things on the floor along the walls."""
    for i in s.rng.permutation(len(things))[:most]:
        s.floor(things[i], 'back' if s.rng.random() < .6 else 'side')


def butcher(s):
    s.counter(['joint', 'shoulder', 'ribs', 'shank', 'shoulder', 'chops', 'ribs'], .10)
    s.rail(['side', 'hung shoulder', 'bare hook', 'side', 'hung shank', 'haunch'], s.deep-.18, FLOOR+1.98, .92)
    s.rail(['haunch', 'puddings', 'hung shank'], .20, SILL+s.p['hi']-.02, .55, .30)
    b = s.bench('cutting', 0.)
    s.also(b, 'joint')
    s.floor('chopping block', 'side')
    some(s, 'brine tub', 'tub', 'straw', 'basket', most=2)
    s.beside('scales' if s.rng.random() < .5 else 'tallies', 1.75)


def baker(s):
    s.counter(['brown loaf', 'white loaf', 'long loaf', 'loaves', 'brown loaf', 'white loaves', 'long loaf'], .10)
    low = s.rng.uniform(1.15, 1.25)
    spread(s, (1.45, lambda x: s.shelves(['brown loaf', 'long loaf', 'loaves'], x, (low, low+.38), True, .2)),
           (1.0, lambda x: s.shelves(['white loaf', 'white loaves', 'brown loaf'], x, (low+.1, ), gone=.3)),
           (.45, lambda x: s.wall('scales', x, 1.95)))
    b = s.bench('batch', .2)
    s.also(b, 'sieve')
    s.floor('dough trough', 'back', False)
    some(s, 'flour', 'flour', 'peel', 'basket', 'tub')


def cordwainer(s):
    s.counter(['low shoes', 'high shoes', 'low shoes'], .22)
    spread(s, (1.0, lambda x: s.shelves(['low shoes', 'high shoes'], x, (1.18, 1.60), gone=.2)),
           (.85, lambda x: s.wall('hide', x, 2.02)), (.32, lambda x: s.wall('lasts', x, 1.85)), (.85, lambda x: s.wall('hide', x, 1.96)))
    b = s.bench('shoemaking', 1.)
    s.also(b, 'low shoes')
    s.put('cuttings of hide', .5*(s.left+s.right), .75, FLOOR+.001, s.rng.uniform(0., 6.28), min(1., (s.right-s.left)/1.7))
    s.beside('lasts', 1.80)
    some(s, 'rolled hides', 'tub', 'chest', 'basket')


def draper(s):
    s.counter(['folded cloth', 'folded cloth', 'bolt'], .12)
    spread(s, (1.45, lambda x: piles(s, x, True)), (.62, lambda x: s.wall('drape', x, 2.02)), (.62, lambda x: s.wall('drape', x, 1.95)),
           (.62, lambda x: s.wall('drape', x, 2.08)))
    s.bench('measuring', .3)
    s.beside('drape', 2.0)
    some(s, 'chest', 'chest', 'stool', most=2)


def piles(s, x, long):
    """Whole cloths on deep shelves, in piles."""
    for z in (.98, 1.40):
        s.put('long shelf' if long else 'shelf', x, s.deep-HANGS, FLOOR+z)
        for q in np.arange(-.50, .51, .335):
            top = FLOOR+z
            for _ in range(int(s.rng.integers(1, 4))):
                size = s.rng.uniform(.76, .84)
                s.put('folded cloth', x+q+s.rng.normal(0., .010), s.deep-.175+s.rng.normal(0., .008), top, s.rng.normal(0., .05), size)
                top += .93*size*FOLDED[s.last['folded cloth']]


def tailor(s):
    s.counter(['folded cloth', 'bolt'], .3)
    spread(s, (.76, lambda x: s.wall('coat', x, 2.02)), (.5, lambda x: s.wall('cloak', x, 1.86)), (.5, lambda x: s.wall('cloak', x, 1.92)),
           (1.0, lambda x: s.shelves(['folded cloth'], x, (1.15, ), gone=.2)), (.76, lambda x: s.wall('coat', x, 1.94)))
    s.bench('sewing', .8)
    s.put('cuttings of cloth', .5*(s.left+s.right), .8, FLOOR+.001, s.rng.uniform(0., 6.28), min(1., (s.right-s.left)/1.7))
    s.beside('cloak', 1.85)
    some(s, 'chest', 'basket', 'stool', most=2)


def lorimer(s):
    s.counter(['ironware'], .15)
    spread(s, (.98, lambda x: s.wall('bits', x, 1.82)), (.92, lambda x: s.wall('spurs', x, 1.70)), (.86, lambda x: s.wall('tool rack', x, 1.45)),
           (.98, lambda x: s.wall('bits', x, 1.68)))
    b = s.bench('ironware', .4)
    s.also(b, 'coiled girdle')
    s.floor('anvil', 'side')
    s.beside('tool rack', 1.5)
    some(s, 'tub', 'basket', 'block', 'chest', most=2)


def girdler(s):
    s.counter(['coiled girdle'], .2)
    spread(s, (.86, lambda x: s.wall('girdles', x, 1.90)), (.86, lambda x: s.wall('girdles', x, 1.98)), (.3, lambda x: s.wall('purse', x, 1.75)),
           (1.0, lambda x: s.shelves(['coiled girdle'], x, (1.28, 1.60))), (.3, lambda x: s.wall('purse', x, 1.62)))
    s.bench('studding', .9)
    s.beside('tool rack', 1.45)
    s.put('cuttings of hide', .5*(s.left+s.right), .8, FLOOR+.001, s.rng.uniform(0., 6.28), min(1., (s.right-s.left)/1.7))
    some(s, 'rolled hides', 'chest', 'block', 'basket', most=2)


def chandler(s):
    s.counter(['candles', 'candles', 'candles', 'cord', 'wax'], .15)
    # the bench first, for the frames of candles take most of the floor
    s.also(s.bench('candles', .4), 'cord')
    spread(s, (.95, lambda x: s.free(x, s.deep-.28, .42, .24) and s.put('drying candles', x, s.deep-.28, FLOOR)),
           (1.0, lambda x: s.shelves(['cord', 'wax', 'crock'], x, (1.25, 1.62), gone=.25)),
           (.95, lambda x: s.free(x, s.deep-.28, .42, .24) and s.put('drying candles', x, s.deep-.28, FLOOR)))
    s.rail(['candle rod'], .20, SILL+s.p['hi']-.02, .8)
    s.floor('tallow vat', 'side')
    some(s, 'tub', 'cask', 'basket', most=2)


def potter(s):
    s.counter(['jug', 'crock', 'jug'], .22)
    spread(s, (1.45, lambda x: s.shelves(['jug', 'crock'], x, (1.02, 1.42, 1.80), True, .18)), (1.0, lambda x: s.shelves(['crock', 'jug'], x, (1.12, 1.55), gone=.2)),
           (1.0, lambda x: s.shelves(['jug'], x, (1.30, 1.72), gone=.2)))
    s.floor('crate', 'side', False)
    b = s.bench('crock', .3)
    s.also(b, 'jug')
    for _ in range(4):
        s.floor('big crock', 'back' if s.rng.random() < .6 else 'side')
    some(s, 'straw', 'basket', most=2)


def turner(s):
    s.counter(['bowls', 'bowls', 'dish'], .2)
    spread(s, (1.0, lambda x: s.shelves(['bowls', 'dish'], x, (1.20, 1.58), gone=.15)), (.25, lambda x: s.wall('ladles', x, 1.85)),
           (1.45, lambda x: s.shelves(['bowls'], x, (1.28, 1.66), True, .2)), (.25, lambda x: s.wall('ladles', x, 1.72)))
    # the lathe is his bench
    x = .5*(s.left+s.right)
    if s.right-s.left > 1.45 and s.free(x, 1.02, .62, .30):
        s.put('lathe', x, 1.02, FLOOR, 0. if s.rng.random() < .6 else np.pi)
    else:
        s.also(s.bench('bowls', .3), 'bowls')
    some(s, 'roughouts', 'roughouts', 'basket', 'block')


def cutler(s):
    s.counter(['cutlery'], .15)
    spread(s, (.76, lambda x: s.wall('knives', x, 1.72)), (.2, lambda x: s.wall('sheaths', x, 1.80)), (.76, lambda x: s.wall('knives', x, 1.45)),
           (.86, lambda x: s.wall('tool rack', x, 1.55)), (.2, lambda x: s.wall('sheaths', x, 1.66)))
    s.bench('hafting', .9)
    s.floor('grindstone', 'side', False)
    s.beside('tool rack', 1.5)
    some(s, 'chest', 'tub', 'block', most=2)


TRADES = {f.__name__: f for f in (butcher, baker, cordwainer, draper, tailor, lorimer, girdler, chandler, potter, turner, cutler)}
USUAL = dict(butcher=1., baker=1.1, cordwainer=1.2, draper=1., tailor=1.2, lorimer=.7, girdler=.7, chandler=.9, potter=.7, turner=.7, cutler=.8)
# Girdlers sat in Girdlergate, butchers round the Shambles and the Thursday
# Market, cutlers in the parish of St Michael, through which Petergate runs, and
# in Bootham, lorimers in Ousegate and Castlegate, cordwainers beyond the Ouse.
STREETS = {'Girdlergate': dict(girdler=8.), 'Market': dict(butcher=5.), 'Petergate': dict(cutler=5.), 'Colliergate': dict(butcher=2.),
           'Shambles': dict(butcher=40.), 'Bootham': dict(cutler=4.), 'Ousegate': dict(lorimer=5.), 'Castlegate': dict(lorimer=5.),
           'Micklegate': dict(cordwainer=4.), 'Skeldergate': dict(cordwainer=4.)}


def choose(rng, row, near):
    """A trade for a shop in this row. near says how far the others are and
    what they are."""
    names = list(TRADES)
    more = next((v for k, v in STREETS.items() if row.startswith(k)), {})
    share = np.array([USUAL[n]*more.get(n, 1.) for n in names])
    for far, trade in near:
        if far < SIGHT:
            # In the street of the butchers one stood beside the other.
            share[names.index(trade)] *= 1. if more.get(trade, 1.) > 20. else 0. if far < APART else .4
    if not share.any():
        gap = {n: min([far for far, t in near if t == n], default=1e9) for n in names}
        return max(names, key=gap.get)
    return str(rng.choice(names, p=share/share.sum()))


def settle(city, p, origin, along, row, size=1.):
    """What is sold in an open shop of a house, with the numbers that go on from
    there."""
    a = kit.unit(np.asarray(along, float)[:2])
    here = np.asarray(origin, float)[:2]+a*.5*(p['a']+p['b'])*size
    rng = city.lone('shop', *np.round(here, 2))
    trade = choose(rng, row, [(np.hypot(*(q-here)), t) for q, t in city.trades])
    city.trades.append((here, trade))
    return trade, rng


def fit(city, h, p, origin, along, mesh, row, size=1.):
    """Furnish one open shop of a house. The trade is given back."""
    trade, rng = settle(city, p, origin, along, row, size)
    s = Shop(city, h, p, origin, along, trade, rng, size)
    s.shell()
    TRADES[trade](s)
    s.done(mesh)
    signs.hang(city, h, p, origin, along, trade, size)
    if s.plan:
        # its goods stand on a floor where one can walk now
        there = lambda x, y: tuple(s.origin[:2]+s.turn@np.array([x, y])*size)
        city.taken += [[there(a, b), there(c, b), there(c, e), there(a, e)] for a, b, c, e in s.taken if s.sells is None or not np.array_equal((a, b, c, e), s.kept)]
    at = s.seller()
    if at is not None:
        out = s.turn@[0., -1.]
        # the middle of his board's outer edge, by which he is found, his place and his trade
        city.sellers.append((s.origin[:2]+s.turn@[.5*(p['a']+p['b'])*size, 0.], s.origin[:2]+s.turn@at*size, out, trade))
    return trade
