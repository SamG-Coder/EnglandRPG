"""Additional working places in the houses immediately south and north of H01."""
from holding_neighbours_quern import southern
from holding_neighbours_spinning import northern


def make(ground):
    boxes = []
    southern(ground, boxes)
    northern(ground, boxes)
    return boxes
