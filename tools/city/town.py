"""The rest of the city within its walls: where every street runs, how wide it is
and what stands along it.

Metres east and north of the middle of Monk Bar, as in plan.py, which has the
quarter between that bar and the Thursday Market. The lines of streets, walls
and churches were measured on the present map (OpenStreetMap contributors,
ODbL). Streets that are known to be later than 1368 are left out.
docs/history/york.md says what is evidence and what is not."""
import numpy as np

import plan

LOWER, UPPER = np.array([-944., -1096.]), np.array([536., 240.])

# How a side of a street is built up: the share of its length without a house,
# where a garden wall runs, whether there are shops, how many houses have three
# storeys, and how deep the gardens behind are.
KINDS = {
    'main': dict(gaps=.0, trade=True, three=.42),
    'street': dict(gaps=.03, trade=True, three=.16),
    'lane': dict(gaps=.12, trade=False, three=.03),
    'edge': dict(gaps=.42, trade=False, three=0.),
    'yard': dict(gaps=1., trade=False, three=0.),
}

# What it is called in the game, or None where we know no name that is old
# enough; the kind of its sides; its width; and its middle line. A street that
# comes first gets the corners.
STREETS = [
    # between the Minster and the two rivers
    ('Petergate', 'main', 6.6, [(-158, -237), (-166, -228), (-204, -178), (-219, -165), (-254, -144), (-282, -127),
                                (-306, -109), (-379, -50), (-410, -22), (-421.3, -11.2)]),
    ('Stonegate', 'main', 6.4, [(-254, -144), (-279, -170), (-356, -241), (-377, -267)]),
    ('Coney Street', 'main', 8.6, [(-376, -270), (-407, -303), (-379, -371), (-356, -414), (-347, -428), (-291, -494)]),
    ('Ousegate', 'main', 8.6, [(-126, -488), (-148, -500), (-191, -523), (-237, -549), (-270, -566), (-313, -583)]),
    ('Pavement', 'main', 18., [(-120, -488), (-104, -468), (-80, -444), (-50, -424)]),
    ('Colliergate', 'main', 8., [(-103, -286), (-99, -289), (-86, -305), (-70, -341), (-48, -391), (-44, -414)]),
    ('Fossgate', 'main', 8., [(-52, -420), (-46, -422), (-13, -482), (22, -536), (31, -550)]),
    ('Coppergate', 'main', 6.8, [(-114, -488), (-126, -515), (-146, -544), (-181, -560), (-195, -569), (-211, -589)]),
    ('Castlegate', 'street', 8., [(-211, -589), (-187, -600), (-148, -627), (-114, -665), (-99, -690), (-103, -706)]),
    ('Spurriergate', 'main', 6.6, [(-291, -494), (-274, -515), (-250, -549), (-246, -556)]),
    ('Nessgate', 'main', 6., [(-246, -556), (-225, -575), (-211, -589)]),
    ('Shambles', 'main', 4.6, [(-109, -314), (-117, -327), (-106, -354), (-100, -381), (-80, -434)]),
    ('Blake Street', 'street', 7., [(-378, -272), (-385, -260), (-394, -234), (-399, -210), (-414, -178)]),
    ('Davygate', 'street', 7., [(-290, -337.5), (-330, -313), (-374, -274)]),
    ('Feasegate', 'street', 6., [(-245.6, -402), (-249, -424), (-246, -450)]),
    ('Jubbergate', 'street', 6.6, [(-291, -494), (-246, -450), (-219, -435), (-183, -399), (-162, -374)]),
    ('Coney Street', 'street', 8., [(-407, -303), (-415, -298), (-456, -268), (-496, -235)]),
    (None, 'lane', 6., [(-411, -176), (-380, -146), (-330, -118), (-308, -109)]),
    ('Swinegate', 'lane', 5.2, [(-205, -276), (-224, -252), (-240, -236)]),
    (None, 'lane', 4.2, [(-240, -236), (-227, -210), (-210, -172)]),
    (None, 'lane', 3.2, [(-240, -236), (-272, -212), (-296, -186)]),
    (None, 'lane', 5., [(-330, -217), (-304, -251), (-283, -274), (-274, -282)]),
    (None, 'lane', 5., [(-221, -255), (-274, -282), (-300, -322)]),
    ('Finkle Street', 'lane', 4.6, [(-229.7, -281), (-233, -272), (-238, -262)]),
    ('Patrick Pool', 'lane', 5.6, [(-156, -321), (-148, -335), (-140, -344)]),
    ('Newgate', 'street', 5.2, [(-164, -372), (-140, -344), (-126, -333), (-113, -322)]),
    ('Silver Street', 'lane', 5., [(-173, -362.5), (-164, -372)]),
    (None, 'lane', 3.6, [(-106, -354), (-130, -367), (-153, -383)]),
    (None, 'lane', 4.2, [(-250, -454), (-219, -494), (-224, -540)]),
    ('Aldwark', 'lane', 7.4, [(9, -67), (18, -79), (29, -94), (45, -134), (71, -171), (102, -206), (125, -230),
                              (147, -250), (157, -266), (160, -284)]),
    ('St Andrewgate', 'lane', 6.4, [(43, -138), (25, -155), (12, -172), (0, -197), (-13, -219), (-97, -287)]),
    ('Ogleforth', 'lane', 6.2, [(-56, -16.6), (-86, 6), (-107, 24)]),
    (None, 'lane', 5.6, [(-107, 24), (-140, -2), (-158, -20)]),
    ('Bedern', 'lane', 4.6, [(-51, -82), (-43, -98), (-19, -114), (25, -155)]),
    ('St Saviourgate', 'street', 7., [(-48, -391), (-23, -383), (0, -370), (42, -329), (71, -297), (98, -264)]),
    (None, 'lane', 4.4, [(-13, -219), (1, -231), (28, -222), (64, -244), (98, -264)]),
    ('Peasholme', 'edge', 11., [(98, -264), (128, -280), (160, -290), (171, -294), (193, -265), (231, -216), (256, -189)]),
    ('Hungate', 'lane', 6., [(150, -290), (142, -330), (126, -384), (150, -431), (178, -451)]),
    (None, 'lane', 4.4, [(-40, -414), (-12, -407), (39, -415), (80, -412), (120, -388)]),
    ('Water Lanes', 'lane', 5., [(-218, -583), (-261, -613), (-303, -639)]),
    ('Water Lanes', 'lane', 4.6, [(-187, -600), (-214, -632), (-254, -655), (-290, -673)]),
    ('Water Lanes', 'lane', 4.8, [(-164, -613), (-185, -637), (-210, -660), (-230, -697), (-266, -713)]),
    # beyond the Foss
    ('Walmgate', 'street', 10., [(38, -561), (46, -570), (60, -587), (114, -620), (158, -646), (280, -705), (325, -730),
                                 (405, -779), (475, -825), (488, -829.5), (494.3, -833.4)]),
    (None, 'lane', 5., [(178, -654), (165, -685), (130, -712), (98, -729)]),
    (None, 'edge', 6., [(243, -688), (223, -724), (181, -772), (177, -794), (208, -867), (214, -906), (215, -960)]),
    (None, 'edge', 4.6, [(325, -728), (333, -705), (338, -658)]),
    # beyond the Ouse
    ('Micklegate', 'main', 12.5, [(-382, -599), (-417, -607), (-495, -609), (-541, -604), (-583, -597), (-622, -607),
                                  (-657, -624), (-722, -668), (-751, -694), (-797, -748), (-803.2, -755.2)]),
    ('Skeldergate', 'street', 7.6, [(-430, -608), (-430, -623), (-424, -642), (-366, -747), (-353, -767), (-334, -805),
                                    (-277, -905), (-262, -960)]),
    ('North Street', 'street', 7.4, [(-432, -606), (-439, -572), (-449, -528), (-461, -498), (-474, -478), (-510, -432)]),
    ('Tanner Row', 'street', 6.8, [(-510, -432), (-541, -454), (-578, -494), (-640, -514), (-657, -525), (-724, -574)]),
    (None, 'edge', 5.6, [(-510, -432), (-541, -404), (-598, -348)]),
    ('Toft Green', 'edge', 8.4, [(-724, -574), (-769, -612), (-792, -636), (-825, -684), (-830, -704), (-823, -727),
                                 (-801, -752)]),
    (None, 'lane', 5., [(-672, -633), (-724, -574)]),
    ('Trinity Lane', 'lane', 5.6, [(-672, -633), (-634, -676), (-606, -702), (-575, -712), (-537, -712)]),
    (None, 'lane', 4.4, [(-583, -597), (-584, -628), (-575, -655), (-536, -709)]),
    (None, 'lane', 4.4, [(-424, -642), (-501, -680), (-536, -709)]),
    ('Bishophill', 'lane', 6.2, [(-537, -712), (-510, -731), (-490, -749), (-465, -785), (-445, -828), (-427, -863)]),
    ('Bishophill', 'edge', 6.2, [(-537, -712), (-544, -741), (-548, -772), (-603, -810), (-633, -832)]),
    (None, 'lane', 4.8, [(-339, -794), (-388, -825), (-408, -850), (-427, -863)]),
    (None, 'edge', 5., [(-427, -863), (-396, -894), (-306, -944), (-266, -962)]),
    # before the gates
    ('Bootham', 'street', 13., [(-439.9, 7.4), (-453, 21), (-492, 56), (-560, 113)]),
    ('Gillygate', 'edge', 7., [(-446, 20), (-403, 96), (-366, 146)]),
    ('Blossom Street', 'street', 13., [(-820.4, -775.2), (-838, -800), (-880, -853)]),
    ('Walmgate', 'edge', 11., [(513.8, -851.2), (530, -862)]),
]

