"""Massing hypotheses in the church-local coordinate system, September 1368."""
import numpy as np

from holding_routes import SOUTH, NORTH
from holding_build_apron import church as apron
from holding_church_parts import X,Y,Z,DRESS,ASH,CARVE,OCHRE,rod,column,courses
from holding_church_wall import Wall,Apse,Eye
from holding_church_openings import (WEST,EAST,SOUTH_AISLE,NORTH_AISLE,NAVE,START_NORTH,
                                    TOWER_W,TOWER_E,TOWER_HALF,TOWER_HEIGHT,CHORD,APSE_R,
                                    LATE_END,catalogue)
from holding_church_arches import band,jamb,portal,shaft,chevron,window,leaf

SOUTH_PIERS=(-11.367,-8.102,-4.801,-1.596)
NORTH_PIERS=(-6.254,-2.087,2.037)
RIDGE=9.385
FALL=.741


def nave(v):
    return RIDGE-FALL*np.abs(v)


def east(v):
    return 7.801-.655*np.abs(v)


def lights(f,zone):
    """Share aperture dimensions with the renderer sampling catalogue."""
    variant="apse" if f.early else "rebuilt"
    return [Eye(v.s,v.radius,v.spring,v.rise,v.sill) for v in catalogue(variant)
            if v.zone==zone]


def outer_wall(f,side,plane,a,b,thick,top,lights=(),other=()):
    w=Wall(f,side,plane,a,b,thick,top)
    w.window_lights=lights
    w.wall([*lights,*other])
    apron(w)
    for e in lights:
        window(w,e)
    return w


def cradle(f,north):
    positions=NORTH_PIERS if north else SOUTH_PIERS
    side="N" if north else "S"
    sign=1 if north else -1
    face=NAVE*sign
    spring=3.211 if north else 2.929
    thickness=.954
    bearing=sign*(NAVE-thickness*.5)
    # Stop the spandrel inside the roof bed, below the slate tails.
    crown=nave(face)+.18
    for i,(a,b) in enumerate(zip(positions,positions[1:])):
        r=(b-a)*.5-(.387 if north else .481)
        height=2.549 if north else r
        z=spring+(.092 if not north and i==1 else .0)
        e=Eye(.5*(a+b),r,z,height,border=.32)
        # The stone between shouldered arches stops on the abacus. The body
        # of each pier remains visible from the nave and the aisle.
        w=Wall(f,side,face,a,b,thickness,crown,foot=spring-.019,face=False).wall([e])
        band(w,e,-.011,.208,.066,thickness-.066,chamfer=.057)
        for first,last in ((-.038,.458),(thickness-.468,thickness+.038)):
            band(w,e,.192,.421,first,last,chamfer=.064)
    for i,u in enumerate(positions):
        p=np.array([u,bearing,0.])
        r=.366 if north else .442
        shaft(f,p,r,spring,simple=north)
        f.bounds(p,p,r*1.438)
        if north and i==1:
            # Scattered surviving pigment supports a painted pier. The
            # current narrow ochre borders are a design trial.
            g=f.group("Painted shaft","limewash")
            for z,width in ((.57,.052),(.662,.018),(2.612,.027)):
                j=r*.892+.0031
                column(g,p,[(z,j),(z+width,j)],OCHRE,64)
    return positions[0],positions[-1]


def arcades(f):
    start,end=cradle(f,False)
    for a,b in ((WEST,start),(end,EAST)):
        Wall(f,'S',-NAVE,a,b,.954,nave(-NAVE)+.18,face=False).wall()
    start,end=cradle(f,True)
    # North door through the older west section. Preserve the round inner
    # rerearch and give its outer lining the later two-centred head.
    north=lights(f,'north door')[0]
    w=Wall(f,'N',NORTH[1],WEST,start,.954,nave(NAVE)+.158).wall([north])
    apron(w)
    band(w,north,-.009,.256,-.053,.214,chamfer=.072)
    jamb(w,north,-.009,.256,-.053,.214)
    rear=Eye(NORTH[0],.663,2.657,.663)
    band(w,rear,-.006,.173,.773,1.009,chamfer=.037)
    jamb(w,rear,-.006,.173,.773,1.009)
    leaf(f,w.p(NORTH[0]+.662,1.027,.053),.812*X-.58367*Y,1.281,2.46)
    Wall(f,'N',NORTH[1],end,EAST,.954,nave(NAVE)+.18,face=False).wall()


