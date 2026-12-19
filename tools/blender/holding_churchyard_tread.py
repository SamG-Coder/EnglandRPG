"""Tread and scattered grit on the two existing approaches to St Martin's.

Walkers cross the banks on foot. There are no additional roads or barriers.
The paths, their exact wear and the degree of dryness are staging choices.
"""
import numpy as np

from holding_routes import YARD, _bell, _noise, _smooth, _tint


def walks(g):
    # Leave more width for people by the larger door. Both entrances take
    # traffic at the gate and the sill. The north approach is used less.
    yield g.south, YARD[0], .57, 1.
    yield g.north, YARD[4], .42, .69


def wear(g):
    """Darken pressed soil and show a broken, chalkier edge. No grade change."""
    xy = g.xyz[:,:2]
    for walk, gate, width, amount in walks(g):
        a, b = walk.xy.min(0)-1.82, walk.xy.max(0)+1.82
        ids = np.flatnonzero(((xy >= a) & (xy <= b)).all(1))
        x, y = xy[ids].astype(float).T
        s, d, _ = walk.project(x, y)
        dirt = 1.-g.sward[ids]
        # Let the road's wheel grooves hold their course at the turn.
        reach = _smooth(1.46, 2.29, s) if walk is g.south else _smooth(.0, 1.46, s)
        reach *= _smooth(.31, .83, walk.length-s)
        across = _noise(.38*s, .068*s, 205)
        ridge = _noise(1.9*s, 3.31*d, 208)
        fleck = _noise(4.12*s+.17*ridge, 5.28*d, 201)
        drift = _noise(.95*s+.083*ridge, 1.63*d, 204)
        gate_foot = _bell(np.hypot(x-gate[0],y-gate[1]), 1.89)
        door = _bell(walk.length-s-1.34, 1.26)
        stop = np.maximum(gate_foot,door)
        # The pressure broadens where people turn aside, narrowing again
        # under the arch. Irregular thin smears survive on one side or both.
        centre = d-.109*across-.047*ridge-.041*fleck
        w = width*(.55+.12*drift+.083*ridge)+.116*stop
        press = _bell(centre, w)
        dry = _smooth(-.42, .77, .74*drift+.49*ridge+.32*fleck)
        track = np.clip((.69*press+.31*stop)*(.91-.53*dry+.22*fleck), .0, 1.)
        grit = _smooth(-.38, .64, ridge+.72*fleck+.39*drift)
        lip = _bell(abs(centre)-.81*width-.071*ridge, .146+.052*grit)
        scuff = _smooth(-.42, .71, .83*fleck+.61*drift+.23*across)
        light = np.clip((.53*lip+.37*dry)*grit, .0, .75)
        moisture = np.clip(track+.29*scuff-.22*light, .0, .85)
        weight = amount*dirt*reach*_smooth(width+.52,width+.08,abs(d))
        base = g.surface[ids]
        earth = _tint(base[:,:3], (.341,.273,.194), light)
        earth = _tint(earth, (.076,.046,.026), moisture)
        earth *= (1.+.113*ridge+.091*fleck+.047*drift)[:,None]
        sheen = base[:,3]+.016*moisture
        rough = np.clip(base[:,4]+.061*light-.196*moisture, .431, .92)
        g.surface[ids] = _tint(base, np.column_stack((earth,sheen,rough)), weight)


def positions(g, rng, walk, gate, width):
    """Little groups collect where a narrow walk broadens at either end."""
    s, _, _ = walk.project(*gate)
    count = int(walk.length*1.63)
    run = np.r_[rng.uniform(2.16,walk.length-1.48,count),
                rng.uniform(s-1.47,s+1.44,19), walk.length-rng.uniform(1.47,4.23,14)]
    parent = np.repeat(np.arange(len(run)), rng.integers(2,6,len(run)))
    run = run[parent]+rng.normal(.0,.125,len(parent))
    x, y, _ = walk.at(run)
    dx, dy = (np.interp(run,walk.station,f) for f in walk.tangent.T)
    shoulder = rng.choice([-1.,1.],count+33)*rng.uniform(.62,1.19,count+33)*width
    d = shoulder[parent]+rng.normal(.0,.057,len(parent))
    x, y = x-d*dy, y+d*dx
    valid = (g.cover(x,y) < .44) & (walk.length-run > 1.22) & (abs(d) > .12)
    # Keep the gate timbers clear and avoid the stone packing around them.
    valid &= (np.hypot(x-gate[0], y-gate[1]) > 1.01) | (abs(d)<.598)
    return x[valid], y[valid], np.arctan2(dy[valid],dx[valid])


def chips(g):
    """Small sheared fragments in the packed edge. Local coordinates in metres."""
    from holding_yard_surface import STONE, EARTH, YardGroup
    rng = np.random.default_rng(176215)
    group = YardGroup("Churchyard | Dispersed path grit", STONE)
    for walk, gate, width, _ in walks(g):
        x, y, heading = positions(g,rng,walk,gate,width)
        n, sides = len(x), 11
        angle = (heading+rng.normal(0., .741, n))[:,None]
        c, s = np.cos(angle), np.sin(angle)
        radius = .008+.032*rng.random((n,1))**1.66
        phase = np.arange(sides)+rng.uniform(-.229,.229,(n,sides))
        phase *= np.pi*2./sides
        size = radius*rng.uniform(.738,1.156,phase.shape)
        u, v = size*np.cos(phase), size*np.sin(phase)*rng.uniform(.46,.92,(n,1))
        limit = radius*rng.uniform(.486,.812,(n,1))
        cut = limit/np.maximum(limit,u-.23*v)
        u, v = u*cut, v*cut
        # The cut end is a steeper fracture plane than the rounded back.
        reach = np.array([.74,1.,.89,.544])[:,None]
        xx = x[:,None,None]+reach*(c*u-s*v)[:,None]
        yy = y[:,None,None]+reach*(s*u+c*v)[:,None]
        thick = radius*rng.uniform(.211,.477,(n,1))
        lift = np.array([-.79,.078,.61,.81])[:,None]+.167*np.cos(phase)[:,None]*reach
        lift += rng.uniform(-.093,.093,lift.shape)
        xyz = np.stack((xx, yy, g.height(xx,yy)+thick[:,None]*lift),axis=3)
        for i in range(n):
            mineral = rng.random() < .71
            family = STONE if mineral else EARTH
            base = np.array([.299,.253,.187] if mineral else [.132,.09,.049])
            tint = rng.uniform(.683,1.25)*(.88+.17*lift[i])
            pigment = base*(tint*rng.uniform(.84,1.16,tint.shape))[...,None]
            group.grid(xyz[i],pigment,.013,.794,around=True,caps=True,
                       material=family,cap_material=family)
    group.object()