# Open places that are no street: their corners.
PLACES = {
    'King Staith': [(-309.3, -628.9), (-273., -722.1), (-262.1, -717.8), (-298.4, -624.6)],
    'Castle Green': [(-107, -702), (-98, -702), (-96, -720), (-88, -742), (-112, -742)],
    'Way to the castle': [(-100, -708), (-46, -727), (-35, -727), (-35, -750), (-47, -750), (-51, -737), (-97, -719)],
    'Gate of the castle': [(-44.8, -749.7), (-41.5, -748.9), (-37.2, -766.5), (-40.5, -767.3)],
    # up to two metres from the foot of its walls, see landmarks.BAILEY
    'Castle': [(-55.8, -765.4), (-21.6, -757.1), (-1.8, -800.), (1.3, -890.8), (-53.4, -896.3), (-136.6, -870.3), (-149.3, -808.9),
               (-123.5, -796.), (-108, -802), (-92, -804), (-72, -797), (-61, -785)],
    # The churchyard west and south of the Minster. Its corners run clockwise,
    # and close.py says what stands along each side of it.
    'Minster Yard': [(-247.87, -133.8), (-259.95, -126.47), (-266.2, -122.7), (-271.4, -119.3), (-265., -109.8), (-291.8, -91.2),
                     (-293.3, -91.9), (-329., -62.9), (-335.4, -56.3), (-331.8, -40.3), (-312.2, -35.3), (-310.5, -35.3), (-310.5, -70.8),
                     (-245.1, -70.8), (-245.1, -88.5), (-212.9, -88.5), (-212.9, -66.5), (-186.3, -66.5), (-186.3, -75.5), (-192., -104.),
                     (-208.5, -133.2), (-226.2, -146.8), (-243.66, -136.33)],
    'Staith by the Foss': [(9, -570.9), (24.5, -556.6), (27.5, -549.5), (24, -546.5), (19.8, -551.4), (4.3, -565.7)],
}
# Where people really go over the wide ground before the castle: from the end of
# Castlegate to its gate, and off to the dam of its mills.
TROD = [[(-103, -704), (-100, -710), (-88, -716), (-68, -722.5), (-52, -732), (-43.5, -742), (-41.5, -752)], [(-66, -723), (-62, -716)]]
# No stones lie in these.
BARE = 'Castle', 'Way to the castle', 'Staith by the Foss'
# Gates between the houses of a street, and the passages behind them: the front
# corner on the left of one who comes in, the way along the street, how wide
# and how deep. The house that would stand there gives way.
GATEWAYS = {'Minster Gates': ((-252.29, -141.17), (.857, -.514), 4.915, 9.2)}
# Stalls besides those of the Thursday Market: what is sold, along which street,
# how far along it and to which side of its middle, where 1 is the left. The
# seller has the houses behind him. Pavement was the oldest market of the city.
STALLS = [
    *(('Pavement', goods, s, side) for goods, s, side in (
        ('bread', 14., 1), ('candles', 20.5, 1), ('pots', 27., 1), ('cloth', 33.5, 1), ('baskets', 40., 1), ('fruit', 46.5, 1), ('ale', 53., 1),
        ('roots', 17., -1), ('eggs', 23.5, -1), ('cloth', 30., -1), ('cheese', 36.5, -1), ('meat', 43., -1), ('bread', 49.5, -1))),
    ('Fossgate', 'fish', 128., 1), ('Fossgate', 'fish', 134., 1), ('Fossgate', 'fish', 132., -1),
    ('Ousegate', 'fish', 186., 1), ('Ousegate', 'fish', 180., -1), ('Ousegate', 'fish', 173., -1),
    ('Micklegate', 'corn', 96., 1), ('Micklegate', 'corn', 102.5, 1), ('Micklegate', 'corn', 109., 1), ('Micklegate', 'corn', 91., -1),
    ('Micklegate', 'corn', 104.5, -1), ('Micklegate', 'bread', 116., 1), ('Micklegate', 'eggs', 117., -1), ('Walmgate', 'pots', 60., 1),
    ('Walmgate', 'roots', 66.5, 1), ('Petergate', 'bread', 128., -1), ('Bootham', 'roots', 40., 1),
]
# Carts that wait there, in the same way, and what stands about on the staiths:
# where, and how many of each thing.
CARTS = [('Micklegate', 128., 1), ('Micklegate', 140., -1), ('Pavement', 62., -1), ('Walmgate', 180., 1), ('Bootham', 62., -1),
         ('Blossom Street', 40., 1), ('Skeldergate', 150., 1)]
