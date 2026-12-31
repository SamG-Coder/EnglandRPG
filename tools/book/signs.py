"""Signs for what is no thing: trades and tasks, people, the parts of the day, coins and
the marks of the scribe. Then goods that no kind of the game has yet, so that a new one
finds its picture here. The signs follow the pictures by which the Exchequer found its
chests again, and those of the almanac that a farmer could read
(docs/history/books-and-tallies.md)."""
import numpy as np

import goods as G
from drawing import mirrored, turned
from goods import cloth, of
from things import merlons


def circle(x, y, r, tall=1., n=16, first=0.):
    return [(x+r*np.cos(k), y+r*tall*np.sin(k)) for k in first+np.linspace(0, 2*np.pi, n+1)[:-1]]


# Trades, tasks and what he learns

def anvil(d, **_):
    cloth(d, 'brown', [(-.24, .34), (.24, .34), (.27, .03), (-.27, .03)], False)
    d.corners((-.24, .34), (.24, .34), (.27, .03), (-.27, .03), (-.24, .34))
    d.hatch([(-.22, .31), (.22, .31)], [(-.25, .06), (.25, .06)], 7, dark=.55)
    p = [(-.42, .70), (-.16, .72), (.32, .72), (.32, .58), (.14, .56), (.10, .46), (.17, .34), (-.17, .34), (-.10, .46), (-.16, .58), (-.30, .62)]
    d.shape('grey', p, 1.2, False)
    d.line((-.16, .72), (-.165, .59), wide=.8)
    d.hatch([(.31, .68), (.08, .46)], [(.31, .60), (.02, .46)], 5)
    d.rod((.02, .745), (.36, .955), .022, 'ochre', .9)
    d.shape('grey', [(-.06, .74), (.03, .69), (.10, .81), (.01, .865)], 1.2, False)


def horseshoe(d, **_):
    t = np.radians(np.linspace(-58, 238, 15))
    out = [(.33*np.cos(k), .54+.38*np.sin(k)) for k in t]
    inn = [(.185*np.cos(k), .55+.235*np.sin(k)) for k in t]
    d.area('grey', out+inn[::-1], 1.1)
    d.line(*out)
    d.line(*inn)
    d.line(out[0], inn[0])
    d.line(out[-1], inn[-1])
    for k in np.radians([-38, -8, 22, 158, 188, 218]):
        d.shape('umber', circle(.26*np.cos(k), .545+.31*np.sin(k), .024, n=6), 1.4, wide=.8, body=False)


def bellows(d, **_):
    p = [(-.38, .56), (-.30, .78), (-.05, .84), (.16, .68), (.20, .56), (.16, .44), (-.05, .28), (-.30, .34)]
    cloth(d, 'leather', p)
    d.line(*p, p[0])
    d.shape('grey', [(.17, .60), (.45, .575), (.45, .545), (.17, .52)], 1., False)
    d.rod((-.36, .60), (-.47, .72), .022, 'ochre', .9)
    d.rod((-.36, .52), (-.47, .40), .022, 'ochre', .9)
    for k in (.0, .10, .20):
        d.line((-.30+k, .76+.02*k), (-.24+k, .56), (-.30+k, .36-.05*k), wide=.8, dark=.8)
    d.ring(-.02, .56, .045, 'umber', 1.2, wide=.9)
    for y in (.60, .56, .52):
        d.line((.47, y), (.50, y+.2*(y-.56)), wide=.8, dark=.6)


def basket(d, load='charcoal', **_):
    lumps = {'charcoal': ('dark', .055), 'apples': ('madder', .06), 'eggs': ('white', .055)}[load]
    for x, y in ((-.21, .62), (-.07, .68), (.08, .69), (.22, .62), (-.14, .60), (.0, .62), (.14, .60)):
        q = circle(x, y, lumps[1]*1.25, 1. if load != 'eggs' else 1.2, 7 if load == 'charcoal' else 12)
        cloth(d, lumps[0], q, load != 'charcoal')
        d.line(*q, q[0], round_=load != 'charcoal', wide=.9)
    p = [(-.34, .58), (-.30, .22), (-.20, .10), (.20, .10), (.30, .22), (.34, .58), (0, .52)]
    d.area('ochre', p, .95)
    d.line(*p[:6])
    for i, y in enumerate((.20, .29, .38, .47)):
        w = .285+.10*(y-.16)
        x = np.linspace(-w, w, 12 if d.fine else 8)
        d.line(*[(a, y-.035*np.cos(a/w*1.4)+.012*(-1)**(k+i)) for k, a in enumerate(x)], wide=.8, dark=.85)
    d.line((-.35, .58), (0, .515), (.35, .58), wide=1.7)
    d.line((-.35, .60), (0, .535), (.35, .60), wide=1.)
    for m in (-1, 1):
        d.line((m*.34, .58), (m*.45, .66), (m*.36, .70), (m*.31, .62), wide=1.6)


def watch(d, **_):
    """A lantern and a staff."""
    d.rod((.30, .03), (.24, .97), .017, 'ochre', .9)
    d.shape('grey', [(.215, .90), (.27, .905), (.245, .995)], 1.1, False)
    f = lambda a, b: (-.14+a*.92, .06+b*.78)
    d.line(f(-.10, .84), f(-.12, .97), f(0, 1.04), f(.12, .97), f(.10, .84), wide=1.1)
    for q, paint, much in (([(-.20, .70), (0, .87), (.20, .70)], 'umber', 1.1), ([(-.22, .72), (.22, .72), (.22, .65), (-.22, .65)], 'umber', 1.1), ([(-.19, .65), (.19, .65), (.19, .12), (-.19, .12)], 'ochre', .8),
                           ([(-.225, .13), (.225, .13), (.225, .04), (-.225, .04)], 'umber', 1.1)):
        d.shape(paint, [f(*v) for v in q], much, False)
    d.shape('white', [f(-.03, .14), f(-.03, .32), f(.03, .32), f(.03, .14)], 1., False, wide=.9, body=False)
    d.shape('red', [f(0, .33), f(-.045, .40), f(.005, .54), f(.045, .40)], .7, wide=.9, body=False)
    for x in (-.075, .075):
        d.line(f(x, .65), f(x, .13), wide=.9)


def trough(d, **_):
    """The dough in its long trough."""
    top = [(-.28, .55), (-.24, .67), (-.08, .72), (.06, .67), (.18, .72), (.30, .64), (.31, .55)]
    d.area('white', top, 1.)
    d.line(*top)
    p = [(-.45, .56), (.45, .56), (.33, .26), (-.33, .26)]
    d.shape('ochre', p, .95, False)
    d.line((-.42, .50), (.42, .50), wide=.8)
    for x in (-.22, .22):
        d.rod((x-.07, .26), (x-.11, .06), .018, 'umber', .9)
        d.rod((x+.07, .26), (x+.11, .06), .018, 'umber', .9)
    d.hatch([(-.32, .42), (.32, .42)], [(-.27, .30), (.27, .30)], 6, dark=.6)


def sheaf(d, **_):
    rng = np.random.default_rng(6)
    q = [(-.30, .03), (-.10, .40), (-.26, .78), (0, .86), (.26, .78), (.10, .40), (.30, .03), (0, .0)]
    d.area('ochre', q, 1.05)
    d.line(*q[:3])
    d.line(*q[4:7])
    d.line(q[6], q[7], q[0], wide=.9)
    for k in np.linspace(-1, 1, 11 if d.fine else 8):
        a = k*.27
        d.line((a*1.05, .03), (a*.34, .40), (a*.95, .74), wide=.7, dark=.75)
        x, y = a*1.15, .78+.07*(1-k*k)+.02*rng.normal()
        e = turned([(x, y-.03), (x-.028, y+.05), (x, y+.15), (x+.028, y+.05)], (x, y), -k*26)
        d.shape('ochre', e, 1.2, wide=.75)
        d.line(e[0], e[2], wide=.5)
    d.line((-.12, .43), (0, .395), (.12, .43), wide=1.8)
    d.line((-.115, .395), (0, .36), (.115, .395), wide=1.5)
    d.line((.02, .38), (.10, .31), (.06, .27), wide=1.2)


