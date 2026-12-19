"""H01. Two open leaves, the lane return and woven garden stock barriers."""
import numpy as np

import holding_yard_surface as surface
from holding_yard_surface import YardGroup as Group
from aperture_craft import basis, colour, noise, ramp, ring, section, timber, tube, sin, cos
from holding_yard_forms import (UP, X, Y, IRON, RUST, OAK, PALE, RIND,
                                foot, lump, rectangle, rod, stem, wrap)


def gatepost(g, base, tip, key):
    """A tapered butt, chipped arrises, patches of rind, sloping head and end shakes."""
    outline = section(.224, .238, .017, 26, 24)
    rings = 17
    t = np.r_[np.linspace(0., .988, 85), .998, np.ones(rings+1)][:, None]
    scale = np.r_[np.ones(87), np.linspace(.974, .057, rings)][:, None]
    u, v = outline[:, 0], outline[:, 1]
    angle = np.arctan2(v, u)
    length = tip[2]-base[2]
    z = t*length
    # Work along the fibre. A weathered corner keeps a strip of outer bark.
    vertical = noise(91*u+17*v+.21*sin(z*12.), 2.8*z+63*v, key)
    broad = noise(u*18+v*21+sin(z*3.)*.16, z*2., key+4)
    cut = noise(31*u+14*v, 17*z+7*u-13*v, key+67)
    bark = ramp(abs(v+.086*sin(key)-.014*broad), .048, .009)*ramp(u, .065, .105)
    bark += .76*ramp(u-.009*vertical, -.037, -.123)*ramp(abs(v), .071, .115)
    # Short scallops run across the intervening adzed faces.
    bevel = np.maximum(0., cos(z*38.+u*18.-v*13.+.7*broad+key))
    adze = bevel**5*ramp(cut+.53*broad, -.7, .2)
    head = ramp(t, .79, 1.)
    heel = ramp(t, .32, .035)
    split = 0.
    for j, a in enumerate((-.54, .165, .606, 1.72, 2.86, -1.96)):
        angle0 = a+.34*sin(key*1.1+j*3.)+.021*broad+.018*vertical
        dist = np.abs(sin((angle-angle0)*.5))
        long = ramp(t, .615+.28*cos(7*j+key), 1.) if j != 2 else ramp(t, .12, .41)
        length_cut = ramp(scale, .173+.096*sin(j+key), .61+.131*cos(j*3.+key))
        split += np.exp(-np.square(dist/.022))*long*length_cut
    # A dull cart rub at the narrow return and a knock on one arris.
    bruise = ramp(abs(v), .083, .111)*ramp(abs(z-.635-.041*broad), .137, .026)
    chip = ramp(abs(v-.081), .051, .016)*ramp(u, .065, .109)*head
    radius = (1.076-.115*t+.017*broad+.017*vertical+.021*cut-.024*adze-
              .072*split+.035*bark-.063*bruise-.053*chip)
    x = u*radius*scale+.0057*sin(5.*t+key)+.009*t*sin(key)
    y = v*radius*scale+.0042*sin(7.*t+key)
    peak = (.118+x)*(.28+.136*cos(key))
    height = z-head*(peak+scale*(.0031*cut+.004*split+.012*chip))
    xyz = base+np.stack((x, y, height), axis=-1)
    pigment = .80+.195*broad+.183*vertical+.13*cut-.142*adze
    pigment *= (1.-.738*split)*(1.-.44*bark)*(1.-.55*heel)
    wood = colour([.158, .103, .057], pigment)
    # Expose eccentric annual rings, with dark open checks across the end.
    a = np.hypot(x-.017, y+.028)+.0015*vertical
    early = (.5+.5*sin(a*338.+.42*cut))**3
    end = colour([.214, .148, .083], (1.-.31*early-.072*vertical)*(1.-.86*split))
    rgb = np.where((scale < 1.)[:, :, None], end, wood)
    g.grid(xyz, rgb, .018+.009*bruise, .769+.062*vertical-.173*bruise,
           around=True, caps=True, end_rows=(0, rings))


def strap(g, axis, along, face, key):
    """A slightly flared forged strap with an open eye and four clenched nails."""
    ring(g, axis, UP, .024, .047, .0136, RUST, sides=20)
    profile = section(.008, .047, .0017, 1, 3)
    t = np.array([-.005, .013, .048, .071, .118, .203, .282, .331, .387, .413, .431, .444])
    h = np.array([.89, .98, 1., .98, .93, .89, .75, .68, .71, .84, .61, .28])
    w, z = profile.T
    side = face*np.sign(np.dot(np.cross(face, UP), along))
    xyz = (axis+along*t[:, None, None]-.012*face+
           side*w[None, :, None]+UP*(z*h[:, None])[:, :, None])
    oxide = sin(180*t[:, None]+8*key+z*71.)*cos(w*210.+key)
    g.grid(xyz, colour(RUST, .93+.27*oxide), .19+.07*oxide, .48+.08*oxide,
           around=True, caps=True)
    for j, at in enumerate((.068, .147, .261, .407)):
        pin = axis+at*along-.008*face
        tube(g, pin-.021*face, pin+.002*face, .004, IRON, sides=7, forged=True)
        lump(g, pin+.001*face, .008, .007, .0044, IRON*1.27,
             key+5*j, sides=7, axis=face, gloss=.27, rough=.39)


