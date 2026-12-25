"""What stands in the rooms of Wharram, as an annex to the finished village.

    python tools/city/village_rooms.py [OUT.json] [VILLAGE]

The parish church is in village_church.py. Here are the houses of those whom the
story names and the bay of the barn where the lord's men sleep. Walls, roofs and
the first few pieces, which people already use, are the village's. What is added
fits the household in assets/story/residents.json and what it is worth.
docs/history/rooms.md says what is evidence and what is a guess."""
import sys

import numpy as np

import annex
import furniture as made
import kit
import market
import street
import tackle
import village_church
import wares
from furniture import X, Y, board, leg, stain
from kit import UP, Mesh
from rooms import Room, buckler, hang_up, spear
from weather import noise, smooth


class House:
    """A house of the village as rooms.Room wants it. Its own axes: x along the
    given direction, y to the left of it, z from the floor up."""

    def __init__(self, site, title, seed, origin=(0., 0., 0.), along=(1., 0.)):
        self.site, self.title = site, title
        self.origin, self.along = np.array(origin, float), np.array(along, float)
        self.rng = np.random.default_rng([1368, *seed])
        self.mesh = Mesh()
        self.seats, self.shut, self.lamps = [], [], []

    def level(self, x, y):
        """The village keeps its floors flat."""
        return np.zeros(np.shape(x))

    def turned(self, d):
        d = np.asarray(d, float)
        return d[..., :1]*self.along+d[..., 1:2]*np.array([-self.along[1], self.along[0]])

    def there(self, p):
        return self.turned(p)+self.origin[:2]

    def close(self, name):
        """What has been made since the last call becomes a part of its own."""
        self.site.part(f'{self.title} | {name}', self.mesh.placed(self.origin, self.along))
        self.mesh = Mesh()

    def done(self):
        """Hand what blocks the floor, the seats and the lanterns to the annex."""
        for a, b in self.shut:
            self.site.block([self.there(p) for p in (a, (b[0], a[1]), b, (a[0], b[1]))])
        z = self.origin[2]
        for s in self.seats:
            s = dict(s, at=[*self.there(s['at']), s['at'][2]+z], front=self.turned(s['front']), feet=self.there(s['feet']),
                     sword=[self.there(p) for p in s['sword']])
            if 'bed' in s:
                b = s['bed']
                s['bed'] = dict(hips=[*self.there(b['hips']), b['hips'][2]+z], head=self.turned(b['head']), pillow=b['pillow']+z,
                                heels=[h+z for h in b['heels']])
            self.site.seats.append(s)
        for at, front in self.lamps:
            self.site.hang([*self.there(at), at[2]+z], self.turned(front))


def strewn(r, lower, upper, count, much, fresh=0., chaff=600):
    """Straw and rushes on a floor. much gives their share at points of it."""
    rng = r.rng
    p = np.stack([rng.uniform(lower[0], upper[0], count), rng.uniform(lower[1], upper[1], count)], 1)
    patch = noise(np.concatenate([p, np.zeros((count, 1))], 1)+rng.uniform(0., 90., 3), .6)
    p = p[rng.random(count) < much(p)*smooth((patch-.30)/.35)]
    wares.rushes(r.mesh, p, rng, r.h.level, fresh=fresh)
    p = np.stack([rng.uniform(lower[0], upper[0], chaff), rng.uniform(lower[1], upper[1], chaff)], 1)
    p = p[rng.random(chaff) < .25+much(p)]
    wares.chaff(r.mesh, np.concatenate([p, np.full((len(p), 1), .001)], 1), rng.uniform(.0018, .0046, len(p)),
                kit.paint([.26, .20, .11], rng, len(p), .3, .06), rng)


def leant(r, piece, foot, head):
    r.mesh.join(made.leaning(piece, [*foot, 0.], head))


