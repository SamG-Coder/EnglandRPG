# York, the road and the village, looked at from the height of the eyes

[York as a scene](york.md) · [What stood there](../history/york.md)

On 30 December 2026 we put a grid of 25 m over the city. It has 688 spots that one can walk to, 489 of them within 14 m of a street. At each of these we took four pictures in the game at half past ten in the morning, along the street, back, and to both sides, and looked at them side by side.

| Where | What was wrong | Cause | Mended |
| --- | --- | --- | --- |
| Every narrow street with houses of the stock, first seen in the Shambles, Feasegate and Jubbergate | The picture went black when he turned towards the houses, because the lens stood in one of them. Whoever was behind a house could see him through it | The game knew only the walls of things that stand once. 2,500 houses, the churches, gates, walls and fences of the city are copies | Yes. The scene brings boxes for them, `site.solids`, from [`solids.py`](../../tools/city/solids.py) and `House.solid` |
| St Andrewgate at (-94, -284), Bedern at (-52, -82), King's Court at (-113, -313) | A house stood across the mouth of the street, and one could walk through its walls | The rows of the first quarter are older than the streets behind them | Yes. A house that has more than a fifth of its ground in a street gives way, `City.yields` |
| Ten more houses, such as Feasegate at (-251, -404) | A corner stood in the open street, and one walked through it | The same | Yes. The ground of every house is shut |
| Micklegate Bar at (-821, -771), and the other gates that are copies | One could walk into the stone beside the passage | The open ground before a gate is wider than its walls leave it | Yes. `solids.footprints` shuts what their stones take |
| Walmgate at (530, -862), Blossom Street, Bootham, Gillygate and ten more ends of streets | A field gate between two short fences stood alone in a meadow | Nothing went on beside it | Yes. Dead hedges lead on from both sides, `York.hedged` |
| Girdlergate at (-107, -297) and many ends of rows | A plastered end wall five metres wide without a single stud, like a sheet hung up in a frame | One of the drawings for end walls, `blind`, had no studs at all | Yes. They stand 1.3 m apart now |
| Blake Street at (-414, -178) and every other place where a gutter ends | The bed of the gutter stopped in the air like a cut sheet, 8 cm above the ground | The ground makes room for the bed, and half a metre past its end as well. The bed went under in a single step | Yes. It runs on for 80 cm, closes and sinks into the ground, `mire.drawn_out` |
| Every paved street that does not run straight north or east | The paving met the gutter in teeth half a metre deep | Paving is laid in squares of half a metre | Yes. Beside a gutter the stones are pitched one by one as far as its bank, in `setts.lay`. That takes about 115,000 copies more in the whole city |
| King's Court at (-109, -288), the castle green at (-94, -725) | Plates of mud stood up from the ground with black edges | Each piece of mud is flat below, and the ground falls away under some | Yes. Where more than 3.5 cm would hang none is laid, in `mire.lay` |
| Micklegate at (-816, -778) and three more gates | The bed of a gutter hung over the ditch outside, up to 1.8 m high. We found it by numbers, not in a picture | The bed followed the land as it is without the ditch | Yes. It never lies higher than the ground, `mire.stretch` |
| The castle yard at (-119, -855) and some yards behind houses | Two hay stacks as smooth as stones | A turned shape with some wisps on it | Yes. Their skin is 7,800 stalks now, `garden.stack` |
| The castle green, the way to the castle, Monkgate outside the bar | One was stopped in the open by nothing | The map of the streets ends there | Yes. [`bounds.py`](../../tools/city/bounds.py) sets a fence wherever the check of the borders finds nothing |
| Water Lanes at (-230, -697), and 31 more copies of churches, friaries, walls and sheds | The lower corner of the friars' church stood 60 cm above the ground, and one looked under it. Of a wall by the river 5 m were in the air | A copy has a level foot, and the ground falls away under it | Yes. [`footing.py`](../../tools/city/footing.py) builds the wall on down. It leaves out hurdles that hung over a bank, 58 pieces |
| Castlegate at (-104, -709), Water Lanes at (-274, -704), Toft Green | A single panel of fence stood in a meadow | Our first check of the borders took nettles for a reason to stop | Yes. What grows on the ground and beasts no longer count, so the fence goes on |
| Micklegate at (-634, -620) and two more shops | Two traders stood on one spot, or a trader far from those who bought from him | The front of a shop had been built anew, and only one of them was moved | Yes. `people.shops_again` moves both |
| The far end of the lane to the village at (239, 190) | A slab of turf with a black gap under it | The ground of the city and that of the lane differ by a hand there | No. He goes over to the road long before he gets there |
| Bishophill at (-546, -760) | A straight line down the middle of the street, dark on one side | None. It is the shade of a roof in the morning sun | Not a fault |

What the scan of the finished scene reports as maps drawn out by factors of thousands are the bevels of squared timbers and iron, a few millimetres wide. We took 27 pictures of the nine worst of them from one to four metres away, at Monk Bar, in Coney Street, Tanner Row, Nessgate and Castlegate, at Micklegate Bar, under awnings and in the Minster, and saw none.

## The road

We walked it in steps of 25 m, 64 spots with four pictures each. Ground, ford, bridge and moor were in order, and the pale spot in the hollow is the ford itself.

| Where | What was wrong | Cause | Mended |
| --- | --- | --- | --- |
| At the end of the first lane, at (425, -150), and in seven bends | One could leave the road through gaps in what stops him and walk to the end of the map | The boxes came from two grids of different size, and in a narrow bend the room beside the road falls to nothing at one line | Yes. `wood.stops` follows the ground that he can reach, and `test_road.py` walks it. 83,000 m² are within reach now, not 594,000 |

| By the river at (-336, 94), on the heath at (-447, 204), on the slope at (-63, -116), and smaller gaps | Grass went on between two bushes, and there he was stopped by nothing | Nothing had been planted in the gap | Yes. [`gaps.py`](../../tools/way/gaps.py) closes them with dead hedges of cut thorns, as was done then |

## The village

| Where | What was wrong | Cause | Mended |
| --- | --- | --- | --- |
| Everywhere but at five houses | Bare lawn, like a golf course | The plots of the story had never been built | Yes. [The other holdings](holding/tofts.md) |
| All round, from (-201, -327) to (197, 165) | He was stopped in the open by nothing, and beyond lay bare lawn as well | There the map ended | Yes. A bank with a dead hedge and thorns, and behind it stubble, sheep, far hedges and farmsteads |
| The western horizon, seen from (-184, -20) | A flat dark board stood against the sky | The land beyond the lane to York lay higher than the hill of the village and ended in the air | Yes. It goes under the hill at its rim, `Lane.sinks` |

## The check of the borders

`python tools/edges.py SCENE.json [ADDITION.json ...]` walks over all that one can reach in a finished scene. Where that ends there has to be something at the height of a man within 80 cm, or a wall three metres high within 3.6 m, or water, or a slope too steep to climb. It lists every stretch where nothing is.
