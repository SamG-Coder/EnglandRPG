"""The masons' yard at the east end of the Minster. The new choir had been begun
in 1361, so stone, timber and lime lie ready there, and benches stand under a roof
of boards. What exactly lay there is not known. The pieces are after pictures of
building sites of that time and after how the work is done."""
import numpy as np

import kit
import garden
import ground as land

LIME = np.array([.640, .600, .500])
OAK = np.array([.205, .172, .132])
POLE = np.array([.150, .116, .080])


def stack(rng):
    """Dressed blocks in courses with laths between them, ready to be lifted."""
    mesh = kit.Mesh()
    z = .06
    kit.beams(mesh, [[-1.3, y, .03] for y in (-.38, .38)], [[1.3, y, .03] for y in (-.38, .38)], .12, .08, OAK, rng, cuts=1, edge=.01)
    for course in range(3):
        high, x = rng.uniform(.26, .36), -1.25
        while x < 1.1-.5*course*rng.random():
            wide = rng.uniform(.42, .78)
            for y in (-.34, .34):
                if course < 2 or rng.random() < .75:
                    turn = rng.normal(0., .03)
                    axes = np.array([[np.cos(turn), -np.sin(turn), 0.], [np.sin(turn), np.cos(turn), 0.], [0., 0., 1.]])
                    kit.boxes(mesh, [[x+.5*wide, y+rng.normal(0., .015), z+.5*high]], [.5*wide-.012, .30, .5*high-.006],
                              LIME*np.exp(rng.normal(0., .07))*[1., rng.uniform(.97, 1.01), rng.uniform(.92, 1.)], rng, axes, .012)
            x += wide
        z += high+.02
    return mesh


def rough(rng):
    """Stones as they came from the quarry, and broken bits."""
    mesh = kit.Mesh()
    for _ in range(9):
        half = np.sort(rng.uniform(.20, .52, 3))[::-1]
        a, lean = rng.uniform(0., 6.28), rng.normal(0., .16, 2)
        c, s = np.cos(a), np.sin(a)
        z = kit.unit(np.array([*lean, 1.]))
        x = kit.unit(np.cross([-s, c, 0.], z))
        axes = np.stack([x, np.cross(z, x), z], 1)
        q = rng.normal(0., [1.1, .8])
        kit.boxes(mesh, [[*q, .8*half[2]]], half, LIME*np.exp(rng.normal(-.12, .10)), rng, axes, .055, taper=rng.uniform(0., .2))
    n = 60
    size = rng.uniform(.03, .10, n)
    kit.boxes(mesh, np.column_stack([rng.normal(0., 1.3, (n, 2)), .5*size]), np.column_stack([size, .8*size, .5*size]),
              LIME[None]*np.exp(rng.normal(0., .1, (n, 1))), rng, bevel=.012)
    return mesh


def banker(rng):
    """A block on its bench, half of its face worked, with mallet and chisels."""
    mesh = kit.Mesh()
    kit.beams(mesh, [[-.45, y, .22] for y in (-.22, .22)], [[.45, y, .22] for y in (-.22, .22)], .24, .40, OAK*.9, rng, cuts=1, edge=.02)
    kit.boxes(mesh, [[0., 0., .64]], [.46, .27, .21], LIME*1.08, rng, bevel=.012)
    # the face that is being taken down
    kit.boxes(mesh, [[-.16, 0., .865]], [.28, .262, .018], LIME*1.18, rng, bevel=.010)
    kit.rods(mesh, [[.30, .10, .90]], [[.27, -.16, .89]], .016, OAK*1.3, 'timber', 7, rng=rng)
    kit.rods(mesh, [[.31, .05, .91]], [[.32, .20, .92]], .060, OAK*1.15, 'timber', 9, rng=rng)
    kit.rods(mesh, [[.05, .12, .895], [.02, .02, .895]], [[.22, .16, .895], [.18, -.01, .895]], .010, [.10, .098, .095], 'iron', 6, rng=rng)
    n = 90
    size = rng.uniform(.012, .05, n)
    kit.boxes(mesh, np.column_stack([rng.normal(0., .55, n), rng.normal(0., .50, n), .35*size]), np.column_stack([size, .7*size, .3*size]),
              LIME[None]*1.1*np.exp(rng.normal(0., .08, (n, 1))), rng, bevel=.004)
    return mesh


