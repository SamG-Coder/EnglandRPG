"""Stones rammed into the street. Length, width and height are full measures."""
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree

import kit
from kit import unit
from weather import noise, smooth

sys.path.append(str(Path(__file__).parent.parent/'way'))
import boulders  # noqa: E402

# Pale limestone from the west of the city, broken by hand, with some gritstone
# and a few grey stones out of the clay.
ROCK = np.array([[.215, .154, .097], [.232, .178, .119], [.182, .127, .083],
                 [.258, .214, .151], [.204, .146, .091], [.214, .182, .130],
                 [.286, .236, .172], [.140, .117, .088], [.112, .092, .070]])
CLAY = np.array([.063, .040, .024])
MOSS = np.array([.050, .062, .014])
ball = lru_cache(None)(boulders.ball)


def stone(rng, size, broken=False, courses=2):
    """Round off the cuts where planes meet. On rolled stones only a few
    planes still show, and one end is often much narrower than the other."""
    d, f = ball(courses)
    if courses == 2:
        # Spend most of the cuts above the buried waist.
        d = unit(d+[0., 0., .47])
    half = np.asarray(size)*.5
    slab = courses > 2
    axes = np.vstack([np.eye(3), -np.eye(3)])
    sides = unit(axes+rng.normal(0., .038 if slab else .14, axes.shape))
    cut = unit(rng.normal(size=(8, 3)))
    sharp = rng.uniform(9., 17.) if broken else rng.uniform(4., 8.)
    far = rng.uniform(1.10, 1.48, 8) if slab else rng.uniform(.93, 1.36, 8) if broken else rng.uniform(.77, 1.28, 8)
    r = (np.maximum(0., d@cut.T)/far)**sharp
    roundness = 0. if broken else 1.
    faces = (np.maximum(0., d@sides.T)**sharp).sum(1)
    v = d*(roundness+r.sum(1)+faces*(1. if broken else .32))[:, None]**(-1./sharp)
    if not broken:
        v[:, 1:] *= 1.+rng.uniform(-.24, .24)*v[:, :1]
    # Wear a face on the head without leaving a flat disc.
    wear = rng.uniform(.68, .94) if broken else rng.uniform(.75, 1.02)
    z = v[:, 2]
    z -= np.logaddexp(0., (z-wear)*14.)/16.
    v *= half
    p = v+rng.uniform(0., 20., 3)
    grain = noise(p, .013, 62)
    broad = noise(p, .063, 63)
    scale = min(.009, .063*min(size))
    shoulder = smooth((.9-d[:, 2])/.62)
    pits = smooth((.18-grain)/.15)
    rough = (broad-.5)+(.35+.51*shoulder)*(grain-.5)-pits*(.32+shoulder)
    v += unit(d/half)*(scale*rough)[:, None]
    v = ((v-v.min(0))/np.ptp(v, axis=0)-.5)*size
    v, n, uv, f = boulders.skin(v, f, rng, 1.15)
    p = v+rng.uniform(0., 7., 3)
    vein, grit = noise(p, .043, 70), noise(p, .010, 71)
    k = rng.choice([3, 4, 7, 8]) if slab else rng.integers(len(ROCK))
    tone = ROCK[k]*np.exp(rng.normal(0., .16)+.84*(vein-.5)+.94*(grit-.5))[:, None]
    # Wet clay and moss cling to the flanks. Feet polish the high spots.
    h = v[:, 2]/half[2]
    dirt = smooth((.79-h+.58*(grit-.5)+.46*(vein-.5))/.62)
    green = smooth((vein+.44*grit-.59)/.27)*(rng.random() < .32)
    soil = CLAY+green[:, None]*(MOSS-CLAY)
    tone += (soil-tone)*(.88*dirt[:, None])
    kind = 'lime_mortar'
    mesh = kit.Mesh()
    # They are worn, but never so smooth that the sky shows in them.
    mesh.add(v, n, uv, np.minimum(tone, .85), kind, f, .94-.13*smooth(h)*np.maximum(0., n[:, 2]))
    return mesh


def kerb(rng, long, wide, high):
    return stone(rng, (long, wide, high), True, 3)