# The walls that hold the bank there, with the water on the right.
QUAYS = {'King Staith': ((-309.3, -628.9), (-273., -722.1)), 'Staith by the Foss': ((9, -570.9), (24.5, -556.6))}

# Parish churches: the middle, the axis from west to east, the length and the
# width over all, and the height of a tower. Those of plan.py come on top.
CHURCHES = [
    ('St Michael le Belfrey', (-285, -110), (.82, -.57), 32, 22, 0.),
    ('St Helen', (-352, -277), (.91, .41), 24, 14, 0.),
    ('St Martin', (-396, -382), (.93, .36), 25, 17, 15.),
    ('St Michael Ousegate', (-266, -541), (.71, -.71), 23, 17, 15.),
    ('All Saints Pavement', (-146, -516), (.88, .47), 23, 17, 17.),
    ('St Crux', (-66, -411), (.89, .45), 24, 15, 0.),
    ('St Mary Castlegate', (-122, -620), (.99, .16), 28, 15, 18.),
    ('St Saviour', (31, -362), (.82, .57), 26, 17, 14.),
    ('St Andrew', (12, -210), (.84, .55), 22, 9, 0.),
    ('St Cuthbert', (206, -207), (.92, .39), 24, 10, 12.),
    ('St Denys', (148, -676), (.96, .27), 24, 15, 0.),
    ('St Margaret', (384, -686), (.86, .51), 24, 13, 12.),
    ('St John', (-456, -589), (1., .02), 22, 15, 13.),
    ('All Saints North Street', (-508, -484), (.82, .57), 27, 17, 0.),
    ('St Martin Micklegate', (-561, -634), (.97, .26), 26, 17, 14.),
    ('Holy Trinity Micklegate', (-690, -697), (.94, .34), 40, 17, 16.),
    ('St Mary Bishophill', (-568, -766), (.83, -.56), 26, 14, 14.),
    ('St Mary Bishophill the Elder', (-452, -760), (.86, .51), 22, 12, 0.),
]

