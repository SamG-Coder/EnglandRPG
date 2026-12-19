"""H01. Two open leaves, the lane return and woven garden stock barriers."""
import numpy as np

import holding_yard_surface as surface
from holding_yard_surface import YardGroup as Group
from holding_yard_hurdle import stake, weaver
from holding_yard_hinge import hinge
from holding_yard_ties import STANDOFF, KEEPER, bight, binding, lashing
from holding_yard_joinery import dressed, through, pin, rind
from aperture_craft import basis, colour, noise, ramp, section, sin, cos
from holding_yard_forms import (UP, X, Y, OAK, PALE, RIND,
                                foot, lump, rectangle, rod, stem)


def gatepost(g, base, tip, key):
    """A tapered butt, chipped arrises, patches of rind, sloping head and end shakes."""
    outline = section(.224, .238, .014, 31, 33, segments=3)
    rings = 23
    t = np.r_[np.linspace(0., .989, 107), .998, np.ones(rings+1)][:, None]
    scale = np.r_[np.ones(109), np.linspace(.976, .045, rings)][:, None]
    u, v = outline[:, 0], outline[:, 1]
    angle = np.arctan2(v*scale+.017*(1.-scale), u*scale-.013*(1.-scale))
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
    for j, a in enumerate((-.661, .161, 1.931, -2.22)):
        angle0 = a+.34*sin(key*1.1+j*3.)+.021*broad+.018*vertical
        dist = np.abs(sin((angle-angle0)*.5))
        long = ramp(t, .615+.28*cos(7*j+key), 1.) if j != 2 else ramp(t, .12, .41)
        length_cut = ramp(scale, .173+.096*sin(j+key), .61+.131*cos(j*3.+key))
        spread = .021+.009*cos(17.*j+key)+.007*vertical
        split += np.exp(-np.square(dist/spread))*long*length_cut
    # A dull cart rub at the narrow return and a knock on one arris.
    bruise = ramp(abs(v), .083, .111)*ramp(abs(z-.635-.041*broad), .137, .026)
    chip = ramp(abs(v-.081), .051, .016)*ramp(u, .065, .109)*head
    # The cut branch sits within the lane-facing cheek. Its fibres lift
    # around a hard core. A wider tear follows the opposite wet arris.
    eye = np.hypot(v-.041*sin(key), .683*(z-.993-.122*cos(key)))
    scar = np.exp(-np.square(eye/.021))*ramp(u, .061, .108)
    lip = np.exp(-np.square((eye-.032)/.0064))*ramp(u, .061, .108)
    peel = ramp(cut+.531*vertical+.258*broad, .342, .776)*bark
    radius = (1.076-.115*t+.017*broad+.017*vertical+.021*cut-.024*adze-
              .096*split+.035*bark-.078*bruise-.111*chip+
              .031*lip-.057*scar-.062*peel)
    x = u*radius*scale+.0057*sin(5.*t+key)+.009*t*sin(key)
    y = v*radius*scale+.0042*sin(7.*t+key)
    peak = (.118+x)*(.28+.136*cos(key))
    height = z-head*(peak+scale*(.0031*cut+.008*split+.015*chip))
    xyz = base+np.stack((x, y, height), axis=-1)
    pigment = .907+.216*broad+.221*vertical+.14*cut-.264*adze+.221*lip
    pigment *= (1.-.829*split)*(1.-.62*bark)*(1.-.661*heel)*(1.-.631*scar)
    wood = colour([.161, .106, .064], pigment)
    wood = wood+(PALE*.502-wood)*(.69*peel+.253*bruise)[..., None]
    # Expose eccentric annual rings, with dark open checks across the end.
    a = np.hypot(x-.017, y+.028)+.0015*vertical
    early = (.5+.5*sin(a*338.+.42*cut))**3
    end = colour([.214, .148, .083], (1.-.31*early-.072*vertical)*(1.-.86*split))
    rgb = np.where((scale < 1.)[:, :, None], end, wood)
    g.grid(xyz, rgb, .018+.009*bruise, .769+.062*vertical-.173*bruise,
           around=True, caps=True, end_rows=(0, rings))
    rind(g, xyz, t[:, 0], outline, key)
    return xyz


GATE_Y = 9.7
LEAVES = ("H01 gate | South leaf", "H01 gate | North leaf")


