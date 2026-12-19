"""H01 structures and the adjoining dwelling studies, metres east/north/up.

These are speculative buildings at the dimensions of the H01 layout study.
The ground export supplies the finished trodden floor in all four buildings.
"""
from dataclasses import dataclass

from holding_build_parts import Parts, Wall, SKINS, ENDS
from holding_build_frame import structure, opening
from holding_build_roof import covering

MATERIALS={}


@dataclass(frozen=True)
class Building:
    name: str
    bounds: tuple
    z: float
    frames: tuple
    holes: dict
    seed: int
    spring: float = 2.54
    pitch: float = 1.03
    drip: float = .363
    wash: tuple = (.449,.369,.267)
    straw: tuple = (.316,.227,.128)
    barn: bool = False
    vent: float = None
    spall: tuple = None
    ageing: float = .5
    stone_spacing: float = 1.
    liggers: int = 1
    patch: tuple = None
    end_hip: bool = False


def layouts(ground):
    """Door clearances and floor levels agree with holding_ground, not OS boundaries."""
    return [
        Building("H01 House",(-17.50,13.,-4.,18.),0.,(-17.16,-12.90,-8.60,-4.34),{
            'S':[('door',-7.90,-6.80,0.,2.03),('open',-10.93,-10.17,1.12,1.95),
                 ('half',-15.38,-14.88,1.12,1.76)],
            'E':[('open',15.45,16.10,1.12,1.88)]},937,vent=-10.6,
                 spall=('S',-12.975,.732,.471,.221),ageing=.51),
        Building("H01 Barn",(-19.50,2.,-4.5,6.50),ground.barn_z,
                 (-19.16,-14.40,-9.60,-4.84),{
            'N':[('pair',-13.22,-10.78,0.,2.21)],
            'S':[('outer',-12.65,-11.35,0.,2.025)]},342,2.735,.978,.434,
                 (.314,.236,.157),(.285,.181,.092),barn=True,
                 spall=('N',-7.043,.953,.684,.427),ageing=.83,stone_spacing=1.159,liggers=0,
                 end_hip=True),
        Building("South House",(-17.50,-7.,-4.,-2.),-.50,
                 (-17.18,-13.16,-8.24,-4.34),{
            'S':[('door',-11.65,-10.55,0.,2.02),('half',-7.64,-6.99,1.14,1.84)],
            'E':[('half',-4.44,-4.01,1.25,1.84)]},108,2.484,1.137,.328,
                 (.401,.305,.208),(.274,.190,.109),vent=-6.97,
                 spall=('E',-5.61,.862,.412,.257),ageing=.74,stone_spacing=.836,liggers=2,
                 patch=('S',-9.329,1.419,1.238,.817)),
        Building("North House",(-17.50,33.,-4.,38.),.65,
                 (-17.15,-13.54,-9.174,-4.345),{
            'S':[('door',-8.30,-7.20,0.,2.0),('open',-11.81,-11.08,1.12,1.883)],
            'E':[('open',34.99,35.57,1.209,1.78)]},210,2.595,.982,.394,
                 (.509,.431,.327),(.333,.222,.129),vent=-11.30,ageing=.22,stone_spacing=1.088,liggers=1,
                 patch=('E',36.884,1.161,.638,.721))
    ]


def create(ground, spec):
    h=Parts(ground,spec)
    structure(h)
    for side in 'SENW':
        wall=Wall(h,side)
        wall.build()
        for aperture in wall.holes:
            opening(wall,*aperture)
    if spec.end_hip:
        from holding_build_hip import covering as hipped
        hipped(h)
    else:
        covering(h)
    from holding_build_apron import house
    house(h)
    return h.finish()


def make(ground, secondary=True):
    """Export both H01 buildings and, by default, the two neighbouring dwellings."""
    MATERIALS.clear()
    SKINS.clear()
    ENDS.clear()
    blocked=[]
    for spec in layouts(ground)[:4 if secondary else 2]:
        blocked.extend(create(ground,spec))
    return blocked

def pack(path, data):
    """Attach optional material detail after bench.export()."""
    from holding_build_maps import pack as materials
    return materials(path,data,SKINS,MATERIALS)
