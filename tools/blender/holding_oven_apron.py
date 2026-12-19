"""Pressed oven approach and cold sweepings. Local axes in metres.

The ledges and the location of the waiting space are reconstruction choices.
The loading path stays clear. Do not project the tread through the opposite
bank, or cut into the two existing wheel beds.
"""
import numpy as np

from holding_routes import _bell, _noise, _smooth, _tint


def traffic(u, v, side, step, tuft, chip, grit):
    """Converge on the baking floor and fan out to the two ledges."""
    bend = .24*np.sin(.64*u+.17)*step+.094*tuft+.067*chip
    edge = _smooth(1.16, 2.03, side)*_smooth(-2.97, -3.46, u)
    cross = v-bend
    open_ground = _smooth(-10.34, -5.84, u)
    width = .485+.159*open_ground+.097*tuft+.056*grit
    path = _bell(cross, width)
    queue = _smooth(-9.72, -5.15, u)
    carry = _bell(cross-2.02*queue, .541+.081*chip)
    fuel = _bell(cross+1.97*queue, .563+.103*tuft)
    # The tread is crossed and scuffed. One ledge gets more use.
    pressure = np.maximum.reduce((path, .81*carry, .64*fuel))
    stops = _bell((u+3.83)+.17*grit, .57)*_bell(abs(v)-2.07, .78)
    pressure = np.maximum(pressure, .86*stops)
    grains = _noise(2.83*u+.28*chip, 5.61*v+.44*tuft, 93)
    smear = _noise(1.18*u+.83*chip, 4.39*v+.23*grains, 94)
    fleck = _noise(6.39*u, 5.88*v, 98)
    trample = np.clip(.74+.28*grit+.31*grains+.36*smear+.18*fleck, .19, 1.)
    pressed = pressure*trample*edge

    # Beyond the ledges the trodden hardstanding merges into broken turf.
    # Keep the waiting area free of standing plants.
    depth = _smooth(-6.78,-10.83,u)
    margin = abs(v+.22*tuft+.15*grit+.085*grains)
    fringe = _smooth(2.19-1.23*depth, 3.14-1.31*depth, margin)
    fringe *= _smooth(-3.21, -5.82, u)*_smooth(-11.42, -10.13, u)
    fringe *= np.clip(.72+.39*grains-.24*fleck+.4*tuft,.17,1.)
    # Irregular patches of displaced ash curl round the fuel-side post.
    drift = v+2.57+.25*np.sin(2.6*u)+.135*grains
    ash = _bell(u+3.99+.173*chip, .714)*_bell(drift, .273+.084*tuft)
    ash += .51*_bell(u+3.62, .326)*_bell(v+1.332+.09*grains, .461)
    ash *= np.clip(.87+.45*grains+.41*fleck+.23*grit,.12,1.)
    crumbs = _bell(abs(cross)-width-.17*chip, .19+.061*tuft)
    chalk = np.clip(.36*crumbs+.24*grit+.25*grains+.33*fleck, 0., .75)*edge
    # Keep the ledges, threshold and roadside grade as authored.
    bare = step*_smooth(2.19, 3.61, side)*_smooth(-3.84, -4.78, u)
    bare *= _smooth(1.24, .66, abs(v))
    dz = bare*np.clip(.0046*chalk-.0081*pressed+.0026*grains, -.008, .004)
    return pressed, ash, chalk, fringe, dz


def earth(surface, pressed, ash, chalk):
    """Wear darkens compacted soil. Fine ash dulls the exposed grains."""
    soil = _tint(surface[:, :3], (.314,.261,.174), .74*chalk)
    soil = _tint(soil, (.059,.036,.019), .68*pressed)
    soil = _tint(soil, (.144,.135,.119), .82*ash)
    sheen = surface[:, 3]+.014*pressed-.007*ash
    rough = surface[:, 4]-.136*pressed+.068*ash+.03*chalk
    return np.column_stack((soil, sheen, rough.clip(.47,.938)))


def lane(surface, station, side, x, y, v, chip):
    """Weather the old wheel lips at the turn, retaining their exact grade."""
    from holding_loam import wheels
    # Use the same centre and gauge as Routed._road.
    clump = _noise((.8*x+.6*y)/1.26, (-.6*x+.8*y)/1.26, 1)
    wander = .088*np.sin(.63*station)+.039*np.sin(1.53*station)+.021*clump
    track = side-wander
    gap = abs(track)-.75-.019*np.sin(.33*station-1.3)
    weight = _smooth(1.31, 1.03, abs(track))*_smooth(9.35, 6.77, abs(v))
    active = np.flatnonzero(weight > .0)
    packed, lip, hoof, grain, _, smear, spill = wheels(
        track[active], gap[active], station[active], chip[active], weight[active]).T
    # Dry slumps fill the track intermittently. Preserve long drags between.
    pigment = surface[active]
    dust = np.clip(.41*lip+.64*spill-.39*smear, .0, .73)
    moist = np.clip(.29*packed+.53*smear+.19*hoof-.45*spill, .0, .78)
    soil = _tint(pigment[:, :3], (.331,.259,.168), dust)
    soil = _tint(soil, (.052,.034,.014), moist)
    pigment[:, :3] = soil*(1.+.084*grain[:,None])
    pigment[:, 3] += moist*.009
    pigment[:, 4] += -.105*moist+.055*dust
    surface[active] = pigment


