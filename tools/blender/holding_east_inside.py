"""A plausibly occupied East Row dwelling. The cold hearth belongs to the shell."""
from holding_east_inside_frame import Frame, board, seat
from holding_yard_forms import X, Y
from holding_east_inside_meal import jar, bowl, spoon
from holding_east_inside_rest import bed, bolster, casing, cover
from holding_east_inside_tailor import scissors, thimble
from holding_east_inside_wool import sleeve, patch, sewing, offcut


def make(ground):
    site = ground.green.plots["E1"]
    barriers = []
    needlework = Frame(site, "Mending", 4.54, -.608, .748, -X)
    board(needlework, barriers, 1.136, .548, 36)
    for piece in (sleeve, patch, sewing, scissors, thimble, offcut):
        piece(needlework)
    seat(Frame(site, "Mending", 4.178, -.506, .0, X), barriers)
    table = Frame(site, "Hall", 2.788, 1.605, .691, -Y)
    board(table, barriers, 1.608, .435, 518, narrow=True)
    for piece in (jar, bowl, spoon):
        piece(table)
    rest = Frame(site, "Rest", -3.627, -1.062, .0, Y)
    bed(rest, barriers)
    for piece in (casing, bolster, cover):
        piece(rest)
    return barriers
