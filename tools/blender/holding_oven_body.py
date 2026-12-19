"""Raised baking surface and full hollow clay chamber on a packed stone bed."""
from math import pi
import numpy as np

from holding_oven_parts import (X,Y,Z,CHALK,DUST,GRIT,RED,BURN,STONE,EARTH,CLAY,CHAR,
                                colour,mix,noise,ramp,triple,octants,rod,cord,column,
                                sheet,blocks,rubble,lengths,loose_stones)

CENTRE=1.193
BED=.512
OPEN=.645
O=X*CENTRE+Z*BED


def platform(s):
    base=s.group("Oven bedding",EARTH)
    rod(base,-.742*X+Z*.116,2.497*X+Z*.116,2.974,.589,DUST,Y,.163)
    for side in (-1,1):
        u=Y*side*1.434
        rubble(s,u-X*.749,u+X*2.526,.32,.414,hue=GRIT,spacing=.327,collision=False)
    rubble(s,-.654*X-Y*1.567,-.654*X+Y*1.567,.34,.413,hue=CHALK*.824,
           spacing=.317,collision=False)
    s.block((-.846,-1.624),(2.596,1.624))
    g=s.group("Flat bedding stones",STONE)
    # Broad, heat-discoloured slabs meet the hard fired-clay baking floor.
    cells=[]
    rows=np.linspace(-1.585,1.585,12)
    for v,w in zip(rows,rows[1:]):
        for x,l in lengths(s,-.837,2.562,.391):
            p=np.array([x,.5*(v+w),.436])
            cells.append((p,.494*l*X,.497*(w-v)*Y,.05*Z))
    x,y,_=np.asarray(cells)[:,0,:].T
    scorch=ramp(x,.01,-.611)*ramp(abs(y),1.314,.392)
    colourway=mix(CHALK*.796,[.264,.104,.059],scorch*.926)
    blocks(s,g,cells,colourway,thin=True)
    # Keep the floor under the visible shell, continuous from the lip to
    # the back. A drawn peel has a clear approach at constant height.
    clay=s.group("Fired baking floor",CLAY)
    column(clay,O,[(-.094,1.281),(-.069,1.326),(-.018,1.324),(-.004,1.291),(.0,1.279)],
           RED*.434,144,rough=.91)
    rod(clay,-.815*X+Z*(BED-.032),.238*X+Z*(BED-.032),1.312,.065,RED*.533,Y,.177)
    # Close the small terminating ring at the rear against the base.
    rod(clay,2.217*X+Z*BED,2.486*X+Z*BED,.147,.147,RED*.363,Y,.61)
    # Worn footway in front of the baking shelf. The earth remains exposed
    # outside this small, particularly hard-worked patch.
    cells=[]
    for v in np.arange(-1.371,1.129,.31):
        for x,l in lengths(s,-2.337,-.697,.481):
            p=X*x+Y*(v+.155)+Z*s.rng.uniform(-.018,-.012)
            cells.append((p,.493*l*X,.152*Y,.032*Z))
    blocks(s,g,cells,GRIT*.773,thin=True)


def vault(progress,angle,d):
    """Prow to back wall. The crown is conserved across all shell layers."""
    rx,ry,height=1.281-.214*d,1.322-.209*d,1.203-.223*d
    start=np.arcsin(OPEN/ry)
    t=start+progress*(pi-.013-start)
    x=-rx*np.cos(t)
    y=ry*np.sin(t)*np.cos(angle)
    z=height*np.sin(t)*np.sin(angle)
    p=O+triple(x,y,z)
    wide=noise(p[...,0]*2.112,p[...,1]*2.031+z*2.363,851)
    small=noise(p[...,0]*11.08+z*8.563,p[...,1]*13.,55)
    ripple=(.017*wide+.006*small)*ramp(progress,.0,.061)*ramp(progress,1.,.911)
    return p+(p-O)*ripple[...,None]


