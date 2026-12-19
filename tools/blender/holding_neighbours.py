"""Work in the adjoining houses, with a small upper store on the extended ground."""
from holding_neighbours_quern import southern
from holding_neighbours_spinning import northern


def make(ground):
    boxes = []
    southern(ground, boxes)
    northern(ground, boxes)
    if hasattr(ground, "green"):
        from holding_rick import make as upper_store
        boxes.extend(upper_store(ground))
    return boxes
