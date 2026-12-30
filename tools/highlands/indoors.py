"""What stands in the rooms of Urquhart: in the turf houses of the tenants and in
the hall, the kitchen, the chapel, the lodging and the guard room of the castle.
The pieces are those of York and Wharram. docs/history/highlands.md says which
of them were dug out here and which are a guess.

A house is given as rooms.Room wants it: x along it, y to the left, z from the
floor. It gets back seats, beds, fires and what blocks the floor."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import doorsteps  # noqa: E402
import furniture as made  # noqa: E402
import inn  # noqa: E402
import kit  # noqa: E402
import market  # noqa: E402
import rubblework as rubble  # noqa: E402
import stock  # noqa: E402
import stones  # noqa: E402
import street  # noqa: E402
import tackle  # noqa: E402
import village_church as church  # noqa: E402
import wares  # noqa: E402
import yard  # noqa: E402
from kit import OAK, UP, Mesh, unit  # noqa: E402
from quick import noise  # noqa: E402
from rooms import Room, buckler, hang_up, spear  # noqa: E402
from street import IRON  # noqa: E402
from weather import smooth  # noqa: E402

PLAID = (np.array([.135, .088, .046]), np.array([.105, .098, .068]), np.array([.150, .072, .050]), np.array([.088, .090, .096]))
PEAT = np.array([.052, .036, .026])


class Dwelling:
    """A house as Room wants it, in its own axes."""

    def __init__(self, name, rng, origin, along):
        self.name, self.rng = name, rng
        self.origin, self.along = np.array(origin, float), unit(np.array(along, float)[:2])
        self.mesh = Mesh()
        self.seats, self.shut, self.lamps, self.fires, self.lent, self.ring = [], [], [], [], [], []

    def level(self, x, y):
        return np.zeros(np.shape(x))

    def turned(self, d):
        d = np.asarray(d, float)
        return d[..., :1]*self.along+d[..., 1:2]*np.array([-self.along[1], self.along[0]])

    def there(self, p):
        return self.turned(np.asarray(p, float)[..., :2])+self.origin[:2]

    def hearth(self, at, size=.28, wide=.54, kerb=True, lift=0.):
        """A fire on the floor within a ring of stones from the field, or of cut ones
        in the castle, or on a block as high as lift."""
        at, rng = np.asarray(at, float), self.rng
        if kerb is True:
            n = int(round(2.*np.pi*wide/.27))
            a = (np.arange(n)+rng.uniform(-.16, .16, n))*2.*np.pi/n
            far = wide+rng.normal(0., .025, n)
            self.ring += np.column_stack([at[0]+far*np.cos(a), at[1]+far*np.sin(a), rng.uniform(.10, .16, n), rng.random((n, 2))]).tolist()
        elif kerb:
            n = int(round(2.*np.pi*wide/.26))
            a = (np.arange(n)+rng.uniform(-.12, .12, n))*2.*np.pi/n
            c = np.stack([at[0]+(wide+rng.normal(0., .02, n))*np.cos(a), at[1]+(wide+rng.normal(0., .02, n))*np.sin(a), np.full(n, .035)], 1)
            axes = np.stack([np.stack([-np.sin(a), np.cos(a), 0.*a], 1), np.stack([-np.cos(a), -np.sin(a), 0.*a], 1), np.tile(UP, (n, 1))], 2)
            tone = rubble.TONES[rng.integers(len(rubble.TONES), size=n)]*.55*np.exp(rng.normal(0., .18, (n, 1)))
            rubble.rough_slabs(self.mesh, c, np.column_stack([rng.uniform(.09, .135, n), rng.uniform(.055, .085, n), rng.uniform(.05, .075, n)]), axes, tone, rng)
        self.lent += [(name, inn.FIRE, at, float(rng.uniform(0., 6.28)), lift) for name in inn.HEARTH]
        self.fires.append([*at, .095+lift, size])
        self.shut.append((at-.78*wide, at+.78*wide))

    def done(self, place, title):
        """Hand everything to the builder of the place."""
        place.part(title, self.mesh.placed(self.origin, self.along))
        z = float(self.origin[2])
        for a, b in self.shut:
            place.solid.append([tuple(self.there(p)) for p in (a, (b[0], a[1]), b, (a[0], b[1]))])
        for s in self.seats:
            s = dict(s, at=[*self.there(s['at']), s['at'][2]+z], front=self.turned(s['front']), feet=self.there(s['feet']), sword=[self.there(p) for p in s['sword']])
            if 'bed' in s:
                b = s['bed']
                s['bed'] = dict(hips=[*self.there(b['hips']), b['hips'][2]+z], head=self.turned(b['head']), pillow=b['pillow']+z, heels=[h+z for h in b['heels']])
            place.seats.append(s)
        for at, front in self.lamps:
            place.hang([*self.there(at), at[2]+z], self.turned(front))
        for x, y, r, one, two in self.ring:
            stones.cobble(place, *self.there((x, y)), z-.38*r, r, one, two)
        for x, y, h, size in self.fires:
            place.fires.append([*self.there((x, y)), h+z, size])
        turn = float(np.arctan2(self.along[1], self.along[0]))
        for name, base, p, yaw, *lift in self.lent:
            place.lend(name, base, [*self.there(p), z+sum(lift)], turn+yaw)


# things that York does not have

def cauldron(rng, r=.17, broth=True):
    """A round pot of iron on three feet, with its bail."""
    m = Mesh()
    dark = IRON*.55
    p = [(.02, .055), (.55*r, .065), (.92*r, .12), (r, .20), (.93*r, .28), (.80*r, .325), (.86*r, .345), (.83*r, .350), (.76*r, .328), (.86*r, .26), (.80*r, .15)]
    kit.turned(m, [0., 0., 0.], p, dark, 'iron', 28, .72, soft=True)
    if broth:
        kit.turned(m, [0., 0., .262], [(.85*r, 0.), (0., 0.)], [.150, .112, .060], 'plain', 24, .32)
        a, q = rng.uniform(0., 6.28, 26), .8*r*np.sqrt(rng.uniform(0., 1., 26))
        street.lumps(m, np.stack([q*np.cos(a), q*np.sin(a), np.full(26, .264)], 1), rng.uniform(.006, .013, 26), np.array([[.24, .19, .10], [.12, .14, .05]])[rng.integers(2, size=26)], rng, .5, 'plain')
    for k in range(3):
        a = 2.1*k+.4
        kit.rods(m, [[.62*r*np.cos(a), .62*r*np.sin(a), .10]], [[.78*r*np.cos(a), .78*r*np.sin(a), 0.]], .014, dark, 'iron', 8, .7)
    t = np.linspace(0., np.pi, 15)
    q = np.stack([.86*r*np.cos(t), 0.*t, .33+1.05*r*np.sin(t)], 1)
    kit.rods(m, q[:-1], q[1:], .006, dark, 'iron', 6, .65)
    return m


def chain(mesh, at, low, high):
    from castle import links
    links(mesh, np.array([*at, high]), np.array([*at, low+.09]), None, .034, .0042)
    t = np.linspace(-.3, 1.35*np.pi, 12)
    q = np.array([*at, low+.03])+np.stack([.028*np.cos(t), 0.*t, .03*np.sin(t)], 1)
    kit.rods(mesh, q[:-1], q[1:], .005, IRON, 'iron', 6, .6)


def quern(rng):
    """The hand mill: two round stones, a peg and a ring of meal."""
    m = Mesh()
    tone = np.array([.20, .19, .175])
    kit.turned(m, [0., 0., 0.], [(.26, 0.), (.265, .05), (.25, .10), (0., .11)], tone, 'crag', 26, .9, soft=True, wobble=.02)
    kit.turned(m, [0., 0., .105], [(.225, 0.), (.235, .03), (.20, .075), (.05, .085), (.035, .05), (0., .05)], tone*1.1, 'crag', 26, .9, soft=True, wobble=.02)
    made.leg(m, [.17, 0., .17], [.175, .01, .33], .015, made.WOODS['ash'], rng)
    a, r = rng.uniform(0., 6.28, 300), rng.normal(.275, .02, 300)
    wares.chaff(m, np.stack([r*np.cos(a), r*np.sin(a), .004+0.*a], 1), rng.uniform(.002, .005, 300), kit.paint([.42, .37, .27], rng, 300, .1, .02), rng)
    return m


def wattle(rng, long, high=1.25):
    """A partition of woven rods between stakes."""
    m = Mesh()
    n = max(2, int(long/.38))
    x = np.linspace(-.5*long, .5*long, n+1)
    kit.rods(m, np.stack([x, 0.*x, 0.*x-.05], 1), np.stack([x+rng.normal(0., .01, n+1), 0.*x, high+rng.uniform(0., .14, n+1)], 1), .021, OAK*.55, 'bark', 8, .9)
    rows = int(high/.032)
    s = np.linspace(-.5*long-.05, .5*long+.05, n*3+1)
    for k in range(rows):
        wave = .024*np.cos(np.pi*(s+.5*long)/(long/n)+np.pi*(k % 2))
        line = np.stack([s, wave, .03+.032*k+.006*np.sin(3.*s+k)+0.*s], 1)
        kit.rods(m, line[:-1], line[1:], rng.uniform(.010, .015), np.array([.150, .108, .068])*rng.uniform(.6, 1.15), 'bark', 5, .9)
    return m


def peat_heap(rng, count=60):
    m = Mesh()
    r = np.sqrt(rng.uniform(0., 1., count))*.5
    a = rng.uniform(0., 6.28, count)
    for k in range(count):
        c = np.array([r[k]*np.cos(a[k]), .7*r[k]*np.sin(a[k]), .05+.42*(1.-r[k]/.5)*rng.uniform(.4, 1.)])
        u, v = rng.uniform(0., 3.1), rng.normal(0., .4)
        x = np.array([np.cos(u)*np.cos(v), np.sin(u)*np.cos(v), np.sin(v)])
        y = unit(np.cross(UP, x))
        kit.boxes(m, [c], [[rng.uniform(.11, .16), .05, .042]], PEAT*np.exp(rng.normal(0., .25)), rng, np.stack([x, y, np.cross(x, y)], 1), .012, 'earth', .97, small=True)
    return m


def net(rng, long=1.5):
    """A net of flax with corks, hung over a pole to dry."""
    m = Mesh()
    tone = np.array([.20, .16, .10])
    kit.rods(m, [[-.5*long-.15, 0., 0.]], [[.5*long+.15, .01, .015]], .022, OAK*.6, 'bark', 8, .9)
    n, h = int(long/.055), 16
    for side in (-1., 1.):
        u, v = np.meshgrid(np.arange(n+1), np.arange(h), indexing='ij')
        x = -.5*long+u*long/n+.010*np.sin(v*1.3+u)
        y = side*(.024+.03*np.sin(np.pi*v/h)+.03*noise(np.stack([x.ravel(), v.ravel()*.05, 0.*x.ravel()], 1), .25, 7).reshape(x.shape))
        z = -v*.052*(1.+.22*np.sin(u*.25+side))
        q = np.stack([x, y, z], -1)
        for a, b in ((q[:-1, :-1], q[1:, 1:]), (q[1:, :-1], q[:-1, 1:])):
            pick = (np.add.outer(np.arange(n), np.arange(h-1)) % 2 == 0) if a is q[:-1, :-1] else None
            a, b = (w.reshape(-1, 3) if pick is None else w[pick] for w in (a, b))
            kit.rods(m, a, b, .0016, tone, 'plain', 3, .95)
    return m


# the houses of the tenants

def croft_room(place, h, name, title, origin, along, who):
    """What a household has. h is the croft.House, who says what they live by."""
    d = Dwelling(name, h.rng, origin, along)
    rng, m = h.rng, d.mesh
    r = Room(d, name, 0., title)
    m = r.mesh
    inner = .5*h.deep-.98
    end = .5*h.long-1.25
    fire = np.array([h.smoke[0], .05])
    floor(d.mesh, h, rng)
    d.hearth(fire, .26 if h.long < 15. else .30)
    top = h.under(fire[0], .05)
    chain(m, fire, .52, top+.05)
    r.small(cauldron, (*fire, 0.), rng.uniform(0., 6.), .20)
    # where people sit round it: a bench, and stools
    r.bench('bench', made.form(rng, 1.35, .38, .27, top='ash'), fire+[0., inner-.22], (0., -1.), .382, (-.36, .36))
    for k, (at, front) in enumerate((((1.02, -.38), (-.94, .34)), ((-1.02, .30), (.96, -.28)), ((.30, -1.12), (-.26, .96)))):
        front = unit(np.array(front))
        r.put(made.stool(rng, .36+.02*k, ('round', 'log', 'square')[k], 'ash'), fire+at, front)
        r.place(f'stool-{k+1}', fire+at, front, .362+.02*k, edge=.13)
    # beds at the warm end, one along the back and one along the front
    x = end-1.02
    beds = [('bed-1', (x, inner-(.80 if h.deep > 5.2 else .55)), (0., -1.)), ('bed-2', (x, -inner+.42), (0., 1.))][:2 if h.deep > 5.2 else 1]
    for k, (own, at, front) in enumerate(beds):
        r.bed(own, at, front, wide=.90 if k else 1.28, head=.52, foot=.36, cover=PLAID[(h.seed+k) % 4], state='slept' if k else 'made', tone='grey')
    r.put(made.chest(rng, .92, .40, .42, 'boarded', 'grey'), (end-.05, 0.), (-1., 0.), half=(.42, .20))
    hang_up(r, made.pegs(rng, .9, 3, 'grey'), (x-1.35, inner+.02), (0., -1.), 1.16, (wares.scrip(rng), None, wares.herbs(rng, long=.3)))
    # the food: meal in a chest, milk in tubs, a quern, bowls on a shelf
    r.put(made.chest(rng, 1.0, .44, .55, 'boarded', 'old oak'), (fire[0]-1.55, inner-.24), (0., -1.), half=(.5, .22))
    for k in range(4):
        market.bowl(m, np.array([fire[0]-1.85+.2*k, inner-.26, .552]), rng, .085-.004*k)
    r.small(wares.spoon, (fire[0]-1.2, inner-.3), .4, .552)
    r.put(made.tub(rng, .36, .20, .24, water=[.62, .58, .50]), (fire[0]-2.25, inner-.28), half=(.22, .22))
    # the mill and the peat on the side of the door, out of the way
    corner = h.door+1.0
    r.put(quern(rng), (corner+.25, -inner+.36), half=(.24, .24))
    r.put(peat_heap(rng), (corner+.95, -inner+.34), half=(.36, .26))
    top_ = min(h.couples, key=lambda c: abs(c-fire[0]-.6))
    beam = h.under(top_, inner*.62)-.13
    for y, make in ((-.35, wares.flitch), (.05, wares.stockfish), (.42, wares.herbs), (-.75, wares.onions)):
        r.small(make, (top_, y), .5*np.pi, beam)
    byre(d, r, h, rng, inner, end, who)
    WORK.get(who, lambda *_: None)(r, h, rng, inner, end, fire)
    strewn(r, h, rng, inner, end, fire)
    r.done()
    sooty(d.mesh, h)
    d.done(place, title)
    q = h.floor()
    place.levels.append(([tuple(d.there(p)) for p in q], float(origin[2]), float(origin[2])))
    y0 = float(h.outline(np.array([1.5*np.pi]))[0, 1])
    place.levels.append(([tuple(d.there(p)) for p in ((h.door-.44, y0-.1), (h.door+.44, y0-.1), (h.door+.44, y0+1.3), (h.door-.44, y0+1.3))], float(origin[2]), float(origin[2])))
    door = [*d.there((h.door, y0)), float(origin[2])+.95, *(d.turned((.44, 0.))), .9]
    hole = [*d.there(h.smoke[:2]), float(origin[2])+float(h.smoke[2])-.2, *(d.turned((.2, 0.))), .1]
    place.interiors.append(dict(center=[*d.there((0., 0.)), float(origin[2])+1.4], half=[end+.1, inner, 1.9], angle=float(np.arctan2(d.along[1], d.along[0])), stops=4.4,
                                openings=[[float(v) for v in door], [float(v) for v in hole]]))


def floor(mesh, h, rng):
    """Beaten earth, dark and greasy round the hearth."""
    n = int(h.long/.13), int(h.deep/.13)
    u, v = np.meshgrid(np.linspace(-.5, .5, n[0]+1)*(h.long-1.2), np.linspace(-.5, .5, n[1]+1)*(h.deep-1.2), indexing='ij')
    p = np.column_stack([u.ravel(), v.ravel(), 0.*u.ravel()+h.seed])
    far = np.hypot(p[:, 0]-h.smoke[0], p[:, 1]-.05)
    z = .03*(noise(p, .9, 861)-.5)+.014*(noise(p, .25, 862)-.5)-.012
    tone = np.array([.112, .082, .060])*np.exp(.7*(noise(p, .7, 863)-.5)+.5*(noise(p, .16, 864)-.5))[:, None]*(.55+.45*smooth((far-.5)/1.1))[:, None]
    q = np.column_stack([p[:, :2], z])
    grid = q.reshape(*u.shape, 3)
    normal = unit(np.cross(np.gradient(grid, axis=0), np.gradient(grid, axis=1)))
    i = np.add.outer(np.arange(n[0])*(n[1]+1), np.arange(n[1])).ravel()
    mesh.add(q, normal, p[:, :2], tone, 'ground', np.concatenate([np.stack([i, i+n[1]+1, i+n[1]+2], 1), np.stack([i, i+n[1]+2, i+1], 1)]), .9, 0.)


def byre(d, r, h, rng, inner, end, who):
    """The lower end, where the cow stands in winter behind a wall of wattle."""
    x = h.door-1.05
    long = 1.55
    if x+end < 1.1:
        return
    for y in (-inner+.5*long+.05, inner-.5*long-.05):
        r.put(wattle(rng, long), (x, y), (1., 0.), half=(.5*long, .05))
    m = r.mesh
    # stakes with a tie of withy, a trough of boards, and a rack of hay
    for y in (-.5, .5):
        made.leg(m, [-end+.35, y*inner, -.05], [-end+.32, y*inner, 1.15], .035, made.WOODS['grey'], rng)
        t = np.linspace(0., 2.*np.pi, 14)
        q = np.array([-end+.35, y*inner, .55])+np.stack([.11*np.cos(t)+.09, .06*np.sin(t), .12*np.cos(t)], 1)
        kit.rods(m, q[:-1], q[1:], .010, OAK*.5, 'bark', 6, .9)
    r.small(tackle.truss, (-end+.55, 0.), .5*np.pi, .16)
    r.small(tackle.truss, (-end+.62, .32), .5*np.pi+.2, .16)
    m.join(made.leaning(tackle.spade(rng), [x-.25, inner-.35, 0.], [x-.12, inner-.10, 1.1]))
    # litter, deep and brown
    k = 1300
    p = np.stack([rng.uniform(-end, x-.1, k), rng.uniform(-inner, inner, k)], 1)
    wares.rushes(m, p, rng, d.level, fresh=0.)


def herds(r, h, rng, inner, end, fire):
    """Whoever goes with the cattle: a crook, horn, and cheese on the shelf."""
    r.mesh.join(made.leaning(made.broom(rng), [h.door+.85, -inner+.12, 0.], [h.door+1.0, -inner+.02, 1.3]))
    m = Mesh()
    made.leg(m, [0., 0., 0.], [0., 0., 1.5], .014, made.WOODS['ash'], rng)
    t = np.linspace(-.5*np.pi, .9*np.pi, 12)
    q = np.stack([.06+.06*np.sin(t), 0.*t, 1.5+.06-.06*np.cos(t)+.0], 1)
    kit.rods(m, q[:-1], q[1:], .013, made.WOODS['ash'], 'timber', 7)
    r.mesh.join(made.leaning(m, [h.door+.70, -inner+.16, 0.], [h.door+.78, -inner+.03, 1.4]))
    r.put(made.shelf(rng, .9, .20, 'grey'), (fire[0]+.95, inner+.06), (0., -1.), 1.02)
    r.small(tackle.cheeses, (fire[0]+.95, inner-.05), 0., 1.022)


def boatman(r, h, rng, inner, end, fire):
    """The boatman: oars under the roof, nets over a pole, and fish in the smoke."""
    m = r.mesh
    for k in range(2):
        z, y = h.under(0., inner*.80)-.12, inner*(.74-.09*k)
        made.leg(m, [-1.6, y, z], [1.35, y+.02, z+.01], .021, made.WOODS['ash'], rng)
        made.board(m, [1.3, y+.02, z+.01], [2.0, y+.02, z+.01], .13, .02, made.WOODS['ash'], rng)
    r.put(net(rng, 1.4), (h.door-.55 if h.long > 11. else fire[0]-1.1, inner*.42), (0., -1.), 1.42)
    r.small(wares.stockfish, (fire[0]-.2, .2), 0., h.under(fire[0], .2)-.05)
    r.small(wares.stockfish, (fire[0]+.3, -.2), 1., h.under(fire[0], .2)-.05)


def smith(r, h, rng, inner, end, fire):
    r.put(doorsteps.anvil(rng), (h.door-.75, inner-.55), half=(.25, .25))
    r.small(wares.tongs, (h.door-.35, inner-.5), .3)


def ponies(r, h, rng, inner, end, fire):
    """Whoever lets ponies: pack saddles of wood and straw rope, halters."""
    m = Mesh()
    for s in (-1., 1.):
        for x in (-.18, .18):
            made.board(m, [x, 0., .30], [x+s*.0, s*.20, 0.], .06, .03, made.WOODS['ash'], rng, up=np.array([1., 0., 0.]))
        made.board(m, [-.28, s*.17, .05], [.28, s*.17, .05], .11, .025, made.WOODS['ash'], rng, up=np.array([0., s, .3]))
    r.small(lambda q: m, (h.door-.7, inner-.4), .3, 0.)
    hang_up(r, made.pegs(rng, 1.0, 4, 'grey'), (h.door-.4, inner+.03), (0., -1.), 1.15, (wares.scrip(rng), wares.saddlebags(rng), None, wares.scrip(rng)))


WORK = dict(herds=herds, boatman=boatman, smith=smith, ponies=ponies)


def strewn(r, h, rng, inner, end, fire):
    """Heather and straw on the floor, thin where people go."""
    k = 3000
    p = np.stack([rng.uniform(-end, end, k), rng.uniform(-inner, inner, k)], 1)
    patch = noise(np.column_stack([p, 0.*p[:, 0]])+h.seed, .55, 865)
    far = np.hypot(p[:, 0]-fire[0], p[:, 1]-fire[1])
    edge = np.minimum(inner-abs(p[:, 1]), end-abs(p[:, 0]))
    much = np.clip(.75*smooth((patch-.42)/.25)+.5*np.exp(-edge/.3), 0., 1.)*smooth((far-.95)/.5)
    p = p[rng.random(k) < .55*much]
    wares.rushes(r.mesh, p, rng, r.h.level, long=(.10, .32), fresh=.05)
    p = np.stack([rng.uniform(-end, end, 900), rng.uniform(-inner, inner, 900)], 1)
    p = p[np.hypot(p[:, 0]-fire[0], p[:, 1]-fire[1]) > .8]
    wares.chaff(r.mesh, np.column_stack([p, np.full(len(p), .001)]), rng.uniform(.0018, .0048, len(p)), kit.paint([.22, .16, .09], rng, len(p), .35, .06), rng)


def sooty(mesh, h):
    """Everything high up is dark with smoke."""
    v, _ = mesh.arrays()
    v[:, 6:9] *= (1.-.72*smooth((v[:, 2]-1.15)/1.3))[:, None].astype('f4')


# the rooms of the castle

def of_castle(place, room):
    """A room.Room of castle.py as a dwelling."""
    return Dwelling(room.name.lower(), place.lone('indoors', room.name), room.origin, room.along)


def hall(place, room):
    """The great hall: a fire in the middle, the high table on a dais at the end,
    trestles along the walls, and the keeper's roll beside him."""
    d = of_castle(place, room)
    rng, r = d.rng, Room(d, 'hall', 0., 'Hall')
    m, w, deep = r.mesh, room.wide, room.deep
    mid = .5*deep
    # The fire burns on a block of masonry that comes up through the boards.
    fire = np.array([.44*w, mid])
    for k in range(4):
        y = fire[1]+(k-1.5)*.62
        rubble.heads(m, [fire[0]-1.24, y], [fire[0]+1.24, y], .61, -.040, rng, thick=(.07, .085), size=(.38, .78))
    d.hearth(fire, .34, .95, 'cut')
    # the dais
    x0 = w-3.1
    made_n = int(deep/.24)
    for k in range(made_n):
        y = (k+.5)*deep/made_n
        made.board(m, [x0, y, .15], [w-.02, y, .15], deep/made_n-.006, .035, made.WOODS['old oak'], rng, worn=.7)
    made.board(m, [x0-.015, .02, .09], [x0-.015, deep-.02, .09], .16, .03, made.WOODS['old oak'], rng, up=np.array([-1., 0., 0.]))
    place.levels.append(([tuple(d.there(p)) for p in ((x0, 0.), (w, 0.), (w, deep), (x0, deep))], room.level+.168, room.level+.168))
    raised = Room(d, 'hall', .168, 'Hall')
    raised.mesh = m
    raised.put(made.table(rng, 3.3, .80), (w-1.75, mid), (-1., 0.), half=(1.5, .22))
    raised.put(wares.tablecloth(rng, 2.3, .80), (w-1.75, mid-.35), (-1., 0.), .762)
    for y, back in ((mid, True), (mid+1.05, False), (mid-1.05, False)):
        piece = made.chair(rng) if back else made.stool(rng, .42, 'square', 'old oak')
        raised.put(piece, (w-.88, y), (-1., 0.))
        raised.place(f'high-{["lord", "left", "right"][0 if back else (1 if y > mid else 2)]}', (w-.92, y), (-1., 0.), .435 if back else .42)
    raised.put(wares.wall_cloth(rng, 2.9, 1.5, (.235, .062, .038), 'stars', 9), (w-.04, mid), (-1., 0.), 2.35)
    z = .168+.7665
    roll(m, np.array([w-1.80, mid-.10, z]), rng)
    for y, high in ((mid-.75, .24), (mid+.62, .20)):
        raised.small(wares.pricket, (w-1.70, y), 0., .7665, high=high)
    raised.small(wares.cup, (w-1.55, mid+.25), 0., .7665, high=.09)
    street.pot(m, np.array([w-1.95, mid+1.05, z]), .085, rng, 'jug', 'green')
    raised.small(wares.dish, (w-1.7, mid-1.2), 0., .7665, r=.13)
    market.loaf(m, np.array([w-1.7, mid-1.2, z+.02]), rng, .085, np.array([.215, .125, .055]))
    # two long tables for the men, with benches
    for side, y in ((1., deep-1.30), (-1., 1.30)):
        at = (.50*w, y)
        r.put(made.table(rng, 4.4, .72), at, half=(2.1, .16))
        guests = [(s, side*(1. if k % 2 else -1.)) for k, s in enumerate((-1.6, -.9, -.2, .55, 1.3))]
        meal(r, at, 4.0, .7605, guests)
        r.bench(f'long-{"a" if side > 0. else "b"}', made.form(rng, 4.2, top='oak'), (at[0], y+side*1.02), (0., -side), .43, (-1.5, -.75, 0., .75, 1.5))
        r.bench(f'long-{"a" if side > 0. else "b"}-front', made.form(rng, 3.2, top='ash'), (at[0]+.3, y-side*.98), (0., side), .43, (-1.1, 0., 1.1))
    # arms on the wall: shields and spears of the garrison, and a chest for the pay
    for k in range(5):
        m.join(made.leaning(spear(rng, 2.3+.1*rng.random()), [1.0+.16*k, deep-.34, 0.], [1.02+.16*k, deep-.05, 2.2]))
    for k in range(3):
        r.put(buckler(rng, .19), (2.4+.62*k, deep-.05), (0., -1.), 1.75)
    r.put(made.chest(rng, 1.25, .50, .56, 'bound', 'old oak'), (.40, mid+1.1), (1., 0.), half=(.62, .25))
    r.put(made.aumbry(rng), (.34, mid-1.5), (1., 0.), half=(.54, .22))
    for x in (.62*w, .24*w):
        r.lamp((x, mid, 2.7), (0., 1.), room.eaves-room.level+.02)
    strew(r, d, w, deep, [(.44*w, mid)], [((.12*w, deep-.4), (.2*w, mid), (.8*w, mid)), ((.2*w, mid), (.2*w, 1.)), ])
    r.done()
    d.done(place, 'Hall goods')
    place.interiors.append(room.interior())
    p = d.there((.44*w, mid))
    place.smokes.append([*p, room.ridge+.35, .8])
    louvre(place, room, .44*w)


