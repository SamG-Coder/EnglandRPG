"""Where men and horses stand in the yard of le Stable, for assets/life/yard.json."""
import json

import numpy as np

from aperture_craft import cos, sin
from holding_cart_frame import RADIUS
import stable_cart as cart
import stable_ground as plan
import stable_heaps as heaps
import stable_yard as yard

# The ways into the three stalls: the middle of the horse along the ridge and
# across it, and the side it faces, in degrees from south to east. A horse of
# 2.25 by 0.62 m passes between posts and walls on them.
LEAD = {
    'north': ((1.3, -4.4, 90), (1.4, -2.14, 70), (2.06, -1.44, 46), (2.72, -.78, 56), (3.24, .11, 89),
              (3.25, .42, 90)),
    'middle': ((1.3, -4.4, 90), (1.4, -2.08, 70), (2.43, -1.22, 20), (4.01, -1.12, 29), (4.84, -.09, 88),
               (4.85, .42, 90)),
    'south': ((1.3, -4.4, 90), (1.4, -2.08, 70), (2.5, -1.12, 15), (5.48, -1.07, 19), (6.42, -.03, 86),
              (6.45, .42, 90))}

ABOUT = (
    "The yard called le Stable beside the lane to the church. Metres east, north and up, as in the export of the "
    "Village. Written by tools/blender/stable.py, so change it there. 'at' is a point on the ground or on the thing, "
    "'faces' the side that a man or a horse has before him. A horse stands with the middle between its fore and hind "
    "hooves at its point. 'way' leads it from the yard into its stall. Between two points it goes straight on and "
    "turns evenly. Doors, shutters and the gate stand in the export as they stand now. Each turns about the upright "
    "line through its 'pivot', and by 'turn' radians, to the left if that is more than nothing, it comes to be shut. "
    "'horn' is where a hand takes it, and its 'barriers' are those of the yard that are its own. The wheels of the "
    "cart turn about the line from 'axle' along 'left', the body leans about the same line. Its 'parts' are in the "
    "metres of the Village, too. A horse that is put to it stands at its 'horse' and looks 'ahead'. Then the trestle "
    "is gone and with it the 'barriers' of the cart. "
    "Everything here is C, a place that we invented for a cottage of the list of 1368.")


def row(p):
    return [round(float(q), 3) for q in p]


