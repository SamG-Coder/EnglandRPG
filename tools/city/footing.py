"""What stands on a slope reaches the ground everywhere.

A copy of a church or of a piece of wall has a level foot, and where the ground falls away
its lower side would hang in the air. There masons build the wall on down. A hurdle or
a midden that hangs over a bank is taken away instead."""
import numpy as np

import stone

# Of these the walls go on down to the ground.
STONE = ('Friars', 'Church ', 'Infirmary', 'Lodging', 'Parish', 'Abbey', 'Precinct wall', 'Close wall', 'Castle wall', 'Deep curtain',
         'Curtain ', 'Low bar', 'Low curtain', 'Postern', 'Shed ', 'House ')
# These are left out, if more than so much air is below them.
LIGHT, AIR = ('Hurdle', 'Lean-to', 'Midden', 'Tenter', 'Stack', 'Well', 'Paling'), .15
FOOT = .12                       # the lowest edge of a piece, from its lowest corner
HANGS = .03                      # so much air is seen
INTO = .30                       # so far a footing goes into the ground
DEEP = 7.                        # nothing is built farther down


def lowest(mesh):
    """The corners along the foot of a mesh, and the ways they look."""
    v = np.asarray(mesh.arrays()[0])
    if not len(v):
        return np.empty((0, 3)), np.empty((0, 3))
    v = v[v[:, 2] < v[:, 2].min()+FOOT].astype(float)
    _, one = np.unique(np.round(np.c_[v[:, :3]/.04, v[:, 3:6]*4.]).astype(int), axis=0, return_index=True)
    return v[one, :3], v[one, 3:6]


def set_up(p, row):
    """Points of a piece where this copy of it stands."""
    x, y, z, yaw, size, dx, dy = row
    c, s = np.cos(yaw)*size, np.sin(yaw)*size
    a, b = c*p[:, 0]-s*p[:, 1], s*p[:, 0]+c*p[:, 1]
    return np.stack([x+a, y+b, z+p[:, 2]*size+dx*a+dy*b], 1)


def air(p, ground):
    """How high the highest of some points is above the ground."""
    return p[:, 2]-ground.height(p[:, 0], p[:, 1])


def faces(p, n):
    """The upright faces along a foot: where each begins, the way along it, the way out and
    its length. They go on over a doorway."""
    flat = abs(n[:, 2]) < .02
    n = np.where(abs(n[:, 2:]) < .35, n, 0.)[:, :2]
    long = np.hypot(*n.T)
    p, n, flat = p[long > .5], n[long > .5]/long[long > .5][:, None], flat[long > .5]
    out = []
    angle = np.degrees(np.arctan2(n[:, 1], n[:, 0]))
    turn = np.round(angle/5.).astype(int) % 72
    if flat.any():
        # The rounded edge of a stone looks a little aside. It belongs to the wall that it is in.
        main = np.unique(turn[flat])
        gap = (angle[:, None]-5.*main+180.) % 360.-180.
        near = abs(gap).argmin(1)
        turn = np.where(abs(gap[np.arange(len(p)), near]) < 14., main[near], turn)
    for k in np.unique(turn):
        q, look = p[turn == k], n[(turn == k) & flat] if (flat & (turn == k)).any() else n[turn == k]
        o = look.mean(0)
        o /= np.hypot(*o)
        d = np.array([-o[1], o[0]])
        # Its stones stand out more or less. A buttress is another face.
        q = q[np.argsort(q[:, :2]@o, kind='stable')]
        for r in np.split(q, np.flatnonzero(np.diff(q[:, :2]@o) > .05)+1):
            s = np.sort(r[:, :2]@d)
            for part in np.split(s, np.flatnonzero(np.diff(s) > 2.4)+1):
                if len(part) > 1 and part[-1]-part[0] > .12:
                    out.append((d*part[0]+o*(r[:, :2]@o).mean(), d, o, part[-1]-part[0], r))
    return out


def below(mesh, row, foot, ground, rng):
    """Build on down whatever hangs of one copy."""
    p, n = foot
    c, s = np.cos(row[3]), np.sin(row[3])
    n = np.stack([c*n[:, 0]-s*n[:, 1], s*n[:, 0]+c*n[:, 1], n[:, 2]], 1)
    built = 0
    for at, d, o, long, r in faces(set_up(p, row), n):
        t = np.linspace(0., long, max(3, int(long/.25)))
        q = at+t[:, None]*d
        # The foot itself may lean with the ground.
        slope, low = np.polyfit(r[:, :2]@d-at@d, r[:, 2], 1) if len(r) > 2 else (0., r[:, 2].min())
        # Not every stone of it begins at the same height: that of the stretch that hangs highest.
        far = r[:, :2]@d-at@d
        cell = np.minimum((far/.5).astype(int), int(long/.5))
        bare = [(r[:, 2]-slope*far)[cell == k].min() for k in np.unique(cell)]
        low = max(min(bare), min(max(bare), min(bare)+FOOT))
        over = low+slope*t-ground.height(*q.T)
        if over.max() < HANGS:
            continue
        deep = min(over.max(), DEEP)+INTO
        base = min(low, low+slope*long)-deep
        # It stands a little before the wall, as footings do, and hides the uneven foot of that.
        top = lambda s: low+slope*np.asarray(s)+.05-base
        high = float(top(np.array([0., long])).max())
        stone.wall(mesh, (*(at+.015*o-.015*d), base), (*d, 0.), (*o, 0.), long+.03, high, rng, top=top if abs(slope*long) > .02 else None)
        built += 1
    return built


def lay(city, mesh):
    """Look at every copy in the city. What is built goes into a mesh. Gives back what
    was built on and what was left out."""
    built, gone = [], []
    for name in list(city.patches):
        light = name.startswith(LIGHT)
        if not light and not name.startswith(STONE) or not city.patches[name] or name not in city.stock:
            continue
        foot = lowest(city.stock[name])
        if not len(foot[0]):
            continue
        hangs = []
        for row in city.patches[name]:
            over = air(set_up(foot[0], row), city.ground).max()
            hangs.append(over > (AIR if light else HANGS))
            if hangs[-1] and not light and below(mesh, row, foot, city.ground, city.own('footing', *np.round(row[:2], 1))):
                built.append((name, *np.round(row[:2]).astype(int).tolist(), round(float(over), 2)))
        if light and any(hangs) and not all(hangs):
            gone += [(name, *np.round(row[:2]).astype(int).tolist()) for row, h in zip(city.patches[name], hangs) if h]
            city.leave_out(name, hangs)
    return built, gone
