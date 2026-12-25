"""What the painter of a parish church drew: large figures with a firm red or
dark outline that swells and thins, flesh that is hardly more than plaster,
thin colour in the clothes with a darker brush along the folds, and red or
yellow earth over the ground between them. So it is at Ickleton, Beckley,
Pickworth and Easby, see docs/history/rooms.md. Each drawing takes a Fresco
whose frame is set."""
import numpy as np

from mural import BLACK, GREEN, GREY, RED, WHITE, YELLOW

FACE = np.array([.690, .540, .405])
BROWN = np.array([.185, .092, .050])
LINE = np.array([.130, .046, .032])


def oval(at, rx, ry, a=0., b=2*np.pi, n=22):
    t = np.linspace(a, b, n, endpoint=b-a < 6.28)
    return np.asarray(at, float)+np.stack([rx*np.cos(t), ry*np.sin(t)], 1)


def head(m, at, r, turn=0., hair=BROWN, beard=False, halo=YELLOW, cross=False, veil=None, line=None, cell=None):
    """turn runs from -1, looking to the left, to 1."""
    at = np.asarray(at, float)
    m.spare(at, 1.2*r)
    w = line or .055*r
    fine = cell or max(.0065, .12*r*m.scale)
    if halo is not None:
        m.fill(oval(at+[0., .10*r], 1.75*r, 1.75*r, n=40), halo, .3, cell=max(fine, .014))
        m.line(oval(at+[0., .10*r], 1.75*r, 1.75*r, n=26), LINE, 1.2*w*m.scale, closed=True)
        if cross:
            for a in (0., .5*np.pi, np.pi):
                d = np.array([np.cos(a), np.sin(a)])
                m.line([at+[0., .1*r]+d*1.0*r, at+[0., .1*r]+d*1.72*r], RED, .30*r*m.scale, soft=False)
    top = hair if veil is None else veil
    m.fill(np.array([[-1.02, -.20], [-1.22, -1.05], [-.80, -1.18], [-.62, -.60], [.62, -.60], [.80, -1.18], [1.22, -1.05], [1.02, -.20],
                     [1.02, .45], [.62, .98], [0., 1.18], [-.62, .98], [-1.02, .45]])*r+at, top, .15, cell=fine, soft=True)
    f = at+[.12*turn*r, -.06*r]
    face = np.array([[-.70, .30], [-.66, -.35], [-.36, -.86], [0., -1.0], [.36, -.86], [.66, -.35], [.70, .30], [.38, .72], [-.38, .72]])*r+f
    m.fill(face, FACE, .1, cell=fine, soft=True)
    if beard:
        m.fill(np.array([[-.62, -.10], [-.34, -.42], [0., -.34], [.34, -.42], [.62, -.10], [.56, -.75], [.22, -1.25], [0., -1.05], [-.22, -1.25], [-.56, -.75]])*r+f, hair, .15, cell=fine, soft=True)
    t = .22*turn*r
    px = w*m.scale
    for k in (-1., 1.):
        m.glaze([f+[t+k*.36*r, -.22*r], f+[t+k*.42*r, -.30*r], f+[t+k*.36*r, -.34*r]], RED*1.3, .26*r*m.scale, .32)
    m.line(face, LINE, px, closed=True)
    for k in (-1., 1.):
        e = f+[t+k*.31*r, .12*r]
        m.line([e+[-.17*r, -.01*r], e+[0., .085*r], e+[.17*r, -.01*r]], LINE, px)
        m.line([e+[-.15*r, -.02*r], e+[0., -.065*r], e+[.15*r, -.02*r]], LINE, .6*px)
        m.disc(e+[.05*turn*r, .01*r], .052*r, LINE, cell=max(.004, .4*fine))
        m.line([e+[-.20*r, .20*r], e+[.02*r, .27*r], e+[.21*r, .20*r]], LINE, .9*px)
    m.line([f+[t-.10*r, .34*r], f+[t+.02*r, .05*r], f+[t+.08*r*(1 if turn >= 0 else -1), -.20*r], f+[t-.06*r, -.22*r]], LINE, .9*px)
    m.line([f+[t-.17*r, -.47*r], f+[t, -.44*r], f+[t+.17*r, -.47*r]], RED, 1.3*px)
    for k in (-1., 1.):
        for q in (.80, .98, 1.12):
            m.line([at+[k*.30*q*r, 1.02*q*r], at+[k*.92*q*r, .52*r], at+[k*1.04*q*r, -.30*r], at+[k*.98*q*r, -1.02*r]], top*.45, .55*px, thin=.35)


