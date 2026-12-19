"""Pegged floor, replaceable side rails, two shafts, parking prop and chocks."""
import numpy as np

from aperture_craft import colour, cos, section, sin, timber
from holding_yard_forms import IRON, OAK, PALE, RIND, RUST, X, Y, UP, rod, stem, wrap
import holding_yard_surface as surface
from holding_cart_frame import CartGroup, SHAFT_END, TRACK


def stock(g, a, b, w, h, key, tint=OAK, axis=UP, cuts=11, wear=.40):
    timber(g, a, b, w, h, key, udir=axis, cuts=(cuts, 3, 2),
           bevel=min(.006, .14*min(w, h)), tint=tint, weather=wear,
           outside=min(w, h) > .047, wander=.0011, knot=np.linalg.norm(np.asarray(b)-a) > .93)


def deck(site):
    g = CartGroup(site, "runners and pegged bed")
    for sign in (-1, 1):
        stock(g, [-1.24, .377*sign, .125], [1.182, .377*sign, .125],
              .114, .092, 629+sign, OAK*.696, cuts=24)
    for j, u in enumerate((-1.125, -.368, .367, 1.068)):
        stock(g, [u, -.645, .209], [u, .645, .209], .082, .087,
              642+j, OAK*.83, cuts=16)
    for j in range(6):
        y = .178*(j-2.5)
        stock(g, [-1.199, y, .261], [1.124, y, .261], .176, .037, 503+j,
              OAK*(.825+.131*sin(4.*j)), axis=Y, cuts=21, wear=.48)
        for u in (-1.122, 1.069):
            rod(g, [u, y, .218], [u, y, .281], .0076, PALE*.53, sides=12,
                key=383+7*j, steps=3)
    # The axle is tied to the runners at both crossings, away from the nave.
    for sign in (-1, 1):
        for k in (-1, 1):
            c = sign*.376*Y
            path = np.array([[.071, .056*k, .136], [.081, .026*k, .091],
                             [.074, .0, -.065], [.051, .0, -.076],
                             [-.051, .0, -.076], [-.074, .0, -.065],
                             [-.081, .026*k, .091], [-.071, .056*k, .136]])
            path[2:6, 1] = -.061*k
            stem(g, c+path, .0106, RUST, sides=11, hint=Y, rough=.637,
                 gloss=.083, key=995, material=surface.METAL)
        for dx in (-.071, .071):
            rod(g, [dx, sign*.312, .136], [dx, sign*.442, .136],
                .0084, IRON, end=.0089, sides=11, steps=3, key=34,
                material=surface.METAL, rough=.647, gloss=.093)
    return g.object()


def rails(site):
    g = CartGroup(site, "staked sides and replaced lower rail")
    tail = CartGroup(site, "rear ladder with pivot pins")
    for sign in (-1, 1):
        y = sign*.565
        for k, u in enumerate((-1.125, -.368, .367, 1.068)):
            stock(g, [u, y, .201], [u-.026, y+sign*.034, .825+.018*sin(k)],
                  .063, .07, 482+sign*7+k, OAK*.789, axis=X, cuts=11)
            rod(g, [u, y-.065, .224], [u, y+.064, .224],
                .011, PALE*.53, end=.0093, key=614+k, sides=12)
        for j, z in enumerate((.364, .566, .751)):
            repaired = sign == 1 and j == 0
            ya = sign*(.610+.049*(z-.201))
            u = -.353 if repaired else -1.207
            stock(g, [u, ya, z], [1.118, ya, z-.009],
                  .058 if j == 1 else .081, .039, 551+17*sign+j,
                  OAK*(.769+.096*cos(j)), cuts=22)
            if repaired:
                stock(g, [-1.218, ya, z+.004], [-.356, ya, z],
                      .078, .039, 755, PALE*.707, cuts=12, wear=.126)
                # A cleat behind the replacement laps the joint on both sides.
                stock(g, [-.565, ya-.031, z+.008], [-.196, ya-.031, z],
                      .061, .032, 727, OAK*.741, cuts=9)
                for dx in (-.513, -.256):
                    wrap(g, np.array([dx, ya-.013, z]), X, .051, .052, 3.,
                         .0048, .031, PALE*.535, int(-1000*dx), True)
            for k, at in enumerate((-1.125, -.368, .367, 1.068)):
                p = np.array([at-.026*(z-.2)/.625, ya, z-.005])
                rod(g, p-sign*.097*Y, p+sign*.026*Y, .009,
                    PALE*.548, end=.0081, key=269+k*4+j, sides=12)
        p, q = np.array([-1.136, .488*sign, .204]), np.array([-1.435, .514*sign, .977])
        stock(tail, p, q, .069, .062, 880+sign, OAK*.75, axis=Y, cuts=13)
        rod(tail, p-.072*Y, p+.079*Y, .0138, RUST, key=591+sign, sides=14,
            rough=.651, gloss=.096, material=surface.METAL)
        # A retaining tie reaches the projecting top of the rear stake.
        anchor = np.array([-1.16, .599*sign, .788])
        stem(tail, [anchor, anchor+.01*UP, q-.028*UP, q-.045*UP-.024*X,
                    q-.058*UP+.036*Y*sign, anchor-.046*UP],
             .007, PALE*.529, key=758, sides=9, material=surface.CORD)
    for j, t in enumerate((.18, .405, .632, .871)):
        x, y, z = -1.136-.299*t, .488+.026*t, .204+.773*t
        stock(tail, [x, -y, z], [x, y, z], .06, .043,
              271+j, OAK*(.829+.13*sin(j)), cuts=12)
    return [g.object(), tail.object()]


