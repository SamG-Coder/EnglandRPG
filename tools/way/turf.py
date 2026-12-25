"""Short turf as sheep leave it: a dense mat of fine blades near the road, and
the tufts at its ragged edge, some of which hang over the bare earth."""

import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent/'city')]
import kit  # noqa: E402
import wood  # noqa: E402
from path import BRIDGE  # noqa: E402
from weather import noise, smooth  # noqa: E402

GREEN = np.array([[.105, .138, .040], [.088, .116, .036], [.125, .146, .052], [.140, .142, .056]])
DRY = np.array([[.265, .215, .112], [.215, .165, .085], [.170, .118, .062], [.300, .255, .150]])

# Leaves that let light through, without a map: cover holds how much.
if 'blades' not in kit.KIND:
    kit.KIND['blades'] = len(kit.KINDS)
    kit.KINDS.append('blades')


def blades(mesh, rng, foot, turn, long, lean, wide, tone, through=.34):
    """Leaves of grass, each with a bend, bent towards turn by lean."""
    n = len(foot)
    out = np.stack([np.cos(turn), np.sin(turn), 0.*turn], 1)
    twist = turn+rng.normal(0., .7, n)
    side = np.stack([-np.sin(twist), np.cos(twist), 0.*turn], 1)*wide[:, None]
    up = np.array([0., 0., 1.])
    way_ = lambda a: out*np.sin(a)[:, None]+up*np.cos(a)[:, None]
    first, then = way_(.55*lean), way_(np.minimum(1.5*lean, 2.2))
    knee = foot+first*(.52*long)[:, None]
    tip = knee+then*(.48*long)[:, None]
    p = np.stack([foot-.35*side, foot+.35*side, knee-.5*side, knee+.5*side, tip], 1)
    flat = kit.unit(np.cross(side, tip-foot))
    flat *= np.where(flat[:, 2:] < 0., -1., 1.)
    normal = kit.unit(flat+[0., 0., .6])
    shade = np.array([.80, .80, 1., 1., 1.12])[None, :, None]
    f = np.array([[0, 1, 3], [0, 3, 2], [2, 3, 4]])[None]+5*np.arange(n)[:, None, None]
    mesh.add(p, np.repeat(normal, 5, 0), np.zeros((5*n, 2)), tone[:, None]*shade, 'blades', f, .88, through)


def tones(rng, n, dry):
    pick = rng.random(n) < dry
    own = np.where(pick[:, None], DRY[rng.integers(4, size=n)], GREEN[rng.integers(4, size=n)])
    return own*np.exp(rng.normal(0., .20, (n, 1)))


def mat(rng, reach, clumps, each, long, dry, tall=.02):
    """Many small tufts side by side."""
    mesh = kit.Mesh()
    r, a = reach*np.sqrt(rng.random(clumps)), rng.uniform(0., 2.*np.pi, clumps)
    middle = np.stack([r*np.cos(a), r*np.sin(a)], 1)
    n = clumps*each
    own = np.repeat(np.arange(clumps), each)
    away = rng.normal(0., 1., (n, 2))*rng.uniform(.012, .026, clumps)[own, None]
    foot = np.concatenate([middle[own]+away, np.full((n, 1), -.006)], 1)
    size = rng.uniform(.75, 1.25, clumps)[own]
    height = long[0]*(long[1]/long[0])**rng.random(n)*size
    high = rng.random(n) < tall
    height = np.where(high, height*rng.uniform(1.6, 2.4, n), height)
    turn = np.arctan2(away[:, 1], away[:, 0])+rng.normal(0., .9, n)
    lean = np.clip(np.linalg.norm(away, axis=1)/.030*.55+rng.normal(.30, .28, n), 0., 1.35)*np.where(high, .5, 1.)
    dead = np.clip(dry+rng.normal(0., .18, clumps), .02, .95)[own]
    blades(mesh, rng, foot, turn, height, lean, rng.uniform(.0011, .0021, n)*(1.+6.*height), tones(rng, n, dead))
    return mesh