def slab(rng, long=.92, wide=.468, high=.14):
    return stone(rng, (long, wide, high), True, 4)


def bed(period, rng):
    """Pack ellipses on a torus. Allow a little overlap below the shoulders
    where the stones are broadest. A long stone needs room at both ends."""
    k = round(118*period**2)
    p = rng.uniform(0., period, (k, 2))
    r = np.clip(rng.lognormal(-3.08, .27, k), .026, .080)
    r *= np.sqrt(.95*period**2/(np.pi*(r@r)))
    ratio = rng.uniform(.50, .90, k)
    long, wide = r/np.sqrt(ratio), r*np.sqrt(ratio)
    yaw = rng.normal(.5, .94, k)
    axis = np.stack([np.cos(yaw), np.sin(yaw)], 1)
    for _ in range(64):
        dist, other = cKDTree(p, boxsize=period).query(p, 12)
        dist, other = dist[:, 1:], other[:, 1:]
        delta = p[:, None]-p[other]
        delta -= period*np.round(delta/period)
        way = delta/np.maximum(dist[..., None], 1e-8)
        a = (way*axis[:, None]).sum(2)
        b = (way*axis[other]).sum(2)
        reach = np.hypot(long[:, None]*a, wide[:, None]*np.sqrt(np.maximum(0., 1.-a*a)))
        reach += np.hypot(long[other]*b, wide[other]*np.sqrt(np.maximum(0., 1.-b*b)))
        push = np.maximum(reach-dist, 0.)*r[other]/(r[:, None]+r[other])
        p = (p+.54*(way*push[..., None]).sum(1)) % period
    return p, long, wide, yaw


def grit(p, period, rng):
    """Small chips and pockets of moss in the spaces left by the rammer."""
    d, f = ball(1)
    # Half of each lies in the earth.
    f = f[d[f, 2].max(1) > .1]
    ids, f = np.unique(f, return_inverse=True)
    d, f = d[ids], f.reshape(-1, 3)
    near = cKDTree(p, boxsize=period).query(p, 4)[1]
    out = []
    for i, centre in enumerate(p):
        delta = p[near[i, 1:]]-centre
        delta -= period*np.round(delta/period)
        k = int(rng.integers(3))
        if not k:
            out.append(kit.Mesh())
            continue
        xy = .54*delta[rng.integers(3, size=k)]+rng.normal(0., .028, (k, 2))
        r = rng.uniform(.004, .015, (k, 1, 1))
        v = d*r*rng.uniform(.73, 1.22, (k, len(d), 1))*[1., .81, .78]
        v[:, :, :2] += xy[:, None]
        v[:, :, 2] += rng.uniform(-.002, .003, (k, 1))
        moss = rng.random() < .17
        tone = (MOSS if moss else ROCK[rng.integers(9, size=k)][:, None]*.62)
        colour = tone*rng.uniform(.65, 1.36, (k, len(d), 1))
        m = kit.Mesh()
        m.add(v, np.broadcast_to(d, v.shape), v[..., :2], colour, 'earth' if moss else 'limestone',
              f+np.arange(k)[:, None, None]*len(d), .91)
        out.append(m)
    return out


def shown(mesh, deep=-.016):
    """Without what is rammed so far into the earth that nobody ever sees it."""
    v, f = mesh.arrays()
    f = f[v[f, 2].max(1) > deep]
    ids, f = np.unique(f, return_inverse=True)
    out = kit.Mesh()
    out.parts, out.faces, out.count = [v[ids]], [f.reshape(-1, 3).astype('u4')], len(ids)
    return out


