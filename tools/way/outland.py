"""The land of the village outside its hedge: open fields on the high ground, the dales
between them, and the ways that lead out.

Most lines follow the survey of 2002 (docs/history/place.md, "The land outside the hedge").
In the west, the north and beyond the eastern dale lie strips under the plough, up to where
the ground falls away. The way to the east crosses the floor of the dale and climbs a side
valley. Another comes from the south along the eastern crest, beside the high bank at the
end of the strips, and down past a place where chalk was dug. A hollow way climbs out of
Drue Dale to a field on its southern side. East of the stream a bank shuts in a wood.

All of it as far as the outer hedge is open to him. That one stands on a bank along the end
of the strips, along the edges of the dales and by the wood, and it has gates where the ways
go through. They are shut, for beasts graze within.

Here all that is one new ground. The prepared village has a smooth one there with colours
of fields on it, and it goes out of sight beneath. Along the ways and the hedges the cells
are half a metre wide, farther off they get larger. commons.py says what grows within the
hedge of the village."""
import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree

import harvest
import hem
import rubble
import weeds
from growth import faded, rank
from kit import unit
from weather import noise, smooth

STEP = .5
LOWER, UPPER = np.array([-476., -540.]), np.array([440., 430.])
NONE, PASTURE, SLOPE, STUBBLE, FALLOW, PLOUGHED, LEY, IDLE, WOOD, WET, TRACK, PIT = range(12)
NAMES = 'nothing', 'pasture', 'slope', 'stubble', 'fallow', 'ploughed', 'ley', 'idle', 'wood', 'wet', 'track', 'pit'
CORN = STUBBLE, FALLOW, PLOUGHED
STEEP = .235                     # from this fall on no plough goes
LIFT = .02
# How the map of soil and turf lies on the land of the village, for each metre east and north.
CHART = np.array([(.1302, -.0977), (.0977, .1302)])
FIRST = 1.2                      # so far outside the hedge the new ground begins
SUNK = 2.6                       # and from here on the old one lies beneath it
UNDER = 5.                       # so far out trees have the new ground under them

# Of the common fields one lay fallow each year. The flock was folded on it, dung was carted
# out, and from September it was ploughed for the winter corn. That is the one in the north.
# The others have borne corn. Holdings without a tenant show as idle strips.
# The furlongs: a name, their outline, which way the ridges run in degrees from the east, the
# width of a strip, how far it bends like an S, and what lies on the strips in turn.
FURLONGS = (
    ('West field', ((-187., 74.), (-222., 78.), (-246., 50.), (-262., 20.), (-290., 12.), (-372., 24.), (-372., -372.), (-262., -344.), (-214., -312.), (-172., -286.), (-176., -200.), (-180., -60.)), 91., 7.6, 5.,
     (STUBBLE, STUBBLE, STUBBLE, LEY, STUBBLE, STUBBLE, STUBBLE, STUBBLE, STUBBLE, IDLE)),
    ('Far west field', ((-376., 24.), (-480., 26.), (-480., -378.), (-376., -374.)), 88., 8.4, 6., (STUBBLE, STUBBLE, STUBBLE, LEY, STUBBLE, STUBBLE)),
    ('North field', ((-176., 156.), (-196., 306.), (-60., 312.), (60., 310.), (152., 306.), (166., 250.), (168., 186.), (150., 158.), (60., 162.), (-60., 162.)), 3., 7.2, 5.,
     (FALLOW, PLOUGHED, FALLOW, FALLOW, PLOUGHED, FALLOW, LEY, FALLOW, PLOUGHED, FALLOW, FALLOW)),
    ('Far north field', ((-200., 318.), (-190., 432.), (110., 432.), (150., 400.), (156., 318.), (0., 320.)), 95., 8., 5., (FALLOW, FALLOW, IDLE, FALLOW, PLOUGHED, FALLOW)),
    ('Field of the north-west', ((-214., 150.), (-216., 432.), (-480., 432.), (-480., 110.), (-330., 96.), (-262., 122.)), 78., 8., 7., (IDLE, IDLE, LEY, FALLOW, IDLE, LEY, LEY)),
    ('Field on the eastern crest', ((44., -544.), (56., -440.), (52., -330.), (74., -262.), (112., -206.), (184., -176.), (262., -214.), (214., -262.), (120., -330.), (92., -430.), (120., -544.)), 47., 7.8, 4.,
     (STUBBLE, STUBBLE, STUBBLE, LEY, STUBBLE, STUBBLE, IDLE, STUBBLE)),
    ('Second field on the crest', ((268., -218.), (322., -292.), (356., -400.), (420., -544.), (126., -544.), (98., -430.), (126., -334.), (220., -266.)), 131., 8.2, 6., (STUBBLE, STUBBLE, LEY, IDLE, STUBBLE, STUBBLE, STUBBLE)),
    ('Field beyond the eastern dale', ((352., 92.), (444., 96.), (444., 432.), (404., 432.), (398., 300.), (392., 200.)), 4., 8., 5., (STUBBLE, LEY, STUBBLE, STUBBLE, IDLE, STUBBLE)),
    ('Field above the way east', ((320., 30.), (444., 34.), (444., -220.), (400., -200.), (352., -110.), (316., -20.)), 12., 8., 5., (FALLOW, PLOUGHED, FALLOW, FALLOW, IDLE)),
    ('Field above Drue Dale', ((-182., -452.), (-172., -544.), (-420., -544.), (-420., -520.), (-300., -474.)), 84., 7.4, 3., (STUBBLE, LEY, STUBBLE, STUBBLE, IDLE)),
)
# The ways: a name, half their width, how deep they are worn, how much of them is bare, and their line.
WAYS = (
    ('way to the east', 1.9, .22, .95, ((190.2, 84.), (201., 84.), (216., 82.), (232., 76.), (246., 71.), (258., 68.), (276., 66.), (300., 67.), (326., 68.), (356., 67.), (392., 64.), (440., 60.))),
    ('way to the north', 1.8, .18, .90, ((6.2, 157.6), (6.6, 176.), (4., 204.), (0., 240.), (-3., 276.), (-8., 312.), (-16., 352.), (-26., 392.), (-34., 430.))),
    ('way to the north field', 1.2, .08, .55, ((-94.6, 151.), (-96., 166.), (-99., 200.), (-104., 250.), (-110., 306.), (-116., 340.))),
    ('field way', 1.5, .14, .75, ((-192.4, 58.), (-203., 57.), (-217., 44.), (-226., 18.), (-229., -30.), (-231., -90.), (-229., -150.), (-226., -210.), (-219., -262.), (-212., -300.), (-204., -330.), (-190., -362.), (-178., -386.))),
    ('hollow way out of Drue Dale', 1.6, 1.1, .85, ((-178., -386.), (-190., -402.), (-206., -416.), (-226., -432.), (-240., -452.), (-250., -482.), (-256., -540.))),
    ('way along the crest', 1.7, .25, .80, ((38., -544.), (46., -480.), (47., -430.), (43., -390.), (38., -362.))),
    ('hollow way down to the pond', 1.7, 1.2, .90, ((38., -362.), (31., -346.), (20., -338.), (8., -342.), (-2., -354.), (-10., -372.), (-18., -390.), (-26., -404.))),
    ('path along the stream', .8, .07, .60, ((216., 82.), (228., 110.), (236., 150.), (246., 200.), (254., 250.), (262., 310.), (266., 370.), (262., 430.))),
    ('path to the spring field', .7, .06, .50, ((232., 76.), (236., 40.), (240., 6.), (254., -30.), (282., -62.), (317., -110.), (332., -132.), (344., -150.))),
)
# Where chalk was dug: middle, half its length and depth into the slope, how deep, and the way in.
PITS = (((22., -366.), 15., 8., 3.2, (-1., .25)), ((-190.5, -338.), 9., 5.5, 2.2, (.5, -1.)))
STREAM = ((276., -200.), (268., -150.), (256., -96.), (262., -50.), (258., -6.), (254., 34.), (252., 70.), (256., 110.), (262., 156.), (268., 206.), (276., 262.), (281., 316.), (281., 370.), (274., 430.))
BROOK, DEEP, WATER = .62, .52, .20   # half the width of its bed, how deep that lies, and the water in it
LIP, SLOPES, ROOM = .18, .62, .85  # how far its water goes beyond that, how wide its banks are, and the ground of its own beyond them
FORD = (249., 70.)
# The bank round the wood on the eastern side of the dale.
GROVE = ((296., 118.), (302., 176.), (308., 236.), (312., 282.), (352., 290.), (358., 236.), (356., 176.), (348., 122.), (322., 108.))
# The outer hedge: from the southern hedge of the road to York round the western field and
# over Drue Dale to the pond, and from the other side of the pond along the eastern crest,
# over the way to the east and round the northern field back to the road.
BOUND = (((-297., 39.5), (-302., 34.), (-320., 29.), (-338., 25.), (-352., 14.), (-354., -30.), (-354., -120.), (-353., -220.), (-352., -310.), (-344., -362.), (-330., -384.), (-300., -400.), (-270., -420.), (-252., -440.),
          (-238., -449.), (-214., -446.), (-186., -436.), (-160., -424.), (-138., -404.), (-122., -384.), (-112., -360.), (-106., -335.), (-99., -308.)),
         ((-7., -289.), (-11., -310.), (-16., -338.), (-20., -362.), (-22., -380.), (-18., -390.), (-8., -398.), (6., -402.), (24., -405.), (45., -410.), (62., -412.), (80., -408.), (96., -392.), (110., -366.), (122., -338.),
          (146., -318.), (190., -286.), (222., -262.), (262., -216.), (282., -196.), (296., -176.), (306., -148.), (318., -112.), (325., -96.), (322., -70.), (318., -40.), (314., -8.), (314., 20.), (322., 36.), (344., 40.), (372., 44.),
          (393., 50.), (398., 64.), (398., 80.), (386., 92.), (360., 98.), (336., 104.), (312., 110.), (297., 114.), (291., 124.), (294., 150.), (297., 180.), (301., 215.), (305., 250.), (306., 284.), (298., 301.), (284., 312.),
          (262., 316.), (240., 318.), (205., 316.), (180., 312.), (160., 313.), (100., 315.), (40., 316.), (-8.5, 316.), (-60., 316.), (-112., 315.), (-160., 314.), (-197., 310.), (-205., 290.), (-207., 220.), (-206., 165.),
          (-203., 135.)))
