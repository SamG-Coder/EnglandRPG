"""Everything that somebody can own, one drawing for each kind (assets/life/things).

`PICTURES` has them by the names of the kinds. What wears out in the same way has the
same marks laid over it later (wear.py), at the places that each picture is found to
cover. A kind that is new needs a line here: test_book.py says so."""
import numpy as np

from drawing import mirrored, turned
from pen import P

# the paint for each colour, and a second one over it
CLOTH = {'blue': ('blue', .62), 'grey': ('grey', .95), 'madder': ('red', .72), 'white': ('white', .85), 'russet': ('umber', 1.05, 'pink', .34, 'ochre', .34),
         'brown': ('umber', .95, 'ochre', .85), 'bay': ('umber', 1.25, 'pink', .50, 'ochre', .62), 'dark': ('umber', 1.9, 'ochre', .6), 'dun': ('ochre', 1.05, 'umber', .22),
         'skin': ('pink', .30, 'ochre', .22), 'leather': ('umber', .75, 'ochre', .80), 'waxed': ('umber', 1.6, 'ochre', .75), 'clay': ('pink', .75, 'ochre', .85), 'meat': ('pink', .8, 'umber', .75)}


def cloth(d, colour, points, round_=True, much=1.):
    first, *second = zip(*[iter(CLOTH[colour])]*2)
    d.area(first[0], points, first[1]*much, round_)
    for paint, k in second:
        d.tint(paint, points, k*much, round_)


# What he wears

def braies(d, **_):
    side = [(.27, .86), (.31, .76), (.36, .50), (.40, .22), (.38, .12), (.22, .09), (.08, .12), (.06, .30), (.0, .46)]
    d.area('white', [(-.27, .86), *side, *mirrored(side)[::-1][1:]], .8)
    d.line(*side[:5])
    d.line(*side[4:7])
    d.line(*side[6:])
    d.line(*mirrored(side)[:5])
    d.line(*mirrored(side)[4:7])
    d.line(*mirrored(side)[6:])
    d.shape('white', [(-.29, .84), (-.30, .91), (0, .945), (.30, .91), (.29, .84), (0, .87)], .9)
    d.hatch([(-.26, .90), (.26, .90)], [(-.24, .85), (.24, .85)], 9)
    for m in (-1, 1):
        d.line((m*.05, .87), (m*.09, .74), (m*.05, .66), wide=.8)
        d.hatch([(m*.33, .66), (m*.38, .24)], [(m*.22, .60), (m*.27, .22)], 5)
        d.hatch([(m*.10, .13), (m*.36, .13)], [(m*.11, .20), (m*.34, .22)], 4)
        d.line((m*.02, .48), (m*.14, .58), (m*.24, .62), wide=.7, dark=.7)


def shirt(d, colour='white', long=.10, cuff=False, buttons=0, skirt=.36, **_):
    """A tunic laid flat with its arms down: shirt, cote and aketon."""
    body = [(-.10, .93), (-.20, .885), (-.225, .66), (-.215, .46), (-skirt, long), (0, long-.035), (skirt, long), (.215, .46), (.225, .66), (.20, .885), (.10, .93), (0, .875)]
    for m in (-1, 1):
        arm = [(.17, .90), (.29, .83), (.38, .62), (.455, .40), (.45, .35), (.385, .335), (.355, .37), (.29, .54), (.215, .70)]
        arm = [(m*x, y) for x, y in arm]
        cloth(d, colour, arm)
        d.line(*arm[:5])
        d.line(*arm[4:7])
        d.line(*arm[6:])
        d.hatch([arm[2], arm[3]], [arm[7], arm[6]], 4, much=.55)
        if cuff:
            d.line((m*.448, .43), (m*.345, .405), wide=.8)
    cloth(d, colour, body)
    d.line(*body[:3])
    d.line(*body[2:5])
    d.line(*body[4:7])
    d.line(*body[6:9])
    d.line(*body[8:11])
    d.line(body[0], (-.055, .895), body[-1], (.055, .895), body[-2])
    for m in (-1, 1):
        d.line((m*.10, .48), (m*.15, .30), (m*.19, long+.02), wide=.85, dark=.85)
        d.hatch([(m*.205, .60), (m*.31, .16)], [(m*.13, .56), (m*.20, .14)], 5)
        d.hatch([(m*.05, long-.02), (m*.30, long)], [(m*.04, long+.10), (m*.25, long+.12)], 4, dark=.5)
    d.line((0, .44), (.015, .26), (0, long+.02), wide=.75, dark=.7)
    if buttons:
        d.line((0, .87), (.004, .50), wide=.9)
        for k in range(buttons):
            d.dot(.022, .83-.31*k/max(1, buttons-1), 1.5 if not d.fine else 2.6)
    else:
        d.line((0, .875), (.004, .74), wide=.95)
        if d.fine:
            d.line((-.03, .885), (-.028, .73), (.035, .73), (.032, .885), round_=False, wide=.55, dark=.6)


def cote(d, colour='blue', **_):
    shirt(d, colour, long=.06, cuff=True, buttons=6, skirt=.40)


def hose(d, colour='brown', **_):
    """Two legs of cloth, each with its foot and the laces that tie it up."""
    for x, turn, m in ((-.17, 4, -1), (.17, -4, 1)):
        leg = [(-.115, .93), (.125, .885), (.11, .66), (.075, .40), (.055, .20), (.075, .12), (.155, .075), (.17, .035), (.10, .015), (-.035, .02), (-.055, .10), (-.045, .24), (-.085, .46), (-.12, .72)]
        leg = [(m*a, b) for a, b in leg]
        leg = [(a+x, b) for a, b in turned(leg, (0, .5), turn)]
        cloth(d, colour, leg)
        d.line(*leg[:2])
        d.line(*leg[1:8])
        d.line(*leg[7:])
        d.line(leg[-1], leg[0])
        d.hatch(leg[1:5], leg[:0:-1][:5], 7, much=.42)
        top = (np.array(leg[0])+leg[1])/2
        for k in (-.04, .04):
            d.line((top[0]+k, top[1]-.03), (top[0]+k+.02, top[1]+.045), (top[0]+k-.015, top[1]+.085), wide=.8)
        d.line((leg[5][0], leg[5][1]+.01), (leg[9][0], leg[9][1]+.09), wide=.7, dark=.7)


def boot(d, x, y, k, m, colour, high=.52, laces=4, straps=0):
    """One of a pair, with its toe to the side."""
    f = lambda a, b: (x+m*k*a, y+k*b)
    p = [f(*q) for q in ((-.14, high), (.13, high+.015), (.125, .30), (.17, .20), (.36, .125), (.45, .06), (.40, .02), (.10, .015), (-.14, .02), (-.17, .10), (-.13, .24))]
    cloth(d, colour, p)
    d.line(*p[:2])
    d.line(*p[1:6])
    d.line(*p[5:10])
    d.line(*p[9:], p[0])
    d.line(f(.44, .045), f(.20, .055), f(-.15, .05), wide=.75, dark=.8)
    d.line(f(.02, .05), f(.06, .20), f(.16, .21), wide=.75, dark=.8)
    d.hatch([p[-1], p[0]], [f(-.02, .24), f(-.02, high)], 4, much=.7)
    for i in range(laces):
        b = high-.05-(high-.27)*i/max(1, laces-1)
        d.line(f(.015, b), f(.115, b-.02), wide=.95)
        if d.fine:
            d.line(f(.02, b-.045), f(.112, b+.01), wide=.7)
    if laces:
        d.line(f(.09, high-.05), f(.18, high-.10), f(.17, high-.17), wide=.8)
        d.line(f(.09, high-.05), f(.20, high-.03), f(.23, high-.09), wide=.8)
    for i in range(straps):
        b = high-.10-.17*i
        d.line(f(-.13, b-.005), f(.115, b), wide=1.1)
        d.dot(*f(.08, b), 2.2 if d.fine else 1.6)


def boots(d, colour='leather', high=.60, laces=4, straps=0, **_):
    boot(d, -.10, .27, .98, -1, colour, high, laces, straps)
    boot(d, .05, .08, .98, 1, colour, high, laces, straps)