def widow(site):
    """The house of Margaret Wedow, two oxgangs, with William, who came home from
    the war, and Cecily. She has bacon in the smoke and a good chest. The second
    ox is sold and the yoke hangs idle. William has a bed of boards behind the
    door, and Cecily lies with her mother."""
    h = House(site, "Margaret's house", (5, 5))
    # her fire by day, as docs/history/rooms.md has it for the inn's
    site.fires.append([-10.434, 15.522, .095, .28])
    r = Room(h, 'west-5', 0., "Margaret's house | William's bed")
    rng, m = h.rng, r.mesh
    south, north, west, east = 13.30, 17.70, -17.21, -4.29

    r.bed('bed-william', (-5.63, 13.80), (0., 1.), wide=.94, head=.50, foot=.37, cover=wares.DYES[4], state='slept', tone='grey')
    # the leaf of the open door and the bread board leave the sword this place
    h.seats[-1]['sword'] = [np.array([-6.30, 14.80]), np.array([-6.30, 15.60])]
    h.mesh.join(wares.righted(m))
    h.close("William's bed")
    r.mesh = m = Mesh()

    # what he brought home hangs over it: the bow without its string, the
    # arrows, a cloak that saw Castile, and his pack under the bed
    hang_up(r, made.pegs(rng, 1.02, 4, 'grey'), (-5.72, south), (0., 1.), 1.63,
            (wares.cloak(rng, .98, .38, wares.DYES[6], hood=True), None, wares.scrip(rng, (.13, .085, .05)), None))
    leant(r, tackle.bow(rng), (-4.50, 14.42), (-4.33, 14.53, 1.84))
    leant(r, tackle.arrows(rng, 9), (-4.46, 14.62), (-4.36, 14.72, .75))
    r.small(wares.bundle, (-5.28, 13.72), .15, 0., size=(.34, .24, .16), tone=(.26, .215, .145))
    r.small(wares.boots, (-6.36, 14.43), 2.6, high=.17)

    # the bench where they eat by the fire, and what Cecily left on it
    r.bench('bench', made.form(rng, 1.28, .41, .26, top='ash'), (-8.62, 15.98), (-1., 0.), .412, (-.32, .32), half=(.62, .10))
    r.small(tackle.spindle, (-8.60, 16.02), 1.2, .412)
    leant(r, tackle.distaff(rng), (-8.33, 16.95), (-8.42, 17.22, 1.0))

    # a shelf over the chest with what they eat from, no two of one make
    r.put(made.shelf(rng, 1.22, .21, 'elm'), (-10.86, north), (0., -1.), 1.36)
    x = -10.86+np.array([-.50, -.31, -.12, .06, .26, .47])+rng.normal(0., .012, 6)
    y = north-.115
    street.pot(m, np.array([x[0], y, 1.3605]), .072, rng, 'jug', 'buff')
    for k in range(3):
        market.bowl(m, np.array([x[1], y, 1.3605+.019*k]), rng, .080-.004*k)
    r.small(wares.cup, (x[2], y), 0., 1.3605, high=.085)
    r.small(wares.cup, (x[2]+.085, y+.01), 0., 1.3605, high=.072, kind='clay')
    r.small(wares.dish, (x[4]-.05, y), .6, 1.3605, r=.092)
    street.pot(m, np.array([x[5], y, 1.3605]), .070, rng, 'jar', 'grey')
    r.put(wares.herbs(rng, (.16, .13, .06), .26), (-10.10, north-.05), (0., -1.), 1.62)

    # the yoke of two on the west wall, over what is left of his plough gear
    r.put(tackle.yoke(rng), (west, 14.98), (1., 0.), 1.52)
    leant(r, tackle.flail(rng), (-16.98, 14.42), (-17.17, 14.36, 1.28))
    leant(r, tackle.spade(rng), (-16.96, 14.14), (-17.17, 14.20, 1.20))
    # an old chest of thin boards with meal in it, where the light is
    r.put(made.chest(rng, .86, .38, .40, 'boarded', 'grey'), (-13.52, south+.27), (0., 1.), half=(.44, .20))
    market.bowl(m, np.array([-13.74, south+.25, .402]), rng, .115)
    tackle.eggs(m, [-13.74, south+.25, .412], rng, 6, .085)
    r.small(wares.basin, (-13.32, south+.28), 0., .402, wide=.12, tone=[.20, .13, .08], water=False)

    # water by the door, wood by the wall, and what the geese gave
    r.small(tackle.pail, (-9.06, south+.42), .4)
    h.shut.append((np.array([-9.21, south+.27]), np.array([-8.91, south+.57])))
    r.put(made.billets(rng, .42, .84, .40), (-6.98, north-.27), (0., -1.), half=(.43, .22))
    leant(r, made.broom(rng, 1.22), (-6.43, 16.60), (-6.48, 17.66, 1.12))
    m.join(street.basket(rng, .27, .20).placed([-12.38, north-.34, 0.], (.8, .6)))
    tackle.down(m, [-12.38, north-.34, .225], rng, .175)
    h.shut.append((np.array([-12.58, north-.54]), np.array([-12.18, north-.14])))
    r.put(tackle.wing(rng), (-9.62, north), (0., -1.), 1.34)
    r.put(tackle.cross(rng), (-15.30, north), (0., -1.), 1.42)
    r.put(tackle.sickle(rng), (-13.35, north), (0., -1.), 1.58)

    # food in the smoke, off the ties and close to the walls
    tie = 2.255
    r.small(wares.flitch, (-8.60, 17.18), 1.4, tie, long=.52, wide=.25)
    r.small(wares.onions, (-8.60, 16.86), 0., tie, many=13)
    r.small(wares.herbs, (-12.90, 17.30), 0., tie, long=.30)
    r.small(wares.onions, (-12.90, 13.72), 0., tie, many=9)

    # one light, tallow, burnt to a stump
    r.small(wares.pricket, (-14.42, 14.18), 0., .815, high=.13, light=.035)
    stain(m, [-14.70, 14.10, .8145], .05, [.08, .05, .025], rng, .3)

    def much(p):
        near = np.minimum(np.minimum(p[:, 1]-south, north-p[:, 1]), np.minimum(p[:, 0]-west, east-p[:, 0]))
        far = np.hypot(p[:, 0]+10.6, p[:, 1]-15.7)
        return (.10+.62*np.exp(-near/.30))*smooth((far-.95)/.6)
    strewn(r, (west+.1, south+.08), (east-.1, north-.08), 1900, much, .06, 900)
    # ash trodden out of the hearth
    k = 150
    a, far = rng.uniform(0., 6.28, k), .74+np.abs(rng.normal(0., .24, k))
    p = np.stack([-10.58+far*np.cos(a), 15.70+.86*far*np.sin(a), np.full(k, .002)], 1)
    street.lumps(m, p, rng.uniform(.003, .009, k), np.where(rng.random((k, 1)) < .6, [.030, .026, .024], [.24, .225, .205]), rng, .55, 'plain')
    r.done()
    h.close('What they own')
    h.done()


