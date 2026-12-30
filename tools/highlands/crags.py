"""The bare rock at Strone: red sandstone and conglomerate, cracked upright along
the Glen, so that it stands in steep ribs. Each rib has broken off at a height of
its own, thinner ones have broken out of its edges, and nothing hangs. It is
washed clean and crusted pale over the water, and earth lies on its ledges."""
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import kit  # noqa: E402
import nets  # noqa: E402
from path import dice  # noqa: E402
from quick import blots, noise  # noqa: E402
from weather import smooth  # noqa: E402

# Metres to a side of the smallest cells it is made of. There are three sizes,
# each twice the one before, and they grow with the distance from which one sees
# them: so many metres away the second and the third size do.
CELL, SIZES, SEEN = .022, 3, (.95, 3.4)
BLOCK = nets.WIDE*2**(SIZES-1)*CELL
# The main joints follow the Glen, from south west to north east, and stand
# nearly upright. The others cross them.
ACROSS_IT, ALONG_IT = np.array([.79, -.58, .20]), np.array([.59, .80, .06])
# How wide the ribs are across the main joints and along them, and the thinner
# ones that break out of them
LARGE, MIDDLE, SMALL = np.array([.86, 1.16]), np.array([.31, .44]), np.array([.105, .150])
HOLD = .66                                # how much their middles are out of line
HANDS = 3                                 # so many work on it side by side
OUT = 1.9                                 # so far from the smooth land it can stand out


def frame():
    a = ACROSS_IT/np.linalg.norm(ACROSS_IT)
    b = ALONG_IT-(ALONG_IT@a)*a
    b /= np.linalg.norm(b)
    return np.stack([a, b, np.cross(a, b)])


def bare(rock, x, y, z, steep):
    """How bare the rock is at a place, from nought to one."""
    p = np.stack([x, y, 0.*x], 1)
    loose = .62*(blots(p, 13., 921)-.5)+.34*(blots(p, 5.2, 922)-.5)
    # waves have washed the foot of the cliffs, higher up more holds on
    washed = .40*smooth((6.5-z)/4.)*smooth((z+.8)/.8)*smooth((x+52.)/14.)
    return smooth((steep-.90+loose+washed)/.20)


class Ribs:
    """Upright ribs of one size. Each is what lies nearest to its middle, seen
    along the rock, and it has a top of its own: how high that stands and how it
    leans. Two pieces of the rock agree on them, for they come from their place."""

    def __init__(self, size, seed, points, spare=.12):
        self.size = size
        cell = np.unique(np.floor(points/size).astype('i8'), axis=0)
        lo = cell.min(0)-3
        on = np.zeros(cell.max(0)-lo+4, bool)
        on[tuple((cell-lo).T)] = True
        at = np.argwhere(ndimage.binary_dilation(on, np.ones((3, 3), bool), 2))+lo
        # where one is missing its neighbours are the wider for it
        at = at[dice(at[:, 0], at[:, 1], seed+9) > spare]
        self.dice = np.stack([dice(at[:, 0], at[:, 1], seed+k) for k in range(8)], 1)
        self.laid = at+.5+HOLD*(self.dice[:, :2]-.5)
        self.tree, self.middles = cKDTree(self.laid), self.laid*size
        self.top = np.full(len(at), 99.)
        self.lean = np.zeros((len(at), 2))
        self.lot = self.dice[:, 7].astype('f4')

    def done(self):
        """Keep only what is asked for again and again."""
        self.dice, self.laid = None, self.laid.astype('f4')
        self.top, self.lean, self.middles = (v.astype('f4') for v in (self.top, self.lean, self.middles))

    def solid(self, q, r, many=7):
        """Less than nought within the ribs, in metres, how far the next joint is
        between two that both stand here, its number, and which rib it is."""
        far, k = self.tree.query(q[:, :2]/self.size, k=many)
        way = (self.laid[k[:, 1:]]-self.laid[k[:, :1]])/self.size
        far *= far
        edge = .5*(far[:, 1:]-far[:, :1])/np.sqrt(np.einsum('ijk,ijk->ij', way, way))
        top = self.top[k]+np.einsum('ijk,ijk->ij', q[:, None, :2]-self.middles[k], self.lean[k])-q[:, 2:]
        own = top[:, 0]/np.sqrt(1.+(self.lean[k[:, 0]]**2).sum(1))
        within = own > 0.
        side = np.where((top[:, 1:] > 0.) != within[:, None], edge, 9.).min(1)
        both = np.where((top[:, 1:] > 0.) & within[:, None], edge, 9.)
        i = both.argmin(1)
        each = np.arange(len(q))
        lot = (self.lot[k[:, 0]]+self.lot[k[each, i+1]]) % 1.
        # the edge between its top and its side is struck off
        return np.where(within, soft(-own, -side, r), np.minimum(-own, side)), both[each, i], lot, k[:, 0]

    def height(self, ab):
        """How high the top of the rib at a place is."""
        k = self.tree.query(ab/self.size)[1]
        return self.top[k]+((ab-self.middles[k])*self.lean[k]).sum(1)