def shoes(d, **_):
    for x, y, m in ((-.10, .40, -1), (.06, .12, 1)):
        f = lambda a, b: (x+m*a, y+b)
        p = [f(*q) for q in ((-.17, .20), (-.05, .175), (.07, .20), (.22, .15), (.37, .07), (.38, .02), (.10, .0), (-.17, .005), (-.205, .08))]
        cloth(d, 'leather', p)
        d.line(*p[:4])
        d.line(*p[3:8])
        d.line(*p[7:], p[0])
        d.area('ochre', [f(-.15, .19), f(-.04, .165), f(.06, .185), f(-.03, .20)], .5, body=False)
        d.line(f(-.17, .20), f(-.05, .215), f(.07, .20), wide=.8)
        d.line(f(.02, .185), f(.03, .10), f(.10, .085), wide=.8)
        d.line(f(.05, .20), f(.12, .13), wide=1.1)
        d.dot(*f(.115, .13), 1.7)
        d.line(f(-.18, .035), f(.12, .03), f(.36, .035), wide=.7, dark=.8)


def hood(d, colour='russet', **_):
    """A hood with its cape and the long tail at the back of it."""
    tail = [(-.13, .87), (-.27, .80), (-.355, .62), (-.375, .36), (-.35, .16), (-.31, .16), (-.325, .36), (-.295, .56), (-.20, .68)]
    cloth(d, colour, tail)
    d.line(*tail)
    cape = [(-.19, .44), (-.33, .27), (-.42, .10), (-.22, .035), (0, .02), (.22, .035), (.42, .10), (.33, .27), (.19, .44)]
    cloth(d, colour, cape)
    d.line(*cape)
    head = [(-.17, .40), (-.235, .62), (-.17, .86), (.02, .965), (.19, .90), (.265, .70), (.22, .46), (.05, .40)]
    cloth(d, colour, head)
    d.line(*head)
    face = [(.03, .47), (-.055, .60), (-.02, .78), (.09, .85), (.185, .76), (.195, .58), (.13, .46)]
    cloth(d, 'dark', face)
    d.line(*face, face[0], wide=.95)
    d.line((.03, .47), (.10, .40), (.13, .46), wide=.9)
    d.line((.09, .40), (.10, .24), (.09, .04), wide=.85)
    for k in range(3):
        d.dot(.115, .36-.085*k, 2.3 if d.fine else 1.5)
    d.hatch([(-.33, .25), (.33, .25)], [(-.36, .10), (.36, .10)], 7, dark=.5)
    d.hatch([(-.215, .54), (-.16, .83)], [(-.12, .56), (-.08, .78)], 5)


def girdle(d, **_):
    """A strap rolled up, with its buckle, and the purse that hangs on it."""
    for r in (.31, .24):
        cloth(d, 'leather', [(-.09+r*np.cos(k), .62+r*.86*np.sin(k)) for k in np.linspace(0, 2*np.pi, 17)[:-1]])
        d.ring(-.09, .62, r, tall=.86)
    d.hollow([(-.09+.17*np.cos(k), .62+.147*np.sin(k)) for k in np.linspace(0, 2*np.pi, 17)[:-1]])
    d.ring(-.09, .62, .175, tall=.86)
    d.line((-.22, .585), (-.09, .485), (.05, .55), wide=.8, dark=.8)
    end = [(.18, .735), (.30, .64), (.36, .46), (.37, .28), (.31, .27), (.295, .44), (.235, .57), (.14, .64)]
    cloth(d, 'leather', end)
    d.line(*end)
    for y in (.56, .48, .40):
        d.dot(.30 if y > .5 else .333, y, 1.5 if not d.fine else 2.2)
    d.shape('grey', [(.26, .30), (.42, .30), (.42, .15), (.26, .15)], .85, False)
    d.shape('ochre', [(.295, .265), (.385, .265), (.385, .185), (.295, .185)], .1, False, wide=.8, body=False)
    d.line((.34, .285), (.342, .165), wide=1.)
    bag = [(-.23, .40), (-.34, .22), (-.33, .07), (-.17, .02), (.0, .06), (.025, .20), (-.07, .40)]
    d.shape('ochre', bag, .85)
    d.line((-.25, .385), (-.15, .35), (-.05, .385), wide=1.)
    d.line((-.31, .27), (-.15, .20), (.0, .27), wide=.9)
    d.dot(-.15, .205, 2.4 if d.fine else 1.7)
    d.hatch([(-.32, .07), (-.02, .06)], [(-.28, .15), (-.03, .16)], 5)


# Armour

def aketon(d, **_):
    shirt(d, 'white', long=.10, cuff=True, skirt=.33)
    for x in np.linspace(-.17, .17, 8 if d.fine else 6):
        k = x/.17
        d.line((x*.95, .88-.02*abs(k)), (x*1.1, .48), (x*1.75, .11), wide=.72, dark=.85)
    for m in (-1, 1):
        for t in (.33, .67):
            a, b = np.array([.29, .83]), np.array([.455, .40])
            c, e = np.array([.215, .70]), np.array([.355, .37])
            p, q = a+(c-a)*t, b+(e-b)*t
            d.line((m*p[0], p[1]), (m*q[0], q[1]), wide=.65, dark=.75)
    for k in range(5):
        d.line((-.02, .82-.075*k), (.03, .82-.075*k), wide=1.)


def rings(d, box, turn=0., about=(0, 0), step=.052):
    """Rows of small bows for mail."""
    x0, y0, x1, y1 = box
    for i, y in enumerate(np.arange(y0, y1, step*.86)):
        for x in np.arange(x0+(i % 2)*step/2, x1, step):
            q = turned([(x, y), (x+step*.45, y+step*.55), (x+step*.9, y)], about, turn) if turn else [(x, y), (x+step*.45, y+step*.55), (x+step*.9, y)]
            d.line(*q, wide=.62, dark=.78)


def mail_shirt(d, **_):
    step = .040 if d.fine else .072
    body = [(-.11, .94), (-.23, .88), (-.24, .60), (-.26, .16), (0, .13), (.26, .16), (.24, .60), (.23, .88), (.11, .94), (0, .86)]
    for m in (-1, 1):
        arm = [(m*x, y) for x, y in ((.18, .90), (.31, .82), (.41, .58), (.30, .53), (.225, .67))]
        d.area('grey', arm, .8)
        d.line(*arm[:3])
        d.corners(arm[2], arm[3], wide=1.)
        d.line(*arm[3:])
        for i, y in enumerate(np.arange(.585, .82, step*.86)):
            low, high = .245+(.78-y)*.18, .325+(.80-y)*.33
            for x in np.arange(low+(i % 2)*step/2, high-step*.8, step):
                d.line((m*x, y), (m*(x+step*.45), y+step*.5), (m*(x+step*.9), y), wide=.62, dark=.78)
    d.area('grey', body, .8)
    for i, y in enumerate(np.arange(.165, .88, step*.86)):
        w = .235+.02*max(0, (.60-y)/.44)
        for x in np.arange(-w+(i % 2)*step/2, w-step*.8, step):
            if abs(x+step*.45) < .06+(.93-y)*1.6 and y > .80:
                continue
            d.line((x, y), (x+step*.45, y+step*.5), (x+step*.9, y), wide=.62, dark=.78)
    d.line(*body[:4])
    d.line(*body[3:6], round_=True)
    d.line(*body[5:9])
    d.line(body[0], body[-1], body[-2])
    d.line((0, .86), (.004, .72), wide=.9)


def bascinet(d, **_):
    step = .038 if d.fine else .068
    collar = [(-.23, .46), (-.35, .30), (-.42, .10), (-.20, .035), (0, .02), (.20, .035), (.42, .10), (.35, .30), (.23, .46)]
    d.area('grey', collar, .7)
    for i, y in enumerate(np.arange(.055, .45, step*.86)):
        w = .245+(.46-y)*.44
        for x in np.arange(-w+(i % 2)*step/2, w-step*.6, step):
            if y < .09 and abs(x) > .25:
                continue
            d.line((x, y), (x+step*.45, y+step*.5), (x+step*.9, y), wide=.62, dark=.78)
    d.line(*collar)
    bowl = [(-.245, .44), (-.25, .66), (-.15, .87), (.0, .985), (.15, .87), (.25, .66), (.245, .44), (.0, .40)]
    d.shape('grey', bowl, .95)
    face = [(-.145, .42), (-.155, .60), (-.09, .72), (0, .75), (.09, .72), (.155, .60), (.145, .42), (0, .36)]
    cloth(d, 'dark', face)
    d.line(*face, face[0])
    d.line((0, .98), (.004, .76), wide=.9)
    d.hatch([(-.24, .54), (-.12, .88)], [(-.16, .56), (-.07, .82)], 6)
    for k in np.linspace(0, 1, 6):
        d.dot(-.20+.40*k, .435-.045*np.sin(np.pi*k), 1.3 if not d.fine else 2.)


# Fire