def plough(d, **_):
    d.rod((-.46, .40), (.18, .46), .022, 'ochre', .95)
    d.rod((.10, .22), (.42, .80), .020, 'ochre', .95)
    d.rod((.16, .20), (.47, .66), .018, 'ochre', .95)
    d.rod((-.16, .16), (.20, .20), .028, 'ochre', .95)
    d.rod((-.05, .19), (-.04, .42), .015, 'umber', .9)
    d.shape('grey', [(-.34, .10), (-.12, .20), (-.10, .12)], 1.2, False)
    d.shape('grey', [(-.24, .43), (-.20, .43), (-.25, .14), (-.28, .15)], 1.2, False)
    d.shape('grey', [(-.14, .20), (.06, .30), (.18, .20), (-.08, .12)], .9)
    d.line((-.46, .07), (-.10, .09), (.44, .06), wide=1.1)
    for x in (-.40, .05, .28):
        d.line((x, .07), (x+.03, .02), wide=.8)


def flail(d, **_):
    d.rod((-.34, .04), (.10, .92), .020, 'ochre', .95)
    d.line((.10, .92), (.135, .985), (.17, .92), wide=1.3)
    d.rod((.17, .91), (.33, .40), .033, 'umber', 1.)
    for x, y in ((-.05, .08), (.10, .05), (.24, .09), (.36, .05), (.16, .14)):
        d.shape('ochre', [(x, y), (x+.03, y+.022), (x+.06, y), (x+.03, y-.02)], 1.1, wide=.7, body=False)


def spade(d, **_):
    d.rod((-.02, .36), (.0, .92), .022, 'ochre', .95)
    d.rod((-.10, .94), (.10, .94), .022, 'ochre', .95)
    p = [(-.15, .38), (.13, .38), (.13, .14), (0, .02), (-.15, .14)]
    d.shape('ochre', p, .95, False)
    d.shape('grey', [(-.16, .20), (-.12, .20), (-.12, .15), (-.01, .06), (.10, .15), (.10, .20), (.14, .20), (.14, .12), (0, -.01), (-.16, .12)], 1.2, False)


def broom(d, **_):
    d.rod((-.02, .44), (.10, .97), .017, 'ochre', .95)
    q = [(-.08, .48), (.05, .46), (.10, .22), (.12, .04), (-.24, .06), (-.14, .26)]
    d.area('umber', q, .8)
    for k in np.linspace(0, 1, 10 if d.fine else 7):
        d.line((-.07+.11*k, .48), (-.13+.23*k, .24), (-.24+.36*k, .03), wide=.9)
    for y in (.44, .40):
        d.line((-.09, y+.01), (0, y-.02), (.06, y), wide=1.5)


def fork(d, **_):
    """A wooden fork for hay and dung, with iron on its tines."""
    d.rod((.20, .02), (-.04, .62), .020, 'ochre', .95)
    for a, b, c in (((-.03, .60), (-.24, .66), (-.27, .96)), ((-.04, .60), (-.09, .74), (-.10, .985)), ((-.03, .60), (.10, .70), (.08, .97))):
        d.line(a, b, c, wide=3.6)
        d.line(tuple(np.array(b)*.35+np.array(c)*.65), c, wide=2.2, ink='lead')
    for y in (.56, .52):
        d.line((-.05+(.60-y)*.4, y+.015), (.03+(.60-y)*.4, y-.01), wide=1.4)


def word(d, **_):
    """Somebody speaks: what he says runs out on a scroll, as painters show it."""
    p = [(-.40, .03), (-.37, .20), (-.27, .27), (-.25, .33), (-.06, .30), (-.06, .23), (.05, .17), (.08, .03)]
    cloth(d, 'blue', p)
    d.line(*p)
    f = [(-.27, .33), (-.31, .50), (-.27, .70), (-.13, .755), (-.02, .69), (-.005, .585), (.045, .515), (-.002, .490), (.008, .455), (-.022, .435), (.004, .405), (-.03, .345), (-.10, .315)]
    cloth(d, 'skin', f)
    d.line(*f)
    h = [(-.02, .70), (-.10, .82), (-.27, .81), (-.37, .67), (-.36, .45), (-.27, .36), (-.245, .47), (-.20, .56), (-.18, .67), (-.10, .71)]
    cloth(d, 'brown', h)
    d.line(*h, h[0])
    d.line((-.095, .605), (-.06, .615), (-.028, .60), wide=.9)
    d.dot(-.055, .585, 1.7 if not d.fine else 3.)
    d.line((-.05, .433), (-.018, .437), wide=1.1)
    s = [(.05, .43), (.14, .50), (.20, .66), (.33, .75), (.49, .72), (.50, .90), (.33, .94), (.13, .86), (.09, .66), (.06, .53)]
    d.shape('white', s, 1.)
    d.line((.49, .72), (.44, .77), (.50, .90), wide=.9)
    for a, b, c in (((.17, .70), (.27, .81), (.43, .83)), ((.15, .77), (.25, .875), (.42, .885))):
        d.line(a, b, c, wide=.9, ink='red')


def pail(d, **_):
    d.line((-.25, .62), (-.20, .90), (0, .98), (.20, .90), (.25, .62), wide=1.2)
    d.shape('ochre', [(-.28, .62), (.28, .62), (.22, .08), (-.22, .08)], .95, False)
    d.ring(0, .62, .28, 'green', .45, tall=.26)
    for x in (-.14, -.02, .11):
        d.line((x*1.1, .55), (x*.9, .09), wide=.8, dark=.85)
    for y in (.46, .20):
        d.line((-.265+.08*(.5-y), y), (0, y-.05), (.265-.08*(.5-y), y), wide=1.5)
    d.line((-.17, .63), (-.05, .60), (.08, .635), wide=.7)


def church(d, **_):
    d.shape('ochre', [(-.05, .05), (-.05, .40), (.42, .40), (.42, .05)], .35, False)
    d.shape('red', [(-.05, .38), (-.02, .56), (.38, .56), (.44, .38)], .62, False)
    d.shape('ochre', [(-.36, .05), (-.36, .66), (-.05, .66), (-.05, .05)], .35, False)
    d.shape('blue', [(-.40, .66), (-.205, .93), (-.01, .66)], .7, False)
    d.line((-.205, .93), (-.205, 1.), wide=1.1)
    d.line((-.235, .975), (-.175, .975), wide=1.1)
    for x in (.05, .18, .31):
        d.line((x-.025, .12), (x-.025, .24), (x, .29), (x+.025, .24), (x+.025, .12), wide=.95)
    for x in (-.27, -.15):
        d.line((x, .48), (x, .58), wide=1.8)
    d.corners((-.25, .05), (-.25, .20), (-.205, .26), (-.16, .20), (-.16, .05))


def teeth(d, x0, x1, y, n):
    q = [(x0, y), *merlons(x0, x1, y, n, .07), (x1, y)]
    d.area('ochre', q, .5, False)
    d.corners(*q[1:-1], wide=1.05)


def gate(d, **_):
    """A gate of the city with its two towers."""
    for x in (-.31, .31):
        d.shape('ochre', [(x-.13, .03), (x-.13, .78), (x+.13, .78), (x+.13, .03)], .5, False)
        teeth(d, x-.15, x+.15, .78, 3)
        d.line((x, .48), (x, .62), wide=1.8)
        d.line((x-.13, .70), (x+.13, .70), wide=.8)
    d.shape('ochre', [(-.18, .03), (-.18, .62), (.18, .62), (.18, .03)], .5, False)
    teeth(d, -.18, .18, .62, 4)
    door = [(-.12, .03), (-.12, .30), (0, .43), (.12, .30), (.12, .03)]
    d.area('umber', door, 1.4)
    d.line(*door, wide=1.2)
    for x in (-.06, 0, .06):
        d.line((x, .04), (x, .36), wide=.8)
    for y in (.13, .24):
        d.line((-.12, y), (.12, y), wide=.8)
    d.line((-.47, .03), (.47, .03), wide=1.4)