def spans(ground):
    """Measure the whole uphill sweep before hanging both leaves level."""
    # Pin centres 3.50 m apart. The leaf frame stands outward of each pin.
    ground_max = ground.gate_z
    for sign in (-1, 1):
        theta = np.linspace(-.105, np.pi/2, 23)
        r = np.linspace(0., 1.74, 19)[:, None]
        q = ground.height(-.161-r*cos(theta), GATE_Y+sign*(1.75-r*sin(theta)))
        ground_max = max(ground_max, float(np.max(q)))
    sill = ground_max+.089
    for sign in (-1, 1):
        a = .069 if sign == 1 else .046
        along = -cos(a)*X+sign*sin(a)*Y
        out = sin(a)*X+sign*cos(a)*Y
        pivot = np.array([-.161, GATE_Y+sign*1.75, sill])
        yield sign, pivot, along, out, sign*(np.pi/2.+a)


def horn_centre(pivot, along, out):
    """The pin crosses the far stile at the same rake as the long rails."""
    return pivot+.061*out+1.69*along+(.813-.017*1.69)*UP


def opening(ground):
    """Export open-world pivots, exposed horn shafts and signed closure yaw."""
    leaves = []
    for name, (_, pivot, along, out, turn) in zip(LEAVES, spans(ground)):
        grip = horn_centre(pivot, along, out)-.084*out
        leaves.append(dict(part=name, pivot=pivot.tolist(), horn=grip.tolist(), turn=float(turn)))
    return dict(leaves=leaves)