def torch(d, **_):
    d.rod((-.23, .02), (.06, .66), (.026, .034), 'ochre', .8)
    d.hatch([(-.20, .06), (.04, .60)], [(-.17, .045), (.075, .585)], 6)
    head = [(.0, .62), (-.02, .74), (.05, .88), (.13, .92), (.205, .85), (.20, .73), (.12, .60)]
    d.shape('umber', head, 1.)
    for k in range(4):
        d.line((.0+.02*k, .67+.065*k), (.10+.02*k, .635+.06*k), (.19+.004*k, .70+.05*k), wide=.8)


def stump(d, **_):
    d.rod((-.23, .10), (.12, .72), (.026, .032), 'ochre', .8)
    d.shape('umber', [(.05, .66), (.06, .76), (.13, .84), (.17, .80), (.20, .83), (.205, .74), (.14, .64)], 1.)
    d.hatch([(.07, .70), (.16, .80)], [(.14, .66), (.20, .76)], 5, dark=1., wide=1.1)


def lantern(d, lit=False, **_):
    d.line((-.10, .84), (-.12, .94), (0, .99), (.12, .94), (.10, .84), wide=1.1)
    d.shape('umber', [(-.20, .70), (0, .87), (.20, .70)], .85, False)
    d.shape('umber', [(-.22, .72), (.22, .72), (.22, .66), (-.22, .66)], .85, False)
    d.area('ochre', [(-.19, .66), (.19, .66), (.19, .12), (-.19, .12)], .45, False)
    d.shape('white', [(-.026, .15), (-.026, .38), (.026, .38), (.026, .15)], .9, False, body=False, wide=.9)
    d.line((0, .38), (.004, .42), wide=.9)
    if lit:
        d.shape('red', [(0, .41), (-.032, .47), (.004, .58), (.034, .47)], .7, wide=.9, body=False)
    for x in (-.19, -.07, .07, .19):
        d.line((x, .66), (x, .12), wide=1.25 if abs(x) > .1 else .95)
    d.shape('umber', [(-.225, .13), (.225, .13), (.225, .05), (-.225, .05)], .85, False)
    d.hatch([(-.18, .62), (-.18, .18)], [(-.09, .62), (-.09, .18)], 4, dark=.45)


# Food

def loaf(d, white=False, **_):
    p = [(-.41, .30), (-.40, .47), (-.24, .64), (0, .70), (.24, .64), (.40, .47), (.41, .30), (.22, .185), (0, .16), (-.22, .185)]
    d.area('ochre', p, .55 if white else 1.)
    if not white:
        d.tint('umber', p, .62)
        d.tint('ochre', [(-.30, .47), (-.16, .60), (.04, .65), (.20, .60), (.05, .52), (-.16, .44)], .6)
    d.line(*p, p[0])
    d.line((-.40, .34), (-.22, .235), (0, .21), (.22, .235), (.40, .34), wide=.85, dark=.85)
    if white:
        d.line((-.26, .55), (0, .46), (.27, .535), wide=1.1)
        d.line((-.13, .40), (.02, .50), (.10, .665), wide=1.1)
    else:
        for x in (-.18, 0., .18):
            d.line((x-.05, .40), (x, .50), (x+.07, .61-.25*abs(x)), wide=1.15)
        for a, b in ((-.29, .42), (-.08, .34), (.09, .38), (.30, .43), (.10, .28), (-.17, .29)):
            d.dot(a, b, 1.1 if not d.fine else 1.8, dark=.7)
    d.hatch([(-.36, .30), (.36, .30)], [(-.32, .24), (.32, .24)], 9, dark=.5)


def cheese(d, **_):
    side = [(-.40, .48), (-.40, .27), (-.22, .15), (.02, .12), (.02, .33), (-.20, .37)]
    d.area('ochre', side, .75, False)
    top = [(-.40, .50), (-.24, .62), (0, .66), (.24, .62), (.40, .50), (.02, .345), (-.22, .385)]
    d.area('ochre', [(-.40, .50), (-.24, .62), (0, .66), (.24, .62), (.40, .50), (.20, .43), (.02, .50), (.02, .34), (-.20, .375)], .5)
    # where a piece has been cut out of it
    d.shape('white', [(.02, .50), (.02, .13), (.10, .135), (.10, .46)], .8, False, body=False, wide=.9)
    d.shape('white', [(.06, .50), (.40, .49), (.40, .27), (.08, .20)], .75, False, wide=.95)
    d.line((-.40, .50), (-.24, .62), (0, .66), (.24, .62), (.40, .50))
    d.line((.40, .49), (.405, .27), wide=1.)
    d.line((-.40, .50), (-.22, .385), (.02, .345))
    d.line((-.40, .50), (-.40, .27), (-.22, .15), (.02, .12), (.09, .14), (.40, .27))
    d.hatch([(-.39, .46), (-.02, .31)], [(-.39, .28), (-.02, .15)], 8, dark=.5)
    for a, b in ((.17, .38), (.27, .41), (.22, .29), (.33, .34)):
        d.ring(a, b, .014, wide=.7)


def ale_cup(d, full=1., **_):
    """A turned cup, full to the brim or not."""
    p = [(-.29, .70), (-.27, .40), (-.18, .17), (0, .12), (.18, .17), (.27, .40), (.29, .70), (0, .62)]
    d.area('ochre', p, .95)
    d.tint('umber', p, .35)
    d.line(*p[:7])
    d.ring(0, .70, .29, 'umber', .75, tall=.30)
    k = .45+.55*full
    x = lambda a, b: (a*k, .70-.055*(1-full)+(b-.70)*k)
    d.area('white', [x(*q) for q in ((-.24, .705), (-.10, .75), (.10, .755), (.24, .705), (.08, .65), (-.10, .65))], .9, body=False)
    for a, b in ((-.12, .70), (-.02, .72), (.09, .695), (.0, .675), (-.17, .715), (.16, .71))[:int(6*full+.5)]:
        d.ring(*x(a, b), .024, wide=.6, tall=.6, dark=.7)
    d.shape('umber', [(-.14, .15), (-.18, .05), (.18, .05), (.14, .15)], .7, False)
    d.line((-.27, .46), (0, .385), (.27, .46), wide=.8, dark=.8)
    d.line((-.265, .42), (0, .345), (.265, .42), wide=.8, dark=.8)
    d.hatch([(.27, .56), (.17, .20)], [(.17, .52), (.09, .18)], 6)


def bacon(d, **_):
    """A piece cut across a side of bacon: rind, fat and lean in turn."""
    top, low = [(-.40, .60), (-.20, .69), (.05, .66), (.24, .72), (.41, .66)], [(-.38, .30), (-.18, .36), (.06, .31), (.25, .37), (.42, .31)]
    at = lambda t: [tuple(np.array(a)+(np.array(b)-a)*t) for a, b in zip(top, low)]
    d.area('white', at(0)+at(1)[::-1], 1.)
    for a, b, paint, much in ((0, .09, 'ochre', 1.2), (.30, .48, 'pink', 1.1), (.62, .86, 'pink', 1.1)):
        d.tint(paint, at(a)+at(b)[::-1], much)
    d.tint('red', at(.68)+at(.78)[::-1], .22)
    d.line(*at(0), wide=1.15)
    d.line(*at(1), wide=1.1)
    d.line(top[0], (-.425, .45), low[0])
    d.line(top[-1], (.445, .48), low[-1])
    for t in (.09, .30, .48, .62, .86):
        d.line(*at(t), wide=.75, dark=.85)
    d.hatch(at(0), at(.09), 14, dark=.7)
    d.hatch(at(.32), at(.47), 6, dark=.45)


def salt_beef(d, **_):
    d.shape('white', [(.24, .56), (.38, .66), (.43, .74), (.48, .70), (.47, .64), (.50, .61), (.44, .57), (.32, .48)], .9)
    p = [(-.40, .40), (-.34, .60), (-.12, .71), (.14, .68), (.30, .56), (.31, .40), (.18, .24), (-.08, .16), (-.32, .22)]
    cloth(d, 'meat', p)
    d.line(*p, p[0])
    d.ring(-.20, .40, .085, 'white', .9, tall=1.1, wide=.9)
    d.line((-.30, .53), (-.10, .60), (.12, .57), (.24, .46), wide=.8)
    d.line((-.30, .28), (-.06, .235), (.14, .32), (.22, .42), wide=.8)
    d.line((-.05, .47), (.06, .48), (.14, .43), wide=.75)
    d.hatch([(.29, .50), (.02, .19)], [(.19, .46), (.02, .27)], 6)


# Tools and goods

