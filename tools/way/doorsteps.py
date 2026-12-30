"""What stands before the houses of Stamford Bridge and leans on their walls. Each
has other things, by what its people live on. All of it is reconstruction."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent/'city'))
import furniture as made  # noqa: E402
import kit  # noqa: E402
import market  # noqa: E402
import street  # noqa: E402
import tackle  # noqa: E402
import wares  # noqa: E402
from kit import Mesh  # noqa: E402

GREY = np.array([.235, .205, .165])
STRAW = np.array([.33, .245, .125])


class Step:
    """The ground along the front wall of a house: x along it, off away from it.
    ground says how high it lies there, seen from the floor of the house."""

    def __init__(self, deep, rng, ground):
        self.mesh, self.wall, self.rng, self.shut, self.ground = Mesh(), -.5*deep-.17, rng, [], ground

    def low(self, x, off, half=(.06, .06)):
        """Where something so large stands there without a gap below it."""
        u, v = (q.ravel() for q in np.meshgrid([-1., 0., 1.], [-1., 0., 1.]))
        return float(self.ground(x+u*half[0], self.wall-off+v*half[1]).min())-.012

    def put(self, piece, x, off, along=(1., 0.), z=0., half=None, on=None):
        """on is the height of what it stands on, if that is not the ground."""
        a = np.abs(along)
        wide = (.10, .10) if half is None else (half[0]*a[0]+half[1]*a[1], half[0]*a[1]+half[1]*a[0])
        z += self.low(x, off, wide) if on is None else on
        self.mesh.join(piece.placed([x, self.wall-off, z], along))
        if half is not None:
            a = np.abs([along[0], along[1]])
            h = np.array([half[0]*a[0]+half[1]*a[1], half[0]*a[1]+half[1]*a[0]])
            self.shut.append(((x-h[0], self.wall-off-h[1]), (x+h[0], self.wall-off+h[1])))

    def lean(self, piece, x, high, off=.32, aside=0.):
        """Its foot stands off the wall and its head rests on it."""
        self.mesh.join(made.leaning(piece, [x, self.wall-off, self.low(x, off)], [x+aside, self.wall-.03, high]))

    def rick(self, x, wide, high, long=.55):
        """Firewood under the drip of the roof."""
        self.put(made.billets(self.rng, long, wide, high), x, .5*long+.05, half=(.5*wide+.03, .5*long+.03))


def skep(rng, r=.21, high=.34):
    """A hive of coiled straw with its hole."""
    m = Mesh()
    n = 11
    t = np.linspace(0., 1., 6*n)
    out = r*np.sqrt(np.clip(1.-t**2.6, 0., 1.))
    coil = .009*np.abs(np.sin(np.pi*n*t))
    kit.turned(m, [0., 0., .02], np.column_stack([out+coil*(out > .02), high*t+.0]), STRAW*rng.uniform(.75, 1.05), 'straw', 26, .95, wobble=.03)
    kit.boxes(m, [[0., -r-.004, .055]], [.028, .012, .020], [.02, .015, .01], rng, None, .004, 'plain', .95)
    return m


def trap(rng, long=.95, r=.13):
    """A long basket of osier in which eels are caught, lying on its side."""
    m = Mesh()
    n = 15
    a = np.arange(n)*2*np.pi/n
    x = np.linspace(-.5*long, .5*long, 8)
    size = r*np.array([1.05, 1., .98, .94, .84, .66, .44, .20])
    ring = np.stack([0*a, np.cos(a), np.sin(a)], 1)
    brown = np.array([.21, .155, .095])
    for i in range(7):
        kit.rods(m, ring*size[i]+[x[i], 0., r], ring*size[i+1]+[x[i+1], 0., r], .0042, kit.paint(brown, rng, n, .15, .02), 'bark', 4, .85, rng=rng)
    for k in range(17):
        at = -.5*long+long*k/17.
        s = np.interp(at, x, size)+.004*(-1)**k
        q = ring*s+[at, 0., r]
        kit.rods(m, q, np.roll(q, -1, 0), .0038, brown*rng.uniform(.8, 1.15), 'bark', 4, .85, rng=rng)
    return m


def oar(rng, long=2.5):
    m = Mesh()
    ash = np.array([.29, .235, .165])*rng.uniform(.85, 1.1)
    kit.rods(m, [[0., 0., 0.]], [[0., 0., long]], .022, ash, 'timber', 8, .75, rng=rng)
    kit.boxes(m, [[0., 0., long-.38]], [.072, .009, .38], ash*1.05, rng, None, .006, 'timber', .8)
    return m


def anvil(rng):
    """A small anvil without a horn, on a trunk with two hoops."""
    m = tackle.block(rng, .52, .23)
    iron = [.095, .088, .082]
    kit.boxes(m, [[0., 0., .585]], [.13, .075, .065], iron, rng, None, .012, 'iron', .45)
    kit.boxes(m, [[0., 0., .665]], [.165, .085, .022], [.17, .16, .15], rng, None, .008, 'iron', .32)
    for z in (.07, .44):
        kit.turned(m, [0., 0., z], [(.243, 0.), (.245, .035)], iron, 'iron', 24, .6)
    kit.rods(m, [[.02, -.17, .70]], [[-.05, .16, .705]], .012, GREY*1.2, 'timber', 7, .7, rng=rng)
    kit.boxes(m, [[-.045, .15, .712]], [.052, .020, .022], iron, rng, None, .006, 'iron', .4)
    return m


def smith(s):
    rng = s.rng
    s.put(anvil(rng), .75, 1.05, half=(.25, .25))
    s.rick(4.4, 1.7, 1.05)
    m = Mesh()
    street.wheel(m, [0., 0., .58], .58, rng)
    m = m.placed([0., 0., 0.], (0., 1.))
    s.lean(m, -2.75, 1.13, .24)
    s.lean(m, 1.62, 1.10, .34, .12)
    s.put(made.tub(rng, .46, .27, .33, water=.36), .10, .42, half=(.33, .33))
    # bars, and an old share that waits for him
    for k in range(4):
        z = np.array([-5.0+.09*k, s.wall-.24, s.low(-5.0+.09*k, .24)])
        kit.rods(s.mesh, [z], [z+[.05*k, .20, rng.uniform(1.2, 1.7)]], .011, [.13, .085, .06], 'iron', 5, .8, rng=rng)


def ferryman(s):
    rng = s.rng
    for k, x in enumerate((2.6, 2.74, 3.02)):
        s.lean(oar(rng, 2.0+.09*k), x, 1.86+.08*k, .50, .05*k)
    for k, (x, off) in enumerate(((-3.95, .34), (-3.90, .62), (-3.6, .48))):
        s.put(trap(rng), x, off, (np.cos(.1*k), np.sin(.1*k)), .0 if k < 2 else .235)
    s.shut.append(((-4.5, s.wall-.78), (-3.1, s.wall-.18)))
    s.put(made.form(rng, 1.45, .41, .26, top='grey'), -1.05, .36, half=(.75, .15))
    s.put(tackle.pail(rng), 1.95, .34, half=(.15, .15))
    coil = Mesh()
    for k in range(5):
        kit.turned(coil, [.01*k, .008*(-1)**k, .013+.024*k], [(.17-.006*k, -.012), (.183-.006*k, 0.), (.17-.006*k, .012), (.157-.006*k, 0.), (.17-.006*k, -.012)], [.28, .225, .14], 'cord', 22, .9)
    s.put(coil, 3.75, .5)


def reeve(s):
    rng = s.rng
    s.mesh.join(made.ladder(rng, [4.7, s.wall-.95, s.low(4.7, .95, (.22, .05))], [4.55, s.wall-.22, 2.95], .42))
    s.shut.append(((4.4, s.wall-1.05), (5.0, s.wall-.6)))
    s.rick(-2.05, 1.5, .85)
    s.put(made.form(rng, 1.7, .43, .30, top='grey'), 1.4, .36, half=(.88, .17))
    s.put(made.tub(rng, .58, .24, .29, hoops=3, ears=False), -5.0, .40, half=(.3, .3))
    s.lean(tackle.rake(rng), .52, 1.5, .30, .06)
    s.lean(tackle.spade(rng), .75, .95, .22)
    s.lean(made.broom(rng), -1.12, 1.35, .26, .04)


def widow(s):
    rng = s.rng
    # two hives on a board, out of the wind
    kit.beams(s.mesh, [[-1.45, s.wall-.42, .42]], [[.55, s.wall-.42, .42]], .40, .045, GREY, rng)
    for x in (-1.2, .3):
        kit.beams(s.mesh, [[x, s.wall-.42, s.low(x, .42, (.05, .15))-.04]], [[x, s.wall-.42, .40]], .28, .09, GREY*.85, rng, up=[1., 0., 0.])
    s.shut.append(((-1.5, s.wall-.64), (.6, s.wall-.2)))
    for k, x in enumerate((-1.08, -.42, .22)):
        s.put(skep(rng, .20+.012*k, .31+.03*(k % 2)), x, .42, z=.44, on=0.)
    s.rick(-3.55, 1.0, .5, .5)
    s.put(tackle.block(rng, .38, .16), 2.62, .5, half=(.17, .17))
    s.lean(tackle.distaff(rng), 2.44, 1.0, .20)
    s.lean(made.broom(rng), 1.05, 1.3, .24, -.05)


def franklin(s):
    rng = s.rng
    s.put(made.form(rng, 2.0, .44, .30, top='oak'), .9, .42, half=(1.02, .17))
    s.put(tackle.pail(rng), -1.0, .36, half=(.15, .15))
    s.rick(3.65, 1.4, .7)
    s.lean(made.broom(rng), -1.35, 1.35, .25, .04)


def ale(s):
    """Empty casks for the next brewing, and a bench by the wall."""
    rng = s.rng
    s.put(made.form(rng, 1.9, .43, .28, top='grey'), 1.75, .38, half=(.97, .16))
    s.put(street.cask(rng), 5.2, .55, half=(.34, .34))
    s.put(street.cask(rng, .62, .24), 4.62, .45, half=(.26, .26))
    s.put(made.tub(rng, .30, .24, .30, water=None), -3.2, .45, half=(.31, .31))
    market.bowl(s.mesh, np.array([1.3, s.wall-.38, .435+s.low(1.75, .38, (.97, .16))]), rng, .07)


BY = {'Smith': smith, 'Ferryman': ferryman, 'Reeve': reeve, 'Widow': widow, 'Franklin': franklin, 'Ale house': ale}


def before(name, deep, rng, ground):
    """The things before one house as a Mesh, and what of them stops him."""
    s = Step(deep, rng, ground)
    BY[name](s)
    return s.mesh, s.shut