def stocks(d, **_):
    d.rod((-.38, .03), (-.38, .82), .035, 'ochre', .95)
    d.rod((.38, .03), (.38, .82), .035, 'ochre', .95)
    d.shape('ochre', [(-.42, .66), (.42, .66), (.42, .46), (-.42, .46)], .95, False)
    d.shape('ochre', [(-.42, .46), (.42, .46), (.42, .26), (-.42, .26)], .85, False)
    for x in (-.20, .20):
        d.ring(x, .46, .062, 'umber', 1.5)
    d.ring(0, .46, .035, 'umber', 1.5)
    d.hatch([(-.36, .61), (.36, .61)], [(-.30, .60), (.42, .60)], 5, dark=.6)
    d.shape('grey', [(.30, .50), (.35, .50), (.35, .40), (.30, .40)], 1.2, False)


def arm(d, **_):
    """A bent arm with its sleeve rolled up."""
    p = [(-.30, .06), (-.34, .30), (-.22, .42), (.06, .38), (.18, .42), (.12, .62), (.08, .74), (.14, .78), (.26, .76), (.30, .62), (.38, .40), (.34, .22), (.18, .12), (-.02, .12), (-.14, .04)]
    cloth(d, 'skin', p)
    d.line(*p)
    fist = [(.06, .76), (.02, .88), (.08, .97), (.20, .985), (.31, .93), (.31, .80), (.24, .74)]
    cloth(d, 'skin', fist)
    d.line(*fist, fist[0])
    for k in range(3):
        d.line((.08+.065*k, .975-.005*k), (.085+.065*k, .885), wide=.85)
    d.line((.03, .84), (.14, .85), (.20, .81), wide=.9)
    sleeve = [(-.40, .02), (-.44, .26), (-.36, .36), (-.24, .30), (-.18, .02)]
    cloth(d, 'blue', sleeve)
    d.line(*sleeve)
    d.line((-.35, .34), (-.27, .26), (-.23, .03), wide=.9)
    d.line((-.16, .30), (.0, .29), (.10, .33), wide=.8)
    d.line((.12, .22), (.24, .30), (.27, .42), wide=.8)


def fist(d, **_):
    d.turn = 0
    p = [(-.26, .24), (-.30, .50), (-.26, .72), (-.12, .80), (.06, .80), (.22, .74), (.29, .58), (.27, .40), (.18, .28), (.14, .22)]
    cloth(d, 'skin', p)
    d.line(*p)
    for x, y in ((-.15, .79), (-.02, .80), (.11, .78)):
        d.line((x, y), (x-.01, .64), (x+.005, .54), wide=.95)
    d.line((-.27, .56), (-.10, .535), (.10, .52), (.24, .50), wide=.9)
    thumb = [(-.24, .42), (-.05, .50), (.10, .48), (.16, .42), (.10, .36), (-.06, .37), (-.20, .30)]
    cloth(d, 'skin', thumb)
    d.line(*thumb)
    d.line((.10, .47), (.075, .42), (.10, .37), wide=.7)
    cuff = [(-.30, .25), (-.32, .03), (.20, .03), (.17, .24)]
    cloth(d, 'russet', cuff, False)
    d.corners(*cuff, cuff[0])
    d.hatch([(-.28, .06), (.18, .06)], [(-.27, .20), (.15, .20)], 5)


def hand(d, **_):
    """An open hand."""
    f = [(-.20, .04), (-.22, .28), (-.36, .42), (-.44, .54), (-.40, .60), (-.32, .575), (-.22, .49), (-.225, .74), (-.20, .84), (-.14, .84), (-.125, .60), (-.09, .60), (-.085, .90), (-.05, .96), (.0, .955), (.01, .90), (.005, .60), (.04, .60), (.075, .87), (.11, .91),
         (.16, .89), (.155, .82), (.115, .57), (.15, .56), (.215, .73), (.255, .75), (.29, .72), (.27, .62), (.20, .38), (.17, .22), (.17, .04)]
    cloth(d, 'skin', f)
    d.line(*f)
    d.line((-.19, .40), (-.06, .42), (.14, .36), wide=.8)
    d.line((-.17, .30), (-.02, .33), (.10, .26), wide=.8)
    d.line((-.14, .44), (-.10, .28), (-.14, .14), wide=.8)


def swimmer(d, **_):
    head = circle(-.10, .66, .105, 1.15)
    cloth(d, 'skin', head)
    d.line(*head, head[0])
    hair = [(-.205, .68), (-.20, .78), (-.10, .815), (.0, .77), (.005, .66), (-.04, .72), (-.12, .745)]
    cloth(d, 'waxed', hair)
    d.line(*hair)
    d.dot(-.145, .67, 1.6 if not d.fine else 2.6)
    d.line((-.17, .605), (-.13, .60), wide=.8)
    limb = [(.0, .52), (.12, .66), (.28, .72), (.42, .62), (.45, .56), (.40, .55), (.28, .63), (.18, .57), (.10, .46)]
    cloth(d, 'skin', limb)
    d.line(*limb)
    for i, y in enumerate((.47, .33, .19)):
        x = np.linspace(-.46, .46, 13)
        w = [(a, y+.035*np.cos(k*np.pi/2+i)) for k, a in enumerate(x)]
        d.area('green', w+[(b, c-.15) for b, c in w[::-1]], .72+.1*i)
        d.line(*w, wide=1.1)
    d.line((-.40, .10), (-.20, .13), (.0, .09), (.2, .13), (.40, .10), wide=.8)


# What he owes and what he has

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


def purse(d, **_):
    G.pouch(d, 'leather', herbs=False)
    for x, y in ((-.36, .06), (-.24, .025), (.33, .03)):
        d.shape('grey', circle(x, y+.03, .055, .75), 1.1, wide=.9)
        d.line((x-.03, y+.03), (x+.03, y+.03), wide=.7)


def balance(d, load=0., **_):
    """Scales that hang from a hand's ring, level or with one side down."""
    k = .06*load
    d.ring(0, .955, .032, wide=1.1)
    d.line((0, .92), (0, .80), wide=1.6)
    d.line((-.37, .80+k), (0, .825), (.37, .80-k), wide=2.1)
    d.shape('grey', [(-.02, .80), (0, .92), (.02, .80)], 1., False, wide=.8)
    for m in (-1, 1):
        x, y = m*.36, .80-m*k
        for a in (-.115, .115):
            d.line((x, y), (x+a, y-.46), wide=.8)
        pan = [(x-.135, y-.46), (x-.09, y-.54), (x, y-.565), (x+.09, y-.54), (x+.135, y-.46), (x, y-.475)]
        d.shape('ochre', pan, .95)
    d.shape('grey', [(-.41, .345+k), (-.41, .43+k), (-.31, .43+k), (-.31, .345+k)], 1.1, False, wide=.9)
    if load > .5:
        d.shape('ochre', circle(.36, .37-k, .06, .8), 1.1, wide=.9)


def chest(d, open_=True, **_):
    d.shape('ochre', [(-.40, .46), (.40, .46), (.40, .10), (-.40, .10)], .95, False)
    if open_:
        d.shape('umber', [(-.40, .46), (-.35, .56), (.35, .56), (.40, .46)], 1.6, False)
        lid = [(-.35, .56), (-.40, .88), (-.20, .95), (.20, .95), (.40, .88), (.35, .56)]
        d.shape('ochre', lid, .8, False)
        d.line((-.37, .70), (.37, .70), wide=.8)
        c = [(-.20, .47), (-.17, .54), (-.02, .56), (.12, .53), (.14, .47)]
        cloth(d, 'blue', c)
        d.line(*c)
    for x in (-.25, .25):
        d.shape('grey', [(x-.03, .46), (x+.03, .46), (x+.03, .10), (x-.03, .10)], 1.1, False, wide=.9)
    d.shape('grey', [(-.055, .44), (.055, .44), (.055, .30), (-.055, .30)], 1.2, False, wide=.9)
    d.dot(0, .37, 2. if not d.fine else 3.4)
    d.line((-.40, .28), (-.30, .28), wide=.7)
    d.hatch([(-.20, .24), (.22, .24)], [(-.12, .24), (.30, .24)], 4, dark=.5)
    for x in (-.33, .33):
        d.shape('ochre', [(x-.05, .10), (x+.05, .10), (x+.04, .03), (x-.04, .03)], .95, False)


