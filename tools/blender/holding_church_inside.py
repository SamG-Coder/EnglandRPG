"""Fittings for a working parish church, all dimensions interpretive."""
from math import pi

import numpy as np

from aperture_craft import colour, noise, mix, ramp, ring
from holding_build_parts import rod, stick
from holding_church_parts import (X,Y,Z,OAK,DARK,RUST,DRESS,LIME,ASH,CARVE,TILES,
                                  OCHRE,courses,column,cord,oak,octants,triple)
from holding_church_envelope import (SOUTH,NORTH,CHORD,APSE_R,LATE_END,TOWER_W,TOWER_E)
from holding_church_roof import divisions, grid

BRONZE=np.array([.251,.166,.076])
WAX=np.array([.742,.561,.268])


def flags(f,x0,x1,y0,y1,z,sanctuary=False):
    """Worn paving, with lightly recessed joints over a continuous lime bed."""
    group=f.group("Floor beds","lime_mortar")
    stone=f.group("Flags","flagstone")
    mid=.5*(y0+y1)*Y+(z-.054)*Z
    rod(group,x0*X+mid,x1*X+mid,y1-y0,.108,LIME*.83,Y,.024)
    size=.293 if sanctuary else .402
    rows=grid(y0,y1,size)
    pieces=[]
    for a,b in zip(rows,rows[1:]):
        for x,w in divisions(f.rng,x0,x1,size*(1.114 if sanctuary else 1.432)):
            y=.5*(a+b)
            p=x*X+y*Y+(z-.014+f.rng.uniform(-.002,.002))*Z
            pieces.append((p,X*w*.496,Y*(b-a)*.492,Z*.019))
    p,a,b,c=np.stack(pieces).transpose((1,0,2))
    dirt=noise(p[:,0]*.94,p[:,1]*1.1,203)
    shift=f.rng.uniform(.037,.635,len(p))
    if sanctuary:
        colourway=mix(TILES,[.271,.118,.066],shift)
    else:
        colourway=mix([.328,.295,.241],[.214,.203,.185],shift)
    dye=colour(colourway,.937+.131*dirt)
    courses(stone,p,a,b,c,dye,f.rng,thin=True)


def floor(f):
    flags(f,-12.258,3.241,-7.073,3.821,.032)
    flags(f,-6.381,3.241,3.821,7.587,.032)
    flags(f,-13.624,-12.258,-1.026,1.026,.031)
    flags(f,3.241,CHORD if f.early else LATE_END-.741,-3.393,3.393,.055,True)
    if f.early:
        # Fan-shaped beds give the curved east limit a worked margin.
        g=f.group("Floor beds","lime_mortar")
        o=X*CHORD
        radius=APSE_R-.747
        column(g,o,[(-.102,radius),(.055,radius)],LIME*.83,144)
        p=[]
        for y0,y1 in zip(np.linspace(-radius,radius,25),np.linspace(-radius,radius,25)[1:]):
            y=(y0+y1)*.5
            xmax=np.sqrt(radius*radius-y*y)
            for x,w in divisions(f.rng,0.,xmax,.353):
                p.append((o+x*X+y*Y+Z*.041,X*w*.496,Y*(y1-y0)*.492,Z*.019))
        pts,a,b,c=np.stack(p).transpose((1,0,2))
        courses(f.group("Flags","flagstone"),pts,a,b,c,TILES,f.rng,thin=True)
    else:
        flags(f,3.241,9.527,3.777,7.528,.038)
    # Worn thresholds lie within the tested ground pad.
    for u,v in (SOUTH,NORTH):
        a,b=(-.901,.937) if v<0 else (-.761,.059)
        w=.748 if v<0 else .618
        flags(f,u-w,u+w,v+a,v+b,.031)
    if not f.early:
        flags(f,4.562,5.559,3.096,3.816,.055)
        flags(f,4.476,5.615,-4.211,-3.316,.045)
        flags(f,4.417,5.721,7.496,8.347,.044)