def louvre(place, room, x):
    """The opening over the fire, with boards against the rain."""
    m = Mesh()
    rng = place.lone('louvre', room.name)
    rise = room.ridge-room.level
    for y in (-.42, .42):
        for s in (-.62, .62):
            kit.beams(m, [[x+s, .5*room.deep+y, rise-.75]], [[x+s, .5*room.deep+y, rise+.62]], .10, .10, OAK*.5, rng, cuts=3, hewn=.004)
        for z in np.linspace(-.12, .50, 5):
            kit.beams(m, [[x-.66, .5*room.deep+y*1.02, rise+z]], [[x+.66, .5*room.deep+y*1.02, rise+z]], .15, .02, OAK*.6, rng, up=unit(np.array([0., np.sign(y)*1., .9])), cuts=3, hewn=.003)
    for k in (-1., 1.):
        a, b = np.array([x-.86, .5*room.deep+k*.66, rise+.52]), np.array([x+.86, .5*room.deep+k*.66, rise+.52])
        for t in np.linspace(0., 1., 6)[:-1]:
            u = np.array([0., -k*.66, .44])
            made.board(m, a+u*(t+.1), b+u*(t+.1), .175, .022, made.WOODS['grey'], rng, up=unit(np.array([0., k*.44, .66])), worn=.6)
    place.part(f'Louvre {room.name}', m.placed(room.origin, room.along))