class Pitch:
    def __init__(self, period, rng):
        self.period = period
        p, a, b, yaw = bed(period, rng)
        self.at, self.stones = p, []
        # Pieces interlock even before an occasional stone is lost.
        wave = p*2.*np.pi/period
        self.group = (p+.084*np.sin(5.*wave[:, ::-1]+wave)+.053*np.cos(9.*wave)+
                      rng.uniform(-.045, .045, p.shape)) % period
        for long, wide, angle in zip(a, b, yaw):
            broken = rng.random() < .82
            height = np.clip(wide*2., .072, .110)
            size = (long*2.42, wide*2.44, height)
            # Feet and wheels have worn them down to nearly one level.
            top = np.clip(rng.normal(.023+.10*(wide-.042), .0040), .014, .034)
            mesh = stone(rng, size, broken)
            v, _ = mesh.arrays()
            # A slight lean where a neighbour has settled.
            lean = rng.normal(0., .055, 2)
            v[:, 2] += v[:, :2]@lean
            v[:, 2] += top-v[:, 2].max()
            v[:, 3:6] = unit(v[:, 3:6]-v[:, 5:6]*np.r_[lean, 0.])
            self.stones.append(shown(mesh.placed([0., 0., 0.], [np.cos(angle), np.sin(angle)])))

        self.peak = np.array([v[v[:, 2].argmax(), :3] for v, _ in (m.arrays() for m in self.stones)])
        # A stone that lies by itself is turned and scaled, so that a hundred
        # and twenty of all sizes stand in for the rest of them.
        order = np.argsort(np.asarray(a)*np.asarray(b))
        some = order[np.linspace(0, len(order)-1, min(120, len(order))).round().astype(int)]
        self.alone = np.empty(len(order), int)
        self.alone[order] = some[np.arange(len(order))*len(some)//len(order)]
        self.joints = grit(p, period, rng)
        self.loads = ROCK[rng.integers(len(ROCK), size=(3, len(p)))]

    def pieces(self, key, cell):
        ids = np.flatnonzero((np.floor(self.group/cell) == key).all(1))
        delta = self.at[ids]-(np.array(key)+.5)*cell
        delta -= self.period*np.round(delta/self.period)
        # Leave a few places open along the ragged fringe of a repair.
        order = np.argsort(np.linalg.norm(delta, axis=1))
        return ids[order], delta[order]

    def soils(self, v, origin, dirt):
        """What feet and wheels leave on the stones: earth up their sides, dried
        smears over their tops and darker patches where slops were thrown out.
        The patches go round the square like the stones do."""
        p = (v[:, :2]+origin)*2.*np.pi/self.period
        x, y = p.T
        way = .5+.21*np.sin(2.*x+1.3*np.sin(3.*y))+.17*np.sin(5.*y+1.1*np.sin(4.*x+.7))+.12*np.sin(9.*x-7.*y)
        fine = noise(np.column_stack([v[:, :2]+origin, v[:, 2]]), .021, 72)
        high = smooth(v[:, 2]/.022)
        smear = smooth((.34+.50*dirt+.55*(way-.5)+.50*(fine-.5)-.36*high)/.42)
        dust = np.array([.128, .092, .060])*(1.+.5*(fine-.5))[:, None]
        v[:, 6:9] += (.30+.48*dirt)*smear[:, None]*(dust-v[:, 6:9])
        foul = smooth((way-.72+.16*dirt)/.16)*(.38+.3*dirt)
        v[:, 6:9] += foul[:, None]*(CLAY-v[:, 6:9])
        # Earth between them, whatever the street is like.
        v[:, 6:9] += (.80*(1.-smooth((v[:, 2]+.006)/.016)))[:, None]*(CLAY*1.25-v[:, 6:9])
        v[:, 9] = np.minimum(.95, v[:, 9]+.10*smear)

    def piece(self, key, cell, dirt, loose=0):
        mesh = kit.Mesh()
        ids, delta = self.pieces(key, cell)
        for i, xy in zip(ids[:len(ids)-loose], delta):
            m = self.stones[i].placed([*xy, 0.], [1., 0.])
            v, _ = m.arrays()
            self.soils(v, self.at[i]-xy, dirt)
            # Two loads of gravel can share a bed without the same pattern
            # of light and dark stones coming round again.
            tone = self.loads[min(2, int(3*dirt)), i]
            v[:, 6:9] += .37*smooth(v[:, 2:3]/.02)*(tone-v[:, 6:9])
            mesh.join(m)
            mesh.join(self.joints[i].placed([*xy, 0.], [1., 0.]))
        return mesh


def cobbles(period, rng, cell=.5, dirt=0.):
    """The causeway on the way to York still uses six metres of stones."""
    pitch = Pitch(period, rng)
    return {key: pitch.piece(key, cell, dirt) for key in np.ndindex((round(period/cell),)*2)}


def lay(city, x, y, cell, frontage, inside, kinds):
    """Whole stretches share a bed. At the lip of a hole judge the stones
    separately. No changes to the earth or the heights used for walking."""
    g = city.ground
    # The whole city shares one set of pieces, so that every stone is paid for once.
    pitch = Pitch(3.5, city.own('pitching'))
    rng = city.lone('wear', cell, x[0], y[0])
    p = np.column_stack([x, y])
    owner, rich = frontage(p)
    # Read wear at the sides too. A wheel track can be narrower than a piece.
    e = .36*cell
    sample = np.array([[0., 0.], [-e, 0.], [e, 0.], [0., -e], [0., e]])
    u, v = (p+sample[:, None]).transpose(2, 0, 1)
    mud = g.look('mud', u, v)
    gap = g.look('gap', x, y)*.01
    dirt = .48*mud[0]+.13*mud[1:].sum(0)+.19*(owner-.5)-.06*rich
    dirt += .27*(noise(np.column_stack([p, x*0.]), .82, 93)-.5)
    # Keep the bed down in ruts. Too great a fall leaves a stone hanging.
    heights = g.height(u, v)
    slope = np.clip((heights[2::2]-heights[1::2])/(2*e), -.18, .18).T
    floor = heights.mean(0)
    fall = floor-heights[0]
    for a, b in ((-.47, -.47), (-.47, .47), (.47, -.47), (.47, .47)):
        xx, yy = x+a*cell, y+b*cell
        below = floor+slope@np.array([a, b])*cell-g.height(xx, yy)
        fall = np.maximum(fall, np.where(g.walled(xx, yy), 0., below))
    depth = .020*smooth((mud-.17)/.55)
    slope -= ((depth[2::2]-depth[1::2])/(2*e)).T
    z = floor-.020*smooth((dirt-.17)/.55)-np.maximum(0., fall-.031)
    full = (gap > .20+.55*cell) & (dirt < .60) & (fall < .078)
    # Use the same turn along a run. The pieces fit right through a change
    # of load. A gap gives the next stretch leave to turn a quarter round.
    grid = np.rint((p-p.min(0))/cell).astype(int)
    mask = np.zeros(grid.max(0)+2, bool)
    mask[tuple(grid[full].T)] = True
    groups, n = ndimage.label(mask, np.ones((3, 3)))
    across = np.zeros_like(groups, float)
    across[tuple(grid.T)] = owner
    join = np.zeros(len(p), bool)
    for axis in (0, 1):
        other = np.roll(across, -1, axis)
        join |= (across != other)[tuple(grid.T)] & np.roll(mask, -1, axis)[tuple(grid.T)]
    join &= full
    # Sink the outer row towards the hole and break up the last shoulder.
    rim = full & ~ndimage.binary_erosion(mask)[tuple(grid.T)]
    for axis in (0, 1):
        lower = np.roll(mask, 1, axis)[tuple(grid.T)]
        upper = np.roll(mask, -1, axis)[tuple(grid.T)]
        slope[rim, axis] += .022/cell*(upper.astype(float)-lower)[rim]
    z[rim] -= .007
    broken = join | rim
    # Let the last stones turn with the bed beside them.
    turn = rng.integers(4, size=n+1)[ndimage.maximum_filter(groups, 3)[tuple(grid.T)]]
    keys = np.floor(p/cell).astype(int)
    for k in range(1, 4):
        q = turn == k
        for _ in range(k):
            keys[q] = np.column_stack([keys[q, 1], -1-keys[q, 0]])
    keys %= round(pitch.period/cell)
    loads = np.minimum(2, np.maximum(0, (2.4*dirt+.88*owner).astype(int)))
    if not kinds[1]:
        loads = 2*(loads > 0).astype(int)
    # At a change of owner a few stones are pitched separately, just as
    # at a hole in the road. Leave only scattered stones in deep mud.
    edge = ~full & (gap > .27-.53*cell) & (dirt < .94) & (fall < .16)
    # Beside a runnel they are pitched one by one as far as its bank, or the
    # squares of the bed would show there as teeth.
    along = edge & (dirt < .60) & (gap < .20+.55*cell)
    surface = Tops()
    centres, pieces, repairs = [], [], []
    for key in np.ndindex((round(pitch.period/cell),)*2):
        here = (keys == key).all(1)
        ids, delta = pitch.pieces(key, cell)
        if not len(ids):
            continue
        for place, loose in ((full & ~broken, 0), (broken, min(3, len(ids))), (edge, len(ids))):
            rows = np.flatnonzero(here & place)
            if not len(rows):
                continue
            angle = turn[rows]*np.pi/2.
            c, s = np.cos(angle)[:, None], np.sin(angle)[:, None]
            if loose:
                x, y = delta[-loose:].T
                offset = np.stack([c*x-s*y, s*x+c*y], 2)
                centres.append((p[rows, None]+offset).reshape(-1, 2))
                pieces.append(np.tile(ids[-loose:], len(rows)))
                repairs.append(np.repeat((join | along)[rows], loose))
            if loose == len(ids):
                continue
            # Carry only the heads forward to seat the litter.
            take = len(ids)-loose
            x, y = (delta[:take]+pitch.peak[ids[:take], :2]).T
            dx, dy = c*x-s*y, s*x+c*y
            high = z[rows, None]+pitch.peak[ids[:take], 2]+dx*slope[rows, :1]+dy*slope[rows, 1:]
            surface.points.append(np.stack([p[rows, :1]+dx, p[rows, 1:]+dy, high], 2).reshape(-1, 3))
            for i, yaw in zip(rows, angle):
                load = loads[i]
                name = f"Cobbles {cell:g} {'join' if loose else load} {key[0]} {key[1]}"
                city.prototype(name, lambda: pitch.piece(key, cell, .46 if loose else kinds[load], loose)).append(
                    [*p[i], z[i], yaw, 1., *slope[i]])
                city.looks.setdefault(name, []).append(0)

    if not centres:
        return surface
    at, ids, mend = np.vstack(centres), np.concatenate(pieces), np.concatenate(repairs)
    xx, yy = at.T
    wear = g.look('mud', xx, yy)+.38*(noise(np.column_stack([at, xx*0.]), .32, 94)-.5)
    chance = np.where(mend, .87, .24 if cell == .5 else .084)
    keep = rng.random(len(at)) < .012+chance*smooth((.85-wear)/.52)
    keep &= inside(at) & (g.look('gap', xx, yy) > 34)
    at, ids, wear = at[keep], pitch.alone[ids[keep]], wear[keep]
    scale = rng.uniform(.61, 1.06, len(at))
    # So near the level of the earth that it cut through one, only shreds of it would show.
    z = g.height(*at.T)-scale*(rng.uniform(-.004, .008, len(at))+.004*smooth((wear-.4)/.4))
    lean = np.clip(rng.normal(0., .17, at.shape), -.40, .40)
    yaw = rng.uniform(0., 2.*np.pi, len(at))
    surface.points.append(np.column_stack([at, z+scale*pitch.peak[ids, 2]]))
    for i, j in enumerate(ids):
        name = f'Loose cobbles {j}'
        city.prototype(name, lambda: pitch.stones[j]).append([*at[i], z[i], yaw[i], scale[i], *lean[i]])
        city.looks.setdefault(name, []).append(0)
    return surface


class Tops:
    """Only needed while strewing this part of town. Find the actual crowns
    within reach, even if the soil has covered most of the stones there."""

    def __init__(self):
        self.points = []
        self.tree = None

    def rest(self, x, y, ground, crown, reach):
        if self.tree is None and not self.points:
            return ground
        if self.tree is None:
            v = np.vstack(self.points)
            self.points.clear()
            self.tree = cKDTree(v[:, :2])
            self.z = v[:, 2].copy()
        if not self.tree.n:
            return ground
        distance, ids = self.tree.query(np.column_stack([x, y]), np.arange(1, min(6, self.tree.n)+1))
        # Between two heads the short scraps can slip a little way down.
        top = self.z[ids]-7.*np.maximum(0., distance-reach)**2
        bed = ground+np.maximum(0., crown)
        return np.maximum(ground, np.minimum(bed+.045, top.max(1)-.004))