def font_bowl(g,p):
    """Carve an actual shallow cross into one face below a segmental arch."""
    profile=[(.152,.477),(.202,.472),(.226,.443),(.24,.405),(.267,.412),
             (.286,.417),(.304,.406),(.339,.397)]
    contour=[-.104,-.095,-.091,-.087,-.082,-.016,-.008,-.004,0.,
              .004,.008,.016,.082,.087,.091,.095,.104]
    profile.extend((.54+z,.394) for z in contour)
    profile.extend([(.866,.394),(.901,.416),(.921,.421),(.939,.408),(.953,.381),
                    (.956,.328),(.944,.302),(.927,.291),(.837,.285),(.792,.273),
                    (.741,.257),(.697,.227),(.655,.187),(.631,.142),(.616,.086),(.614,.031)])
    tangent=np.array([-.075,-.067,-.063,-.059,-.055,-.016,-.009,-.004,0.,
                      .004,.009,.016,.055,.059,.063,.067,.075])
    phi0=np.linspace(.218,2.*pi-.218,99)
    a=np.r_[tangent/.394,phi0][None,:]
    z,r=np.asarray(profile).T[:,:,None]
    dx=np.sin(a)*.394
    height=z-.54
    dist_v=np.hypot(dx,np.maximum(0.,abs(height)-.089))
    dist_h=np.hypot(np.maximum(0.,abs(dx)-.061),height)
    cut=ramp(np.minimum(dist_v,dist_h),.0089,0.)*(np.cos(a)>.87)*(r>.386)
    radius=r-.0067*cut
    xyz=p+triple(radius*np.cos(a),radius*np.sin(a),z)
    pigment=1.+.073*noise(xyz[...,0]*9.,xyz[...,2]*17.,71)-.173*cut
    g.grid(xyz,colour(DRESS,pigment),.017,.719,around=True,caps=True)


def nailhead(g,p,n,t,size,tint):
    """An irregular four-sided stone pyramid, low and chamfered at the tip."""
    shape=octants(.181)
    run=shape[:,:1]*t+shape[:,1:]*np.cross(n,t)
    depth=size*np.array([-.346,.125,.856,.961])[:,None,None]
    scale=size*np.array([.936,1.,.256,.147])[:,None,None]
    g.grid(p+run*scale+n*depth,tint,.023,.709,around=True,caps=True)


def cover(f,p):
    """Closed oak lid, strapped and held by a staple on the near side."""
    wood=f.group("Font lid","timber")
    iron=f.group("Font strap","iron")
    radius=.362
    edges=np.linspace(-radius+.008,radius-.008,9)
    shape=octants(.204)
    for a,b in zip(edges,edges[1:]):
        t=np.array([-1.,-.978,-.935,-.571,0.,.541,.935,.978,1.])[:,None]
        y=.5*(b+a)+.493*(b-a)*shape[None,:,0]
        extent=np.sqrt(radius*radius-y*y)
        x=t*extent
        z=.978+.024*shape[None,:,1]-.002*abs(t)+.004*np.sin(y*23.)
        wood.grid(p+triple(x,y,z),OAK*f.rng.uniform(.633,1.098),.021,.727,
                  around=True,caps=True)
    for sign in (-1,1):
        o=p+sign*X*.187+Z*1.013
        oak(f,wood,o-Y*.261,o+Y*.261,.047,.039,X,DARK,8)
        for v in (-.205,-.12,.121,.212):
            q=o+Y*v
            stick(wood,q-.02*Z,q+.026*Z,.0076,OAK*1.104,sides=14)
    # Lay the hasp across both battens and carry the catch into the stone.
    for x in (-.353,-.067,.342):
        q=p+X*x+Z*1.016
        stick(iron,q-.034*Y,q+.034*Y,.021,RUST,sides=24,gloss=.281,rough=.412)
    for a,b in ((-.348,-.078),(-.059,.339)):
        rod(iron,p+a*X+1.041*Z,p+b*X+1.041*Z,.055,.012,RUST,Y,.472,.215,.452)
    for x in (-.191,.188):
        q=p+x*X+Z*1.043
        stick(iron,q-.021*Z,q+.009*Z,.011,RUST*1.554,sides=16,gloss=.278)
    for sign in (-1,1):
        xx=X*sign
        rod(iron,p+.336*xx+Z*1.039,p+.427*xx+Z*.942,.042,.013,RUST,Y,.24,.246,.483)
        rod(iron,p+.427*xx+Z*.956,p+.427*xx+Z*.867,.053,.016,RUST,Y,.24,.25,.449)
        stick(iron,p+.389*xx+Z*.892,p+.449*xx+Z*.892,.0137,RUST*1.472,sides=17)
    ring(iron,p+.452*X+Z*.891,Y,.031,.009,.022,RUST,22)