def gate(ground, boxes):
    """The leaves are parked uphill. Measure the swept terrain before hanging them."""
    g = Group("Yard gate | rubbed stiles, weathered rails and treenails")
    iron = Group("Gate eyes | bent pintles, taper straps and nail heads", surface.METAL)
    bind = Group("Gate feet | keepers, hand tie and chalk packing", surface.CORD)
    rng = np.random.default_rng(136801)
    # Pin centres 3.50 m apart. The leaf frame stands outward of each pin.
    gate_y = 9.7
    ground_max = ground.gate_z
    for sign in (-1, 1):
        theta = np.linspace(-.105, np.pi/2, 23)
        r = np.linspace(0., 1.74, 19)[:, None]
        q = ground.height(-.161-r*cos(theta), gate_y+sign*(1.75-r*sin(theta)))
        ground_max = max(ground_max, float(np.max(q)))
    sill = ground_max+.089
    for sign in (-1, 1):
        key = 450+sign*32
        y = gate_y+sign*1.864
        base = foot(ground, 0., y, .166)
        tip = np.array([.009*sign, y+.007, sill+1.22+.043*sign])
        gatepost(g, base, tip, key)
        boxes.append(rectangle([base, tip], .126))
        # An exposed tie to the adjacent terminal stake. The short peg
        # keeps it from slipping down the tapered face of the post.
        peg = foot(ground, .117, y+.061*sign, -.633)
        rod(g, peg-.071*X-.028*UP, peg+.068*X+.027*UP, .018,
            PALE*.47, sides=14, key=key+1, end=.015)
        wrap(bind, peg-.119*X+.041*sign*Y+.052*UP, UP,
             .149, .189, 2.82, .0073, .039, PALE*.49, key, True)
        for k in range(16):
            a = rng.random()*np.pi*2.
            r0 = .161+.072*rng.random()
            p = foot(ground, r0*cos(a), y+r0*sin(a), .006)
            r = rng.uniform(.026, .088)
            lump(bind, p, r, r*.74, r*.72, [.31, .262, .197], key+k, material=surface.STONE)
        a = .069 if sign == 1 else .046
        along = -cos(a)*X+sign*sin(a)*Y
        out = sin(a)*X+sign*cos(a)*Y
        face = -out
        pivot = np.array([-.161, gate_y+sign*1.75, sill])
        origin = pivot+out*.061

        def p(x, z, side=0.):
            return origin+along*x+UP*(z-.017*x)+out*side

        for j, distance in enumerate((.099, 1.693)):
            timber(g, p(distance, -.016), p(distance, 1.034+.021*j),
                   .112 if not j else .095, .091, key+j+2, udir=along,
                   bevel=.007, tint=OAK*.676, cuts=(29, 8, 8), knot=True, weather=.44,
                   outside=True, wander=.0018)
        for j, level in enumerate((.121, .397, .643, .919)):
            thickness = .085 if j in (0, 3) else .056
            # The slimmer rails enter the stiles. Face the heavy rails
            # to the straps and leave the diagonal clear behind them.
            timber(g, p(.137, level, -.003), p(1.661, level, -.003),
                   .106 if j in (0, 3) else .077, thickness, key+j+7,
                   cuts=(48, 9, 7), udir=UP, bevel=.006, tint=OAK*(.678+.059*j),
                   wander=.0024, knot=True, weather=.33, outside=True)
            for end in (.099, 1.693):
                tube(g, p(end, level, -.054), p(end, level, .054),
                     .011, PALE*.57, key=key+j, sides=16, rough=.66)
        timber(g, p(.077, .085, .069), p(1.703, .953, .069), .085, .053,
               key+13, udir=UP, cuts=(41, 7, 6), tint=OAK*.683, weather=.41,
               outside=True, knot=True, wander=.0019)
        for end, level in ((.107, .103), (1.682, .94)):
            tube(g, p(end, level, .03), p(end, level, .103), .0127,
                 PALE*.66, sides=16, rough=.7, key=key)
        for j, level in enumerate((.121, .919)):
            eye = pivot+UP*level
            hook = eye-.035*UP
            tube(iron, hook+.13*X+sign*.034*Y, hook-.008*X, .0135, RUST,
                 end=.0125, sides=12, key=key+j, forged=True)
            tube(iron, hook-.006*UP, eye+.049*UP, .0117, IRON*1.26,
                 sides=14, forged=True, key=key+j+5)
            ring(iron, eye-.026*UP, UP, .018, .006, .012, IRON, sides=14)
            strap(iron, eye, along, face, key+22*j)
        # The latch end has a projecting wooden horn to take a flexible tie.
        horn = p(1.69, .813)
        tube(g, horn-.114*out, horn+.056*out, .017, PALE*.67, end=.014,
             key=key+21, sides=16)
        if sign == -1:
            wrap(bind, horn-.074*out, out, .021, .019, 3., .0043, .024,
                 [.237, .145, .06], key+14)
            # Free rope bight hung over the horn, slightly twisted as it falls.
            t = np.linspace(0., 2*np.pi, 33)
            points = (horn-.075*out+.041*sin(t)[:, None]*along+
                      (.202*cos(t)-.181)[:, None]*UP+.018*sin(2*t)[:, None]*out)
            stem(bind, points, .0051, [.21, .132, .058], 7, key=key, hint=out)
        boxes.append(rectangle([p(.047, 0.), p(1.738, 0.)], .099))
    return [g.object(), iron.object(), bind.object()]