def whetstone(d, **_):
    d.line((.23, .74), (.30, .88), (.16, .94), (.10, .82), (.20, .72), wide=.95)
    q = [(-.40, .20), (.20, .78), (.32, .68), (-.28, .10)]
    d.area('grey', q, .9, False)
    d.area('grey', [(-.40, .20), (-.28, .10), (-.28, .02), (-.41, .12)], .55, False)
    d.area('grey', [(-.28, .10), (.32, .68), (.32, .59), (-.28, .02)], .55, False)
    d.corners(*q, q[0])
    d.corners((-.40, .20), (-.41, .12), (-.28, .02), (-.28, .10))
    d.corners((-.28, .02), (.32, .59), (.32, .68))
    d.ring(.215, .70, .022, 'umber', .9)
    d.hatch([(-.26, .06), (.30, .60)], [(-.26, .02), (.30, .56)], 9, dark=.6)
    d.hatch([(-.30, .20), (.12, .60)], [(-.24, .17), (.17, .565)], 5, dark=.4)


def sickle(d, **_):
    t = np.radians(np.linspace(-62, 192, 20))
    out = [(-.02+.36*np.cos(a), .58+.36*np.sin(a)) for a in t]
    thick = np.linspace(.050, .003, 20)
    inn = [(-.02+(.36-.012-k*1.25)*np.cos(a), .58+(.36-.012-k*1.25)*np.sin(a)) for a, k in zip(t, thick)]
    d.area('grey', out+inn[::-1], .95)
    d.line(*out[::3], out[-1], wide=1.15)
    d.line(*inn[::3], inn[-1], wide=1.)
    for a, b in list(zip(inn, out))[2:-3:1 if d.fine else 2]:
        d.line(a, tuple(np.array(a)+(np.array(b)-a)*.42), wide=.6, dark=.7)
    d.rod((.135, .265), (-.10, .02), (.034, .044), 'ochre', .9)
    d.line((.155, .245), (.10, .29), wide=1.7)
    d.hatch([(.10, .20), (-.08, .02)], [(.13, .18), (-.05, .0)], 4)


def hatchet(d, **_):
    d.rod((-.26, .03), (.13, .87), (.030, .026), 'ochre', .85)
    d.hatch([(-.22, .10), (.08, .74)], [(-.19, .085), (.11, .725)], 6)
    head = [(.02, .82), (.18, .885), (.21, .79), (.40, .70), (.445, .53), (.40, .44), (.31, .47), (.19, .62), (.065, .705)]
    d.area('grey', head, .95, False)
    d.corners(*head[:3])
    d.line(*head[2:4], wide=1.1)
    d.line((.40, .70), (.45, .60), (.44, .50), (.40, .44), wide=1.2)
    d.line(*head[5:8], wide=1.1)
    d.corners(*head[7:], head[0])
    d.line((.36, .69), (.405, .59), (.395, .50), (.355, .45), wide=.7, dark=.8)
    d.hatch([(.08, .72), (.17, .64)], [(.12, .80), (.20, .74)], 4)


def candle(d, **_):
    d.line((-.115, .88), (-.06, .95), (.05, .955), (.115, .88), wide=1.)
    for x, k in ((-.115, 0.), (.115, .03)):
        d.area('white', [(x-.052, .86-k), (x+.052, .86-k), (x+.062, .10+k), (x-.062, .10+k)], 1., False)
        d.tint('ochre', [(x+.01, .84), (x+.05, .84), (x+.06, .11+k), (x+.01, .11+k)], .35, False)
        d.line((x-.052, .86-k), (x-.045, .885-k), (x+.045, .885-k), (x+.052, .86-k), wide=.9)
        d.line((x-.052, .86-k), (x-.064, .10+k))
        d.line((x+.052, .86-k), (x+.064, .10+k))
        d.line((x-.064, .10+k), (x, .075+k), (x+.064, .10+k))
        d.line((x-.02, .80), (x-.024, .66), (x-.012, .62), wide=.7, dark=.7)
        d.line((x+.025, .70), (x+.024, .50), (x+.036, .46), wide=.7, dark=.7)


def clay_pot(d, big=False, **_):
    colour = 'brown' if big else 'clay'
    if big:
        for m in (-1, 1):
            d.line((m*.24, .70), (m*.41, .66), (m*.40, .50), (m*.32, .45), wide=1.9)
            d.line((m*.24, .655), (m*.355, .63), (m*.35, .52), wide=.9)
    p = [(-.20, .72), (-.23, .66), (-.35, .46), (-.33, .22), (-.18, .07), (0, .05), (.18, .07), (.33, .22), (.35, .46), (.23, .66), (.20, .72)]
    if big:
        p = [(x*(1.02 if y < .6 else 1.08), y) for x, y in p]
    cloth(d, colour, p)
    d.line(*p)
    d.line((-.235, .665), (0, .625), (.235, .665), wide=.9)
    for q in ([(-.27, .74), (-.26, .69), (0, .655), (.26, .69), (.27, .74), (.12, .82), (0, .84), (-.12, .82)], [(-.05, .82), (-.06, .89), (0, .92), (.06, .89), (.05, .82)]):
        cloth(d, colour, q)
        d.line(*q, q[0])
    for y, w in ((.47, .345), (.43, .345)):
        d.line((-w, y), (0, y-.05), (w, y), wide=.75, dark=.8)
    if big:
        d.line(*[(x, .455-.05*np.cos(x/.36*np.pi/2)+.022*(-1)**i) for i, x in enumerate(np.linspace(-.33, .33, 12))], wide=.7, dark=.75)
    d.hatch([(.34, .42), (.16, .08)], [(.22, .38), (.09, .11)], 8)


def bowl(d, **_):
    p = [(-.38, .46), (-.32, .26), (-.16, .13), (0, .115), (.16, .13), (.32, .26), (.38, .46), (0, .40)]
    d.area('ochre', p, .95)
    d.line(*p[:7])
    d.shape('ochre', [(-.13, .13), (-.16, .06), (.16, .06), (.13, .13)], .8, False)
    d.shape('ochre', [(-.40, .50), (-.39, .44), (0, .385), (.39, .44), (.40, .50), (.24, .63), (0, .67), (-.24, .63)], .75)
    d.shape('umber', [(-.045, .66), (-.065, .73), (0, .77), (.065, .73), (.045, .66)], .6)
    for r in (.62, .34):
        d.line((-.39*r, .475+.13*(1-r)), (0, .43+.20*(1-r)), (.39*r, .475+.13*(1-r)), wide=.7, dark=.7)
    d.line((-.35, .34), (0, .27), (.35, .34), wide=.75, dark=.75)
    d.hatch([(.36, .38), (.14, .14)], [(.26, .36), (.09, .18)], 7)


def box(d, **_):
    """A round box turned from one piece, with its lid beside it."""
    d.area('ochre', [(-.30, .56), (-.29, .18), (-.12, .09), (.12, .09), (.29, .18), (.30, .56), (0, .47)], .95)
    d.line((-.30, .56), (-.29, .18), (-.12, .09), (.12, .09), (.29, .18), (.30, .56))
    d.shape('ochre', [(-.34, .70), (-.335, .56), (-.14, .47), (.14, .47), (.335, .56), (.34, .70), (0, .60)], .85)
    d.ring(0, .70, .34, 'ochre', .7, tall=.30)
    d.ring(0, .705, .22, tall=.30, wide=.7, dark=.75)
    d.ring(0, .725, .05, 'umber', .6, tall=.7)
    for y in (.34, .30):
        d.line((-.295, y), (0, y-.095), (.295, y), wide=.8, dark=.8)
    d.hatch([(.29, .48), (.28, .20)], [(.17, .42), (.16, .16)], 6)
    d.line((-.20, .33), (-.17, .24), wide=.6, dark=.6)


def pouch(d, colour='leather', herbs=True, **_):
    if herbs:
        for x, h in ((-.08, .97), (.0, 1.), (.09, .95)):
            d.line((x*.6, .74), (x, h-.05), wide=.9)
            for k in (.80, .86, .92):
                for m in (-1, 1):
                    d.shape('green', [(x*k, k), (x*k+m*.045, k+.035), (x*k+m*.02, k-.005)], .8, wide=.6, body=False)
    p = [(-.11, .72), (-.14, .66), (-.30, .48), (-.35, .26), (-.24, .09), (0, .05), (.24, .09), (.35, .26), (.30, .48), (.14, .66), (.11, .72)]
    cloth(d, colour, p)
    d.line(*p)
    frill = [(-.11, .70), (-.19, .80), (-.08, .78), (0, .82), (.08, .78), (.19, .80), (.11, .70), (0, .675)]
    cloth(d, colour, frill)
    d.line(*frill, frill[0])
    d.line((-.15, .665), (0, .635), (.15, .665), wide=1.4)
    d.line((-.13, .655), (-.27, .58), (-.30, .66), (-.22, .70), wide=.9)
    d.line((.13, .655), (.28, .56), (.36, .60), (.40, .52), wide=.9)
    for x in (-.09, -.03, .04, .10):
        d.line((x, .64), (x*2.1, .50), wide=.75, dark=.8)
    d.hatch([(.34, .34), (.12, .07)], [(.22, .32), (.07, .12)], 7)