def font(f):
    """Interpret the replacement bowl with wide blind arcades and nailheads."""
    g=f.group("Font")
    p=-9.382*X-1.768*Y
    column(g,p,[(.018,.641),(.082,.648),(.143,.631),(.164,.598),(.171,.572)],ASH,80,8)
    font_bowl(g,p)
    for z in (.381,.817):
        column(g,p,[(z-.031,.386),(z-.019,.399),(z,.409),(z+.017,.401),
                    (z+.026,.389)],CARVE,96)
    bays=7
    for a in np.arange(bays)*2.*pi/bays:
        t=np.linspace(-1.,1.,37)
        angle=a+t*pi/bays
        normals=triple(np.cos(angle),np.sin(angle),0.)
        tangent=np.cross(Z,normals)
        rise=np.sqrt(.243**2-(.175*t)**2)-.1686
        path=p+.397*normals+(.664+rise)[:,None]*Z
        foot=p+.396*normals[0]
        stick(g,foot+Z*.385,foot+Z*.678,.026,DRESS*1.053,sides=18)
        for z in (.419,.641):
            stick(g,foot+Z*z,foot+Z*(z+.023),.033,DRESS*1.086,sides=20)
        for z in np.linspace(.465,.616,5):
            nailhead(g,foot+.024*normals[0]+Z*z,normals[0],tangent[0],
                     f.rng.uniform(.0127,.0149),CARVE)
        cord(g,path,.027,CARVE,16,np.cos(a)*X+np.sin(a)*Y)
        for j in range(2,36,3):
            n=normals[j]
            v=path[j+1]-path[j-1]
            v-=n*np.dot(n,v)
            nailhead(g,path[j]+.024*n,n,v/np.linalg.norm(v),f.rng.uniform(.012,.016),DRESS*1.113)
    cover(f,p)
    f.bounds(p,p,.61)


def pricket(f,o):
    iron=f.group("Prickets","iron")
    column(iron,o,[(.0,.072),(.013,.076),(.018,.058),(.036,.052),(.04,.036),
                   (.052,.022),(.076,.012),(.149,.012),(.155,.026),(.174,.03),
                   (.197,.013),(.24,.012),(.248,.059),(.266,.072),(.271,.066),
                   (.26,.059),(.255,.027)],BRONZE,38,gloss=.265,rough=.378)
    candle=f.group("Tapers","plaster")
    h=f.rng.uniform(.392,.49)
    column(candle,o,[(.251,.024),(.265,.025),(h-.018,.024),(h,.021),
                     (h+.002,.016),(h-.008,.01)],WAX,28,gloss=.049,rough=.506)
    for a in f.rng.uniform(0.,2.*pi,5):
        off=(np.cos(a)*X+np.sin(a)*Y)*.022
        stick(candle,o+off+Z*(h-f.rng.uniform(.024,.087)),o+off*.937+Z*(h-.002),
              .0031,WAX*1.072,end=.005)
    stick(iron,o+Z*(h-.014),o+Z*(h+.013)+X*.003,.0021,DARK*.397)


def altar(f,u,v,base,width,platform):
    """A flagged step, corbelled stone mensa and unlit pair of prickets."""
    o=u*X+v*Y+base*Z
    g=f.group("Altar beds")
    p=o-X*.243
    depth,span=platform
    rod(g,p-X*depth*.5,p+X*depth*.5,span,.167,ASH,Y,.295)
    for i in range(6):
        x=p+Z*.109+Y*span*((i+.5)/6.-.5)
        rod(g,x-X*depth*.499,x+X*depth*.499,span*.165,.067,DRESS*f.rng.uniform(.882,1.066),Y,.259)
    # Three layered courses form the support. Leave the end returns visible.
    blocks=[]
    for j in range(4):
        for y,w in divisions(f.rng,-width*.389,width*.389,.319):
            blocks.append((o+Y*y+Z*(.225+.185*j),.253*X,.493*w*Y,.09*Z))
    c,a,b,d=np.stack(blocks).transpose((1,0,2))
    courses(g,c,a,b,d,DRESS,f.rng)
    for z,dx,dy,dz in ((.174,.59,.843,.113),(.786,.598,.838,.078),
                       (.839,.671,.89,.057),(.929,.802,1.,.143)):
        p=o+z*Z
        rod(g,p-X*dx*.5,p+X*dx*.5,width*dy,dz,CARVE,Y,.266)
    for sign in (-1,1):
        pricket(f,o+.184*X+Y*(width*.373*sign)+Z*1.001)
    support=f.group("Cross stock","timber")
    p=o+X*.17+Z*1.0
    column(support,p,[(.0,.157),(.028,.16),(.063,.109),(.109,.081),(.154,.049)],DARK,32,8)
    rod(support,p+.104*Z,p+.833*Z,.058,.084,OAK,X,.278)
    rod(support,p-.243*Y+.603*Z,p+.243*Y+.603*Z,.062,.082,OAK,X,.27)
    for pt in (p+.783*Z,p+.203*Y+.603*Z,p-.203*Y+.603*Z,p+.599*Z):
        stick(f.group("Prickets","iron"),pt-.042*X,pt+.03*X,.019,BRONZE,sides=18,gloss=.27)
    f.bounds(o-X*(.243+.5*depth)-Y*span*.5,o+X*(.5*depth-.243)+Y*span*.5)