def scrip(d, **_):
    """The bag that he has over his shoulder."""
    strap = [(-.26, .52), (-.24, .80), (-.06, .97), (.12, .95), (.25, .78), (.27, .52)]
    d.line(*strap, wide=2.8)
    p = [(-.33, .56), (-.36, .24), (-.28, .08), (.28, .08), (.36, .24), (.33, .56)]
    cloth(d, 'brown', p)
    d.line(*p, p[0])
    flap = [(-.34, .58), (.34, .58), (.31, .36), (.12, .25), (0, .23), (-.12, .25), (-.31, .36)]
    cloth(d, 'leather', flap)
    d.line(*flap, flap[0])
    d.shape('grey', [(-.04, .28), (.04, .28), (.04, .19), (-.04, .19)], 1.1, False, wide=.9)
    d.hatch([(-.30, .10), (.30, .10)], [(-.31, .19), (.31, .19)], 8)


def arms(d, **_):
    """A small round shield before a sword."""
    G.sword(d, blade=.80, half=(.034, .020), grip=.12, guard='straight', cross=.14, pommel='wheel')
    q = circle(-.02, .44, .235)
    cloth(d, 'leather', q)
    d.line(*q, q[0], wide=1.2)
    d.ring(-.02, .44, .195, wide=.8, dark=.85)
    d.ring(-.02, .44, .072, 'grey', 1.2, wide=1.1)
    for k in np.linspace(0, 2*np.pi, 9)[:-1]:
        d.dot(-.02+.215*np.cos(k), .44+.215*np.sin(k), 1.3 if not d.fine else 2.4)


def sack(d, colour='white', mark=None, open_=False, **_):
    p = [(-.13, .74), (-.17, .68), (-.31, .52), (-.35, .26), (-.27, .07), (0, .035), (.27, .07), (.35, .26), (.31, .52), (.17, .68), (.13, .74)]
    cloth(d, colour, p)
    if colour == 'white':
        d.tint('ochre', p, .30)
    d.line(*p)
    top = [(-.13, .72), (-.21, .84), (-.09, .81), (.0, .87), (.10, .81), (.21, .84), (.13, .72), (0, .695)]
    cloth(d, colour, top)
    d.line(*top, top[0])
    d.line((-.155, .70), (0, .67), (.155, .70), wide=1.7)
    d.line((.14, .69), (.24, .62), (.27, .67), wide=1.)
    for x in (-.10, -.02, .07):
        d.line((x, .66), (x*2.2, .50), wide=.75, dark=.8)
    d.hatch([(.34, .34), (.12, .05)], [(.21, .32), (.07, .11)], 7)
    if mark == 'corn':
        for m in (-1, 0, 1):
            e = turned([(0, .18), (-.022, .27), (0, .37), (.022, .27)], (0, .16), -24*m)
            d.shape('ochre', e, 1.2, wide=.75, body=False)
    elif mark == 'cross':
        d.line((0, .20), (0, .42), wide=1.7, ink='red')
        d.line((-.09, .32), (.09, .325), wide=1.7, ink='red')


# People, by what they have on their heads

def head(d, top='hood', colour='russet', coat='blue', beard=None, old=False, woman=False, **_):
    hair = 'white' if old else 'brown'
    body = [(-.40, .02), (-.36, .17), (-.18, .26), (0, .24), (.18, .26), (.36, .17), (.40, .02)]
    if top == 'veil':
        back = [(-.24, .72), (-.30, .46), (-.34, .20), (-.12, .14), (.12, .14), (.34, .20), (.30, .46), (.24, .72), (.12, .92), (-.12, .92)]
        d.shape('white', back, 1.)
    cloth(d, coat, body)
    d.line(*body)
    if top not in ('veil', 'hood'):
        d.shape(None, [(-.075, .34), (-.09, .235), (0, .205), (.09, .235), (.075, .34)], wide=.9)
    if top == 'hood':
        h = [(-.32, .14), (-.24, .34), (-.27, .58), (-.19, .84), (.0, .955), (.19, .84), (.27, .58), (.24, .34), (.32, .14), (0, .05)]
        cloth(d, colour, h)
        d.line(*h, h[0])
    face = [(-.165, .62), (-.15, .44), (-.075, .335), (0, .305), (.075, .335), (.15, .44), (.165, .62), (.12, .77), (0, .82), (-.12, .77)]
    cloth(d, 'skin', face)
    if beard:
        b = [(-.155, .52), (-.14, .37), (-.05, .24), (0, .215), (.05, .24), (.14, .37), (.155, .52), (.08, .455), (0, .47), (-.08, .455)]
        cloth(d, beard, b)
        d.line(*b, b[0], wide=.9)
        d.hatch([(-.10, .42), (.10, .42)], [(-.05, .28), (.05, .28)], 5, dark=.8)
    d.line(*face, face[0])
    for m in (-1, 1):
        d.line((m*.10, .615), (m*.065, .628), (m*.028, .612), wide=.95)
        d.dot(m*.066, .600, 1.7 if not d.fine else 3.0)
        d.line((m*.112, .665), (m*.07, .685), (m*.025, .665), wide=.9)
    d.line((.004, .63), (-.022, .525), (.012, .515), wide=.9)
    d.line((-.045, .435), (0, .427), (.045, .437), wide=1.1)
    if top == 'hood':
        d.line((-.19, .30), (0, .22), (.19, .30), wide=.8)
    elif top == 'veil':
        d.line((-.17, .66), (-.13, .78), (0, .84), (.13, .78), (.17, .66), wide=1.2)
        d.line((-.17, .62), (-.20, .40), (-.13, .20), wide=1.)
        d.line((.17, .62), (.20, .40), (.13, .20), wide=1.)
        wimple = [(-.165, .50), (-.12, .36), (0, .285), (.12, .36), (.165, .50), (.20, .28), (.10, .16), (-.10, .16), (-.20, .28)]
        if old:
            d.shape('white', wimple, 1., wide=.9)
        d.hatch([(-.28, .50), (-.27, .24)], [(-.215, .50), (-.20, .26)], 4)
    elif top in ('bare', 'bald', 'tonsure'):
        for m in (-1, 1):
            q = [(m*.15, .74), (m*.215, .66), (m*.21, .50), (m*.155, .47), (m*.165, .62), (m*.13, .73)]
            cloth(d, hair, q)
            d.line(*q, wide=.9)
        if top == 'bare':
            q = [(-.20, .60), (-.21, .80), (-.08, .92), (.09, .92), (.21, .80), (.20, .60), (.14, .74), (.03, .78), (-.10, .76)]
            cloth(d, hair, q)
            d.line(*q, q[0])
            d.hatch([(-.17, .84), (.17, .84)], [(-.13, .76), (.13, .77)], 7)
        if top == 'tonsure':
            q = [(-.20, .66), (-.17, .79), (0, .835), (.17, .79), (.20, .66), (.13, .74), (0, .775), (-.13, .74)]
            cloth(d, hair, q)
            d.line(*q, q[0], wide=.9)
            crown = [(-.135, .795), (-.09, .87), (0, .90), (.09, .87), (.135, .795), (0, .825)]
            cloth(d, 'skin', crown)
            d.line(*crown[:5], wide=.95)
    elif top == 'coif':
        q = [(-.17, .50), (-.205, .70), (-.12, .88), (0, .92), (.12, .88), (.205, .70), (.17, .50), (.15, .66), (.10, .76), (0, .79), (-.10, .76), (-.15, .66)]
        d.shape('white', q, 1.)
        d.line((-.17, .50), (-.09, .33), (0, .28), (.09, .33), (.17, .50), wide=.95)
        d.line((0, .92), (.005, .79), wide=.8)
    elif top == 'hat':
        for m in (-1, 1):
            q = [(m*.15, .72), (m*.215, .66), (m*.20, .50), (m*.155, .47), (m*.165, .62)]
            cloth(d, hair, q)
            d.line(*q, wide=.9)
        crown = [(-.19, .74), (-.17, .92), (0, .975), (.17, .92), (.19, .74)]
        d.shape('ochre', crown, .95)
        brim = [(-.36, .72), (-.16, .79), (0, .805), (.16, .79), (.36, .72), (.18, .695), (0, .71), (-.18, .695)]
        d.shape('ochre', brim, .95)
        d.hatch([(-.32, .715), (.32, .715)], [(-.28, .745), (.36, .735)], 8, dark=.7)
    d.hatch([(-.32, .05), (.32, .05)], [(-.29, .16), (.29, .16)], 6, dark=.5)