def hand(m, at, a, size, open_=True):
    """Seen from the palm, its fingers towards the angle a."""
    c, s = np.cos(a), np.sin(a)
    turn = np.array([[c, s], [-s, c]])
    p = np.array([[-.10, -.28], [.42, -.34], [1.02, -.30], [1.06, -.12], [1.12, .02], [1.02, .22], [.50, .26], [.62, .56], [.44, .62], [.20, .32], [-.10, .24]])
    m.fill(p*size@turn+at, FACE, .1, cell=max(.0045, .14*size*m.scale))
    m.line(p*size@turn+at, LINE, .07*size*m.scale, closed=True)
    for y in (-.16, -.02, .11):
        m.line(np.array([[.50, y], [1.04, y]])*size@turn+at, LINE, .05*size*m.scale, soft=False)


def drape(m, outline, rgb, folds=(), hem=None, wide=.012, cell=.015, soft=True, thin=.22):
    """A garment: its colour, its outline and the lines of its folds."""
    m.fill(np.asarray(outline, float), rgb, thin, cell=cell, soft=soft)
    if hem is not None:
        m.line(hem, YELLOW, 2.2*wide)
    for f in folds:
        m.glaze(np.asarray(f, float)+[.020/max(m.scale, .5), 0.], np.asarray(rgb)*.42, 5.5*wide, .42)
    m.line(outline, LINE, wide, soft=soft, closed=True)
    for f in folds:
        m.line(f, LINE, .8*wide, taper=True)


def cloth_edge(x0, x1, y, waves, deep):
    """The lower edge of a skirt, in curls."""
    x = np.linspace(x0, x1, 2*waves+1)
    return np.stack([x, y+deep*(np.arange(len(x)) % 2)], 1)


def christopher(m, wide=.90, high=3.45):
    """Saint Christopher with the child on his shoulder in the ford. Whoever
    saw him would not die unshriven that day, so he faces the door."""
    for off in (0., .055):
        m.line([(-wide-off, -off), (wide+off, -off), (wide+off, high+off), (-wide-off, high+off)], RED, .022, soft=False, closed=True)
    inside = lambda y0, y1: np.array([[-wide, y0], [wide, y0], [wide, y1], [-wide, y1]])
    m.wash(inside(.70, high), YELLOW, .42)
    m.wash(inside(.02, .74), GREY*1.5, .45)
    for _ in range(46):
        p = np.array([m.rng.uniform(-wide+.08, wide-.08), m.rng.uniform(1.0, high-.08)])
        m.rose(p, m.rng.uniform(.028, .038), RED)
    # the river with its fish, between two banks
    for k, y in enumerate(np.arange(.08, .72, .085)):
        x = np.linspace(-wide+.05, wide-.05, 27)
        m.line(np.stack([x, y+.018*np.sin(x*17.+k*1.9)], 1), GREY if k % 2 else GREEN*.8, .014, thin=.3)
    for x, y, s in ((-.50, .20, 1.), (.50, .44, -1.), (.04, .10, 1.)):
        body = np.array([[-.20, 0.], [-.08, .055], [.08, .05], [.17, 0.], [.24, .06], [.22, 0.], [.24, -.06], [.17, -.01], [.08, -.05], [-.08, -.045]])*[s, 1.]+[x, y]
        m.fill(body, WHITE, .2, cell=.008)
        m.line(body, LINE, .008, closed=True)
        m.disc((x-.14*s, y+.012), .009, LINE, cell=.005)
    for k in (-1., 1.):
        bank = np.array([[k*wide*.98, .02], [k*wide*.98, .92], [k*(wide-.10), .86], [k*(wide-.07), .60], [k*(wide-.20), .52], [k*(wide-.13), .30], [k*(wide-.24), .04]])
        m.fill(bank, YELLOW*.75, .35)
        m.line(bank[1:], LINE, .012)
    # his legs stand in the water to the calf
    for k, x in ((-1., -.17), (1., .22)):
        leg = np.array([[x-.10, 1.10], [x-.115, .80], [x-.075, .30], [x-.12*(k < 0)-.05, .20], [x+.12*(k > 0)+.05, .20], [x+.055, .32], [x+.10, .80], [x+.10, 1.10]])
        m.fill(leg, FACE, .15)
        m.line(leg, LINE, .013)
        m.line([(x-.03, .92), (x, .86), (x+.03, .92)], LINE, .008)
    # the pole has put out leaves
    m.line([(-.78, .12), (-.74, 1.2), (-.77, 2.2), (-.75, 3.05)], BROWN, .062)
    for x, y, a in ((-.70, 2.95, .5), (-.82, 3.0, 2.5), (-.75, 3.16, 1.5), (-.60, 3.10, .9), (-.90, 3.14, 2.2), (-.68, 2.70, .2), (-.84, 2.62, 2.9)):
        t = np.array([np.cos(a), np.sin(a)])
        s = np.array([-t[1], t[0]])
        o = np.array([x, y])
        m.fill(np.array([o-t*.09, o+s*.035, o+t*.11, o-s*.035]), GREEN, .2, cell=.009, soft=True)
        m.line([o-t*.12, o+t*.08], LINE, .006)
    cloak = np.array([[-.30, 2.36], [-.58, 2.0], [-.62, 1.45], [-.70, .92], [-.38, .98], [.0, 1.2], [.42, .92], [.74, .80], [.62, 1.45], [.60, 2.05], [.36, 2.38], [0., 2.44]])
    drape(m, cloak, YELLOW, [[(.50, 2.0), (.55, 1.5), (.62, .92)], [(-.52, 1.95), (-.54, 1.4), (-.60, 1.0)]], wide=.014)
    coat = np.concatenate([[[-.27, 2.33], [-.31, 1.9], [-.25, 1.62], [-.38, 1.12]], cloth_edge(-.38, .42, 1.02, 5, .05), [[.42, 1.12], [.29, 1.62], [.34, 1.9], [.30, 2.33], [.1, 2.40], [-.1, 2.40]]])
    drape(m, coat, RED, [[(-.20, 1.58), (-.26, 1.3), (-.29, 1.08)], [(-.06, 1.58), (-.08, 1.3), (-.10, 1.05)], [(.10, 1.58), (.13, 1.3), (.13, 1.05)], [(.22, 1.58), (.29, 1.3), (.31, 1.08)],
                        [(-.20, 2.25), (-.10, 2.0), (-.16, 1.75)], [(.18, 2.25), (.08, 2.0), (.14, 1.72)], [(-.12, 1.95), (0., 1.88), (.12, 1.95)]], wide=.014)
    m.line([(-.26, 1.64), (.02, 1.60), (.29, 1.64)], BLACK, .045)
    m.disc((.02, 1.605), .030, YELLOW, cell=.007)
    drape(m, [[-.28, 2.30], [-.50, 2.18], [-.76, 1.98], [-.80, 2.10], [-.70, 2.20], [-.74, 2.06], [-.52, 1.92], [-.30, 2.02]], RED*1.05, [[(-.34, 2.2), (-.52, 2.08), (-.66, 2.04)]], wide=.012)
    hand(m, (-.745, 2.12), 1.75, .10)
    drape(m, [[.29, 2.28], [.50, 2.05], [.60, 1.80], [.42, 1.60], [.34, 1.68], [.44, 1.82], [.30, 2.02]], RED*1.05, [[(.40, 2.1), (.50, 1.9), (.48, 1.76)]], wide=.012)
    hand(m, (.38, 1.64), 3.6, .09)
    head(m, (-.045, 2.66), .185, turn=.7, beard=True, cell=.0085)
    child = np.array([[.22, 2.92], [.16, 2.62], [.24, 2.38], [.40, 2.30], [.56, 2.12], [.66, 2.18], [.60, 2.42], [.58, 2.70], [.50, 2.92]])
    drape(m, child, WHITE*.95, [[(.28, 2.8), (.30, 2.6), (.40, 2.42)], [(.46, 2.85), (.48, 2.6), (.56, 2.3)]], wide=.011)
    m.disc((.66, 2.62), .070, YELLOW*.9, cell=.009)
    m.ring((.66, 2.62), .070, LINE, .009)
    m.line([(.66, 2.69), (.66, 2.78)], LINE, .010, soft=False)
    hand(m, (.19, 2.70), 1.9, .065)
    head(m, (.36, 3.06), .110, turn=-.5, cross=True, cell=.0062, hair=YELLOW*.55)