def draft(site):
    g = CartGroup(site, "paired shafts, worn tips and hitch points")
    park = CartGroup(site, "removable shaft rest and wheel chocks", surface.BARK)
    for sign in (-1, 1):
        # The outer draw timbers share the two forward bolsters. The open
        # space between them is for a shaft horse, with traces removed.
        run = np.array([.398, .449, .585, .837, 1.137, 1.313, 1.576, 1.804,
                        2.033, 2.341, 2.552, 2.851, 3.057, 3.191, 3.255, SHAFT_END])
        t = (run-run[0])/(run[-1]-run[0])
        y = sign*(.462+.047*sin(t*np.pi)-.026*t)
        z = .134-.119*t+.021*sin(2*np.pi*t)
        beam = np.stack((run, y, z), axis=-1)
        stem(g, beam, (.053-.025*t)*(1.-.141*(2*t-1.)**16), OAK*.888,
             key=741+sign, hint=UP, sides=20, oval=.875)
        for u in (.509, 1.051):
            a = np.array([u, sign*.468, .123])
            rod(g, a-sign*.1*Y, a+sign*.048*Y, .012,
                PALE*.597, sides=13, steps=4, end=.0105, key=838+sign)
            wrap(g, a-sign*.043*Y, X, .101, .067, 3., .0064,
                 .045, RIND, 623+sign)
        end = beam[-4]
        wrap(g, end, X, .032, .034, 4., .0042, .042, PALE*.438, 832+sign, True)
        rod(g, end-sign*.04*Y, end+sign*.101*Y, .013, PALE*.481, end=.0091,
            key=691+sign, sides=14, steps=5)
        p = site.foot(2.404, .554*sign)
        q = [2.404, sign*.54, .094]
        rod(park, p, q, .034, RIND, end=.027, key=489+sign, sides=14, steps=7,
            bow=.012*X)
        wrap(park, np.array([2.404, sign*.54, -.042]), UP,
             .041, .047, 3., .0057, .037, PALE*.509, 292+sign)
        # Broad bearings at the foot. Remove the brace before moving.
        p = site.foot(2.112, sign*.572, .027)
        rod(park, p, [2.404, sign*.54, -.127], .026, RIND*.85, end=.019,
            key=921+sign, sides=13, steps=6)
        for j in (-1, 1):
            # Taper the toe into the gap between ground and running surface.
            coords = []
            for dx, h in ((.144, .012), (.21, .028), (.316, .084), (.401, .127)):
                base = site.foot(dx*j, .75*sign, .018)
                across = Y*j
                pts = ([-.067, .0], [.067, .0], [.067, .72], [.049, 1.],
                       [-.051, 1.], [-.067, .78])
                coords.append([base+across*w+r*h*UP for w, r in pts])
            park.grid(np.array(coords), OAK*.676, .018, .822, around=True,
                      caps=True, material=surface.TIMBER)
    rod(park, [2.404, -.641, -.038], [2.404, .641, -.038], .04, RIND,
        key=399, steps=8, sides=18)
    return [g.object(), park.object()]
