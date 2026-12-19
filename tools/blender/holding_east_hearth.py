"""Cold E1 hearth with a low, wide cooking vessel and the remains of a fire."""
import numpy as np

from holding_build_parts import X,Y,Z,noise,ramp,mix,colour,rod
from holding_church_parts import triple,octants
from holding_craft_maps import CLAY,CHAR
from holding_oven_parts import blocks
from holding_yard_surface import STONE,EARTH

CENTRE=np.array([2.128,-.26,.0])


def vessel(h,base):
    """A low cooking form with a flat foot and an inset seat inside its lip."""
    g=h.craft("Low cooking vessel",CLAY)
    rz=np.array([(.037,.0),(.088,.0),(.104,.0005),(.112,.001),(.117,.004),
                 (.124,.008),(.132,.014),(.141,.023),(.149,.035),(.154,.047),
                 (.156,.056),(.157,.063),(.156,.072),(.154,.078),(.154,.081),
                 (.156,.084),(.161,.086),(.166,.087),(.169,.089),(.17,.093),
                 (.17,.098),(.168,.102),(.165,.103),(.163,.103),(.161,.10),
                 (.159,.097),(.155,.095),(.149,.092),(.147,.092),(.145,.09),
                 (.144,.085),(.144,.081),(.146,.073),(.147,.061),(.144,.052),
                 (.142,.043),(.137,.036),(.132,.028),(.123,.02),(.114,.014),
                 (.109,.012),(.097,.011),(.067,.011),(.039,.011)])
    angle=np.arange(127)[None,:]*(2.*np.pi/127.)
    r,z=rz.T[:,:,None]
    uneven=noise(r*43.+np.cos(angle)*4.71,z*37.+np.sin(angle)*3.11,837)
    pitted=noise(np.cos(angle)*31.37+z*77.,np.sin(angle)*24.+r*71.4,633)
    warp=.00174*np.sin(3.*angle)+.00107*np.cos(5.*angle)+.00064*uneven
    r=r+warp*ramp(z,-.008,.079)+.00019*pitted
    z=z+(.0019*np.sin(2.*angle+.419)+.00048*uneven)*ramp(z,.015,.103)
    mud=mix([.181,.093,.062],[.217,.143,.089],.542+.451*uneven)
    black=ramp(z+.027*uneven+.017*pitted,.092,.021)
    black[27:]*=.36
    tint=colour(mix(mud,[.032,.025,.019],black),.983+.126*pitted)
    xyz=base+triple(r*np.cos(angle),r*np.sin(angle),z)
    g.grid(xyz,tint,.019,.773,around=True,caps=True)


def stones(h):
    stone=h.craft("Fire reddened slabs",STONE)
    earth=h.craft("Hearth bedding",EARTH)
    p=CENTRE-.043*Z
    rod(earth,p-.723*X,p+.716*X,1.142,.101,[.114,.064,.037],Y,.828)
    cols=((-.731,-.421,-.039,.342,.693),
          (-.746,-.349,.151,.427,.742),
          (-.668,-.213,.086,.309,.722))
    ys=(-.554,-.131,.224,.554)
    cells=[]
    for i,edges in enumerate(cols):
        lo,hi=ys[i:i+2]
        for l,r in zip(edges,edges[1:]):
            p=CENTRE+.5*(l+r)*X+.5*(lo+hi)*Y+Z*h.rng.uniform(-.019,-.013)
            direction=.5*(r-l)*X+h.rng.uniform(-.017,.016)*Y
            side=.496*(hi-lo)*Y+h.rng.uniform(-.027,.037)*X
            cells.append((p,direction,side,.036*Z))
    centres=np.array(cells)[:,0]-CENTRE
    burnt=ramp(np.linalg.norm(centres,axis=1),.805,.316)
    dye=mix([.269,.154,.089],[.074,.052,.039],burnt)
    blocks(h,stone,cells,dye,.218)
    h.block(CENTRE-.773*X-.633*Y,CENTRE+.784*X+.631*Y)


def coals(h):
    g=h.craft("Spent embers",CHAR)
    rng=h.rng
    # Ash has been swept clear of the vessel on the north-west stones.
    t=np.linspace(.012,1.,31)[:,None]
    a=np.arange(89)[None,:]*(2.*np.pi/89.)
    r=t*(.44+.051*np.cos(3.*a+.6)+.035*np.sin(6.*a))
    x=r*np.cos(a)
    y=.837*r*np.sin(a)
    clinker=noise(x*57.,y*59.,888)
    dust=noise(x*11.73,y*10.65,434)
    z=.04+.009*clinker+.013*dust-.043*t**3
    tint=mix([.067,.049,.031],[.176,.158,.137],.532+.436*dust+.141*clinker)
    centre=CENTRE+.168*X-.086*Y
    # The rim climbs from below slab level to the top, then closes
    # inward across the ash towards a narrow central fan.
    xyz=centre+triple(x,y,z)
    lower=xyz[-1].copy()
    lower[:,2]=-.017
    xyz=np.concatenate([lower[None],xyz[::-1]])
    dye=np.concatenate([tint[-1:],tint[::-1]])
    g.grid(xyz,dye,.006,.928,around=True,caps=True,uv=xyz[...,:2]+xyz[...,2:]*[.327,.791])
    cells=[]
    for _ in range(123):
        a=rng.uniform(0.,2.*np.pi)
        r=rng.uniform(.021,.337)
        p=centre+r*(X*np.cos(a)+Y*.718*np.sin(a))
        c=noise((p[0]-centre[0])*11.73,(p[1]-centre[1])*10.65,434)
        p[2]=.032+.013*c-.026*(r/.33)**3
        u=X*np.cos(a)+Y*np.sin(a)
        cells.append((p,u*rng.uniform(.011,.041),np.cross(Z,u)*rng.uniform(.009,.023),
                      Z*rng.uniform(.012,.029)))
    shades=mix([.043,.032,.023],[.196,.175,.139],rng.uniform(-.03,.831,len(cells)))
    blocks(h,g,cells,shades,thin=True)
    for i in range(4):
        x=.289+i*.064
        p=CENTRE+x*X-.364*Y+.047*Z
        q=CENTRE+(x-.107)*X+Y*(.054+i*.051)+.052*Z
        axis=q-p
        side=np.cross(Z,axis)
        side/=np.linalg.norm(side)
        roll=octants(.38)
        t=np.linspace(0.,1.,23)[:,None]
        size=(1.-.31*t+.084*np.cos(17.*t+i))*.032
        xyz=(p+t[...,None]*axis+size[...,None]*(side*roll[:,:1]+Z*.727*roll[:,1:]))
        dye=mix([.038,.031,.023],[.177,.112,.053],
                ramp(t+.009*roll[None,:,0],.637,.911))
        g.grid(xyz,colour(dye,1.+.223*np.cos(23.*t+i)),.007,.873,around=True,caps=True)


def hearth(h):
    stones(h)
    coals(h)
    vessel(h,CENTRE-.207*X+.118*Y+.018*Z)
