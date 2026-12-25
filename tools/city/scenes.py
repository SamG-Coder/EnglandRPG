"""What the painter of a parish church drew: figures with firm outlines, flat
colours and few folds, as in English wall painting of the thirteenth and
fourteenth centuries. Each drawing takes a Mural whose frame is set."""
import numpy as np

from mural import BLACK, GREEN, GREY, PINK, RED, WHITE, YELLOW

FACE = np.array([.500, .385, .275])
BROWN = np.array([.150, .080, .045])
LINE = np.array([.110, .042, .030])


def oval(at, rx, ry, a=0., b=2*np.pi, n=22):
    t = np.linspace(a, b, n, endpoint=b-a < 6.28)
    return np.asarray(at, float)+np.stack([rx*np.cos(t), ry*np.sin(t)], 1)


def mirrored(p, x=0.):
    """The same on the other side of an upright line."""
    return (np.asarray(p, float)*[-1., 1.]+[2.*x, 0.])[::-1]


def head(m, at, r, turn=0., hair=BROWN, beard=False, halo=YELLOW, cross=False, veil=None, line=None, cell=None):
    """turn runs from -1, looking to the left, to 1."""
    at = np.asarray(at, float)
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
        m.line([at+[k*.98*r, .30*r], at+[k*1.08*r, -.35*r], at+[k*1.02*r, -.95*r]], LINE, .8*px)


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
    m.line(outline, LINE, wide, soft=soft, closed=True)
    for f in folds:
        m.line(f, LINE, .75*wide, taper=True)


def cloth_edge(x0, x1, y, waves, deep):
    """The lower edge of a skirt, in curls."""
    x = np.linspace(x0, x1, 2*waves+1)
    return np.stack([x, y+deep*(np.arange(len(x)) % 2)], 1)


def christopher(m, wide=.90, high=3.45):
    """Saint Christopher with the child on his shoulder in the ford. Whoever
    saw him would not die unshriven that day, so he faces the door."""
    for off in (0., .055):
        m.line([(-wide-off, -off), (wide+off, -off), (wide+off, high+off), (-wide-off, high+off)], RED, .022, soft=False, closed=True)
    # the river with its fish, between two banks
    for k, y in enumerate(np.arange(.08, .72, .085)):
        x = np.linspace(-wide+.05, wide-.05, 27)
        m.line(np.stack([x, y+.018*np.sin(x*17.+k*1.9)], 1), GREY if k % 2 else GREEN*.8, .014, thin=.3)
    for x, y, s in ((-.50, .20, 1.), (.50, .44, -1.), (.04, .10, 1.)):
        body = np.array([[-.20, 0.], [-.08, .055], [.08, .05], [.17, 0.], [.24, .06], [.22, 0.], [.24, -.06], [.17, -.01], [.08, -.05], [-.08, -.045]])*[s, 1.]+[x, y]
        m.fill(body, WHITE, .2, cell=.008)
        m.line(body, LINE, .008, closed=True)
        m.disc((x-.14*s, y+.012), .009, LINE, cell=.005)
    m.frame(m.at, m.scale, 3)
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
    m.frame(m.at, m.scale, 7)
    cloak = np.array([[-.30, 2.36], [-.58, 2.0], [-.62, 1.45], [-.70, .92], [-.38, .98], [.0, 1.2], [.42, .92], [.74, .80], [.62, 1.45], [.60, 2.05], [.36, 2.38], [0., 2.44]])
    drape(m, cloak, YELLOW, [[(.50, 2.0), (.55, 1.5), (.62, .92)], [(-.52, 1.95), (-.54, 1.4), (-.60, 1.0)]], wide=.014)
    coat = np.concatenate([[[-.27, 2.33], [-.31, 1.9], [-.25, 1.62], [-.38, 1.12]], cloth_edge(-.38, .42, 1.02, 5, .05), [[.42, 1.12], [.29, 1.62], [.34, 1.9], [.30, 2.33], [.1, 2.40], [-.1, 2.40]]])
    drape(m, coat, RED, [[(-.20, 1.58), (-.26, 1.3), (-.29, 1.08)], [(-.06, 1.58), (-.08, 1.3), (-.10, 1.05)], [(.10, 1.58), (.13, 1.3), (.13, 1.05)], [(.22, 1.58), (.29, 1.3), (.31, 1.08)],
                        [(-.20, 2.25), (-.10, 2.0), (-.16, 1.75)], [(.18, 2.25), (.08, 2.0), (.14, 1.72)], [(-.12, 1.95), (0., 1.88), (.12, 1.95)]], wide=.014)
    m.line([(-.26, 1.64), (.02, 1.60), (.29, 1.64)], BLACK, .045)
    m.disc((.02, 1.605), .030, YELLOW, cell=.007)
    m.frame(m.at, m.scale, 11)
    drape(m, [[-.28, 2.30], [-.50, 2.18], [-.76, 1.98], [-.80, 2.10], [-.70, 2.20], [-.74, 2.06], [-.52, 1.92], [-.30, 2.02]], RED*1.05, [[(-.34, 2.2), (-.52, 2.08), (-.66, 2.04)]], wide=.012)
    hand(m, (-.745, 2.12), 1.75, .10)
    drape(m, [[.29, 2.28], [.50, 2.05], [.60, 1.80], [.42, 1.60], [.34, 1.68], [.44, 1.82], [.30, 2.02]], RED*1.05, [[(.40, 2.1), (.50, 1.9), (.48, 1.76)]], wide=.012)
    hand(m, (.38, 1.64), 3.6, .09)
    head(m, (-.045, 2.66), .185, turn=.7, beard=True, cell=.0085)
    m.frame(m.at, m.scale, 20)
    child = np.array([[.22, 2.92], [.16, 2.62], [.24, 2.38], [.40, 2.30], [.56, 2.12], [.66, 2.18], [.60, 2.42], [.58, 2.70], [.50, 2.92]])
    drape(m, child, WHITE*.95, [[(.28, 2.8), (.30, 2.6), (.40, 2.42)], [(.46, 2.85), (.48, 2.6), (.56, 2.3)]], wide=.011)
    m.disc((.66, 2.62), .070, YELLOW*.9, cell=.009)
    m.ring((.66, 2.62), .070, LINE, .009)
    m.line([(.66, 2.69), (.66, 2.78)], LINE, .010, soft=False)
    hand(m, (.19, 2.70), 1.9, .065)
    head(m, (.36, 3.06), .110, turn=-.5, cross=True, cell=.0062, hair=YELLOW*.55)