SHUT = (-238., -449.), (-18., -390.), (45., -410.), (318., -112.), (398., 64.), (262., 316.), (-8.5, 316.), (-112., 315.)
# Between their ends lie the pond and the road.
POND, ROAD = (-60., -320.), (-240., 100.)
FIELD = (-360., -456.), (408., 326.)     # so far the game has heights for his feet
# Corn that is not cut yet, on parts of two strips of the western field: what it is, where its
# western edge runs, how many squares it is wide, and how far north each row of squares goes. Six
# reapers go down a strip beside each other, each a few steps behind the last one (R, see
# harvest.py), so its northern end is a stair. Wheat was reaped first and barley came last.
UNCUT = (('wheat', -214.3, (-19.0, -14.4, -10.4, -7.0, -4.2)), ('barley', -208.2, (-5.2, -4.9)))
SQUARE, SOUTH = 1.15, -53.
# The rick on the green, the middle of the heap beside it, and the ladder.
RICK, HEAP, LADDER = (17., 14.), (12.75, 13.6), (17.3, 10.5)
LAID = ((-212.6, -45.8), 2.6), ((-210.0, -30.5), 2.0)          # where wind and rain have laid it


def dice(*seeds):
    return np.random.default_rng([1369, 43, *seeds])


def inwards(line, x, y):
    """Metres from the edge of an outline, less than nothing outside of it. Its corners are
    as round as a plough team turns."""
    at, _, _ = hem.drawn(line, step=1.5)
    return hem.beside(at, x, y)*np.where(hem.inside(at, x, y), 1., -1.)