def gate(ground, boxes):
    """Post rectangles stay fixed. Each leaf travels with its strap eyes."""
    posts = Group("Yard gate | tapered posts and keeper pegs")
    iron = Group("Gate eyes | fixed pintles and bearing washers", surface.METAL)
    bind = Group("Gate feet | keeper lashings and chalk packing", surface.CORD)
    leaves = [Group(name) for name in LEAVES]
    rng = np.random.default_rng(136801)
    for g, (sign, pivot, along, out, _) in zip(leaves, spans(ground)):
        sill = pivot[2]
        key = 450+sign*32
        y = GATE_Y+sign*1.864
        base = foot(ground, 0., y, .166)
        tip = np.array([.009*sign, y+.007, sill+1.22+.043*sign])
        post = gatepost(posts, base, tip, key)
        boxes.append(rectangle([base, tip], .126))
        # An exposed tie to the adjacent terminal stake. The short peg
        # keeps it from slipping down the tapered face of the post.
        peg = foot(ground, .117, y+.061*sign, -KEEPER)
        pin(posts, peg-.071*X-.028*UP, peg+.068*X+.027*UP, .018, key+1)
        lashing(bind, post, base, peg, sign, key)
        for k in range(16):
            a = rng.random()*np.pi*2.
            r0 = .161+.072*rng.random()
            p = foot(ground, r0*cos(a), y+r0*sin(a), .006)
            r = rng.uniform(.026, .088)
            lump(bind, p, r, r*.74, r*.72, [.31, .262, .197], key+k, material=surface.STONE)
        origin = pivot+out*.061

        def p(x, z, side=0.):
            return origin+along*x+UP*(z-.017*x)+out*side

        for j, distance in enumerate((.099, 1.693)):
            dressed(g, p(distance, -.016), p(distance, 1.034+.021*j),
                   .112 if not j else .095, .091, key+j+2, udir=along,
                   bevel=.007, tint=OAK*.676, cuts=(29, 8, 8), knot=True, weather=.44,
                   outside=True, wander=.0018)
        for j, level in enumerate((.121, .397, .643, .919)):
            thickness = .085 if j in (0, 3) else .056
            # The slimmer rails enter the stiles. Face the heavy rails
            # to the straps and leave the diagonal clear behind them.
            dressed(g, p(.137, level, -.003), p(1.661, level, -.003),
                   .106 if j in (0, 3) else .077, thickness, key+j+7,
                   cuts=(48, 9, 7), udir=UP, bevel=.006, tint=OAK*(.678+.059*j),
                   wander=.0024, knot=True, weather=.33, outside=True)
            through(g, p, level, j in (0, 3), key+j+143)
            for end in (.099, 1.693):
                # Peg first, then cover the driven end with the strap.
                recess = -.0465 if end == .099 and j in (0, 3) else -.054
                # Cut covered pegs flush before fitting the diagonal.
                covered = (end == .099 and j == 0) or (end == 1.693 and j == 3)
                pin(g, p(end, level, recess), p(end, level, .039 if covered else .054),
                    .011, key+j)
        dressed(g, p(.077, .085, .069), p(1.703, .953, .069), .085, .053,
               key+13, udir=UP, cuts=(41, 7, 6), tint=OAK*.683, weather=.41,
               outside=True, knot=True, wander=.0019)
        for end, level in ((.103, .091), (1.674, .948)):
            pin(g, p(end, level, .03), p(end, level, .103), .0127, key)
        for j, level in enumerate((.121, .919)):
            hinge(iron, g, pivot+UP*level, sign, along, out, key+22*j, j == 0)
        # The latch end has a projecting wooden horn to take a flexible tie.
        horn = horn_centre(pivot, along, out)
        pin(g, horn-.114*out, horn+.056*out, .017, key+21, horn=True)
        if sign == -1:
            bight(g, horn, along, out, key+14)
    return [part.object() for part in (posts, iron, bind, *leaves)]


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
    # Set the last upright clear of the splayed post foot. Both bindings
    # use the same standoff. The displaced end stops before the post.
    terminal = None
    sign = 1 if start[1] > 9.7 else -1
    if near and (abs(start[1]-11.63) < .01 or abs(end[1]-7.769) < .01):
        terminal = 0 if sign == 1 else count
        base_y = 9.7+sign*(1.864+STANDOFF)
        s[terminal] = (base_y-start[1])/(end[1]-start[1])
        offsets[terminal] = -(start[0]+(end[0]-start[0])*s[terminal])/side[0]
        lean[terminal] = .0
    post = start+(end-start)*s[:, None]+offsets[:, None]*side
    post[:, 2] = ground.height(post[:, 0], post[:, 1])-.064
    for j, base in enumerate(post):
        head = height+rng.uniform(.035, .157)
        tip = base+UP*(head+.064)+lean[j]*side
        if near and j != terminal:
            tip += .035*sin(j+key)*axis+.036*cos(j*2.+key)*UP
        dye = RIND*rng.uniform(.84, 1.34)
        if near:
            stake(g, base, tip, radius[j], .78*radius[j], dye, key+j)
        else:
            rod(g, base, tip, radius[j], dye, sides=6, end=radius[j]*.78, key=key+j, steps=5)
            g.colours[-1][:, :3] = PALE*.61
            g.colours[-3][-len(g.points[-3])//5:, :3] *= 1.28
        if near and (j+key)%3 == 1:
            spur = .93*tip+.07*base
            stake(g, spur, spur+.043*side+.064*UP, .015, .0081, dye, key+j, short=True)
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
    if terminal is not None:
        # A free end lies between the post and the last upright.
        along[0 if not terminal else -1] = s[terminal]-.036*sign/length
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
            if (k+key)%4 == 1 and terminal != (count if end_id else 0):
                path[end_id] += ((-.087 if end_id == 0 else .105)*axis+
                                 .046*sin(k*3.2+key)*side+.036*cos(k+key)*UP)
            path += (.011*sin(1.83*v+key+.4*k))[:, None]*UP
        if repaired and 4 <= k <= 7:
            tint = PALE*(.67+.088*sin(k))
        if terminal is not None:
            # Leave a little room for the binding behind its keeper peg.
            fall = ramp(abs(v-terminal), .833, .097)
            centre = ground.height(.117, 9.7+sign*1.925)+KEEPER+.042
            dz = path[:, 2]-centre
            path[:, 2] += fall*np.sign(dz)*np.maximum(.0, .051-abs(dz))
        if near:
            weaver(g, path, r*taper, tint, key*43+k, repaired and 4 <= k <= 7)
        else:
            stem(g, path, r*taper, tint, sides=5, key=k+key, oval=.94, hint=UP)
    if repaired:
        # A short fresh sister stake supports the replacement weavers.
        base = post[2]+.054*axis-.025*side
        top = base+(.927*height+.065)*UP+.024*side
        stake(g, base, top, .029, .022, PALE*.61, 753)
        for h in (.163, .442):
            binding(g, post[2]+.027*axis+h*UP, 3, 31)
    if near:
        for j in (0, count):
            if j == terminal:
                continue
            # Keep opposing panel ties at separate levels. Follow the
            # local lean so the turns stay around the end stave.
            level = .85 if j else .56
            knot = post[j]+lean[j]*side*level+UP*(height*level+.064)
            binding(g, knot, 2, key+j)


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