def robed(m, robe, mantle, turn=0., beard=False, hair=BROWN, halo=YELLOW, key=False):
    """Somebody who stands, one unit high, in a mantle over a gown."""
    skirt = np.concatenate([[[-.13, .80], [-.12, .55], [-.17, .20]], cloth_edge(-.19, .19, .02, 4, .02), [[.17, .20], [.12, .55], [.13, .80], [0., .83]]])
    drape(m, skirt, robe, [[(-.06, .5), (-.09, .25), (-.10, .05)], [(.03, .5), (.04, .25), (.03, .04)], [(.09, .5), (.12, .25), (.13, .05)]], wide=.0125)
    cloak = np.array([[-.10, .83], [-.19, .70], [-.18, .45], [-.23, .12], [-.12, .22], [-.02, .34], [.10, .28], [.19, .36], [.20, .60], [.17, .74], [.10, .83], [0., .80]])
    drape(m, cloak, mantle, [[(-.13, .7), (-.02, .55), (.12, .48)], [(-.14, .6), (-.05, .45), (.12, .38)], [(-.15, .5), (-.12, .35), (-.18, .18)]], wide=.0125)
    hand(m, (.10, .60), .35, .070)
    if key:
        m.line([(.17, .62), (.27, .86)], LINE, .020*m.scale, soft=False)
        m.ring((.155, .59), .030, LINE, .014*m.scale)
        m.fill(np.array([[.25, .87], [.33, .83], [.31, .77], [.24, .80]]), LINE, .1)
    head(m, (0.+.02*turn, .905), .080, turn, hair, beard, halo)