def places(land, leaves, shafts):
    east, south = plan.EAST, plan.SOUTH

    def ground(p):
        return row([p[0], p[1], land.height(p[0], p[1])])

    def stand(p, faces):
        return dict(at=ground(p), faces=row(faces/np.linalg.norm(faces)))

    def inner(u, v, faces):
        return stand(np.array(plan.xy(u, v)), faces)

    def above(u, v, z):
        x, y = plan.xy(u, v)
        return row([x, y, land.height(x, y)+z])
    entry = .5*(yard.POSTS[0]+yard.POSTS[1])
    door = .5*sum(plan.DOOR)
    stalls = []
    for (name, way), a, b in zip(LEAD.items(), plan.STALLS[:-1], plan.STALLS[1:]):
        mid = .5*(a+b)
        turns = [np.radians(q[2]) for q in way]
        way = [inner(u, v, cos(t)*south+sin(t)*east) for (u, v, _), t in zip(way, turns)]
        stalls.append(dict(
            id=name, horse=way[-1], way=way, groom=inner(a+.36, .35, south), feed=inner(a+.36, 1.38, east),
            muck=inner(mid, -1.35, east), manger=above(mid, 1.92, .70), rack=above(mid, 1.98, 1.5),
            ring=above(mid+.05, 1.60, .66)))
    d, e, z = yard.trough_frame(land)
    side = np.r_[-e[0], -e[1]] if e[0] < 0. else e
    trough = dict(water=row([*yard.TROUGH, z+yard.LEVEL]),
                  horse=stand(yard.TROUGH+.3*d+1.58*side, -side),
                  man=stand(yard.TROUGH-.55*d+.58*side, -side),
                  bucket=ground(yard.TROUGH-1.12*d+.05*e))
    a, b = yard.RAIL
    along = (b-a)/np.linalg.norm(b-a)
    back = np.array([-along[1], along[0]])
    ties = []
    for t in (.27, .74):
        p = a+t*(b-a)
        ties.append(dict(at=row([*p, land.height(*p)+1.05]), horse=stand(p+1.32*back, -back),
                         man=stand(p+.62*back-.62*along, -back)))
    lo, hi, reach = heaps.HEAP
    mid = .5*(lo+hi)
    north, south_post = plan.GATE
    through = .5*(north+south_post)
    turn = yard.STEP
    step = np.array([-.15, -.99])
    frame = cart.standing(land)
    leaning = cart.lean(land, frame)
    ahead = plan.AHEAD
    result = dict(
        about=ABOUT,
        entry=dict(middle=ground(entry), wide=round(float(np.linalg.norm(yard.POSTS[0]-yard.POSTS[1])-.24), 2),
                   lane=stand(entry+[-1.6, -.5], [1., .3]), yard=stand(entry+[2.0, -.35], [-1., .1])),
        door=dict(middle=ground(plan.xy(door, -2.4)), wide=round(plan.DOOR[1]-plan.DOOR[0], 2), high=2.1,
                  outside=inner(door, -3.5, east), inside=inner(door, -1.5, -east)),
        stalls=stalls,
        trough=trough,
        rail=dict(ends=[ground(a), ground(b)], ties=ties),
        mounting=dict(top=row([*turn, land.height(*turn)+.45]),
                      horse=stand(turn+[1.02, -.35], step), man=stand(turn+[-.12, -1.0], [.15, 1.])),
        dunghill=dict(top=above(mid, -3.2, .2), man=inner(mid, -2.5-reach-.55, east),
                      from_stalls=inner(lo-.55, -3.35, south)),
        hay=dict(stack=dict(at=ground(heaps.STACK), man=stand(heaps.STACK+[.95, -.95], [-1., 1.])),
                 corner=dict(at=above(1.02, 1.75, .3), man=inner(1.05, .82, east))),
        straw=dict(at=above(4.75, .3, .02), man=inner(4.75, -1.3, east)),
        pegs=dict(man=inner(1.05, -.25, -south), things=[
            dict(id=name, at=row([*plan.xy(.42, v), plan.LOWER+plan.HUNG])) for name, v in (
                ('halter', -1.55), ('halter', -1.12), ('collar', -.62), ('collar', -.02), ('bridle', .62),
                ('halter', 1.12), ('rope', 1.46))]),
        lantern=dict(at=row([*plan.xy(2.506, -1.18), plan.LOWER+2.40-.30-.175]), man=inner(2.15, -1.05, south)),
        tools=[dict(id=name, at=above(u, -2.95, .9), man=inner(u, -3.42, east))
               for name, u in (('fork', -.72), ('shovel', -1.16), ('broom', -1.52))],
        buckets=[ground(plan.xy(-.22, -2.86)), ground(yard.TROUGH-1.12*d+.05*e)],
        sledge=dict(at=ground(yard.SLEDGE), man=stand(yard.SLEDGE+[.82, .05], [-1., .1])),
        gate=dict(middle=ground(through), wide=round(float(np.linalg.norm(north-south_post)-.22), 2),
                  yard=stand(through+[-1.7, .1], [1., 0.]), close=stand(through+[1.8, .1], [-1., 0.])),
        close=dict(fence=[row(p) for p in (*yard.FENCE, north)],
                   horses=[stand(np.array(p), f) for p, f in (([12.4, -70.6], [.5, -1.]), ([14.6, -75.4], [-1., -.3]),
                                                               ([11.1, -66.2], [.2, 1.]))]),
        leaves=[dict(id=leaf['id'], parts=leaf['parts'], pivot=row(leaf['pivot']), horn=row(leaf['horn']),
                     turn=round(leaf['turn'], 4), shut=row(leaf['shut']), barriers=[row(q) for q in leaf['barriers']])
                for leaf in leaves],
        cart=dict(axle=row(frame.centre), ahead=row(frame.rows[0]), left=row(frame.rows[1]),
                  leans=round(float(np.degrees(leaning)), 2), track=plan.TRACK, radius=RADIUS,
                  body=list(cart.BODY), wheels=[dict(parts=list(cart.WHEELS[name]), hub=row(frame.world([0., q, 0.])))
                                                for name, q in (('left', .5*plan.TRACK), ('right', -.5*plan.TRACK))],
                  trestle='Stable cart | trestle', chocks='Stable cart | chocks',
                  shafts=[row(frame.leaning(leaning).world([cart.TIPS, q, cart.runner(cart.TIPS)[1]]))
                          for q in cart.runner(cart.TIPS)[0]*np.array([1., -1.])],
                  horse=ground(plan.beside(2.55, 0.)), barriers=[row(q) for q in shafts],
                  man=stand(plan.beside(cart.REST+.85, 0.), -ahead),
                  load=stand(plan.beside(-2.15, 0.), ahead)),
        helm=dict(posts=[ground(plan.beside(*q)) for q in cart.POSTS], high=cart.PLATE,
                  man=stand(plan.beside(1.55, .92), -ahead)),
        cottage=dict(door=above(-4.17, -2.55, 1.), man=inner(-4.17, -3.62, east)),
        talk=[[stand(p-.48*f, f), stand(p+.48*f, -f)] for p, f in (
            (np.array([1.75, -64.1]), np.array([.96, -.28])), (np.array([1.3, -71.0]), np.array([.8, .6])),
            (np.array([2.1, -76.9]), np.array([.28, .96])))])
    return result


def write(path, land, leaves, shafts):
    """One thing to a line, so that a change can be read."""
    def inline(v):
        return json.dumps(v, allow_nan=False)
    lines = []
    for key, value in places(land, leaves, shafts).items():
        if isinstance(value, list) and value and not isinstance(value[0], (int, float)):
            body = ',\n    '.join(inline(v) for v in value)
            lines.append(f'  "{key}": [\n    {body}\n  ]')
        else:
            lines.append(f'  "{key}": {inline(value)}')
    path.write_text('{\n'+',\n'.join(lines)+'\n}\n', encoding='utf8', newline='\n')
