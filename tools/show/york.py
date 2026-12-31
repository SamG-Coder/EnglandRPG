"""The fireworks of New Year over York: five minutes, from boats on the Ouse, from the bridge,
from the castle and from the ground behind the Minster.

    python tools/show/york.py SHOW.json [SOUNDS.json]

It is built as large displays are: large shells high up, pairs of smaller ones beside and below
them, and comets, mines and candles from the boats underneath. Second nought is the first
picture of the film."""
import math
import sys

from shells import *

NORTH, UPPER, LOWER, SOUTH = (-491., -376., -8.6), (-372., -531., -8.6), (-313., -684., -8.4), (-268., -793., -8.6)
CASTLE, ABBEY, MINSTER, FOSS = (-93., -771., 14.), (-610., -20., 4.), (-245., 45., 4.), (-5., -640., -6.5)
BOATS = [NORTH, UPPER, LOWER, SOUTH]
BRIDGE = [(-374., -608., 3.4), (-322., -594.5, 3.4)]
# Across the river as it is seen from the south, so that fans stand square to it.
ACROSS = (.93, .36)
d = Display(haze=1.2e-5, mirror=40.)
u = d.u


def at(boat, side=0., deep=0.):
    return boat[0]+ACROSS[0]*side-ACROSS[1]*deep, boat[1]+ACROSS[1]*side+ACROSS[0]*deep


def lerp(a, b, k):
    return tuple(a[i]+(b[i]-a[i])*k for i in range(3))


def river(k):
    """A point on the river, from the lowest boat to the uppermost."""
    k = max(0., min(.9999, k))*3; i = int(k); row = [SOUTH, LOWER, UPPER, NORTH]
    return lerp(row[i], row[i+1], k-i)


def flank(t, boat, inch, name, wide, n=2, late=.12, tail='faint', **how):
    """The same shell n times side by side, as from one battery. A hand's breadth in time lies between them."""
    for k in range(n):
        side = wide*(2*k/(n-1)-1) if n > 1 else 0.
        d.shell(t+late*abs(k-(n-1)/2)+u(0, .05), boat, at(boat, side+u(-6, 6), u(-15, 15)), inch, getattr(d, name), tail=tail, **how)


def fan(t, boat, n, hue, wide=.5, high=80., step=0., looks=0, comet=True):
    """Comets or candles that rise together like the ribs of a fan, or one after the other."""
    for k in range(n):
        lean = wide*(2*k/(n-1)-1)
        lean = (lean*ACROSS[0], lean*ACROSS[1])
        hues = hue[k % len(hue)] if isinstance(hue, list) else hue
        (d.comet(t+step*k+u(-.03, .03), boat, hues, lean=lean, high=high, looks=looks) if comet else d.candle(t+step*k+u(-.04, .04), boat, hues, lean=lean, high=high))


def bells(t, n, size, step, where):
    """The bell of the Minster before it begins, and those of the parishes when it is over."""
    for k in range(n):
        d.hear(t+step*k*(1+.02*u(-1, 1)), 'bell', size, where)


def first():
    """One crown as large as they are made, and then nothing for a while."""
    d.shell(-1.5, NORTH, at(NORTH, 10, 20), 12, d.kamuro, tail='thick')
    d.shell(12.0, NORTH, at(NORTH, -40), 6, d.peony, tail='gold', hue=RED)
    d.shell(14.5, NORTH, at(NORTH, 60), 6, d.peony, tail='gold', hue=WHITE)
    d.shell(17.0, NORTH, at(NORTH, 10), 8, d.peony, tail='gold', hue=RED, turn=SILVER, core=WHITE)
    flank(17.5, NORTH, 4, 'peony', 105., hue=RED)
    fan(20.0, UPPER, 7, GOLD, wide=.62, high=92.)