def sweepings(s):
    """Split bark and burnt fragments in the lee of the fuel-side ledge."""
    from holding_oven_parts import BARK, CHAR, STONE
    rng = np.random.default_rng(28417)
    # A broad sweep out of the entrance thins where feet cross it. Short
    # pieces of wood and new splinters lie nearer the stacked firewood.
    u, v = rng.normal([-3.96, -2.56], [.42, .181], (233, 2)).T
    v -= .25*np.sin(2.6*u)
    a, b = rng.normal([-3.61, -1.38], [.152, .391], (74, 2)).T
    x, y = np.r_[u, a], np.r_[v, b]
    safe = (x < -3.3) & (y > -3.27) & (y < -.51)
    x, y = x[safe], y[safe]
    forms = ((CHAR, "Cold sweepings", (.038,.030,.022)),
             (BARK, "Split fuel", (.175,.101,.047)),
             (STONE, "Tread chalk", (.255,.204,.143)))
    k = rng.choice([0, 1], len(x), p=[.72, .28])
    # Small broken pieces at the trodden edges. Leave most of the
    # standing room open, especially in the loading corridor.
    a = rng.uniform(-10.6, -3.46, 73)
    b = rng.choice([-1., 1.], len(a))*rng.uniform(1.36,2.57,len(a))
    group = np.repeat(np.arange(len(a)), rng.integers(2, 6, len(a)))
    x = np.r_[x, a[group]+rng.normal(0.,.099,len(group))]
    y = np.r_[y, b[group]+rng.normal(0.,.104,len(group))]
    k = np.r_[k, np.full(len(group), 2)]

    # Convex radial sections with a straighter, split face on one side.
    n, m = len(k), 10
    turn = rng.uniform(0., 2.*np.pi, (n,1))
    c, d = np.cos(turn), np.sin(turn)
    phase = (np.arange(m)+rng.uniform(-.203, .203, (n,m)))*2.*np.pi/m
    size = .007+rng.random((n,1))**2*np.choose(k,[.029,.068,.024])[:,None]
    radius = size*rng.uniform(.784,1.13,(n,m))
    wide = np.choose(k,[.63,.206,.751])[:,None]*rng.uniform(.66,1.17,(n,1))
    u, v = radius*np.cos(phase), radius*np.sin(phase)*wide
    trim = .702*size*wide
    ratio = trim/np.maximum(trim, v)
    u, v = u*ratio, v*ratio
    scale = np.array([.771,1.,.854,.553])[:,None]
    xx = x[:,None,None]+scale*(c*u-d*v)[:,None]
    yy = y[:,None,None]+scale*(d*u+c*v)[:,None]
    depth = (size*wide*rng.uniform(.36,.79,(n,1))).clip(.0021,.016)
    lift = np.array([-.78,.089,.571,.891])[:,None]+rng.uniform(-.133,.133,(n,4,m))
    lift += np.sin(phase)[:,None]*scale*rng.uniform(-.16,.16,(n,1,1))
    bed = s.ground.height(xx+s.origin[0], yy+s.origin[1])-s.origin[2]
    xyz = np.stack((xx, yy, bed+depth[:,None]*lift), axis=3)

    # Ash clings to some upper surfaces. Leave a broken dark core and
    # a cleaner edge on split wood. Orient the wood fibres along the chip.
    for index, (family, name, colour) in enumerate(forms):
        g = s.group(name, family)
        for i in np.flatnonzero(k==index):
            rgb = np.array(colour)*rng.uniform(.64,1.19)
            tint = rgb*(.91+.12*lift[i]+rng.uniform(-.135,.135,(4,m)))[...,None]
            if family == CHAR:
                dust = np.clip(.89*lift[i]+rng.uniform(-.49,.52,(4,m)), .0, 1.)
                tint += (np.array([.278,.253,.215])-rgb)*dust[...,None]*rng.random()
            uv = None
            if family == BARK:
                axis = np.array([[-d[i,0], c[i,0]], [c[i,0], d[i,0]], [.19,.16]])
                uv = xyz[i]@axis
            g.grid(xyz[i], tint, .014, .806, around=True, caps=True,
                   cap_material=family, uv=uv)