def roll(mesh, at, rng):
    """A roll of parchment, spread open between a knife and an ink horn."""
    x = np.linspace(-.17, .17, 24)
    y = np.linspace(-.11, .11, 9)
    xx, yy = np.meshgrid(x, y, indexing='ij')
    curl = .055*np.clip((abs(xx)-.115)/.055, 0., 1.)**2
    q = np.stack([yy, xx*(1.-.12*(curl > 0.)), .003+curl], -1)+at
    line = (np.sin(yy*2.*np.pi/.022) > .55) & (abs(xx) < .10) & (abs(yy) < .095)
    tone = np.where(line[..., None], [.20, .15, .10], [.58, .50, .36])
    n = unit(np.cross(np.gradient(q, axis=0), np.gradient(q, axis=1)))
    n = np.where(n[..., 2:] < 0., -n, n)
    i = np.add.outer(np.arange(23)*9, np.arange(8)).ravel()
    f = np.concatenate([np.stack([i, i+9, i+10], 1), np.stack([i, i+10, i+1], 1)])
    mesh.add(q, n, np.stack([xx, yy], -1), tone, 'plain', np.concatenate([f, f[:, ::-1]]), .8)
    for s in (-1., 1.):
        kit.rods(mesh, [at+[-.13, s*.152, .030]], [at+[.13, s*.152, .030]], .022, [.55, .47, .34], 'plain', 12, .8)
    kit.turned(mesh, at+[.16, .20, 0.], [(.022, 0.), (.024, .03), (.017, .05), (.010, .05), (.010, .03)], [.05, .04, .035], 'plain', 16, .4)
    kit.rods(mesh, [at+[.16, .20, .03]], [at+[.21, .27, .19]], .0022, [.75, .72, .66], 'plain', 5, .7)