def kneeling(m, robe, mantle, way=1., beard=False, veil=None, hair=BROWN):
    """Somebody who kneels towards way with raised hands, one unit high."""
    s = np.array([way, 1.])
    at = lambda p: np.asarray(p, float)*s
    gown = at([[-.03, .72], [-.10, .45], [-.20, .22], [-.40, .10], [-.46, .03], [-.30, -.01], [-.05, .01], [.19, -.01], [.25, .08], [.20, .22], [.11, .36], [.13, .56], [.08, .72]])
    drape(m, gown, robe, [at([(.05, .42), (.10, .24), (.13, .03)]), at([(-.02, .40), (-.02, .20), (-.07, .02)]), at([(-.12, .24), (-.22, .10), (-.28, .02)])], wide=.0125)
    cloak = at([[-.05, .76], [-.17, .64], [-.24, .42], [-.33, .22], [-.53, .07], [-.49, -.02], [-.36, .05], [-.20, .08], [-.10, .20], [-.03, .34], [.02, .50], [.06, .66], [.03, .75]])
    drape(m, cloak, mantle, [at([(-.12, .62), (-.16, .42), (-.24, .22), (-.42, .05)]), at([(-.04, .56), (-.10, .36), (-.18, .18)]), at([(-.19, .58), (-.22, .44)])], wide=.0135)
    for lift in (.05, 0.):
        arm = at([[.02, .66+lift], [.13, .52+lift], [.23, .58+lift], [.29, .68+lift], [.25, .71+lift], [.17, .64+lift], [.08, .72+lift]])
        drape(m, arm, np.asarray(robe)*.93, [at([(.08, .64+lift), (.15, .57+lift), (.22, .63+lift)])], wide=.0115)
        hand(m, at((.275, .70+lift)), 1.25 if way > 0 else np.pi-1.25, .085)
    head(m, at((.015, .865)), .092, .75*way, hair, beard, veil=veil)


def judge(m):
    """Christ on the rainbow above the arch, showing his wounds. The arch
    leaves no room for his legs, so his knees spread over it. One unit from
    the seat to the crown."""
    lap = np.array([[-.20, .34], [-.34, .30], [-.58, .20], [-.70, .06], [-.72, -.16], [-.56, -.20], [-.46, -.06], [-.20, -.02], [.0, .02],
                    [.20, -.02], [.46, -.06], [.56, -.20], [.72, -.16], [.70, .06], [.58, .20], [.34, .30], [.20, .34], [0., .30]])
    folds = [[(k*.10, .24), (k*.30, .14), (k*.52, .10), (k*.64, -.10)] for k in (-1., 1.)]
    folds += [[(k*.05, .17), (k*.22, .06), (k*.42, .02)] for k in (-1., 1.)]+[[(-.18, .27), (0., .20), (.18, .27)], [(-.12, .12), (0., .06), (.12, .12)]]
    drape(m, lap, RED, folds, wide=.015)
    chest = np.array([[-.13, .73], [-.20, .66], [-.165, .50], [-.17, .34], [0., .27], [.17, .34], [.165, .50], [.20, .66], [.13, .73], [0., .76]])
    m.fill(chest, FACE, .45, soft=True)
    for k in (-1., 1.):
        arm = np.array([[k*.15, .72], [k*.27, .64], [k*.44, .50], [k*.56, .62], [k*.575, .80], [k*.505, .80], [k*.475, .66], [k*.40, .61], [k*.27, .73]])
        m.fill(arm, FACE, .45, soft=True)
        m.line(arm, LINE, .013, closed=True)
        hand(m, (k*.545, .83), .5*np.pi-k*.18, .105)
        m.disc((k*.56, .885), .015, RED)
        for q in (0., .018):
            m.line([(k*(.56-q), .87), (k*(.545-q), .74), (k*(.53-.5*q), .64)], RED*1.1, .007, thin=.3)
    m.line(chest, LINE, .013, closed=True)
    for y, w in ((.60, .10), (.545, .11), (.49, .11)):
        m.line([(-w, y+.015), (-.02, y-.006)], LINE, .006, thin=.4)
        m.line([(.02, y-.006), (w, y+.015)], LINE, .006, thin=.4)
    m.line([(0., .66), (.004, .44)], LINE, .006, thin=.4)
    m.disc((0., .385), .010, LINE)
    m.line([(.085, .56), (.125, .53)], RED, .020, soft=False)
    m.line([(.10, .54), (.095, .44), (.105, .36)], RED*1.1, .010)
    # the mantle over his left shoulder
    scarf = np.array([[.13, .76], [.25, .70], [.25, .52], [.21, .34], [.12, .32], [.16, .50], [.10, .66]])
    drape(m, scarf, RED, [[(.18, .72), (.20, .54), (.17, .36)]], wide=.013)
    head(m, (0., .905), .128, 0., beard=True, cross=True)


