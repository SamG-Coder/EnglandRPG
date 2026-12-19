"""Exposed H01 gate stock. Local X and Y cross the grain and Z follows it."""
import numpy as np

from aperture_craft import TAU, colour, cos, mix, noise, quads, ramp, sin
from holding_yard_surface import chart


def marks(u, z, key, sawn):
    """Irregular oblique axe cuts on a hewn face, slighter marks on a sawn one."""
    broad = noise(u*32.+z*3., z*3.31, key+71)
    torn = noise(116.9*u, 8.31*z+.279*broad, key+81)
    if sawn:
        at = 21.3*z+7.35*u+.21*broad+.081*torn
        scrape = (.5+.5*cos(TAU*at))**3
        scrape *= ramp(broad+.35*torn, -.7, .347)
        return .00049*scrape+.00041*broad, .112*torn-.126*scrape+.088*broad
    # Follow a sequence of blows from one edge. Adjacent cuts overlap
    # with a changing rake. Each has a shallow scoop and a steeper heel.
    drift = noise(.141*u, z*5.62, key+17)
    line = z+.026*drift+u*(.489+.379*drift)+u*u*2.718
    repeat = (9.182+.676*cos(key*3.79))*line+.318*drift
    phase = np.remainder(repeat+.311, 1.)-.311
    hollow = ramp(phase, -.288, .0)*ramp(phase, .651, -.018)
    bite = ramp(.781*broad+.327*torn-.387*drift, -.657, .369)
    hollow *= .309+.861*bite
    cut = .00291*hollow+.00091*broad+.00034*torn
    tint = .171*broad+.158*torn-.237*hollow+.219*bite
    return cut, tint


def relief(stock, frame, p, width, height, key):
    """Leave the strap bearings and through-pegs seated in the original envelope."""
    length, axis, across, normal = frame
    z = (stock.xyz-p) @ axis
    x, y = (stock.xyz-p) @ across, (stock.xyz-p) @ normal
    stile = axis[2] > .99
    rail = abs(axis[2]) < .07
    free = stile and width < .10
    sawn = rail and height < .061
    # Saw through the smaller rails. Leave hewn edges on every member.
    wide = ramp(abs(y)/height, .391, .498)
    edge = ramp(abs(x)/width, .39, .497)
    a, u = marks(y, z, key, False)
    b, v = marks(x, z, key+21, sawn)
    arris = np.minimum(ramp(abs(x)/width, .311, .463),
                       ramp(abs(y)/height, .312, .447))
    weather = noise(41.*x-23.*y, 5.81*z, key+19)
    chipped = arris*ramp(weather+.69*noise(z*24., 37.*y, key+56), .0, .718)
    # A small loss at the upper corner of the leading stile. Rain wears
    # the exposed top harder than a shoulder protected beneath a rail.
    tip = ramp(z, length-.057, length) if stile else .0
    chipped += tip*arris*(.47+.45*sin(91.*x+key+15.*y))
    hinge = rail and not sawn
    bearing = ramp(z, .305, .397) if hinge else 1.
    recess = .0032*ramp(z, length-.074, length-.003) if rail else .0
    if sawn:
        recess += .0014*ramp(z, .046, .003)
    depth_x = edge*np.maximum(.0, a)+.0028*chipped
    depth_y = wide*np.maximum(.0, b)+.0026*chipped+wide*recess
    if stile and not free:
        level = np.minimum(abs(z-.137), abs(z-.935))
        bearing *= ramp(level, .025, .055)
    # Remove timber inwards, preserving the existing swept collision limits.
    stock.xyz -= across*(np.sign(x)*depth_x)[..., None]
    stock.xyz -= normal*(np.sign(y)*depth_y*bearing)[..., None]
    bleach = ramp(.66*weather+.32*edge+.53*chipped, -.32, .704)
    # Washed earlywood at the edges and darker wet fibres near the foot.
    wash = mix(stock.rgb, stock.rgb.mean(2)[..., None]*[1.22, 1.075, .939], .57*bleach)
    stain = ramp(z+.034*weather, .258, .031) if stile else .0
    bruised = .747+.117*weather-.311*chipped-.256*stain+.133*bleach
    stock.rgb = colour(wash, bruised+u*edge+v*wide)
    stock.rough += .081*bleach-.049*chipped
    if free:
        # The heel of the hand rubs the shoulder of the pin, leaving a
        # darkened hollow above the horn and a short fall past the knot.
        polish = np.exp(-((z-.861+.27*x)/.067)**2-((x-.018)/.035)**2)*wide
        stock.rgb = mix(stock.rgb, [.074, .036, .013], .575*polish)
        stock.gloss += .067*polish
        stock.rough -= .267*polish
    if rail:
        end = np.minimum(z, length-z)
        shoulder = ramp(end, .031, .002)
        stock.rgb *= (1.-.56*shoulder-.099*chipped)[..., None]
        stock.rough += .118*shoulder