def meal(r, at, long, top, guests):
    import rooms
    rooms.meal(r, at, long, top, guests)


def strew(r, d, wide, deep, fires, ways, many=15000):
    """Rushes over a floor, thin where people go and none near a fire."""
    import rooms
    rng = r.rng
    p = np.stack([rng.uniform(.1, wide-.1, many), rng.uniform(.1, deep-.1, many)], 1)
    patch = noise(np.column_stack([p, 0.*p[:, 0]])+rng.uniform(0., 50., 3), .7, 871)*.6+noise(np.column_stack([p, 0.*p[:, 0]]), .22, 872)*.4
    much = smooth((patch-.36)/.30)*(1.-.92*np.minimum(rooms.worn(p, [(line, 1.) for line in ways], .6), 1.))
    edge = np.minimum(np.minimum(p[:, 0], wide-p[:, 0]), np.minimum(p[:, 1], deep-p[:, 1]))
    much = np.clip(much+.5*np.exp(-edge/.35), 0., 1.)
    for f in fires:
        much *= smooth((np.hypot(*(p-np.array(f)).T)-1.25)/.8)
    wares.rushes(r.mesh, p[rng.random(many) < .8*much], rng, d.level, fresh=.10)
    k = many//5
    p = np.stack([rng.uniform(.1, wide-.1, k), rng.uniform(.1, deep-.1, k)], 1)
    wares.chaff(r.mesh, np.column_stack([p, np.full(k, .002)]), rng.uniform(.0018, .0048, k), kit.paint([.24, .185, .10], rng, k, .35, .06), rng)


