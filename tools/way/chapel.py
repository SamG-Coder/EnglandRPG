"""The chapel at the bridge, and the cell of the hermit who prays in it.

A chapel with a hermit is on record at Stamford Bridge in 1348. Nothing of it is
left and nobody drew it. So it is as small and plain as chapels at bridges and
fords were: one room, narrow lights, a bell in the gable, and a cell of one bay
leaning on its north side. He lived by what those who crossed gave him and kept
the way mended for it.

Its own axes: x from the west wall to the altar, y to the north, z from the
floor."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent/'city'))
import carve  # noqa: E402
import church  # noqa: E402
import furniture as made  # noqa: E402
import kit  # noqa: E402
import market  # noqa: E402
import roof  # noqa: E402
import rooms  # noqa: E402
import stone  # noqa: E402
import street  # noqa: E402
import tackle  # noqa: E402
import village_church as parish  # noqa: E402
import village_rooms  # noqa: E402
import wares  # noqa: E402
from floor import FINER  # noqa: E402
from furniture import board, leaning  # noqa: E402
from kit import UP, unit  # noqa: E402
from stone import Opening  # noqa: E402
from weather import noise  # noqa: E402

X, Y = np.array([1., 0., 0.]), np.array([0., 1., 0.])
LONG, WIDE, THICK, EAVES = 8.0, 4.8, .70, 3.05
SAND = np.array([.36, .315, .235])
LIME = np.array([.70, .665, .585])
DOOR = 1.85                      # its middle, in the south wall
# the cell: from here to there along the north wall, how far out, and its door
CELL, OUT, CELL_WALL = (2.9, 7.4), 2.75, .42
CELL_DOOR = 2.02                 # along its north wall from the east corner
SOUTH = [Opening(DOOR, 0., .46, 1.42, 1.25, .22, .34), Opening(4.55, 1.45, .125, 2.18, 1.6, .16, .20), Opening(6.55, 1.45, .125, 2.18, 1.6, .16, .20)]
EAST = [Opening(.5*WIDE-.33, 1.50, .17, 2.45, 1.8, .17, .20), Opening(.5*WIDE+.33, 1.50, .17, 2.45, 1.8, .17, .20)]
WEST = [Opening(.5*WIDE, 2.05, .15, 2.75, 1.6, .16, .20)]
# he sees the altar from his bed through this
SQUINT = Opening(6.35, 1.18, .13, 1.44, None, .10, .16)


def lined(mesh, a, b, high, holes, thick, rng, top=None, tone=LIME, spread=.20, drop=.22):
    """The inner side of a wall from a to b, limed, with the room on its left
    hand. The light widens inwards through every hole. Holes count from a."""
    a, b = np.append(np.asarray(a, float), 0.)[:3], np.append(np.asarray(b, float), 0.)[:3]
    long = float(np.hypot(*(b-a)[:2]))
    u = (b-a)/long
    n = np.cross(UP, u)
    seed = rng.uniform(0., 50., 3)

    def ring(o, grow, drop, count=9):
        """The outline of a hole from its left foot over the arch to the right."""
        half, z = o.half+grow, o.spring+.5*grow
        if o.rise is None:
            pts = [[-half, o.sill-drop], [-half, z], [half, z], [half, o.sill-drop]]
        else:
            r = o.rise*half
            end = np.arccos(np.clip((r-half)/r, -1., 1.))
            t = np.linspace(0., end, count)
            left = np.stack([(r-half)-r*np.cos(t), z+r*np.sin(t)], 1)
            pts = np.concatenate([[[-half, o.sill-drop]], left, (left*[-1., 1.])[-2::-1], [[half, o.sill-drop]]])
        pts = np.array(pts)
        pts[:, 1] = np.maximum(pts[:, 1], 0.)
        return pts+[o.at, 0.]
    wide = {id(o): ring(o, spread if o.sill > .1 else .10, drop if o.sill > .1 else 0.) for o in holes}

    knots = [np.linspace(0., long, max(2, int(long/.30)+1))]+[w[:, 0] for w in wide.values()]
    s = np.unique(np.round(np.concatenate(knots), 4))
    s = s[np.append(True, np.diff(s) > .004)]
    head = top or (lambda q: np.full(np.shape(q), high))
    for l, r in zip(s[:-1], s[1:]):
        m = .5*(l+r)
        spans = [(np.zeros(2), np.asarray(head(np.array([l, r])), float))]
        for w in wide.values():
            if w[0, 0] < m < w[-1, 0]:
                arch = np.interp([l, r], w[1:-1, 0], w[1:-1, 1])
                spans = [(spans[0][0], np.full(2, w[0, 1])), (arch, spans[0][1])]
        for low, up in spans:
            if (up-low).max() < .01:
                continue
            k = max(1, int((up-low).max()/.34))
            t = np.linspace(0., 1., k+1)[:, None]
            z = low+t*(up-low)
            q = a+np.array([l, r])[None, :, None]*u+z[..., None]*UP
            f = q.reshape(-1, 3)
            bump = .012*(noise(f+seed, .55)-.5)+.006*(noise(f+seed, .17)-.5)
            f = f+bump[:, None]*n
            foul = np.clip(1.-f[:, 2:3]/.5, 0., 1.)
            colour = tone*np.exp(.30*(noise(f+seed, .8, 5)-.5))[:, None]*(1.-.45*foul*foul*[1., 1.08, 1.2])
            i = np.arange(k)*2
            mesh.add(f, np.broadcast_to(n, f.shape), np.stack([np.tile([l, r], k+1), z.ravel()], 1), colour, 'render',
                     np.concatenate([np.stack([i, i+1, i+3], 1), np.stack([i, i+3, i+2], 1)]), .92)
    # from the face of the room to the back of the stones round the hole
    for o in holes:
        w, tight = wide[id(o)], ring(o, .004, 0.)
        inner, outer = a+w[:, :1]*u+w[:, 1:]*UP, a+tight[:, :1]*u+tight[:, 1:]*UP-n*(thick-o.reveal)
        for i in range(len(w)-1):
            q = np.array([outer[i], inner[i], inner[i+1], outer[i+1]])
            kit.flat(mesh, q[::-1], tone*rng.uniform(.95, 1.02), 'render', .92)
        if o.sill > .1:
            kit.flat(mesh, np.array([outer[0], outer[-1], inner[-1], inner[0]])[::-1][[1, 2, 3, 0]], tone*.86, 'render', .92)


def leaf(mesh, hinge, way, wide, high, rng, tone=(.17, .125, .085), arch=.30):
    """A door of boards that stands open, hung on two irons. way is where its
    free edge is from the hinge."""
    d = np.append(unit(np.asarray(way, float)), 0.)
    n = max(3, int(round(wide/.2)))
    w = wide/n
    out = np.cross(d, UP)
    s = (np.arange(n)+.5)*w
    o = np.asarray(hinge, float)
    up = high-arch*abs(2.*s/wide-1.)**1.8
    kit.beams(mesh, o+s[:, None]*d+UP*.03, o+s[:, None]*d+up[:, None]*UP, w-.004, .036, kit.paint(tone, rng, n, .1, .015), rng, up=out, cuts=4, hewn=.003)
    for z in (.36, high-.52):
        kit.boxes(mesh, [o+d*(.48*wide)+UP*z+out*.021], [.46*wide, .004, .022], street.IRON, rng, np.stack([d, out, UP], 1), .002, 'iron', .6)


def shell(rng, cap):
    """The stone, the roof of tiles, the bell and the leaning cell. cap is how
    the roof looks."""
    c = church.Church(rng, (.13, .31), (.18, .60), SAND, .11)
    c.look = cap
    north = [Opening(LONG-SQUINT.at, SQUINT.sill, SQUINT.half, SQUINT.spring, None, .10, .16)]
    c.hall(0., LONG, 0., WIDE, EAVES, SOUTH, north, EAST, WEST)
    m, mid = c.mesh, .5*WIDE
    t = np.tan(roof.PITCH)
    # within: limed walls, and the floor
    w0, w1, y0, y1 = THICK, LONG-THICK, THICK, WIDE-THICK
    turned = lambda o, at: Opening(at, o.sill, o.half, o.spring, o.rise, o.ring, o.reveal, foot=o.foot)
    gable = lambda s: EAVES+.02+t*(.5*(y1-y0)-abs(np.asarray(s, float)-.5*(y1-y0)))+t*THICK-.10
    lined(m, (w0, y0), (w1, y0), EAVES+.8, [turned(o, o.at-w0) for o in SOUTH], THICK, rng)
    lined(m, (w1, y0), (w1, y1), EAVES, [turned(o, o.at-y0) for o in EAST], THICK, rng, gable, spread=.13)
    lined(m, (w1, y1), (w0, y1), EAVES+.8, [turned(SQUINT, w1-SQUINT.at)], THICK, rng, spread=.05, drop=.04)
    lined(m, (w0, y1), (w0, y0), EAVES, [turned(o, y1-o.at) for o in WEST], THICK, rng, gable)
    flags(m, rng, w0, w1, y0, y1)
    # collars and rafters carry the boards under the tiles
    x = np.arange(w0+.25, w1, .62)
    k = len(x)
    oak = lambda q: kit.paint(kit.OAK*.62, rng, q, .10, .012)
    for s in (-1., 1.):
        foot = np.stack([x, np.full(k, mid+s*(.5*(y1-y0)+.02)), np.full(k, EAVES+t*(THICK-.02)-.12)], 1)
        head = np.stack([x, np.full(k, mid+s*.02), np.full(k, EAVES+t*mid-.14)], 1)
        kit.beams(m, foot, head, .10, .11, oak(k), rng, up=np.array([0., s*np.sin(roof.PITCH), np.cos(roof.PITCH)]), cuts=3, hewn=.004)
    z = EAVES+t*mid-1.25
    half = 1.25/t-.06
    kit.beams(m, np.stack([x, np.full(k, mid-half), np.full(k, z)], 1), np.stack([x, np.full(k, mid+half), np.full(k, z)], 1), .09, .10, oak(k), rng, cuts=2, hewn=.004)
    # a wall plate on each side, and one tie on which the light hangs
    for y in (y0+.09, y1-.09):
        kit.beams(m, [[w0, y, EAVES+t*THICK-.42]], [[w1, y, EAVES+t*THICK-.42]], .16, .14, oak(1), rng, cuts=7, hewn=.006)
    kit.beams(m, [[4.9, y0, EAVES+.26]], [[4.9, y1, EAVES+.26]], .20, .20, oak(1), rng, cuts=5, hewn=.008)

    bellcote(m, rng, EAVES+t*mid+.30)
    leaf(m, (DOOR+.50, y0+.05, 0.), (.10, 1.), .92, 2.02, rng)
    kit.flat(m, [[DOOR-.5, -.02, .004], [DOOR+.5, -.02, .004], [DOOR+.5, y0, .004], [DOOR-.5, y0, .004]], SAND*.62, 'flagstone', .8)
    cell(c, rng, y1)
    # the rain runs down in streaks below the sills
    for o in SOUTH[1:]:
        m.ledges.append((np.array([o.at-o.half-.12, -.05, o.sill]), np.array([o.at+o.half+.12, -.05, o.sill]), .2, .9))
    for o, x in [(o, LONG+.05) for o in EAST]+[(o, -.05) for o in WEST]:
        m.ledges.append((np.array([x, o.at-o.half-.12, o.sill]), np.array([x, o.at+o.half+.12, o.sill]), .2, .9))
    return c


def flags(m, rng, x0, x1, y0, y1):
    """Broken flags in the nave, a step to the altar."""
    y = y0
    while y < y1-.05:
        w = min(rng.uniform(.42, .66), y1-y)
        x = x0-rng.uniform(0., .4)
        while x < x1:
            l = rng.uniform(.45, .95)
            a, b = max(x, x0), min(x+l, x1)
            if b-a > .06:
                q = np.array([.5*(a+b), y+.5*w, -.05+rng.normal(0., .003)])
                kit.boxes(m, [q], [.5*(b-a)-.006, .5*w-.006, .05], kit.paint(SAND*.70, rng, 1, .16, .02), rng, None, .008, 'flagstone', .78)
            x += l
        y += w
    kit.flat(m, [[x0, y0, -.02], [x1, y0, -.02], [x1, y1, -.02], [x0, y1, -.02]], [.10, .085, .065], 'loam', .95, FINER)
    kit.boxes(m, [[x1-.80, .5*(y0+y1), .06]], [.80, .5*(y1-y0), .075], SAND*.82, rng, None, .02, 'flagstone', .8)


def bellcote(m, rng, z):
    """An arch of stone on the west gable, with a bell as large as a bucket."""
    x, y = .22, .5*WIDE
    cut = dict(tone=SAND, course=(.13, .22), block=(.16, .3))
    for s in (-.42, .42):
        for o, d, n, long in (((x-.21, y+s-.14), X, -Y, .42), ((x+.21, y+s+.14), -X, Y, .42), ((x+.21, y+s-.14), Y, X, .28), ((x-.21, y+s+.14), -Y, -X, .28)):
            stone.wall(m, (*o, z-.55), d, n, long, 1.62, rng, **cut)
    stone.coping(m, (x, y-.68, z+1.07), (x, y+.68, z+1.07), .52, .13, rng, SAND, .5)
    for s in (-1., 1.):
        stone.coping(m, (x, y+s*.62, z+1.20), (x, y, z+1.72), .46, .11, rng, SAND, .5)
    kit.turned(m, (x, y, z+.28), [(0., .36), (.10, .34), (.135, .25), (.155, .10), (.21, 0.), (.185, 0.), (.12, .16), (0., .30)], [.24, .155, .06], 'latten', 22, .5)
    kit.rods(m, [[x, y, z+.30]], [[x, y, z+.52]], .012, made.IRON, 'iron', 7, .6)
    kit.beams(m, [[x, y-.34, z+.70]], [[x, y+.34, z+.70]], .11, .11, kit.OAK*.8, rng)
    # the rope comes down inside through a hole in the boards
    kit.rods(m, [[x+.05, y+.04, z+.66], [THICK+.10, y+.04, EAVES+1.1]], [[THICK+.10, y+.04, EAVES+1.1], [THICK+.09, y+.05, 1.25]], .009, church.HEMP, 'cord', 6, .9)


def cell(c, rng, y1):
    """The room of the hermit: low walls, a roof that leans on the chapel."""
    m = c.mesh
    x0, x1, y0, ya = CELL[0], CELL[1], WIDE, WIDE+OUT
    low, high = 1.98, 2.86                    # of the wall heads, under the eaves of the chapel
    lean = lambda s: high-(high-low)*np.clip(np.asarray(s, float), 0., OUT)/OUT
    door = Opening(CELL_DOOR, 0., .40, 1.62, None, .14, .26)
    light = Opening(3.50, 1.02, .14, 1.38, None, .10, .18)
    c.wall((x1, ya), (x0, ya), low, [door, light])
    c.wall((x1, y0), (x1, ya), high, [], top=lean)
    c.wall((x0, ya), (x0, y0), high, [], top=lambda s: lean(OUT-np.asarray(s, float)))
    w = CELL_WALL
    dull = LIME*[.80, .77, .72]
    # to the south it has the bare stones of the chapel
    lined(m, (x1-w, y0), (x1-w, ya-w), high, [], w, rng, lambda s: lean(s)-.05, dull)
    # the inner face of its north wall counts from the east, as the outer one does
    here = [Opening(o.at-w, o.sill, o.half, o.spring, None, o.ring, o.reveal) for o in (door, light)]
    lined(m, (x1-w, ya-w), (x0+w, ya-w), low-.03, here, w, rng, tone=dull, spread=.10, drop=.10)
    lined(m, (x0+w, ya-w), (x0+w, y0), high, [], w, rng, lambda s: lean(OUT-w-np.asarray(s, float))-.05, dull)
    kit.flat(m, [[x0+w, y0, 0.], [x1-w, y0, 0.], [x1-w, ya-w, 0.], [x0+w, ya-w, 0.]], [.150, .122, .092], 'loam', .95, FINER)
    kit.flat(m, [[x1-CELL_DOOR-.42, ya-w, .002], [x1-CELL_DOOR+.42, ya-w, .002], [x1-CELL_DOOR+.42, ya+.05, .002], [x1-CELL_DOOR-.42, ya+.05, .002]],
             SAND*.6, 'flagstone', .85)
    # rafters, and boards laid over them like the planks of a ship
    x = np.linspace(x0+.12, x1-.12, 8)
    k = len(x)
    up = unit(np.array([0., (high-low)/OUT, 1.]))
    kit.beams(m, np.stack([x, np.full(k, y0-.02), np.full(k, high+.02)], 1), np.stack([x, np.full(k, ya+.20), np.full(k, low-.05)], 1), .09, .10,
              kit.paint(kit.OAK*.7, rng, k, .1, .01), rng, up=up, cuts=3, hewn=.004)
    n = 13
    t = np.linspace(0., 1., n)
    y, z = ya+.24-(OUT+.24)*t, low-.005+(high-low+.08)*t
    pale = kit.paint([.215, .195, .165], rng, n, .14, .02)
    for a, b in ((x0-.14, .5*(x0+x1)+.3), (.5*(x0+x1)+.3, x1+.14)):
        kit.beams(m, np.stack([np.full(n, a+.002), y, z+.075], 1), np.stack([np.full(n, b-.002), y, z+.075+rng.normal(0., .004, n)], 1), .29, .026,
                  pale*rng.uniform(.9, 1.1), rng, up=unit(up+[0., .16, 0.]), cuts=4, hewn=.003)
    leaf(m, (x1-CELL_DOOR+.44, ya-w-.03, 0.), (.14, -1.), .80, 1.58, rng, (.19, .155, .115), 0.)


def fitted(h):
    """What stands in both rooms. h is a village_rooms.House with the axes of
    the chapel."""
    r = village_rooms.Room(h, 'chapel', 0., 'Chapel at the bridge')
    rng, m = h.rng, r.mesh
    x1, y0, y1, mid = LONG-THICK, THICK, WIDE-THICK, .5*WIDE
    step = .135
    # the altar, a slab on rough stone, with a cloth, two lights and a cross
    kit.boxes(m, [[x1-.36, mid, step+.44]], [.30, .68, .44], LIME*.92, rng, None, .02, 'render', .9)
    kit.boxes(m, [[x1-.38, mid, step+.93]], [.36, .80, .05], SAND, rng, None, .012, 'limestone', .8)
    top = step+.98
    r.put(parish.altar_cloth(rng, 1.44, .70, (.055, .085, .125), 'stars'), (x1-.38, mid), (-1., 0.), top+.003)
    for s, high in ((-.52, .12), (.50, .07)):
        m.join(parish.taper(rng, high).placed([x1-.26, mid+s, top+.006], (1., 0.)))
    r.put(carve.virgin(rng, .56), (x1-.16, mid), (-1., 0.), top+.004)
    r.put(tackle.cross(rng, .34), (x1-.02, mid), (-1., 0.), 2.75)
    h.shut.append((np.array([x1-.80, mid-.82]), np.array([x1+.02, mid+.82])))
    # the light that does not go out, given by those who crossed safely
    kit.rods(m, [[4.9, mid, 2.12]], [[4.9, mid, EAVES+.20]], .004, [.34, .28, .17], 'cord', 6)
    h.lamps.append((np.array([4.9, mid, 2.10]), (1., 0.)))
    # a bench along the south wall for the old, a form, and a box with a slit
    r.bench('bench', made.form(rng, 1.5, .42, .27), (3.55, y0+.22), (0., 1.), .42, (-.40, .40), half=(.72, .13))
    kit.boxes(m, [[1.10, y1-.17, .86]], [.15, .11, .12], [.13, .09, .06], rng, None, .008, 'timber', .8)
    kit.boxes(m, [[1.10, y1-.17, .981]], [.04, .006, .002], [.01, .01, .01], rng, None, .001, 'iron', .8)
    for s in (-.10, .10):
        kit.boxes(m, [[1.10+s, y1-.283, .86]], [.012, .003, .12], street.IRON, rng, None, .001, 'iron', .6)
    kit.beams(m, [[1.10, y1-.17, 0.]], [[1.10, y1-.17, .74]], .16, .16, made.WOODS['old oak'], rng, up=X, cuts=3, hewn=.005)
    h.shut.append((np.array([.92, y1-.32]), np.array([1.28, y1])))
    # water by the door, in a bowl cut from one stone
    kit.turned(m, [DOOR-.78, y0+.17, .86], [(0., -.12), (.09, -.12), (.15, -.02), (.165, .05), (.135, .05), (.11, .0), (0., -.02)], SAND, 'limestone', 18, .8)
    kit.turned(m, [DOOR-.78, y0+.17, .87], [(.125, .0), (0., .0)], [.02, .025, .025], 'glaze', 18, .06)
    r.small(parish.hassock, (6.05, mid+.35), .4, 0.)
    r.small(parish.hassock, (5.55, mid-.55), 1.9, 0.)
    for at, turn in (((1.02, 3.25), .3), ((1.30, 3.62), 1.2)):
        kit.rods(m, [np.append(at, .01)], [[THICK+.03, at[1]+.06*turn, 1.28]], .013, [.24, .185, .12], 'bark', 8, .7, rng=rng)
    village_rooms.strewn(r, (THICK+.05, y0+.05), (x1-1.7, y1-.05), 520, lambda p: np.full(len(p), .34), .10, 260)
    r.done()
    h.close('Within')

    r = village_rooms.Room(h, 'cell', 0., "The hermit's cell")
    r.mesh = h.mesh
    m = r.mesh
    x0, x1, ya, w = CELL[0]+CELL_WALL, CELL[1]-CELL_WALL, WIDE+OUT-CELL_WALL, CELL_WALL
    # his bed lies along the chapel, under the opening through which he hears mass
    r.bed('bed', (x1-1.05, WIDE+.46), (0., 1.), wide=.76, head=.42, foot=.34, cover=wares.DYES[6], state='made', tone='grey')
    r.put(made.stool(rng, .42, 'round'), (x0+1.02, WIDE+.98), (-1., 0.))
    r.place('stool', (x0+1.02, WIDE+.98), (-1., 0.), .42, edge=.13)
    # a board on two pegs is his table: bread, a cup, beads and a book of prayers
    board(m, [x0+.24, WIDE+.42, .74], [x0+.24, WIDE+1.52, .74], .42, .034, made.wood('grey', rng), rng, worn=.7, soiled=.35)
    for y in (WIDE+.52, WIDE+1.42):
        kit.beams(m, [[x0+.40, y, 0.]], [[x0+.36, y, .73]], .055, .055, made.WOODS['old oak'], rng, up=X, cuts=2)
        kit.beams(m, [[x0+.02, y, .70]], [[x0+.42, y, .70]], .05, .05, made.WOODS['old oak'], rng, cuts=2)
    h.shut.append((np.array([x0, WIDE+.40]), np.array([x0+.46, WIDE+1.54])))
    lift = .758
    market.loaf(m, np.array([x0+.20, WIDE+.66, lift]), rng, .078, np.array([.17, .092, .042]))
    r.small(wares.cup, (x0+.14, WIDE+.92), 0., lift)
    r.small(wares.knife, (x0+.30, WIDE+.78), 1.1, lift)
    kit.boxes(m, [[x0+.28, WIDE+1.22, lift+.022]], [.055, .080, .022], [.085, .045, .025], rng, kit.heading((.95, .3)), .006, 'hide', .7)
    r.put(tackle.cross(rng, .26), (x0, WIDE+.98), (1., 0.), 1.34)
    # the spade and the mattock with which he mends the causeway, and his gown
    m.join(leaning(parish.spade(rng), [x0+.30, ya-.12, 0.], [x0+.05, ya-.06, 1.16]))
    m.join(leaning(parish.mattock(rng), [x0+.62, ya-.10, 0.], [x0+.60, ya-.02, .96]))
    rooms.hang_up(r, made.pegs(rng, .62, 2, 'grey'), (x1, WIDE+1.62), (-1., 0.), 1.52,
                  (wares.cloak(rng, 1.0, .36, (.115, .105, .095), hood=True), None))
    r.small(tackle.pail, (x1-.22, ya-.28), .5)
    h.shut.append((np.array([x1-.38, ya-.44]), np.array([x1-.06, ya-.12])))
    r.small(wares.herbs, (x0+.55, WIDE+1.75), 0., 2.02, long=.24)
    village_rooms.strewn(r, (x0+.05, WIDE+.05), (x1-.05, ya-.05), 420, lambda p: np.full(len(p), .45), .05, 220)
    r.done()
    h.close("The hermit's cell")
    h.done()