def angel(m, way=1., robe=WHITE):
    """Half in a cloud, sounding a long trumpet towards way."""
    s = np.array([way, 1.])
    for wing in ([[.02, .30], [-.22, .62], [-.46, .74], [-.62, .60], [-.50, .52], [-.56, .40], [-.40, .36], [-.44, .24], [-.26, .20], [-.10, .06]],):
        w = np.array(wing)*s
        m.fill(w, YELLOW, .30, soft=True)
        m.line(w, LINE, .012, closed=True)
        for k in range(6):
            a, b = np.array([-.07-.045*k, .16+.065*k])*s, np.array([-.36-.045*k, .24+.075*k])*s
            m.line([a, .5*(a+b)+[0., .03], b], RED, .010, taper=True)
        m.line(np.array([[-.06, .14], [-.16, .30], [-.30, .50], [-.44, .62]])*s, LINE, .010)
    body = np.array([[-.10, .42], [-.15, .20], [-.20, -.06], [-.05, -.02], [.05, -.08], [.18, -.03], [.14, .20], [.10, .42]])*s
    drape(m, body, robe, [[(-.05*way, .35), (-.08*way, .15), (-.10*way, 0.)], [(.05*way, .3), (.05*way, .1), (.08*way, 0.)]], wide=.011)
    arm = np.array([[.07, .38], [.24, .28], [.34, .40], [.30, .44], [.22, .36], [.08, .28]])*s
    drape(m, arm, robe*.95, wide=.010)
    x = np.linspace(-.24, .24, 13)
    m.line(np.stack([x, -.08+.035*np.abs(np.sin(x*19.))], 1), GREY, .020)
    a, b = np.array([.10, .485])*s, np.array([.74, .60])*s
    m.line([a, b], YELLOW*.8, .026, soft=False)
    bell = np.array([[.70, .575], [.84, .555], [.80, .68], [.70, .615]])*s
    m.fill(bell, YELLOW*.8, .15, cell=.009)
    m.line(bell, LINE, .008, closed=True)
    head(m, (0., .51), .085, way*.8, hair=YELLOW*.5)


def soul(m, way=1., arms='up', grave=False, crown=None, hair=BROWN, shroud=False):
    """One of the dead, naked as they come before their judge. Flesh is the
    plaster itself with a breath of colour, and the outline is red."""
    s = np.array([way, 1.])
    at = lambda p: np.asarray(p, float)*s
    if not grave:
        for x, y in ((-.055, .03), (.055, 0.)):
            leg = at([[x-.060, .50], [x-.066, .36], [x-.036, .24], [x-.046, .14], [x-.028, .035+y], [x-.03, y], [x+.10, y], [x+.095, .022+y],
                      [x+.030, .06+y], [x+.040, .16], [x+.034, .25], [x+.060, .38], [x+.062, .50]])
            m.fill(leg, FACE, .5, soft=True)
            m.line(leg, LINE, .011, closed=True)
            m.line(at([(x-.02, .245), (x+.012, .235)]), LINE, .006)
    trunk = at([[-.115, .80], [-.095, .66], [-.085, .56], [-.115, .47], [0., .435], [.115, .47], [.085, .56], [.095, .66], [.115, .80], [0., .835]])
    m.fill(trunk, FACE, .5, soft=True)
    m.line(trunk, LINE, .011, closed=True)
    m.line(at([(-.05, .70), (.0, .685), (.055, .70)]), LINE, .006, thin=.35)
    m.line(at([(-.035, .565), (.0, .55), (.035, .565)]), LINE, .006, thin=.35)
    m.disc(at((.01, .60)), .008, LINE)
    limbs(m, at, way, arms)
    head(m, at((0., .925)), .088, .6*way, hair=hair, halo=None)
    if shroud:
        drape(m, at([[-.13, .60], [-.12, .44], [.12, .44], [.14, .58], [.04, .54]]), WHITE, [at([(-.06, .56), (.04, .49), (.11, .52)])], wide=.010)
    if crown is not None:
        c = at([[-.10, .985], [-.115, 1.09], [-.055, 1.035], [0., 1.11], [.055, 1.035], [.115, 1.09], [.10, .985]])
        m.fill(c, crown, .15)
        m.line(c, LINE, .009, soft=False, closed=True)
    if grave:
        box = at([[-.33, .47], [.33, .47], [.27, .17], [-.27, .17]])
        m.fill(box, GREY*1.7, .35)
        m.line(box, LINE, .014, soft=False, closed=True)
        m.line(at([(-.29, .41), (.29, .41)]), LINE, .007, soft=False)
        lid = at([[.14, .66], [.45, .34], [.53, .41], [.22, .74]])
        m.fill(lid, GREY*2.1, .35)
        m.line(lid, LINE, .012, soft=False, closed=True)


