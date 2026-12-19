"""Hand-shaped patches of short turf, long stems and scuffed chalk on West Row.

This is an interpretation of the September ground reference. Field assignment
is stable in metres and independent of the eye. All blades are real geometry.
"""
import numpy as np

from aperture_craft import noise, quads
from holding_yard_surface import YardGroup as Group, STRAW, STONE, EARTH
from holding_craft_maps import BLADE

ROSETTE = 21
from holding_yard_forms import lump


def blend(a, b, t):
    return a + (np.array(b) - a) * t[..., None]


def append(g, xyz, faces, diffuse, rough=.82, gloss=.008, *, section, material=BLADE, around=False):
    # Shared points along each folded blade preserve a continuous highlight.
    rows, size = xyz.shape[:2]
    colour = np.broadcast_to(diffuse, (rows, size, 3))
    info = np.empty((rows, size, 5), np.float32)
    info[:, :, :3] = np.clip(colour, .003, .91)
    info[:, :, 3] = gloss
    info[:, :, 4] = rough
    g.points.append(xyz.reshape(-1, 3).astype(np.float32))
    g.faces.append((np.array(faces, np.int32)[None, :, :] +
                    (g.first + size*np.arange(rows, dtype=np.int32))[:, None, None]).reshape(-1, len(faces[0])))
    g.colours.append(info.reshape(-1, 5))
    g.first += size * rows
    surface = xyz.reshape(rows,size//section,section,3)
    centres = surface.mean(axis=2)
    v = np.linalg.norm(np.diff(centres,axis=1),axis=-1).cumsum(axis=1)
    uv = np.full((rows,size//section,section,3),material,np.float32)
    uv[:,0,:,1] = 0.
    uv[:,1:,:,1] = v[...,None]
    if around:
        phase = np.arange(section)*2.*np.pi/section
        radius = np.linalg.norm(surface-centres[:,:,None],axis=-1).mean(axis=2)
        uv[...,0] = np.minimum(phase,2.*np.pi-phase)*radius[...,None]
    else:
        width = np.linalg.norm(surface[:,:,-1]-surface[:,:,0],axis=-1)
        uv[...,0] = width[...,None]*np.linspace(-.5,.5,section)
    if material!=ROSETTE:
        offset = np.remainder(centres[:,0,:2],.37)
        uv[...,:2] += offset[:,None,None]
    g.charts.append(uv.reshape(-1,3))


def avoid(x, y):
    busy = ((x > -35.24) & (x < -22.77) & (y > 2.77) & (y < 13.23))
    busy |= (x > -22.45) & (x < -19.12) & (y > 12.4) & (y < 15.3)
    busy |= (x > -18.82) & (x < -15.02) & (y > 6.47) & (y < 7.76)
    for yp in (13., -7., 33.):
        busy |= (x > -17.62) & (x < -3.88) & (y > yp-.09) & (y < yp+5.09)
    return busy | ((x > -19.62) & (x < -4.38) & (y > 1.91) & (y < 6.59))


def seed(ground, rng):
    # Drop candidates in six small batches to keep the peak memory bounded.
    # Tall patches survive near fence feet. The two gates and wheel beds
    # interrupt them even where the growth noise would say otherwise.
    batches = []
    for _ in range(6):
        x, y = rng.uniform([-47, -24], [24, 46], (105000, 2)).T
        cover = ground.cover(x, y)
        fence = np.exp(-np.abs(x)*2.7)
        fence = np.maximum(fence, np.exp(-np.minimum(abs(y), abs(y-20))*3.2) * (x < 0))
        lane = abs(x-ground.lane_x(y))
        near = np.exp(-.038*(x+.1)**2-.0033*(y-10.)**2)
        verge = np.exp(-.68*(lane-2.30)**2)
        thick = np.clip(.51+.36*noise(x*.93, y*.93, 46)+.39*noise(x*4., y*4., 52), .07, 1.)
        p = (.045 + .52*near + .27*verge + .22*fence +
             .14*np.exp(-.0027*(x+13.)**2-.0038*(y-10.)**2))
        p *= (.37+.63*thick) * np.clip(cover*1.48, 0, 1)
        keep = (rng.random(x.size) < p) & ~avoid(x, y)
        leaf = np.clip(.43+.27*noise(x*.28, y*.3, 35)+.29*noise(x*1.5, y*1.5, 380), 0., 1.)
        h = (.04+.069*thick+.049*verge+.128*fence) * (.56+.57*cover)
        batches.append(np.column_stack((x,y,h,leaf,cover))[keep])
    return np.concatenate(batches)


def grass(ground, roots, rng):
    # Each tuft shares age, water stress and stem length. Flatten a small
    # fraction along the slope among the shorter grazed material.
    # Build spatial chunks to bound the peak of Blender's Python lists.
    sequence = roots[np.argsort(roots[:,1])]
    for batch in np.array_split(sequence, 14):
        g = Group('Verge | folded blades under grazing and in fence refuges')
        n = len(batch)*5
        x, y, h, dry, cover = np.repeat(batch, 5, axis=0).T
        angle = np.repeat(rng.uniform(0, 6.28, len(batch)), 5)
        angle += 2.4*(np.arange(n)%5) + rng.normal(0., .18, n)
        u, v = np.cos(angle), np.sin(angle)
        x += .018*u + rng.normal(0., .009, n)
        y += .018*v + rng.normal(0., .009, n)
        h = h*rng.uniform(.52, 1.34, n)
        lay = rng.random(n) < .115
        lean = h*rng.uniform(.22, .99, n)
        lean[lay] += .55*h[lay]
        h[lay] *= .37
        origin = np.column_stack((x, y, ground.height(x, y)-.009))
        d = np.column_stack((u*lean+.011, v*lean-.004, h))
        width = (.0025+.0021*cover) * rng.uniform(.71, 1.12, n)
        turn = rng.normal(.42,.54,n)
        curl = rng.normal(.17,.099,n)
        levels = [0.,.24,.49,.69,.865,1.]
        points = []
        for t,w in zip(levels,(.72,1.,.95,.77,.436,.032)):
            centre = origin+d*t
            arc = t*(1.-t)
            centre[:,0] -= arc*.89*lean*u
            centre[:,1] -= arc*.89*lean*v
            centre[:,2] += arc*(h*.55+curl*lean)
            phi = angle+turn*t
            side = np.column_stack((np.sin(phi),-np.cos(phi),.39*np.sin(turn*t)))
            side *= (w*width)[:,None]
            fold = np.column_stack((np.cos(phi),np.sin(phi),np.full(n,-.14-.27*t)))
            fold *= (width*w*(.54-.30*t))[:,None]
            points.extend((centre-side, centre+fold, centre+side))
        xyz = np.stack(points,axis=1)
        dry = np.clip(dry + rng.normal(0., .124, n), 0., 1.)
        colour = blend(np.array([.040,.102,.010]), [.29,.255,.065], dry)
        spent = (rng.random(n) < .14*dry)
        colour[spent] = [.373,.265,.099]
        tone = (.48+.81*np.asarray(levels))[:,None]*np.array([.96,1.146,.91])
        colour = colour[:,None,:]*tone.reshape(1,-1,1)
        append(g,xyz,quads(len(levels),3),colour,section=3)
        g.object()


def leaffans(ground, roots, rng):
    # Low basal leaves with a central rib and a few brown spent spikes.
    g = Group('Verge | broad rosettes and spent heads')
    keep = rng.random(len(roots)) < .026
    r = roots[keep]
    x, y, size, dry, cover = np.repeat(r, 6, axis=0).T
    n = len(x)
    theta = np.repeat(rng.random(len(r))*6.28,6) + np.arange(n)*2.4
    a = np.column_stack((np.sin(theta), np.cos(theta), np.zeros(n)))
    b = np.column_stack((a[:,1], -a[:,0], a[:,2]))
    c = np.column_stack((x, y, ground.height(x,y)-.005))
    length = rng.uniform(.055, .138, (n,1))
    top = rng.uniform(.26, .88, n)
    broad = length*rng.uniform(.073, .153, (n,1))
    points = []
    colours = []
    pigment = blend(np.array([.028,.067,.012]), [.155,.205,.024], dry)
    along = np.linspace(0.,1.,12)
    for t in along:
        width = .057+.89*np.sin(np.pi*t)**.69*(.37+1.16*t)
        fold = np.sin(np.pi*t)**.76
        z = (top*t+.42*np.sin(t*np.pi))*length[:,0]+.012*t
        p = c+a*length*t
        p[:,2] += z
        q = p.copy()
        q[:,2] -= fold*broad[:,0]*.28
        edge = b*broad*width
        points.extend((p-edge, .57*p+.43*q-.5*edge, q, .62*p+.38*q+.5*edge, p+edge))
        tone = pigment*(.64+.62*t)
        colours.extend((tone*.89,tone*.96,tone*1.17,tone*1.03,tone*.94))
    append(g,np.stack(points,axis=1),quads(len(along),5),np.stack(colours,axis=1),
           .62,.018,section=5,material=ROSETTE)
    centres = c[::6]
    n = len(centres)
    h = rng.uniform(.137,.282,n)
    bend = rng.normal(0.,.042,(n,3))
    bend[:,2] = 0.
    points,colours = [],[]
    profile = [
        (0.,.0018,[.08,.092,.018]),(.24,.00155,[.126,.126,.029]),
        (.46,.0014,[.162,.164,.044]),(.70,.0013,[.195,.181,.047]),
        (.76,.00118,[.21,.20,.051]),(.779,.0036,[.102,.056,.025]),
        (.797,.0043,[.092,.041,.013]),(.91,.00428,[.133,.072,.026]),
        (.967,.0035,[.148,.081,.025]),(.99,.0021,[.24,.135,.043]),
        (1.,.00032,[.29,.18,.061])]
    for t,w,tint in profile:
        m = centres+bend*t*t
        m[:,2] += h*t
        for j in range(8):
            phase = 2.*np.pi*j/8.
            points.append(m + [w*np.cos(phase), w*np.sin(phase), 0.])
            colours.append(tint)
    append(g,np.stack(points,axis=1),quads(len(profile),8,True),np.array(colours),
           section=8,around=True)
    g.object()


def scatter(ground, rng):
    g = Group('Lane | chips in the tread and broken straw')
    y = rng.uniform(-19., 40., 4800)
    x = ground.lane_x(y)+rng.normal(0., 1.34, len(y))
    x[:1700] = rng.uniform(-19., .8, 1700)
    y[:1700] = rng.uniform(6.42, 13.05, 1700)
    z = ground.height(x,y)
    cover = ground.cover(x,y)
    good = (rng.random(len(x)) < .64-.51*cover) & ~avoid(x,y)
    for j in np.flatnonzero(good):
        w = .006+.039*rng.random()**3
        dark = rng.random() < .53
        tint = np.array([.092,.057,.032] if dark else [.40,.36,.278])*rng.uniform(.56,1.18)
        lump(g, [x[j],y[j],z[j]-.0013], w, w*rng.uniform(.49,1.05),
             w*rng.uniform(.27,.64), tint,j,sides=12 if w>.023 else 8,material=EARTH if dark else STONE)
    # A few small fans of loose stalks disperse outwards from the barn.
    n = 2350
    x = rng.uniform(-18.98, -5.3, n)
    y = 6.54 + rng.random(n)**2*3.52
    angle = rng.normal(.85,.86,n)+.7*np.sin(x*8.)
    length = rng.uniform(.045,.235,n)
    heading = np.column_stack((np.cos(angle),np.sin(angle),np.zeros(n)))
    width = np.column_stack((-heading[:,1],heading[:,0],heading[:,2]))*.00175
    p = np.column_stack((x,y,ground.height(x,y)+.002))
    q = p + heading * length[:,None]
    q[:,2] = ground.height(q[:,0], q[:,1])+.001
    m = (p+q)*.5 + width*rng.uniform(-4,4,(n,1))
    m[:,2] = ground.height(m[:,0],m[:,1])+rng.uniform(.0006,.014,n)
    rgb = np.array([.358,.237,.083])[None,None,:]*rng.uniform(.55,1.26,(n,1,1))
    append(g, np.stack((p-width,p+width,m-width,m+width,q-width,q+width),axis=1),
           [[0,1,2],[2,1,3],[2,3,4],[4,3,5]],rgb,section=2,material=STRAW)
    g.object()


def make(ground):
    rng = np.random.default_rng(4211368)
    roots = seed(ground, rng)
    grass(ground, roots, rng)
    leaffans(ground, roots, rng)
    scatter(ground, rng)
    print('VERGE', len(roots), 'tufts')
    return []