class Outland:
    """One grid over all of it. scene is the addition that gets the ground and what grows."""

    def __init__(self, scene, village, road):
        """village and road tell for points how far they are outside the hedge and the strip
        of the road, which have a ground of their own."""
        self.scene, self.land = scene, scene.land
        self.size = np.round((UPPER-LOWER)/STEP).astype(int)+1
        x, y = np.meshgrid(*(LOWER[k]+STEP*np.arange(self.size[k]) for k in (0, 1)), indexing='ij')
        self.x, self.y = x, y
        self.q = np.stack([x.ravel(), y.ravel()], 1)
        self.p = np.column_stack([self.q, 0.*self.q[:, 0]])
        self.road = road(x, y)
        self.out = np.minimum(village(x, y), self.road)
        # Where two of these lines meet the number leaps. What counts is how far the new ground
        # goes on, for the old one may go down only well within it.
        self.out = np.minimum(self.out, FIRST+STEP*ndimage.distance_transform_edt(self.out > FIRST))
        self.bounds = [hem.drawn(line, closed=False) for line in BOUND]
        self.rim = np.min([hem.beside(hem.drawn(line, closed=False, step=.5)[0], x, y) for line in BOUND], 0)
        self.within = hem.inside(np.array([*BOUND[0], POND, *BOUND[1], ROAD]), x, y)
        self.old = self.known(np.concatenate([self.land.old.at(q, some=True)[:, 2] for q in np.array_split(self.q, 60)]).reshape(x.shape))
        wide = ndimage.gaussian_filter(self.old, 9.)
        self.fall = np.hypot(*np.gradient(ndimage.gaussian_filter(self.old, 3.), STEP))
        self.wide = wide
        self.divide()

    @staticmethod
    def known(z):
        """Heights without the few points that lie just between two faces of the old ground."""
        none = ~np.isfinite(z)
        near = ndimage.distance_transform_edt(none, return_distances=False, return_indices=True)
        return z[tuple(near)].astype(float)

    # what the land is used for

    def divide(self):
        x, y = self.x, self.y
        broad = noise(self.p, 16., 701).reshape(self.size)-.5
        use = np.where(self.fall+.08*broad > STEEP, SLOPE, PASTURE)
        self.across, self.edge, self.turn = np.zeros(self.size), np.full(self.size, -99.), np.zeros(self.size)
        self.strip = np.full(self.size, -1)
        for n, (_, line, angle, wide, bend, crops) in enumerate(FURLONGS):
            line = np.array(line)
            lo, hi = line.min(0)-4., line.max(0)+4.
            i, j = (slice(*np.clip([int((a-c)/STEP), int((b-c)/STEP)+1], 0, m)) for a, b, c, m in zip(lo, hi, LOWER, self.size))
            u, v = x[i, j], y[i, j]
            into = inwards(line, u, v)+1.6*broad[i, j]
            t = np.radians(angle)
            mid = line.mean(0)
            along, off = (u-mid[0])*np.cos(t)+(v-mid[1])*np.sin(t), -(u-mid[0])*np.sin(t)+(v-mid[1])*np.cos(t)
            half = max(.5*np.ptp(line@[np.cos(t), np.sin(t)]), 40.)
            # Eight oxen begin to turn long before the end of the ridge.
            off = off+bend*np.sin(np.clip(along/half, -1., 1.)*np.pi*.5)*np.clip(abs(along/half), 0., 1.)
            k = np.floor(off/wide).astype(int)
            own = np.array(crops)[(k*7+n) % len(crops)] if len(crops) % 7 else np.array(crops)[(k*3+n) % len(crops)]
            on = (into > 0.) & (self.fall[i, j] < STEEP+.03) & (self.out[i, j] > 1.)
            # The end of the strips, where the team turns, is a ridge of its own under grass.
            head = on & (half-abs(along) < 5.5) | on & (into < 3.4)
            for grid, value in ((use, np.where(head, LEY, own)), (self.across, off % wide), (self.edge, into), (self.strip, 1000*n+k % 1000)):
                grid[i, j] = np.where(on, value, grid[i, j])
            self.turn[i, j] = np.where(on, t, self.turn[i, j])
            grass = on & ~head & (np.minimum(off % wide, wide-off % wide) < .45) & (noise(np.column_stack([u.ravel(), v.ravel(), 0.*u.ravel()]), 19., 702).reshape(u.shape) > .42)
            use[i, j] = np.where(grass, LEY, use[i, j])
        self.width = np.zeros(self.size)
        for n, f in enumerate(FURLONGS):
            self.width[self.strip//1000 == n] = f[3]
        self.stream, self.flows, _ = hem.drawn(STREAM, closed=False, step=.5)
        self.brook, self.along = (v.reshape(x.shape) for v in cKDTree(self.stream).query(self.q))
        use[(self.brook < 4.5+9.*np.clip(broad+.25, 0., 1.)) & (self.fall < .3)] = WET
        self.wood = inwards(GROVE, x, y)
        use[(self.wood > 1.) & np.isin(use, (PASTURE, SLOPE))] = WOOD
        self.pits()
        # The ways: how far from the middle of the nearest, and what that is like.
        self.way, self.half, self.deep, self.worn = np.full(self.size, 99.), np.ones(self.size), np.zeros(self.size), np.zeros(self.size)
        for _, half, deep, bare, line in WAYS:
            at, _, _ = hem.drawn(line, closed=False, step=1.)
            lo, hi = at.min(0)-16., at.max(0)+16.
            i, j = (slice(*np.clip([int((a-c)/STEP), int((b-c)/STEP)+1], 0, m)) for a, b, c, m in zip(lo, hi, LOWER, self.size))
            far = hem.beside(at, x[i, j], y[i, j])
            near = far < self.way[i, j]
            for grid, value in ((self.way, far), (self.half, half), (self.deep, deep), (self.worn, bare)):
                grid[i, j] = np.where(near, value, grid[i, j])
        use[(self.way < self.half) & (use > NONE)] = TRACK
        use[(self.rim < 1.5) & np.isin(use, (*CORN, TRACK))] = LEY
        use[self.out < FIRST] = NONE
        self.use = use
        self.crop = self.uncut()
        self.shut = np.min([np.hypot(x-a, y-b) for a, b in SHUT], 0)

    def pits(self):
        """How deep the ground was dug out, and how much of a white face shows."""
        self.dug, self.face = np.zeros(self.size), np.zeros(self.size)
        for (cx, cy), long, deep, down, way in PITS:
            way = np.array(way)/np.hypot(*way)
            u, v = (self.x-cx)*-way[1]+(self.y-cy)*way[0], (self.x-cx)*way[0]+(self.y-cy)*way[1]
            wild, fine = noise(self.p, 4.2, 703).reshape(self.size)-.5, noise(self.p, 1.25, 704).reshape(self.size)-.5
            # A floor that is nearly level, open towards the way in, and a ragged face behind.
            r = np.sqrt((u/long)**2+(np.minimum(v, 0.)/deep)**2)+.34*wild+.20*fine
            inside = smooth((1.-r)/.085)*smooth((deep*1.7-v)/(.9*deep))
            # Its floor has steps where they left off, and heaps of what was no use.
            floor = np.clip(.62-.5*v/deep, .1, 1.)+.16*np.round(2.*wild)+.14*fine-.16*smooth((noise(self.p, 2.6, 705).reshape(self.size)-.63)/.12)
            self.dug = np.maximum(self.dug, inside*down*np.clip(floor, .05, 1.1))
            self.face = np.maximum(self.face, np.exp(-((r-.98)/.13)**2)*(v < .45*deep))

    # the ground

    def ground(self):
        p, use = self.p, self.use
        few, mid, fine = (noise(p, s, k).reshape(self.size)-.5 for s, k in ((2.4, 711), (1.05, 712), (9., 713)))
        some = lambda *kinds: np.isin(use, kinds)
        corn = smooth(np.clip(self.edge, 0., 9.)/5.)
        base = self.old+(self.wide-self.old)*corn
        # Two ridges to a strip, highest in their middle, as the plough throws the earth inwards.
        ridge = .5-.5*np.cos(2.*np.pi*self.across/np.maximum(self.width, 1.))
        high = corn*(.38*ridge-.08+.05*few+.035*mid)*(self.width > 0.)
        # Where the team turned earth has piled up along the ends.
        high += .20*np.exp(-((self.edge-1.9)/1.5)**2)*(self.edge > -2.)
        grass = some(PASTURE, SLOPE, LEY, IDLE, WOOD, WET)
        dome = smooth((noise(p, 1.35, 714).reshape(self.size)-.60)/.16)*smooth((noise(p, 13., 715).reshape(self.size)-.36)/.2)
        high += np.where(grass, .05+.10*few+.05*mid, 0.)+np.where(some(SLOPE), .15*dome, 0.)
        # On steep turf beasts walk along the slope, one step above the other.
        step = self.old/.62+1.3*(noise(p, 7., 716).reshape(self.size)-.5)
        some_ = smooth((self.fall-.27)/.14)*smooth((noise(p, 14., 717).reshape(self.size)-.34)/.2)
        saw = step-np.floor(step)
        tread = some_*smooth((saw-.45)/.2)*smooth((1.-saw)/.12)
        high += .30*some_*(smooth((saw-.38)/.62)-saw)
        # The bank round the wood, and the lynchet at the end of the eastern field.
        high += .85*np.exp(-(self.wood/1.15)**2)-.45*np.exp(-((self.wood+2.3)/.9)**2)
        high += np.exp(-(self.rim/.80)**2)*np.clip(.34+.4*few+.2*mid, .12, .6)*smooth((self.shut-2.2)/2.)
        self.lynchet(high)
        # Ways are worn in, and the deeper they are the wider their sides.
        side = np.maximum(self.way-self.half*(1.+.35*few), 0.)
        hollow = self.deep*np.clip(1.-side/(.6+1.7*self.deep), 0., 1.)**1.25*np.clip(1.+1.1*fine, .55, 1.4)
        rut = np.exp(-((abs(self.way-.74)-.0)/.17)**2)*(self.half > 1.3)
        high -= hollow+.055*rut
        high -= self.dug
        ease = smooth((self.out-FIRST)/9.)
        self.z = self.old+LIFT+(base-self.old+high)*ease
        self.bed(few, mid, ease)
        self.colours(few, mid, fine, dome, tread, hollow, rut)

    def bed(self, few, mid, ease):
        """The brook has a bed of its own, which never goes up again on its way north."""
        c = ((self.stream-LOWER)/STEP).T
        floor = ndimage.gaussian_filter1d(ndimage.map_coordinates(self.old, c, order=1, mode='nearest'), 16., mode='nearest')
        self.level = np.minimum.accumulate(floor)
        half = BROOK+.45*(noise(np.column_stack([self.stream, 0.*c[0]]), 7., 733)-.5)
        # Where the way goes through it is wide and shallow, and nobody would drive over a bank.
        self.ford = np.exp(-(self.at(self.way, *self.stream.T)/3.4)**2)
        self.half_brook, self.deep_brook = half+.8*self.ford, DEEP-.10*self.ford
        # Nobody comes near enough to see its bed beyond the outer hedge.
        seen = (self.at(self.within, *self.stream.T) > 0) | (self.at(self.rim, *self.stream.T) < 14.)
        self.reach = np.where(seen, self.half_brook+LIP+.32+SLOPES+1.9*self.ford+ROOM, 0.)
        near = smooth((11.-self.brook)/8.)*ease
        self.z += (self.level[self.along]+LIFT-.10*smooth((4.5-self.brook)/3.5)+.05*mid-self.z)*near

    def shore(self):
        """Its bed and its banks are finer than the cells of the ground. They have a strip of
        their own, and the ground beneath goes out of sight."""
        self.base, self.run = self.z.copy(), cKDTree(self.stream)
        a, on = self.brook, self.brook < self.reach[self.along]
        self.z[on] = self.surface(self.x[on], self.y[on])[0]
        self.hid = np.where(a < self.reach[self.along]-.75, .18, 0.)

    def lie(self, grid, x, y):
        """A grid between its points, as the two faces of each cell run."""
        c = np.stack([(np.asarray(x)-LOWER[0])/STEP, (np.asarray(y)-LOWER[1])/STEP])
        i, j = np.clip(np.floor(c).astype(int), 0, (self.size-2)[:, None])
        u, v = c[0]-i, c[1]-j
        if grid.ndim > 2:
            u, v = u[:, None], v[:, None]
        o, p, q, d = grid[i, j], grid[i+1, j], grid[i, j+1], grid[i+1, j+1]
        return np.where(u >= v, o+u*(p-o)+v*(d-p), o+v*(q-o)+u*(d-q))

    def surface(self, x, y):
        """The ground by the stream: its height, how far from the middle it is, how high the water
        stands there and how far that goes. It is deepest in the middle and runs out thin."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        q = np.stack([x, y], 1)
        far, k = self.run.query(q, 2)
        # between the two points of its middle that are nearest
        a, b = self.stream[k[:, 0]], self.stream[k[:, 1]]
        t = np.clip(((q-a)*(b-a)).sum(1)/np.maximum(((b-a)**2).sum(1), 1e-9), 0., 1.)
        off = np.hypot(*(q-a-(b-a)*t[:, None]).T)
        of = lambda v: v[k[:, 0]]*(1.-t)+v[k[:, 1]]*t
        level, half, deep, ford, reach = (of(v) for v in (self.level, self.half_brook, self.deep_brook, self.ford, self.reach))
        p = np.column_stack([q, 0.*x])
        n = lambda size, seed: noise(p, size, seed)-.5
        stands = level+LIFT-deep+WATER
        wide = np.maximum(half+LIP+.42*n(3.1, 734)+.20*n(.9, 735), .3)
        base = self.lie(self.base, x, y)
        within = np.clip(1.-(off/wide)**2, 0., 1.)
        bed = stands-(WATER+.10*n(6.5, 736))*(1.-.35*ford)*within**1.2
        bank = stands+np.maximum(base-stands, .05)*smooth((off-wide)/(SLOPES+1.9*ford))
        # Level with the water it would shine through in spots, so it rises from the edge on.
        bank = np.maximum(bank, stands+.10*np.clip(off-wide, 0., .22))
        z = np.where(off < wide, bed, bank)
        # Gravel is never even, and turf hangs over the edge here and there.
        z = z+.024*n(.38, 737)*smooth((wide-.12-off)/.2)+.05*n(.7, 738)*smooth((off-wide-.12)/.2)*smooth((wide+SLOPES+.3-off)/.3)
        # At its rim the strip lies on the ground beside it.
        rest = smooth((off-reach+ROOM)/.3)
        return z+(base-z)*rest, off, stands, wide, reach

    def banks(self):
        """That strip as a mesh: pale flints and chalk under the water, washed earth at its edge,
        and turf from a hand above it on."""
        s = np.arange(0., len(self.stream)-1.001, .5)
        i, u = s.astype(int), (s % 1.)[:, None]
        at = ndimage.gaussian_filter1d(self.stream[i]*(1.-u)+self.stream[i+1]*u, 1.5, axis=0, mode='nearest')
        way = unit(np.gradient(at, axis=0))
        # close together where the water ends
        t = np.r_[-1., -.93, np.linspace(-.80, -.30, 13), np.linspace(-.22, .22, 5), np.linspace(.30, .80, 13), .93, 1.]
        reach = np.interp(s, np.arange(len(self.stream)), self.reach)
        p = (at[:, None]+np.stack([-way[:, 1], way[:, 0]], 1)[:, None]*(reach[:, None]*t)[..., None]).reshape(-1, 2)
        z, off, stands, wide, _ = self.surface(*p.T)
        e = .10
        dx, dy = ((self.surface(p[:, 0]+e*a, p[:, 1]+e*b)[0]-self.surface(p[:, 0]-e*a, p[:, 1]-e*b)[0])/(2.*e) for a, b in ((1., 0.), (0., 1.)))
        out = np.zeros((len(p), 16), 'f4')
        out[:, :2], out[:, 2], out[:, 3] = p, z+.012, .97
        rim = np.tile(abs(t) == 1., len(s))
        out[rim, 2] -= .05
        out[:, 4:7] = unit(np.column_stack([-dx, -dy, np.ones(len(p))]))
        q = np.column_stack([p, 0.*z])
        n = lambda size, seed: noise(q, size, seed)-.5
        above = z-stands
        turf = smooth((above-.045-.09*n(.55, 739)-.05*n(2.2, 740))/.075)
        # In slack water silt settles, but the thin edge is washed clean.
        silt = smooth((n(2.3, 741)+.35*n(.8, 742)-.13)/.10)*smooth((-above-.09)/.06)
        gravel = np.array([1.06, .985, .85])*np.exp(.55*n(.45, 743)+.35*n(3.7, 744))[:, None]
        gravel += (np.array([.50, .435, .335])-gravel)*(.75*silt)[:, None]
        # One sees the bed through little water, and there it is brightest. Wet earth beside it is darker.
        gravel *= (1.+.55*smooth((above+.13)/.09)*smooth((.004-above)/.006))[:, None]
        gravel *= (1.-.30*smooth((above-.001)/.008)*smooth((.05-above)/.03)*(1.-turf))[:, None]
        own = self.lie(self.share, *p.T)*turf
        out[:, 7] = np.where(turf > .5, .009, .016)
        out[:, 8:11] = np.clip(gravel+(self.lie(self.tone, *p.T)-gravel)*turf[:, None], .01, 1.7)
        out[:, 12:14] = out[:, :2]@CHART
        out[:, 15] = -1.-np.clip(own, 0., 1.)
        n, m = len(s), len(t)
        long = np.flatnonzero((reach[:-1] > 0.) & (reach[1:] > 0.))
        k = (long[:, None]*m+np.arange(m-1)).ravel()
        f = np.concatenate([np.stack([k, k+m+1, k+m], 1), np.stack([k, k+1, k+m+1], 1)])
        a, b, c = (out[f[:, j], :2].astype(float) for j in range(3))
        turn = (b-a)[:, 0]*(c-a)[:, 1]-(b-a)[:, 1]*(c-a)[:, 0] < 0.
        f[turn] = f[turn][:, ::-1]
        for count, own in enumerate(np.array_split(np.arange(len(f)), 6), 1):
            ids, g = np.unique(f[own], return_inverse=True)
            self.scene.soil.append((f'Ground | Wharram | brook {count:02}', out[ids], g.reshape(-1, 3)))
        self.treads()

    def treads(self, long=48.):
        """The same for his feet, on the points of the village's field."""
        pitch = .125
        for y0 in np.arange(FIELD[0][1], FIELD[1][1], long):
            k = (self.stream[:, 1] > y0-6.) & (self.stream[:, 1] < y0+long+6.)
            if not k.any():
                continue
            lo = np.array([np.floor(self.stream[k, 0].min()-6.), y0])
            hi = np.minimum([np.ceil(self.stream[k, 0].max()+6.), y0+long+pitch], FIELD[1])
            nx, ny = np.round((hi-lo)/pitch).astype(int)
            x, y = np.meshgrid(lo[0]+pitch*np.arange(nx), lo[1]+pitch*np.arange(ny))
            z, off, _, _, reach = self.surface(x.ravel(), y.ravel())
            self.scene.fields.append(dict(lower=lo.tolist(), shape=[int(nx), int(ny)], only=True, height_mm=np.rint(1000.*np.where(off < reach-.2, z+.012, -400.)).astype(int).tolist()))

    def water(self):
        """The water of the brook, a sheet that ends within its banks. tools/way/water.py says
        what stands in each corner."""
        import water
        pond, _ = self.scene.village.part(water.RIPPLES, whole=True)
        on = ((self.stream > LOWER+2.) & (self.stream < UPPER-2.)).all(1)
        at, way = self.stream[on], self.flows[on]
        level = (self.level-self.deep_brook+WATER)[on]
        t = np.linspace(-1., 1., 17)
        reach = (self.half_brook[on]+LIP+.46)[:, None]*t
        side = np.stack([-way[:, 1], way[:, 0]], 1)
        p = (at[:, None]+side[:, None]*reach[..., None]).reshape(-1, 2)
        ground = self.surface(*p.T)[0]
        z = np.repeat(level+LIFT, len(t))
        rim = np.tile(abs(t) == 1., len(at))
        z[rim] = np.minimum(z[rim], ground[rim]-.03)
        run = np.repeat(STEP*np.arange(len(at)), len(t))
        # It is quickest where it falls most, and is held back by its banks.
        fall = ndimage.gaussian_filter1d(np.maximum(-np.gradient(level, STEP), 0.), 6.)
        speed = np.clip(.30+9.*fall, .15, 1.2)[:, None]*(1.-.7*np.clip(abs(reach)/(self.half_brook[on][:, None]+.2), 0., 1.)**2)
        v = np.zeros((len(p), 16), '<f4')
        v[:, :2], v[:, 2] = p, z
        v[:, 3], v[:, 7] = np.clip(speed.ravel()/2.5, 0., 1.), (.30-np.clip(z-ground, 0., .3))/.40
        v[:, 8:11], v[:, 12:14], v[:, 15] = water.BROOK, np.stack([run, reach.ravel()], 1)/2.14, pond[0, 15]
        q = np.column_stack([p, z]).reshape(len(at), -1, 3)
        n = np.cross(np.gradient(q, axis=0), np.gradient(q, axis=1)).reshape(-1, 3)
        v[:, 4:7] = unit(n*np.where(n[:, 2:] < 0., -1., 1.))
        f = water.grid(len(at), len(t))
        a, b, c = (v[f[:, k], :3] for k in range(3))
        turn = np.cross(b-a, c-a)[:, 2] < 0.
        f[turn] = f[turn][:, ::-1]
        self.scene.waters.append(('Wharram | Brook', v, f))
        # Stones to step on beside the ford.
        k = int(np.hypot(*(self.stream-np.array(FORD)).T).argmin())
        d, o = self.flows[k], np.array([-self.flows[k][1], self.flows[k][0]])
        for i, off in enumerate(np.arange(-1.65, 1.7, .66)):
            q = self.stream[k]-d*4.2+o*off+dice(26, i).uniform(-.07, .07, 2)
            low = float(self.top([q[0]], [q[1]])[0][0])
            name = f'Stepping stone {i % 3+1:02}'
            self.set(name, lambda: rubble.make(name), q, (np.cos(1.9*i), np.sin(1.9*i)), 1.1, 0., float(self.level[k]+LIFT-self.deep_brook[k]+WATER)-low+.04)

    def lynchet(self, high):
        """The bank between the way along the crest and the strips: earth that ploughing has
        moved against the edge of the field for some hundred years."""
        n = next(k for k, f in enumerate(FURLONGS) if f[0] == 'Field on the eastern crest')
        near = (self.x < 80.) & (self.y < -300.) & ((self.strip//1000 == n) | (self.edge < 0.))
        into = inwards(FURLONGS[n][1], self.x[near], self.y[near])
        high[near] += 1.15*smooth((into+1.6)/2.6)*smooth((30.-into)/24.)

    def colours(self, few, mid, fine, dome, tread, hollow, rut):
        """What each corner looks like: a tone for the map of soil and turf, and how much turf."""
        p, use = self.p, self.use
        broad = noise(p, 30., 721).reshape(self.size)-.5
        lots = np.array([dice(7, k).normal(0., 1., 3) for k in range(400)])[(self.strip % 400)]*(self.strip >= 0)[..., None]
        tone = np.empty((*self.size, 3))
        share = np.ones(self.size)
        for kinds, colour, turf in (((NONE, PASTURE, WET), (.40, .385, .165), 1.), ((SLOPE,), (.47, .42, .205), 1.), ((LEY,), (.46, .415, .19), 1.), ((IDLE,), (.50, .43, .21), 1.), ((WOOD,), (.30, .275, .135), .62),
                                   ((STUBBLE,), (.88, .665, .36), .10), ((FALLOW,), (.45, .365, .235), .22), ((PLOUGHED,), (.40, .315, .235), .02), ((TRACK,), (.72, .62, .49), .0)):
            on = np.isin(use, kinds)
            tone[on], share[on] = colour, turf
        light = .30*broad+.26*fine+.34*few+.26*mid
        tone *= np.exp(light)[..., None]*np.exp(np.array([.15, .13, .10])*lots[..., :1]+np.array([.06, .05, .07])*lots[..., 1:2])
        straw = faded(self.q[:, 0], self.q[:, 1]).reshape(self.size)*np.isin(use, (PASTURE, SLOPE, LEY, IDLE))
        tone *= 1.+(np.array([1.42, 1.22, 1.18])-1.)*straw[..., None]
        dark = np.maximum.reduce([v.reshape(self.size)*w for v, w in zip(rank(self.q[:, 0], self.q[:, 1]), (1., .4, .4))])*(share > .7)
        tone *= 1.+(np.array([.66, .80, .70])-1.)*(.8*dark)[..., None]
        # Weeds green the fallow in some places, and the furrows stay moist.
        ridge = .5-.5*np.cos(2.*np.pi*self.across/np.maximum(self.width, 1.))
        moist = np.isin(use, CORN)*(1.-smooth(ridge/.35))
        tone *= 1.-.27*moist[..., None]
        share += .55*np.isin(use, (FALLOW,))*np.clip(few+.6*fine, -.4, .8)+.5*moist*np.isin(use, (STUBBLE, FALLOW))
        chalk = np.array([1.05, .98, .86])*np.exp(.35*mid+.3*few)[..., None]
        bare = np.clip(.42*tread*(mid > .0)+.3*smooth((dome-.75)/.2)*np.isin(use, (SLOPE,)), 0., .85)
        # The shoulder of a dale has the thinnest soil, and there the chalk shows.
        bare = np.maximum(bare, np.isin(use, (SLOPE,))*smooth((noise(p, 5., 722).reshape(self.size)+.3*mid+.2*few-.76)/.08)*.7)
        way = smooth((self.half*1.1+1.1*few+.7*mid-self.way)/.6)*self.worn*(1.+.5*mid)
        grass = np.exp(-(self.way/.42)**2)*(self.half > 1.4)*smooth((noise(p, 5., 723).reshape(self.size)-.32)/.12)
        bare = np.maximum(bare, np.clip(way*(1.-.8*grass), 0., 1.))
        bare = np.maximum(bare, np.clip(.8*smooth(hollow/.5)*(self.way < self.half+1.6*self.deep)*(mid > -.2), 0., 1.))
        bare = np.maximum(bare, np.clip(self.face+.8*smooth(self.dug/.5), 0., 1.))
        self.bare = ndimage.gaussian_filter(np.clip(bare, 0., 1.), .6)
        # Feet and wheels mix earth and dung into it, and only where it was dug is it white.
        clean = np.clip(self.face+smooth(self.dug/.5)+.5*smooth(hollow/.7), 0., 1.)[..., None]
        chalk = chalk*(np.array([.76, .70, .62])+(1.-np.array([.76, .70, .62]))*clean)
        tone += (chalk*(1.-.22*rut[..., None])-tone)*self.bare[..., None]
        share = np.clip(share, 0., 1.)*(1.-self.bare)
        soft = lambda v: ndimage.gaussian_filter(v, .8)
        self.tone = np.stack([soft(tone[..., k]) for k in range(3)], -1)*np.exp(.16*(noise(p, 1.05, 658)-.5)).reshape(*self.size, 1)
        self.share = soft(share)

    def corners(self, i, j, z, step):
        """The rows of some corners of the grid as the scene wants them."""
        out = np.zeros((len(i), 16), 'f4')
        out[:, 0], out[:, 1], out[:, 2], out[:, 3] = self.x[i, j], self.y[i, j], z, .97
        a, b = np.clip([i-step, i+step], 0, self.size[0]-1), np.clip([j-step, j+step], 0, self.size[1]-1)
        dx = (self.z[a[1], j]-self.z[a[0], j])/(STEP*(a[1]-a[0]))
        dy = (self.z[i, b[1]]-self.z[i, b[0]])/(STEP*(b[1]-b[0]))
        out[:, 4:7] = unit(np.column_stack([-dx, -dy, np.ones(len(i))]))
        out[:, 7] = np.where(self.bare[i, j] > .4, .016, .009)
        old = self.land.old.at(np.stack([out[:, 0]+.003, out[:, 1]+.002], 1).astype(float), some=True)
        old = np.where(np.isfinite(old), old, np.nanmean(old, 0))
        blend = smooth((self.out[i, j]-1.)/7.)[:, None]
        out[:, 8:11] = np.clip(old[:, 8:11]+(self.tone[i, j]-old[:, 8:11])*blend, .01, 1.7)
        out[:, 12:14] = out[:, :2]@CHART
        out[:, 15] = -1.-np.clip(-1.-old[:, 15]+(self.share[i, j]+1.+old[:, 15])*blend[:, 0], 0., 1.)
        return out

    def sheets(self, near):
        """The ground as a mesh. near says how far a point is from where somebody walks. Each
        square of 32 m has cells of one size and a hem all round, so that where two sizes
        meet nobody sees between them."""
        side = 32
        parts = {}
        for i0 in range(0, self.size[0]-1, side):
            for j0 in range(0, self.size[1]-1, side):
                i1, j1 = min(i0+side, self.size[0]-1), min(j0+side, self.size[1]-1)
                if (self.out[i0:i1+1, j0:j1+1] <= FIRST).all():
                    continue
                far = near[i0:i1+1:4, j0:j1+1:4].min()
                step = 1 if far < 7. else 2 if far < 60. else 4 if far < 180. else 8
                if step > 1 and ((self.out[i0:i1+1, j0:j1+1] <= FIRST) | (self.hid[i0:i1+1, j0:j1+1] > 0.)).any():
                    step = 1
                parts.setdefault(step, []).append((i0, i1, j0, j1))
        trod = self.z.copy()
        for step, blocks in sorted(parts.items()):
            low = ndimage.uniform_filter(self.z, step) if step > 2 else self.z-self.hid
            rows, faces, first = [], [], 0
            for i0, i1, j0, j1 in blocks:
                i, j = np.unique(np.r_[np.arange(i0, i1+1, step), i1]), np.unique(np.r_[np.arange(j0, j1+1, step), j1])
                a, b = (v.ravel() for v in np.meshgrid(i, j, indexing='ij'))
                n, m = len(i), len(j)
                keep = (self.out[a, b] > FIRST).reshape(n, m)
                if step > 1:
                    trod[i0:i1+1, j0:j1+1] = self.between(low[np.ix_(i, j)], i, j)
                row = self.corners(a, b, low[a, b], step)
                u, v = (w.ravel() for w in np.meshgrid(np.arange(n-1), np.arange(m-1), indexing='ij'))
                k = u*m+v
                full = (keep[:-1, :-1] & keep[1:, :-1] & keep[:-1, 1:] & keep[1:, 1:]).ravel()
                k = k[full]
                if not len(k):
                    continue
                f = [np.stack([k, k+m, k+m+1], 1), np.stack([k, k+m+1, k+1], 1)]
                # the hem
                ring = np.r_[np.arange(m), (np.arange(1, n)*m+m-1), ((n-1)*m+np.arange(m-2, -1, -1)), (np.arange(n-2, 0, -1)*m)]
                hem_ = row[ring].copy()
                hem_[:, 2] -= .10*step+.05
                r, on = len(ring), keep.ravel()[ring]
                c, d = np.arange(r), (np.arange(r)+1) % r
                good = on[c] & on[d]
                f += [np.stack([ring[c], ring[d], n*m+d], 1)[good], np.stack([ring[c], n*m+d, n*m+c], 1)[good]]
                f = np.concatenate(f)
                rows.append(np.concatenate([row, hem_]))
                faces.append(f+first)
                first += n*m+r
            row, f = np.concatenate(rows), np.concatenate(faces)
            # in pieces that lie together, so that the program has to look only at those near by
            for count, own in enumerate(np.array_split(np.arange(len(f)), max(1, len(f)//160000)), 1):
                ids, g = np.unique(f[own], return_inverse=True)
                self.scene.soil.append((f'Ground | Wharram | outer {STEP*step:g} {count:02}', row[ids], g.reshape(-1, 3)))
        self.z = trod
        print('outer ground', {f'{STEP*s:g} m': len(b) for s, b in sorted(parts.items())}, 'corners', sum(len(r) for n, r, _ in self.scene.soil if 'outer' in n))

    @staticmethod
    def between(z, i, j):
        """The heights of large cells at every point of the grid, as their two faces run."""
        a, b = np.arange(i[0], i[-1]+1), np.arange(j[0], j[-1]+1)
        k, m = (np.clip(np.searchsorted(v, w, 'right')-1, 0, len(v)-2) for v, w in ((i, a), (j, b)))
        u, v = ((a-i[k])/(i[k+1]-i[k]))[:, None], ((b-j[m])/(j[m+1]-j[m]))[None]
        at = lambda p, q: z[np.ix_(k+p, m+q)]
        o, x, y, d = at(0, 0), at(1, 0), at(0, 1), at(1, 1)
        return np.where(u >= v, o+u*(x-o)+v*(d-x), o+v*(y-o)+u*(d-y))

    def top(self, x, y):
        c = np.stack([(np.asarray(x)-LOWER[0])/STEP, (np.asarray(y)-LOWER[1])/STEP])
        at = lambda a, b: ndimage.map_coordinates(self.z, [c[0]+a, c[1]+b], order=1, mode='nearest')
        out = at(0, 0), (at(1, 0)-at(-1, 0))/(2*STEP), (at(0, 1)-at(0, -1))/(2*STEP)
        wet = np.flatnonzero(self.at(self.brook, x, y) < 7.)
        if len(wet):
            x, y, e = np.asarray(x, float)[wet], np.asarray(y, float)[wet], .15
            fine = lambda a, b: self.surface(x+a*e, y+b*e)[0]+.012
            for old, new in zip(out, (fine(0, 0), (fine(1, 0)-fine(-1, 0))/(2*e), (fine(0, 1)-fine(0, -1))/(2*e))):
                old[wet] = new
        return out

    def clear(self, x, y, room):
        """Where something can grow: not on a way or so far beside it, for there they walk and drive
        every day, and not in the stream."""
        k = self.at(self.along, x, y)
        return (self.at(self.way, x, y) > self.at(self.half, x, y)+room) & (self.at(self.brook, x, y) > self.half_brook[k]+LIP+.15+room) & (self.at(self.crop, x, y) < .6)

    def at(self, grid, x, y):
        c = np.clip(np.rint(np.stack([(np.asarray(x)-LOWER[0])/STEP, (np.asarray(y)-LOWER[1])/STEP])).astype(int), 0, (self.size-1)[:, None])
        return grid[c[0], c[1]]

    # what grows

    def points(self, apart, seed):
        lo, hi = LOWER+2., UPPER-2.
        x, y = np.meshgrid(np.arange(lo[0], hi[0], apart), np.arange(lo[1], hi[1], apart), indexing='ij')
        x = x+.5*apart*(np.arange(x.shape[1]) % 2)[None]
        off = dice(3, seed).uniform(-.38, .38, (2, *x.shape))*apart
        return (x+off[0]).ravel(), (y+off[1]).ravel()

    def put(self, name, x, y, turn=None, tilt=1., big=1.):
        if not len(x):
            return
        group, kind = name.split(' | ')
        _, count, *_, size = (weeds.KINDS if group == 'Weeds' else weeds.MATS)[kind]
        rng = dice(4, len(x), *map(ord, kind))
        z, dx, dy = self.top(x, y)
        turn = rng.uniform(0., 2.*np.pi, len(x)) if turn is None else turn
        rows = np.column_stack([x, y, z-.008, turn, big*rng.uniform(*size, len(x)), np.clip(tilt*dx, -1.2, 1.2), np.clip(tilt*dy, -1.2, 1.2)])
        which = rng.integers(count, size=len(x))
        for i in range(count):
            if (which == i).any():
                full = f'{name} {i+1:02}'
                self.scene.prototype(full, lambda: weeds.make(full)).extend(np.round(rows[which == i], 4).tolist())

    def turf(self, near):
        """Mats of grass and stubble, close together where one walks and thinner beyond."""
        for seed, (apart, big, lo, hi) in enumerate(((2.45, 1., -9., 34.), (3.1, 1.15, 34., 110.), (4.6, 1.5, 110., 230.), (7.5, 2.1, 230., 420.))):
            x, y = self.points(apart, seed)
            far = self.at(near, x, y)
            on = (far >= lo) & (far < hi) & (self.at(self.out, x, y) > 2.2) & (self.at(self.bare, x, y) < .45) & (self.at(self.dug, x, y) < .2) & self.clear(x, y, .85*big) & (self.at(self.brook, x, y) > 1.1+1.5*big)
            x, y = x[on], y[on]
            use = self.at(self.use, x, y)
            rng = dice(5, seed)
            pick = rng.random(len(x))
            q = np.column_stack([x, y, 0.*x])
            long = noise(q, 9., 661)+.35*noise(q, 26., 660)-.675
            rough = np.select([use == PASTURE, use == SLOPE, use == LEY, use == IDLE, use == WOOD, use == WET, use == FALLOW], [.20, .52, .42, .95, .55, .85, .22], 0.)
            green = np.isin(use, (PASTURE, SLOPE, LEY, IDLE, WOOD, WET)) | (use == FALLOW) & (rng.random(len(x)) < .34)
            tall = pick < rough+1.6*long*(rough > 0.)
            self.put('Sward | Rough', x[green & tall], y[green & tall], big=big)
            self.put('Sward | Short', x[green & ~tall], y[green & ~tall], big=big)
            pale = faded(x, y)
            on = np.isin(use, (SLOPE, LEY, IDLE, PASTURE)) & (rng.random(len(x)) < np.select([use == SLOPE, use == IDLE, use == LEY], [.42, .60, .30], .14)*(.45+1.3*pale))
            self.put('Sward | Straw', x[on], y[on], .4+rng.normal(0., .5, on.sum())+np.pi*(rng.random(on.sum()) < .5), big=big)
            # On the sides of the dales nobody mows, and beasts leave the old grass.
            on = np.isin(use, (SLOPE, IDLE)) & (rng.random(len(x)) < .55+.8*long)
            turn = rng.uniform(0., 2.*np.pi, on.sum())
            self.put('Sward | Rough', x[on]+.5*apart*np.cos(turn), y[on]+.5*apart*np.sin(turn), big=big)
            on = use == STUBBLE
            self.put('Sward | Stubble', x[on], y[on], self.at(self.turn, x[on], y[on]), big=min(big, 1.4))

    def weeds(self, near):
        """Thistles, docks, ragwort and nettles, each in its own company."""
        x, y = self.points(1.9, 11)
        far = self.at(near, x, y)
        rng = dice(6)
        on = (far < 90.) & (rng.random(len(x)) < np.interp(far, [10., 90.], [1., .35])) & (self.at(self.out, x, y) > 1.6) & (self.at(self.bare, x, y) < .4) & self.clear(x, y, .3)
        x, y = x[on], y[on]
        use = self.at(self.use, x, y)
        nettle, dock, thistle = rank(x, y)
        colony = dict(Nettle=nettle, Dock=dock, Thistle=thistle)
        left = np.ones(len(x), bool)
        for name, table in (('Thistle', {PASTURE: .03, SLOPE: .03, FALLOW: .16, STUBBLE: .03, IDLE: .06, LEY: .02}), ('Ragwort', {PASTURE: .012, SLOPE: .016, IDLE: .02}), ('Dock', {PASTURE: .015, FALLOW: .05, IDLE: .05, WET: .06}),
                            ('Nettle', {PASTURE: .012, IDLE: .09, WET: .05, WOOD: .08}), ('Mayweed', {FALLOW: .24, STUBBLE: .07}), ('Fat hen', {FALLOW: .16, STUBBLE: .04}), ('Clover', {PASTURE: .06, LEY: .06, SLOPE: .03}),
                            ('Mugwort', {IDLE: .04, LEY: .012}), ('Dung', {PASTURE: .008, FALLOW: .02, STUBBLE: .006})):
            share = np.zeros(PIT+1)
            for kind, v in table.items():
                share[kind] = v
            much = share[use]*((.45+4.5*colony[name]) if name in colony else 1.)
            on = left & (rng.random(len(x)) < much)
            left &= ~on
            self.put(f'Weeds | {name}', x[on], y[on], tilt=1. if name in ('Dung', 'Clover') else .2)

    def tufts(self, near):
        """Single tufts between the mats."""
        x, y = self.points(1.35, 12)
        far = self.at(near, x, y)
        rng = dice(8)
        use = self.at(self.use, x, y)
        on = (far < 40.) & (self.at(self.out, x, y) > 1.4) & (self.at(self.bare, x, y) < .5) & self.clear(x, y, .2) & (self.at(self.brook, x, y) > 1.75) & (rng.random(len(x)) < np.select([use == PLOUGHED, use == STUBBLE, use == FALLOW], [.03, .22, .6], .5)*np.interp(far, [0., 40.], [1., .5]))
        x, y = x[on], y[on]
        long = rng.random(len(x)) < np.clip(.24+1.6*(noise(np.column_stack([x, y, 0.*x]), 9., 661)-.5), .04, .75)
        self.put('Sward | Rough tuft', x[long], y[long])
        self.put('Sward | Short tuft', x[~long], y[~long])

    # what stands and lies there

    def set(self, name, make, at, along=(1., 0.), scale=1., lean=1., lift=0.):
        z, dx, dy = (float(v[0]) for v in self.top([at[0]], [at[1]]))
        self.scene.prototype('Wharram | '+name, make).append(
            [float(at[0]), float(at[1]), z+lift, float(np.arctan2(along[1], along[0])), float(scale), lean*float(np.clip(dx, -.8, .8)), lean*float(np.clip(dy, -.8, .8))])

    def lattice(self, n, run, apart, seed, loose=0.):
        """Points in rows along the ridges of a furlong: x, y, and how far along and across they are."""
        _, line, angle, wide, bend, _ = FURLONGS[n]
        line, t = np.array(line), np.radians(angle)
        mid = line.mean(0)
        d, side = np.array([np.cos(t), np.sin(t)]), np.array([-np.sin(t), np.cos(t)])
        long, half = max(.5*np.ptp(line@d), 40.), .5*np.ptp(line@side)+wide
        a, b = (v.ravel() for v in np.meshgrid(np.arange(-long-6., long+6., run), np.arange(np.floor(-half/wide)*wide, half, apart), indexing='ij'))
        off = dice(9, n, seed).uniform(-1., 1., (2, len(a)))*loose
        a, b = a+off[0], b+off[1]
        back = b-bend*np.sin(np.clip(a/long, -1., 1.)*np.pi*.5)*np.clip(abs(a/long), 0., 1.)
        q = mid+a[:, None]*d+back[:, None]*side
        inside = ((q > LOWER+3.) & (q < UPPER-3.)).all(1)
        q, a, b = q[inside], a[inside], b[inside]
        on = self.at(self.strip, *q.T)//1000 == n
        return q[on], a[on], b[on]

    def slices(self, near):
        """What the plough has turned: one slice of earth against the next."""
        count = 0
        for n in range(len(FURLONGS)):
            q, a, b = self.lattice(n, 2.9, 2.15, 1)
            t = np.radians(FURLONGS[n][2])
            on = (self.at(self.near, *q.T) < 170.) & (self.at(self.out, *q.T) > 3.) & (self.at(self.way, *q.T) > self.at(self.half, *q.T)+2.1)
            for u, v in ((0., 0.), (-1.35, -.75), (1.35, -.75), (1.35, .75), (-1.35, .75)):
                c = q+[u*np.cos(t)-v*np.sin(t), u*np.sin(t)+v*np.cos(t)]
                on &= self.at(self.use, *c.T) == PLOUGHED
            for p in q[on]:
                k = int(dice(10, *np.abs(np.round(p*10.)).astype(int)).integers(4))
                self.set(f'Ploughed {k+1}', lambda: ploughed(dice(11, k)), p, (np.cos(t), np.sin(t)), 1., 1., -.035)
                count += 1
        return count

    def sheaves(self, near):
        """Stooks in rows on some of the strips where the corn is cut and not yet carried. On
        a strip all of it is of one kind."""
        count = 0
        for n in range(len(FURLONGS)):
            wide = FURLONGS[n][3]
            q, a, b = self.lattice(n, 8.2, .5*wide, 2, .5)
            strip = self.at(self.strip, *q.T)
            on = (self.at(self.use, *q.T) == STUBBLE) & (self.at(near, *q.T) < 330.) & (self.at(self.edge, *q.T) > 7.) & (self.at(self.crop, *q.T) < -1.2)
            on &= np.array([dice(12, int(s)).random() < .30 for s in strip])
            on &= noise(np.column_stack([a, b, 0.*a]), 40., 731+n) > .44
            # In the south of the western field all is carried, and beasts are on the stubble.
            on &= (n > 0) | (q[:, 1] > -130.)
            t = np.radians(FURLONGS[n][2])
            for p, s in zip(q[on], strip[on]):
                g = dice(13, *np.abs(np.round(p*10.)).astype(int))
                self.stop(p, (np.cos(t), np.sin(t)), .55, .35)
                self.stook(p, t+g.normal(0., .12), 'barley' if dice(17, int(s)).random() < .36 else 'wheat', g)
                count += 1
        return count

    def stook(self, at, turn, crop, rng):
        """One of them, and what has fallen beside it."""
        k = int(rng.integers(harvest.LITTER))
        self.set(f'Stook {k+1}', lambda: harvest.lying(k), at, (np.cos(turn), np.sin(turn)))
        c, s = np.cos(turn), np.sin(turn)
        for i, x, y, way, big, lift in harvest.stook(rng, crop):
            self.set(harvest.named(crop, i), lambda: harvest.make(crop, i), (at[0]+c*x-s*y, at[1]+s*x+c*y), (np.cos(turn+way), np.sin(turn+way)), big, .8, lift)

    def rick(self):
        """One that is being built on the green, between the two ways: sheaves in rings on a
        bed of brushwood, a heap of others that a cart has left, and a ladder in the grass."""
        rng, (x, y), scene = dice(28), RICK, self.scene
        high = lambda a, b: float(scene.land.height(a, b))
        level = float(np.mean([high(x+1.7*np.cos(a), y+1.7*np.sin(a)) for a in np.arange(12)*np.pi/6.]))
        put = lambda name, make, a, b, z, turn, big=1., dx=0., dy=0.: scene.prototype('Wharram | '+name, make).append([float(v) for v in (a, b, z, turn, big, dx, dy)])
        for kind in ('Brushwood', 'Filling'):
            put(kind, lambda: harvest.pile(kind), x, y, level-.03, 0.)
        for k, a, b, z, turn, big in harvest.rick(rng):
            put(f'Lying sheaf {k+1}', lambda: harvest.lain(k), x+a, y+b, level-.03+z, turn, big)
        p, q = HEAP
        dx, dy = (float(v) for v in scene.land.slope(p, q, 1.2))
        for k, a, b, z, turn, big in harvest.heap(rng):
            put(f'Lying sheaf {k+1}', lambda: harvest.lain(k), p+a, q+b, high(p, q)+a*dx+b*dy+z-.02, turn, big, dx, dy)
        scene.laid('Ladder', lambda: harvest.pile('Ladder'), LADDER, (1., .10))
        for a, b in ((x-1.9, y+.6), (x-1.7, y-1.3), (x+.3, y-2.1), (x+1.9, y-.6), (x+1.2, y+1.9), (x-.8, y+2.1), (p+.9, q+1.3), (p-1.2, q+.4), (p+.4, q-1.8), (p-.7, q+1.9)):
            k = int(rng.integers(harvest.LITTER))
            put(f'Stook {k+1}', lambda: harvest.lying(k), a, b, high(a, b), rng.uniform(0., 6.28), rng.uniform(.8, 1.1), *(float(v) for v in scene.land.slope(a, b, .6)))
        for long, half in ((1.88, .78), (1.36, 1.36), (.78, 1.88)):
            scene.taken.append([np.array([x+u*long, y+v*half]) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        scene.taken.append([np.array([p+u*1.30, q+v*1.75]) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        ring = np.arange(16)*np.pi/8.
        scene.bare += [np.round(np.stack([x+1.8*np.cos(ring), y+1.8*np.sin(ring)], 1), 3).tolist(), [[p+u*1.2, q+v*1.6] for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]]

    # what is not cut yet

    @staticmethod
    def squares():
        """The squares of standing corn: its kind, the middle of each, and its column and row,
        with the first row at the southern end."""
        for crop, x0, ends in UNCUT:
            for i, end in enumerate(ends):
                for j in range(int(round((end-SOUTH)/SQUARE))):
                    yield crop, np.array([x0+(i+.5)*SQUARE, SOUTH+(j+.5)*SQUARE]), i, j

    def uncut(self):
        """How far each point lies within the corn that stands, less than nothing outside of it."""
        on = np.zeros(self.size, bool)
        for _, (x, y), _, _ in self.squares():
            i, j = (slice(*(np.rint((v+np.array([-.5, .5])*SQUARE-lo)/STEP).astype(int)+[0, 1])) for v, lo in zip((x, y), LOWER))
            on[i, j] = True
        near = [slice(*v) for v in ((max(np.nonzero(on.any(1-k))[0][0]-40, 0), np.nonzero(on.any(1-k))[0][-1]+41) for k in (0, 1))]
        out = np.full(self.size, -20.)
        own = on[tuple(near)]
        out[tuple(near)] = STEP*(ndimage.distance_transform_edt(own)-ndimage.distance_transform_edt(~own))
        return out

    def corn(self):
        """It stands so close that one sees nothing between the stalks. Those at its edge are
        made with care, the ones in its middle with less. Nobody walks into it."""
        cells = {(crop, i, j): p for crop, p, i, j in self.squares()}
        rim, count = [], 0
        for (crop, i, j), p in cells.items():
            g = dice(27, len(crop), i, j)
            sides = [((crop, i+a, j+b) not in cells, np.array([a, b], float)) for a, b in ((-1, 0), (1, 0), (0, -1), (0, 1))]
            # the furrow between the two kinds is no edge that anybody sees
            open_ = [d for bare, d in sides if bare and not (crop == 'wheat' and d[0] > 0. or crop == 'barley' and d[0] < 0.)]
            rim += [(p, d, g) for d in open_]
            forms = harvest.STANDING[crop]
            laid = crop == 'wheat' and any(np.hypot(*(p-at)) < wide for at, wide in LAID)
            fine = bool(open_) or crop == 'wheat' and i < 2
            k = int(g.choice([k for k, f in enumerate(forms) if f[1:] == ((True, True) if laid else (fine or crop == 'barley', False))]))
            # Gusts from the south-west have laid it over towards the north-east.
            turn = g.normal(.8, .22) if laid else .5*np.pi*g.integers(4)+g.normal(0., .05)
            name = f'{harvest.SWAYS} {harvest.number(crop, k):02}'
            x, y = p+g.normal(0., .035, 2)
            z, dx, dy = (float(v[0]) for v in self.top([x], [y]))
            self.scene.prototype(name, lambda: harvest.square(crop, k)).append([float(x), float(y), z, float(turn), float(g.uniform(.96, 1.07)), dx, dy])
            count += 1
        # Weeds stand where there is light, and the sickle has not come yet.
        for p, d, g in rim:
            for _ in range(g.poisson(1.1)):
                q = p+d*(.5*SQUARE+g.uniform(-.28, .16))+np.array([-d[1], d[0]])*g.uniform(-.55, .55)
                kind = str(g.choice(['Poppy', 'Corncockle', 'Mayweed', 'Thistle'], p=[.38, .30, .20, .12]))
                if kind in harvest.WEEDS:
                    k = int(g.integers(harvest.WEEDS[kind]))
                    self.set(f'{kind} {k+1}', lambda: harvest.weed(kind, k), q, (np.cos(7.*q[0]), np.sin(7.*q[0])), g.uniform(.85, 1.15), .2, -.008)
                else:
                    self.put(f'Weeds | {kind}', q[:1], q[1:], tilt=.2, big=.85)
        for crop, x0, ends in UNCUT:
            for i, end in enumerate(ends):
                a, b = x0+i*SQUARE+(.30 if i == 0 and crop == 'wheat' else 0.), x0+(i+1)*SQUARE-(.30 if i == len(ends)-1 and crop == 'barley' else 0.)
                self.stop((.5*(a+b), .5*(SOUTH+end)), (0., 1.), .5*(end-SOUTH)-.30, .5*(b-a)+.02)
        return count

    def fold(self, at, along, long=11, wide=7):
        """A fold of hurdles on the fallow, moved every few days, so that the flock dungs the
        whole strip in time. It is empty, and one of its sides stands open by day."""
        import street
        along = np.array(along)/np.hypot(*along)
        side, piece = np.array([-along[1], along[0]]), 1.85
        for k in range(long):
            for s in (-1., 1.):
                p = np.array(at)+along*piece*(k+.5-.5*long)+side*s*.5*wide*piece
                h = int(dice(15, k, int(s+2)).integers(2))
                self.set(f'Hurdle {h+1}', lambda: street.hurdle(self.scene.own('hurdle', h)), p, along, 1., .9, -.02)
                self.stop(p, along, .5*piece, .09)
        for k in range(wide):
            for s in (-1., 1.):
                if s > 0. and k == wide//2:
                    continue
                p = np.array(at)+side*piece*(k+.5-.5*wide)+along*s*.5*long*piece
                h = int(dice(16, k, int(s+2)).integers(2))
                self.set(f'Hurdle {h+1}', lambda: street.hurdle(self.scene.own('hurdle', h)), p, side, 1., .9, -.02)
                self.stop(p, side, .5*piece, .09)
        return along, side

    def tree(self, kind, p, scale, rng):
        thick = (.26 if kind in ('elm', 'oak', 'willow') else .16)*scale
        self.stop(p, (1., 0.), thick, thick)
        z = float(self.top([p[0]], [p[1]])[0][0])
        self.scene.trees.append(dict(species=kind, root=[round(float(p[0]), 3), round(float(p[1]), 3), round(z-.10, 3)], angle=round(float(rng.uniform(-3.14, 3.14)), 3), scale=round(float(scale), 3)))

    def trees(self):
        """Thorns on the sides of the dales, where no plough comes and beasts only bite what is
        young, willows by the water, some old trees, and the wood behind its bank."""
        rng, x, y = dice(18), self.x, self.y
        found = []
        use = lambda p: int(self.at(self.use, [p[0]], [p[1]])[0])
        free = lambda p, room: all(np.hypot(p[0]-q[0], p[1]-q[1]) > room for q in found) and self.at(self.way, [p[0]], [p[1]])[0] > 2.4 and self.at(self.brook, [p[0]], [p[1]])[0] > 1.5 and self.at(self.out, [p[0]], [p[1]])[0] > 4.
        n = 5600
        q = np.column_stack([rng.uniform(LOWER[0]+8., UPPER[0]-8., n), rng.uniform(LOWER[1]+8., UPPER[1]-8., n)])
        crowd = noise(np.column_stack([q, 0.*q[:, 0]]), 42., 741)
        for p, c in zip(q, crowd):
            if use(p) != SLOPE or rng.random() > np.clip(4.2*(c-.42), .03, .85) or not free(p, 3.2):
                continue
            found.append(p)
            kind = str(rng.choice(['thorn', 'sloe', 'thorn-open', 'thicket', 'elder', 'rowan', 'elm-young'], p=[.34, .20, .18, .10, .05, .07, .06]))
            self.tree(kind, p, rng.uniform(.62, 1.12), rng)
        thorns = len(found)
        line = hem.drawn(STREAM, closed=False, step=5.5)[0]
        for p in line:
            for _ in range(rng.poisson(.75)):
                r = p+rng.normal(0., 3.4, 2)
                if ((r > LOWER+4.) & (r < UPPER-4.)).all() and free(r, 2.6):
                    found.append(r)
                    self.tree(str(rng.choice(['sallow', 'willow', 'salix', 'hazel', 'elder'], p=[.46, .16, .18, .12, .08])), r, rng.uniform(.7, 1.1), rng)
        # The wood: stools of hazel cut in turns, and trees that were left to grow for timber.
        i, j = np.nonzero(self.wood > 2.)
        for k in rng.permutation(len(i))[:5200]:
            p = np.array([x[i[k], j[k]], y[i[k], j[k]]])+rng.uniform(-.2, .2, 2)
            tall = rng.random() < .16
            if not free(p, 4.6 if tall else 2.7):
                continue
            found.append(p)
            young = noise(np.array([[*p, 0.]]), 34., 742)[0] > .55
            self.tree(str(rng.choice(['oak', 'elm', 'rowan', 'elm-young'], p=[.34, .26, .14, .26])) if tall else 'hazel', p, rng.uniform(.85, 1.2) if tall else rng.uniform(.42, .62) if young else rng.uniform(.75, 1.1), rng)
        wood = len(found)-thorns
        # Old trees that mark a boundary or give shade to beasts.
        for (a, b), kind, scale in ((( -236., 66.), 'elm', 1.05), ((-354., -30.), 'oak', 1.1), ((-338., -300.), 'elm', .95), ((-120., 316.), 'oak', 1.), ((96., 322.), 'elm', 1.1), ((182., 232.), 'rowan', 1.), ((236., 118.), 'elm-young', 1.), ((226., 36.), 'oak', .95),
                                    ((64., -300.), 'elm', .9), ((44., -470.), 'oak', 1.), ((334., -70.), 'elm', 1.), ((402., 84.), 'elm', 1.), ((-196., -300.), 'rowan', 1.), ((-430., 60.), 'oak', 1.)):
            p = np.array([a, b])
            if free(p, 2.):
                found.append(p)
                self.tree(kind, p, scale, rng)
        # And those that the prepared village has there, on the new ground.
        kept = 0
        for t in self.land.site['plants']:
            p = np.array(t['root'][:2])
            if ((p > LOWER+5.) & (p < UPPER-5.)).all() and self.at(self.out, [p[0]], [p[1]])[0] > UNDER and free(p, 1.4) and use(p) not in CORN:
                found.append(p)
                self.scene.trees.append(dict(t, root=[*t['root'][:2], round(float(self.top([p[0]], [p[1]])[0][0])-.06, 3)]))
                kept += 1
        return dict(thorns=thorns, wood_and_water=wood, kept=kept)

    def dressed(self):
        """Folds, ricks, dung on the fallow, and loose chalk in the ways and pits."""
        import commons
        import garden
        count = {}
        spots = [((-60., 262.), (.1, 1.))]
        for at, along in spots:
            self.fold(at, along)
        for at, way in (((26., 170.), 0.), ((33.5, 172.5), 1.), ((-202.4, -12.), 2.), ((-202.8, -20.), .4), ((64., -286.), .8)):
            self.stop(at, (np.cos(way), np.sin(way)), 1.5, 1.5)
            self.set('Rick', lambda: garden.stack(dice(19)), at, (np.cos(way), np.sin(way)), dice(20, int(10*way)).uniform(.95, 1.15), .3)
        # Dung is carted out in heaps, a few steps from one to the next, before it is spread.
        heaps = 0
        for n in range(len(FURLONGS)):
            q, a, b = self.lattice(n, 7.4, .5*FURLONGS[n][3], 3, .7)
            strip = self.at(self.strip, *q.T)
            on = (self.at(self.use, *q.T) == FALLOW) & np.array([dice(21, int(s)).random() < .22 for s in strip]) & (self.at(self.edge, *q.T) > 6.) & (self.at(self.near, *q.T) < 260.)
            for p in q[on]:
                g = dice(22, *np.abs(np.round(p*10.)).astype(int))
                k = int(g.integers(3))
                self.stop(p, (1., 0.), .3, .3)
                self.set(f'Dung heap {k+1}', lambda: dung(dice(23, k)), p, (np.cos(k), np.sin(k)), g.uniform(.75, 1.15), .6, -.02)
                heaps += 1
        count['dung heaps'] = heaps
        # Loose chalk in the ways, and more of it where it was dug.
        rng = dice(24)
        i, j = np.nonzero((self.bare > .45) & (self.near < 150.) & (self.out > 1.5))
        k = np.flatnonzero(rng.random(len(i)) < np.where(self.dug[i, j] > .3, .75, .17))
        chips = 0
        for a, b in zip(i[k], j[k]):
            p = np.array([self.x[a, b], self.y[a, b]])+rng.uniform(-.25, .25, 2)
            deep = self.dug[a, b] > .3
            name = f'Chalk spill {int(rng.integers(4))+1:02}' if rng.random() < (.8 if deep else .2) else f'Track chalk {int(rng.integers(6))+1:02}'
            self.set(name, lambda: rubble.make(name), p, (np.cos(chips), np.sin(chips)), rng.uniform(1.2, 3.2) if deep else rng.uniform(.7, 1.3))
            chips += 1
        count['chips'] = chips
        return count

    def outline(self, least):
        """The outline of all that lies so far outside the hedge and the road and within the grid,
        with the land inside cut out along a slit."""
        import cv2
        on = (self.out > least)
        for a, b in ((0, 60), (1, 60)):
            on = np.moveaxis(on, a, 0)
            on[:b], on[-b:] = False, False
            on = np.moveaxis(on, 0, a)
        lines, tree = cv2.findContours(on.astype('u1'), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
        big = [k for k in range(len(lines)) if cv2.contourArea(lines[k]) > 400.]
        out = []
        simple = lambda k: cv2.approxPolyDP(lines[k], 1.2, True)[:, 0, ::-1].astype(float)
        for k in big:
            if tree[0][k][3] >= 0:
                continue
            line = simple(k)
            for h in big:
                if tree[0][h][3] == k:
                    hole = simple(h)
                    d = np.hypot(*(line[:, None]-hole[None]).transpose(2, 0, 1))
                    a, b = np.unravel_index(d.argmin(), d.shape)
                    line = np.concatenate([line[:a+1], np.roll(hole, -b, 0), hole[b:b+1], line[a:]])
            out.append(np.round(LOWER+STEP*line, 3).tolist())
        return out

    def stop(self, at, along, long, half):
        """Something in his way there, if he comes there at all."""
        if self.at(self.within, [at[0]], [at[1]])[0]:
            along = np.asarray(along, float)/np.hypot(*along)
            side = np.array([-along[1], along[0]])
            self.scene.taken.append([np.asarray(at, float)+u*long*along+v*half*side for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))])

    def close(self):
        """The outer hedge on its bank. Along the dales and by the wood thorns have grown up in
        it, along the strips it is mostly a dead one that is mended every year."""
        rng = dice(25)
        height = lambda p: float(self.top([p[0]], [p[1]])[0][0])
        for at, d, long in self.bounds:
            gates = [int(np.hypot(*(at-np.array(g)).T).argmin()) for g in SHUT if np.hypot(*(at-np.array(g)).T).min() < 4.]
            quick = noise(np.column_stack([at, 0.*at[:, 0]]), 60., 751)
            by = np.isin(self.at(self.use, *(at+4.*np.stack([-d[:, 1], d[:, 0]], 1)).T), CORN) | np.isin(self.at(self.use, *(at-4.*np.stack([-d[:, 1], d[:, 0]], 1)).T), CORN)
            for k, (p, way) in enumerate(zip(at, d)):
                gate = min((np.hypot(*(p-at[g])) for g in gates), default=99.)
                if gate > 2.6:
                    self.scene.hedge(p, way, long, half=hem.THICK, z=height(p)-.02)
                for _ in range(rng.poisson((.18 if by[k] else .55)+.5*max(quick[k]-.5, 0.) if gate > 4. else 0.)):
                    q = p+way*rng.uniform(-.9, .9)+np.array([-way[1], way[0]])*rng.normal(0., .5)
                    self.tree(str(rng.choice(['thorn', 'thorn-open', 'sloe', 'hazel', 'elder', 'thicket'], p=[.32, .16, .26, .11, .05, .10])), q, rng.uniform(.6, 1.05), rng)
                if gate > 7. and rng.random() < .022:
                    self.tree(str(rng.choice(['elm-young', 'rowan', 'elm', 'oak', 'elder-old'], p=[.34, .24, .18, .12, .12])), p+np.array([-way[1], way[0]])*rng.uniform(-2.5, 2.5), rng.uniform(.75, 1.1), rng)
            for g in gates:
                self.scene.gate(at[g], d[g], np.array([-d[g][1], d[g][0]]), z=height(at[g]), shut=True)
                for s in (-1., 1.):
                    p = at[g]+d[g]*s*2.85
                    self.scene.hedge(p, d[g], 1.9, half=.6, z=height(p)-.02)

    def feet(self):
        """The heights for his feet, and what is too steep to climb."""
        lo, hi = (np.rint((np.array(q)-LOWER)/STEP).astype(int) for q in FIELD)
        cut = slice(lo[0], hi[0]+1), slice(lo[1], hi[1]+1)
        site = self.land
        x, y = self.x[cut], self.y[cut]
        own = (x >= site.lower[0]) & (x <= site.upper[0]) & (y >= site.lower[1]) & (y <= site.upper[1])
        # The village keeps its own, and the lane those of its strip. Beyond the survey nobody
        # else says anything: a point left out there would be a pit that nobody sees.
        z = np.where((self.out[cut] < -.6) & own | self.scene.told(x, y), -400., self.z[cut])
        self.scene.wide = dict(lower=FIELD[0], shape=[int(n) for n in z.shape], step=int(round(STEP/.125)), only=True, height_mm=np.rint(1000.*z.T).astype(int).ravel().tolist())
        steep = np.hypot(*np.gradient(self.z, STEP)) > 1.15
        steep &= self.within & (self.dug > .3) & (self.out > 2.)
        for i, j in zip(*np.nonzero(steep)):
            self.scene.taken.append([np.array([self.x[i, j]+u*.25, self.y[i, j]+v*.25]) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))])

    def over(self):
        """Close to the hedge the old ground still lies below. None of its corners may come through."""
        v = self.land.old.v[:, :3].astype(float)
        c = (v[:, :2]-LOWER)/STEP
        on = ((c >= 1) & (c < self.size-2)).all(1)
        v, c = v[on], c[on]
        i, j = np.floor(c).astype(int).T
        close = (self.out[i, j] > .4) & (self.out[i, j] < SUNK+1.)
        v, c, i, j = v[close], c[close], i[close], j[close]
        a, b = c[:, 0]-i, c[:, 1]-j
        for _ in range(3):
            z = self.z
            low = v[:, 2]+.010-(z[i, j]*(1-a)*(1-b)+z[i+1, j]*a*(1-b)+z[i, j+1]*(1-a)*b+z[i+1, j+1]*a*b)
            bad = low > 0.
            if not bad.any():
                break
            for u in (0, 1):
                for w in (0, 1):
                    np.maximum.at(self.z, (i[bad]+u, j[bad]+w), self.z[i[bad]+u, j[bad]+w]+low[bad])

    def handed_on(self):
        """What the village has nowhere but out here keeps its places, on the new ground."""
        import together
        bare = together.Outlines(self.scene.bare)
        for name, rows in self.land.site['patches'].items():
            rows = np.array(rows, float)
            if (bare.hold(rows[:, :2]) | (self.at(self.road, *rows[:, :2].T) < 1.)).all():
                for r in rows[self.at(self.out, *rows[:, :2].T) > .5]:
                    z = float(self.top([r[0]], [r[1]])[0][0])
                    self.scene.lend(name, [*r[:2], z-.01, *r[3:]])

    def grow(self):
        """near says how far a point is from where somebody walks. He may go anywhere within
        the outer hedge, but mostly goes along the ways and the hedges."""
        walk = np.minimum.reduce([np.maximum(self.out, 0.), np.maximum(self.way-self.half, 0.), np.maximum(self.brook-1., 0.)])
        self.walk = np.where(self.within, np.minimum(walk, self.rim+5.), np.maximum(self.rim, .5*walk))
        near = self.near = np.where(self.within, np.minimum(self.walk+2., 26.), 26.+self.rim)
        self.ground()
        self.over()
        self.shore()
        self.scene.sunk += self.outline(SUNK)
        self.scene.bare += self.outline(2.)
        self.sheets(near)
        self.banks()
        self.feet()
        self.close()
        self.water()
        self.handed_on()
        said = self.dressed()
        said |= dict(slices=self.slices(near), stooks=self.sheaves(near), corn=self.corn(), rick=self.rick(), trees=self.trees())
        self.turf(near)
        self.weeds(near)
        self.tufts(self.walk)
        area = {NAMES[k]: round(float((self.use == k).sum()*STEP**2/1e4), 1) for k in range(1, PIT+1)}
        print('outer land, ha', area, said)


def dung(rng):
    """A small heap of dung from the yards with much straw in it."""
    import commons
    import kit
    mesh = commons.molehill(rng, wide=.50, high=.46, rings=9, around=26)
    for v in mesh.parts:
        v[:, 6:9] *= [.50, .46, .44]
    n = 60
    a, r = rng.uniform(0., 6.28, n), .55*np.sqrt(rng.random(n))
    c = np.column_stack([r*np.cos(a), r*np.sin(a), .46*np.exp(-(r/.34)**2)+.015])
    turn = rng.uniform(0., 6.28, n)
    d = np.column_stack([np.cos(turn), np.sin(turn), rng.normal(0., .3, n)])*rng.uniform(.04, .13, n)[:, None]
    kit.rods(mesh, c-d, c+d, .0026, kit.paint([.27, .205, .105], rng, n, .3, .05), 'straw', 3, .92)
    return mesh


def ploughed(rng, long=3.1, wide=2.35, slices=9):
    """Earth as the share leaves it: slices that lean on each other, broken into clods, with
    old stubble and a little chalk between them."""
    import kit
    mesh = kit.Mesh()
    n, per = 62, 5
    s = np.linspace(-.5*long, .5*long, n)
    form = np.array([[0., -.03], [.22, .075], [.52, .085], [.80, .035], [1., -.03]])       # one slice: across, and how high
    x, y, z = [], [], []
    for k in range(slices):
        y0 = -.5*wide+k*wide/slices
        for u, h in form[:per]:
            x.append(s)
            y.append(np.full(n, y0+u*wide/slices))
            z.append(np.full(n, h))
    x, y, z = (np.stack(v, 1) for v in (x, y, z))
    p = np.column_stack([x.ravel(), y.ravel(), 0.*x.ravel()])+rng.uniform(0., 50., 3)
    lump, crumb, grit = (noise(p, q, 761+k).reshape(x.shape)-.5 for k, q in enumerate((.31, .105, .052)))
    # A slice holds together for a foot or two and then falls apart.
    whole = smooth((noise(p*[1., 2.6, 1.], .38, 765).reshape(x.shape)-.30)/.16)
    y = y+.06*lump+.035*crumb
    z = z*(.35+.75*whole)+.050*lump+.060*crumb+.034*grit
    fade = smooth(np.minimum(.5*long-abs(x), .5*wide-abs(y))/.18)
    z = -.22+(z+.22)*fade
    q = np.stack([x, y, z], -1)
    n, m = x.shape
    i, j = (v.ravel() for v in np.meshgrid(np.arange(n-1), np.arange(m-1), indexing='ij'))
    k = i*m+j
    f = np.concatenate([np.stack([k, k+m, k+m+1], 1), np.stack([k, k+m+1, k+1], 1)])
    up = np.cross(np.gradient(q, axis=0), np.gradient(q, axis=1))
    up = unit(up.reshape(-1, 3))
    # as dark as the ploughed ground between the pieces, which has the same map
    tone = np.array([.106, .079, .047])*np.exp(.55*lump+.7*crumb+.5*grit+.35*(np.maximum(z, -.05)/.1-.3))[..., None]
    tone = tone+(np.array([.46, .42, .35])-tone)*(noise(p, .09, 763).reshape(x.shape) > .86)[..., None]*.6
    mesh.add(q.reshape(-1, 3), up, q[..., :2].reshape(-1, 2), tone.reshape(-1, 3), 'ground', f, .97)
    k = 46
    c = np.column_stack([rng.uniform(-.46*long, .46*long, k), rng.uniform(-.45*wide, .45*wide, k), rng.uniform(.05, .10, k)])
    turn = rng.uniform(0., 6.28, k)
    d = np.column_stack([np.cos(turn), np.sin(turn), rng.normal(0., .25, k)])*rng.uniform(.03, .09, k)[:, None]
    kit.rods(mesh, c-d, c+d, .0022, kit.paint([.30, .235, .125], rng, k, .24, .05), 'straw', 3, .92)
    return mesh