# The wall round the city, from Bootham Bar with the sun to Monk Bar and on to
# where the marsh of the Foss kept it; then beyond the Foss; then beyond the
# Ouse. The bars and posterns lie between two pieces.
WALLS = {
    'Bootham': [(-420, 2), (-402, 24), (-378, 50), (-324, 108), (-298, 138), (-270, 169), (-251, 192), (-232, 208),
                (-172, 155), (-161, 145), (-104, 97)],
    'Layerthorpe': [(108, -101), (117, -106), (144, -148), (156, -171), (227, -162), (245, -155), (256, -163)],
    'Walmgate north': [(467, -543), (491, -658), (494, -682), (503, -711), (513, -739), (514, -793), (510, -826),
                       (506, -834)],
    'Walmgate south': [(496, -845), (463, -912), (441, -927), (351, -950), (258, -967), (220, -974)],
    'Fishergate': [(209, -975), (152, -972), (128, -988), (112, -959), (114, -934)],
    'Skeldergate': [(-281, -977), (-288, -992), (-312, -1006), (-343, -1032), (-388, -1069), (-439, -1026), (-479, -996),
                    (-520, -971), (-555, -944), (-656, -871), (-745, -809), (-803, -767)],
    'Micklegate': [(-815, -757), (-852, -731), (-915, -683), (-878, -606), (-854, -563), (-832, -517), (-822, -505),
                   (-759, -452), (-725, -419), (-683, -382), (-655, -361), (-618, -335)],
    'North Street': [(-608, -326), (-590, -306)],
    'Lendal': [(-561, -259), (-554, -247), (-537, -220), (-516, -191), (-562, -155), (-543, -136), (-503, -89), (-443, -22),
               (-435, -13)],
}
# The stones do not end where the bank does. Some reach into the water: which
# point of a line lies elsewhere for them. By the North Street Postern the tower
# itself stands there. And at the great gates they reach into the tower, whose
# side is 4.6 m from its middle.
INTO_BAR = 4.4
INTO_POSTERN = 5.2
STONES = {
    'Layerthorpe': {-1: (261.7, -167.2)},
}
# And walls without a bank, down to the rivers.
LOW = {
    'Lendal Tower': [(-577, -278), (-561, -259)],
    'Skeldergate Postern east': [(-209, -963.8), (-255.4, -972.6)],
    'Skeldergate Postern west': [(-266.6, -974.6), (-281, -977)],
}
# Towers where a wall ends: on the banks of the Ouse, from which a chain closed
# the river, and smaller ones.
RIVER_TOWERS = [(-579.5, -281), (-606.1, -323.7)]
END_TOWERS = [(-207.5, -963.6), (262.5, -167.8), (467, -543), (114, -934)]
# The great gates besides Monk Bar: the middle of each and the way out of it.
# All had a barbican like that one.
BARS = {
    'Bootham Bar': ((-427.5, -5.), (-.707, .707)),
    'Micklegate Bar': ((-809., -762.), (-.65, -.76)),
    'Walmgate Bar': ((501., -839.5), (.74, -.67)),
}
# How far a bank reaches inside of the wall, where no house stands.
BANK = 15.5

