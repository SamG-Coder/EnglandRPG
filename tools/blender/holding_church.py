"""Public entry point for the playable St Martin's reconstruction."""
from holding_church_openings import apertures, all_apertures
from holding_build_parts import SKINS
from holding_church_parts import Fabric, LAYOUTS
from holding_church_envelope import envelope
from holding_church_roof import roofs
from holding_church_inside import inside

MATERIALS={}


def make(ground,variant='apse'):
    """Build after the cottages so the shared texture charts stay registered."""
    MATERIALS.clear()
    LAYOUTS.clear()
    for name in tuple(SKINS):
        if name.startswith("St Martin's | "):
            del SKINS[name]
    f=Fabric(ground,variant)
    envelope(f)
    roofs(f)
    inside(f)
    return f.finish()


def pack(path,data):
    """Apply after holding_buildings.pack(), before the general finishes."""
    from holding_church_maps import pack as apply
    return apply(path,data,LAYOUTS,MATERIALS)