def guard(site):
    """The south bay of the lord's barn, where Philip Spynk and Edmund Tuke sleep
    until the corn is threshed. They brought what a man carries. No fire comes
    near the sheaves, only a lantern of horn by the door. The third man whom the
    steward promised has not come, and his straw is still bound."""
    d = np.array([-.1094065, .9939971])
    h = House(site, "North Manor's guard", (30, 1), (-46.5305, 115.5583, 4.10), (d[1], -d[0]))
    r = Room(h, 'north-manor', 0., "North Manor's guard | What they brought")
    rng, m = h.rng, r.mesh
    west, east = -3.60, 3.80

    # heads to the wall. Philip lies next to the door and keeps his things in order
    for y, dye, state in ((3.70, wares.DYES[7], 'made'), (2.28, wares.DYES[0], 'slept')):
        x = east-.99
        r.put(tackle.straw_bed(rng, 1.92, .86, dye, state), (x, y), (0., 1.) if state == 'made' else (0., -1.))
        h.shut.append((np.array([x-.97, y-.44]), np.array([x+.97, y+.44])))
        if state == 'made':
            r.small(wares.bundle, (east-.24, y+.04), .5*np.pi, .15, size=(.46, .28, .17), tone=(.24, .20, .14))
        else:
            wares.pillow(m, [east-.30, y-.03, .19], [.17, .27, .07], [.38, .33, .24], rng, top=.27)
    # the straw of the third man
    for at, turn in (((2.86, .86, 0.), .10), ((2.80, .42, 0.), -.05)):
        m.join(tackle.truss(rng).placed(at, (np.cos(turn), np.sin(turn))))
    h.shut.append((np.array([2.15, .20]), np.array([3.55, 1.08])))
    r.small(wares.boots, (1.98, 2.92), 1.9, high=.21, tone=(.10, .062, .036))
    r.small(wares.hat, (3.52, 1.60), .4, 0., straw=True)

    # what they stand watch with, where a hand finds it in the dark
    leant(r, spear(rng, 2.06, 'spear'), (3.42, 4.52), (3.80, 4.46, 1.98))
    leant(r, spear(rng, 1.88, 'bill'), (3.36, 4.74), (3.80, 4.80, 1.80))
    r.put(tackle.perch(rng), (3.30, 5.45), (-1., 0.), half=(.62, .12))
    r.put(wares.towel(rng, .56, (.74, .66), .024), (3.30, 5.28), (-1., 0.), 1.552)
    # the cask with sand and oil in which they roll their mail to clean it
    m.join(street.cask(rng, .56, .225).placed([3.32, 6.02, 0.], (.8, .6)))
    h.shut.append((np.array([3.12, 5.82]), np.array([3.52, 6.22])))
    street.pot(m, np.array([3.27, 6.00, .535]), .055, rng, 'pan', 'grey')

    # a board on trestles, cut with the lines of a game
    x, y, top = .02, 4.52, .70
    r.put(made.table(rng, 1.42, .56, top, 'trestle', 'grey', 2), (x, y), (1., 0.), half=(.60, .16))
    lift = top+.0015
    wares.merels(m, [x-.02, y-.36, lift], .095, rng, .06)
    street.pot(m, np.array([x+.12, y+.50, lift]), .080, rng, 'jug', 'buff')
    r.small(wares.cup, (x-.15, y+.30), 0., lift)
    r.small(wares.cup, (x+.17, y-.52), 0., lift, kind='clay')
    market.loaf(m, np.array([x+.03, y+.18, lift]), rng, .092, np.array([.19, .10, .045]))
    r.small(wares.knife, (x-.06, y+.03), .8, lift)
    r.small(wares.wedge, (x+.16, y+.06), 2., lift, r=.075)
    wares.crumbs(m, [x+.02, y+.08, lift], rng, .16)
    wares.mug_marks(m, [x, y+.1, lift-.001], rng, 5, .3)
    # to sit on: a plank on two blocks by the wall, and one more block
    for q in (4.05, 5.15):
        r.put(tackle.block(rng, .375, .145), (west+.24, q))
    board(m, [west+.24, 3.78, .394], [west+.24, 5.44, .394], .245, .036, made.wood('grey', rng), rng, worn=.7, soiled=.3)
    h.shut.append((np.array([west+.11, 3.80]), np.array([west+.37, 5.42])))
    r.put(tackle.block(rng, .42, .17), (.10, 5.72), half=(.13, .13))

    # food out of the reach of rats, from an iron in the post
    post, z = -3.36, 2.12
    kit.rods(m, [[post-.05, 2.97, z]], [[post+.40, 2.97, z+.02]], .0085, made.IRON, 'iron', 8, .6)
    r.small(tackle.larder, (post+.36, 2.97), .4, z+.012, drop=.55)
    r.small(tackle.pail, (-3.18, 3.36), .9)
    h.shut.append((np.array([-3.33, 3.21]), np.array([-3.03, 3.51])))
    # by the door the light, the count of the carts, and a buckler
    kit.rods(m, [[post-.05, 6.36, z+.10]], [[post+.36, 6.36, z+.12]], .0085, made.IRON, 'iron', 8, .6)
    r.lamp((post+.32, 6.36, z-.02), (1., 0.), z+.11)
    r.put(tackle.tally_cord(rng), (-3.44, 6.22), (0., -1.), 1.62)
    r.put(buckler(rng, .155), (-3.52, 5.86), (1., 0.), 1.45)

    def much(p):
        bed = np.hypot(np.maximum(abs(p[:, 0]-2.8)-.95, 0.), np.maximum(abs(p[:, 1]-2.6)-1.8, 0.))
        wall = np.minimum(np.minimum(p[:, 0]-west, east-p[:, 0]), p[:, 1]+.12)
        return .10+.70*np.exp(-bed/.35)+.45*np.exp(-wall/.35)
    strewn(r, (west+.08, 0.), (east-.08, 6.1), 2100, much, 0., 900)
    r.done()
    h.close('What they brought')
    h.done()


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else 'out/rooms/wharram.json'
    site = annex.Annex(annex.Village(sys.argv[2] if len(sys.argv) > 2 else 'out/holding/village'))
    for step in (village_church.furnish, widow, guard):
        step(site)
    site.write(out)
    return site


if __name__ == '__main__':
    main()