OUSE = [(-1274, 63), (-1166, -77), (-1111, -119), (-1081, -132), (-713, -246), (-579, -308), (-512, -350), (-396, -481),
        (-366, -544), (-347, -592), (-342, -618), (-289, -754), (-185, -951), (-112, -1102), (-3, -1292)]
OUSE_HALF = 27.
# The Foss was dammed at the mills by the castle, and a pool lay above them.
FOSS = [(293, -38), (271, -85), (268, -125), (300, -200), (366, -272), (400, -352), (392, -414), (330, -470), (240, -505),
        (158, -532), (66, -546), (33, -558), (8, -588), (-12, -628), (-19, -663), (-6, -699), (24, -752), (46, -803),
        (52, -858), (40, -940), (30, -985), (-1, -1040), (-3, -1100), (13, -1196)]
FOSS_HALF = [7, 8, 11, 34, 52, 58, 50, 38, 26, 15, 9, 8, 13, 15, 15, 16, 18, 18, 17, 9, 9, 9, 10, 10]
# How they go on where only the eye follows them: a line, half its width at each
# of its points, and whether it is the Ouse. The Foss comes out of wet woodland
# and falls into the Ouse below the castle.
FURTHER = [
    ([(-1274, 63), (-1352, 168), (-1448, 262), (-1530, 318)], [27, 27, 26, 26], True),
    ([(-3, -1292), (66, -1420), (148, -1556), (196, -1720)], [27, 28, 28, 29], True),
    ([(293, -38), (317, 20), (351, 78), (365, 146), (352, 214)], [7, 4.6, 3.4, 2.4, 1.3], False),
    ([(13, -1196), (10, -1240), (-14, -1290)], [10, 11, 12], False),
]
# The roads from the bars into the country, as cart tracks. No one can go there.
ROADS = [
    [(-552, 106), (-628, 176), (-716, 262), (-842, 356), (-1010, 520), (-1160, 742), (-1230, 900)],         # Bootham, to the north
    [(-369, 141), (-318, 222), (-262, 330), (-232, 478), (-160, 690), (-128, 900)],                         # Gillygate
    [(-874, -845), (-938, -938), (-1024, -1042), (-1130, -1204), (-1290, -1390), (-1500, -1580)],           # Blossom Street, to Tadcaster
    [(524, -858), (604, -906), (716, -938), (846, -932), (984, -964), (1094, -958)],                        # Walmgate, to Hull
    [(217, -986), (231, -1050), (226, -1140), (262, -1270), (268, -1430), (318, -1690)],                    # Fishergate, along the Ouse
    [(-262, -962), (-260.9, -974), (-253, -989), (-238, -1012), (-206, -1086), (-150, -1190), (-84, -1330), (-10, -1480), (40, -1690)],   # the bank below Skeldergate
]
# Where people go on from the end of a street: to a gate, to the water, to the
# next street. Half the width comes first.
TRODDEN = [
    (1.5, [(-497, -234), (-506, -249), (-517, -268), (-529, -285), (-534, -301)]),        # Coney Street, to the Ouse
    (1.4, [(178, -451), (187, -462), (191, -474), (196, -489)]),                          # Hungate, to the Foss
    (1.3, [(98, -729), (88, -734), (70, -737), (46, -745)]),
    (1.7, [(215, -957), (214.6, -974.5), (217, -987)]),                                   # through Fishergate Bar
    (1.7, [(-262, -957), (-260.9, -974)]),                                                # through Skeldergate Postern
    (1.2, [(-597, -347), (-604, -341), (-613, -330.5), (-620, -321)]),                    # through North Street Postern
    (1.2, [(338, -657), (340, -640), (351, -622), (354, -598), (345, -566), (335, -535), (332, -511)]),
    (1.4, [(-633, -832), (-645, -842), (-665, -836), (-700, -812), (-735, -789), (-770, -764), (-792, -749)]),  # below the wall to Micklegate
    (1.4, [(118, -389), (128, -383)]),
    (1.6, [(256, -189), (260, -184), (266, -183)]),
    (1.3, [(-62, -716), (-45, -701), (-37, -683), (-33, -664), (-29.5, -643)]),          # from the castle to the dam of its mills
    (1.2, [(1, -647), (14, -651), (31, -665), (47, -691), (61, -715), (88, -734)]),       # and from there to Fishergate
]


def bent(line, half, turns=3):
    """A river without corners, and half its width at each point."""
    p = np.column_stack([line, np.broadcast_to(half, len(line))]).astype(float)
    for _ in range(turns):
        a, b = p[:-1], p[1:]
        p = np.concatenate([p[:1], np.stack([.75*a+.25*b, .25*a+.75*b], 1).reshape(-1, 3), p[-1:]])
    return p[:, :2], p[:, 2]