# The day and the year

def sun(d, part=1., x=0., y=.5, r=.21, rays=True, face=True):
    """A sun with a face. `part` is how much of it is above the ground."""
    if rays:
        n = 16
        for i, k in enumerate(np.linspace(0, 2*np.pi, n+1)[:-1]+np.pi/2):
            if part < 1. and np.sin(k) < -.05:
                continue
            a, b = (1.18, 2.05) if i % 2 == 0 else (1.18, 1.62)
            p, q = np.array([np.cos(k), np.sin(k)]), np.array([-np.sin(k), np.cos(k)])
            c = np.array([x, y])
            if i % 2 == 0:
                d.shape('ochre', [tuple(c+r*(p*a+q*.15)), tuple(c+r*p*b), tuple(c+r*(p*a-q*.15))], 1.2, False, wide=.8)
            else:
                d.line(tuple(c+r*p*a), tuple(c+r*(p*(a+b)/2+q*.07)), tuple(c+r*p*b), wide=.9, ink='red')
    if part < 1.:
        q = [(x+r*np.cos(k), y+r*np.sin(k)) for k in np.linspace(0, np.pi, 12)]
        d.shape('ochre', q, 1.35)
    else:
        q = circle(x, y, r)
        d.shape('ochre', q, 1.35)
    if face:
        up = .28*r if part < 1. else 0.
        for m in (-1, 1):
            d.line((x+m*.62*r, y+up+.30*r), (x+m*.36*r, y+up+.40*r), (x+m*.16*r, y+up+.28*r), wide=.9)
            d.dot(x+m*.38*r, y+up+.18*r, 1.5 if not d.fine else 2.8)
        d.line((x, y+up+.25*r), (x-.10*r, y+up-.12*r), (x+.06*r, y+up-.14*r), wide=.85)
        if part >= 1.:
            d.line((x-.32*r, y-.44*r), (x, y-.52*r), (x+.32*r, y-.44*r), wide=1.)


def day_part(d, which, **_):
    if which == 'noon':
        return sun(d, r=.225)
    hill = [(-.46, .30), (-.25, .37), (0, .34), (.22, .38), (.46, .31), (.46, .12), (0, .08), (-.46, .12)]
    sun(d, .5, 0, .36, .20)
    d.area('green', hill, .75)
    d.line(*hill[:5], wide=1.2)
    d.hatch([(-.38, .30), (.38, .30)], [(-.40, .20), (.36, .20)], 7, dark=.7)
    m = 1 if which == 'sunrise' else -1
    for x in (-.40, .40):                               # the way it goes
        d.line((x, .50-.0*m), (x, .74), wide=1.1, ink='red')
        y = .74 if m > 0 else .50
        d.line((x-.035, y-m*.06), (x, y), (x+.035, y-m*.06), wide=1.1, ink='red', round_=False)


def moon(d, **_):
    t = np.radians(np.linspace(62, 298, 15))
    out = [(.02+.33*np.cos(k), .50+.38*np.sin(k)) for k in t]
    t = np.radians(np.linspace(84, 276, 13))[::-1]
    inn = [(.145+.235*np.cos(k), .50+.325*np.sin(k)) for k in t]
    d.area('blue', out+inn, .55)
    d.line(*out)
    d.line(out[-1], *inn, out[0])
    d.dot(-.170, .575, 1.8 if not d.fine else 3.)
    d.line((-.215, .635), (-.17, .65), (-.13, .625), wide=.8)
    d.line((-.10, .47), (-.075, .43), (-.10, .415), wide=.8)
    d.line((-.115, .345), (-.155, .33), wide=1.)
    for x, y in ((.27, .72), (.20, .40), (.38, .52)):
        for k in np.linspace(0, np.pi, 4)[:-1]:
            a = np.array([np.cos(k), np.sin(k)])*.045
            d.line((x-a[0], y-a[1]), (x+a[0], y+a[1]), wide=.95, ink='red')


def bell(d, **_):
    d.rod((-.30, .93), (.30, .93), .035, 'ochre', .95)
    p = [(-.32, .20), (-.22, .32), (-.17, .60), (-.09, .78), (0, .82), (.09, .78), (.17, .60), (.22, .32), (.32, .20), (0, .13)]
    d.shape('ochre', p, 1.3)
    d.shape('grey', circle(0, .11, .05), 1.2)
    d.line((-.05, .82), (-.05, .90), wide=1.6)
    d.line((.05, .82), (.05, .90), wide=1.6)
    for y, w in ((.33, .225), (.29, .24), (.64, .16)):
        d.line((-w, y), (0, y-.05), (w, y), wide=.9)
    d.hatch([(.19, .60), (.27, .27)], [(.09, .58), (.15, .25)], 7)
    for m in (-1, 1):
        for r in (.40, .46):
            d.line((m*r, .50), (m*(r+.03), .40), (m*r, .30), wide=.9, ink='red')


def feast(d, **_):
    """A cross with four broad arms in red."""
    for k in range(4):
        q = turned([(-.045, .06), (-.15, .36), (0, .325), (.15, .36), (.045, .06)], (0, 0), 90*k)
        q = [(x, y+.5) for x, y in q]
        d.shape('red', q, 1., False, wide=1.)
    d.shape('red', circle(0, .5, .065), 1., wide=.9)


def bed(d, **_):
    d.shape('white', [(-.38, .40), (-.36, .56), (-.18, .58), (-.14, .42)], 1.)
    q = [(-.22, .40), (-.16, .54), (.10, .58), (.38, .50), (.40, .26), (-.20, .26)]
    cloth(d, 'madder', q)
    d.line(*q, q[0])
    for x in (-.40, .42):
        d.rod((x, .06), (x, .70 if x < 0 else .52), .025, 'ochre', .95)
    d.rod((-.40, .24), (.42, .24), .030, 'ochre', .95)
    for x in (-.02, .14, .28):
        d.line((x, .55), (x+.03, .40), (x, .28), wide=.8)


def table(d, **_):
    """A board with bread and ale: a meal."""
    d.shape('white', [(-.46, .46), (-.30, .60), (.34, .60), (.46, .46)], 1., False)
    d.shape('ochre', [(-.46, .46), (.46, .46), (.46, .41), (-.46, .41)], .95, False)
    for x in (-.32, .32):
        d.rod((x, .41), (x-.07, .05), .020, 'ochre', .95)
        d.rod((x, .41), (x+.07, .05), .020, 'ochre', .95)
    l = [(-.26, .52), (-.22, .64), (-.08, .68), (.04, .63), (.07, .52), (-.10, .48)]
    cloth(d, 'brown', l)
    d.line(*l, l[0])
    d.line((-.14, .55), (-.09, .65), wide=.9)
    d.shape('umber', [(.17, .72), (.19, .52), (.30, .52), (.32, .72)], 1.1, False)
    d.ring(.245, .72, .075, 'white', 1., tall=.3)


def knot(d, **_):
    """A cord with a knot in it, for a promise."""
    d.line((-.42, .20), (-.20, .30), (.02, .52), (.16, .68), (.04, .78), (-.12, .66), (.0, .48), (.20, .32), (.42, .26), wide=3.2)
    d.line((-.43, .16), (-.46, .22), wide=1.6)
    d.line((.43, .22), (.46, .30), wide=1.6)
    for x, y in ((-.31, .245), (-.09, .41), (.10, .61), (.11, .38), (.31, .285)):
        d.line((x-.02, y+.035), (x+.02, y-.03), wide=.8, dark=.5)


# Coins, the king's head on the one side, and gold with his ship

