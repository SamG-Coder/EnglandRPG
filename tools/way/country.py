"""The open fields as one sees them from far away, the same for the way and for
York: furlongs of many sizes that lie crosswise to each other, each of them cut
into narrow strips that belong to many people. In September most of them carry
stubble, some lie fallow or are ploughed already, and beasts graze the rest.
Places are those of the way."""
import numpy as np

from weather import noise, smooth
from path import dice

BLOCK = 430.         # metres; what one block is cut into are the furlongs
STRIP = 11.          # metres that neighbours' strips of one kind take together
LEAN = np.radians(24.)
STUBBLE, SPRING, FALLOW, PLOUGHED, GRASS = (np.array(q) for q in (
    (.215, .180, .092), (.182, .150, .076), (.132, .122, .062), (.128, .099, .066), (.108, .117, .044)))
KINDS = np.array([STUBBLE, SPRING, FALLOW, PLOUGHED, GRASS])


def furlongs(x, y):
    """For each point the number of its furlong, metres to the next edge of it,
    and metres across its strips."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    p = np.stack([x, y, 0.*x], 1)
    # Ploughs turn wide, and the land is not flat: no line is straight.
    x = x+46.*(noise(p, 260., 601)-.5)+12.*(noise(p, 75., 602)-.5)
    y = y+46.*(noise(p, 260., 603)-.5)+12.*(noise(p, 75., 604)-.5)
    u, v = (x*np.cos(LEAN)+y*np.sin(LEAN))/BLOCK, (y*np.cos(LEAN)-x*np.sin(LEAN))/BLOCK
    # each row of blocks begins somewhere else
    j = np.floor(v).astype('i8')
    u = u+dice(j, 0*j, 611)
    i = np.floor(u).astype('i8')
    at = [u-i, v-j]
    lo, hi = [np.zeros(len(x)), np.zeros(len(x))], [np.ones(len(x)), np.ones(len(x))]
    node = np.ones(len(x), 'i8')
    first = dice(i, j, 612) < .5
    for step in range(3):
        for axis in (0, 1):
            on = (first == (axis == 0)) == (step % 2 == 0)
            # The third cut leaves some of them whole.
            on &= (step < 2) | (dice(i*64+node, j, 613) < .55)
            cut = lo[axis]+(hi[axis]-lo[axis])*(.36+.28*dice(i*64+node, j, 614+step))
            more = at[axis] > cut
            lo[axis] = np.where(on & more, cut, lo[axis])
            hi[axis] = np.where(on & ~more, cut, hi[axis])
            node = np.where(on, 2*node+more, node)
    size = [(b-a)*BLOCK for a, b in zip(lo, hi)]
    off = [(q-a)*BLOCK for q, a in zip(at, lo)]
    edge = np.min([off[0], size[0]-off[0], off[1], size[1]-off[1]], 0)
    # The strips run along the longer side.
    across = np.where(size[0] > size[1], off[1], off[0])
    wide = np.where(size[0] > size[1], size[1], size[0])
    n = np.maximum(np.rint(wide/STRIP), 2.)
    strip = np.floor(across/wide*n)
    return dict(name=i*4096+j*64+node, edge=edge, strip=strip, across=across/wide*n-strip)


def lies(f):
    """What most of a furlong carries, what the strip itself does, as numbers of
    KINDS, and a number from zero to one that belongs to the furlong."""
    own = dice(f['name'], 0*f['name'], 621)
    # Whole furlongs lie in one crop, and here and there somebody does otherwise.
    main = np.select([own < .40, own < .58, own < .74, own < .84], [0, 1, 2, 3], 4)
    r = dice(f['name'], f['strip'].astype('i8'), 622)
    return main, np.select([r < .66, r < .78, r < .90], [main, (main+1) % 4, 2], 3), own


def tone(x, y, detail=1., cell=0.):
    """The colour of the fields there. detail says how much of the strips can be
    drawn, none of them where one cell of the ground is wider than a strip. cell
    is the length of such a cell: the colour lies on its corners, and an edge
    that runs aslant would look like a saw unless each corner carries the mean
    of what lies round it."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    if cell > 0.:
        off = (np.arange(3)-1.)*.62*cell
        return np.mean([tone(x+a, y+b, detail) for a in off for b in off], 0)
    f = furlongs(x, y)
    p = np.stack([x, y, 0.*x], 1)
    main, other, own = lies(f)
    grazed = main == 4
    detail = np.broadcast_to(np.asarray(detail, float), x.shape)
    one, many = KINDS[main], KINDS[np.where(grazed, 4, other)]
    # From far away one sees only what all of its strips make together.
    mean = np.where(grazed[:, None], one, .72*one+.28*KINDS[:4].mean(0))
    out = mean+(many-mean)*detail[:, None]
    shade = .16*(dice(f['name'], f['strip'].astype('i8'), 623)-.5)*detail+.12*(own*7. % 1.-.5)
    # a furrow between two strips, and grass where the ploughs turn
    line = smooth((.10-np.minimum(f['across'], 1.-f['across']))/.08)*detail*~grazed
    shade = shade-.16*line+.34*(noise(p, 38., 631)-.5)+.20*(noise(p, 9., 632)-.5)
    balk = smooth((3.4+2.*(noise(p, 17., 633)-.5)-f['edge'])/2.6)*(.35+.65*detail)
    out = out+(GRASS*1.05-out)*(.8*balk)[:, None]
    return out*np.exp(shade)[:, None]