def nave_walls(f):
    arcades(f)
    # Three round bays open on the south. Carry the aisle as far east
    # as the crossing arch. The possible half-bay overlap is held back.
    door=lights(f,'south door')[0]
    south_lights=lights(f,'south aisle')
    w=outer_wall(f,'S',SOUTH_AISLE,WEST,EAST,.856,nave(SOUTH_AISLE)+.193,
                 south_lights,[door])
    band(w,door,-.019,.199,.711,.917,chamfer=.037)
    jamb(w,door,-.019,.199,.711,.917)
    leaf(f,w.p(SOUTH[0]+.791,.947,.061),.934*X+.35728*Y,1.525,2.038)
    # A projecting, panelled doorway, without the later enclosed porch.
    front=Wall(f,'S',SOUTH_AISLE-.782,SOUTH[0]-2.066,SOUTH[0]+2.066,.831,
               lambda s:4.317-.557*np.abs(s-SOUTH[0]))
    front.wall([Eye(door.s,1.412,door.spring,1.412,border=.134)])
    portal(front,door)
    apron(front)
    for sign in (-1,1):
        f.bounds((door.s+sign*.766,SOUTH_AISLE-.813),
                 (door.s+sign*1.451,SOUTH_AISLE+.062))
    north_lights=lights(f,'north aisle')
    outer_wall(f,'N',NORTH_AISLE,START_NORTH,EAST,.917,nave(NORTH_AISLE)+.184,north_lights)
    # High west lights flank the retained arch of the earlier tower.
    outer_wall(f,'W',WEST,SOUTH_AISLE,-TOWER_HALF,.985,nave,
               lights(f,'west south'))
    outer_wall(f,'W',WEST,TOWER_HALF,NAVE,.985,nave,lights(f,'west north'))
    outer_wall(f,'W',START_NORTH,NAVE,NORTH_AISLE,.902,nave,
               lights(f,'aisle west'))
    outer_wall(f,'E',EAST,SOUTH_AISLE,-NAVE,.89,nave,lights(f,'east south'))
    if f.early:
        outer_wall(f,'E',EAST,NAVE,NORTH_AISLE,.914,nave,lights(f,'east north'))
    else:
        inter=Eye(6.242,.722,2.331,1.023)
        w=Wall(f,'E',EAST,NAVE,NORTH_AISLE,.914,nave,face=False).wall([inter])
        band(w,inter,-.013,.207,-.036,.958,chamfer=.061)
        jamb(w,inter,-.013,.207,-.036,.958)


def crossing(f):
    arch=Eye(0.,1.623,3.115,1.623 if f.early else 2.349)
    w=Wall(f,"E",EAST,-NAVE,NAVE,.984,nave,sheltered=True).wall([arch])
    band(w,arch,-.036,.201,.029,.958,chamfer=.034)
    for near,far in ((-.066,.502),(.47,1.037)):
        band(w,arch,.182,.516,near,far,CARVE,chamfer=.072,roll=f.early)
    for sign in (-1,1):
        p=w.p(sign*(arch.r+.226),.717,0.)
        shaft(f,p,.358,arch.spring)
        f.bounds(p,p,.487)
    if f.early:
        chevron(w,arch,.277,.417,1.041,12,.032)


def older_chancel(f):
    # Chord wall and eastern crossing are different arches. The apse and
    # three radial window splays require a curved solid soffit above.
    for side,sign in (("N",1),("S",-1)):
        windows=lights(f,'old '+side)
        outer_wall(f,side,sign*APSE_R,EAST-.092,CHORD+.024,.942,
                   east(APSE_R)+.175,windows)
    w=Apse(f,CHORD,APSE_R,.942,east(APSE_R)+.168)
    eyes=lights(f,'apse')
    w.window_lights=eyes
    w.wall(eyes)
    apron(w)
    for e in eyes:
        window(w,e)
    e=Eye(.0,2.221,2.607,2.221)
    wall=Wall(f,"E",CHORD+.12,-APSE_R+.673,APSE_R-.673,.646,east,face=False).wall([e])
    band(wall,e,-.018,.214,-.057,.691,chamfer=.056)
    band(wall,e,.153,.447,.437,.721,chamfer=.027,roll=True)
    chevron(wall,e,.248,.381,.726,15,.028)
    for side in (-1,1):
        p=wall.p(side*2.464,.456,0.)
        shaft(f,p,.327,e.spring)
        f.bounds(p,p,.46)


def later_chancel(f):
    # A separate comparative run. The tower remains earlier in this option.
    for side,sign in (('N',1),('S',-1)):
        windows=lights(f,'new '+side)
        access=lights(f,'side door')[0]
        w=outer_wall(f,side,sign*APSE_R,EAST-.098,LATE_END,.939,
                     east(APSE_R)+.201,windows,[access])
        band(w,access,-.014,.204,-.037,.273)
        jamb(w,access,-.014,.204,-.037,.273)
    outer_wall(f,'E',LATE_END,-APSE_R,APSE_R,.961,east,lights(f,'east end'))
    # Offset chapel in the north-east angle, entered independently.
    door=lights(f,'chapel door')[0]
    w=outer_wall(f,'N',8.249,EAST-.057,10.313,.871,3.451,
                 lights(f,'chapel N'),[door])
    band(w,door,-.019,.221,-.061,.234)
    jamb(w,door,-.019,.221,-.061,.234)
    outer_wall(f,'E',10.313,APSE_R-.107,8.249,.88,lambda y:6.653-.391*y,
               lights(f,'chapel E'))


