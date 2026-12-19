"""H01 yard for the native holding. x east, y north, heights relative to the dwelling."""
from holding_yard_gate import fence, gate
from holding_yard_work import work
from holding_yard_garth import garden
from holding_yard_rows import neighbours


def make(ground):
    """Create grouped editable meshes and return solid XY collision rectangles."""
    boxes = []
    gate(ground, boxes)
    fence(ground, boxes)
    work(ground, boxes)
    garden(ground, boxes)
    neighbours(ground, boxes)
    return boxes
