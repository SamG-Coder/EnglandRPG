"""Loose fittings for both east ends of the working parish church."""
from holding_fittings_books import reading
from holding_fittings_chest import chest
from holding_fittings_linen import linens


def make(ground, variant='apse'):
    if variant not in ('apse', 'rebuilt'):
        raise ValueError("Furnishings require an apse or rebuilt east end")
    boxes = []
    chest(boxes)
    reading(boxes)
    linens(variant)
    return boxes