def tuft(rng):
    """The edge of the turf from above: thick in the middle, and what stands at
    its side hangs down."""
    mesh = kit.Mesh()
    n = int(rng.integers(150, 200))
    r, a = .105*np.sqrt(rng.random(n)), rng.uniform(0., 2.*np.pi, n)
    foot = np.stack([1.25*r*np.cos(a), .8*r*np.sin(a), -.010-.12*r], 1)
    height = .018*(3.1**rng.random(n))*rng.uniform(.85, 1.2)
    lean = np.clip(r/.105*.95+rng.normal(.1, .28, n), 0., 2.0)
    blades(mesh, rng, foot, a+rng.normal(0., .6, n), height, lean, rng.uniform(.0011, .0021, n)*(1.+6.*height),
           tones(rng, n, rng.uniform(.18, .62)))
    return mesh


def cress(rng):
    """Water cress at the still edge of the stream: round leaves in a cushion."""
    mesh = kit.Mesh()
    n = 260
    r, a = .20*np.sqrt(rng.random(n)), rng.uniform(0., 2.*np.pi, n)
    middle = np.stack([r*np.cos(a), .7*r*np.sin(a), .010+.050*(1.-(r/.2)**2)*rng.uniform(.4, 1.2, n)], 1)
    b = np.linspace(0., 2.*np.pi, 6, endpoint=False)
    up = kit.unit(np.concatenate([rng.normal(0., .30, (n, 2)), np.ones((n, 1))], 1))
    u = kit.unit(np.cross(up, [0., 1., .1]))
    v = np.cross(up, u)
    size = rng.uniform(.0055, .013, n)[:, None, None]
    p = middle[:, None]+size*(np.cos(b)[None, :, None]*u[:, None]+.85*np.sin(b)[None, :, None]*v[:, None])
    tone = np.array([.070, .135, .034])*np.exp(rng.normal(0., .22, (n, 1)))
    f = np.array([[0, 1, 2], [0, 2, 3], [0, 3, 4], [0, 4, 5]])[None]+6*np.arange(n)[:, None, None]
    mesh.add(p, np.repeat(up, 6, 0), np.zeros((6*n, 2)), np.repeat(tone, 6, 0), 'blades', f, .55, .30)
    return mesh


KINDS = {'Turf': (8, lambda rng: mat(rng, .345, 52, 16, (.014, .036), rng.uniform(.14, .30))),
         'Dry turf': (6, lambda rng: mat(rng, .345, 44, 17, (.022, .062), rng.uniform(.45, .68), .035)),
         'Turf edge': (10, tuft), 'Water cress': (5, cress)}


def make(name):
    """The piece of that name, the same in every scene."""
    kind, k = name[:-3], int(name[-2:])
    return KINDS[kind][1](np.random.default_rng([1368, 79, sum(map(ord, kind)), k]))