class Strewn:
    """Points strewn through a box without end, none closer to another than a
    share of the gap, each with a few numbers of its own."""

    def __init__(self, gap, seed, box=2.7, close=.62):
        rng = np.random.default_rng(seed)
        q = rng.uniform(0., box, (int(1.7*(box/gap)**3), 3))
        pairs = cKDTree(q, boxsize=box).query_pairs(close*gap, output_type='ndarray')
        q = q[np.setdiff1d(np.arange(len(q)), pairs.max(1))]
        self.box, self.points, self.tree = box, q, cKDTree(q, boxsize=box)
        self.lots = rng.uniform(0., 1., (len(q), 5))

    def near(self, p):
        """How far the next one is, on which side of it one is, and its numbers."""
        q = p % self.box
        q[q >= self.box] = 0.
        far, k = self.tree.query(q)
        side = q-self.points[k]
        return far, side-self.box*np.round(side/self.box), self.lots[k]

    def broken(self, p, step, lean, wide):
        """A face that has broken into small flat ones: how far each stands out.
        From one to the next it goes down over so many metres."""
        q = p % self.box
        q[q >= self.box] = 0.
        far, k = self.tree.query(q, k=2)
        high = []
        for i in range(2):
            side = q-self.points[k[:, i]]
            side -= self.box*np.round(side/self.box)
            high.append(step*(self.lots[k[:, i], 0]-.5)+(side*(self.lots[k[:, i], 1:4]-.5)).sum(1)*lean)
        t = np.clip(.5-.5*(far[:, 1]-far[:, 0])/wide, 0., .5)
        return high[0]+(high[1]-high[0])*t


FACES = Strewn(.20, 9501), Strewn(.085, 9502), Strewn(.036, 9503)
PEBBLES = Strewn(.060, 9511)


def soft(a, b, r):
    """The greater of two, with a round edge where they meet."""
    h = np.clip(.5+.5*(a-b)/r, 0., 1.)
    return b+(a-b)*h+r*h*(1.-h)