def robed(m, robe, mantle, face=None, turn=0., hands='pray', beard=False, hair=BROWN, veil=None, halo=YELLOW):
    """Somebody who stands, one unit high, in a mantle over a gown."""
    skirt = np.concatenate([[[-.13, .80], [-.12, .55], [-.17, .20]], cloth_edge(-.19, .19, .02, 4, .02), [[.17, .20], [.12, .55], [.13, .80], [0., .83]]])
    drape(m, skirt, robe, [[(-.06, .5), (-.09, .25), (-.10, .05)], [(.03, .5), (.04, .25), (.03, .04)], [(.09, .5), (.12, .25), (.13, .05)]], wide=.0105)
    cloak = np.array([[-.10, .83], [-.19, .70], [-.18, .45], [-.23, .12], [-.12, .22], [-.02, .34], [.10, .28], [.19, .36], [.20, .60], [.17, .74], [.10, .83], [0., .80]])
    drape(m, cloak, mantle, [[(-.13, .7), (-.02, .55), (.12, .48)], [(-.14, .6), (-.05, .45), (.12, .38)], [(-.15, .5), (-.12, .35), (-.18, .18)]], wide=.0105)
    if hands == 'pray':
        hand(m, (.02+.12*turn, .60), 1.45-.5*turn, .062)
    head(m, (0.+.02*turn, .905), .072, turn, hair, beard, halo, veil=veil)


def judge(m):
    """Christ on the rainbow, showing his wounds. One unit from foot to crown."""
    for k, rgb in enumerate((RED, YELLOW, GREEN)):
        m.line(oval((0., .06), .70-.045*k, .40-.045*k, .12*np.pi, .88*np.pi, 15), rgb, .045*m.scale, thin=.25)
    m.frame(m.at, m.scale, 2)
    cloak = np.array([[-.16, .74], [-.27, .62], [-.25, .42], [-.36, .30], [-.33, .12], [-.20, .02], [.0, .05], [.20, .02], [.33, .12], [.36, .30], [.25, .42], [.27, .62], [.16, .74]])
    drape(m, cloak, RED, [[(-.26, .32), (-.16, .22), (-.20, .06)], [(-.10, .30), (-.05, .18), (-.10, .06)], [(.26, .32), (.16, .22), (.20, .06)], [(.10, .30), (.05, .18), (.10, .06)], [(-.20, .36), (0., .28), (.20, .36)]], wide=.011)
    chest = np.array([[-.10, .73], [-.13, .60], [-.10, .42], [0., .38], [.10, .42], [.13, .60], [.10, .73]])
    m.fill(chest, FACE, .12, soft=True)
    m.line(chest, LINE, .009, closed=True)
    m.line([(-.06, .60), (0., .57), (.06, .60)], LINE, .006)
    m.line([(.055, .55), (.075, .52)], RED, .016, soft=False)
    m.line([(.065, .53), (.060, .46)], RED, .006)
    for k in (-1., 1.):
        arm = np.array([[k*.13, .71], [k*.27, .60], [k*.36, .74], [k*.33, .78], [k*.26, .69], [k*.13, .64]])
        m.fill(arm, FACE, .12)
        m.line(arm, LINE, .009, closed=True)
        hand(m, (k*.35, .765), .5*np.pi-k*.25, .068)
        m.disc((k*.365, .795), .010, RED, cell=.005)
        foot = np.array([[k*.07, .06], [k*.04, -.05], [k*.09, -.08], [k*.13, -.04], [k*.13, .05]])
        m.fill(foot, FACE, .12, soft=True)
        m.line(foot, LINE, .008)
        m.disc((k*.09, -.03), .008, RED, cell=.005)
    head(m, (0., .865), .088, 0., beard=True, cross=True)