def fleece(d, **_):
    """Rolled up and tied in the middle, with its locks lying over each other."""
    side = [(.0, .69), (.12, .76), (.30, .74), (.43, .60), (.45, .42), (.38, .25), (.22, .17), (.07, .18), (0, .23)]
    whole = [*side, *mirrored(side)[::-1][1:-1]]
    d.area('white', whole, .8)
    d.tint('ochre', whole, .26)
    for m in (-1, 1):
        d.line(*[(m*x, y) for x, y in side])
        for x, y, turn in ((.10, .63, .5), (.20, .66, .2), (.32, .60, -.3), (.13, .50, .9), (.24, .52, .4), (.37, .47, -.2), (.10, .36, 1.1), (.21, .38, .6),
                           (.33, .35, .1), (.15, .26, .8), (.27, .25, .5)):
            a = np.linspace(-.6, 2.6, 6)
            r = .052*(1.-.22*np.linspace(0, 1, 6))
            curl = [(m*(x+q*np.cos(t+turn)), y+.8*q*np.sin(t+turn)) for t, q in zip(a, r)]
            d.line(*curl, wide=.8, dark=.75)
            if d.fine:
                d.line(*[(px, py-.018) for px, py in curl[1:4]], wide=.55, dark=.5)
    rope = [(-.028, .70), (-.036, .46), (-.026, .22), (.026, .22), (.036, .46), (.028, .70)]
    d.shape('ochre', rope, .55)
    for y in np.arange(.26, .69, .055):
        d.line((-.030, y), (.030, y+.035), wide=.8)
    d.line((.02, .245), (.07, .15), (.05, .08), wide=1.1)
    d.line((-.02, .245), (-.08, .17), (-.10, .10), wide=1.1)


def tally_stick(d, foot, head, cuts, half=.034, seed=0):
    """A flat split stick with cuts along its left edge."""
    foot, head = np.array(foot, 'f8'), np.array(head, 'f8')
    way = (head-foot)/np.linalg.norm(head-foot)
    side = np.array((-way[1], way[0]))
    long = np.linalg.norm(head-foot)
    left = [foot+side*half]
    for at, wide in cuts:
        left += [foot+way*(at-wide)*long+side*half, foot+way*at*long+side*half*.30, foot+way*(at+wide)*long+side*half]
    left += [head+side*half]
    edge = [tuple(p) for p in [*left, head-side*half, foot-side*half]]
    d.area('ochre', edge, .72, False)
    d.tint('umber', edge, .14, False)
    d.line(*edge, edge[0], round_=False)
    for k in ((-.35, .06, .94), (-.05, .45, .97), (-.7, .10, .60)) if d.fine else ((-.4, .08, .92),):
        a, b = foot+way*long*k[1]-side*half*-k[0], foot+way*long*k[2]-side*half*-k[0]
        d.line(tuple(a), tuple(b), wide=.6, dark=.55)


def tally(d, **_):
    """The two halves of one stick, with the cuts for shillings and pence across both."""
    for y, shift, cut in ((.60, 0., .20), (.36, .0, .0)):
        at = lambda u, v: (-.45+u*.90+.0*v, y+v+.12*(u-.5))
        top = [at(0, .075), at(1, .075)]
        q = [at(0, .075), at(1., .075), at(1., -.075), at(cut, -.075), at(cut, -.01) if cut else at(0, -.075), at(0, -.01) if cut else at(0, .0)]
        d.shape('ochre', q, 1., False)
        for u, w in ((.42, .020), (.50, .020), (.58, .020), (.70, .006), (.75, .006), (.80, .006), (.85, .006)):
            s = 1 if y > .5 else 1
            if w > .01:
                d.shape('umber', [at(u-w, s*.075), at(u, s*.012), at(u+w, s*.075)], 1.5, False, body=False, wide=.9)
            else:
                d.line(at(u, s*.075), at(u, s*.02), wide=1.3)
        d.hatch([at(.05, -.05), at(.95, -.05)], [at(.12, -.045), at(1., -.045)], 5, dark=.45)
    d.ring(-.385, .562, .016, 'umber', 1.4, wide=.8)
    d.line((-.385, .562), (-.46, .47), (-.42, .40), (-.40, .325), wide=.9)


def tally_bundle(d, **_):
    rng = np.random.default_rng(7)
    for k, x in enumerate((-.20, .19, -.12, .11, -.03, .04)):
        cuts = [(float(a), .016) for a in np.cumsum(rng.uniform(.045, .06, 3))+.60]+[(float(a), .007) for a in np.cumsum(rng.uniform(.028, .035, 4))+.10]
        tally_stick(d, (x*.86, .10+.03*(k % 3)), (x*1.25, .86+.035*(k % 2)), sorted(cuts), .040)
    for y in (.47, .505):
        d.line((-.235, y), (-.08, y-.022), (.08, y-.022), (.235, y+.004), wide=1.8)
    d.line((.03, .465), (.12, .40), (.10, .32), wide=1.2)
    d.line((.03, .465), (-.05, .39), (-.02, .30), wide=1.2)
    d.dot(.03, .468, 2.4 if d.fine else 1.8)


def purse(d, **_):
    pouch(d, 'leather', herbs=False)
    for x, y in ((-.36, .06), (-.24, .025), (.33, .03)):
        d.shape('grey', [(x+.055*np.cos(a), y+.03+.041*np.sin(a)) for a in np.linspace(0, 2*np.pi, 13)[:-1]], 1.1, wide=.9)
        d.line((x-.03, y+.03), (x+.03, y+.03), wide=.7)


def bottle(d, **_):
    """A leather bottle with a wooden stopper and its strap."""
    d.line((-.27, .52), (-.43, .60), (-.44, .30), (-.28, .13), wide=2.4)
    d.line((.27, .52), (.42, .58), (.44, .30), (.28, .13), wide=2.4)
    side = [(.075, .84), (.08, .73), (.17, .64), (.27, .52), (.30, .32), (.27, .10), (.20, .05), (0, .035)]
    whole = [*side, *mirrored(side)[::-1][1:]]
    cloth(d, 'leather', whole)
    d.line(*side)
    d.line(*mirrored(side))
    d.shape('ochre', [(-.085, .84), (-.085, .92), (-.05, .945), (.05, .945), (.085, .92), (.085, .84)], .65)
    d.line((-.085, .775), (0, .762), (.085, .775), wide=1.2)
    d.line((-.085, .75), (0, .738), (.085, .75), wide=1.2)
    for m in (-1, 1):
        inner = [(m*.14, .60), (m*.225, .50), (m*.25, .32), (m*.225, .13)]
        for a, b in zip(inner[:-1], inner[1:]):
            for t in np.linspace(.1, .9, 5 if d.fine else 3):
                p = np.array(a)*(1-t)+np.array(b)*t
                d.line((p[0], p[1]-.012), (p[0], p[1]+.012), wide=.8)
        d.shape('umber', [(m*.27, .50), (m*.32, .50), (m*.32, .42), (m*.285, .42)], .8, False, wide=.8, body=False)
    d.hatch([(.22, .44), (.20, .10)], [(.08, .42), (.08, .09)], 8)


def bit(d, **_):
    """Two bars that meet in the middle, a ring at each side, and a cheek of leather."""
    for m in (-1, 1):
        d.line((m*.02, .52), (m*.14, .565), (m*.27, .53), wide=2.6)
        d.ring(m*.35, .50, .125, wide=2., tall=1.15)
        d.ring(m*.35, .50, .098, wide=.8, tall=1.15)
        d.rod((m*.37, .63), (m*.27, .93), .030, 'umber', .7)
        d.dot(m*.30, .85, 1.6 if not d.fine else 2.4)
        d.rod((m*.36, .37), (m*.24, .10), .030, 'umber', .7)
    d.ring(0, .52, .030, wide=1.4)