def colours(t):
    """One step after the other, each with its own two colours."""
    steps = [(('peony', 8, dict(hue=GREEN, core=LEMON)), ('peony', 5, dict(hue=LEMON))), (('dahlia', 8, dict(hue=PURPLE)), ('peony', 5, dict(hue=GREEN))), (('chrysanthemum', 8, dict(tip=RED)), ('ring', 5, dict(hue=RED))),
             (('peony', 8, dict(hue=BLUE, core=WHITE)), ('peony', 5, dict(hue=WHITE, turn=BLUE))), (('peony', 8, dict(hue=ORANGE, turn=GREEN, core=PURPLE)), ('dahlia', 5, dict(hue=PURPLE))), (('chrysanthemum', 10, dict(tip=BLUE, core=RED)), ('peony', 5, dict(hue=BLUE))),
             (('ring', 8, dict(hue=AQUA, core=PINK)), ('peony', 5, dict(hue=PINK, core=AQUA))), (('dahlia', 8, dict(hue=LEMON, turn=RED)), ('peony', 6, dict(hue=RED, core=LEMON))), (('chrysanthemum', 8, dict(silver=True, tip=GREEN)), ('peony', 5, dict(hue=GREEN))),
             (('peony', 10, dict(hue=BLUE, turn=SILVER, core=ORANGE)), ('chrysanthemum', 5, dict(tip=BLUE))), (('dahlia', 8, dict(hue=AQUA, turn=PURPLE)), ('ring', 6, dict(hue=PINK, core=AQUA))), (('peony', 12, dict(hue=RED, turn=BLUE, core=WHITE, turn2=LEMON)), ('peony', 6, dict(hue=RED, turn=WHITE)))]
    side = [-30, 45, -10, 60, -55, 0, 40, -45, 25, -20, 50, 0]
    now = t
    for i, ((name, inch, how), (small, s, low)) in enumerate(steps):
        boat = [NORTH, UPPER][i % 2]
        d.shell(now, boat, at(NORTH, side[i], u(-30, 30)), inch, getattr(d, name), tail='gold' if i % 3 else 'silver', **how)
        flank(now+.55+u(0, .2), UPPER if i % 2 else NORTH, s, small, 95.+8*(i % 4), **low)
        hue = low['hue'] if 'hue' in low else how.get('tip', GOLD)
        if i % 3 == 1:
            fan(now+1.2, LOWER, 9, [hue, SILVER], wide=.55, high=50., step=.07, comet=False)
        if i % 3 == 2:
            for k in range(5):
                d.mine(now+1.1+.05*k+u(-.03, .03), lerp(UPPER, LOWER, k/4), 58., hue, lean=(.07*(k-2), 0.), tails=i % 2 == 0)
        now += 2.62+u(-.12, .12)
    return now


