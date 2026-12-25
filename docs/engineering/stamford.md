# Stamford Bridge as part of the way

[What we know of it](../history/stamford.md) · [The way](way.md) · [York as a scene](york.md)

The village at the river stands between stations 938 and 1075 of the road, and its mill 145 m up the river. `tools/way/make.py` builds it with the way, so nothing extra has to be run.

| File in `tools/way` | What it makes |
| --- | --- |
| `stamford.py` | where everything stands, the green, landing, ford, gardens and hedges, the sheet of the river, what stops him, floors, rooms, seats, smoke and light |
| `yards.py` | the land of the way with level floors, paths, trodden places and garden beds, and the slanting weir |
| `mill.py` | the mill with wheel, gear, stones and hopper, its race and the weir |
| `chapel.py` | the chapel and the hermit's cell |
| `homes.py` | four closed houses, the ale house with its room, the common oven |
| `doorsteps.py` | what stands before each house |
| `boulders.py` | fourteen river stones of about 3,000 corners for the weir, the ford and the bank by the mill, eight squared pieces of chalk for the corners of the houses, and clods for the beds. All of them lie as copies |
| `test_stamford.py` | whether he can get everywhere, the limits, no two houses alike, a wheel that touches nothing |

It uses the kits that are there: crucks, daub and straw of the village's houses (`tools/city/cottage.py`), York's fronts, tiles and stones, furniture and goods. It brings no texture of its own.

## Where to change things

- `path.HOMES` holds the level places. `stamford.HOMES` finds them by their middle, so a place can move by some metres without another change.
- A house of the kit is one entry in `homes.CLOSED`: length, depth, holes, clay, straw, age. A test refuses two with the same length, slope, colour or vent.
- `stamford.GARDENS`, `BOUNDS`, `ground` hold gardens, hedges and paths.
- `Land.yards` are places to which he can go besides the road. `fence.py` puts a dead hedge round them.

## The wheel

`src/motion.rs` has a channel `wheel`: a part turns about `pivot` and `axis` by `degrees` in each second in which the mills grind. They grind by daylight and on no day of rest (`Moment::grinds`). When they stop, the wheel runs out within 20 seconds. A scene without such a part pays nothing for it. Any part that stands once can have a motion: `city.motions[name] = dict(channel='wheel', …)`.

The picture's memory of light does not count the wheel as a change. Otherwise the whole picture would forget its light as long as the mill grinds.

## Levels of the water

Metres of the way, distances up the river from the bridge.

| | |
| --- | --- |
| Pond above the weir | -47.88 |
| River below it | -49.15 |
| Crest | at 150 m by the mill, .62 m farther up for each metre away from it, at 165 m on the other bank |
| Race | 11.9 to 13.1 m left of the middle, from 144.3 to 153.2 m, sluice at 150.55 m |
| Wheel | shaft at (-250.3, 262.8), height -47.21, radius 2.02, 0.92 wide, seven turns in a minute |

What grows at the water between the bridge and the weir is in `stamford.waterside`: sedge and rushes at the edge, long grass on the bank, and gaps at the bridge, the landing and the ford.

## Against photographs

One round on 25 December 2026. The pictures on Wikimedia Commons that help most show the mill and the weir at Buttercrambe, farther up the same river, and its banks: [mill and weir](https://commons.wikimedia.org/wiki/File:Mill_and_weir_at_Buttercrambe_-_geograph.org.uk_-_7609773.jpg), [weir](https://commons.wikimedia.org/wiki/File:Buttercrambe_Weir_-_geograph.org.uk_-_7609774.jpg), [bank near Derwent Dale Farm](https://commons.wikimedia.org/wiki/File:Riverbank_near_Derwent_Dale_Farm_-_geograph.org.uk_-_8043031.jpg). Nothing of them is on our sheets.

| Photograph | Ours before | Now |
| --- | --- | --- |
| The bank is green down to the water, with reeds and long grass | bare earth for a metre above the water | sedge, rushes and long grass, bare only where people and cattle go down |
| A wall holds the bank beside the mill, and the mill stands with its foot in the water | bare earth stood upright beside the race | a wall with coping stones |
| Trees and bushes hang over the river on both sides | single alders and willows on top of the bank | the same. **Open** |
| Duckweed covers the still pond | open water | the same. Whether a pond had so much of it in 1368 we do not know. **Hold** |

## For people

`assets/life/stamford-places.json` has doors, places of work, beds and seats with the way one looks. The build writes it. No one lives here yet.