class Cliff:
    """The rock as a function of the place."""

    def __init__(self, rock, box=None):
        self.rock = rock
        lo, hi = (rock.LOWER+2., rock.UPPER-2.) if box is None else map(np.asarray, box)
        x, y = (v.ravel() for v in np.meshgrid(np.arange(lo[0], hi[0], .5)+.25, np.arange(lo[1], hi[1], .5)+.25, indexing='ij'))
        z, steep, inside = (rock.at(k, x, y) for k in ('z', 'steep', 'inside'))
        on = (bare(rock, x, y, z, steep) > .02) & (inside < -.7) & (rock.at('share', x, y) > .6) & (z > -1.25)
        self.x, self.y, self.z = x[on], y[on], z[on]
        self.bare = cKDTree(np.column_stack([self.x, self.y]))
        self.turn = frame()
        spread = np.concatenate([np.column_stack([self.x, self.y, self.z+h]) for h in np.arange(-3.5, 3.6, .7)])@self.turn.T
        self.large, self.middle, self.small = (Ribs(size, seed, spread[:, :2], spare) for size, seed, spare in ((LARGE, 911, .22), (MIDDLE, 912, .12), (SMALL, 913, .05)))
        it = self.large
        high, show, fall = self.crossing(it.middles)
        # A rib stands out of the smooth land or has broken off below it.
        out = smooth(show*1.5)
        it.top = high+np.where(show > .02, -1.9+1.80*out+1.30*(it.dice[:, 3]-.42)*out**3, -1.9)
        it.lean = fall*(.10+.72*it.dice[:, 4:5])+.62*(it.dice[:, 5:7]-.5)
        # down the slope, where a rib stands free
        way = fall/np.maximum(np.linalg.norm(fall, axis=1), 1e-6)[:, None]
        ab, it = self.middle.middles, self.middle
        way = way[self.large.tree.query(ab/LARGE)[1]]
        free = self.large.height(ab) > self.large.height(ab+.42*way)+.22
        broken = noise(np.column_stack([ab, 0.*ab[:, 0]]), 2.4, 925)
        off = free & (it.dice[:, 3] < .30+.55*smooth((broken-.40)/.3))
        it.top = np.where(off, self.large.height(ab)-.06-1.6*it.dice[:, 2]**1.7, 99.)
        it.lean = np.where(off[:, None], .5*self.large.lean[self.large.tree.query(ab/LARGE)[1]]+.5*(it.dice[:, 4:6]-.5), 0.)
        whole = lambda q: np.minimum(self.large.height(q), self.middle.height(q))
        ab, it, way = self.small.middles, self.small, way[self.middle.tree.query(self.small.middles/MIDDLE)[1]]
        free = whole(ab) > whole(ab+.15*way)+.10
        broken = noise(np.column_stack([ab, 0.*ab[:, 0]]), .8, 926)
        off = free & (it.dice[:, 3] < .22+.62*smooth((broken-.42)/.25))
        it.top = np.where(off, whole(ab)-.02-1.1*it.dice[:, 2]**2, 99.)
        it.lean = np.where(off[:, None], .9*(it.dice[:, 4:6]-.5), 0.)

        for it in (self.large, self.middle, self.small):
            it.done()
        # how near one comes, as a map
        lo, n = rock.LOWER, np.round((rock.UPPER-rock.LOWER)).astype(int)
        x, y = np.meshgrid(*(a+np.arange(k)+.5 for a, k in zip(lo, n)), indexing='ij')
        z = rock.at('z', x.ravel(), y.ravel())
        self.far = reach(rock, np.column_stack([x.ravel(), y.ravel(), np.maximum(z, 0.)+.4])).reshape(x.shape)

    def seen(self, p):
        return ndimage.map_coordinates(self.far, [p[:, k]-self.rock.LOWER[k]-.5 for k in (0, 1)], order=1, mode='nearest')

    def grain(self, p):
        """About how large the cells are with which a place is seen."""
        return np.interp(self.seen(p), [.7, 1.3, 3.0, 4.0], [CELL, 2.*CELL, 2.*CELL, 4.*CELL])

    def crossing(self, ab):
        """Where the middle of a rib comes out of the smooth land, how bare that
        is there, and how the land falls away along both of its sides."""
        # by halves, from well below to well above
        low, high = np.full(len(ab), -40.), np.full(len(ab), 60.)
        for _ in range(16):
            mid = .5*(low+high)
            p = np.column_stack([ab, mid])@self.turn
            under = p[:, 2] < self.rock.at('z', p[:, 0], p[:, 1])
            low, high = np.where(under, mid, low), np.where(under, high, mid)
        p = np.column_stack([ab, low])@self.turn
        show = self.smooth_land(p)[1]
        e = .7
        gx, gy = ((self.rock.at('z', p[:, 0]+e*u, p[:, 1]+e*v)-self.rock.at('z', p[:, 0]-e*u, p[:, 1]-e*v))/(2.*e) for u, v in ((1, 0), (0, 1)))
        n = np.column_stack([-gx, -gy, np.ones(len(gx))])@self.turn.T
        return low, show, np.clip(-n[:, :2]/np.maximum(n[:, 2:], .25), -2.2, 2.2)

    def smooth_land(self, p):
        """Metres over the smooth land, and how bare it is there."""
        x, y = p[:, 0], p[:, 1]
        z, steep, inside = (self.rock.at(k, x, y) for k in ('z', 'steep', 'inside'))
        show = bare(self.rock, x, y, z, steep)*smooth((-inside-.8)/.9)*(self.rock.at('share', x, y) > .55)
        return (p[:, 2]-z)/np.sqrt(1.+steep*steep), show

    def ribs(self, p):
        """What is left of the ribs."""
        q = bent(p)@self.turn.T
        # Along cross joints one part of the rock has slipped a little over the other.
        level = np.floor((q[:, 2]+1.5*(noise(p, 3.1, 929)-.5))/.85).astype('i8')
        slip = smooth((noise(p, 1.5, 938)-.50)/.12)
        q[:, 0] += .075*slip*(dice(level, 0*level, 935)-.5)
        q[:, 1] += .055*slip*(dice(level, 0*level, 936)-.5)
        r = .010+.45*self.grain(p)
        f, joint, lot, _ = self.large.solid(q, r)
        # A few joints stand open for a while, the others are a line.
        # A joint that is narrower than the cells it is seen with would be a row of holes.
        # So it is nowhere narrower than two of them, and it ends at once.
        cell = self.grain(p)
        close = cell < 1.02*CELL
        wide = -.016+(.016+np.maximum(.050-.014*smooth((lot-.75)/.1), 1.05*cell))*smooth((noise(p*[1., 1., .45], 1.7, 927)+.75*(lot-.5)-.60)/.03)
        # Its rim is worn round like every other edge. A sharp one would come out as teeth.
        rim = .012+1.1*cell
        f = soft(f, np.minimum(wide-joint, f+3.4*np.maximum(wide-.006, 0.)), rim)
        g, joint, lot, own = self.middle.solid(q, .7*r)
        wide = -.016+.042*close*smooth((noise(p, .9, 928)+.55*(lot-.5)-.62)/.04)
        g = soft(g, np.minimum(wide-joint, f+2.6*np.maximum(wide-.006, 0.)), .7*rim)
        return f, g, joint, own, q

    def __call__(self, p):
        """Less than nought within the rock, in metres."""
        p = np.asarray(p, float)
        far, _ = self.smooth_land(p)
        out = np.where(far > 0., 1., -1.)*.5
        on = np.where((far < OUT) & (far > -2.3))[0]
        for own in np.array_split(on, max(1, len(on)//30000)):
            out[own] = self.carved(p[own])
        return out

    def edge(self, p):
        """The last ribs have none beside them and would go on for ever. So from
        where the land is bare no more the rock goes down below it, steeply."""
        d = self.bare.query(p[:, :2], distance_upper_bound=1.8)[0]
        far, _ = self.smooth_land(p)
        # as a true distance, or the search for the skin would step over it
        return (far-np.interp(d, [.40, 1.40], [2.2, -1.9]))/4.2

    def carved(self, p):
        f, g, _, _, q = self.ribs(p)
        washed = smooth((1.1-p[:, 2])/1.1)
        round_ = .003+.25*self.grain(p)+.014*smooth((noise(p, .5, 937)-.45)/.3)+.040*washed
        f = soft(soft(f, g, round_), self.edge(p), round_)
        near = np.where(abs(f) < .20)[0]
        if len(near):
            # They are thin and break out no deeper than a hand is wide.
            h = np.minimum(self.small.solid(q[near], .5*round_[near])[0], f[near]+.17)
            f[near] = soft(f[near], h, round_[near])
            f[near] += self.worn(p[near], washed[near])
        return f

    @staticmethod
    def worn(p, washed):
        """What weather does to a face: it breaks along finer joints, grain by
        grain, and pebbles stand out of the conglomerate or have left a hole."""
        q = p@frame().T
        out = .020*(noise(p, .9, 951)-.5)+.006*(noise(p, .06, 955)-.5)
        up = q*[1., .9, .52]
        less = 1.-.75*washed
        out += less*(FACES[0].broken(up, .030, .16, .016)+FACES[1].broken(up, .013, .20, .009)+FACES[2].broken(up, .005, .26, .006))
        coarse = pebbly(q)
        on = np.where(coarse > .02)[0]
        if len(on):
            r, high, _ = pebbles(p[on])
            out[on] -= high*np.sqrt(np.clip(1.-r*r, 0., 1.))*coarse[on]
        return out


def bent(p):
    """No joint is quite straight."""
    return p+np.stack([noise(p, 1.9, 931+k)-.5 for k in range(3)], 1)*.10+np.stack([noise(p, .46, 941+k)-.5 for k in range(3)], 1)*.016


def beds(q):
    """The beds stand as steep as the joints, and each is alike over some metres."""
    return np.column_stack([q[:, 1]*.10, q[:, 2]*.10, q[:, 0]+.10*q[:, 2]])


def pebbly(q):
    """Which beds are full of pebbles."""
    return smooth((noise(beds(q)*[1., 1., .55], .62, 958)-.50)/.08)


def pebbles(p):
    """How far a point is from the middle of the next pebble, in shares of half its
    width, how high that stands out, and its numbers."""
    far, side, lot = PEBBLES.near(p)
    half = .010+.026*lot[:, 0]**1.6
    # none is round
    way = kit.unit(lot[:, 1:4]-.5)
    along = (side*way).sum(1)
    far = np.sqrt(np.maximum(far*far-.45*along*along, 0.))
    high = half*np.where(lot[:, 4] < .16, -.55, .10+.42*lot[:, 4]**2)
    return far/half, high, lot


def reach(rock, p):
    """How near an eye can come to a point: over ground where one can go, and
    over the water."""
    if not hasattr(rock, 'eyes'):
        x, y = rock.nodes()
        shape, x, y = x.shape, x.ravel(), y.ravel()
        z, steep, inside = rock.z.ravel(), rock.steep.ravel(), rock.inside.ravel()
        stone = (bare(rock, x, y, z, steep) > .3) & (inside < -.8) & (rock.share.ravel() > .55) & (z > -1.1)
        go = (((steep < 1.1) | (z < -.2)) & ~stone & (inside < -.5)).reshape(shape)
        # what one can walk or swim to
        lands, _ = ndimage.label(ndimage.binary_erosion(go))
        go = lands == 1+np.bincount(lands.ravel())[1:].argmax()
        at = np.column_stack([v[go.ravel()] for v in (x, y, np.maximum(z, 0.))])
        rock.eyes = cKDTree(np.concatenate([at+[0., 0., h] for h in (.6, 1.55)]))
    return rock.eyes.query(p)[0]


def sheet(land, box=None, many=HANDS):
    """All of it as one mesh."""
    rock = land.rock
    cliff = Cliff(rock, box)
    # the blocks of the net that it goes through
    at = np.concatenate([np.column_stack([cliff.x, cliff.y, cliff.z+h]) for h in np.arange(-4., 4.4, .35)])
    far, _ = cliff.smooth_land(at)
    blocks = np.unique(np.floor(at[abs(far) < 2.4]/BLOCK).astype(int), axis=0)
    # and all round them, for a rib may reach over the edge of what is bare
    beside = np.stack(np.meshgrid(*[(-2, -1, 0, 1, 2)]*3, indexing='ij'), -1).reshape(-1, 3)
    blocks = np.unique((blocks[:, None]+beside).reshape(-1, 3), axis=0)
    # What lies a metre deep and more is never seen.
    middle = (blocks+.5)*BLOCK
    far = cliff.smooth_land(middle)[0]
    # A rib whose foot is bare reaches into the next blocks, and without them it would stand open.
    show = np.max([cliff.smooth_land(middle+BLOCK*np.array([a, b, 0.]))[1] for a in (-2., -1., 0., 1., 2.) for b in (-2., -1., 0., 1., 2.)], 0)
    blocks = blocks[(far > -1.55) & (far < 2.4) & (show > .02)]
    middle = (blocks+.5)*BLOCK
    seen = np.min([reach(rock, middle+BLOCK*.3*np.array(q)) for q in ((0, 0, 0), (1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1))], 0)
    level = np.searchsorted(SEEN, seen)
    with nets.Hands(cliff, many) as hands:
        return made(cliff, hands, blocks, level)


def made(cliff, hands, blocks, level):
    v, size, f = nets.skin(hands, blocks, level, CELL, SIZES)
    print('rock', len(blocks), 'blocks', np.bincount(level), len(v), 'corners', flush=True)
    # What hangs together with the earth stays, whatever else there is would float.
    count, own = nets.pieces(len(v), f)
    deep = np.full(count, 9.)
    np.minimum.at(deep, own, cliff.smooth_land(v)[0])
    most = np.bincount(own, minlength=count)
    good = (deep < -.45) & (most > 400)
    f = f[good[own[f[:, 0]]]]
    # what lies deep in the earth is left out
    far = cliff.smooth_land(v)[0]
    f = f[(far[f] > -1.4).any(1)]
    use, f = np.unique(f, return_inverse=True)
    v, size, f = v[use], size[use], f.reshape(-1, 3)
    v, n = nets.eased(*nets.pulled(hands, v, size), f)
    print('rock', len(v), 'corners', len(f), 'faces', np.bincount(np.searchsorted([1.5*CELL, 3.*CELL], size)), flush=True)
    return skinned(cliff, hands, v, n, f)


def seen_from_near(cliff, p, n):
    """How open each corner lies, how near the next joint is, and its block."""
    hollow = np.clip(.5*(cliff(p+.05*n)/.05+cliff(p+.17*n)/.17), 0., 1.)
    _, _, joint, own, _ = cliff.ribs(p)
    tone, rough = coat(p, n, hollow, joint)
    return tone, rough, own


def skinned(cliff, hands, v, n, f):
    """Its map and its colours. Each block has a piece of the map of its own, so
    that nothing on it comes again beside itself, and its joints hide where one
    piece ends."""
    tone, rough, own = hands.over(seen_from_near, v, n)
    # A face belongs to a block and to one of its sides.
    # Which side is asked of a face a hand wide, not of every grain.
    q = n@frame().T
    for _ in range(4):
        mean = q[f].mean(1)
        q = kit.unit(np.stack([sum(np.bincount(f[:, k], mean[:, i], len(q)) for k in range(3)) for i in range(3)], 1))
    axis = abs(q[f].sum(1)).argmax(1)
    # and no piece is longer than an arm
    tall = np.floor((v[f].mean(1)@frame()[2])/.95+dice(own[f].max(1), 0*axis, 994)).astype('i8')+64
    group = (own[f].max(1)*3+axis)*256+tall
    names, f = np.unique((f*1.+0).astype('i8')*(1 << 34)+group[:, None], return_inverse=True)
    corner, group = names >> 34, names & ((1 << 34)-1)
    f = f.reshape(-1, 3)
    turn, axis = group//256//3, group//256 % 3
    lot = group//256*3+group % 256*7919
    p = v[corner]@frame().T
    flat = np.take_along_axis(p, np.array([[1, 2], [0, 2], [0, 1]])[axis], 1)
    angle = 6.2831*dice(lot, axis, 991)
    c, s = np.cos(angle), np.sin(angle)
    uv = np.column_stack([flat[:, 0]*c-flat[:, 1]*s+40.*dice(lot, axis, 992), flat[:, 0]*s+flat[:, 1]*c+40.*dice(lot, axis, 993)])
    mesh = kit.Mesh()
    mesh.add(v[corner], n[corner], uv, tone[corner], 'crag', f, rough[corner])
    return mesh


def coat(v, n, hollow, line, high=None):
    """Its colours: red-brown to buff from bed to bed, grey where it has stood in
    the weather, a pale crust over the water, lichen, moss, rust, and dark where
    the waves keep it wet."""
    q = v@frame().T
    lines = beds(q)
    layer = .6*noise(lines, .85, 961)+.4*noise(lines, .23, 962)
    red, buff, plum = np.array([.196, .118, .086]), np.array([.240, .182, .136]), np.array([.130, .092, .080])
    a, b = smooth((layer-.28)/.35)[:, None], smooth((layer-.62)/.2)[:, None]
    tone = plum+(red-plum)*a
    tone += (buff-tone)*b
    grey = smooth((.55*blots(v, 2.4, 963)+.45*noise(v, .5, 964)-.50)/.22)*(.35+.65*smooth(n[:, 2]+.35))
    tone += (np.array([.166, .150, .134])-tone)*(.66*grey)[:, None]
    # each pebble has a colour of its own
    r, _, lot = pebbles(v)
    on = pebbly(q)*smooth((1.05-r)/.25)*(lot[:, 4] >= .16)
    own = np.array([[.25, .225, .20], [.18, .10, .075], [.30, .25, .19], [.12, .108, .10], [.23, .15, .115], [.33, .30, .27]])[(lot[:, 3]*5.999).astype(int)]
    tone += (own-tone)*(.70*on)[:, None]
    tone *= np.exp(.60*(noise(v, .24, 965)-.5)+.55*(noise(v, .075, 966)-.5)+.30*(noise(v, .03, 977)-.5))[:, None]
    rust = smooth((.6*noise(v, 1.1, 978)+.4*noise(v, .19, 979)-.60)/.12)[:, None]
    tone += (np.array([.185, .092, .040])-tone)*(.45*rust)
    high = v[:, 2] if high is None else high
    # Water runs down the same joints again and again.
    run = np.column_stack([v[:, 0], v[:, 1], .10*v[:, 2]])
    tone *= (1.-.58*smooth((.6*noise(run, .42, 971)+.4*noise(run, .13, 989)-.52)/.16)*smooth((.75-n[:, 2])/.3))[:, None]
    # The crust begins over the waves of summer and thins out as high as those of
    # winter throw. It sits on what stands out.
    belt = smooth((high-.38)/.5)*smooth((3.3-high)/2.0)
    patch = .40*noise(v, .95, 967)+.30*noise(v, .26, 968)+.18*noise(v, .08, 980)+.12*noise(v, .03, 983)
    crust = smooth((patch-.79+.38*belt+.22*(hollow-.6))/.11)
    white = np.array([.345, .318, .280])*np.exp(.45*(noise(v, .05, 981)-.5)+.30*(noise(v, .3, 984)-.5))[:, None]
    tone += (white-tone)*(.64*crust)[:, None]
    # earth and moss in the joints and on what looks up
    recess = 1.-hollow
    tone *= (1.-.66*recess**1.3)[:, None]*(.72+.28*smooth(line/.012))[:, None]
    lies = smooth((n[:, 2]-.62+.5*(noise(v, .34, 972)-.5))/.25)*smooth((high-1.7)/1.)
    held = np.maximum(lies*(.45+.55*smooth((noise(v, .6, 973)-.40)/.2)), .85*smooth((recess-.38)/.25)*smooth((high-2.2)/1.5)*smooth((noise(v, .9, 974)-.38)/.25))
    green = smooth((noise(v, .27, 975)-.42)/.2)[:, None]
    cover = np.array([.088, .062, .042])*(1.-green)+np.array([.074, .086, .028])*green
    tone += (cover*np.exp(1.*(noise(v, .045, 976)-.5))[:, None]-tone)*(.90*held)[:, None]
    wet = smooth((.46+.40*(noise(v, .7, 982)-.5)-high)/.22)
    slime = smooth((-.05-high)/.4)[:, None]
    tone *= (1.-.60*wet)[:, None]
    tone += (np.array([.050, .044, .024])-tone)*(.55*slime)
    return np.clip(tone, .010, .85), np.clip(.90-.42*wet+.04*held, .3, 1.)
