"""Shells, fountains and tails for a display of fireworks, as src/show.rs reads them.

A Display collects pieces and what is heard of each. Metres, seconds, east, north, up.

What is taken from the literature: shells leave the mortar at about 112 m/s, open near
the top of their way after 3 to 6 s, about 120 feet up for every inch of the shell, and
spread to about 90 feet for every inch (Poulton and Kosanke, Fireworks and their hazards,
Fire Engineering, June 1995). The effects are those that the trade calls peony,
chrysanthemum, willow and so on. How long stars burn, how many there are and how big they
are is a reasonable reconstruction. The flight itself is reckoned, not drawn: the air
holds back shell and star by the square of their speed."""
import json
import math
import random

G, AIR = 9.81, 1.22


def light(x, y):
    """What a colour of the diagram of 1931 is on the screen, as strong as it gets."""
    X, Z = x/y, (1-x-y)/y
    c = [3.2406*X-1.5372-.4986*Z, -.9689*X+1.8758+.0415*Z, .0557*X-.2040+1.0570*Z]
    c = [max(v, .012) for v in c]
    return tuple(round(v/max(c), 4) for v in c)


# What the salts and metals of real stars give, as they are usually measured.
RED = light(.645, .325)       # strontium
ORANGE = light(.585, .395)    # calcium
YELLOW = light(.510, .450)    # sodium
LEMON = light(.455, .480)     # sodium and barium
GREEN = light(.270, .560)     # barium
AQUA = light(.215, .370)      # barium and copper
BLUE = light(.185, .180)      # copper
PURPLE = light(.300, .190)    # strontium and copper
PINK = light(.430, .290)      # strontium and a bright metal
WHITE = light(.330, .335)     # magnalium
SILVER = light(.375, .372)    # titanium
GOLD = light(.505, .418)      # iron and titanium in charcoal
AMBER = light(.560, .405)     # charcoal


def held(mm, density=1800., cd=.5):
    """By how much the air holds back a ball of this size for every metre, and how fast it falls in the end."""
    k = .75*cd*AIR/(density*mm*1e-3)
    return k, math.sqrt(G/k)


def flight(v, k, sinks, t, wind):
    """The same as in stars.comp."""
    speed = math.sqrt(sum(x*x for x in v))
    a = max(k*speed, 1e-4); x = a*t
    if x < .05:
        e, d = t*(1-.5*x), t*t*(.5-x/6)
    else:
        e = math.log1p(x)/a; d = .25*t*t+.5*(t-e)/a
    d *= G; m = d/max(sinks*t, 1e-4); d /= (1+m**3)**(1/3)
    return e, d, [v[0]*e+wind[0]*(t-e), v[1]*e+wind[1]*(t-e), v[2]*e-d]


def height(inch):
    return 36.6*min(inch, 8.)+24.*max(0., inch-8.)


def spread(inch):
    """How far its stars fly."""
    return 13.7*inch


