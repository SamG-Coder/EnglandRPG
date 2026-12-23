"""What use and weather have done to le Stable. It works on the finished corners
of the export: mud from hooves and wheels on the lowest half metre, dark
grease where hands and necks rub, chewed edges, and moss and rain on the straw.
"""
import numpy as np

import stable_ground as plan
from aperture_craft import TAU, colour, cos, mix, noise, ramp, sin
from holding_yard_surface import EARTH, YardGroup as Group
import stable_yard as yard

# In the colours of the export, of which the maps leave a little over half.
MUD = np.array([.232, .166, .108])
# The same on dark wood, where the chalk in it dries pale.
DRIED = np.array([.400, .318, .226])
MOSS = np.array([.098, .116, .036])
# A thin wash of lime on the boards brings light into the stalls.
LIME = np.array([.90, .82, .68])
# Bare wood under the teeth of a horse, and where shoes wear the sill.
RAW = np.array([.46, .345, .215])
# What gets muddy, and the share of the mud that it takes.
SPLASHED = {
    'Stable | Course work': 1., 'Stable | Daub and washes': 1., 'Stable | Chalk core': 1., 'Stable | door': 1.,
    'Stable | Door and window linings': .9, 'Stable | Stall partitions': .8, 'Stable cottage | Course work': 1.,
    'Stable cottage | Daub and washes': 1., 'Stable cottage | door': .8, 'Stable cottage | Chalk core': 1.,
    'Stable cottage | Door and window linings': .8, 'Stable yard | Course work': .9, 'Stable yard | Chalk core': .9,
    'Stable yard | hewn trough': 1., 'Stable yard | trough stones': 1., 'Stable yard | tie rail': 1.,
    'Stable yard | gate posts and rails': 1., 'Stable yard | leaf of the gate': .9,
    'Stable yard | mounting stone': .9, 'Stable yard | stand of the haystack': .7,
    'Stable cart | posts and poles of the helm': 1., 'Stable cart | trestle': 1.}
THATCH = ('Laid straw', 'Loose straw', 'Ridge roll')
MOUNDS = tuple('Stable thatch | moss '+letter for letter in 'abc')


class Skin:
    """The corners of one part. Changing it changes the export."""

    def __init__(self, land, corners):
        self.v = corners
        self.xyz = corners[:, :3].astype(float)
        self.up = self.xyz[:, 2]-land.height(self.xyz[:, 0], self.xyz[:, 1])
        self.u, self.w = plan.uv(self.xyz[:, 0], self.xyz[:, 1])
        self.normal = corners[:, 4:7].astype(float)

    def noise(self, scale, key):
        x, y, z = self.xyz.T*scale
        return noise(x+.7*z, y-.6*z, key)

    def paint(self, tint, share):
        rgb = self.v[:, 8:11].astype(float)
        self.v[:, 8:11] = rgb+(np.asarray(tint)-rgb)*np.asarray(share)[:, None]

    def matt(self, share):
        self.v[:, 3] += (.93-self.v[:, 3])*share
        self.v[:, 7] *= 1.-.6*share

    def grease(self, share):
        """Sweat, wool fat and dirt darken wood and make it shine."""
        share = np.clip(share, 0., 1.)
        rgb = self.v[:, 8:11].astype(float)
        self.v[:, 8:11] = rgb*mix([1., 1., 1.], [.50, .40, .33], share)
        self.v[:, 3] += (.34-self.v[:, 3])*.85*share
        self.v[:, 7] += .05*share

    def chew(self, share, key):
        """Horses gnaw an edge from above. The wood is gone there and pale
        where it was bitten last."""
        bite = share*ramp(self.noise(13., key)+.4*self.noise(31., key+1), .12, .50)
        self.v[:, 2] -= (.015*bite).astype('f')
        pale = bite*ramp(self.normal[:, 2], -.1, .5)
        self.paint(RAW, .75*pale)
        self.matt(pale)