def kitchen(place, room):
    """A broad hearth against the wall with pots on chains, a table where meat is
    cut, and tubs, casks and wood round it."""
    d = of_castle(place, room)
    rng, r = d.rng, Room(d, 'kitchen', 0., 'Kitchen')
    m, w, deep = r.mesh, room.wide, room.deep
    fire = np.array([w-1.75, .55*deep])
    # The block of its hearth is still there, as high as a table.
    high = .72
    m.join(yard.block(rng, 2.9, 2.0, high).placed([*fire, 0.], (0., 1.)))
    d.hearth(fire, .32, .5, False, high)
    d.shut.append((fire-[1.02, 1.48], fire+[1.02, 1.48]))
    beam = room.eaves-room.level+.02
    for k, (u, v) in enumerate(((-.12, .30), (.10, -.28))):
        chain(m, fire+[u, v], .62+high, beam+1.2)
        r.small(cauldron, (*(fire+[u, v]), 0.), k*2., .30+high, r=.20-.03*k)
    kit.beams(m, [[fire[0], fire[1]-1.1, beam+1.22]], [[fire[0], fire[1]+1.1, beam+1.22]], .12, .14, OAK*.4, rng, cuts=4, hewn=.006)
    r.put(made.table(rng, 2.6, .85, top='scrubbed'), (.45*w, .5*deep), half=(1.2, .24))
    at = np.array([.45*w, .5*deep, .7605])
    # the block for meat stands on the floor beside it
    stump = np.array([.45*w-1.75, .5*deep+.10])
    m.join(stock.chopping(rng).placed([*stump, 0.], (1., .1)))
    d.shut.append((stump-.27, stump+.27))
    r.small(wares.basin, at+[.15, .1, 0.], 0., .7605)
    r.small(wares.onions, (.45*w+.62, .5*deep-.1), 0., 1.0, many=9)
    for k in range(3):
        market.bowl(m, at+[.95, .15, .019*k], rng, .10-.004*k)
    r.small(wares.knife, at+[-.1, -.22, 0.], .4, .7605)
    # what is kept: casks along the wall, a brine tub, sacks of oatmeal
    for k, x in enumerate((.55, 1.32, 2.05)):
        r.put(street.cask(rng), (x, .45), half=(.33, .33))
    r.put(made.tub(rng, .50, .30, .34, water=[.10, .07, .05]), (.6, 2.1), half=(.32, .32))
    for k, (x, y) in enumerate(((.5, deep-.5), (1.05, deep-.45), (.75, deep-1.0))):
        street.sack(m, np.array([x, y, 0.]), rng, .30)
    d.shut.append(((.1, deep-1.35), (1.4, deep-.1)))
    r.put(made.billets(rng, .6, 1.6, .8), (w-.4, .85), (-1., 0.), half=(.8, .32))
    r.put(quern(rng), (.33*w, .5), half=(.26, .26))
    r.put(made.shelf(rng, 2.0, .26), (.42*w, deep-.03), (0., -1.), 1.45)
    for k, x in enumerate(np.linspace(-.85, .85, 7)):
        p = np.array([.42*w+x, deep-.16, 1.4505])
        if k % 3 == 0:
            street.pot(m, p, .082, rng, 'jug')
        elif k % 3 == 1:
            market.bowl(m, p, rng, .10)
        else:
            r.small(wares.dish, (p[0], p[1]), 0., 1.4505, r=.11)
    for x, make in ((.30*w, wares.flitch), (.30*w+.05, wares.flitch), (.56*w, wares.stockfish), (.56*w, wares.herbs)):
        r.small(make, (x, rng.uniform(.3, .7)*deep), .5*np.pi, beam-.12)
    r.put(made.stool(rng, .40, 'round', 'elm'), fire+[-1.72, 1.1], unit(np.array([1., -.5])))
    r.place('stool', fire+[-1.72, 1.1], unit(np.array([1., -.5])), .40, edge=.13)
    r.lamp((.45*w, .5*deep-.7, 2.3), (0., 1.), beam)
    strew(r, d, w, deep, [fire], [((.5*w, deep), (.5*w, .5*deep), (.8*w, .5*deep)), ((.2*w, 1.), (.45*w, .3*deep), (.8*w, .4*deep))], 3600)
    r.done()
    d.done(place, 'Kitchen goods')
    place.interiors.append(room.interior())
    place.smokes.append([*d.there(fire), room.ridge+.35, 1.])
    louvre(place, room, float(fire[0]))


