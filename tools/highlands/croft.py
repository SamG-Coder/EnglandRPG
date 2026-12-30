"""Houses of the tenants: a wall of turf on a foot of stones, crucks within it and
a roof of heather with a ridge of sods, held down by ropes with stones. And what
lies about before their doors. docs/history/highlands.md has the sizes.

Local axes: x along the house, y to its back, the door in the front at -y."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import charts  # noqa: E402
import kit  # noqa: E402
import weeds  # noqa: E402
from kit import OAK, UP, unit  # noqa: E402
from quick import noise  # noqa: E402
from weather import smooth  # noqa: E402

HEATHER = np.array([[.088, .064, .044], [.112, .083, .056], [.070, .053, .040], [.130, .104, .074]])
SOD, SOIL = np.array([.098, .096, .036]), np.array([.100, .072, .048])
DOOR = .47                               # half the width of a door
TALL = 1.80                              # and its height
THICK = .92                              # of the wall of turf
SOOT = np.array([.022, .017, .014])


class House:
    """One house. long and deep are its outer sizes, high that of its wall."""

    def __init__(self, rng, long=12., deep=5.6, high=1.32, ridge=4.4, door=-1.2, seed=1, enter=True):
        self.rng, self.long, self.deep, self.high, self.ridge, self.door, self.seed = rng, long, deep, high, ridge, door, seed
        self.enter = enter              # whether its door stands open and there is a room
        self.mesh = kit.Mesh()
        # stones that are laid as copies, see boulders.py: place, turn and size
        self.stones = []
        self.smoke = np.array([rng.uniform(.08, .16)*long, .22, ridge+.05])

    def outline(self, a, grow=0.):
        """A long oblong with round ends, not quite even."""
        c, s = np.cos(a), np.sin(a)
        x = (.5*self.long+grow)*np.sign(c)*abs(c)**.62
        y = (.5*self.deep+grow)*np.sign(s)*abs(s)**.62
        w = 1.+.035*np.sin(2.*a+self.seed)+.022*np.sin(3.*a+2.1*self.seed)
        return np.stack([x*w, y*w], -1)

    def build(self, ground):
        """ground gives how high the earth lies beside its floor, in local metres."""
        self.wall(ground)
        self.roof()
        if self.enter:
            self.within()
        self.entry()
        self.foot(ground)
        return self.mesh

    def turns(self, n):
        """Angles that lie evenly along the wall."""
        fine = np.linspace(0., 2.*np.pi, 4001)
        p = self.outline(fine)
        s = np.concatenate([[0.], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
        return np.interp(np.linspace(0., s[-1], n), s, fine), np.linspace(0., s[-1], n)

    def loft(self, p, uv, tone, kind, rough, cover=0., keep=None, inside=False):
        """A sheet of rows and columns of points with their own normals."""
        n = np.cross(np.gradient(p, axis=1), np.gradient(p, axis=0))
        # Its two ends are one line.
        n[:, 0] = n[:, -1] = n[:, 0]+n[:, -1]
        n = unit(n)
        out = (p-np.array([0., 0., .5*self.high]))*(-1. if inside else 1.)
        n = np.where((n*out).sum(-1, keepdims=True) < 0., -n, n)
        a, b = p.shape[:2]
        i, j = np.meshgrid(np.arange(a-1), np.arange(b-1), indexing='ij')
        q = (i*b+j).ravel()
        if keep is not None:
            q = q[keep[:-1, :-1].ravel()]
        f = np.concatenate([np.stack([q, q+1, q+b+1], 1), np.stack([q, q+b+1, q+b], 1)])
        v = p.reshape(-1, 3)
        g = np.cross(v[f[:, 1]]-v[f[:, 0]], v[f[:, 2]]-v[f[:, 0]])
        away = (g*n.reshape(-1, 3)[f[:, 0]]).sum(1) < 0.
        f[away] = f[away][:, ::-1]
        use, f = np.unique(f, return_inverse=True)
        # Where the sheet draws together at its ends the map must not.
        f, same, uv = charts.turned(v[use], uv.reshape(-1, 2)[use], f.reshape(-1, 3), 1.)
        use = np.concatenate([use, use[same]])
        self.mesh.add(v[use], n.reshape(-1, 3)[use], uv, tone.reshape(-1, 3)[use], kind, f, rough, cover if np.isscalar(cover) else cover.ravel()[use])

    def wall(self, ground):
        """Sods laid on edge, one course leaning this way and the next that way."""
        a, s = self.turns(int(self.long*2.6)*8+1)
        low = np.array([min(ground(*q), 0.) for q in self.outline(a[::8])]).min()-.35
        z = np.concatenate([np.linspace(low, 0., 4)[:-1], np.linspace(0., self.high+.12, 31)])
        zz, aa = np.meshgrid(z, a, indexing='ij')
        ss = np.broadcast_to(s, zz.shape)
        course = np.floor((zz+.02)/.135)
        lean = np.where(course % 2 > 0, .75, -.75)
        within = ((zz+.02)/.135) % 1.
        sod = (ss/.30+lean*within+.37*course) % 1.
        joint = np.minimum(np.minimum(sod, 1.-sod)*.30, np.minimum(within, 1.-within)*.135)
        p = np.stack([ss.ravel(), zz.ravel(), 0.*ss.ravel()+self.seed], 1)
        rough = (.11*(noise(p, 1.1, 801)-.5)+.05*(noise(p, .26, 802)-.5)+.022*(noise(p, .08, 803)-.5)).reshape(zz.shape)
        d = rough-.030*(1.-smooth(joint/.026))
        grow = d-.13*zz                                   # it leans in a little
        q = self.outline(aa, 0.)
        out = unit(q/np.array([(.5*self.long)**2, (.5*self.deep)**2]))
        q = q+out*grow[..., None]
        pt = np.concatenate([q, zz[..., None]], -1)
        # Grass still lives in the sods, most of it on the weather side and on top.
        green = np.clip(.22+.9*(noise(p, .8, 804)-.5)+.7*(noise(p, .17, 805)-.5), 0., 1.).reshape(zz.shape)*smooth(joint/.03)
        tone = SOIL*np.exp(.5*(noise(p, .3, 806)-.5)+.5*(noise(p, .06, 807)-.5)).reshape(*zz.shape, 1)*(.62+.38*smooth(joint/.03))[..., None]
        tone = tone+(SOD-tone)*green[..., None]
        gap = self.doorway(q[..., 0], q[..., 1], zz)
        self.loft(pt, np.stack([ss, zz], -1), tone, 'ground', .95, green, ~gap)

    def doorway(self, x, y, z, more=0.):
        """Whether a point lies where one goes in."""
        return (abs(x-self.door) < DOOR+.05+more) & (y < -.2) & (z < TALL+.06+more)

    def surface(self, a, t):
        """The roof: t goes from the eaves to the ridge."""
        q = self.outline(a, .16)
        half = max(.5*self.long-.52*self.deep, .3)
        top = np.stack([np.clip(q[..., 0], -half, half)*.96, 0.*q[..., 1]], -1)
        flat = q+(top-q)*t[..., None]
        eaves = self.high-.12+.05*np.sin(3.*a+self.seed)
        # It sags a little between its couples.
        sag = -.07*np.sin(np.pi*t)*(.5+.5*np.cos(flat[..., 0]*2.*np.pi/2.4+self.seed))-.10*np.exp(-(flat[..., 0]/2.2)**2)*t
        z = eaves+(self.ridge-eaves)*(t+.10*np.sin(np.pi*t))+sag
        return np.concatenate([flat, z[..., None]], -1)

    def roof(self):
        rng = self.rng
        a, s = self.turns(int(self.long*2.6)*6+1)
        t = np.linspace(0., 1., 46)
        tt, aa = np.meshgrid(t, a, indexing='ij')
        ss = np.broadcast_to(s, tt.shape)
        p = self.surface(aa, tt)
        up = np.linalg.norm(np.diff(p, axis=0), axis=2).cumsum(0)
        up = np.concatenate([0.*up[:1], up])
        c = np.stack([ss.ravel(), up.ravel(), 0.*ss.ravel()+self.seed], 1)
        # Bundles lie over each other like coarse scales, their ends uneven.
        row = up/.34+.55*(noise(c*[1., 0., 1.], .5, 811)-.5).reshape(up.shape)+.35*(noise(c*[1., 0., 1.], .13, 812)-.5).reshape(up.shape)
        step = row % 1.
        d = .052*(1.-step)**1.5+(.09*(noise(c, .7, 813)-.5)+.045*(noise(c, .16, 814)-.5)+.03*(noise(c*[1., .25, 1.], .05, 815)-.5)).reshape(up.shape)
        n = np.cross(np.gradient(p, axis=1), np.gradient(p, axis=0))
        n[:, 0] = n[:, -1] = n[:, 0]+n[:, -1]
        n = unit(n)
        n = np.where(n[..., 2:] < 0., -n, n)
        q = p+n*d[..., None]
        pick = (noise(c, .5, 816)*2.2+noise(c*[1., .2, 1.], .06, 817)*1.8).reshape(up.shape)
        tone = np.stack([np.interp(pick, [.6, 1.5, 2.2, 3.2], HEATHER[[2, 0, 1, 3], k]) for k in range(3)], -1)
        # Smoke and rain have made it dark near the ridge, and moss grows on the north.
        moss = (smooth((noise(c, .55, 818)-.52)/.12)*smooth(.5+.6*np.sign(n[..., 1].ravel())*abs(n[..., 1].ravel()))).reshape(up.shape)
        tone = tone+(np.array([.080, .088, .030])-tone)*(.6*moss*(1.-tt))[..., None]
        tone = tone*(1.-.35*smooth((step-.80)/.2))[..., None]
        hole = np.linalg.norm(q[..., :2]-self.smoke[:2], axis=-1) < .20
        hole |= self.doorway(q[..., 0], q[..., 1], q[..., 2], .05)
        self.loft(q, np.stack([ss, up], -1), tone, 'straw', .97, 0., ~hole)
        # its under side at the eaves, and stalks that hang from them
        rim = q[0]
        k = len(rim)*9
        at = rng.uniform(0., len(rim)-1.001, k)
        i = at.astype(int)
        foot = rim[i]+(rim[i+1]-rim[i])*(at-i)[:, None]
        out = unit(np.column_stack([foot[:, :2]*[(2./self.long)**2, (2./self.deep)**2], 0.*at]))
        free = ~self.doorway(foot[:, 0], foot[:, 1], 0.*foot[:, 0], .10)
        foot, out = foot[free], out[free]
        k = len(foot)
        foot = foot-out*rng.uniform(.0, .20, k)[:, None]+UP*rng.uniform(-.01, .05, k)[:, None]
        tip = foot+out*rng.uniform(.02, .09, k)[:, None]-UP*rng.uniform(.05, .17, k)[:, None]+rng.normal(0., .02, (k, 3))
        kit.rods(self.mesh, foot, tip, rng.uniform(.0025, .006, k), HEATHER[rng.integers(4, size=k)], 'plain', 4, .95)
        under = np.stack([rim-UP*.10, rim*[.84, .84, 1.]-UP*.02])
        self.loft(under, np.stack([np.broadcast_to(s, under.shape[:2]), under[..., 2]], -1), np.broadcast_to(HEATHER[2]*.5, under.shape), 'straw', 1.,
                  keep=~np.broadcast_to(self.doorway(rim[:, 0], rim[:, 1], 0.*rim[:, 0], .05), under.shape[:2]))
        self.top()
        self.ropes()

    def top(self):
        """Sods along the ridge, with their grass."""
        rng = self.rng
        half = max(.5*self.long-.52*self.deep, .3)+.25
        n = int(2.*half/.05)
        x = np.linspace(-half, half, n)
        w = np.linspace(-1., 1., 17)
        xx, ww = np.meshgrid(x, w, indexing='ij')
        c = np.stack([xx.ravel(), .5*ww.ravel(), 0.*xx.ravel()+self.seed], 1)
        # how high the roof is there
        side = .46*ww
        base = self.ridge+.02-abs(side)*(self.ridge-self.high)/(.5*self.deep)*.92-.10*np.exp(-(xx/2.2)**2)
        lap = ((xx/.44+.3*np.floor(ww)) % 1.)
        z = base+.075*(1.-ww**4)+.03*(1.-lap)+(.10*(noise(c, .4, 821)-.5)+.04*(noise(c, .1, 822)-.5)).reshape(xx.shape)-.05*(abs(ww) > .98)
        p = np.stack([xx, side+.05*(noise(c, .5, 823)-.5).reshape(xx.shape), z], -1)
        green = np.clip(.62+.9*(noise(c, .5, 824)-.5), 0., 1.).reshape(xx.shape)
        tone = SOIL+(SOD-SOIL)*green[..., None]
        hole = np.linalg.norm(p[..., :2]-self.smoke[:2], axis=-1) < .19
        normal = unit(np.cross(np.gradient(p, axis=0), np.gradient(p, axis=1)))
        normal = np.where(normal[..., 2:] < 0., -normal, normal)
        i, j = np.meshgrid(np.arange(n-1), np.arange(16), indexing='ij')
        q = (i*17+j).ravel()[~hole[:-1, :-1].ravel()]
        f = np.concatenate([np.stack([q, q+17, q+18], 1), np.stack([q, q+18, q+1], 1)])
        self.mesh.add(p, normal, np.stack([xx, side], -1), tone, 'ground', f, .95, green)
        k = int(260*half)
        at = np.stack([rng.uniform(-half, half, k), rng.uniform(-.34, .34, k)], 1)
        far = np.linalg.norm(at-self.smoke[:2], axis=1) > .3
        at = at[far]
        level = self.ridge+.06-abs(at[:, 1])*(self.ridge-self.high)/(.5*self.deep)*.80-.10*np.exp(-(at[:, 0]/2.2)**2)
        k = len(at)
        dry = rng.random(k)[:, None]
        tone = np.array([.105, .125, .034])*(1.-dry)+np.array([.21, .17, .078])*dry
        weeds.blades(self.mesh, np.column_stack([at, level]), rng.uniform(0., 6.28, k), rng.uniform(.06, .19, k), rng.uniform(.0025, .0045, k), rng.uniform(.2, .9, k),
                     tone*.8, tone*1.15)

    def ropes(self):
        """Ropes of twisted heather over the ridge, each end round a stone."""
        rng = self.rng
        half = max(.5*self.long-.52*self.deep, .3)
        for x in np.arange(-half, half+.1, 1.15)+rng.normal(0., .06, len(np.arange(-half, half+.1, 1.15))):
            line = []
            for side in (-1., 1.):
                t = np.linspace(0., .97, 22)
                fine = np.linspace(np.pi, 2.*np.pi, 400) if side < 0. else np.linspace(0., np.pi, 400)
                a = fine[np.argmin(abs(self.outline(fine, .16)[:, 0]-x))]
                p = self.surface(np.full(len(t), a), t)
                p[:, 2] += .115
                line.append(p if side < 0. else p[::-1])
            low = [line[0][0]-[0., .06, .34], line[1][-1]+[0., .06, -.34]]
            path = np.concatenate([[low[0]], *line, [low[1]]])
            d = np.linalg.norm(np.diff(path, axis=0), axis=1)
            m = np.concatenate([[0.], np.cumsum(d)])
            u = np.arange(0., m[-1], .055)
            p = np.stack([np.interp(u, m, path[:, k]) for k in range(3)], 1)
            tw = np.stack([0.*u, np.cos(u*52.), np.sin(u*52.)], 1)*.006
            for s in (1., -1.):
                kit.rods(self.mesh, (p+s*tw)[:-1], (p+s*tw)[1:], .0085, np.array([.125, .092, .058])*rng.uniform(.8, 1.15), 'plain', 5, .95)
            for q in low:
                self.stones.append([*(q-UP*.06), rng.uniform(0., 6.28), rng.uniform(.42, .60)])

    def entry(self):
        """The door: two posts, a lintel, boards on withy hinges, half open, and the
        cheeks of the turf wall beside it."""
        rng, m = self.rng, self.mesh
        y0 = float(self.outline(np.linspace(np.pi, 2.*np.pi, 400))[np.argmin(abs(self.outline(np.linspace(np.pi, 2.*np.pi, 400))[:, 0]-self.door)), 1])
        x = self.door
        for s in (-1., 1.):
            kit.beams(m, [[x+s*(DOOR+.07), y0+.16, -.25]], [[x+s*(DOOR+.05), y0+.24, TALL+.10]], .13, .12, OAK*.62, rng, cuts=7, hewn=.010, checks=2.)
            # the cut side of the wall
            t = np.linspace(0., 1., 9)
            z = np.linspace(-.2, TALL+.08, 13)
            tt, zz = np.meshgrid(t, z, indexing='ij')
            c = np.stack([tt.ravel()*.9, zz.ravel(), 0.*tt.ravel()+s], 1)
            p = np.stack([x+s*(DOOR+.02+.05*(noise(c, .2, 831)-.5).reshape(tt.shape)), y0-.03+.13*zz+(THICK+.08-.13*zz)*tt, zz], -1)
            i, j = np.meshgrid(np.arange(8), np.arange(12), indexing='ij')
            q = (i*13+j).ravel()
            f = np.concatenate([np.stack([q, q+13, q+14], 1), np.stack([q, q+14, q+1], 1)])
            f = f if s > 0. else f[:, ::-1]
            m.add(p, np.broadcast_to([-s, 0., 0.], p.shape), np.stack([p[..., 1], zz], -1), SOIL*np.exp(.6*(noise(c, .1, 832)-.5)).reshape(*tt.shape, 1), 'ground', f[:, ::-1], .97, .1)
        kit.beams(m, [[x-DOOR-.30, y0+.22, TALL+.14]], [[x+DOOR+.30, y0+.22, TALL+.12]], .16, .15, OAK*.62, rng, cuts=8, hewn=.010, checks=2.)
        kit.beams(m, [[x-DOOR-.32, y0+.44, TALL+.14]], [[x+DOOR+.32, y0+.44, TALL+.13]], .16, .13, OAK*.5, rng, cuts=6, hewn=.010)
        # boards, that stand open against the wall within
        a = np.radians(rng.uniform(98., 112.)) if self.enter else 0.
        d = np.array([np.cos(a), np.sin(a), 0.])
        o = np.array([x-DOOR+.02, y0+(THICK+.03 if self.enter else .30), .05])
        n = 5
        for k in range(n):
            c = o+d*(k+.5)*(2.*DOOR-.06)/n
            kit.beams(m, [c], [c+UP*(TALL-.10)], (2.*DOOR-.06)/n-.006, .028, kit.paint(OAK*.70, rng, 1, .16, .02), rng, up=np.cross(d, UP), cuts=6, hewn=.004, checks=2.)
        for z in (.35, 1.35):
            kit.beams(m, [o+d*.03+UP*z-np.cross(d, UP)*.03], [o+d*(2.*DOOR-.10)+UP*z-np.cross(d, UP)*.03], .09, .025, OAK*.6, rng, up=np.cross(d, UP), cuts=3, hewn=.004)
        self.leaf = o[:2], d[:2]
        # a broad stone before it
        self.stones.append([x+.05, y0-.46, -.10, rng.uniform(-.3, .3), 1.9])

    def within(self):
        """The inside: the wall and its head, crucks blackened by smoke, and the under
        side of the roof."""
        rng, m = self.rng, self.mesh
        a, s = self.turns(int(self.long*2.2)*4+1)
        z = np.concatenate([np.linspace(-.12, self.high-.02, 22), np.full(5, self.high)])
        grow = np.concatenate([np.full(22, -THICK), np.linspace(-THICK+.05, .02, 5)])
        zz, aa = np.meshgrid(z, a, indexing='ij')
        gg, ss = np.broadcast_to(grow[:, None], zz.shape), np.broadcast_to(s, zz.shape)
        p = np.stack([ss.ravel(), (zz+gg).ravel(), 0.*ss.ravel()+self.seed+9.], 1)
        rough = (.09*(noise(p, .9, 841)-.5)+.05*(noise(p, .24, 842)-.5)+.02*(noise(p, .08, 843)-.5)).reshape(zz.shape)
        q = np.stack([self.outline(row, float(g)) for row, g in zip(aa, grow)])
        out = unit(q/np.array([(.5*self.long)**2, (.5*self.deep)**2]))
        q = q+out*rough[..., None]
        pt = np.concatenate([q, (zz+.05*(noise(p, .3, 844).reshape(zz.shape)-.5)*(gg > -THICK+.01))[..., None]], -1)
        tone = SOIL*np.exp(.6*(noise(p, .3, 845)-.5)+.6*(noise(p, .07, 846)-.5)).reshape(*zz.shape, 1)*(.80-.42*smooth(zz/self.high))[..., None]
        self.loft(pt, np.stack([ss, zz+gg], -1), tone, 'ground', .96, 0., ~self.doorway(q[..., 0], q[..., 1], zz), inside=True)
        # the roof from below: heather on sods on branches, all of it black with smoke
        t = np.linspace(0., 1., 26)
        tt, aa = np.meshgrid(t, a, indexing='ij')
        r = self.surface(aa, tt)
        n = np.cross(np.gradient(r, axis=1), np.gradient(r, axis=0))
        n[:, 0] = n[:, -1] = n[:, 0]+n[:, -1]
        n = unit(n)
        n = np.where(n[..., 2:] < 0., -n, n)
        up = np.linalg.norm(np.diff(r, axis=0), axis=2).cumsum(0)
        up = np.concatenate([0.*up[:1], up])
        c = np.stack([np.broadcast_to(s, tt.shape).ravel(), up.ravel(), 0.*tt.ravel()+self.seed], 1)
        lump = (.07*(noise(c, .5, 851)-.5)+.035*(noise(c, .12, 852)-.5)).reshape(tt.shape)
        q = r-n*(.15+lump)[..., None]
        tone = SOOT*np.exp(1.1*(noise(c, .4, 853)-.5)+.9*(noise(c*[1., .2, 1.], .07, 854)-.5)).reshape(*tt.shape, 1)*(1.6-.7*tt)[..., None]
        hole = (np.linalg.norm(q[..., :2]-self.smoke[:2], axis=-1) < .21) | self.doorway(q[..., 0], q[..., 1], q[..., 2], .05)
        self.loft(q, np.stack([np.broadcast_to(s, tt.shape), up], -1), tone, 'straw', .8, 0., ~hole, inside=True)
        dark = OAK*.20
        half = max(.5*self.long-.52*self.deep, .3)
        # the under side of the roof at a place over the floor
        fine = np.linspace(0., 2.*np.pi, 721)
        rim = self.surface(fine, np.zeros(721))
        tops = self.surface(fine, np.ones(721))

        def under(x, y):
            k = np.argmin(np.hypot(rim[:, 0]-x, (rim[:, 1]-np.sign(y)*9.)*.05)+9.*(np.sign(rim[:, 1]) != np.sign(y)))
            u = np.clip(1.-abs(y)/max(abs(rim[k, 1]), .1), 0., 1.)
            return float(self.surface(fine[k:k+1], np.array([u]))[0, 2])-.30
        self.under = under
        n = max(2, int(round(2.*half/2.1))+1)
        inner = .5*self.deep-THICK
        self.couples = []
        for x in np.linspace(-half, half, n):
            if abs(x-self.door) < DOOR+.22:
                x = self.door+np.sign(x-self.door+.01)*(DOOR+.24)
            self.couples.append(x)
            for y in (-1., 1.):
                bend = rng.normal(0., .05, 4)
                line = np.array([[x, y*(inner+.05), -.10], [x+bend[0], y*(inner+.07), .62*self.high], [x+bend[1], y*inner*.90, under(x, y*inner*.90)], [x+bend[2], y*inner*.46, under(x, y*inner*.46)],
                                 [x, y*.03, under(x, y*.05)-.02]])
                v = np.linspace(0., 4., 15)
                line = np.stack([np.interp(v, np.arange(5.), line[:, k]) for k in range(3)], 1)
                line[1:-1] = .25*line[:-2]+.5*line[1:-1]+.25*line[2:]
                kit.beams(m, line[:-1], line[1:]+(line[1:]-line[:-1])*.06, .15, .17, kit.paint(dark, rng, 1, .1, .01)[0], rng, up=np.array([1., 0., 0.]), cuts=2, hewn=.008, edge=.02)
            z = under(x, inner*.62)-.06
            kit.beams(m, [[x, -inner*.70, z]], [[x, inner*.70, z+.03]], .11, .13, dark, rng, cuts=6, hewn=.010)
        for y in (-inner*.95, -inner*.5, 0., inner*.5, inner*.95):
            for x0, x1 in zip(np.linspace(-half-.4, half+.4, 5)[:-1], np.linspace(-half-.4, half+.4, 5)[1:]):
                e = y if y else .05
                kit.beams(m, [[x0-.05, y, under(np.clip(x0, -half, half), e)+.10]], [[x1+.05, y, under(np.clip(x1, -half, half), e)+.10]], .085, .085, kit.paint(dark, rng, 1, .15, .01), rng, cuts=5,
                          hewn=.012, edge=.03)
        # branches from purlin to purlin
        for x in np.arange(-half, half, .34):
            for y in (-1., 1.):
                w = np.linspace(.04, 1.0, 9)*inner
                z = np.array([under(x, y*v) for v in w])+.155
                line = np.stack([x+rng.normal(0., .03)+.03*np.sin(w*3.+x*7.), y*w, z], 1)
                kit.rods(m, line[:-1], line[1:], rng.uniform(.014, .026), dark*rng.uniform(.7, 1.3), 'bark', 6, .85)
        del tops

    def solid(self, more=.03):
        """What is solid of it, as pieces of the wall on both sides of the door."""
        a, _ = self.turns(49)
        o, i = self.outline(a, more), self.outline(a, -THICK+.02)
        out = []
        for k in range(48):
            mid = .25*(o[k]+o[k+1]+i[k]+i[k+1])
            if abs(mid[0]-self.door) < DOOR+.16 and mid[1] < 0.:
                continue
            out.append([o[k], o[k+1], i[k+1], i[k]])
        y = float(self.outline(np.array([1.5*np.pi]))[0, 1])
        for s in (-1., 1.):
            x = self.door+s*(DOOR+.02)
            out.append([(x, y-.05), (x+s*.22, y-.05), (x+s*.22, y+THICK), (x, y+THICK)])
        o, d = self.leaf
        w = np.array([-d[1], d[0]])*.06
        out.append([o+w, o-w, o-w+d*2.*DOOR, o+w+d*2.*DOOR])
        return [[tuple(q) for q in row] for row in out]

    def floor(self, grow=-.80):
        return self.outline(np.linspace(0., 2.*np.pi, 48, endpoint=False), grow)

    def foot(self, ground):
        """Stones along the foot of the wall, as they came out of the field."""
        rng = self.rng
        a, s = self.turns(int(self.long*2.6/.34))
        for k in range(len(a)-1):
            if rng.random() < .30:
                continue
            q = self.outline(np.array(a[k]), rng.uniform(-.05, .09))
            if abs(q[0]-self.door) < DOOR+.25 and q[1] < 0.:
                continue
            size = rng.uniform(.55, 1.25)
            self.stones.append([*q, ground(*q)+.05*size, a[k]+.5*np.pi+rng.normal(0., .3), size])


def lean(mesh, corners, rng):
    """One slope under bundles of heather, seen from above and from below: the eaves
    from left to right as one stands before them, and the ridge back."""
    a, b, c, e = (np.asarray(q, float) for q in corners)
    long, rise = np.linalg.norm(b-a), np.linalg.norm(e-a)
    n = int(long/.055), int(rise/.055)
    u, v = np.meshgrid(np.linspace(0., 1., n[0]+1), np.linspace(0., 1., n[1]+1), indexing='ij')
    p = (a*(1.-u[..., None])+b*u[..., None])*(1.-v[..., None])+(e*(1.-u[..., None])+c*u[..., None])*v[..., None]
    out = unit(np.cross(b-a, e-a))
    s = np.stack([u.ravel()*long, v.ravel()*rise, 0.*u.ravel()+float(rng.uniform(0., 50.))], 1)
    row = (s[:, 1]/.34+.55*(noise(s*[1., 0., 1.], .5, 811)-.5)+.35*(noise(s*[1., 0., 1.], .13, 812)-.5)) % 1.
    d = .052*(1.-row)**1.5+.09*(noise(s, .7, 813)-.5)+.045*(noise(s, .16, 814)-.5)+.03*(noise(s*[1., .25, 1.], .05, 815)-.5)
    edge = np.minimum(np.minimum(s[:, 0], long-s[:, 0]), s[:, 1])
    pick = noise(s, .5, 816)*2.2+noise(s*[1., .2, 1.], .06, 817)*1.8
    tone = np.stack([np.interp(pick, [.6, 1.5, 2.2, 3.2], HEATHER[[2, 0, 1, 3], k]) for k in range(3)], -1)*(1.-.35*smooth((row-.80)/.2))[:, None]
    i = np.add.outer(np.arange(n[0])*(n[1]+1), np.arange(n[1])).ravel()
    f = np.concatenate([np.stack([i, i+n[1]+1, i+n[1]+2], 1), np.stack([i, i+n[1]+2, i+1], 1)])
    for lift, dark, side in ((.05+d-.09*np.exp(-edge/.06), 1., 1.), (-.10+.5*d+.09*np.exp(-edge/.06), .35, -1.)):
        q = p+out*lift.reshape(u.shape)[..., None]
        normal = unit(np.cross(np.gradient(q, axis=0), np.gradient(q, axis=1)))*side
        mesh.add(q, normal, s[:, :2], tone*dark, 'straw', f if side > 0. else f[:, ::-1], .97)
    k = int(long*55)
    t = rng.uniform(0., 1., k)
    foot = a+(b-a)*t[:, None]+out*rng.uniform(-.08, .05, k)[:, None]
    down = unit(a-e)
    kit.rods(mesh, foot-down*.1, foot+down*rng.uniform(.03, .12, k)[:, None]+rng.normal(0., .02, (k, 3)), rng.uniform(.0025, .006, k), HEATHER[rng.integers(4, size=k)], 'plain', 4, .95)


def peats(rng, long=2.4, high=1.05):
    """A stack of cut peat, the outer rows set on edge."""
    m = kit.Mesh()
    rows = int(high/.085)
    for r in range(rows):
        inset = .02*r+.10*(r/rows)**2
        for side in (-1., 1.):
            n = int((long-2.*inset)/.115)
            x = -.5*long+inset+(np.arange(n)+.5)*(long-2.*inset)/n
            c = np.stack([x, np.full(n, side*(.42-inset)), np.full(n, .045+.085*r)], 1)+rng.normal(0., .010, (n, 3))
            a = rng.normal(0., .10, n)
            axes = np.stack([np.stack([np.cos(a), np.sin(a), 0.*a], 1), np.stack([-np.sin(a), np.cos(a), 0.*a], 1), np.tile(UP, (n, 1))], 2)
            kit.boxes(m, c, np.column_stack([np.full(n, .053), rng.uniform(.12, .17, n), np.full(n, .043)]), np.array([.052, .036, .026])*np.exp(rng.normal(0., .25, (n, 1))), rng, axes,
                      .012, 'earth', .97, small=True)
    n = 40
    c = np.stack([rng.uniform(-.42*long, .42*long, n), rng.normal(0., .13, n), np.full(n, .085*rows)+rng.uniform(0., .10, n)], 1)
    for k in range(n):
        a, b = rng.uniform(0., 3.1), rng.normal(0., .35)
        x = np.array([np.cos(a)*np.cos(b), np.sin(a)*np.cos(b), np.sin(b)])
        y = unit(np.cross(UP, x))
        kit.boxes(m, c[k:k+1], [[.15, .05, .042]], np.array([.060, .042, .030])*np.exp(rng.normal(0., .25)), rng, np.stack([x, y, np.cross(x, y)], 1), .012, 'earth', .97, small=True)
    return m