def coin(d, gold=False, size=1., ship=False, shield=False, **_):
    r = .46*size
    c = (0, .5)
    paint, much = ('ochre', 1.5) if gold else ('grey', .75)
    d.shape(paint, circle(*c, r, n=20), much, wide=1.15)
    d.ring(*c, r*.93, wide=.6, dark=.6)
    ring = np.linspace(0, 2*np.pi, int(30*size)+1)[:-1]
    for k in ring[::1 if d.fine else 2]:                # the writing round the edge
        p = np.array([np.cos(k), np.sin(k)])
        d.line(tuple(p*r*.76+c), tuple(p*r*.87+c), wide=.85, dark=.8)
    d.ring(*c, r*.68, wide=.8, dark=.85)
    f = lambda a, b: (r*a, .5+r*b)
    if ship:
        hull = [f(-.46, -.10), f(-.30, -.36), f(.30, -.36), f(.46, -.10), f(.16, -.18), f(-.16, -.18)]
        d.shape('umber', hull, .8, wide=.95, body=False)
        d.line(f(0, -.18), f(0, .52), wide=1.)
        h = [f(-.13, .18), f(-.13, .34), f(0, .42), f(.13, .34), f(.13, .18), f(0, .10)]
        d.shape('ochre', h, .6, wide=.9, body=False)
        d.shape('blue', [f(-.40, .06), f(-.12, .06), f(-.13, -.16), f(-.26, -.24), f(-.39, -.14)], .7, False, wide=.9, body=False)
        d.line(f(.20, -.16), f(.34, .42), wide=1.2)
        d.corners(f(-.13, .36), f(-.14, .50), f(-.05, .43), f(0, .53), f(.05, .43), f(.14, .50), f(.13, .36), wide=.9)
        return
    if shield:
        q = [f(-.40, .34), f(.40, .34), f(.38, -.12), f(0, -.52), f(-.38, -.12)]
        d.shape('ochre', q, .5, False, wide=1.05, body=False)
        for a, b, paint in ((-.39, 0, 'blue'), (0, .39, 'red')):
            d.shape(paint, [f(a, .33), f(b, .33), f(b, -.06), f(a, -.06)], .7, False, wide=.8, body=False)
        for a, b, paint in ((-.36, 0, 'red'), (0, .36, 'blue')):
            low = [f(a, -.06), f(b, -.06), f(0, -.48)]
            d.shape(paint, low, .7, False, wide=.8, body=False)
        return
    face = [f(-.20, .06), f(-.17, -.18), f(0, -.30), f(.17, -.18), f(.20, .06), f(0, .16)]
    d.line(*face, wide=1.05)
    for m in (-1, 1):
        d.line(f(m*.20, .12), f(m*.36, .0), f(m*.30, -.20), f(m*.40, -.26), wide=1.2)
        d.dot(*f(m*.075, -.015), 1.2 if not d.fine else 2.6)
    d.line(f(0, .02), f(-.02, -.10), wide=.8)
    d.line(f(-.06, -.185), f(.06, -.185), wide=.85)
    d.corners(f(-.24, .12), f(-.27, .42), f(-.12, .24), f(0, .46), f(.12, .24), f(.27, .42), f(.24, .12), f(-.24, .12), wide=1.05)
    if size > .8:
        d.line(f(-.40, -.44), f(-.18, -.36), f(0, -.42), f(.18, -.36), f(.40, -.44), wide=1.)


# Marks of the scribe

def pointer(d, **_):
    """A small hand that points to the right, as readers drew it beside a line."""
    p = [(-.12, .40), (-.10, .60), (.0, .67), (.10, .635), (.42, .640), (.47, .605), (.42, .565), (.14, .560), (.18, .52), (.145, .485), (.165, .45), (.125, .415), (.135, .375), (.06, .345), (-.04, .345)]
    cloth(d, 'skin', p)
    for q in (p[:8], p[7:10], p[9:12], p[11:]):
        d.line(*q, ink='red', wide=1.8)
    d.line((.0, .67), (.075, .72), (.115, .665), wide=1.7, ink='red')
    cuff = [(-.10, .62), (-.20, .66), (-.19, .33), (-.08, .37)]
    d.shape('white', cuff, .9, False, wide=0.01)
    d.corners(*cuff, cuff[0], ink='red', wide=1.7)
    d.line((-.20, .64), (-.44, .70), wide=1.7, ink='red')
    d.line((-.19, .36), (-.44, .30), wide=1.7, ink='red')
    d.line((-.44, .70), (-.40, .50), (-.44, .30), wide=1.4, ink='red')
    for k in (.28, .20, .12):
        d.line((-.20-k, .655+.2*(k-.08)), (-.17-k, .52), wide=.7, ink='red')


def done(d, **_):
    """The small cross that stands beside what has been settled."""
    d.line((-.20, .50), (.21, .52), wide=2.6, ink='red')
    d.line((-.01, .74), (.01, .27), wide=2.6, ink='red')
    for x, y in ((-.12, .62), (.12, .63), (-.12, .39), (.12, .40)):
        d.dot(x, y, 1.9 if not d.fine else 4., 'red')


def arrow(d, turn=0, **_):
    f = lambda *p: turned(p, (0, .5), turn)
    d.line(*f((0, .14), (.01, .50), (0, .84)), wide=2.6, ink='red')
    d.line(*f((-.24, .56), (-.08, .68), (0, .88), (.08, .68), (.24, .56)), wide=2.6, ink='red')


# What nobody has yet

def eggs(d, **_):
    basket(d, 'eggs')


def hen(d, **_):
    tail = [(.18, .52), (.36, .78), (.46, .72), (.42, .54), (.30, .40)]
    cloth(d, 'waxed', tail)
    d.line(*tail)
    p = [(-.20, .78), (-.30, .70), (-.26, .52), (-.28, .36), (-.12, .20), (.14, .20), (.32, .36), (.30, .50), (.12, .50), (-.06, .58), (-.10, .72)]
    cloth(d, 'russet', p)
    d.line(*p, p[0])
    d.shape('red', [(-.27, .77), (-.26, .86), (-.20, .81), (-.16, .87), (-.13, .78), (-.20, .77)], .9, wide=.8)
    d.shape('ochre', [(-.29, .73), (-.39, .68), (-.28, .67)], 1.2, False, wide=.8)
    d.dot(-.215, .72, 1.8 if not d.fine else 3.)
    d.line((-.04, .46), (.08, .32), (.24, .38), wide=1.)
    d.line((.0, .42), (.10, .36), (.18, .40), wide=.8)
    for x in (-.04, .08):
        d.line((x, .20), (x, .05), wide=1.3)
        for a in (-.06, 0, .06):
            d.line((x, .05), (x+a, .015), wide=1.)


def herring(d, colour='grey', n=3, **_):
    for i in range(n):
        y = .72-.23*i if n > 1 else .5
        x = .03*(-1)**i
        p = [(-.40+x, y), (-.28+x, y+.07), (0+x, y+.10), (.22+x, y+.03), (.29+x, y), (.22+x, y-.03), (0+x, y-.09), (-.28+x, y-.065)]
        cloth(d, colour, p)
        d.tint('blue', [(-.33+x, y+.03), (-.20+x, y+.075), (0+x, y+.09), (.20+x, y+.03), (0+x, y+.035)], .3)
        d.line(*p, p[0])
        d.shape(CLOTH_OF[colour], [(.28+x, y), (.42+x, y+.09), (.38+x, y), (.42+x, y-.09)], .9, False, wide=.9)
        d.dot(-.325+x, y+.015, 1.7 if not d.fine else 3.)
        d.line((-.25+x, y+.055), (-.215+x, y), (-.25+x, y-.05), wide=.9)
        d.hatch([(-.12+x, y+.05), (.18+x, y+.02)], [(-.10+x, y-.02), (.16+x, y-.01)], 5, dark=.55)


CLOTH_OF = {'grey': 'grey'}