def chapel(place, room):
    """The chapel: an altar of rubble with a cloth, a cross and two lights, and a
    bench along the wall for the old."""
    d = of_castle(place, room)
    rng, r = d.rng, Room(d, 'chapel', 0., 'Chapel')
    m, w, deep = r.mesh, room.wide, room.deep
    # the chapel lies with its length across the first side; its altar is at the far end
    x, y = .5*w, deep-.75
    n = 3
    for k in range(n):
        rubble.heads(m, (x-.85, y), (x+.85, y), .72, .02+.29*k, rng, thick=(.26, .28), size=(.35, .55))
    rubble.heads(m, (x-.92, y), (x+.92, y), .82, .90, rng, thick=(.09, .10), size=(1.84, 1.9))
    r.put(wares.tablecloth(rng, 1.75, .74, (.30, .10)), (x, y), (0., -1.), 1.00)
    r.small(tackle.cross, (x, y+.12), 0., 1.005, high=.42)
    for s in (-.55, .55):
        r.small(wares.pricket, (x+s, y+.05), 0., 1.005, high=.26, wax=True)
    d.shut.append(((x-.95, y-.45), (x+.95, y+.45)))
    r.put(wares.wall_cloth(rng, 1.5, 1.2, (.070, .100, .155), 'stars', 6), (x, deep-.04), (0., -1.), 2.4)
    r.bench('bench', made.form(rng, 2.2, .42, .30, top='old oak'), (w-.22, .40*deep), (-1., 0.), .42, (-.7, 0., .7), half=(1.05, .14))
    r.put(made.stool(rng, .44, 'square', 'old oak'), (.4, y-.4), (1., -.4))
    r.small(wares.basin, (.4, y-.4), 0., .441, wide=.15)
    r.lamp((x, .45*deep, 2.35), (0., 1.), room.eaves-room.level+.02)
    strew(r, d, w, deep, [], [((x, 0.), (x, deep-1.6))], 2400)
    r.done()
    d.done(place, 'Chapel goods')
    place.interiors.append(room.interior())


