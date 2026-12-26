"""Carved and painted wood: the images of a parish church.

A figure is a solid given by its distance to every point, cut out of that as a
carver takes it from the block. Units are its height, front towards negative y,
its foot at the origin. The paint is worn where candles, damp and hands have
been at it, down to the white ground and the oak below."""
import numpy as np

from kit import Mesh, unit
from weather import noise, smooth

GESSO, OAK = np.array([.50, .455, .37]), np.array([.115, .080, .050])
FLESH, BLOOD = np.array([.54, .365, .255]), np.array([.25, .025, .018])
RED, BLUE = np.array([.345, .062, .038]), np.array([.105, .165, .235])
GREEN, GOLD = np.array([.120, .190, .095]), np.array([.430, .285, .095])
WHITE, BROWN = np.array([.55, .51, .43]), np.array([.105, .060, .032])
ROSE = np.array([.300, .135, .100])


def soft(a, b, k):
    """The nearer of two surfaces, with a rounded joint of size k."""
    h = np.clip(.5+.5*(b-a)/k, 0., 1.)
    return b+(a-b)*h-k*h*(1.-h)


def limb(p, a, b, ra, rb):
    """A round thing from a to b, as thick as ra and rb at its ends."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b-a
    t = np.clip((p-a)@d/(d@d), 0., 1.)
    return np.linalg.norm(p-a-t[:, None]*d, axis=1)-(ra+(rb-ra)*t)


def egg(p, c, r):
    q, r = p-np.asarray(c, float), np.asarray(r, float)
    k = np.linalg.norm(q/r, axis=1)
    return k*(k-1.)/np.maximum(np.linalg.norm(q/r**2, axis=1), 1e-9)


coarse = [1.]                    # larger where a figure is only seen from far away


class Block:
    """What has been cut so far at a cloud of points, and its colours."""

    def __init__(self, p):
        self.p = p
        self.d = np.full(len(p), 9.)
        self.rgb = np.zeros((len(p), 3))

    def add(self, d, rgb, k=.008):
        near = np.clip(.5+(self.d-d)/.005, 0., 1.)[:, None]
        self.rgb = self.rgb*(1.-near)+np.asarray(rgb)*near
        self.d = soft(self.d, d, k)

    def cut(self, d):
        """Take away what lies within d."""
        self.d = np.maximum(self.d, -d)

    def tint(self, rgb, where):
        """Paint on top: where runs from nothing to one."""
        w = np.clip(where, 0., 1.)[:, None]
        self.rgb = self.rgb*(1.-w)+np.asarray(rgb)*w


def folds(turn, z, seed, many):
    """Ridges that run down a cloth, rounded in front and sharp behind."""
    a = turn*many+seed[0]+1.1*np.sin(2.*turn+seed[1])+2.2*np.sin(3.1*z+seed[2])
    b = turn*(many*.5+1.)+seed[2]+1.6*np.sin(2.3*z+seed[0])
    return .62*(1.-2.*np.abs(np.sin(.5*a)))+.38*np.cos(b)


GOWN = dict(z=[0., .06, .22, .40, .50, .62, .72, .785, .82], wide=[.158, .150, .128, .118, .098, .104, .118, .098, .040],
            deep=[.118, .112, .095, .088, .072, .078, .076, .060, .040])


def gown(p, seed, sway=.022, grow=1., top=.82, base=0., deep=.13, many=9, shape=GOWN):
    """A long garment on a standing body, as a distance and the way round it."""
    z = np.clip(p[:, 2], 0., .82)
    wide, thick = (np.interp(z, shape['z'], shape[k])*grow for k in ('wide', 'deep'))
    x = p[:, 0]-sway*np.sin(np.pi*z/.82)
    y = p[:, 1]
    turn = np.arctan2(y/thick, x/wide)
    out = np.hypot(x/wide, y/thick)
    amount = deep*np.clip(1.15-z/.62, .06, 1.)**1.1
    d = (out-1.-amount*folds(turn, z, seed, many))*np.minimum(wide, thick)*.82
    return np.maximum(np.maximum(d, base-p[:, 2]), p[:, 2]-top), turn


def head(b, c, size=1., nod=(0., 0.), hair=BROWN, beard=None, long=True, flesh=FLESH, eyes='open'):
    """A head with its neck, turned by nod: to its side and forward."""
    s, f = np.sin(nod), np.cos(nod)
    side = np.array([[f[0], 0., s[0]], [0., 1., 0.], [-s[0], 0., f[0]]])
    down = np.array([[1., 0., 0.], [0., f[1], -s[1]], [0., s[1], f[1]]])
    c = np.asarray(c, float)
    q = (b.p-c)@(side@down)/size
    x, y, z = abs(q[:, 0]), q[:, 1], q[:, 2]
    face = egg(q, (0., -.002, .006), (.0400, .0485, .0520))
    face = soft(face, egg(q, (0., -.016, -.030), (.0270, .0290, .0330)), .016)
    face = soft(face, limb(np.stack([x, y, z], 1), (0., -.0465, .010), (0., -.0580, -.0120), .0046, .0068), .006)
    face = soft(face, egg(np.stack([x, y, z], 1), (.0170, -.0365, -.0120), (.0120, .0100, .0110)), .010)
    face = soft(face, limb(q, (-.009, -.0445, -.0275), (.009, -.0445, -.0275), .0040, .0040), .004)
    face = soft(face, egg(q, (0., -.0400, -.0500), (.0110, .0090, .0085)), .008)
    socket = egg(np.stack([x, y, z], 1), (.0165, -.0520, .0090), (.0105, .0095, .0075))
    face = np.maximum(face, -socket)
    face = soft(face, egg(np.stack([x, y, z], 1), (.0160, -.0385, .0085), (.0085, .0075, .0056)), .002)
    neck = limb(q, (0., .010, -.030), (0., .012, -.105), .0235, .0265)
    b.add(size*face, flesh, .004*size)
    b.add(size*neck, flesh*.94, .010*size)
    near = b.d < .02
    row = np.stack([x, y, z], 1)
    mark = lambda at, r: near*smooth(1.6-np.linalg.norm((row-at)/r, axis=1)*1.2)*(y < -.02)
    b.tint([.33, .115, .085], mark((.0, -.047, -.0275), (.0110, .02, .0045)))
    b.tint([.44, .20, .13], .55*mark((.022, -.036, -.014), (.012, .03, .011)))
    if eyes == 'open':
        b.tint(WHITE, mark((.0160, -.045, .0085), (.0085, .02, .0036)))
        b.tint([.05, .035, .025], mark((.0160, -.045, .0085), (.0033, .02, .0036)))
    b.tint([.10, .055, .035], mark((.0160, -.045, .0125 if eyes == 'open' else .0055), (.0095, .02, .0013)))
    b.tint([.13, .075, .045], mark((.0165, -.045, .0215), (.0115, .02, .0018)))
    if hair is not None:
        # over the crown, down behind the ears and curled at the ends
        wave = .0030*np.sin(z*165.+4.*np.sin(x*60.))+.0018*np.sin(x*420.+z*60.)
        crown = egg(q, (0., .0080, .0130), (.0480, .0540, .0560))+wave
        crown = np.maximum(crown, .55*(-.0300-y)+.6*(.034-z)*(y < -.02))
        b.add(size*crown, hair, .002*size)
        if long:
            lock = limb(row, (.0390, .0030, .0150), (.0480, .0060, -.0640), .0110, .0135)+wave
            back = egg(q, (0., .030, -.035), (.0460, .0260, .0560))+wave
            b.add(size*np.minimum(lock, back), hair*.93, .004*size)
    if beard is not None:
        wave = .0022*np.sin(z*230.)+.0016*np.sin(x*520.)
        jaw = soft(egg(q, (0., -.0220, -.0460), (.0265, .0270, .0265)), limb(q, (0., -.036, -.056), (0., -.034, -.082), .0135, .0045), .012)
        jaw = np.maximum(jaw+wave, -egg(q, (0., -.050, -.0265), (.0150, .0140, .0080)))
        b.add(size*jaw, beard, .003*size)
    return q


def hand(b, at, way, flesh=FLESH, size=1., fingers=(0., 0., 1.)):
    at, way = np.asarray(at, float), unit(way)
    b.add(limb(b.p, at, at+way*.024*size, .0100*size, .0110*size), flesh, .006)
    across = unit(np.cross(way, np.asarray(fingers, float)))
    for k in range(4):
        a = at+way*.026*size+across*(k-1.5)*.0062*size
        b.add(limb(b.p, a, a+way*.030*size*(1.-.12*abs(k-1.2)), .0042*size, .0034*size), flesh, .003)


def sleeve(b, points, radii, rgb, seed):
    """An arm in cloth along some points, creased at the elbow."""
    p = np.asarray(points, float)
    for k in range(len(p)-1):
        s = (b.p-p[k])@unit(p[k+1]-p[k])
        crease = .0028*np.sin(s*210.+seed[0]+3.*np.sin(b.p[:, 0]*50.+seed[1]))
        b.add(limb(b.p, p[k], p[k+1], radii[k], radii[k+1])+crease, rgb, .010)


def finish(rng, cut, lo, hi, cell, high, worn=.40, gloss=.60):
    """Takes the figure from the block: cut gives distance and colour at some
    points. high is its height in metres."""
    from skimage.measure import marching_cubes
    cell = cell*coarse[0]
    n = np.ceil((np.subtract(hi, lo))/cell).astype(int)+1
    axes = [lo[k]+cell*np.arange(n[k]) for k in range(3)]
    p = np.stack(np.meshgrid(*axes, indexing='ij'), -1).reshape(-1, 3)
    d = cut(p).d.reshape(n)
    v, f, normal, _ = marching_cubes(d, 0., spacing=(cell,)*3)
    v = v+np.asarray(lo)
    b = cut(v)
    # how much of a hollow a point lies in: soot stays there, hands do not reach
    out = cut(v+unit(normal)*2.2*cell).d
    if np.median(out) < 0.:
        normal = -normal
        out = cut(v+unit(normal)*2.2*cell).d
    hollow = np.clip(1.-out/(2.2*cell), 0., 1.)
    q = v*high+rng.uniform(0., 50., 3)
    flake = noise(q, .035, 1)*.5+noise(q, .011, 2)*.5
    cloud = noise(q, .16, 3)
    bare = flake+.30*(cloud-.5)-.35*hollow
    rgb = b.rgb*(1.-.18*(noise(q, .05, 4)-.5))[:, None]
    rgb = rgb*(1.-.55*smooth(hollow*1.6))[:, None]
    ground = smooth((bare-(1.02-.55*worn))*14.)[:, None]
    wood = smooth((bare-(1.09-.55*worn))*14.)[:, None]
    rgb = rgb*(1.-ground)+GESSO*(.7+.4*cloud[:, None])*ground
    rgb = rgb*(1.-wood)+OAK*wood
    dust = np.clip(unit(normal)[:, 2]-.35, 0., 1.)[:, None]*.30
    rgb = rgb*(1.-dust)+np.array([.20, .175, .14])*dust
    mesh = Mesh()
    mesh.add(v*high, unit(normal), v[:, [0, 2]]*high, rgb, 'plain', f, gloss+.25*np.clip(ground+wood, 0., 1.)[:, 0])
    return mesh


def parts(rng, cut, split, wide, high, cell=.0115, fine=.0060, **how):
    """The body in coarse steps and the head, above split, in fine ones."""
    x, y = wide
    mesh = finish(rng, cut, (-x, -y, -.01), (x, y, split+2*cell), cell, high, **how)
    mesh.join(finish(rng, cut, (-x, -y, split), (x, y, 1.12), fine, high, **how))
    return mesh


def mary(rng, high=.80):
    """The mother of Jesus below the cross, her hands clasped, looking down."""
    s = rng.uniform(0., 6.28, 3)

    def cut(p):
        b = Block(p)
        d, turn = gown(p, s)
        b.add(d, RED)
        d, turn = gown(p, s[::-1], grow=1.13, top=.80, base=.10, deep=.12, many=7)
        # the mantle falls open below the arms and is drawn across the hips
        z = p[:, 2]
        away = np.abs(np.angle(np.exp(1j*(turn+.5*np.pi+.25))))
        gap = np.interp(z, [.10, .20, .33, .36, .56, .60, .74, .80], [.50, .42, .30, -.2, -.2, .22, .40, .55])
        vee = .0075*np.sin(95.*(z+.75*np.abs(p[:, 0]+.02)))*np.clip(1.-away/1.5, 0., 1.)*((z > .30) & (z < .62))
        d = np.maximum(d-vee, (gap-away)*.10)
        b.add(d, BLUE, .004)
        b.tint(GOLD, smooth((.012-abs((gap-away)*.10))*160.)*(d < .012)*(gap > 0.))
        for k in (-1., 1.):
            sleeve(b, [(k*.100, .0, .755), (k*.118, -.050, .625), (k*.018, -.112, .655)], (.036, .034, .022), BLUE, s)
        for k in (-1., 1.):
            hand(b, (k*.016, -.118, .655), (-k*.35, -.25, .9), fingers=(0., 1., 0.))
        c = np.array([-.012, -.018, .885])
        q = head(b, c, nod=(-.24, .24), hair=None)
        veil = egg(q, (0., .010, .004), (.0560, .0610, .0660))
        fall = limb(q, (0., .030, -.010), (0., .040, -.120), .050, .070)
        cloth = soft(veil, fall, .03)+.0026*np.sin(q[:, 0]*150.+q[:, 2]*40.)
        opening = egg(q, (0., -.060, -.008), (.0370, .0560, .0560))
        b.add(np.maximum(cloth, -opening), WHITE, .002)
        return b
    return parts(rng, cut, .80, (.25, .20), high)


def john(rng, high=.80):
    """The youngest disciple, his cheek in his hand and a book in the other."""
    s = rng.uniform(0., 6.28, 3)

    def cut(p):
        b = Block(p)
        z = p[:, 2]
        d, turn = gown(p, s, sway=-.022)
        b.add(d, GREEN)
        d, turn = gown(p, s[::-1], sway=-.022, grow=1.13, top=.80, base=.12, deep=.12, many=8)
        away = np.abs(np.angle(np.exp(1j*(turn+.5*np.pi-.35))))
        gap = np.interp(z, [.12, .30, .34, .52, .60, .80], [.55, .35, -.1, -.1, .45, .65])
        vee = .0075*np.sin(90.*(z-.8*p[:, 0]))*np.clip(1.-away/1.5, 0., 1.)*((z > .28) & (z < .58))
        b.add(np.maximum(d-vee, (gap-away)*.10), ROSE, .004)
        sleeve(b, [(.100, .0, .755), (.125, -.062, .640), (.056, -.092, .800)], (.036, .032, .018), GREEN, s)
        hand(b, (.052, -.088, .812), (-.25, .1, .9), fingers=(0., 1., 0.))
        sleeve(b, [(-.100, .0, .755), (-.122, -.040, .610), (-.030, -.112, .585)], (.036, .034, .020), GREEN, s)
        hand(b, (-.026, -.116, .585), (.9, -.2, .1))
        box = np.abs((p-[.012, -.124, .610])@np.array([[.97, 0., .24], [0., 1., 0.], [-.24, 0., .97]]))-[.030, .011, .040]
        b.add(np.linalg.norm(np.maximum(box, 0.), axis=1)+np.minimum(box.max(1), 0.)-.002, BROWN*1.3, .002)
        head(b, (.016, -.020, .890), nod=(.26, .18), hair=np.array([.23, .125, .045]))
        return b
    return parts(rng, cut, .82, (.25, .20), high)


def christ(rng, span=.94):
    """Jesus dead on the cross as they carved him then: three nails, bent
    knees, the head sunk to his right. span is from nail to nail, in metres,
    and the origin lies on the wood between the nails."""
    palm = .455                  # of the height from the middle to a nail

    def cut(p):
        b = Block(p)
        x, y, z = p.T
        skin = FLESH*[1.0, 1.02, .98]
        for k in (-1., 1.):
            b.add(limb(p, (k*.092, -.050, -.100), (k*.262, -.040, -.058), .0250, .0190), skin, .020)
            b.add(limb(p, (k*.262, -.040, -.058), (k*.425, -.026, -.004), .0190, .0115), skin, .012)
            hand(b, (k*.425, -.022, -.004), (k*1., 0., .16), skin, 1.05, (0., 0., 1.))
            b.add(egg(p, (k*palm, -.034, .003), (.0060, .0070, .0060)), np.array([.07, .065, .06]), .001)
        # chest, waist and hips along a bent line
        b.add(egg(p, (0., -.052, -.165), (.0900, .0560, .0900)), skin, .030)
        b.add(egg(p, (.010, -.050, -.265), (.0620, .0420, .0800)), skin, .035)
        b.add(egg(p, (.022, -.050, -.360), (.0760, .0530, .0560)), skin, .030)
        rib = np.sin((z+.55*abs(x)**1.2)*235.)*.0024*np.clip(1.-abs(z+.200)/.075, 0., 1.)*(y < -.03)
        b.d -= rib
        arch = egg(p, (.004, -.112, -.262), (.0360, .0300, .0420))
        b.d = np.maximum(b.d, -(arch+.004)*1.)
        for k, knee, foot in ((-1., (-.016, -.128, -.545), (.012, -.050, -.745)), (1., (.054, -.118, -.535), (.020, -.046, -.750))):
            b.add(limb(p, (.022+k*.036, -.050, -.385), knee, .0400, .0270), skin, .014)
            b.add(limb(p, knee, foot, .0270, .0150), skin, .010)
            b.add(limb(p, foot, (.014, -.060-.010*k, -.812), .0155, .0110), skin, .008)
        b.add(egg(p, (.016, -.074, -.775), (.0060, .0070, .0060)), np.array([.07, .065, .06]), .001)
        # the cloth is knotted on his left hip and falls to the knees
        turn = np.arctan2(y+.055, x-.022)
        low = -.520+.050*np.sin(turn*1.+.6)
        t = np.clip((-.330-z)/.19, 0., 1.)
        pleat = .0085*(.4+t)*np.sin(turn*8.+z*24.+2.*np.sin(turn*2.))+.0045*np.sin(110.*(z+.7*x))
        a, c = .086+.020*t, .062+.036*t
        cloth = (np.hypot((x-.022)/a, (y+.055+.030*t)/c)-1.)*.062-pleat
        cloth = np.maximum(np.maximum(cloth, z+.332+.012*np.sin(turn*3.)), low-z)
        b.add(cloth, WHITE*[1., .97, .90], .003)
        b.add(egg(p, (.108, -.072, -.352), (.024, .022, .024))+.003*np.sin(x*300.), WHITE, .006)
        b.add(limb(p, (.112, -.074, -.360), (.128, -.066, -.500), .012, .024)+.0035*np.sin(x*260.+z*40.), WHITE*.97, .006)
        b.tint(GOLD, .8*(cloth < .01)*smooth((.010-abs(z-low-.006))*300.))
        q = head(b, (-.030, -.086, -.020), nod=(-.42, .50), hair=BROWN, beard=BROWN*1.05, flesh=skin, eyes='shut')
        ring = np.hypot(np.hypot(q[:, 0]/1., (q[:, 1]-.006)/1.10)-.0480, q[:, 2]-.0300)
        way = np.arctan2(q[:, 1], q[:, 0])
        b.add(ring-.0075-.0032*np.sin(way*14.+q[:, 2]*260.), np.array([.085, .080, .035]), .001)
        # blood from the side, the hands, the feet and the thorns
        run = lambda x0, z0, z1, w, lean=0.: smooth((w-abs(x-x0-lean*(z-z0)-.002*np.sin(z*120.)))*500.)*(z < z0)*(z > z1)*(y < -.03)
        b.tint(BLOOD, run(-.048, -.185, -.325, .0046, -.10)+run(-.056, -.187, -.270, .0030, -.05)+run(-.050, -.176, -.195, .0085))
        for k in (-1., 1.):
            along = smooth((.0034-abs(z-(-.012-.12*(palm-k*x))))*600.)*(k*x > .24)*(k*x < palm)*(y < -.018)
            b.tint(BLOOD, .9*along)
        b.tint(BLOOD, run(.016, -.775, -.850, .0040)+run(.024, -.780, -.830, .0026))
        return b
    high = span/(2.*palm)
    mesh = finish(rng, cut, (-.535, -.19, -.86), (.535, .012, .022), .0105, high, worn=.55)
    fine = finish(rng, cut, (-.115, -.21, -.100), (.055, .0, .062), .0060, high, worn=.55)
    mesh.join(fine)
    return mesh


CHASUBLE = dict(z=[0., .06, .22, .40, .50, .62, .72, .785, .82], wide=[.150, .142, .122, .112, .100, .104, .114, .096, .040],
                deep=[.110, .104, .090, .084, .078, .078, .074, .060, .040])


def bishop(rng, high=.95):
    """Saint Martin of Tours, to whom the church belongs, as a bishop with
    his staff, blessing who comes to the altar."""
    s = rng.uniform(0., 6.28, 3)

    def cut(p):
        b = Block(p)
        x, y, z = p.T
        d, _ = gown(p, s, sway=.012, shape=CHASUBLE, deep=.10, many=12)
        b.add(d, WHITE)
        d, _ = gown(p, s[::-1], sway=.012, grow=1.10, base=.085, deep=.07, many=8, shape=CHASUBLE)
        b.add(d, BLUE*[1.2, 1.1, .9], .003)
        b.tint(GOLD, (d < .008)*smooth((.012-abs(z-.105))*200.))
        # the chasuble hangs to a point in front and lies over the arms
        lift = .255+.95*np.abs(x-.012)**1.25+.06*(y > 0.)
        d, turn = gown(p, s, sway=.012, grow=1.24, deep=.03, many=6, shape=CHASUBLE)
        front = np.clip(-y/.06, 0., 1.)
        yfold = .0085*np.sin(88.*(z+.95*abs(x-.012)))*front*np.clip((.66-z)*6., 0., 1.)
        d = np.maximum(d-yfold, lift-z)
        b.add(d, RED, .004)
        shown = d < .010
        b.tint(GOLD, shown*(front > 0.)*smooth((.0125-abs(x-.012))*260.))
        b.tint(GOLD, shown*smooth((.0085-abs(z-lift-.012))*260.))
        b.tint(GOLD, .85*shown*(np.sin(x*105.+1.5)*np.sin(z*105.) > .86))
        # his right hand blesses, the left holds the staff
        sleeve(b, [(-.105, .0, .745), (-.140, -.055, .640), (-.110, -.120, .735)], (.040, .038, .022), RED, s)
        hand(b, (-.109, -.124, .745), (.08, -.1, 1.), fingers=(1., 0., 0.))
        sleeve(b, [(.105, .0, .745), (.142, -.050, .620), (.150, -.115, .600)], (.040, .038, .024), RED, s)
        hand(b, (.146, -.118, .600), (.35, -.5, .1))
        b.add(limb(p, (.166, -.130, .0), (.166, -.130, .900), .0068, .0068), GOLD, .001)
        way = np.arctan2(z-.955, x-.166)
        curl = np.hypot(np.hypot(x-.166+.0, z-.950)-(.040+.004*np.sin(way)), y+.130)-.0070
        curl = np.where((way < -1.2) & (way > -2.2) & (x < .166), .02, curl)
        b.add(curl, GOLD, .003)
        q = head(b, (.006, -.016, .892), hair=np.array([.27, .24, .19]), beard=np.array([.30, .27, .215]), long=False)
        # a low mitre, split from side to side, with its two bands behind
        t = np.clip((q[:, 2]-.026)/.075, 0., 1.)
        peak = .046*(1.-t)+.004
        mitre = np.maximum(np.maximum(np.hypot(q[:, 0], 0.)-peak-.004, np.abs(np.abs(q[:, 1]-.004)-.030*(1.-.35*t))-.0085-.018*(1.-t)*(t < .25)), np.maximum(.024-q[:, 2], q[:, 2]-.108))
        b.add(mitre, WHITE, .002)
        b.tint(GOLD, (mitre < .008)*np.maximum(smooth((.0075-abs(q[:, 2]-.032))*300.), smooth((.0050-abs(q[:, 0]))*400.)))
        return b
    return parts(rng, cut, .80, (.26, .20), high)


def virgin(rng, high=.72):
    """The Virgin crowned, with her son on her arm."""
    s = rng.uniform(0., 6.28, 3)

    def cut(p):
        b = Block(p)
        z = p[:, 2]
        d, _ = gown(p, s, sway=.035)
        b.add(d, ROSE)
        d, turn = gown(p, s[::-1], sway=.035, grow=1.13, top=.80, base=.08, deep=.12, many=8)
        away = np.abs(np.angle(np.exp(1j*(turn+.5*np.pi+.30))))
        gap = np.interp(z, [.08, .24, .30, .52, .60, .80], [.60, .35, -.1, -.1, .40, .62])
        vee = .0080*np.sin(90.*(z+.8*p[:, 0]))*np.clip(1.-away/1.5, 0., 1.)*((z > .24) & (z < .58))
        edge = (gap-away)*.10
        d = np.maximum(d-vee, edge)
        b.add(d, BLUE, .004)
        b.tint(GOLD, smooth((.010-abs(edge))*180.)*(d < .012)*(gap > 0.))
        sleeve(b, [(.100, .0, .755), (.135, -.040, .620), (.090, -.115, .610)], (.036, .034, .022), BLUE, s)
        hand(b, (.086, -.120, .612), (-.9, -.1, .1))
        sleeve(b, [(-.100, .0, .755), (-.128, -.045, .620), (-.050, -.110, .640)], (.036, .034, .020), BLUE, s)
        hand(b, (-.046, -.114, .642), (.6, -.3, .5))
        # the child sits on her left arm in a long shirt and holds an apple
        b.add(limb(p, (.100, -.095, .650), (.098, -.082, .735), .034, .026)+.003*np.sin(p[:, 0]*160.+z*30.), GOLD*[.9, .8, .7], .004)
        b.add(limb(p, (.098, -.110, .652), (.060, -.150, .615), .026, .018)+.003*np.sin(p[:, 0]*160.), GOLD*[.9, .8, .7], .008)
        b.add(limb(p, (.060, -.150, .612), (.056, -.150, .580), .009, .008), FLESH, .004)
        b.add(limb(p, (.080, -.095, .725), (.040, -.135, .705), .011, .008), FLESH, .004)
        b.add(egg(p, (.034, -.142, .708), (.012,)*3), RED, .002)
        head(b, (.098, -.088, .795), .62, nod=(-.25, .1), hair=np.array([.28, .16, .06]), long=False)
        q = head(b, (.004, -.014, .888), nod=(.16, .14), hair=np.array([.28, .16, .06]))
        veil = np.maximum(egg(q, (0., .014, .006), (.0560, .0600, .0640)), -.6*(q[:, 1]+.012))
        b.add(veil+.002*np.sin(q[:, 0]*140.), WHITE, .002)
        way = np.arctan2(q[:, 1]-.006, q[:, 0])
        lilies = .064+.018*np.abs(np.cos(way*3.))
        crown = np.maximum(np.abs(np.hypot(q[:, 0], q[:, 1]-.006)-.050-.10*np.clip(q[:, 2]-.040, 0., .1))-.0034, np.maximum(.038-q[:, 2], q[:, 2]-lilies))
        b.add(crown, GOLD, .001)
        return b
    return parts(rng, cut, .80, (.26, .20), high)
