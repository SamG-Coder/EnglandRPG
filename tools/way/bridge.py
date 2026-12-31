"""The bridge over the Derwent as it may have stood in 1368: oak on three piers
of stone. The mesh lies along x, with the top of its boards at nought."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent/'city'))
import kit  # noqa: E402
import stone  # noqa: E402
import weather  # noqa: E402
from kit import UP  # noqa: E402

HALF, WIDE = 14.6, 1.95          # half its length, and half its width between the rails
PIERS = (-7.3, 0., 7.3)
OAK = np.array([.175, .150, .118])
STONE = np.array([.40, .345, .245])


def course(mesh, rng, ring, z, high):
    """One course of squared stones along a closed outline."""
    ring = np.asarray(ring, float)
    for a, b in zip(ring, np.roll(ring, -1, 0)):
        long = np.linalg.norm(b-a)
        d = (b-a)/long
        n = max(1, int(round(long/rng.uniform(.42, .62))))
        cut = np.linspace(0., long, n+1)
        cut[1:-1] += rng.uniform(-.09, .09, n-1)
        mid, half = .5*(cut[1:]+cut[:-1]), .5*np.diff(cut)-.004
        out = np.array([d[1], -d[0]])
        c = np.concatenate([a+d*mid[:, None]-out*.17+out*rng.normal(0., .011, (n, 1)), np.full((n, 1), z+.5*high)], 1)
        # Water and frost have rounded them, more at one corner than at the next.
        stone.worn(mesh, c, np.stack([half, np.full(n, .18), .5*high-rng.uniform(.004, .012, n)], 1), np.stack([np.append(d, 0.), np.append(-out, 0.), UP]),
                   kit.paint(STONE, rng, n, .13, .03), rng, .026, (4, 3, 3))


def pier(mesh, rng, x, foot, top, half=.95):
    """A pier with a sharp end against the stream and one behind."""
    z = foot
    while z < top-.05:
        high = min(float(rng.uniform(.24, .36)), top-z)
        if top-z-high < .12:
            high = top-z
        h = half+.10*max(0., 1.-(z-foot)/1.4)
        ring = [(x-h, -2.5), (x, -3.9), (x+h, -2.5), (x+h, 2.5), (x, 3.7), (x-h, 2.5)]
        course(mesh, rng, ring, z, high)
        z += high
    ring = np.array([(x-half, -2.5), (x, -3.9), (x+half, -2.5), (x+half, 2.5), (x, 3.7), (x-half, 2.5)])
    kit.flat(mesh, np.concatenate([ring, np.full((6, 1), top-.02)], 1), STONE*.7, 'lime_mortar')


def make(rng, water, left, right, HALF=HALF, PIERS=PIERS):
    """water is the level of the river below the boards, left and right how deep
    the ground lies at the two ends. half and piers are for another river."""
    mesh = kit.Mesh()
    oak = lambda n: kit.paint(OAK, rng, n, .13, .03)
    foot = water-2.3
    sill = -.86
    for x in PIERS:
        pier(mesh, rng, x, foot, sill-.16)
    # the walls at the banks, with wings that hold the earth
    for s in (-1., 1.):
        z = foot+.6
        while z < sill-.1:
            high = float(rng.uniform(.24, .34))
            face = [(s*(HALF-.55), -4.6), (s*(HALF-.55), 4.6), (s*(HALF+.2), 4.6), (s*(HALF+.2), -4.6)]
            course(mesh, rng, face if s > 0 else [(-HALF+.55, 4.6), (-HALF+.55, -4.6), (-HALF-.2, -4.6), (-HALF-.2, 4.6)][:4],
                   z, high)
            z += high
    ends = np.array([-HALF, *PIERS, HALF])
    beams = np.linspace(-1.75, 1.75, 5)
    # plates on the piers, and the long timbers on them
    for x in ends:
        at = np.clip(x, -HALF+.35, HALF-.35)
        kit.beams(mesh, [[at, -2.35, sill]], [[at, 2.35, sill]], .36, .30, oak(1), rng, cuts=8, edge=.02, hewn=.008, checks=2.)
        if abs(x) < HALF:
            kit.beams(mesh, np.stack([np.full(5, x-1.55), beams, np.full(5, sill+.28)], 1),
                      np.stack([np.full(5, x+1.55), beams, np.full(5, sill+.28)], 1), .28, .26, oak(5), rng, cuts=6,
                      edge=.02, hewn=.008, checks=2.)
    for a, b in zip(ends[:-1], ends[1:]):
        y = beams+rng.normal(0., .03, 5)
        z = np.full(5, sill+.55)
        kit.beams(mesh, np.stack([np.full(5, a-.05), y, z], 1), np.stack([np.full(5, b+.05), y, z], 1), .30, .32, oak(5), rng,
                  bow=[0., 0., -.03], cuts=16, edge=.022, hewn=.010, checks=3.)
        # struts from the piers
        for end, way in ((a, 1.), (b, -1.)):
            if abs(end) > HALF-.1:
                continue
            for s in (-1.62, 1.62):
                kit.beams(mesh, [[end+way*.75, s, water+.95]], [[end+way*2.6, s, sill+.38]], .20, .22, oak(1), rng, cuts=5,
                          edge=.015, hewn=.008, checks=1.5)
    # boards across, worn in two lines
    x = -HALF-.4
    a, b, wide, tone = [], [], [], []
    while x < HALF+.4:
        w = float(rng.uniform(.19, .34))
        lift = rng.normal(0., .006)
        a.append([x+.5*w, -2.12+rng.normal(0., .05), -.045+lift])
        b.append([x+.5*w, 2.12+rng.normal(0., .05), -.045+lift+rng.normal(0., .006)])
        wide.append(w-.012)
        x += w
    k = len(a)
    kit.beams(mesh, a, b, np.array(wide), .085, kit.paint(OAK*.92, rng, k, .16, .035), rng, cuts=10, edge=.012, wander=.004,
              hewn=.005, checks=1.2)
    # rails: posts through the outer beams, two rails, braces outside
    count = int(round(2.*HALF/2.43))+1
    posts = np.linspace(-HALF+.2, HALF-.2, count)
    for s in (-1., 1.):
        y = s*(WIDE+.10)
        lean = rng.normal(0., .018, len(posts))
        low = np.stack([posts, np.full(count, y), np.full(count, -.55)], 1)
        high = np.stack([posts+rng.normal(0., .02, count), y+lean, 1.08+rng.normal(0., .02, count)], 1)
        kit.beams(mesh, low, high, .13, .13, oak(count), rng, cuts=5, edge=.014, hewn=.005, checks=1.2)
        for z in (1.02, .56):
            p = np.stack([posts, y+lean*(z+.55)/1.6-s*.085*(z < 1.), np.full(count, z)], 1)
            kit.beams(mesh, p[:-1]-[.06, 0., 0.], p[1:]+[.06, 0., 0.], .085 if z < 1. else .15, .12, oak(count-1), rng, cuts=6,
                      edge=.013, hewn=.005, wander=.004, checks=1.)
        for i in range(0, count, 3):
            kit.beams(mesh, [[posts[i], s*2.62, -.42]], [[posts[i], y+s*.05, .60]], .10, .11, oak(1), rng, cuts=3, edge=.012,
                      hewn=.005)
            kit.beams(mesh, [[posts[i], s*1.2, -.46]], [[posts[i], s*2.74, -.46]], .15, .15, oak(1), rng, cuts=3, edge=.012,
                      hewn=.005)
    weather.soil(mesh, rng, water)
    return mesh