OUSE, OUSE_HALF = bent(OUSE, OUSE_HALF)
FOSS, FOSS_HALF = bent(FOSS, FOSS_HALF)

# The bridges: the middle of the way over each from end to end, half the width
# between its walls, how much higher its middle is than its ends, and how many
# arches it stands on.
# Houses stood on Ouse Bridge on both sides, and the chapel of St William at its
# west end: on which side, and from where to where along it.
ON_BRIDGE = {'Ouse Bridge': ((1, 1.6, 23.9), (1, 50.2, 72.), (-1, 1.6, 23.9), (-1, 48.6, 72.))}
CHAPEL = 'Ouse Bridge', -1, 48.6, 15.2
# Boats besides those at the staiths: where, and the way they point.
BOATS = [(-352, -668, .36, -.93), (-331, -722, -.36, .93), (-418, -430, .6, -.8), (60, -541, .9, .3), (112, -533, -.9, .2), (240, -480, .8, .5),
         (-196, -905, .47, -.88)]
BRIDGES = {
    'Ouse Bridge': (((-311.5, -582.6), (-383., -599.2)), 3.3, 1.9, 6),
    'Foss Bridge': (((29.4, -547.4), (44.8, -569.6)), 3.2, .5, 3),
}

# What else no house may stand on: the castle, the houses of the friars and the
# hospital, as corners, and what is built there.
CLOSES = {
    'Abbey': [(-458, 15.6), (-497, 50.6), (-564.7, 107.4), (-573, 98), (-626, 33), (-667, -12), (-717, -63), (-764, -115),
              (-797, -190), (-700, -205), (-590, -245), (-535, -160), (-470, -60), (-448, -5)],
    'Minster': [(-306, -96), (-262, -124), (-222, -150), (-196, -176), (-139, -92), (-104, -76), (-84, -80), (-96, -52),
                (-104, -30), (-158, -38), (-170, 10), (-215, 60), (-330, 40), (-352, -62)],
    'Castle': [(-90, -742), (-30, -735), (-4, -790), (6, -900), (-50, -905), (-150, -880), (-196, -850), (-168, -752),
               (-118, -742)],
    'Franciscans': [(-240, -705), (-216, -668), (-172, -650), (-150, -690), (-176, -745), (-222, -800), (-246, -760)],
    'Carmelites': [(12, -426), (84, -424), (112, -404), (134, -440), (96, -500), (48, -498)],
    'Dominicans': [(-640, -392), (-700, -440), (-770, -500), (-806, -560), (-838, -640), (-822, -662), (-778, -606),
                   (-735, -570), (-668, -520), (-630, -470)],
    'Augustinians': [(-420, -318), (-452, -292), (-500, -256), (-520, -290), (-470, -360), (-430, -372)],
    'Hospital': [(-424, -172), (-406, -126), (-416, -60), (-440, -30), (-500, -92), (-540, -140), (-512, -190),
                 (-488, -224), (-452, -250), (-408, -200)],
    'Holy Trinity': [(-735, -693), (-664, -648), (-640, -684), (-610, -716), (-626, -770), (-690, -800), (-765, -750)],
    'Old Baile': [(-452, -905), (-420, -884), (-318, -962), (-286, -975), (-340, -1030), (-388, -1066), (-440, -1024)],
}


# Small gates without one, for the feet and the carts of the quarter.
POSTERNS = {
    'Fishergate Bar': ((214.5, -974.5), (.05, -1.)),
    'North Street Postern': ((-613., -330.5), (-.67, .74)),
    'Skeldergate Postern': ((-261., -973.6), (.17, -.985)),
}

