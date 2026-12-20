"""World-space importance sampling rectangles for St Martin's.

The same catalogue cuts the masonry. Windows are measured at the narrow
outer opening and keep their full arched heads inside the rectangles.
"""
from dataclasses import dataclass
from math import cos,sin

from holding_routes import CHURCH,SOUTH,NORTH,church_xy

WEST,EAST=-13.10,3.75
SOUTH_AISLE,NORTH_AISLE=SOUTH[1],8.26
NAVE=NORTH[1]
START_NORTH=-7.09
TOWER_W,TOWER_E,TOWER_HALF,TOWER_HEIGHT=-14.361,-10.607,1.754,10.910
CHORD,APSE_R=10.2,4.12
LATE_END=16.12


@dataclass(frozen=True)
class Light:
    zone: str
    side: str
    plane: float
    s: float
    radius: float
    spring: float
    rise: float
    sill: float = -.20

    def rectangle(self):
        """XYZ centre, oriented horizontal XY half edge, positive vertical half edge."""
        depth=.181 if self.sill>0. else .032
        half=self.radius
        if self.side=='A':
            # Tangent to the apsidal light. The two endpoints form a chord.
            theta=self.s/APSE_R
            d=APSE_R-depth
            radius=d*cos(self.radius/APSE_R)
            u=self.plane+radius*cos(theta)
            v=radius*sin(theta)
            half=d*sin(self.radius/APSE_R)
            du,dv=-half*sin(theta),half*cos(theta)
        elif self.side in "NS":
            sign=1 if self.side=="S" else -1
            u,v=self.s,self.plane+sign*depth
            du,dv=half*sign,0.
        else:
            sign=1 if self.side=="E" else -1
            u,v=self.plane-sign*depth,self.s
            du,dv=0.,half*sign
        x,y=church_xy(u,v)
        x1,y1=church_xy(u+du,v+dv)
        bottom=max(.048,self.sill)
        top=self.spring+self.rise
        return [float(x),float(y),float(CHURCH[2]+.5*(bottom+top)),
                float(x1-x),float(y1-y),float(.5*(top-bottom))]


def catalogue(variant='apse'):
    """The exterior openings of all rooms accessible at floor level."""
    if variant not in ('apse','rebuilt'):
        raise ValueError("unknown St Martin's east end")
    yield Light('south door','S',SOUTH_AISLE,SOUTH[0],.783,2.142,.783)
    yield Light('north door','N',NAVE,NORTH[0],.648,2.568,.826)
    for s in (-10.736,-2.30,1.567):
        yield Light('south aisle','S',SOUTH_AISLE,s,.272,2.121,.486,1.07)
    for s in (-4.23,.768):
        yield Light('north aisle','N',NORTH_AISLE,s,.251,2.116,.589,1.027)
    yield Light('west south','W',WEST,-2.730,.217,5.207,.217,4.127)
    yield Light('west south','W',WEST,-5.648,.232,2.570,.490,1.277)
    yield Light('west north','W',WEST,2.774,.197,5.174,.197,4.159)
    yield Light('aisle west','W',START_NORTH,6.31,.224,2.482,.473,1.258)
    yield Light('east south','E',EAST,-5.922,.305,2.550,.537,1.14)
    yield Light('tower foot','W',TOWER_W,0.,.115,1.908,.115,1.129)
    if variant=='apse':
        yield Light('east north','E',EAST,6.267,.281,2.59,.589,1.182)
        for sign,side in ((-1,'S'),(1,'N')):
            for s in (5.513,8.676):
                yield Light('old '+side,side,APSE_R*sign,s,.272,3.271,.272,1.422)
        for angle in (-1.011,0.,1.011):
            yield Light('apse','A',CHORD,angle*APSE_R,.286,3.362,.286,1.491)
    else:
        for sign,side in ((-1,'S'),(1,'N')):
            for s in (11.346,14.215):
                yield Light('new '+side,side,sign*APSE_R,s,.561,3.054,1.267,1.01)
        yield Light('new S','S',-APSE_R,8.057,.49,3.01,1.103,1.062)
        yield Light('side door','S',-APSE_R,5.079,.526,2.11,.608)
        yield Light('east end','E',LATE_END,0.,1.314,3.297,2.183,1.244)
        yield Light('chapel door','N',8.249,5.057,.647,2.126,.721)
        yield Light('chapel N','N',8.249,8.352,.477,2.078,.685,.906)
        yield Light('chapel E','E',10.313,6.173,.442,2.321,.814,.935)


def interior_bounds(nave_top, chancel_top):
    """Receiver volumes of the rounded east-end reconstruction.

    Extend into the masonry so the reveals are inside the sampling volume.
    The north aisle stops at its own west wall. A single box around both
    aisles would put the outside of the north doorway in the dark.
    """
    jamb = .34
    bottom = -.37
    boxes = (
        (WEST+jamb, EAST, SOUTH_AISLE+jamb, NAVE-jamb, nave_top),
        (START_NORTH+jamb, EAST-jamb, NAVE-1.5, NORTH_AISLE-jamb, nave_top),
        (EAST-1.5, CHORD+APSE_R-jamb, -APSE_R+jamb, APSE_R-jamb, chancel_top),
        (TOWER_W+jamb, TOWER_E, -TOWER_HALF+jamb, TOWER_HALF-jamb, TOWER_HEIGHT),
    )
    for left, right, lower, upper, top in boxes:
        x, y = church_xy(.5*(left+right), .5*(lower+upper))
        yield ([float(x), float(y), CHURCH[2]+.5*(bottom+top)],
               [.5*(right-left), .5*(upper-lower), .5*(top-bottom)])


def all_apertures(variant='apse'):
    """Keep a single ordered set for hits on either side of the screen."""
    return [item.rectangle() for item in catalogue(variant)]