def onions(d, colour='brown', **_):
    for x, y in ((-.19, .26), (.18, .24), (0, .48)):
        d.line((x, y+.16), (x*.4, .74), (x*.2, .96), wide=1.3)
        p = [(x, y+.22), (x-.07, y+.14), (x-.17, y+.04), (x-.14, y-.12), (x, y-.17), (x+.14, y-.12), (x+.17, y+.04), (x+.07, y+.14)]
        cloth(d, colour, p)
        d.line(*p, p[0])
        for k in (-.09, 0, .09):
            d.line((x, y+.18), (x+k*1.3, y), (x+k*.3, y-.15), wide=.7, dark=.8)
        d.line((x-.02, y-.17), (x-.03, y-.21), wide=.7)
        d.line((x+.02, y-.17), (x+.035, y-.205), wide=.7)


def leeks(d, **_):
    for x, turn in ((-.12, 9), (.12, -9), (0, 0)):
        f = lambda *p: turned([(a+x, b) for a, b in p], (0, .1), turn)
        for m in (-1, 0, 1):
            d.shape('green', f((m*.01-.03, .48), (m*.10-.03, .80), (m*.17, .97), (m*.12+.03, .78), (m*.01+.03, .48)), .9, wide=.85)
        d.shape('white', f((-.045, .52), (-.045, .14), (0, .08), (.045, .14), (.045, .52)), 1.)
        for a in (-.03, 0, .03):
            d.line(*f((a, .09), (a*1.7, .03)), wide=.7)


def fleece(d, **_):
    rng = np.random.default_rng(12)
    out = []
    for k in np.linspace(0, 2*np.pi, 14)[:-1]:          # a lock of wool after the other
        for a, r in ((-.17, .90), (0, 1.09), (.17, .90)):
            out.append(((.37*r)*np.cos(k+a), .48+.31*r*np.sin(k+a)))
    d.shape('white', out, 1.)
    d.tint('ochre', out, .22)
    for _ in range(40 if d.fine else 15):
        a, r = rng.random()*2*np.pi, np.sqrt(rng.random())*.82
        x, y = .33*r*np.cos(a), .48+.26*r*np.sin(a)
        d.line((x-.035, y), (x-.02, y+.04), (x+.02, y+.035), (x+.025, y), (x, y+.005), wide=.75, dark=.8)


def yarn(d, colour='madder', **_):
    """A spindle with its whorl, full of thread."""
    d.rod((0, .02), (0, .98), (.016, .012), 'ochre', .95)
    p = [(0, .84), (-.07, .74), (-.17, .54), (-.12, .34), (0, .28), (.12, .34), (.17, .54), (.07, .74)]
    cloth(d, colour, p)
    d.line(*p, p[0])
    for y in np.linspace(.36, .74, 9 if d.fine else 6):
        w = .165*np.sin(np.pi*np.clip((y-.24)/.62, 0, 1))
        d.line((-w, y+.02), (0, y-.02), (w, y+.03), wide=.75, dark=.85)
    d.shape('grey', [(-.13, .24), (0, .28), (.13, .24), (.13, .19), (0, .15), (-.13, .19)], 1.1)
    d.line((.05, .78), (.22, .80), (.34, .66), (.38, .40), wide=.8)


def bolt(d, colour='blue', **_):
    """Cloth, folded and laid down."""
    for i, y in enumerate((.18, .32, .46)):
        p = [(-.38, y+.12), (.34, y+.12), (.42, y+.06), (.34, y), (-.38, y), (-.40, y+.06)]
        cloth(d, colour, p)
        d.line(*p[:5])
        d.line(p[4], p[5], p[0])
    top = [(-.39, .58), (-.24, .74), (.44, .74), (.36, .58)]
    cloth(d, colour, top, False)
    d.corners(*top, top[0])
    d.hatch([(-.30, .60), (.34, .60)], [(-.20, .71), (.42, .71)], 8, dark=.5)
    d.line((-.02, .58), (-.02, .18), wide=1.6)
    d.line((-.02, .58), (.10, .74), wide=1.6)


def hide(d, **_):
    p = [(-.10, .92), (-.20, .78), (-.42, .80), (-.44, .68), (-.28, .60), (-.30, .36), (-.44, .22), (-.38, .10), (-.18, .20), (0, .12), (.18, .20), (.38, .10), (.44, .22), (.30, .36), (.28, .60), (.44, .68), (.42, .80), (.20, .78), (.10, .92), (0, .88)]
    cloth(d, 'leather', p)
    d.line(*p, p[0])
    d.line((0, .84), (.01, .50), (0, .18), wide=.7, dark=.6)
    d.hatch([(-.24, .60), (-.24, .36)], [(-.12, .58), (-.12, .36)], 6, dark=.5)


def rope(d, **_):
    for r in (.34, .25, .16):
        q = circle(0, .46, r, .80)
        cloth(d, 'brown' if False else 'leather', [(x, y) for x, y in circle(0, .46, r+.045, .80)])
        d.ring(0, .46, r+.045, tall=.80)
        for k in np.linspace(0, 2*np.pi, int(60*r)+8)[:-1]:
            a = np.array([np.cos(k), .80*np.sin(k)])
            b = np.array([np.cos(k+.16), .80*np.sin(k+.16)])
            d.line(tuple(a*(r+.04)+(0, .46)), tuple(b*(r-.035)+(0, .46)), wide=.7, dark=.8)
    d.hollow(circle(0, .46, .115, .80))
    d.ring(0, .46, .115, tall=.80)
    d.line((.36, .52), (.44, .70), (.36, .86), wide=3.)


def barrel(d, **_):
    p = [(-.25, .88), (-.33, .68), (-.35, .48), (-.33, .28), (-.25, .06), (0, .02), (.25, .06), (.33, .28), (.35, .48), (.33, .68), (.25, .88)]
    d.area('ochre', p, 1.05)
    d.line(*p)
    d.ring(0, .88, .25, 'ochre', .7, tall=.26)
    for x in (-.18, -.06, .06, .18):
        d.line((x*.95, .82), (x*1.35, .48), (x*.95, .05), wide=.75, dark=.8)
    for y, w in ((.74, .305), (.62, .34), (.32, .34), (.18, .305)):
        d.line((-w, y), (0, y-.065), (w, y), wide=1.7)


def jug(d, **_):
    d.line((.20, .74), (.42, .72), (.40, .44), (.27, .34), wide=2.8)
    p = [(-.16, .92), (-.13, .74), (-.28, .50), (-.27, .24), (-.17, .05), (.17, .05), (.27, .24), (.28, .50), (.13, .74), (.16, .92)]
    d.shape('ochre', p, .9)
    d.tint('green', [(-.17, .90), (-.14, .74), (-.28, .50), (-.10, .44), (.10, .52), (.28, .50), (.13, .74), (.16, .90)], .55)
    d.line(*p, p[0])
    d.ring(0, .92, .16, 'umber', 1.2, tall=.25)
    for y in (.72, .68):
        d.line((-.135, y), (0, y-.03), (.135, y), wide=.8)
    d.hatch([(.27, .42), (.13, .07)], [(.16, .40), (.07, .10)], 7)


def knife(d, **_):
    at = lambda u, v: tuple(np.array([-.42, .24])+np.array([.86, .50])*u+np.array([-.50, .86])*v)
    q = [at(.34, .045), at(.90, .045), at(1.0, -.02), at(.80, -.055), at(.34, -.05)]
    d.shape('grey', q, 1.1, False)
    d.line(at(.36, .025), at(.90, .025), wide=.7)
    d.shape('ochre', [at(0, .042), at(.34, .048), at(.34, -.05), at(0, -.05)], 1.1, False)
    for u in (.09, .24):
        d.dot(*at(u, 0), 1.9 if not d.fine else 3.2)


def hammer(d, **_):
    d.rod((-.22, .03), (.12, .78), .030, 'ochre', .95)
    q = turned([(-.22, .72), (.22, .72), (.24, .90), (-.20, .90)], (0, .80), -24)
    d.shape('grey', [(x+.10, y) for x, y in q], 1.2, False)
    d.hatch([(.0, .82), (.26, .70)], [(.04, .90), (.32, .78)], 5)


def nails(d, **_):
    for x, y, turn in ((-.24, .20, 12), (-.06, .12, -6), (.12, .22, 9), (.28, .14, -13), (.02, .34, 30)):
        f = lambda *p: turned([(a+x, b+y) for a, b in p], (x, y), turn)
        d.shape('grey', f((-.022, .52), (.022, .52), (.012, .10), (0, .0), (-.012, .10)), 1.2, False, wide=.9)
        d.shape('grey', f((-.06, .52), (-.045, .57), (.045, .57), (.06, .52)), 1.2, wide=.9)