def baulks(rng):
    """Squared oak for the roof, and alder poles for the next lift of the scaffold."""
    mesh = kit.Mesh()
    for y in (-2.2, 0., 2.2):
        kit.beams(mesh, [[-.9, y, .06]], [[2.1, y, .06]], .12, .12, OAK*.8, rng, cuts=1)
    for i, (x, z) in enumerate([(-.62, .27), (-.28, .27), (.06, .27), (-.45, .58), (-.10, .58)]):
        a, b = rng.normal(0., .25, 2)
        kit.beams(mesh, [[x, -3.4+a, z]], [[x+rng.normal(0., .03), 3.4+b, z]], .29, .29, OAK*np.exp(rng.normal(0., .1)), rng, cuts=3, edge=.012)
    n = 14
    x = .75+.19*(np.arange(n) % 6)+.09*(np.arange(n)//6)
    z = .21+.16*(np.arange(n)//6)
    a, b = rng.uniform(-4.2, -3.2, n), rng.uniform(3., 4.4, n)
    kit.rods(mesh, np.column_stack([x, a, z]), np.column_stack([x+rng.normal(0., .04, n), b, z]), rng.uniform(.055, .085, n),
             kit.paint(POLE, rng, n, .15, .02), 'bark', 7, tip=.7, rng=rng)
    return mesh


def mortar(rng):
    """A heap of sand with slaked lime in its crater, a shovel and a trough."""
    mesh = kit.Mesh()
    n, m = 29, 12
    a, t = np.meshgrid(np.linspace(0., 2.*np.pi, n), np.linspace(0., 1., m), indexing='ij')
    r = 1.45*t*(1.+.10*np.sin(3.*a+1.)+.06*np.sin(7.*a))
    z = .46*np.interp(t, [0., .22, .42, .75, 1.], [.45, .55, 1., .42, -.12])
    q = np.stack([r*np.cos(a), r*np.sin(a), z], -1)
    from weather import noise, smooth
    bump = (noise(q.reshape(-1, 3), .35)-.5).reshape(a.shape)
    bump[-1], bump[:, 0] = bump[0], 0.
    q[..., 2] += .10*bump
    sand, lime = np.array([.37, .295, .185]), np.array([.68, .66, .60])
    much = smooth((.40-t+.12*bump)/.08)[..., None]
    tone = (sand+(lime-sand)*much)*np.exp(.5*bump)[..., None]
    normal = kit.unit(np.cross(np.gradient(q, axis=0), np.gradient(q, axis=1)))
    normal *= np.where(normal[..., 2:] < 0., -1., 1.)
    i, j = (v.ravel() for v in np.meshgrid(np.arange(n-1), np.arange(m-1), indexing='ij'))
    w = i*m+j
    f = np.concatenate([np.stack([w, w+m, w+m+1], 1), np.stack([w, w+m+1, w+1], 1)])
    p = q.reshape(-1, 3)
    up = np.cross(p[f[:, 1]]-p[f[:, 0]], p[f[:, 2]]-p[f[:, 0]])[:, 2]
    f[up < 0.] = f[up < 0.][:, ::-1]
    mesh.add(p, normal.reshape(-1, 3), q[..., :2].reshape(-1, 2), tone.reshape(-1, 3), 'plain', f, .95)
    kit.rods(mesh, [[1.25, .5, .10]], [[.35, .15, 1.15]], .019, OAK*1.3, 'timber', 7, rng=rng)
    kit.boxes(mesh, [[2.0, -.2, .16]], [.48, .24, .025], OAK, rng, bevel=.006, kind='timber')
    for y in (-.44, .04):
        kit.boxes(mesh, [[2.0, y, .26]], [.48, .02, .12], OAK, rng, bevel=.006, kind='timber')
    for x in (1.53, 2.47):
        kit.boxes(mesh, [[x, -.2, .26]], [.02, .24, .12], OAK, rng, bevel=.006, kind='timber')
    kit.boxes(mesh, [[2.0, -.2, .24]], [.45, .22, .05], lime, rng, bevel=.01, kind='plain')
    return mesh


def lodge(rng):
    return garden.lean_to(rng, 4.6, 3.4, False)


# what stands where: kind, place, direction, and half its room
YARD = [('lodge', (-119.5, y), (0., 1.), (2.4, 1.8)) for y in (-61.6, -56.8, -52.)]
YARD += [('banker', q, d, (.55, .4)) for q, d in (((-120., -62.6), (.2, 1.)), ((-120.2, -58.), (0., 1.)), ((-119.8, -53.), (-.1, 1.)),
                                                 ((-124.6, -60.), (.9, .4)), ((-125.2, -53.4), (.5, 1.)))]
YARD += [('stack', q, d, (1.3, .7)) for q, d in (((-143.4, -66.), (.05, 1.)), ((-143.2, -62.4), (0., 1.)), ((-141.3, -64.4), (.1, 1.)),
                                                ((-137.4, -44.6), (1., .12)), ((-133.9, -44.2), (1., .05)), ((-128.4, -67.8), (1., -.2)))]
YARD += [('rough', q, d, (1.6, 1.3)) for q, d in (((-134.6, -70.6), (1., 0.)), ((-131.2, -72.), (.4, 1.)), ((-136.4, -66.8), (-.6, 1.)))]
YARD += [('baulks', (-131.4, -40.2), (.1, 1.), (2.1, 4.4)), ('mortar', (-141.4, -54.4), (0., 1.), (1.4, 1.4)),
         ('mortar', (-139.2, -49.6), (.7, .7), (1.4, 1.4))]
# About 1360 a lobe of the great tower of the castle had cracked and was mended.
# That masons still keep a yard there is made up. Three men of the city work in it.
YARD += [('banker', (x, -844.75), (1., 0.), (.55, .4)) for x in (-38.4, -41.6)]
YARD += [('stack', q, d, (1.3, .7)) for q, d in (((-32.4, -841.), (.04, 1.)), ((-32.1, -844.6), (0., 1.)))]
YARD += [('rough', (-32.4, -850.4), (1., .2), (1.6, 1.3)), ('baulks', (-30.8, -832.6), (1., 0.), (2.1, 4.4)),
         ('mortar', (-37.6, -851.6), (0., 1.), (1.4, 1.4))]
# Hay for the horses of the sheriff, the dung heap by the stable, and the well.
STABLE = [('Stack', (-121.2, -853.6), (.1, 1.), (2.2, 2.2)), ('Stack', (-115.6, -855.2), (1., .3), (2.2, 2.2)),
          ('Midden', (-124.4, -845.4), (0., 1.), (1.4, 1.2)), ('Logs', (-108.4, -852.4), (.95, -.3), (1.2, .7)),
          ('Well', (-66.5, -811.5), (.95, -.3), (1.1, 1.1))]
MAKES = dict(lodge=lodge, banker=banker, stack=stack, rough=rough, baulks=baulks, mortar=mortar)


def build(city):
    kinds = {}
    for kind, at, d, half in YARD:
        d = np.asarray(d, float)/np.hypot(*d)
        k = kinds[kind] = kinds.get(kind, -1)+1
        k %= 1 if kind in ('lodge', 'baulks') else 2 if kind == 'mortar' else 3
        name = f'Masons {kind} {k}'
        city.many(name, lambda: MAKES[kind](city.own(name)), at, d)
        # One can go in under the roof.
        if kind == 'lodge':
            continue
        city.footprints.append((*at, *d, *half))
        if at[1] < -700.:
            # One can walk about in the castle.
            city.taken.append(land.rectangle(at, d, half))
    for i, (kind, at, d, half) in enumerate(STABLE):
        name = kind if kind == 'Well' else f'{kind} {i % 2}'
        city.many(name, lambda: city.makes()[kind](city.own(name)), at, d)
        d = np.array(d)/np.hypot(*d)
        city.footprints.append((*at, *d, *half))
        city.taken.append(land.rectangle(at, d, half))