def stirrups(d, **_):
    for x, y in ((-.19, .16), (.19, .06)):
        f = lambda a, b: (x+a, y+b)
        d.rod(f(0, .44), f(.0, .82), .034, 'umber', .7)
        d.dot(*f(0, .74), 1.6 if not d.fine else 2.4)
        out = [f(-.165, .03), f(-.155, .25), f(-.065, .43), f(.065, .43), f(.155, .25), f(.165, .03)]
        inn = [f(-.12, .055), f(-.115, .235), f(-.045, .375), f(.045, .375), f(.115, .235), f(.12, .055)]
        d.area('grey', out+inn[::-1], .95)
        d.line(*out)
        d.line(*inn)
        d.shape('grey', [f(-.18, .06), f(.18, .06), f(.18, .0), f(-.18, .0)], .95, False)
        d.hatch([f(-.16, .055), f(.16, .055)], [f(-.16, .01), f(.16, .01)], 5)


def faggot(d, **_):
    rng = np.random.default_rng(5)
    sticks = 15
    a, b = np.array([-.42, .24]), np.array([.40, .62])
    n = np.array([-.42, .905])
    for i, k in enumerate(np.linspace(-1, 1, sticks)):
        r = .165*np.cos(k*.4)
        p = a+n*k*r*1.25+rng.normal(size=2)*(.035, .012)
        q = b+n*k*r*1.35+rng.normal(size=2)*(.045, .02)
        m = .5*(a+b)+n*k*r*.92
        d.area('ochre' if i % 3 else 'umber', [tuple(p+n*.017), tuple(m+n*.016), tuple(q+n*.013), tuple(q-n*.013), tuple(m-n*.016), tuple(p-n*.017)], .85)
        d.line(tuple(p+n*.017), tuple(m+n*.016), tuple(q+n*.013), wide=.8)
        d.line(tuple(p-n*.017), tuple(m-n*.016), tuple(q-n*.013), wide=.8)
        d.ring(*p, .018, 'white', .8, wide=.8)
        if i % 4 == 1:
            d.line(tuple(q), tuple(q+(.07, .06)), wide=.8)
            d.shape('green', [tuple(q+(.05, .045)), tuple(q+(.12, .05)), tuple(q+(.13, .11)), tuple(q+(.07, .10))], .7, wide=.6, body=False)
    for t in (.30, .68):
        c = a+(b-a)*t
        d.line(tuple(c+n*.19+(-.015, 0)), tuple(c+n*.0+(.035, -.01)), tuple(c-n*.19+(-.01, 0)), wide=2.2)
        d.line(tuple(c+n*.19+(.018, 0)), tuple(c+n*.0+(.068, -.01)), tuple(c-n*.19+(.022, 0)), wide=1.2)
        d.line(tuple(c+(.04, .0)), tuple(c+(.09, .07)), tuple(c+(.12, .05)), wide=1.1)


# Swords, with the hilt below on the left and the point above on the right

def sword(d, blade=.70, half=(.030, .012), fuller=(.0, .62), grip=.13, guard='straight', cross=.13, pommel='wheel', wrap=True, **_):
    """Broader than in truth, so that one knows them apart when they are small."""
    a = np.array([-.465, .02])
    w = np.array([.735, .678])
    n = np.array([-w[1], w[0]])
    at = lambda u, v=0.: tuple(a+w*u*1.32+n*v*(1.60 if abs(v) < .06 else 1.30))
    g0, g1 = .055, .055+grip
    tip = g1+blade
    h0, h1 = half
    edge = lambda s: [at(g1, s*h0), at(g1+blade*.55, s*(h0+h1)*.53), at(g1+blade*.86, s*h1), at(tip)]
    d.area('grey', edge(1)+edge(-1)[::-1], .80)
    d.line(*edge(1), wide=1.05)
    d.line(*edge(-1), wide=1.05)
    if fuller[1]:
        f0, f1 = g1+.01, g1+blade*fuller[1]
        for v in ((-.006, .006) if fuller[0] == 0. else (0.,)):
            d.line(at(f0, v*h0/.03), at(f1, v*.5), wide=.65, dark=.8)
    if fuller[0]:
        d.line(at(g1+blade*fuller[0]*.0+.01), at(tip-.01), wide=.65, dark=.8)
    d.area('umber', [at(g0, .017), at(g1, .020), at(g1, -.020), at(g0, -.017)], .95, False)
    d.line(at(g0, .017), at(g1, .020))
    d.line(at(g0, -.017), at(g1, -.020))
    if wrap:
        for k in np.linspace(g0+.012, g1-.012, max(4, int(grip/.022))):
            d.line(at(k, .017), at(k+.010, -.018), wide=.8)
    c = cross
    if guard == 'straight':
        q = [at(g1-.014, c), at(g1+.014, c), at(g1+.012, 0), at(g1+.014, -c), at(g1-.014, -c), at(g1-.012, 0)]
    elif guard == 'bowed':
        q = [at(g1+.040, c), at(g1+.062, c*.92), at(g1+.016, 0), at(g1+.062, -c*.92), at(g1+.040, -c), at(g1-.014, 0)]
    else:                                               # its arms widen to the ends
        q = [at(g1-.020, c), at(g1+.022, c), at(g1+.010, 0), at(g1+.022, -c), at(g1-.020, -c), at(g1-.010, 0)]
    d.area('grey', q, .95, False)
    d.line(q[5], q[0], wide=1.1)
    d.line(q[0], q[1], q[2], wide=1.1, round_=False)
    d.line(q[2], q[3], q[4], wide=1.1, round_=False)
    d.line(q[4], q[5], wide=1.1)
    if pommel == 'wheel':
        d.ring(*at(.020), .044, 'grey', .95)
        d.ring(*at(.020), .020, wide=.8)
    elif pommel == 'nut':
        d.shape('grey', [at(.052, .034), at(.030, .050), at(-.002, .034), at(-.012, 0), at(-.002, -.034), at(.030, -.050), at(.052, -.034)], .95)
    else:                                               # a pear
        d.shape('grey', [at(.055, .016), at(.018, .038), at(-.016, .026), at(-.024, 0), at(-.016, -.026), at(.018, -.038), at(.055, -.016)], .95)
    d.nicks = [at(g1+blade*t, s*(h0+(h1-h0)*t)) for t, s in ((.34, 1), (.58, -1), (.72, 1), (.22, -1), (.47, 1), (.83, -1))]


def castile(d, **_):
    sword(d, blade=.80, half=(.030, .010), grip=.105, guard='bowed', cross=.115, pommel='wheel')


def durham(d, **_):
    sword(d, blade=.62, half=(.036, .022), fuller=(.0, .78), grip=.115, guard='straight', cross=.120, pommel='nut')


def forfeit(d, **_):
    sword(d, blade=.78, half=(.040, .032), fuller=(.0, .50), grip=.135, guard='wide', cross=.135, pommel='wheel')


def long_sword(d, **_):
    sword(d, blade=.80, half=(.028, .007), fuller=(1., .0), grip=.205, guard='straight', cross=.150, pommel='pear')


def scabbard(d, **_):
    a, w = np.array([-.34, .14]), np.array([.735, .678])
    n = np.array([-w[1], w[0]])
    at = lambda u, v=0.: tuple(a+w*u+n*v)
    q = [at(0, .046), at(.50, .036), at(.86, .020), at(.90, 0), at(.86, -.020), at(.50, -.036), at(0, -.046)]
    d.area('umber', q, .95)
    d.line(*q[:4])
    d.line(*q[3:])
    d.line(q[-1], q[0])
    d.shape('grey', [at(.0, .049), at(.07, .047), at(.07, -.047), at(.0, -.049)], .9, False)
    d.shape('grey', [at(.78, .027), at(.865, .020), at(.905, 0), at(.865, -.020), at(.78, -.027)], .9)
    belt = [at(.10, .045), at(.06, .20), at(.16, .36), at(.34, .33), at(.36, .28), at(.18, .30), at(.10, .19), at(.15, .043)]
    d.area('umber', belt, .6)
    d.line(*belt[:4])
    d.line(*belt[4:])
    d.line(belt[3], belt[4])
    b2 = [at(.20, -.041), at(.30, -.16), at(.50, -.22), at(.60, -.16), at(.56, -.13), at(.49, -.18), at(.33, -.125), at(.25, -.040)]
    d.area('umber', b2, .6)
    d.line(*b2[:4])
    d.line(*b2[4:])
    d.shape('grey', [at(.57, -.19), at(.67, -.17), at(.65, -.09), at(.55, -.11)], .9, False)
    for u in (.10, .15, .20, .25):
        d.line(at(u, .046), at(u+.03, -.044), wide=1.1)
    d.hatch([at(.30, -.036), at(.75, -.024)], [at(.30, -.012), at(.75, -.008)], 8)


# Herbs

