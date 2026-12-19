"""Final wear across the West Row. Measurements in metres, pigments in linear RGB.

Use the same centre lines as the road cuts. Apply after the field, oven and
approach edits so no earlier material survives beneath a later building.
"""
import numpy as np

import holding_cart_path as cart_path

from holding_ground import (BARN, HOUSES, Ground, _bell, _box, _noise, _smooth,
                            _streak, _strip, axle, yard_track)


def wheels(cross, gap, along, clod, worn):
    """Interrupted wheel beds, their thrown-up edges and irregular central prints."""
    grain = _streak(cross*12., along*1.45, 61)
    fines = _streak(cross*19.+.35*grain, along*4.7, 48)
    fill = _smooth(-.6,.71,_streak(cross*2.21,along*.74,57)+.25*clod)
    pressure = (.96-.67*fill)*worn
    cut = _bell(gap-.036*grain-.022*fines,.117+.041*grain+.026*clod)
    scrape = _bell(gap+.02*clod,.208+.013*fines)
    lip = _bell(abs(gap+.039*grain)-.172,.084+.021*fines)
    # Vary length, alignment and loss of each impression independently.
    # These are scuffs in an older track, not a diagram of one animal's gait.
    cycle = along/.68+.074*clod+.15*_streak(.06*along,.82*along,81)
    step = np.floor(cycle+.5)
    offset = .121*np.where(step % 2.,1.,-1.)+.073*_streak(1.72*step,.2,37)
    offset += .134*_streak(along*.52,.29,62)
    depth = _smooth(-.74,.77,_streak(step*2.72,.93,95)+.36*clod)
    hoof = _bell(cross-offset,.079)*_bell(cycle-step,.134)*depth*worn
    packed = np.minimum(1.,(.69*cut+.33*scrape)*pressure+.91*hoof)
    # A flake of the shoulder can slide into the bed below it. Allow
    # each edge to fail independently, with shorter nicks in the rim.
    crack = _streak(cross*6.14+.38*grain, along*6.18+.51*clod, 145)
    breach = _streak(cross*2.73, along*1.06+.29*clod, 94)
    loose = _smooth(-.51, .67, breach+.71*crack+.33*fines)
    track = gap+.036*grain+.032*crack+.024*fines
    shoulder = _bell(abs(track)-.165, .087+.017*fines)
    pressed = _bell(track, .091+.019*clod+.018*grain)
    transfer = (shoulder*(.006-.016*loose)+pressed*(.014*loose-.0063))
    # Water lingers in narrower patches along a compressed groove. Chips
    # and dry soil fall into some sections and interrupt the darker line.
    pond = _streak(cross*4.56, along*2.12, 73)
    stain = _smooth(-.62, .62, pond+.58*clod+.46*fines+.54*crack)
    smear = (.86*pressed+.4*shoulder+.31*hoof)*stain
    spill = (.74*shoulder+.71*pressed)*loose
    return np.column_stack((packed,lip*pressure,hoof,grain*worn,
                            transfer*worn,smear*worn,spill*worn))