def checking(stock, frame, p, width, key):
    """Trace narrow checks from the end of the stile down exposed fibres."""
    length, axis, across, normal = frame
    z = ((stock.xyz-p) @ axis).mean(1)
    x, y = (stock.xyz-p) @ across, (stock.xyz-p) @ normal
    head = x[-1]
    side = y[-1]
    count = len(head)
    # Extra support either side of the crack holds its thin daylight edge.
    # The centre follows the fibre with a small drift towards the heart.
    index = np.arange(count, dtype=float)
    cracks = []
    for i, sign in enumerate((-1., 1.)):
        k = np.argmin(abs(head-.107*width*sin(key+i+1.))-.889*sign*side)
        length_cut = .137+.047*cos(21.916*key+13.14*i)
        shake = ramp(length-z, length_cut, .0)
        drift = .157*sin(83.*z+key+i)+.081*sin(159.*z-key)
        cracks.append((k, shake, drift))
    columns = []
    marks = []
    for n in index:
        match = next((c for c in cracks if c[0] == n), None)
        if match is None:
            columns.append(np.full(len(z), n))
        else:
            k, shake, drift = match
            marks.append((len(columns)+2, shake))
            for delta in (-.261, -.124, .0, .124, .261):
                columns.append(k+delta+drift*shake)
    spine = np.column_stack(columns)
    lo = np.floor(spine).astype(int)
    hi = (lo+1) % count
    t = np.arange(len(z))[:, None]
    amount = spine-lo

    def settle(field):
        weight = amount[..., None] if field.ndim == 3 else amount
        return (1.-weight)*field[t, lo]+weight*field[t, hi]

    for name in ('xyz', 'gloss', 'rgb', 'rough'):
        setattr(stock, name, settle(getattr(stock, name)))
    for k, shake in marks:
        centre = stock.xyz[:, k]
        toward = p+z[:, None]*axis-centre
        centre += toward*(.083*shake)[:, None]
        stock.rgb[:, k] *= (1.-.944*shake)[:, None]
        stock.rgb[:, [k-1, k+1]] *= (1.-.433*shake)[:, None, None]
    # The cap and the outer face share these points exactly.
    x, y = (stock.xyz[-1]-p) @ across, (stock.xyz[-1]-p) @ normal
    rake = .0034+.025*x+.043*y*cos(key)+.00134*noise(x*44., y*52., key)
    fall = np.maximum(rake, .0004)
    stock.xyz -= (ramp(z, length-.036, length)[:, None]*fall)[..., None]*axis
    return [k for k, _ in marks]


def trim(tree, points, direction):
    """Pare high spots back to their seat. Leave the curved arris clear."""
    flat = points.reshape(-1, 3)
    overlap = np.zeros(len(flat))
    for j, point in enumerate(flat):
        hit = tree.ray_cast(point+.038*direction, -direction, .071)
        if hit[0] is not None:
            overlap[j] = max(.0, .038-hit[3]-.00059)
    return overlap.reshape(points.shape[:-1])


def shoulder(g, stock, frame, p):
    """Scribe each shoulder to the real wavy face in which its tenon enters."""
    from mathutils.bvhtree import BVHTree
    length, axis, _, normal = frame
    if axis[2] > .99:
        # The two upright blanks are built before their rails. Keep the
        # surface of each stile on this leaf only, in its open coordinates.
        if not hasattr(g, 'stiles'):
            g.stiles = []
        m, n = stock.xyz.shape[:2]
        g.stiles.append(BVHTree.FromPolygons(stock.xyz.reshape(-1, 3).tolist(),
                                             quads(m, n, True).tolist()))
        return
    if abs(axis[2]) > .07:
        return
    z = (stock.xyz-p) @ axis
    travel = z/length
    if len(g.stiles) != 2:
        raise ValueError('Fit the two stiles before the rails on '+g.name)
    for i, (tree, direction) in enumerate(zip(g.stiles, (axis, -axis))):
        rim = stock.xyz[0 if i == 0 else -1]
        # Work from the middle of the rail into the post. The rounded edge
        # lies outside the bearing face, so pick up the last usable land.
        y = (rim-p) @ normal
        root = rim-(y-np.clip(y, -.033, .033))[:, None]*normal
        cut = []
        for point in root+.066*direction:
            hit = tree.ray_cast(point, -direction, .105)
            if hit[0] is None:
                raise ValueError("Missed stile in "+g.name)
            cut.append(.066-hit[3])
        depth = np.maximum(np.array(cut)-.00061, trim(tree, rim, direction))
        if np.min(depth) <= .005 or np.max(depth) >= .029:
            raise ValueError("Shoulder outside the tenon on "+g.name)
        fraction = travel if i else 1.-travel
        stock.xyz += (fraction*depth)[..., None]*direction


def shake_end(r, marks, xyz, palette, pole, key):
    """Let the weathered split run in from the rim before dying at the heart."""
    for i, k in enumerate(marks):
        length = ramp(r, .194+.18*cos(key+9.*i), .947)[:, 0]
        lip = .79+.21*sin(r[:, 0]*21.6+key)
        depth = .0041*length*lip*ramp(r[:, 0], .96, .741)
        xyz[:, k] -= depth[:, None]*pole
        palette[:, k] *= (1.-.941*length)[:, None]
        palette[:, [k-1, k+1]] *= (1.-.477*length)[:, None, None]


def fibre(xyz, key):
    """Keep grain longitudinal with a slight drift along an imperfect blank."""
    uv = chart(xyz, True, timber=True)
    uv[:, 0] += .187*sin(2.19*key)+.0043*sin(6.24*uv[:, 1]+key*.471)
    uv[:, 1] += .31*cos(.893*key)
    return uv