def hurdle(g, ground, start, end, height, rng, key, near):
    """Continuous, alternating weavers pass the actual position of every upright."""
    length, axis, _, side = basis(end-start, UP)
    count = max(3, round(length/(.372 if near else .443)))
    repaired = near and 3.1 < start[1] < 4.65
    s = np.linspace(0., 1., count+1)
    s[1:-1] += rng.uniform(-.076, .076, count-1)/count
    offsets = rng.uniform(-.022, .022, count+1)
    lean = rng.uniform(-.036, .036, count+1)
    radius = rng.uniform(.029, .041, count+1)
    radius[[0, -1]] = .044
    # Each panel owns its end staves, set in from the binding seam.
    s = .026+.948*s
    post = start+(end-start)*s[:, None]+offsets[:, None]*side
    post[:, 2] = ground.height(post[:, 0], post[:, 1])-.064
    for j, base in enumerate(post):
        head = height+rng.uniform(.035, .157)
        tip = base+UP*(head+.064)+lean[j]*side
        if near:
            tip += .035*sin(j+key)*axis+.036*cos(j*2.+key)*UP
        rod(g, base, tip, radius[j], RIND*rng.uniform(.84, 1.34),
            sides=8 if near else 6, end=radius[j]*.78, key=key+j, steps=5)
        g.colours[-1][:, :3] = PALE*.61
        g.colours[-3][-len(g.points[-3])//5:, :3] *= 1.28
        if near and (j+key)%3 == 1:
            spur = .93*tip+.07*base
            rod(g, spur, spur+.043*side+.064*UP, .015, RIND,
                sides=6, end=.0081, key=key+j)
            g.colours[-1][:, :3] = PALE*.71
        if near and (j+key)%4 == 1:
            for k in range(5):
                a0 = 2.14*k+key
                off = .109+.043*cos(key+j)
                pebble = base+off*(X*cos(a0)+Y*sin(a0))
                pebble = foot(ground, *pebble[:2], .009)
                r0 = .041+.021*sin(j+2*k)
                lump(g, pebble, r0, r0*.86, r0*.648, [.277, .218, .145], key+7*k, material=surface.STONE)
    subdivisions = 7 if near else 5
    v = np.arange(count*subdivisions+1)/subdivisions
    v = np.r_[-.22, v, count+.21]
    a = np.arange(count+1)
    along = np.interp(v, a, s)
    along[0], along[-1] = -.013, 1.017
    root = start+along[:, None]*(end-start)
    root[:, 2] = ground.height(root[:, 0], root[:, 1])
    n = round(height/(.046 if near else .063))
    for k in range(n):
        w = (k+.79)/n
        r = rng.uniform(.014, .021) if near else rng.uniform(.017, .024)
        twist = .033*sin(w*3.+key)
        rise = height*w+.011*sin(v*1.3+key)+.006*cos(v*.85+k)+twist*(along-.5)
        if k == n-1:
            rise[[0, -1]] += rng.uniform(.019, .068, 2)
        bulge = np.interp(v, a, radius*(1.-.19*w))+r-.003
        bend = (.017*sin(w*3.+key)+.024*cos(w*4.+key))*sin(v*np.pi)**2
        lateral = np.interp(v, a, offsets+w*lean)+bulge*cos(v*np.pi)*(-1)**k+bend
        path = root+lateral[:, None]*side+rise[:, None]*UP
        taper = np.linspace(.88, 1.09, len(v))[::(-1)**k]
        tint = (OAK*.67 if k%5 else RIND*1.11)*rng.uniform(.76, 1.30)
        if near:
            # Keep a few unsnipped tips beyond the meeting of the two panels.
            end_id = 0 if k%3 == 0 else -1
            if (k+key)%4 == 1:
                path[end_id] += ((-.087 if end_id == 0 else .105)*axis+
                                 .046*sin(k*3.2+key)*side+.036*cos(k+key)*UP)
            path += (.011*sin(1.83*v+key+.4*k))[:, None]*UP
        if repaired and 4 <= k <= 7:
            tint = PALE*(.67+.088*sin(k))
        stem(g, path, r*taper, tint, sides=6 if near else 5, key=k+key, oval=.94, hint=UP)
        if near and k%3 == 1:
            g.colours[-1][:, :3] = PALE*.58
    if repaired:
        # A short fresh sister stake supports the replacement weavers.
        base = post[2]+.054*axis-.025*side
        top = base+(.927*height+.065)*UP+.024*side
        rod(g, base, top, .029, PALE*.61, 8, end=.022, key=753, steps=5)
        for h in (.163, .442):
            wrap(g, post[2]+.027*axis+h*UP, UP, .081, .079, 3.,
                 .005, .032, PALE*.41, 31, True)
    if near:
        for j in (0, count):
            knot = post[j]+lean[j]*side*.85+UP*(height*.85+.064)
            wrap(g, knot, UP, .061, .06, 2., .0047, .029, PALE*.56, key+j, True)


def fence(ground, boxes):
    rng = np.random.default_rng(7290)
    g = Group("Lane hurdles | alternately laid, tied at repaired joints", surface.WICKER)
    garden = Group("Garth hurdles | a gap for the gardener", surface.WICKER)
    bounds = Group("Toft returns | sparse weathered rails and forked stakes", surface.BARK)

    def run(start, end, count, height, near):
        start, end = np.r_[start, 0.], np.r_[end, 0.]
        _, _, _, side = basis(end-start, UP)
        line = np.linspace(start, end, count+1)
        line[1:-1] += side*rng.uniform(-.094, .094, (count-1, 1))
        for j, (p, q) in enumerate(zip(line, line[1:])):
            hurdle(g if near else garden, ground, p, q, height*rng.uniform(.91, 1.09),
                   rng, int(rng.integers(100, 999)), near)
            boxes.append(rectangle([p, q], .091))

    run((-.16, .24), (0., 7.769), 4, .84, True)
    run((0., 11.63), (-.07, 19.7), 4, .864, True)
    run((-23.13, 3.17), (-23.13, 8.97), 3, .708, False)
    run((-23.13, 10.53), (-23.13, 12.86), 1, .692, False)
    run((-23.13, 12.86), (-34.89, 12.86), 6, .675, False)
    run((-34.89, 12.86), (-34.89, 3.17), 5, .661, False)
    run((-34.89, 3.17), (-23.13, 3.17), 6, .724, False)
    for j, y in enumerate((.24, 19.7)):
        points = np.linspace([-.18, y, 0.], [-39.5, y, 0.], 20)
        points[1:-1, :2] += rng.uniform(-.2, .2, (18, 2))
        points[:, 2] = ground.height(points[:, 0], points[:, 1])
        heads = []
        for k, base in enumerate(points):
            tip = base+UP*rng.uniform(.859, 1.013)+Y*rng.uniform(-.059, .06)
            heads.append(tip)
            rod(bounds, base-.081*UP, tip, .056, RIND*rng.uniform(.65, 1.3),
                sides=8, end=.041, key=k+14, steps=5)
            bounds.colours[-1][:, :3] = PALE*.52
            if k%3 == 0:
                rod(bounds, tip-.306*UP, tip+.072*X-.064*UP, .0245,
                    RIND, sides=6, end=.018, key=3*k)
            if not k:
                continue
            p, q = points[k-1], points[k]
            for row, z in enumerate((.367, .706)):
                offset = (-1)**(k+row)*.052*Y
                a = p+z*(heads[k-1]-p)/(heads[k-1][2]-p[2])
                b = q+z*(heads[k]-q)/(heads[k][2]-q[2])
                rod(bounds, a+offset+.105*X, b+offset-.083*X, .033, OAK*.66,
                    end=.026, key=k*7+row, steps=6, bow=-rng.uniform(.012, .048)*UP)
                rod(bounds, a-.097*Y, a+.097*Y, .0084, PALE*.57, sides=6, key=41+k)
            boxes.append(rectangle([p, q], .099))
    return [g.object(), garden.object(), bounds.object()]