def bunch(d, draw, dry):
    """Fresh ones stand upright, dried ones hang from a string."""
    if not dry:
        for x, turn, k in ((-.12, 13, .90), (.13, -14, .88), (0, 0, 1.)):
            draw(d, lambda *p: turned([(a*k+x*.4, b*k+.02) for a, b in p], (0, .05), turn), dry)
        return
    d.line((0, .99), (.015, .93), (0, .87), wide=1.)
    for x, turn, k in ((-.1, 200, .74), (.12, 161, .74), (0, 180, .80)):
        draw(d, lambda *p: turned([(a*k+x*.2, b*k+.13) for a, b in p], (0, .515), turn), dry)
    for y in (.855, .835, .815):
        d.line((-.05, y), (0, y-.012), (.05, y), wide=1.1)


def green(dry, much=.8):
    return ('umber', .7) if dry else ('green', much)


def flat_heads(d, f, dry, strange=False):
    """Yarrow, or what looks like it: a stalk with leaves and a flat white head."""
    leaf, much = green(dry)
    d.line(*f((0, .0), (.01, .36), (0, .70)), wide=1.2)
    for y, m in ((.12, 1), (.24, -1), (.36, 1), (.48, -1)):
        if strange:
            # its leaves are cut into broad pieces
            p = f((0, y), (m*.09, y+.02), (m*.20, y+.05), (m*.17, y+.10), (m*.09, y+.09))
            d.shape(leaf, p, much, wide=.7)
            d.line(*f((0, y), (m*.17, y+.07)), wide=.55)
        else:
            d.line(*f((0, y), (m*.09, y+.055), (m*.20, y+.085)), wide=.9)
            for t in np.linspace(.2, 1., 7 if d.fine else 5):
                a, b = m*.20*t, y+.055*t**.8+.03*t
                for s in (-1, 1):
                    d.line(*f((a, b), (a+m*.012, b+s*.034*(1.15-t*.6))), wide=.75)
    for k in np.linspace(-1, 1, 5):
        d.line(*f((0, .68), (k*.10, .77), (k*.17, .83)), wide=.8)
    top = f((-.20, .83), (-.12, .89), (0, .91), (.12, .89), (.20, .83), (.10, .815), (0, .81), (-.10, .815))
    d.shape('white', top, 1., wide=.8)
    rng = np.random.default_rng(3)
    for k in range(16 if d.fine else 7):
        a = -.16+.32*rng.random()
        (q,) = f((a, .835+.05*rng.random()*(1-abs(a)/.2)))
        d.dot(*q, 1.1 if not d.fine else 1.8, dark=.7)


def rosette(d, dry, spikes=True):
    """Broad leaves with ribs in a round, close to the ground."""
    leaf, much = green(dry)
    if dry:
        d.line((0, .99), (.015, .93), (0, .87), wide=1.)
    base = (0, .84) if dry else (0, .12)
    if spikes:
        for turn in (-10, 9, 0):
            turn = turn+180 if dry else turn
            f = lambda *p: turned([(a+base[0], b+base[1]) for a, b in p], base, turn)
            d.line(*f((0, 0), (.0, .60)), wide=.9)
            d.shape('umber', f((-.018, .56), (-.022, .74), (0, .80), (.022, .74), (.018, .56)), .8, wide=.8)
            for k in np.linspace(.58, .77, 5):
                d.line(*f((-.02, k), (.02, k+.012)), wide=.55)
    turns = (74, -74, 46, -46, 17, -17) if not dry else (212, 148, 196, 164, 180)
    for turn in turns:
        f = lambda *p: turned([(a+base[0], b+base[1]) for a, b in p], base, turn)
        k = .60 if not dry else .66
        w = .085 if not dry else .062
        if not spikes:
            w *= 1.25
        d.shape(leaf, f((0, .02), (-w*.45, k*.25), (-w, k*.55), (-w*.7, k*.85), (0, k), (w*.7, k*.85), (w, k*.55), (w*.45, k*.25)), much, wide=.95)
        for v in (-.5, 0, .5):
            d.line(*f((v*.02, .10), (v*w, k*.55), (v*w*.5, k*.90)), wide=.6, dark=.85)
    if dry:
        for y in (.855, .835, .815):
            d.line((-.05, y), (0, y-.012), (.05, y), wide=1.1)


def mugwort(d, f, dry, strange=False):
    leaf, much = green(dry, .85)
    d.line(*f((0, .0), (.01, .40), (0, .95)), wide=1.3, ink='red' if strange and not dry else 'brown')
    for y, m in ((.10, 1), (.20, -1), (.32, 1), (.43, -1), (.54, 1)):
        long = .22-.10*y
        p = [(0, y), (m*long*.35, y+.075), (m*long*.45, y+.03), (m*long*.8, y+.095), (m*long*.78, y+.04), (m*long*1.1, y+.035), (m*long*.75, y-.0), (m*long*.4, y-.005)]
        if strange:
            p = [(0, y), (m*long*.4, y+.06), (m*long*1.05, y+.05), (m*long*.6, y-.005)]
        d.shape(leaf, f(*p), much, round_=strange, wide=.7)
        d.line(*f((0, y), (m*long*.8, y+.035)), wide=.55)
    for y, m in ((.60, 1), (.66, -1), (.72, 1), (.78, -1), (.84, 1)):
        q = (m*.075*(1.5-y), y+.055)
        d.line(*f((0, y), q), wide=.75)
        for t in (.45, 1.) if not d.fine else (.4, .7, 1.):
            (c,) = f((q[0]*t, y+.055*t))
            d.ring(*c, .015, 'ochre', .8, wide=.7)
    (c,) = f((0, .955))
    d.ring(*c, .015, 'ochre', .8, wide=.7)


def elderberries(d, **_):
    d.line((-.02, .98), (.01, .86), (0, .72), wide=1.4, ink='red')
    rng = np.random.default_rng(8)
    ends = []
    for k in np.linspace(-1, 1, 7):
        c = (k*.30, .46-.16*(1-k*k))
        d.line((0, .74), (k*.15, .60), c, wide=.95, ink='red')
        ends += [(c[0]+rng.normal()*.055, c[1]+rng.normal()*.05) for _ in range(6 if d.fine else 4)]
    for x, y in sorted(ends, key=lambda q: -q[1]):
        d.ring(x, y, .038, 'blue', .95, wide=.9)
        d.tint('umber', [(x-.030, y-.02), (x-.03, y+.02), (x+.01, y+.03), (x+.03, y-.01), (x, y-.034)], 1.1)
        d.dot(x+.008, y+.012, .9 if not d.fine else 1.5, dark=.4)
    for m in (-1, 1):
        d.shape('green', [(m*.02, .84), (m*.12, .95), (m*.30, .93), (m*.36, .84), (m*.20, .80)], .85, wide=.8)
        d.line((m*.02, .84), (m*.20, .875), (m*.34, .845), wide=.6)


def sloes(d, **_):
    d.line((-.42, .20), (-.12, .44), (.12, .62), (.40, .86), wide=2.)
    d.line((-.10, .455), (-.17, .66), wide=1.3)
    d.line((.20, .69), (.34, .56), wide=1.2)
    for x, y, r in ((-.02, .36, .092), (.17, .46, .088), (-.26, .50, .085), (.03, .72, .080)):
        d.ring(x, y, r, 'blue', .85)
        d.tint('umber', [(x-.07, y-.05), (x-.03, y+.03), (x+.05, y+.02), (x+.07, y-.03), (x, y-.08)], .55)
        d.line((x-.035, y+.04), (x-.005, y+.058), (x+.03, y+.045), wide=.7)
    for a, b, turn in ((-.30, .32, 100), (.28, .78, 60), (.10, .60, 130)):
        q = turned([(a, b), (a-.05, b+.10), (a, b+.20), (a+.05, b+.10)], (a, b), turn-90)
        d.shape('green', q, .85, wide=.8)
        d.line(q[0], q[2], wide=.55)


# Beasts