def lie(land, stretch=(0., 1e9)):
    """Where they lie: name, place, turn, scale and slope of each."""
    found = {}

    def lay(kind, on, x, y, z, i, j, salt, low, high):
        count = KINDS[kind][0]
        ids = np.where(on)[0]
        if not len(ids):
            return
        x, y, z, i, j = x[ids], y[ids], z[ids], i[ids], j[ids]
        which = (wood.dice(i, j, salt)*count).astype(int)
        dx, dy = land.slope(x, y, .16)
        rows = np.stack([x, y, z, 2.*np.pi*wood.dice(i, j, salt+2), low+(high-low)*wood.dice(i, j, salt+1), dx, dy], 1)
        flat = np.hypot(dx, dy) < 1.25
        for k in range(count):
            if (q := flat & (which == k)).any():
                found.setdefault(f'{kind} {k+1:02}', []).append(rows[q])

    def grown(x, y, look):
        """Where turf grows at all, and how much of it has dried."""
        tone, share, _, kind = land.cover(x, y, None, look)
        p = np.stack([x, y, 0.*x], 1)
        s, a = look['s'], abs(look['far'])
        spent = .36+.9*(noise(p, 5.6, 83)-.5)+.7*(noise(p, .9, 84)-.5)+.8*(noise(p, 60., 86)-.5)
        # Sheep bite it short as far down as the spring.
        spent -= .30*wood.window(s, wood.way.A[3]+4., wood.SPLASH-20., 14.)
        on = (kind == 0) & (look['pond'] > 1.08) & (look['wet'] < .75) & (look['stone'] < .3) & (abs(s-BRIDGE) > 13.5)
        on &= (land.heath(x, y, s, a, p) < .45)
        return on, share, spent, look['plough']

    x, y, d, s, i, j = wood.squares(.50, 0., wood.SHORT, 601, stretch, .5, land)
    look = land.form(x, y)
    on, share, spent, plough = grown(x, y, look)
    on &= (look['turf'] > .72) & (share > .50) & (plough < .4)
    dry = wood.dice(i, j, 603) < 1.15*spent
    for kind, own, salt in (('Turf', ~dry, 605), ('Dry turf', dry, 609)):
        lay(kind, on & own, x, y, look['z'], i, j, salt, .88, 1.18)

    x, y, d, s, i, j = wood.squares(.165, 0., 4.8, 621, stretch, .5, land)
    look = land.form(x, y)
    some = np.where((look['turf'] > .10) & (look['turf'] < .93))[0]
    x, y, s, i, j = (v[some] for v in (x, y, s, i, j))
    look = {k: v[some] if isinstance(v, np.ndarray) and len(v) == len(d) else v for k, v in look.items()}
    on, share, spent, plough = grown(x, y, look)
    ragged = smooth((noise(np.stack([x, y, 0.*x], 1), .42, 626)-.26)/.2)
    on &= wood.dice(i, j, 625) < ragged*(1.-.6*(plough > .4))
    lay('Turf edge', on, x, y, look['z'], i, j, 627, .75, 1.35)

    # On the steep sides of the cutting sheep leave it long, in tussocks.
    x, y, d, s, i, j = wood.squares(.21, .8, 8., 651, stretch, .5, land)
    some = np.where(s < wood.SPLASH-40.)[0]
    x, y, i, j = (v[some] for v in (x, y, i, j))
    fall = np.hypot(*land.slope(x, y, .3))
    some = np.where(fall > .5)[0]
    x, y, i, j, fall = (v[some] for v in (x, y, i, j, fall))
    look = land.form(x, y)
    on, share, *_ = grown(x, y, look)
    clump = smooth((noise(np.stack([x, y, 0.*x], 1), .62, 653)-.42)/.16)
    lay('Turf edge', on & (share > .5) & (look['turf'] > .8) & (wood.dice(i, j, 654) < .75*clump*smooth((fall-.5)/.4)), x, y,
        look['z'], i, j, 655, 1.5, 2.6)

    # Cress stands where the stream is slow, at the side where it leaves gravel.
    s = np.arange(land.cross-34., land.cross+40., .31)
    if stretch[0] < wood.SPLASH < stretch[1]:
        p, d = land.stream.at(s)
        level, speed, half, bend = land.running(s, 'level', 'speed', 'half', 'bend')
        for side in (-1., 1.):
            i, j = np.arange(len(s)), 0*s.astype(int)+int(side)
            off = bend+side*(half+.02+.10*(wood.dice(i, j, 641)-.5))
            x, y = p[:, 0]-off*d[:, 1], p[:, 1]+off*d[:, 0]
            on = (noise(np.stack([x, y, 0.*x], 1), 2.2, 642) > .50+.10*side*np.sign(bend)) & (speed < .62)
            on &= abs(wood.way.ROAD.near(x, y)[0]) > 3.4
            ids = np.where(on)[0]
            which = (wood.dice(i, j, 643)*KINDS['Water cress'][0]).astype(int)
            rows = np.stack([x, y, level-.004, np.arctan2(d[:, 1], d[:, 0]), .7+.6*wood.dice(i, j, 644), 0.*x, 0.*x], 1)
            for k in range(KINDS['Water cress'][0]):
                if len(q := ids[which[ids] == k]):
                    found.setdefault(f'Water cress {k+1:02}', []).append(rows[q])
    return {name: np.concatenate(rows) for name, rows in found.items()}