def tower(f):
    for side in ('W','E','S','N'):
        if side in 'SN':
            w=Wall(f,side,(-1 if side=='S' else 1)*TOWER_HALF,
                   TOWER_W,TOWER_E,.909,TOWER_HEIGHT)
            c=(TOWER_W+TOWER_E)*.5
        else:
            w=Wall(f,side,TOWER_W if side=='W' else TOWER_E,
                   -TOWER_HALF,TOWER_HALF,.911,TOWER_HEIGHT)
            c=0.
        windows=[]
        if side=='W':
            windows=lights(f,'tower foot')+[Eye(0.,.231,7.423,.231,5.87)]
        entry=[Eye(0.,.694,2.466,.694)] if side=='E' else []
        # A provisional bell opening without the later parapet, spire or masks.
        sill=9.776 if side=='E' else 9.196
        bell=[Eye(c-.364,.236,10.151,.236,sill),
              Eye(c+.364,.236,10.151,.236,sill)]
        # Three beds of pierced work allow two lights above one another
        # and leave a deep, uninterrupted seat at each timber landing.
        for low,high,features in ((-.16,4.074,entry+windows[:1]),(4.071,8.503,windows[1:]),
                                (8.499,TOWER_HEIGHT,bell)):
            segment=Wall(f,side,w.origin[1 if side in 'SN' else 0],
                         w.a,w.b,w.thick,high,foot=low)
            segment.wall(features)
            if low<.0 and side!='E':
                apron(segment)
        for light in windows+bell:
            window(w,light,grille=False)
        for e in entry:
            band(w,e,-.028,.244,-.052,.269,chamfer=.048)
            jamb(w,e,-.028,.244,-.052,.269)
    # The older west wall, inside the narrow Phase 4 tower, carries the floor.
    e=Eye(0.,.715,2.448,.715)
    inner=Wall(f,'E',-12.11,-.964,.964,.845,3.944,face=False).wall([e])
    band(inner,e,-.021,.192,-.031,.311,chamfer=.025)
    jamb(inner,e,-.021,.192,-.031,.311)


def buttress(f,base,axis,height,width,length):
    """Small stepped outer buttress with two weathering offsets."""
    g=f.group("Buttress stones")
    along=np.cross(axis,Z)
    f.bounds(base-.5*width*along,base+.5*width*along+length*axis,.029)
    blocks=[]
    for low,high,scale in ((-.187,.437,1.),(.437,height*.603,.868),
                           (height*.603,height,.712)):
        projection=length*scale
        span=width*(.797+.203*scale)
        w=span*.5
        p=base+.5*projection*axis
        rod(g,p+low*Z,p+(high-.019)*Z,span*.914,projection*.903,ASH*.558,along)
        rows=max(2,round((high-low)/.246))
        beds=np.linspace(low,high-.123,rows+1)
        for j,(a,b) in enumerate(zip(beds,beds[1:])):
            h=.491*(b-a)
            mid=base+.5*(a+b)*Z
            if j%2:
                for sign in (-1,1):
                    q=mid+.5*w*sign*along+.5*projection*axis
                    blocks.append((q,.497*w*along,.499*projection*axis,h*Z))
            else:
                for depth in (.253,.75):
                    q=mid+depth*projection*axis
                    blocks.append((q,.997*w*along,.247*projection*axis,h*Z))
        q=p+(high-.062)*Z
        blocks.append((q,(w+.028)*along,(.5*projection+.047)*axis-.053*Z,.081*Z))
    pts,u,v,h=np.stack(blocks).transpose((1,0,2))
    courses(g,pts,u,v,h,DRESS*.89,f.rng,.423)


def envelope(f):
    nave_walls(f)
    crossing(f)
    if f.early:
        older_chancel(f)
    else:
        later_chancel(f)
    tower(f)
    buttress(f,3.248*X+8.053*Y,Y,2.655,.976,1.115)
    if not f.early:
        for sign in (-1,1):
            buttress(f,15.551*X+3.982*sign*Y,sign*Y,4.219,.963,1.057)
            buttress(f,15.971*X+3.571*sign*Y,X,4.292,.947,.976)
        buttress(f,9.871*X+8.128*Y,Y,2.895,1.031,1.02)