def horse(d, colour='brown', mane='waxed', heavy=0., shaggy=False, dapple=False, old=False, **_):
    """A horse that stands and looks to the left."""
    b = .035*heavy
    legs = []
    for x, back, near in ((-.150, False, False), (.265, True, False), (-.215, False, True), (.215, True, True)):
        if back:
            p = [(x-.075, .46), (x+.085, .47), (x+.075, .32), (x+.045, .235), (x+.030, .09), (x+.040, .045), (x+.045, .015), (x-.035, .015), (x-.015, .06), (x-.012, .22), (x-.055, .33)]
        else:
            p = [(x-.055, .45), (x+.065, .45), (x+.042, .27), (x+.024, .22), (x+.022, .08), (x+.034, .015), (x-.040, .015), (x-.022, .07), (x-.020, .22), (x-.036, .28)]
        legs.append((p, near))
    def leg(p, near):
        cloth(d, colour, p, much=1. if near else .8)
        d.line(*p, wide=.95)
        x0, x1 = min(q[0] for q in p[-6:]), max(q[0] for q in p[-6:])
        d.area('umber', [(x0, .045), (x1, .045), (x1+.01, .012), (x0-.008, .012)], 1., False, body=False)
        d.corners((x0, .045), (x0-.008, .012), (x1+.01, .012), (x1, .045), wide=.9)
    for p, near in legs:
        if not near:
            leg(p, near)
    tail = [(.375, .70), (.445, .64), (.455, .44), (.435, .24), (.395, .20), (.385, .40), (.375, .58)]
    cloth(d, mane, tail)
    d.line(*tail)
    for k in (.0, .025, .05):
        d.line((.39+k*.5, .66), (.405+k, .42), (.395+k*.7, .23), wide=.7)
    body = [(-.345, .700), (-.270, .765), (-.185, .745), (-.05, .700), (.12, .712), (.27, .755), (.375, .700), (.395, .59), (.345, .47), (.24, .425-b*.4), (.02, .375-b), (-.14, .395-b), (-.255, .425), (-.305, .50), (-.335, .60)]
    neck = [(-.17, .745), (-.235, .84), (-.315, .925), (-.345, .965), (-.352, .925), (-.385, .895), (-.432, .800), (-.468, .735), (-.462, .700), (-.425, .690), (-.392, .725), (-.362, .770), (-.332, .770), (-.330, .690), (-.318, .60), (-.20, .56)]
    cloth(d, colour, body)
    cloth(d, colour, neck)
    d.line(*body[2:15])
    d.line(*neck[:4])
    d.line(*neck[3:6])
    d.line(*neck[5:9])
    d.line(*neck[8:15])
    d.line((-.305, .60), (-.295, .50), (-.25, .43))
    # ear, eye, nostril and mouth
    d.line((-.345, .965), (-.322, .985), (-.312, .925), wide=.9)
    d.dot(-.388, .848, 1.9 if not d.fine else 3.)
    d.line((-.410, .862), (-.388, .868), (-.368, .855), wide=.7)
    d.dot(-.450, .738, 1.3 if not d.fine else 2.2)
    d.line((-.463, .712), (-.435, .716), wide=.8)
    if mane:
        crest = [(-.318, .960), (-.262, .915), (-.20, .84), (-.145, .755), (-.18, .70), (-.215, .73), (-.225, .79), (-.265, .83), (-.285, .885)]
        if shaggy:
            crest = [(-.325, .985), (-.255, .945), (-.18, .855), (-.115, .755), (-.15, .62), (-.205, .64), (-.225, .73), (-.275, .77), (-.295, .86)]
        cloth(d, mane, crest)
        d.line(*crest, wide=.8)
        d.hatch(crest[:4], crest[:3:-1][:5], 9, dark=.9, wide=.7)
        d.line((-.335, .965), (-.375, .915), (-.385, .875), wide=1.1)
    d.hatch([(.33, .47), (-.20, .41)], [(.29, .53), (-.17, .47)], 10, dark=.55)
    d.line((.215, .60), (.27, .55), (.285, .46), wide=.75, dark=.8)
    d.line((-.215, .66), (-.235, .57), (-.20, .49), wide=.75, dark=.8)
    if dapple:
        rng = np.random.default_rng(4)
        for _ in range(22 if d.fine else 10):
            x, y = -.10+.42*rng.random(), .50+.17*rng.random()
            d.ring(x, y, .016+.008*rng.random(), wide=.55, dark=.55, tall=.8)
    if old:
        for k in range(4):
            d.line((-.03+.055*k, .60), (-.01+.055*k, .47), wide=.7, dark=.65)
    for p, near in legs:
        if near:
            leg(p, near)
    if shaggy:
        for x in (-.24, -.17, .19, .28):
            for k in (-.015, .01, .03):
                d.line((x+k, .10), (x+k*1.6, .055), wide=.7)


def of(draw, **how):
    return lambda d: draw(d, **how)


def herb(draw, dry=False, strange=False):
    return lambda d: bunch(d, lambda d, f, dry: draw(d, f, dry, strange), dry)


def eaten(draw, much):
    """What is left of it: bites from the right."""
    def go(d):
        draw(d)
        inside = d.covers()
        xs = np.nonzero(inside.any(0))[0]
        high, wide = inside.shape
        to_x = lambda p: (p-d.x*P)/(d.k*P)
        left, right = to_x(xs[0]), to_x(xs[-1])
        edge = right-(right-left)*much
        ys = np.nonzero(inside[:, int(np.clip((d.x+d.k*(edge-.03))*P, 0, wide-1))])[0]
        top, low = (d.y-ys[0]/P)/d.k, (d.y-ys[-1]/P)/d.k
        n = 3
        teeth = []
        for i in range(n):
            y = low+(top-low)*(i+.5)/n
            r = (top-low)/n*.62
            teeth += [(edge-.055*np.cos(a)+.02*(i % 2), y+r*np.sin(a)) for a in np.linspace(-1.05, 1.05, 7)]
        gone = [*teeth, (edge+.05, 1.2), (.75, 1.2), (.75, -.2), (edge+.05, -.2)]
        d.hollow_only(gone)
        d.line(*teeth, wide=1.05, inside=inside)
        d.line(*[(x-.028, y) for x, y in teeth], wide=.7, dark=.7, inside=inside)
    return go


PICTURES = {
    'braies': braies, 'linen-shirt': shirt, 'wool-hose': of(hose, colour='brown'), 'grey-wool-hose': of(hose, colour='grey'),
    'laced-boots': of(boots, laces=5), 'waxed-boots': of(boots, colour='waxed', laces=0, straps=3), 'shoes': shoes,
    'blue-cote': of(cote, colour='blue'), 'russet-cote': of(cote, colour='russet'), 'grey-cote': of(cote, colour='grey'),
    'blue-hood': of(hood, colour='blue'), 'russet-hood': of(hood, colour='russet'), 'grey-hood': of(hood, colour='grey'), 'madder-hood': of(hood, colour='madder'),
    'leather-girdle': girdle, 'aketon': aketon, 'mail-shirt': mail_shirt, 'bascinet': bascinet,
    'torch': torch, 'stump': stump, 'lantern': lantern,
    'loaf': loaf, 'white-loaf': of(loaf, white=True), 'cheese': cheese, 'ale-cup': ale_cup, 'bacon': bacon, 'salt-beef': salt_beef,
    'whetstone': whetstone, 'sickle': sickle, 'hatchet': hatchet, 'tallow-candle': candle, 'clay-pot': clay_pot, 'clay-jar': of(clay_pot, big=True),
    'ash-bowl': bowl, 'ash-box': box, 'leather-pouch': pouch, 'bit': bit, 'stirrups': stirrups, 'wool': fleece, 'tally': tally,
    'tally-bundle': tally_bundle, 'purse': purse, 'water-bottle': bottle, 'faggot': faggot,
    'castile': castile, 'durham': durham, 'forfeit': forfeit, 'long': long_sword, 'scabbard': scabbard,
    'yarrow': herb(flat_heads), 'yarrow-dry': herb(flat_heads, True), 'strange-yarrow': herb(flat_heads, False, True), 'strange-yarrow-dry': herb(flat_heads, True, True),
    'waybread': lambda d: rosette(d, False), 'waybread-dry': lambda d: rosette(d, True),
    'strange-waybread': lambda d: rosette(d, False, False), 'strange-waybread-dry': lambda d: rosette(d, True, False),
    'mugwort': herb(mugwort), 'mugwort-dry': herb(mugwort, True), 'strange-mugwort': herb(mugwort, False, True), 'strange-mugwort-dry': herb(mugwort, True, True),
    'elderberries': elderberries, 'sloes': sloes,
    'bay': of(horse, colour='bay', mane='dark', heavy=1.), 'brown': horse, 'grey': of(horse, colour='grey', mane='grey', dapple=True, old=True),
    'carrier': of(horse, colour='dun', mane='brown', heavy=.8), 'bethocs': of(horse, colour='waxed', mane='dark', shaggy=True), 'garron': of(horse, colour='grey', mane='white', shaggy=True),
}
for _name in ('loaf', 'white-loaf', 'cheese', 'bacon', 'salt-beef'):
    for _k, _much in ((1, .34), (2, .64)):
        PICTURES[f'{_name}-{_k}'] = eaten(PICTURES[_name], _much)
PICTURES['ale-cup-1'], PICTURES['ale-cup-2'] = of(ale_cup, full=.55), of(ale_cup, full=.0)