def splash(skin, share, tint):
    """Hooves and wheels throw it up. Beside the ways it is thickest."""
    x, y, _ = skin.xyz.T
    near = np.minimum.reduce([plan.along(way, x, y) for way in (*plan.WAYS, *plan.RUTS)])
    share = share*(.34+.66*ramp(near, 2.9, .9))
    coarse, fine = skin.noise(3.1, 101), skin.noise(26., 102)
    coat = ramp(skin.up+.13*coarse+.05*fine, .52, .06)*(.64+.36*ramp(fine, -.3, .4))
    drops = .75*ramp(fine+.35*skin.noise(61., 103), .42, .60)*ramp(skin.up+.1*coarse, .95, .30)
    mud = share*np.clip(np.maximum(coat, drops), 0., 1.)
    skin.paint(tint, .82*mud)
    skin.matt(mud)


def rubbed(name, skin, leaves):
    """Where hands, necks and quarters go past every day."""
    x, y, z = skin.xyz.T
    worn = .62+.5*skin.noise(5., 111)
    if name == 'Stable yard | tie rail':
        top = ramp(skin.up, .92, 1.)
        skin.grease(top*worn+.55*(1.-top)*ramp(skin.up, .45, .8)*worn)
        skin.chew(.8*ramp(skin.up, 1.05, 1.09), 121)
    elif name == 'Stable yard | gate posts and rails':
        for a, b in (yard.POSTS, yard.POSTS[::-1]):
            near = np.hypot(x-a[0], y-a[1]) < .25
            inward = skin.normal[:, :2] @ ((b-a)/np.linalg.norm(b-a))
            skin.grease(near*ramp(inward, -.2, .6)*ramp(skin.up, .4, .65)*ramp(skin.up, 1.34, 1.05)*worn)
    elif name.endswith(' | door') or name == yard.LEAF:
        leaf = next(q for q in leaves if name in q['parts'])
        pivot, horn = np.asarray(leaf['pivot']), np.asarray(leaf['horn'])
        away = np.hypot(np.hypot(x-horn[0], y-horn[1]), .8*(z-horn[2]))
        reach = np.hypot(x-pivot[0], y-pivot[1])
        edge = ramp(reach, reach.max()-.13, reach.max()-.03)*ramp(abs(z-horn[2]-.12), .55, .25)
        skin.grease(np.maximum(ramp(away, .34, .10), .85*edge)*worn*1.2)
    elif name == 'Stable | Door and window linings':
        jamb = np.minimum(abs(skin.u-plan.DOOR[0]), abs(skin.u-plan.DOOR[1]))
        door = ramp(jamb, .16, .08)*(skin.w < -2.05)
        skin.grease(door*ramp(skin.up, .55, .85)*ramp(skin.up, 1.75, 1.35)*worn)
        # Shoes have worn the threshold pale and hollow in its middle.
        sill = (skin.up < .12)*(skin.normal[:, 2] > .6)*ramp(jamb, .05, .30)
        sill = sill*((skin.u > plan.DOOR[0]) & (skin.u < plan.DOOR[1]) & (skin.w < -2.05))
        skin.paint(RAW*[1.1, 1.15, 1.25], .55*sill*worn)
    elif name == 'Stable | Stall partitions':
        flank = np.exp(-((skin.up-.86)/.24)**2)*ramp(skin.w, 1.6, .9)
        wash = ramp(skin.noise(2.3, 133)+.5*skin.noise(9., 134), -.55, .35)*(1.-.7*flank)
        skin.paint(LIME, .46*wash*ramp(skin.up, .10, .26)*ramp(skin.up, 1.38, 1.28))
        lip = ramp(skin.normal[:, 2], .3, .8)*ramp(skin.up, .85, 1.0)
        # The heel post, where they swing round it, and the rail over the boards.
        heel = ramp(skin.w, .0, -.22)*ramp(skin.up, .45, .8)
        skin.grease(np.maximum(.8*lip, heel)*worn)
        above = skin.up-1.44-.087*(skin.w+.42)+.03*ramp(skin.w, plan.DRAIN, 2.2)
        skin.chew(ramp(skin.w, .2, .9)*ramp(above, .0, .035), 131)
    elif name == 'Stable | Mangers':
        front = ramp(skin.w, 1.84, 1.74)*ramp(skin.up, .68, .76)
        skin.grease(.9*front*ramp(skin.normal[:, 2], -.4, .3)*worn)
        skin.chew(front*ramp(skin.up, .795, .825), 141)