def lodging(place, room):
    """Where the men of the castle sleep: beds in a row, chests, and their things."""
    d = of_castle(place, room)
    rng, r = d.rng, Room(d, 'lodging', 0., 'Lodging')
    m, w, deep = r.mesh, room.wide, room.deep
    # eight of them, with their heads to the wall and room to get up on one side
    for k in range(8):
        x = .92+1.80*k
        r.bed(f'bed-{k+1}', (x, 1.20), (1., 0.), wide=.98, head=.54, foot=.38, cover=PLAID[k % 4], state='slept' if k % 3 else 'made', tone='grey')
        hang_up(r, made.pegs(rng, .7, 3, 'grey'), (x+.88, .03), (0., 1.), 1.62, (wares.cloak(rng, 1.0, .36, PLAID[(k+1) % 4], hood=False) if k % 2 == 0 else None, wares.scrip(rng) if k % 3 else None, None))
        if k % 3 == 1:
            r.small(wares.boots, (x+.82, .55), 1.2)
    for k, x in enumerate((1.2, 13.2)):
        r.put(made.chest(rng, 1.0, .42, .46, 'boarded', 'grey'), (x, deep-.25), (0., -1.), half=(.5, .2))
    for k in range(4):
        m.join(made.leaning(spear(rng, 2.2), [3.2+.15*k, deep-.30, 0.], [3.2+.15*k, deep-.04, 2.1]))
    r.put(made.stool(rng, .40, 'round', 'ash'), (10.6, deep-.55), (0., -1.))
    r.place('stool', (10.6, deep-.55), (0., -1.), .40)
    r.lamp((.55*w, .62*deep, 2.2), (0., 1.), room.eaves-room.level+.02)
    strew(r, d, w, deep, [], [((.5, .65*deep), (w-.5, .65*deep))], 3600)
    r.done()
    d.done(place, 'Lodging goods')
    place.interiors.append(room.interior())