def angel(m, way=1., robe=WHITE):
    """Half in a cloud, sounding a long trumpet towards way."""
    s = np.array([way, 1.])
    for wing in ([[.02, .30], [-.22, .62], [-.46, .74], [-.62, .60], [-.50, .52], [-.56, .40], [-.40, .36], [-.44, .24], [-.26, .20], [-.10, .06]],):
        w = np.array(wing)*s
        m.fill(w, YELLOW, .25, soft=True)
        m.line(w, LINE, .011, closed=True)
        for k in range(4):
            a, b = np.array([-.10-.05*k, .22+.07*k])*s, np.array([-.42-.04*k, .26+.12*k])*s
            m.line([a, .5*(a+b)+[0., .03], b], RED, .008)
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


def soul(m, way=1., arms='up', grave=False, crown=None):
    """One of the dead, naked and small, as they come before their judge."""
    s = np.array([way, 1.])
    if not grave:
        for x in (-.05, .06):
            leg = np.array([[x-.045, .48], [x-.05, .25], [x-.03, .02], [x+.07, .0], [x+.03, .06], [x+.04, .25], [x+.05, .48]])*s
            m.fill(leg, FACE, .15, cell=.010)
            m.line(leg, LINE, .009)
    trunk = np.array([[-.10, .78], [-.08, .60], [-.10, .45], [0., .42], [.10, .45], [.08, .60], [.10, .78], [0., .82]])*s
    m.fill(trunk, FACE, .15, cell=.010, soft=True)
    m.line(trunk, LINE, .009, closed=True)
    for k in (-1., 1.):
        p = [(k*.10, .77), (k*.20, .66), (k*.20, .88)] if arms == 'up' else [(k*.10, .77), (k*.17, .62), (.06+k*.01, .66)]
        m.line(np.array(p)*s, LINE, .066*m.scale, soft=False)
        m.line(np.array(p)*s, FACE, .046*m.scale, soft=False)
    head(m, (0., .915), .080, .6*way, hair=BROWN if way > 0 else YELLOW*.5, halo=None)
    if crown is not None:
        c = np.array([[-.09, .97], [-.10, 1.06], [-.05, 1.01], [0., 1.08], [.05, 1.01], [.10, 1.06], [.09, .97]])
        m.fill(c, crown, .15, cell=.008)
        m.line(c, LINE, .007, closed=True)
    if grave:
        box = np.array([[-.30, .44], [.30, .44], [.24, .20], [-.24, .20]])
        m.fill(box, GREY*1.3, .25)
        m.line(box, LINE, .012, soft=False, closed=True)
        lid = np.array([[.16, .62], [.44, .34], [.50, .40], [.22, .68]])*s
        m.fill(lid, GREY*1.5, .25)
        m.line(lid, LINE, .010, soft=False, closed=True)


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


def doom(m, middle, arch, moulding, top, reach):
    """The judgement over the arch of the chancel. middle is where the arch
    stands along the wall, arch the height of its crown and moulding that of
    the stones round it, top the height that is left for the painting and reach
    its half width."""
    for y in (top, top+.075):
        m.line([(middle-reach, y), (middle+reach, y)], RED, .024, soft=False)
    c = middle
    # he sits right on the moulding, and his feet hang down to it
    high = (top-moulding)/1.07
    judge(m.frame((c, moulding+.09*high), high, 1))
    for k in (-1., 1.):
        angel(m.frame((c+k*1.12, top-.80), .80, 1), k)
    robed(m.frame((c-1.95, arch-.34), 1.04, 1), WHITE, YELLOW*.9, turn=.7, veil=WHITE)
    robed(m.frame((c+1.95, arch-.34), 1.04, 1), YELLOW*.8, RED, turn=-.7, hair=YELLOW*.5)
    # the blessed go up on his right hand, which is our left
    city(m.frame((c-2.82, arch-.92), 1.25, 1))
    soul(m.frame((c-2.24, 3.35), .62, 12), -1., 'pray', crown=YELLOW)
    soul(m.frame((c-2.66, 3.22), .64, 12), -1., 'pray')
    soul(m.frame((c-3.08, 3.12), .62, 12), -1., 'up')
    hell(m.frame((c+2.58, 3.02), .98, 1), -1.)
    devil(m.frame((c+2.10, 3.62), .74, 14), 1.)
    soul(m.frame((c+2.40, 3.18), .56, 14), 1., 'up')
    soul(m.frame((c+2.02, 2.92), .56, 14), 1., 'pray')
    devil(m.frame((c+3.12, 4.42), .70, 8), -1.)
    # the graves open along the ground
    for x, w in ((-3.05, 1.), (-2.35, -1.), (2.32, 1.), (3.0, -1.)):
        soul(m.frame((c+x, 2.32), .66, 1), w, 'up', grave=True)