def trough(skin, land):
    """Green at the edge of the water, and dark where they slobber on it."""
    d, e, z = yard.trough_frame(land)
    p = skin.xyz[:, :2]-yard.TROUGH
    s, t, high = p @ d, p @ e, skin.xyz[:, 2]-z
    inner = (abs(s)/.80)**5+(abs(t)/.235)**5 < .82
    green = inner*ramp(high, .43, .37)
    skin.paint([.052, .060, .022], .85*green)
    lines = noise(8.*s, .9*high, 156)+.5*noise(21.*s, 1.4*high, 157)
    wet = (~inner)*ramp(lines, -.10, .50)*ramp(high, .02, .38)
    skin.v[:, 8:11] *= mix([1., 1., 1.], [.42, .40, .34], .85*wet)
    skin.v[:, 3] += (.52-skin.v[:, 3])*.6*np.maximum(wet, green)
    # Below the lip and down the runs of the water it has become green too.
    runs = noise(2.3*s+.6*t, 1.7*high, 158)+.6*noise(11.*s, 1.6*high, 159)+.35*skin.noise(40., 160)
    skin.paint(MOSS*[1.15, 1.1, 1.], .72*(~inner)*ramp(runs+1.1*high, .55, 1.15))
    # A few cushions sit upon the lip.
    lip = np.flatnonzero((skin.normal[:, 2] > .93) & (high > .43) & (skin.noise(6., 165) > .12))
    rng, rows = np.random.default_rng(166), []
    for n in lip[rng.permutation(len(lip))[:15]]:
        rows.append([float(q) for q in (*skin.xyz[n]-[0., 0., .002], rng.uniform(-np.pi, np.pi),
                                        rng.uniform(.16, .36), 0., 0.)])
    return rows


def moss(skin):
    """Damp keeps longest towards the north, over the eaves and in the lee of
    the ridge. There the straw is green, and rain has drawn dark lines in it."""
    u, w = skin.u, abs(skin.w)
    north, low = ramp(u, 2.6, -4.8), ramp(w, 1.5, 2.8)
    lee = ramp(skin.w, -.2, .8)
    patches = noise(.95*u, 1.15*skin.w, 151)+.55*noise(2.7*u, 3.*skin.w, 152)+.35*noise(9.*u, 8.*skin.w, 153)
    share = ramp(patches+.80*north+.30*lee+.34*low-.02*u-.14*ramp(skin.w, .2, -.6)*(1.-north), .72, 1.25)
    lines = noise(7.3*u, .55*skin.w, 154)+.5*noise(17.*u, .8*skin.w, 155)
    rain = ramp(lines, .10, .75)*(.30+.45*low+.25*north)
    skin.v[:, 8:11] *= mix([1., 1., 1.], [.52, .50, .50], .8*rain)
    skin.v[:, 8:11] *= mix([1., 1., 1.], [.84, .88, .90], north)
    skin.paint(MOSS*(1.+.35*patches)[:, None], .88*ramp(share, 0., .7))
    skin.matt(share)
    return share