def limbs(m, at, way, arms):
    """The arms of the naked: raised, joined in prayer, or torn at the hair."""
    for k in (-1., 1.):
        p, h = {'up': ([(k*.095, .785), (k*.205, .665), (k*.215, .89)], 1.57-.2*k*way),
                'pray': ([(k*.095, .785), (k*.165, .625), (.115+k*.012, .715)], 1.35 if way > 0 else np.pi-1.35),
                'grieve': ([(k*.095, .785), (k*.19, .68), (k*.07, .97)], 1.57)}[arms]
        m.line(at(p), LINE, .078*m.scale, over=False)
        m.line(at(p), FACE, .054*m.scale, thin=.45, over=False)
        hand(m, at(p[-1])+[0., .008], h, .060)


def half(m, way, arms):
    """One of the damned, of whom the flames leave the upper half to be seen."""
    at = lambda p: np.asarray(p, float)*[way, 1.]
    trunk = at([[-.12, .80], [-.10, .62], [-.11, .40], [.11, .40], [.10, .62], [.12, .80], [0., .835]])
    m.fill(trunk, FACE, .45, soft=True)
    m.line(trunk, LINE, .011, closed=True)
    limbs(m, at, way, arms)
    head(m, (0., .925), .088, .5*way, halo=None)


def devil(m, way=1., rgb=GREY*.55):
    """Dark, horned and shaggy, with a hook."""
    s = np.array([way, 1.])
    body = np.array([[-.10, .74], [-.16, .52], [-.10, .34], [-.18, .12], [-.10, .0], [-.02, .05], [-.06, .16], [.02, .30], [.10, .14], [.08, .0], [.20, .03], [.16, .16], [.14, .40], [.16, .56], [.10, .74]])*s
    m.fill(body, rgb, .1, soft=True)
    for x, y in ((-.05, .6), (.05, .55), (-.03, .45), (.08, .42), (.0, .66)):
        m.line(np.array([[x-.03, y+.02], [x, y-.03], [x+.03, y+.02]])*s, WHITE*.8, .007)
    face = np.array([[-.09, .92], [-.14, 1.06], [-.05, .98], [.05, .98], [.14, 1.06], [.10, .92], [.22, .84], [.12, .80], [.16, .75], [.02, .73], [-.09, .78]])*s
    m.fill(face, rgb, .1, cell=.009)
    m.disc(np.array([.03, .89])*s, .020, YELLOW, cell=.006)
    m.line(np.array([[.05, .805], [.11, .815], [.19, .83]])*s, RED, .014)
    m.line(np.array([[-.14, .40], [-.30, .34], [-.36, .52], [-.28, .58]])*s, rgb, .024)
    for p in ([[.08, .68], [.26, .56], [.42, .66]], [[-.08, .68], [.16, .48], [.36, .52]]):
        m.line(np.array(p)*s, rgb, .046)
    m.line(np.array([[.14, .30], [.58, .86], [.66, .82], [.62, .74]])*s, LINE, .018)


def hell(m, way=1.):
    """The mouth of a beast, wide open, with fire in it. It gapes against way."""
    s = np.array([-way, 1.])
    skull = np.array([[1.0, .05], [1.02, .7], [.86, 1.12], [.5, 1.30], [.12, 1.22], [-.28, .98], [-.40, .84], [-.22, .80], [.1, .82], [.42, .74], [.54, .52], [.44, .30], [.12, .16], [-.22, .20], [-.34, .12], [-.12, .0], [.4, -.03]])*s
    m.fill(skull, GREEN*.8, .2, soft=True)
    m.line(skull, LINE, .016, closed=True)
    inner = np.array([[.55, .52], [.42, .74], [.08, .80], [-.20, .78], [-.02, .5], [-.18, .22], [.12, .17], [.44, .31]])*s
    m.fill(inner, RED*.8, .1, soft=True)
    for x, y, h in ((.36, .28, .42), (.16, .22, .50), (-.04, .22, .36), (.26, .24, .26), (.05, .20, .26)):
        flame = np.array([[x-.06, y], [x-.05, y+.45*h], [x+.02, y+h], [x+.03, y+.55*h], [x+.07, y+.3*h], [x+.05, y]])*s
        m.fill(flame, YELLOW*1.1, .1, cell=.010, soft=True)
    for x, y, k in ((-.18, .80, -1.), (-.02, .82, -1.), (.14, .82, -1.), (.29, .79, -1.), (-.18, .19, 1.), (-.02, .16, 1.), (.14, .17, 1.), (.30, .22, 1.)):
        tooth = np.array([[x-.05, y], [x+.05, y], [x, y+k*.12]])*s
        m.fill(tooth, WHITE, .1, cell=.009)
        m.line(tooth, LINE, .007, soft=False, closed=True)
    m.disc(np.array([.42, .99])*s, .085, WHITE, cell=.010)
    m.disc(np.array([.39, .98])*s, .036, LINE, cell=.007)
    m.ring(np.array([.42, .99])*s, .085, LINE, .014)
    m.line(np.array([[.24, 1.10], [.42, 1.17], [.60, 1.08]])*s, LINE, .016)
    m.line(np.array([[-.30, .93], [-.24, .90], [-.20, .94]])*s, LINE, .012)
    for x, y in ((.80, .3), (.84, .55), (.78, .8), (.72, .12), (.66, 1.0)):
        m.line(np.array([[x-.07, y], [x, y-.06], [x+.07, y]])*s, LINE, .009)