class Display:
    def __init__(self, wind=(2.2, .8, 0.), haze=0., water=-9.6, bright=1., light=1., seed=1369, **more):
        self.head = dict(wind=list(wind), haze=haze, water=water, bright=bright, light=light, **more)
        self.wind, self.pieces, self.heard, self.rng = wind, [], [], random.Random(seed)

    def u(self, a=0., b=1.):
        return self.rng.uniform(a, b)

    def add(self, kind, t, at, count, life, speed, hue, **more):
        it = dict(kind=kind, t=round(t, 4), at=[round(v, 3) for v in at], count=max(1, int(count)), life=round(life, 3), speed=round(speed, 3), hue=list(hue), seed=self.rng.randrange(1, 1 << 30))
        it.update({k: [round(x, 4) for x in v] if isinstance(v, (tuple, list)) else (round(v, 5) if isinstance(v, float) else v) for k, v in more.items()})
        self.pieces.append(it)
        return it

    def hear(self, t, kind, size, at, lasts=0.):
        if kind == 'lift' and size < .4 and any(o['kind'] == 'lift' and abs(o['t']-t) < .16 and o['size'] < .4 and math.dist(o['at'], at) < 130. for o in self.heard[-14:]):
            return
        self.heard.append(dict(t=round(t, 4), kind=kind, size=round(min(1., size), 3), at=[round(v, 2) for v in at], lasts=round(lasts, 3), seed=self.rng.randrange(1, 1 << 30)))

    def stars(self, t, at, w, count, life, reach, mm, hue, kind='ball', **more):
        """Stars that are so far out when they burn out."""
        k, sinks = held(mm)
        speed = math.expm1(k*reach)/(k*life)
        return self.add(kind, t, at, count, life, speed, hue, carry=w, drag=k, sinks=sinks, **more)

    # up
    def climb(self, frm, to, inch):
        """How long the shell flies, how it sets off and how it still moves when it opens."""
        k, sinks = held(inch*24.2, 650., .45)
        def way(T):
            v = [0., 0., 60.]
            for _ in range(40):
                e, d, _p = flight(v, k, sinks, T, self.wind)
                v = [(to[i]-frm[i]-(self.wind[i]*(T-e) if i < 2 else -d))/e for i in range(3)]
            a, b = (flight(v, k, sinks, T+h, self.wind)[2] for h in (-.02, .02))
            return v, [(b[i]-a[i])/.04 for i in range(3)]
        lo, hi = .6, 11.
        for _ in range(40):
            T = .5*(lo+hi)
            if way(T)[1][2] > 6.:
                lo = T
            else:
                hi = T
        return T, *way(T), k, sinks

    def muzzle(self, t, at, inch):
        """The flame at the mouth of the mortar and the smoke of the lifting charge."""
        up = (at[0], at[1], at[2]+.6)
        self.add('jet', t, up, 14+4*inch, .16+.012*inch, 38.+3*inch, light(.50, .42), axis=(0., 0., 1., .20), drag=.10, sinks=4., uneven=.8, bright=1.9, size=.35, trail=(.05, .5, 3, .3), power=.03+.012*inch, smoke=.10+.03*inch)
        self.hear(t, 'lift', inch/12, at)

    def shell(self, t, frm, at, inch, burst, tail='faint', high=None, whistle=False, **how):
        """One that opens over the point `at` (east, north) at the time t. `burst` is one of the methods below."""
        to = (at[0], at[1], frm[2]+(high or height(inch)))
        T, v, w, k, sinks = self.climb(frm, to, inch)
        speed = math.sqrt(sum(x*x for x in v))
        look = {'faint': dict(hue=AMBER, bright=.30, trail=(.22, .5, 9, .3), size=.25), 'gold': dict(hue=GOLD, bright=2.4, trail=(1.0, .55, 34, 1.3), size=.45), 'silver': dict(hue=SILVER, bright=2.6, trail=(.8, .5, 30, 1.1), size=.45, looks=2),
                'thick': dict(hue=GOLD, bright=3.6, trail=(1.7, .8, 60, 2.6), size=.7), 'none': None}[tail]
        if look:
            look = dict(look); hue = look.pop('hue')
            self.add('comet', t-T, frm, 1, T/.86, speed, hue, axis=(*v, 0.), drag=k, sinks=sinks, uneven=0., power=.0 if tail == 'faint' else .035, lasts=T, **look)
        self.muzzle(t-T, frm, inch)
        if whistle:
            self.hear(t-T+.1, 'whistle', inch/12, frm)
        elif tail != 'faint' or inch >= 8:
            self.hear(t-T+.12, 'tail', inch/12, frm)
        burst(t, to, w, inch, **how)
        return t-T

    def opens(self, t, at, w, inch, kind='boom', loud=1.):
        """The flash of the bursting charge. It is over at once."""
        self.add('ball', t, at, 26, .085, 60.+20*inch, light(.40, .40), carry=w, drag=.09, sinks=6., uneven=.8, bright=2.4, size=.5+.06*inch, power=.035*inch)
        self.hear(t, kind, loud*inch/12, at)

    # what it can do
    def peony(self, t, at, w, inch, hue=RED, turn=None, core=None, turn2=None, life=None):
        """Round, of plain stars that draw no tail."""
        T = life or .85+.19*inch
        self.stars(t, at, w, 24*inch**1.1, T, spread(inch), 9+.9*inch, hue, uneven=.05, bright=7.5, size=.45+.05*inch, turn=(*(turn or hue), .56 if turn else 0.), trail=(.09, .35, 4, 0.), looks=1, power=.155*inch, smoke=.09*inch+.25)
        if core:
            self.stars(t, at, w, 10*inch**1.1, T*.86, spread(inch)*.46, 9+.6*inch, core, uneven=.07, bright=8., size=.45+.045*inch, turn=(*(turn2 or core), .56 if turn2 else 0.), trail=(.09, .35, 4, 0.), looks=1, power=.05*inch)
        self.opens(t, at, w, inch)

    def dahlia(self, t, at, w, inch, hue=RED, turn=None):
        """Few and large ones that go far."""
        T = 1.15+.22*inch
        self.stars(t, at, w, 7*inch, T, spread(inch)*1.12, 14+1.3*inch, hue, uneven=.04, bright=13., size=.8+.09*inch, turn=(*(turn or hue), .55 if turn else 0.), trail=(.07, .4, 3, 0.), looks=1, power=.14*inch, smoke=.08*inch+.2)
        self.opens(t, at, w, inch)

    def chrysanthemum(self, t, at, w, inch, hue=GOLD, tip=None, silver=False, core=None):
        """Each star draws a tail of sparks from the middle on, and changes its colour at the end of it."""
        T = 1.05+.24*inch
        self.stars(t, at, w, 20*inch**1.1, T, spread(inch), 10+1.0*inch, hue, uneven=.05, bright=5.5, size=.42+.04*inch, turn=(*(tip or hue), .60 if tip else 0.), trail=(.55+.12*inch, .50, 20, .75+.1*inch), looks=2 if silver else 0, power=.165*inch, smoke=.12*inch+.3)
        if core:
            self.stars(t, at, w, 9*inch**1.1, T*.8, spread(inch)*.42, 9+.6*inch, core, uneven=.07, bright=8., size=.45+.04*inch, trail=(.09, .35, 4, 0.), looks=1, power=.05*inch)
        self.opens(t, at, w, inch)

    def willow(self, t, at, w, inch, silver=False):
        """Charcoal stars that burn long, so that all of it hangs down in the end."""
        T = 2.6+.42*inch
        self.stars(t, at, w, 13*inch, T, spread(inch)*1.0, 9+.75*inch, AMBER, uneven=.13, bright=2.6, size=.36+.03*inch, flicker=-.8, trail=(1.5+.26*inch, .75, 46, 1.6+.12*inch), looks=2 if silver else 0, power=.12*inch, smoke=.16*inch+.3)
        self.opens(t, at, w, inch)
        self.hear(t+.7, 'sizzle', inch/12, at)

    def kamuro(self, t, at, w, inch, silver=False):
        """The crown: dense glittering gold down to the ground."""
        T = 3.0+.44*inch
        self.stars(t, at, w, 24*inch, T, spread(inch)*1.04, 9+.8*inch, GOLD, uneven=.07, bright=3.4, size=.34+.03*inch, flicker=-1., trail=(1.7+.28*inch, .85, 48, 2.0+.15*inch), looks=2 if silver else 0, power=.165*inch, smoke=.17*inch+.4)
        self.opens(t, at, w, inch)
        self.hear(t+.7, 'sizzle', inch/12, at)

    def palm(self, t, at, w, inch, tip=None):
        """A few large comets, with thick tails like the leaves of a palm."""
        T = 1.7+.27*inch
        self.stars(t, at, w, 9+.7*inch, T, spread(inch)*1.02, 20+2.2*inch, GOLD, uneven=.09, bright=8.5, size=.8+.08*inch, turn=(*(tip or GOLD), .72 if tip else 0.), trail=(1.0+.14*inch, .85, 52, 2.6+.2*inch), power=.135*inch, smoke=.13*inch+.3)
        self.opens(t, at, w, inch)

    def spider(self, t, at, w, inch):
        """Hard and fast, nearly straight lines."""
        T = 1.0+.13*inch
        self.stars(t, at, w, 9*inch, T, spread(inch)*1.15, 11+1.1*inch, AMBER, uneven=.05, bright=4.2, size=.4+.03*inch, trail=(.9+.08*inch, .75, 36, .8), power=.13*inch, smoke=.12*inch+.3)
        self.opens(t, at, w, inch, loud=1.1)

    def ring(self, t, at, w, inch, hue=AQUA, core=None, axis=None):
        """A ring, lying in the sky as the shell happened to turn."""
        a, z = self.u(0, 6.283), self.u(.15, .8); s = math.sqrt(1-z*z)
        ax = axis or (s*math.cos(a), s*math.sin(a), z)
        T = .9+.19*inch
        self.stars(t, at, w, 9*inch, T, spread(inch)*.95, 10+1.*inch, hue, kind='ring', uneven=.02, bright=8.5, size=.5+.05*inch, axis=(*ax, .02), trail=(.09, .35, 4, 0.), looks=1, power=.06*inch, smoke=.05*inch+.15)
        if core:
            self.stars(t, at, w, 14*inch, T*.95, spread(inch)*.55, 9+.8*inch, core, uneven=.06, bright=7.5, size=.45+.045*inch, trail=(.09, .35, 4, 0.), looks=1, power=.08*inch, smoke=.05*inch+.15)
        self.opens(t, at, w, inch)

    def crossette(self, t, at, w, inch, hue=SILVER, tip=RED):
        """Comets that each break into four, crosswise."""
        T = 1.5+.16*inch
        self.stars(t, at, w, 4*int(4+1.7*inch), T, spread(inch)*1.0, 18+1.2*inch, hue, kind='split', uneven=.04, bright=8., size=.6+.05*inch, turn=(*tip, .47), axis=(0., 0., 1., 34.+3.*inch), trail=(.55, .7, 22, .9), looks=1, power=.12*inch, smoke=.1*inch+.25)
        self.opens(t, at, w, inch)
        self.hear(t+T*.43, 'crackle', .45*inch/12, at)

    def crackle(self, t, at, w, inch, base=None):
        """Every star ends in a snap of bright metal."""
        if base:
            self.stars(t, at, w, 16*inch, 1.0+.14*inch, spread(inch), 9+.9*inch, base, uneven=.06, bright=7.5, size=.45+.05*inch, trail=(.09, .35, 4, 0.), looks=1, power=.10*inch, smoke=.08*inch+.2)
        self.stars(t, at, w, 105*inch, 1.7+.22*inch, spread(inch)*.92, 8+.5*inch, AMBER, kind='crackle', uneven=.4, bright=9., size=.42, power=.10*inch, smoke=.13*inch+.3)
        self.opens(t, at, w, inch)
        self.hear(t+.75, 'crackle', inch/12, at)

    def strobe(self, t, at, w, inch, hue=WHITE):
        """They hang and flash, each in its own time."""
        T = 3.0+.32*inch
        self.stars(t, at, w, 17*inch, T, spread(inch)*.86, 10+.8*inch, hue, uneven=.32, bright=8.5, size=.5+.03*inch, flicker=4.6, power=.075*inch, smoke=.11*inch+.25)
        self.opens(t, at, w, inch, loud=.9)
        self.hear(t+.8, 'crackle', .3*inch/12, at)

    def thousand(self, t, at, w, inch, hues=(RED, GREEN, SILVER, LEMON, PURPLE)):
        """Many small shells that fly out of the large one and all open at once."""
        k, sinks = held(38., 700.)
        late = 1.15
        for i in range(int(4.2*inch)):
            z = 1-2*(i+.5)/int(4.2*inch); a = 2.4*i+self.u(0, .5); s = math.sqrt(1-z*z)
            r = spread(inch)*.92*self.u(.55, 1.)**.6; v = math.expm1(k*r)/(k*late)
            vel = [w[0]+v*s*math.cos(a), w[1]+v*s*math.sin(a), w[2]+v*z]
            _, _, p = flight(vel, k, sinks, late, self.wind)
            q = [at[n]+p[n] for n in range(3)]; tt = t+late+self.u(-.09, .13)
            self.stars(tt, q, (0., 0., -5.), 30, 1.05+self.u(0, .25), 15.+self.u(0, 3), 8., hues[i % len(hues)], uneven=.05, bright=6.5, size=.5, trail=(.09, .35, 4, 0.), looks=1, power=.03*inch if i % 2 else 0., smoke=.10)
            if i % 4 == 0:
                self.hear(tt, 'boom', .17+self.u(0, .05), q)
        self.opens(t, at, w, inch, loud=.8)

    def salute(self, t, at, w=(0., 0., 0.), inch=3.):
        """Flash powder: white, over in a moment, and by far the loudest."""
        self.add('ball', t, at, 80, .24, 260., WHITE, carry=w, drag=.10, sinks=5., uneven=.75, bright=9., size=.7, trail=(.05, .5, 3, .2), looks=2, power=.34*inch, smoke=.5)
        self.hear(t, 'report', inch/5, at)

    # from the ground
    def mine(self, t, at, high=60., hue=GOLD, tip=None, lean=(0., 0.), wide=.13, tails=True, count=60):
        """All of its stars at once out of the mortar, open at the mouth."""
        k, sinks = held(14.); v = math.sqrt(math.expm1(2*k*high)*G/k)
        self.add('jet', t, at, count, .9+high*.013, v, hue, axis=(lean[0], lean[1], 1., wide), drag=k, sinks=sinks, uneven=.42, bright=6.5, size=.6, turn=(*(tip or hue), .45 if tip else 0.), trail=(.5, .55, 16, .8) if tails else (.05, .3, 2, 0.), looks=0 if tails else 1, power=.10+.004*high, smoke=.35)
        self.hear(t, 'lift', .16+high/350, at)

    def candle(self, t, at, hue, lean=(0., 0.), high=45.):
        """One star of a roman candle."""
        k, sinks = held(26.); v = math.sqrt(math.expm1(2*k*high)*G/k)
        self.add('comet', t, at, 1, math.sqrt(2*high/G)*.80, v, hue, axis=(lean[0], lean[1], 1., 0.), drag=k, sinks=sinks, bright=8., size=.8, trail=(.30, .5, 12, .5), looks=1, power=.03, smoke=.0)
        self.hear(t, 'lift', .10, at)

    def comet(self, t, at, hue=GOLD, lean=(0., 0.), high=110., looks=0):
        """One large star with a thick tail, as wide as a hand when it is lit."""
        k, sinks = held(58.); v = math.sqrt(math.expm1(2*k*high)*G/k)
        self.add('comet', t, at, 1, math.sqrt(2*high/G)*.78, v, hue, axis=(lean[0], lean[1], 1., 0.), drag=k, sinks=sinks, bright=11., size=1.3, trail=(1.5, .9, 64, 2.8), looks=looks, power=.09, smoke=.12)
        self.hear(t, 'lift', .28, at)

    def fountain(self, t, at, lasts, hue=SILVER, high=9., wide=.17, looks=2, lean=(0., 0.), many=360):
        """A gerb: titanium or iron sparks for as long as it burns."""
        k, sinks = held(2.6, 2600.); v = math.sqrt(math.expm1(2*k*high)*G/k)
        self.add('fountain', t, at, many, .75+high*.045, v, hue, axis=(lean[0], lean[1], 1., wide), drag=k, sinks=sinks, uneven=.45, bright=1.5, size=.13, flicker=-.7, trail=(.10, .8, 4, .12), looks=looks, lasts=lasts, power=.006+.0009*high, smoke=.22)
        self.hear(t, 'fountain', min(1., high/20.), at, lasts)

    def falls(self, t, a, b, lasts, hue=SILVER, looks=2, many=2600, long=2.4):
        """A waterfall: a row of cases that hang along a line and burn downwards."""
        self.add('fall', t, a, many, long, 3.2, hue, axis=(b[0]-a[0], b[1]-a[1], b[2]-a[2], 0.), drag=.11, sinks=7.5, uneven=.6, bright=.8, size=.12, flicker=-.6, trail=(.13, .8, 5, .1), looks=looks, lasts=lasts, power=.022, smoke=.30)
        self.hear(t, 'falls', .8, [(a[k]+b[k])/2 for k in range(3)], lasts)

    def write(self, path, sounds=None, about=''):
        self.pieces.sort(key=lambda p: p['t'])
        # In rows, so that a change of one shell is one line.
        rows = ',\n'.join('  '+json.dumps(p) for p in self.pieces)
        head = json.dumps(dict(about=about, **self.head))[:-1]
        open(path, 'w', encoding='utf-8', newline='\n').write(f'{head}, "pieces": [\n{rows}\n]}}\n')
        if sounds:
            self.heard.sort(key=lambda p: p['t'])
            json.dump(self.heard, open(sounds, 'w', encoding='utf-8'))
        ends = int(max(p['t'] for p in self.pieces)+30); stars, open_ = [0]*ends, [0]*ends
        for p in self.pieces:
            for s in range(max(0, int(p['t'])), min(ends, int(p['t']+p.get('lasts', 0.)+p['life']+p.get('trail', [0])[0])+1)):
                stars[s] += p['count']; open_[s] += 1
        print(f'{path}: {len(self.pieces)} pieces, {len(self.heard)} sounds, at most {max(stars)} stars in {max(open_)} pieces, {max(p["t"] for p in self.pieces):.1f} s')