def bundle(d, colour='dun', **_):
    """Hay or straw, bound with a rope."""
    rng = np.random.default_rng(9)
    p = [(-.40, .20), (-.42, .48), (-.30, .68), (0, .74), (.30, .68), (.42, .48), (.40, .20), (0, .12)]
    cloth(d, colour, p)
    d.line(*p, p[0], wide=.9)
    for _ in range(46 if d.fine else 22):
        x, y = -.34+.68*rng.random(), .20+.44*rng.random()
        if (x/.42)**2+((y-.43)/.32)**2 < .85:
            a = rng.normal()*.35
            d.line((x-.07, y-.07*a), (x+.07, y+.07*a), wide=.75, dark=.8)
    for x in (-.19, .19):
        d.line((x, .71), (x*1.35, .44), (x, .14), wide=1.8)


def peat(d, **_):
    for x, y in ((-.24, .10), (.04, .10), (.32, .10), (-.10, .30), (.18, .30), (.04, .50)):
        cloth(d, 'waxed', [(x-.14, y), (x+.12, y), (x+.12, y+.18), (x-.14, y+.18)], False)
        d.corners((x-.14, y), (x+.12, y), (x+.12, y+.18), (x-.14, y+.18), (x-.14, y))
        d.hatch([(x-.10, y+.05), (x+.08, y+.05)], [(x-.05, y+.13), (x+.10, y+.12)], 3, dark=.6)


def comb(d, **_):
    d.shape('ochre', [(-.36, .60), (.36, .60), (.36, .44), (-.36, .44)], .8, False)
    for x in np.linspace(-.33, .33, 17 if d.fine else 12):
        d.line((x, .60), (x, .86), wide=1.)
    for x in np.linspace(-.33, .33, 25 if d.fine else 16):
        d.line((x, .44), (x, .18), wide=.8)
    for x in (-.18, 0, .18):
        d.ring(x, .52, .035, wide=.8)


def beads(d, **_):
    for k in np.linspace(-.42*np.pi, 1.42*np.pi, 22):
        d.shape('umber', circle(.27*np.cos(k), .60+.30*np.sin(k), .036), 1.3, wide=.8)
    d.line((0, .30), (0, .18), wide=1.)
    d.line((0, .24), (0, .02), wide=2.2, ink='red')
    d.line((-.07, .16), (.07, .16), wide=2.2, ink='red')


def letter(d, **_):
    q = [(-.38, .24), (-.36, .74), (.38, .76), (.37, .26)]
    d.shape('white', q, 1., False)
    for y in (.66, .58, .50):
        d.line((-.29, y), (-.05, y+.008), (.28, y+.01), wide=.8, dark=.85)
    d.shape('white', [(-.03, .27), (.03, .27), (.04, .08), (-.02, .08)], 1., False, wide=.9)
    d.shape('red', circle(.01, .10, .085, n=10), 1.)
    d.line((-.03, .10), (.05, .10), wide=.9)
    d.line((.01, .06), (.01, .14), wide=.9)


def key(d, **_):
    d.ring(-.24, .74, .115, 'grey', 1.1, wide=1.2)
    d.hollow(circle(-.24, .74, .06))
    d.ring(-.24, .74, .06, wide=1.)
    d.rod((-.155, .66), (.30, .22), .026, 'grey', 1.1)
    for u in (.78, .93):
        c = np.array([-.155, .66])+np.array([.455, -.44])*u
        d.rod(tuple(c), tuple(c+(-.10, -.10)), .024, 'grey', 1.1)


def candle_lit(d, **_):
    d.shape('white', [(-.07, .60), (.07, .60), (.08, .14), (-.08, .14)], 1., False)
    d.shape('red', [(0, .64), (-.055, .72), (.005, .92), (.055, .73)], .6)
    d.shape('ochre', [(0, .66), (-.025, .72), (.004, .80), (.026, .72)], 1.4, wide=.01, body=False)
    d.line((0, .60), (.004, .66), wide=1.2)
    d.shape('grey', [(-.24, .14), (.24, .14), (.20, .06), (-.20, .06)], 1.1, False)
    d.line((.05, .52), (.075, .42), (.05, .34), wide=.8)


def pie(d, **_):
    p = [(-.38, .50), (-.33, .24), (0, .19), (.33, .24), (.38, .50)]
    cloth(d, 'dun', p)
    d.line(*p)
    top = [(-.41, .52), (-.24, .66), (0, .71), (.24, .66), (.41, .52), (.20, .44), (0, .42), (-.20, .44)]
    cloth(d, 'dun', top)
    d.line(*top, top[0])
    for x, y in ((-.12, .56), (0, .60), (.12, .56)):
        d.line((x-.03, y-.03), (x+.03, y+.03), wide=1.4)
    d.hatch([(-.38, .50), (.38, .50)], [(-.36, .45), (.36, .45)], 12)


def honey(d, **_):
    G.clay_pot(d)
    d.tint('ochre', [(-.20, .62), (.20, .62), (.16, .44), (.08, .40), (.05, .30), (.0, .42), (-.14, .46)], 1.6)
    d.line((-.20, .60), (-.14, .46), (.0, .42), (.05, .30), (.09, .41), (.16, .45), (.20, .60), wide=.8)


def leaf_of(draw, **how):
    return of(draw, **how)


PICTURES = {
    'anvil': anvil, 'horseshoe': horseshoe, 'bellows': bellows, 'charcoal': basket, 'watch': watch, 'trough': trough, 'sheaf': sheaf, 'plough': plough, 'flail': flail, 'spade': spade,
    'broom': broom, 'fork': fork, 'word': word, 'pail': pail, 'church': church, 'gate': gate, 'stocks': stocks, 'arm': arm, 'fist': fist, 'hand': hand, 'swimmer': swimmer,
    'tally': tally, 'purse': purse, 'balance': balance, 'chest': chest, 'scrip': scrip, 'arms': arms, 'sack': of(sack, mark='cross'),
    'man-hood': head, 'man-coif': of(head, top='coif', coat='grey'), 'man-hat': of(head, top='hat', coat='russet', beard='brown'), 'man-bare': of(head, top='bare', coat='madder'), 'man-beard': of(head, top='bare', coat='grey', beard='brown'),
    'old-man': of(head, top='bald', coat='russet', beard='white', old=True), 'priest': of(head, top='tonsure', coat='waxed'), 'woman': of(head, top='veil', coat='blue', woman=True), 'old-woman': of(head, top='veil', coat='russet', old=True, woman=True),
    'sunrise': of(day_part, which='sunrise'), 'noon': of(day_part, which='noon'), 'sunset': of(day_part, which='sunset'), 'night': moon, 'bell': bell, 'feast': feast, 'bed': bed, 'meal': table, 'promise': knot,
    'farthing': of(coin, size=.42), 'halfpenny': of(coin, size=.56), 'penny': of(coin, size=.67), 'halfgroat': of(coin, size=.85), 'groat': coin,
    'quarter-noble': of(coin, gold=True, size=.74, shield=True), 'half-noble': of(coin, gold=True, size=.92, ship=True), 'noble': of(coin, gold=True, size=1.08, ship=True),
    'pointer': pointer, 'done': done, 'up': arrow, 'down': of(arrow, turn=180),
    'eggs': eggs, 'hen': hen, 'corn': of(sack, mark='corn'), 'flour': of(sack, mark='cross'), 'apples': of(basket, load='apples'), 'onions': onions, 'leeks': leeks, 'herring': herring,
    'fleece': fleece, 'yarn': yarn, 'cloth': bolt, 'hide': hide, 'rope': rope, 'barrel': barrel, 'jug': jug, 'knife': knife, 'hammer': hammer, 'nails': nails, 'hay': bundle, 'peat': peat, 'comb': comb, 'beads': beads,
    'letter': letter, 'key': key, 'light': candle_lit, 'pie': pie, 'honey': honey,
}