def guard(place, room):
    """The room of the guard: a fire in an iron basket, a bench, a table with dice."""
    d = of_castle(place, room)
    rng, r = d.rng, Room(d, 'guard', 0., 'Guard room')
    m, w, deep = r.mesh, room.wide, room.deep
    r.put(made.table(rng, 1.3, .62, legs='frame', top='elm'), (.62*w, .72*deep), half=(.55, .2))
    wares.merels(m, [.62*w-.15, .72*deep, .7605], .09, rng, .1)
    for k in range(2):
        r.small(wares.cup, (.62*w+.25, .72*deep+.12*(2*k-1)), 0., .7605)
    street.pot(m, np.array([.62*w+.45, .72*deep, .7605]), .075, rng, 'jug', 'olive')
    r.bench('bench', made.form(rng, 1.5, top='oak'), (.62*w, .72*deep+1.0), (0., -1.), .43, (-.4, .4))
    r.put(made.stool(rng, .41, 'log', 'elm'), (.62*w, .72*deep-.80), (0., 1.))
    r.place('stool', (.62*w, .72*deep-.80), (0., 1.), .41, edge=.12)
    d.hearth((.72*w, .20*deep), .30, .48, 'cut')
    # a rack that was made for thirty spears, and thirteen stand in it
    y0, long = .30*deep, 2.7
    for z in (.10, 1.35):
        made.board(m, [w-.20 if z < 1. else w-.10, y0, z], [w-.20 if z < 1. else w-.10, y0+long, z], .14, .05, made.WOODS['old oak'], rng)
    for k in range(31):
        made.leg(m, [w-.17, y0+k*long/30., 1.37], [w-.24, y0+k*long/30., 1.40], .010, made.WOODS['ash'], rng, around=6)
    for k in (0, 1, 2, 3, 5, 6, 9, 10, 11, 14, 15, 21, 22):
        y = y0+(k+.5)*long/30.
        m.join(made.leaning(spear(rng, 2.25+.1*rng.random(), 'spear' if k % 5 else 'bill'), [w-.21, y, .12], [w-.13, y+rng.normal(0., .01), 1.36]))
    d.shut.append(((w-.32, y0), (w, y0+long)))
    for k in range(2):
        r.put(buckler(rng, .19), (w-.05, .92*deep-.42*k), (-1., 0.), 1.72)
    hang_up(r, made.pegs(rng, 1.1, 4, 'grey'), (.5*w, deep-.03), (0., -1.), 1.65, (wares.cloak(rng, 1.05, .44, PLAID[1]), None, wares.scrip(rng), wares.cloak(rng, .98, .40, PLAID[3], hood=False)))
    strew(r, d, w, deep, [(.72*w, .20*deep)], [((0., .45*deep), (.5*w, .5*deep))], 900)
    r.done()
    d.done(place, 'Guard goods')
    place.interiors.append(room.interior())


ROOMS = dict(Hall=hall, Kitchen=kitchen, Chapel=chapel, Lodging=lodging, Guard=guard)


def furnish(place):
    for room in place.castle.rooms:
        ROOMS[room.name](place, room)
