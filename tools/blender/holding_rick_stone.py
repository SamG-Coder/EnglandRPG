"""Chalk seat for a circular crop store. The lowest stones follow the bank."""
import numpy as np

from aperture_craft import TAU, colour, cos, noise, ramp, sin
from holding_build_parts import X, Y, Z


def chalk(g,centre,axis,extent,height,key,tint,sides,bow=False):
    """Vary the bedding, broken edges and weathered outer shoulder."""
    dx,dy,dz=extent
    a=TAU*np.arange(sides)/sides
    if sides>=32:
        t=np.array([-.996,-.955,-.882,-.76,-.604,-.35,-.02,.293,
                    .577,.744,.839,.917,.968,.998])[:,None]
    elif sides>=19:
        t=np.array([-.973,-.837,-.615,-.358,.073,.403,.687,.86,.97])[:,None]
    else:
        t=np.array([-.946,-.691,-.276,.262,.723,.944])[:,None]
    # Fractures interrupt the original oval, preferentially eating into one
    # shoulder. Broad, worn corners remain attached to a flatter inner face.
    u,v=cos(a),sin(a)
    m=3.423+1.063*sin(3.71*key)+.238*bow
    profile=(abs(u)**m+abs(v)**m)**(-1./m)
    nick=ramp(cos(a+1.74*key)+.157*sin(4.*a+key),.59,1.16)
    k=noise(3.5*u+1.61*t,4.11*v+2.81*t,47+key)
    grit=noise(8.7*u+3.27*t,7.32*v+3.85*t,91+key)
    broad=1.+.083*sin(3.*a+key)+.056*cos(5.*a-key)
    slope=1.+.085*sin(1.94*key)*t
    r=profile*broad*(1.-abs(t)**3.19)**.296
    r*=slope*(1.-.28*nick*(.628+.352*t)+.092*k+.055*grit)
    # A second fracture takes a wedge out of one exposed arris.
    edge=ramp(cos(a+.59*sin(key*5.11))+.199*v*sin(key),.715,.988)
    crack=ramp(t+.181*sin(a*2.+key)+.19*k,.021,.843)*edge
    r*=1.-.267*crack
    tangent=np.cross(Z,axis)
    h=t+.148*sin(a*2.+key)*r+.072*u+.081*v*sin(key)
    h+=.072*k+.043*grit-.081*nick-.092*crack
    s=dx*r*u
    across=dy*r*v
    if bow:
        across*=1.+.909*s
        s-=.611*across**2
    p=centre+s[...,None]*axis+across[...,None]*tangent+dz*h[...,None]*Z
    # Follow the ground around the whole stone. Chalk close to damp soil is
    # darker, warmer and less powdery than the worn edge at the upper face.
    grade=height(*p[:,:,:2].transpose(2,0,1))
    patch=noise(7.5*p[:,:,0]+8.*p[:,:,2],9.7*p[:,:,1],key+721)
    wet=1.-ramp(p[:,:,2]-grade+.031*patch,-.012,.139)
    value=(1.-.47*wet)*(.976+.107*k+.096*grit+.11*patch-.101*nick+.118*crack)
    stain=np.array([1.,.899,.794])**wet[...,None]
    g.grid(p,colour(tint,value)*stain,.018,.893-.119*wet+.021*grit,
           around=True,caps=True)


def scree(g,height):
    """Work small broken spalls into the foot of the stand."""
    rng=np.random.default_rng(1923)
    for i in range(29):
        a=rng.uniform(.0,TAU)
        r=rng.uniform(.738,.792)
        for j in range(rng.integers(2,5)):
            angle=a+rng.uniform(-.117,.117)
            axis=cos(angle)*X+sin(angle)*Y
            p=axis*(r+rng.uniform(-.016,.07))
            w=rng.uniform(.0061,.0221)
            p+=Z*(height(*p[:2])+w*.119)
            tint=np.array([.442,.371,.288])*rng.uniform(.71,1.07)
            chalk(g,p,axis,(w*1.11,w*1.42,w*.617),height,i*4+j+245,tint,11)