def city(m):
    """The heavenly Jerusalem: a gate with towers, one unit high."""
    for x, w, h in ((-.34, .15, .80), (.34, .15, .74), (0., .24, .62)):
        wall = np.array([[x-w, 0.], [x+w, 0.], [x+w, h], [x-w, h]])
        m.fill(wall, WHITE*.95, .2, soft=False)
        m.line(wall, LINE, .012, soft=False, closed=True)
        n = 3 if w < .2 else 5
        for k in range(n):
            c = x-w+(k+.5)*2*w/n
            block = np.array([[c-.6*w/n, h], [c+.6*w/n, h], [c+.6*w/n, h+.06], [c-.6*w/n, h+.06]])
            m.fill(block, WHITE*.95, .2, cell=.010)
            m.line(block, LINE, .008, soft=False, closed=True)
        for y in np.arange(.14, h-.05, .16):
            m.line([(x-w, y), (x+w, y)], RED, .007, soft=False)
        if w < .2:
            roof = np.array([[x-w-.03, h+.08], [x, h+.30], [x+w+.03, h+.08]])
            m.fill(roof, RED, .2)
            m.line(roof, LINE, .010, soft=False, closed=True)
            m.fill(oval((x, h-.18), .035, .07), BLACK, .1, cell=.008)
    gate = np.array([[-.14, 0.], [.14, 0.], [.14, .26], [.09, .38], [0., .45], [-.09, .38], [-.14, .26]])
    m.fill(gate, YELLOW, .2)
    m.line(gate, LINE, .014, soft=False)


def clouds(m, x, y, rise, high=.17):
    """The edge of heaven: a band of curls, grey under yellow under red."""
    q = np.linspace(x[0], x[1], int((x[1]-x[0])/.21)+1)
    t = np.linspace(-.15*np.pi, 1.15*np.pi, 11)
    for drop, rgb in ((0., RED*1.15), (.055, YELLOW), (.105, GREY*2.4)):
        for a, b in zip(q[:-1], q[1:]):
            c = np.array([.5*(a+b), y+rise(.5*(a+b))+high-drop])
            r = .61*(b-a)
            curl = c+np.stack([r*np.cos(t), .72*r*np.sin(t)], 1)
            m.fill(np.concatenate([curl, [c+[-r, -.20], c+[r, -.20]]]), rgb, .35, shade=.15)
            m.line(curl, LINE, .009)
    m.line(np.stack([q, y+rise(q)-.075], 1), LINE, .012)


def earth(m, x, y, high):
    """Ground with tufts of grass on it, for the graves."""
    rng = m.rng
    q = np.linspace(x[0], x[1], 9)
    top = y+high+.045*np.sin(q*5.3+1.)+rng.normal(0., .012, len(q))
    foot = [[x[1], y], [x[0], y]]
    m.wash(np.concatenate([np.stack([q, top], 1), foot]), YELLOW*.8, .62)
    m.wash(np.concatenate([np.stack([q, top-.34*high], 1), foot]), GREEN, .40)
    m.line(np.stack([q, top], 1), LINE, .012)
    for _ in range(int(5*(x[1]-x[0]))):
        p = np.array([rng.uniform(*x), rng.uniform(y+.05, y+.8*high)])
        for a in (-.5, 0., .55):
            m.line([p, p+[.35*a*.05, .035], p+[a*.06, .065]], GREEN*.55, .008, taper=True)


def powdered(m, x, y, keep, rgb, many):
    """A ground strewn with small flowers from a stencil, where keep says."""
    for _ in range(int(many*(x[1]-x[0])*(y[1]-y[0]))):
        p = np.array([m.rng.uniform(*x), m.rng.uniform(*y)])
        if keep(*p):
            m.rose(p, m.rng.uniform(.026, .036), rgb)