# Height of the ground in metres above the paving of Monk Bar.
LEVELS = [
    (-204, -178, 1.9), (-254, -144, 1.9), (-306, -109, 2.), (-379, -50, 1.9), (-427, -5, 1.6), (-560, 113, 1.2),
    (-300, -190, 1.5), (-356, -241, .6), (-377, -267, .2), (-407, -303, -.6), (-379, -371, -1.2), (-347, -428, -1.7),
    (-291, -494, -2.2), (-250, -549, -2.4), (-211, -589, -3.), (-148, -627, -3.4), (-103, -706, -3.9), (-60, -820, -4.2),
    (-126, -488, -1.9), (-191, -523, -2.1), (-270, -566, -3.), (-313, -583, -3.6), (-80, -444, -1.4), (-48, -414, -1.6),
    (-70, -341, .2), (-99, -289, 1.3), (-100, -381, -.5), (-219, -435, -1.), (-246, -450, -1.4), (-140, -344, .6),
    (-170, -365, .4), (-146, -544, -3.2), (-13, -482, -3.), (31, -550, -5.2), (60, -587, -5.), (158, -646, -4.2),
    (325, -730, -3.2), (475, -825, -2.6), (501, -840, -2.4), (530, -862, -2.4), (0, -370, -1.2), (71, -297, -2.2),
    (98, -264, -2.4), (171, -294, -4.2), (256, -189, -4.8), (126, -384, -4.4), (178, -451, -6.2), (39, -415, -3.),
    (-12, -407, -2.), (-13, -219, .3), (25, -155, -.2), (45, -134, -.3), (102, -206, -1.2), (147, -250, -3.2),
    (-43, -98, .4), (-240, -236, 1.2), (-274, -282, .5), (-330, -313, 0.), (-374, -274, .1), (-399, -210, .5),
    (-414, -178, .9), (-496, -235, -2.6), (-456, -268, -1.4), (-261, -613, -5.2), (-303, -639, -7.6), (-266, -713, -7.6),
    (-214, -632, -4.4), (-210, -660, -4.8), (-382, -599, -4.), (-432, -607, -4.2), (-495, -609, -2.4), (-583, -597, .2),
    (-657, -624, 2.6), (-722, -668, 3.6), (-797, -752, 3.4), (-809, -762, 3.3), (-880, -853, 3.6), (-424, -642, -4.8),
    (-366, -747, -5.4), (-334, -805, -5.4), (-277, -905, -5.6), (-262, -960, -5.4), (-449, -528, -5.6), (-474, -478, -5.8),
    (-510, -432, -5.6), (-598, -348, -5.), (-578, -494, -3.4), (-657, -525, -1.6), (-724, -574, .6), (-792, -636, 2.4),
    (-830, -704, 3.2), (-634, -676, 2.), (-575, -712, 2.4), (-537, -712, 2.2), (-490, -749, 1.4), (-445, -828, .8),
    (-427, -863, .6), (-388, -825, -1.6), (-548, -772, 3.), (-633, -832, 3.4), (-306, -944, -2.5), (-380, -1000, 1.),
    (-690, -730, 3.4), (-730, -480, -1.5), (-1000, -600, 0.), (-700, -1000, 2.), (-1000, -900, 3.), (-900, -300, -5.),
    (-700, -150, 0.), (-650, -30, .5), (-420, 250, .8), (350, -600, -4.), (450, -650, -3.), (300, -850, -3.),
    (350, -1000, -3.2), (214, -880, -3.4), (100, -760, -4.), (110, -850, -4.2), (130, -1050, -4.), (560, -560, -4.),
    (560, -900, -2.4), (450, -300, -4.), (300, -60, -4.5), (380, 0, -4.), (230, -100, -3.), (160, -120, -2.),
]
# The water of the Ouse, of the pool that the castle mills hold back, and of the
# Foss below them, whose dam lies so many metres along the line of the Foss.
OUSE_WATER, POOL_WATER, FOSS_WATER, DAM = -9.6, -7.7, -9.4, 905.


def middles():
    """The middle of every street, where its gutter runs."""
    return [np.array(line, float) for _, _, _, line in STREETS]


def tracks():
    """Where carts go. A wide street has room for two beside each other."""
    out = []
    for _, _, wide, line in STREETS:
        if wide >= 9.:
            out += list(sides(line, .44*wide))
        elif wide >= 5.:
            out.append(np.array(line, float))
    return out


def passages():
    """The open ground under and before each bar, as under Monk Bar."""
    out = []
    for at, way in BARS.values():
        way = np.array(way)/np.hypot(*way)
        turn = np.array([[way[1], -way[0]], way])
        for q in (((-1.9, -4.6), (1.9, -4.6), (1.9, 4.6), (-1.9, 4.6)), ((-2.35, 4.3), (2.35, 4.3), (2.35, 16.3), (-2.35, 16.3)),
                  ((-1.72, 16.), (1.72, 16.), (1.72, 18.4), (-1.72, 18.4)), ((-4.4, -4.5), (4.4, -4.5), (5.6, -9.4), (-5.6, -9.4))):
            out.append([tuple(np.array(p)@turn+at) for p in q])
    return out


def masonry():
    """Where walls of stone stand round the city, without those by Monk Bar."""
    out = {}
    for name, line in WALLS.items():
        line = list(line)
        for k, p in STONES.get(name, {}).items():
            line[k] = p
        out[name] = line
    del out['North Street']
    out |= {k: list(line) for k, line in LOW.items()}
    for gates, reach, into in ((BARS, 12., INTO_BAR), (POSTERNS, 8.5, INTO_POSTERN)):
        for at, way in gates.values():
            at, side = np.array(at, float), np.array([way[1], -way[0]])/np.hypot(*way)
            for line in out.values():
                for k in (0, -1):
                    if np.hypot(*(np.array(line[k])-at)) < reach:
                        line[k] = tuple(at+side*np.copysign(into, (np.array(line[k])-at)@side))
    return out