def finish(g):
    """Keep the sills, the cart, the field and the hard gate datum fixed."""
    ids = np.flatnonzero((g.xyz[:,0]>-24.) & (g.xyz[:,0]<9.) &
                         (g.xyz[:,1]>-18.) & (g.xyz[:,1]<41.))
    x,y = g.xyz[ids,:2].astype(float).T
    base = g.surface[ids].astype(float)
    bare = 1.-g.sward[ids]
    edge = np.minimum(_strip(x+7.5,14.,16.5),_strip(y-11.5,25.,29.5))
    feet = np.minimum.reduce([_box(x,y,spec) for spec in (*HOUSES,BARN)])
    work = edge*bare*_smooth(.05,.33,feet)
    hummock = _noise(x,y,1.37,7)
    crumb = _noise(x+.048*hummock,y,.116,83)
    clod = _noise(x,y+.039*crumb,.247,92)
    marl = _noise(x+.18*clod,y+.083*hummock,.76,126)
    t = x-Ground.lane_x(y)
    track,gap = axle(t,y,hummock)
    road = _strip(track,1.27,1.89)*_smooth(-5.,2.4,y)
    wear = wheels(track,gap,y,clod,road)
    yard = np.zeros_like(x)
    for offset in (-20.,0.,20.):
        path = yard_track(x,y,offset,hummock)
        reach = _smooth(-21.,-15.9,x)*_smooth(2.31,.72,x)
        lane = _strip(path,1.16,1.81)*reach
        other = wheels(path,abs(path)-.75,x+.73*offset,clod,lane)
        take = other[:,0] > wear[:,0]
        wear[take] = other[take]
        yard = np.maximum(yard,_strip(path-.14*clod,1.24,2.85)*reach)
    # The cart can take either the existing through track or the short
    # turn out of its work patch. The latter follows the loaded wheel
    # contacts through both arcs, including the offset due to crossfall.
    apron = np.flatnonzero((x > -9.4) & (x < -1.25) & (y > -15.24) & (y < -8.71))
    station, across = cart_path.project(x[apron], y[apron])
    track, gap = cart_path.treads(g, station, across)
    along = _smooth(-.49, .02, station)*_smooth(.89, -.17, station-cart_path.LENGTH)
    branch = _strip(track, 1.06, 1.43)*along
    cue = wheels(track, gap, station, clod[apron], branch)
    # A narrow stripe can vanish between adjacent 25 cm samples. Let
    # the older, broader tread survive below the broken sharper pass.
    firm = _smooth(-.54, .55, _streak(track*2.32, station*1.13, 52)+.52*clod[apron])
    cue[:,0] = .59*cue[:,0]+(.14+.29*firm)*branch*_bell(gap, .169)
    cue[:,5] *= .74
    select = cue[:,0] > wear[apron,0]
    wear[apron[select]] = cue[select]
    yard[apron] = np.maximum(yard[apron], branch)
    packed,lip,hoof,streak,transfer,smear,spill = wear.T
    # At the drip line splash cuts through the loose chalk. Behind the
    # sill, a narrower dry strip has a different colour from the open yard.
    drip = np.zeros_like(x)
    foot = np.zeros_like(x)
    for lo,hi,s,n,_,door in (*HOUSES,BARN):
        along = _smooth(lo-.36,lo+.41,x)*_smooth(hi+.36,hi-.41,x)
        drip = np.maximum(drip,_bell(np.minimum(abs(y-s+.49),abs(y-n-.49))+
                                     .054*clod,.136)*along)
        for threshold,sign in ((s,-1.),(n,1.)) if s==BARN[2] else ((s,-1.),):
            d = (y-threshold)*sign
            foot = np.maximum(foot,_bell(x-door+.11*clod+.17*hummock,.46+.16*marl)*
                              _smooth(-.27,.23,d)*_smooth(4.41,1.9,d))
    bank = _bell(t-1.79+.072*hummock,.34)*_smooth(-6.,3.,y)
    wet = _smooth(-.31,.88,.61*marl+.53*clod+.42*hummock+.25*crumb)
    trough = np.maximum.reduce((packed,.48*foot,.64*bank,.69*drip))
    run = _smooth(.0, .77, .77*drip+.48*foot+.54*wet+.37*crumb+.26*clod)
    damp = .72*trough+.72*wet*(.23+.77*trough)+.16*hoof
    damp += .43*smear-.45*spill+.21*(run-.46)*np.maximum(foot,drip)
    damp = np.clip(damp, 0., 1.)
    # Churned loam, displaced pale grit and dry chalk. This is a material
    # response. The renderer evaluates all sky, bounce and specular terms.
    mix = np.maximum.reduce((.69*yard,.48*road,.79*foot,.77*drip,.56*bank))
    mix = np.maximum(mix,.31*_smooth(2.74,.02,feet))
    mineral = _smooth(.13,.85,.67*marl+.36*clod+.43*crumb+.32*streak)
    tone = np.array([.155,.093,.049]) + mineral[:,None]*[.187,.18,.147]
    rgb = base[:,:3]
    colour = rgb+(tone-rgb)*mix[:,None]
    dusty = np.maximum(.0, .51*lip+.47*spill-.39*smear)
    colour += (np.array([.365,.296,.212])-colour)*dusty[:,None]
    colour += (np.array([.048,.027,.014])-colour)*damp[:,None]
    gain = 1.+.123*clod+.156*crumb+.076*streak+.064*hummock
    base[:,:3] += (colour*gain[:,None]-rgb)*work[:,None]
    base[:,3] += work*damp*(.033-base[:,3])
    roughness = .77+.059*clod+.06*crumb-.41*damp-.028*packed
    base[:,4] += work*(np.clip(roughness,.31,.94)-base[:,4])
    g.surface[ids] = base

    # Only displace the fine, fully sampled part of the throughway. Existing
    # solids, wheel contacts and all door and gate thresholds keep their seats.
    clear = _smooth(3.1,3.9,y)*_smooth(16.8,15.7,y)
    clear *= _smooth(-16.4,-14.8,x)*_smooth(5.8,5.1,x)
    clear *= np.maximum(_smooth(.45,1.16,x),_strip(y-9.7,.94,1.28))
    clear *= _smooth(.11,.65,abs(x))
    relief = (.0048*lip-.007*packed-.005*hoof+.004*clod+.0027*crumb)
    # Leave the entire opening arc and the planted edges untouched.
    bare_track = (g._cover[ids] == 0.)*np.maximum(
        _smooth(.59, 1.29, x), _smooth(-2.03, -2.84, x))
    relief += transfer*bare_track
    dz = work*clear*np.clip(relief,-.011,.007)
    g.xyz[ids,2] += dz
    if hasattr(g, "south"):
        import holding_churchyard_tread
        holding_churchyard_tread.wear(g)
    return ids, packed*work, damp*work, dz