def doom(m, middle, arch, ring, moulding, sides, low, top):
    """The judgement over the arch of the chancel. middle is where the arch
    stands along the wall, arch the height of the centre of its curve, ring
    the radius of the stones round it, moulding the height of their crown,
    sides the ends of the wall, and low and top where the painting ends."""
    c = middle
    over = lambda x: arch+np.sqrt(np.maximum(ring**2-(np.asarray(x, float)-c)**2, 0.))
    sky, ground = 4.90, 3.08
    clear = lambda x, y: np.hypot(x-c, y-arch) > ring+.05
    m.frame()
    # The grounds come first. No plaster stays bare between the figures.
    x = np.linspace(*sides, 60)
    m.wash(np.concatenate([np.stack([x, np.maximum(over(x), sky)], 1), [[sides[1], top], [sides[0], top]]]), RED*1.25, .50)
    for a, b, rgb, strength in ((sides[0], c, YELLOW, .46), (c, sides[1], RED*.85, .66)):
        x = np.linspace(a, b, 30)
        foot = np.where(abs(x-c) < ring, over(x), ground-.1)
        m.wash(np.concatenate([np.stack([x, np.minimum(foot, sky)], 1), [[b, sky], [a, sky]]]), rgb, strength)
    powdered(m, (sides[0]+.05, sides[1]-.05), (sky+.1, top-.05), clear, WHITE, 13.)
    powdered(m, (sides[0]+.05, c-1.2), (ground, sky), clear, RED, 7.)
    far = abs(sides[0]-c)
    for k in (-1., 1.):
        earth(m, sorted((c+k*far, c+k*1.62)), low, ground-low)
        clouds(m, sorted((c+k*far, c+k*1.22)), sky, lambda q: .02*np.sin(np.asarray(q)*4.))
    # the rainbow follows the arch, and he sits on it
    a = np.linspace(.20*np.pi, .80*np.pi, 26)
    bow = lambda r: np.stack([c+(ring+r)*np.cos(a), arch+(ring+r)*np.sin(a)], 1)
    for r, rgb in ((.225, RED), (.165, YELLOW), (.105, GREEN), (.05, WHITE)):
        m.line(bow(r), rgb, .062, thin=.18, over=False)
    for r in (.257, .195, .135, .075):
        m.line(bow(r), LINE, .008)
    for k in (-1., 1.):
        angel(m.frame((c+k*2.92, sky+.24), 1.22), -k)
    kneeling(m.frame((c-1.40, sky-.02), 1.12), WHITE, YELLOW, 1., veil=WHITE)
    kneeling(m.frame((c+1.40, sky-.02), 1.12), YELLOW*.85, GREEN, -1., beard=True)
    judge(m.frame((c, moulding+.115), .745))
    # the blessed go in at the gate on his right hand, which is our left
    city(m.frame((c-2.80, 3.42), 1.22))
    soul(m.frame((c-1.98, 3.93), .88), -1., 'pray', hair=YELLOW*.6)
    soul(m.frame((c-2.30, 3.80), .90), -1., 'up')
    robed(m.frame((c-3.17, 3.04), 1.10), WHITE, RED, turn=.6, beard=True, hair=GREY*1.8, key=True)
    soul(m.frame((c-2.70, 3.05), .95), -1., 'pray', crown=YELLOW)
    soul(m.frame((c-2.36, 3.02), .92), -1., 'up', hair=YELLOW*.55, shroud=True)
    soul(m.frame((c-2.05, 3.06), .90), -1., 'pray')
    # and the others are led away on a chain
    soul(m.frame((c+1.86, 4.00), .86), 1., 'pray', hair=GREY*1.2)
    soul(m.frame((c+2.18, 3.98), .90), 1., 'grieve', hair=YELLOW*.55)
    devil(m.frame((c+2.98, 4.10), .82), -1., RED*.55)
    m.frame()
    t = np.linspace(0., 1., 27)
    chain = np.stack([c+1.80+1.02*t, 4.46+.10*t-.10*np.sin(np.pi*t*2.)**2], 1)
    for k, p in enumerate(chain):
        m.ring(p, .021 if k % 2 else .015, BLACK, .009)
    hell(m.frame((c+2.62, 2.98), 1.16), -1.)
    for x, y, w, how in ((2.42, 3.40, 1., 'up'), (2.78, 3.46, -1., 'grieve'), (2.62, 3.20, 1., 'pray')):
        half(m.frame((c+x, y-.30), .74), w, how)
    m.frame()
    for x, h in ((2.34, .30), (2.52, .40), (2.70, .33), (2.88, .42), (3.02, .28)):
        flame = np.array([[x-.09, 0.], [x-.075, .42*h], [x+.02, h], [x+.035, .55*h], [x+.095, .3*h], [x+.075, 0.]])+[c, 3.17]
        m.fill(flame, YELLOW, .12, soft=True)
        m.line(flame[1:5], RED*1.2, .013)
    # the graves open along the ground
    dead = ((-3.24, .20, 1., 'up'), (-2.62, .16, -1., 'pray'), (-2.05, .22, 1., 'up'), (2.06, .20, -1., 'up'), (2.64, .15, 1., 'up'), (3.22, .21, -1., 'pray'))
    for k, (x, y, w, how) in enumerate(dead):
        soul(m.frame((c+x, low-.12+y), .92), w, how, grave=True, hair=(BROWN, YELLOW*.55, GREY*1.5)[k % 3], shroud=k in (1, 5))
    m.frame()
    for y in (top-.012, low+.014):
        m.line([(sides[0], y), (sides[1], y)], RED, .030, soft=False)