def pieces(line, long=8., thick=.605):
    """Where the pieces of a wall lie: for each stretch of its line the
    beginning, the way along it, their number and their size.

    A piece that is made to fit is also thicker or thinner. At a bend both run on
    until their outer faces meet, as thick as each is there."""
    line = np.asarray(line, float)
    u = np.diff(line, axis=0)
    u /= np.hypot(*u.T)[:, None]
    turn = np.arccos(np.clip((u[1:]*u[:-1]).sum(1), -1., 1.))
    more = np.zeros((len(u), 2))
    for _ in range(16):
        far = np.hypot(*np.diff(line, axis=0).T)+more.sum(1)
        n = np.maximum(1, np.floor(far/long)).astype(int)
        n += far*far > n*(n+1.)*long*long  # as near to its own size as can be
        size = far/n/long
        for i, a in enumerate(turn):
            h, g = thick*size[i], thick*size[i+1]
            if a > .16:
                more[i, 1], more[i+1, 0] = (g-h*np.cos(a))/np.sin(a), (h-g*np.cos(a))/np.sin(a)
            else:
                more[i, 1] = more[i+1, 0] = thick*np.tan(.5*a)
    return [(line[i]-u[i]*more[i, 0], u[i], int(n[i]), float(size[i])) for i in range(len(u))]


def outline():
    """The city within its walls and waters, as one polygon."""
    names = ('Bootham', 'Monk', 'Layerthorpe', 'Walmgate north', 'Walmgate south', 'Fishergate', 'Skeldergate', 'Micklegate',
             'North Street', 'Lendal')
    own = dict(WALLS, Monk=plan.WALL_NW+plan.WALL_SE)
    return [p for name in names for p in own[name]]


def sides(line, wide):
    """The two sides of a street, corner for corner of its middle: first the one
    on the left of whoever walks along it."""
    p = np.asarray(line, float)
    d = np.diff(p, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]
    n = np.stack([-d[:, 1], d[:, 0]], 1)
    both = np.concatenate([n[:1], n[:-1]+n[1:], n[-1:]])
    first = np.concatenate([n[:1], n[:-1], n[-1:]])
    both /= (both*first).sum(1)[:, None]
    half = .5*np.broadcast_to(np.asarray(wide, float), len(p))[:, None]
    return p+both*half, p-both*half


def band(line, half):
    """A strip along a line as one polygon."""
    a, b = sides(line, 2.*np.asarray(half, float))
    return list(map(tuple, a))+list(map(tuple, b[::-1]))


def joints():
    """The ends of the streets of the first quarter, which were closed while the
    city went no further."""
    p = plan
    return [p.OGLE_N[1:]+p.OGLE_S[:0:-1], p.ALDWARK_N[1:]+p.ALDWARK_S[:0:-1], p.PETERGATE_N[2:]+p.PETERGATE_S[:1:-1],
            p.COLLIERGATE[2:]+p.KINGS_COURT[:1:-1], [p.PATRICK_N[1], p.PATRICK_N[2], (-144., -336.), (-157., -326.)],
            p.SWINEGATE_N[2:]+p.SWINEGATE_S2[:0:-1], p.SILVER_N[1:]+p.SILVER_S[:0:-1], p.FEASE_W[1:]+p.FEASE_E[:0:-1],
            p.DAVY_N[1:]+p.DAVY_S[:0:-1], p.FINKLE_W[2:]+p.FINKLE_E[:1:-1]]


def passage(name, wide=0., front=.8):
    """The corners of the ground of a gate, wider by so much on both sides."""
    at, d, long, deep = GATEWAYS[name]
    d = np.array(d)/np.hypot(*d)
    back = np.array([-d[1], d[0]])
    return [tuple(np.array(at)+d*s+back*t) for s, t in ((-wide, -front), (long+wide, -front), (long+wide, deep), (-wide, deep))]


def strips(gates=True):
    """The ground of the streets of this plan, with or without that of the gates
    between their houses."""
    import swims             # which asks this plan where the rivers are
    out = joints()
    for _, _, wide, line in STREETS:
        out.append(band(line, .5*wide))
        # Where two streets meet at an angle no corner is left between them.
        for p in line:
            a = np.arange(12)*np.pi/6
            out.append([(p[0]+.49*wide*np.cos(q), p[1]+.49*wide*np.sin(q)) for q in a])
    return out+passages()+[band(line, half) for line, half, _, _ in BRIDGES.values()]+list(PLACES.values())+list(
        swims.places().values())+[passage(name, -.12) for name in GATEWAYS if gates]


def church(row):
    """The corners of the ground of a parish church, and how it lies."""
    _, middle, along, long, wide, _ = row
    a = np.array(along, float)/np.hypot(*along)
    b = np.array([-a[1], a[0]])
    c = np.array(middle, float)
    return [tuple(c+a*s*.5*long+b*t*.5*wide) for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def walk(gates=True):
    """Everything that is open to the feet of a man, this plan and the other."""
    return plan.free()+strips(gates)