def division(f):
    """Open timber division and painted rood beam. No traversable leaf."""
    g=f.group("Chancel screen","timber")
    o=3.161*X
    deep=OAK*.978
    for sign in (-1,1):
        def mark(y,z):
            return o+sign*Y*y+Z*z
        for y in (.826,1.548):
            p=mark(y,0.)
            oak(f,g,p,mark(y,2.974),.137,.152,X,deep,17)
            for z in (.126,.894,1.056,2.476,2.754):
                column(g,p,[(z-.049,.083),(z-.023,.112),(z+.019,.111),
                            (z+.047,.088)],OAK,32,8)
        for z,h in ((.112,.136),(.944,.101),(1.021,.052),(2.591,.117)):
            rod(g,mark(.826,z),mark(1.547,z),.118,h,deep,X)
        for y in np.linspace(.947,1.429,5):
            oak(f,g,mark(y,.157),mark(y,.938),.049,.118,X,deep*f.rng.uniform(.837,1.106))
        for y in np.linspace(.936,1.439,5):
            column(g,mark(y,.0),[(1.011,.029),(1.073,.027),(1.103,.038),(1.132,.039),
                                  (1.147,.022),(2.332,.023),(2.357,.032),(2.396,.041),
                                  (2.419,.038),(2.533,.036)],OAK,28,8)
        f.bounds(mark(.741,0.)-.106*X,mark(1.581,0.)+.106*X)
    oak(f,g,o-1.77*Y+2.752*Z,o+1.77*Y+2.752*Z,.225,.238,X,OAK*.77,27)
    for z in (2.676,2.828):
        rod(g,o-1.627*Y+z*Z-X*.106,o+1.627*Y+z*Z-X*.106,.034,.029,OCHRE,X)
    # Pegged rail and two arched braces over the passage.
    for v in np.linspace(-1.437,1.437,21):
        p=o-.112*X+v*Y+Z*2.753
        stick(g,p-.012*X,p+.021*X,.024,OAK*1.37,sides=16)
        stick(g,p-.021*X,p+.022*X,.011,OCHRE,sides=12)
    for sign in (-1,1):
        t=np.linspace(0.,1.,17)[:,None]
        path=o+sign*Y*(.801-.537*t)+Z*(2.244+.394*np.sqrt(t))
        cord(g,path,.047,deep,16,X)
    p=o+Z*2.835
    oak(f,g,p,p+1.38*Z,.109,.127,X,deep)
    oak(f,g,p-.508*Y+.893*Z,p+.508*Y+.893*Z,.112,.146,X,deep)
    stick(g,p+.891*Z-X*.069,p+.891*Z+X*.069,.028,OAK,sides=24)