def bridge(t, lasts=24.):
    """Silver falls from the bridge into the river, and stars cross over it."""
    for k in range(7):
        d.fountain(t-2.6+.14*abs(k-3), lerp((-370., -596., 7.), (-324., -584., 7.), k/6), 11., high=11., many=300)
    d.falls(t, BRIDGE[0], BRIDGE[1], lasts)
    for k in range(38):
        x = k % 2; a = lerp(*BRIDGE, 1. if x else 0.); a = (a[0], a[1], 6.)
        d.candle(t+2.+.46*k+u(-.17, .17), a, [BLUE, SILVER, AQUA, WHITE][k//2 % 4], lean=(-.42 if x else .42, .05), high=62.)
    for k in range(8):
        flank(t+2.6+2.35*k, UPPER, 4+k % 3, ['peony', 'dahlia', 'ring', 'peony'][k % 4], 60.+14*(k % 3), hue=[BLUE, WHITE, AQUA, SILVER][k % 4])
    for k in range(5):
        d.shell(t+4.4+3.9*k, NORTH, at(NORTH, [-50, 60, 0, -70, 40][k]), 8, d.chrysanthemum if k % 2 == 0 else d.peony, tail='silver', **(dict(silver=True, tip=BLUE, core=BLUE) if k % 2 == 0 else dict(hue=BLUE, turn=WHITE, core=AQUA)))
    for k in range(9):
        d.mine(t+lasts-2.4+.11*k+u(-.05, .05), lerp(NORTH, UPPER, k/8), 60., SILVER, lean=(.05*(k-4), 0.))
    flank(t+lasts+.6, NORTH, 10, 'willow', 95., tail='silver', silver=True)


def sharp(t):
    """Everything that snaps, breaks and flashes."""
    acts = [('crossette', 8, dict(hue=SILVER, tip=RED), 60.), ('spider', 6, {}, 85.), ('crackle', 8, dict(base=PURPLE), 0.), ('strobe', 8, {}, 80.), ('crossette', 8, dict(hue=GOLD, tip=GREEN), 75.), ('spider', 8, {}, 100.), ('crackle', 8, dict(base=GREEN), 85.),
            ('strobe', 8, dict(hue=RED), 90.), ('crossette', 10, dict(hue=SILVER, tip=PURPLE), 0.), ('crackle', 8, dict(base=BLUE), 95.), ('strobe', 8, dict(hue=GREEN), 80.), ('crackle', 10, dict(base=RED), 0.)]
    for i, (name, inch, how, wide) in enumerate(acts):
        now = t+2.8*i+u(-.15, .15)
        if wide:
            flank(now, [NORTH, UPPER][i % 2], inch, name, wide, n=3 if name == 'spider' else 2, tail='gold' if i % 4 == 1 else 'faint', late=.2, **how)
        else:
            d.shell(now, NORTH, at(NORTH, 0), inch, getattr(d, name), tail='thick', **how)
        if i in (4, 9):
            for k in range(3):
                d.shell(now+1.1+.22*k, UPPER, at(UPPER, -60+60*k), 4, d.peony, tail='silver', whistle=True, hue=[RED, WHITE, GREEN][k])
        hue = [[PURPLE, SILVER], [GREEN, LEMON], [RED, WHITE]][i % 3]
        if i % 2:
            fan(now+1.2, LOWER, 9, hue, wide=.6, high=50., step=.06*(1 if i % 4 == 1 else 0), comet=False)
        else:
            flank(now+1.35, UPPER, 5, 'peony', 110., hue=hue[0], core=hue[1])
    return t+2.8*len(acts)


def minster(t):
    """Behind the Minster, so that its towers stand black before it."""
    main = [('chrysanthemum', dict(silver=True, tip=BLUE, core=PURPLE)), ('peony', dict(hue=BLUE, turn=SILVER, core=WHITE)), ('willow', dict(silver=True)), ('dahlia', dict(hue=PURPLE, turn=SILVER)),
            ('chrysanthemum', dict(tip=RED, core=RED)), ('peony', dict(hue=RED, turn=WHITE, core=BLUE)), ('willow', {}), ('kamuro', {})]
    for i, (name, how) in enumerate(main):
        now = t+3.3*i
        d.shell(now, MINSTER, (MINSTER[0]+[-25, 35, 0, -50, 45, -15, 20, 0][i], 75.), 12 if i == 7 else 8+2*(i % 2), getattr(d, name), tail='silver' if i % 2 == 0 else 'gold', **how)
        for k in (-1, 0, 1):
            d.shell(now+1.45+.14*abs(k), MINSTER, (MINSTER[0]+92*k+u(-5, 5), 60.), 4+(i % 2), [d.peony, d.dahlia][i % 2], hue=[PURPLE, WHITE, BLUE, RED][i % 4], **({'core': SILVER} if i % 2 == 0 else {}))
        if i % 2:
            for k in range(5):
                d.comet(now+.9+.06*abs(k-2), (MINSTER[0]-60+30*k, 50., 4.), SILVER if i % 4 == 1 else GOLD, lean=(.12*(k-2), 0.), high=112., looks=2 if i % 4 == 1 else 0)
    for i in range(6):
        d.shell(t+3.1+3.6*i, ABBEY, (ABBEY[0]+[-40, 50, 0, 30, -30, 20][i], 10.), 6, [d.ring, d.dahlia, d.peony][i % 3], hue=[AQUA, PINK, WHITE][i % 3])


def thousand(t):
    """Shells full of shells."""
    for i in range(5):
        hues = [(RED, GREEN, SILVER, LEMON, PURPLE), (GOLD, SILVER), (BLUE, PINK, WHITE), (RED, WHITE), (RED, LEMON, GREEN, AQUA, PURPLE, WHITE)][i]
        d.shell(t+4.1*i, [NORTH, UPPER][i % 2], at(NORTH, [-60, 70, -20, 50, 0][i], 10), 12 if i == 4 else 10, d.thousand, tail='gold', hues=hues)
        flank(t+4.1*i+2.6, UPPER, 5, ['ring', 'peony'][i % 2], 120., n=3, hue=hues[0] if hues[0] != GOLD else LEMON)
        for k in range(7):
            d.mine(t+4.1*i+3.2+.04*k+u(-.03, .03), lerp(NORTH, UPPER, k/6), 50., hues[k % len(hues)], lean=(.05*(k-3), 0.), tails=False, count=44)


def gold(t):
    """Only gold, slow and heavy, until all of the sky hangs down."""
    flank(t, NORTH, 8, 'palm', 95., tail='thick', late=.0)
    d.shell(t+1.6, NORTH, at(NORTH, 0), 10, d.palm, tail='thick')
    flank(t+4.8, NORTH, 8, 'willow', 125., n=3, tail='gold', late=.35)
    fan(t+8.4, UPPER, 9, GOLD, wide=.7, high=105.)
    flank(t+10.6, UPPER, 8, 'spider', 130., n=4, tail='gold', late=.22)
    flank(t+13.8, NORTH, 10, 'palm', 70., tail='thick', late=.4)
    fan(t+16.6, LOWER, 11, GOLD, wide=.7, high=100., step=.13)
    fan(t+18.2, LOWER, 11, GOLD, wide=-.7, high=100., step=.13)
    flank(t+19.8, NORTH, 8, 'kamuro', 140., n=3, tail='gold', late=.5)
    flank(t+24.6, NORTH, 10, 'kamuro', 90., tail='thick', late=.3)
    d.shell(t+29., NORTH, at(NORTH, 0), 12, d.kamuro, tail='thick')
    flank(t+29.7, UPPER, 8, 'kamuro', 150., tail='gold')


def runs(t):
    """It runs up and down the river, and the castle, the abbey and the Foss join in."""
    for lap in range(6):
        hue = [RED, GREEN, BLUE, PURPLE, LEMON, RED][lap]; tip = [GOLD, SILVER, WHITE, LEMON, GREEN, WHITE][lap]; now = t+4.5*lap
        for k in range(17):
            q = k/16 if lap % 2 == 0 else 1-k/16
            d.mine(now+.095*k+u(-.05, .05), river(q), 54., hue if k % 2 else tip, lean=(.14*math.sin(k*1.3), 0.), tails=k % 2 == 0, count=46)
        for k in range(5):
            p = [CASTLE, FOSS, UPPER, NORTH, ABBEY][k if lap % 2 == 0 else 4-k]
            d.shell(now+1.7+.24*k, p, at(p, u(-25, 25)), 6, d.peony if lap % 2 == 0 else d.chrysanthemum, **(dict(hue=hue, core=tip) if lap % 2 == 0 else dict(tip=hue)))
        flank(now+3., NORTH, 8, ['peony', 'dahlia'][lap % 2], 75., tail='gold', hue=tip, turn=hue)
        fan(now+3.4, [UPPER, LOWER][lap % 2], 7, [hue, tip], wide=.6, high=52., comet=False)
    for k, p in enumerate((CASTLE, ABBEY, NORTH, FOSS, MINSTER)):
        d.shell(t+27.3+.13*k, p, at(p), 10, d.crackle, base=[RED, GREEN, WHITE, BLUE, PURPLE][k])


def finale(t, lasts):
    """Ever more, ever higher, and then white, a breath of dark, and gold over all of the city."""
    names = [('peony', dict(hue=RED, core=WHITE)), ('chrysanthemum', dict(tip=RED)), ('peony', dict(hue=SILVER, turn=RED)), ('crackle', dict(base=WHITE)), ('dahlia', dict(hue=LEMON)), ('peony', dict(hue=BLUE, core=LEMON)), ('chrysanthemum', dict(silver=True, tip=GREEN)), ('spider', {}),
             ('peony', dict(hue=PURPLE, core=GREEN)), ('palm', dict(tip=RED)), ('dahlia', dict(hue=GREEN, turn=WHITE)), ('peony', dict(hue=ORANGE, turn=BLUE))]
    now, i, ends = 0., 0, lasts-6.2
    while now < ends:
        way = now/ends
        name, how = names[int(u(0, len(names)-.001))]
        if i % 6 == 0:
            flank(t+now, NORTH, 8+2*(way > .5), name, 70.+60*way, n=2+(way > .35)+(way > .75), tail='gold' if i % 12 == 0 else 'faint', late=.15, **how)
        else:
            p = BOATS[i % 3] if u() < .66 else [CASTLE, FOSS, ABBEY, MINSTER][i % 4]
            d.shell(t+now, p, at(p, u(-140, 140), u(-40, 40)), int(4.+u(0, 2.)+2.6*way), getattr(d, name), tail='gold' if u() < .2 else 'faint', **how)
        if i % 5 == 2:
            fan(t+now, [LOWER, UPPER, SOUTH][i % 3], 7, [[GOLD], [SILVER], [RED, WHITE]][i % 3], wide=.6, high=90., looks=[0, 2, 1][i % 3])
        if i % 7 == 4:
            for k in range(11):
                d.mine(t+now+.035*k+u(-.03, .03), river(k/10), 56., [RED, WHITE, GOLD, GREEN][i % 4], tails=i % 2 == 0, count=42)
        now += (.44-.28*way)*u(.7, 1.3); i += 1
    # White: flash after flash, never evenly.
    s, k = t+ends-.2, 0
    while k < 40:
        q = river(u()); d.salute(s+3.5*(k/40)**.75+u(-.07, .07), (q[0]+u(-120, 120), q[1]+u(-40, 70), u(80, 215)), inch=3+2.*(k/40)); k += 1
    for k in range(17):
        d.mine(s+2.9+.02*k, river(k/16), 66., SILVER, lean=(.03*(k-8), 0.))
    # Gold: the largest there are, side by side, from the abbey to the Foss.
    g = t+lasts
    for k, (p, side, deep, inch) in enumerate(((NORTH, 0, 30, 12), (UPPER, 130, 0, 10), (NORTH, -150, 0, 10), (LOWER, 40, 0, 6), (ABBEY, 0, 0, 10), (CASTLE, 0, 0, 6), (MINSTER, 0, 20, 12), (NORTH, 160, 60, 10))):
        d.shell(g+.16*k, p, at(p, side, deep), inch, d.kamuro, tail='thick' if k % 2 == 0 else 'gold')
    return g


bells(4.6, 3, .95, 2.7, (-245., -53., 48.))
first()
colours(23.6)
bridge(57.4)
sharp(85.4)
minster(120.6)
thousand(149.5)
gold(171.4)
runs(209.6)
END = finale(243., 39.6)
bells(289.6, 5, .95, 2.75, (-245., -53., 48.))
bells(290.6, 9, .32, 1.31, (-300., -560., 22.))
bells(291.3, 8, .27, 1.47, (-150., -500., 24.))
if __name__ == '__main__':
    print('the last crowns open at', END)
    d.write(*sys.argv[1:3], about='New Year over York')