def mounds():
    """Mats of moss a hand wide, with a few cushions on them."""
    groups = []
    for k, name in enumerate(MOUNDS):
        g, rng = Group(name, EARTH), np.random.default_rng(160+k)
        a = TAU*np.arange(46)/46.
        s = np.array([1.06, 1., .93, .84, .73, .61, .48, .34, .19, .05])[:, None]
        reach = .092*(1.+.30*noise(1.3*cos(a)+9., 1.3*sin(a), 161+k)+.16*noise(3.7*cos(a), 3.7*sin(a), 162+k))
        x, y = s*reach*cos(a), s*reach*sin(a)
        bumps = noise(31.*x, 31.*y, 163+k)+.6*noise(83.*x, 83.*y, 164+k)
        z = .012*np.clip(1.-s**2.6, 0., 1.)*(1.+.25*bumps)+.0045*bumps*ramp(s, 1., .8)-.012*ramp(s, .92, 1.06)
        shade = np.clip(.75+.45*bumps, .25, 2.)
        tint = mix(MOSS, [.120, .095, .046], ramp(noise(17.*x, 17.*y, 165+k), .25, .8))
        g.grid(np.stack((x, y, z), axis=-1), colour(tint, shade), .010, .95, around=True, caps=True)
        a = TAU*np.arange(10)/10.
        for j in range(14):
            r, way, far = rng.uniform(.007, .019), rng.uniform(0., TAU), .085*rng.random()**.6
            rows = np.array([(1.02, -.5), (1., .02), (.82, .30), (.50, .46), (.16, .52)])*r
            wave = 1.+.12*sin(2.*a+j)+.09*cos(3.*a+2.*j)
            low = .008*np.clip(1.-(far/.092)**2.6, 0., 1.)
            xyz = np.stack([np.stack((far*cos(way)+q*wave*cos(a), far*sin(way)+q*wave*sin(a), 0.*a+low+h), axis=1)
                            for q, h in rows])
            tone = rng.uniform(.6, 1.15)*np.linspace(.6, 1.25, 5)[:, None]
            g.grid(xyz, colour(MOSS, np.broadcast_to(tone, xyz.shape[:2])), .010, .95, around=True, caps=True)
        groups.append(g)
    return groups


def grow(skins, rng):
    """Rows for the cushions: on top of the straw where it is greenest, close
    together in the middle of a patch and single at its edge."""
    step, rows = .085, {}
    for skin, share in skins:
        i, j = np.floor(skin.u/step).astype(int), np.floor(skin.w/step).astype(int)
        i, j = i-i.min()+1, j-j.min()+1
        top = np.full((i.max()+2, j.max()+2), -np.inf)
        np.maximum.at(top, (i, j), skin.xyz[:, 2])
        for n in np.flatnonzero((skin.xyz[:, 2] > top[i, j]-1e-9) & (share > .42)):
            a, b = i[n], j[n]
            along, across = (top[a+1, b]-top[a-1, b])/(2.*step), (top[a, b+1]-top[a, b-1])/(2.*step)
            if not np.isfinite(along+across) or np.hypot(along, across) > 1.7:
                continue
            slope = along*plan.SOUTH+across*plan.EAST
            for _ in range(rng.poisson(2.1*ramp(share[n], .42, 1.))):
                off = rng.normal(0., .042, 2)
                p = skin.xyz[n]+[*off, off @ slope-.004]
                row = (*p, rng.uniform(-np.pi, np.pi), rng.uniform(.24, .74), *slope)
                rows.setdefault(MOUNDS[rng.integers(3)], []).append([float(q) for q in row])
    return rows


def mark(land, v, faces, parts, leaves):
    """Go over all parts. Returns where the cushions of moss are."""
    first, roofs, lip = 0, [], []
    for part in parts:
        tri = faces[first:first+part['triangles']]
        first += part['triangles']
        name = part['name']
        thatch = name.startswith('Stable') and name.split(' | ')[1] in THATCH
        rub = name.split(' | ')[1] in ('tie rail', 'gate posts and rails', 'door', 'Door and window linings',
                                       'Stall partitions', 'Mangers') or name == yard.LEAF
        if not (thatch or rub or name in SPLASHED):
            continue
        skin = Skin(land, v[tri.min():tri.max()+1])
        if thatch:
            share = moss(skin)
            if name.endswith('Laid straw'):
                roofs.append((skin, share))
        if rub:
            rubbed(name, skin, leaves)
        if name.endswith('hewn trough'):
            lip = trough(skin, land)
            # It stands on two stones, but horses paw the mud right before it.
            skin.up -= skin.up.min()-.04
        if name in SPLASHED:
            chalky = name.split(' | ')[1] in ('Course work', 'Daub and washes', 'Chalk core', 'mounting stone',
                                              'trough stones', 'stand of the haystack')
            splash(skin, SPLASHED[name], MUD if chalky or name.endswith('hewn trough') else DRIED)
    rows = grow(roofs, np.random.default_rng(170))
    rows[MOUNDS[0]] += lip
    return rows