def bell(f):
    """An open bronze bell, yoke and bearings under the timber roof."""
    g=f.group("Bell frame","timber")
    iron=f.group("Bell and gudgeons","iron")
    p=(TOWER_W+TOWER_E)*.5*X
    for z in (4.074,8.408):
        for x in (-.732,-.021,.735):
            rod(g,p+x*X-.931*Y+z*Z,p+x*X+.931*Y+z*Z,.173,.218,DARK,X)
        for y in np.linspace(-.811,.811,8):
            if .412<y<.64:
                # The pull travels to the side of the clapper.
                continue
            rod(g,p-.978*X+y*Y+Z*(z+.131),p+.978*X+y*Y+Z*(z+.131),.229,.053,OAK,Y)
    for sign in (-1,1):
        q=p+.684*Y*sign
        oak(f,g,q-.961*X+8.734*Z,q+.961*X+8.734*Z,.181,.209,Y,DARK)
        oak(f,g,q+8.751*Z,q+10.033*Z,.182,.221,Y,OAK)
        oak(f,g,q-.766*X+8.792*Z,q+9.792*Z,.143,.189,Y,OAK)
        oak(f,g,q+.741*X+8.792*Z,q+9.792*Z,.14,.177,Y,OAK)
        stick(iron,q-.156*Y+9.941*Z,q+.155*Y+9.941*Z,.041,RUST,sides=22,gloss=.258)
    oak(f,g,p-.594*Y+9.948*Z,p+.594*Y+9.948*Z,.189,.211,X,DARK)
    # Reverse the profile to turn outwards at the lip.
    column(iron,p,[(9.788,.025),(9.771,.172),(9.733,.218),(9.629,.232),
                   (9.607,.247),(9.587,.246),(9.579,.232),(9.296,.287),
                   (9.187,.353),(9.123,.408),(9.09,.393),(9.077,.321),
                   (9.148,.272),(9.358,.213),(9.607,.182),(9.683,.161),
                   (9.71,.024)][::-1],BRONZE,96,gloss=.321,rough=.349)
    for y in (-.108,.108):
        stick(iron,p+y*Y+9.732*Z,p+y*Y+9.927*Z,.043,BRONZE,sides=22)
    stick(iron,p+Z*9.634,p+Z*9.077,.018,RUST)
    column(iron,p,[(9.038,.017),(9.061,.043),(9.103,.061),(9.136,.036),
                   (9.175,.024)],RUST,32)
    rope=f.group("Bell pull","timber")
    rod(g,p+.403*Y+9.881*Z,p+.823*X+.403*Y+9.903*Z,.082,.098,DARK,Y)
    # Run the rope clear of the central pier retained from the earlier tower.
    x=.771
    q=p+x*X+.576*Y
    rod(g,q-.181*Y+9.905*Z,q+9.904*Z,.057,.059,OAK,X)
    for angle in np.arange(3)*2.*pi/3:
        z=np.linspace(1.36,9.917,396)
        path=q+z[:,None]*Z+.0067*(np.sin(z*41+angle)[:,None]*X+
                                   np.cos(z*41+angle)[:,None]*Y)
        cord(rope,path,.0069,OAK*1.341,7,X)
    for z in (1.351,1.54,1.561):
        stick(rope,q+z*Z,q+(z+.024)*Z,.029,OAK*1.193,sides=14)


def stalls(f):
    """Low chancel seats only. The nave is kept free for movement."""
    g=f.group("Chancel seats","timber")
    for sign in (-1,1):
        y=sign*2.739
        def pt(x,v,z):
            return X*x+Y*(y+sign*v)+Z*z
        for x in (6.266,7.46,8.701):
            for v in (-.188,.188):
                oak(f,g,pt(x,v,.061),pt(x,v,.533 if v<0 else 1.067),.092,.095,X,DARK)
                stick(g,pt(x-.059,v,.43),pt(x+.061,v,.43),.013,DARK)
            rod(g,pt(x,-.237,.421),pt(x,.239,.421),.087,.123,DARK,X)
        for z,v,h in ((.838,.183,.168),(.999,.187,.083),(.29,.005,.079)):
            oak(f,g,pt(6.162,v,z),pt(8.805,v,z),.049,h,Y,OAK*.886)
        for v in (-.119,.119):
            oak(f,g,pt(6.107,v,.513),pt(8.853,v,.513),.237,.066,Y,OAK)
        f.bounds(pt(6.107,-.253,0.),pt(8.853,.253,0.))


def inside(f):
    floor(f)
    font(f)
    division(f)
    bell(f)
    stalls(f)
    altar(f,11.904 if f.early else 13.887,0.,.094,2.277,(1.873,3.243))
    if f.early:
        altar(f,2.157,5.937,.047,1.718,(1.671,2.401))
    else:
        altar(f,8.718,5.936,.062,1.733,(1.944,2.804))