def chamber(s):
    g=s.group("Clay dome",CLAY)
    t=np.linspace(0.,1.,157)[None,:,None]
    angle=np.linspace(0.,pi,131)[None,None,:]
    d=np.array([0.,.057,.461,.894,.974,1.])[:,None,None]
    points=vault(t,angle,d)
    x,y,z=points.transpose((3,0,1,2))
    patch=noise(6.671*y+2.15*x,z*4.8,56)
    grit=noise(20.73*y+17.2*x,27.37*z,19)
    heat=ramp(x+.18*patch,.987,.231)*ramp(abs(y)+.124*grit,1.065,.243)
    crown=ramp(z+.143*patch+.082*grit,1.281,1.561)
    tone=1.018+.133*patch+.091*grit-.146*crown
    smoke=np.clip(.731*heat+.924*d,0.,1.)
    pigment=mix([.352,.188,.099],[.168,.114,.086],.314+.235*patch+.384*crown)
    dye=colour(mix(pigment,BURN,smoke),tone)
    # Horizontal wiping across the heat-smoothed face. Preserve the
    # coarse aggregate of the earth map on the bedding alone.
    sheet(g,points,dye,True,.009,.894,np.array([[.831,.062],[.564,.118],[.216,1.016]]))
    # Faint hairline shrinkage at different heights of the packed dome.
    g=s.group("Scorched checks",CHAR)
    rng=s.rng
    for _ in range(21):
        a=rng.uniform(.26,pi-.26)
        u=rng.uniform(.023,.546)
        n=int(rng.integers(11,24))
        t=np.linspace(0.,rng.uniform(.033,.107),n)
        b=a+t*rng.uniform(-1.1,1.1)+np.cumsum(rng.uniform(-.027,.027,n))
        path=vault(u+t,b,.0)
        path+=(path-O)*.0012
        radius=rng.uniform(.00186,.0048)*(.277+.769*np.sin(np.linspace(0.,pi,n)))
        cord(g,path,radius,RED*.268,7,Y if a<.827 else Z,.012,.928)


def throat(s):
    """A short, burned clay entrance projects through the open end of the dome."""
    clay=s.group("Clay throat",CLAY)
    a=np.linspace(0.,pi,109)[None,None,:]
    x=np.linspace(-.441,.457,56)[None,:,None]
    v=np.array([0.,.034,.143,.831,.951,1.])[:,None,None]
    scorch=noise(x*4.61,a*3.11,542)
    rough=noise(x*26.,a*9.17,71)
    y=(.806-.223*v+.006*rough)*np.cos(a)
    z=BED+(.751-.224*v+.013*scorch+.005*rough)*np.sin(a)
    burnt=np.clip(.476*v+.278*np.sin(a)+.293+.134*scorch,0.,.928)
    tint=colour(mix(RED,BURN,burnt),.949+.123*rough)
    sheet(clay,triple(x,y,z),tint,True,.017,.827)
    # The front course is made up of separately heated stones. This is a
    # low arch that can take a removable stop, with no external firebox.
    g=s.group("Oven mouth",STONE)
    for side in (-1.,1.):
        foot=Y*(.693*side)+Z*(BED-.024)
        rod(g,foot-.591*X,foot-.248*X,.249,.066,[.26,.131,.074],Y,.301)
    profile=octants(.149)
    joints=np.linspace(0.,pi,20)
    for l,r in zip(joints,joints[1:]):
        w=np.array([.012,.048,.112,.469,.876,.957,.993])[:,None]
        size=np.array([.883,.971,1.,.999,1.,.976,.904])[:,None]
        a=l+w*(r-l)
        x=-.424+.147*profile[None,:,0]*size
        dy=.691+.108*profile[None,:,1]*size
        dz=.624+.102*profile[None,:,1]*size
        face=triple(x,dy*np.cos(a),BED+dz*np.sin(a))
        rub=noise(13.*face[...,1],17.*face[...,2]+x,412)
        smoke=ramp(face[...,2]+.094*rub,.613,1.314)
        ash=ramp(dy,.727,.579)
        burnt=np.clip(.734*ash+.465*smoke+.149*rub,0.,1.)
        tint=mix([.376,.198,.126],BURN,burnt)
        g.grid(face,colour(tint,s.rng.uniform(.824,1.117)),.016,.797,around=True,caps=True)


def rake_out(s):
    """Residue of a firing, with the approach left free of upright fuel."""
    g=s.group("Cold ash",CHAR)
    rng=s.rng
    for centre,n,spread in (([.543,.462,BED],131,[.192,.097]),
                            ([.765,-.583,BED],87,[.238,.096]),
                            ([-.663,-.371,BED],66,[.062,.123])):
        offset=rng.normal(size=(n,2))
        sizes=rng.uniform([.009,.005,.005],[.037,.017,.018],(n,3))
        # Compact coals settle into the floor. Keep the lip scatter clear
        # of both edges and the interior scatter inside the chamber.
        reach=offset*spread
        if centre[0]<0.:
            reach=np.clip(reach,[-.106,-.166],[.14,.203])
        else:
            reach=np.clip(reach,[-.173,-.143],[.523,.14])
        pts=np.asarray(centre)+triple(*reach.T,.547*sizes[:,2])
        tone=mix([.061,.048,.039],[.291,.276,.241],rng.uniform(-.101,.814,n))
        loose_stones(s,g,pts,sizes,tone)


def oven(s):
    platform(s)
    chamber(s)
    throat(s)
    rake_out(s)
