# York, the road and the village, looked at from the height of the eyes

[York as a scene](york.md) · [What stood there](../history/york.md)

On 30 December 2026 we put a grid of 25 m over the city. It has 688 spots that one can walk to, 489 of them within 14 m of a street. At each we took four pictures in the game at half past ten in the morning, along the street, back, and to both sides, and looked at them side by side. The other 199 lie in yards and lanes, in the castle and by the rivers.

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
| The castle yard at (-125, -834) and at (-33, -833) | Bits of fence stood round the hay and the timber | The boxes round them were larger than what one sees, so the check of the borders fenced the rest | Yes. The boxes fit now. The hay lies in a pen of hurdles, `masons.pen` |
| The gate of the castle at (-44, -747) | A fence with gaps, one panel half as high as the next | Panels were set piece by piece, and short ones drawn out in every direction | Yes. Where two nearly meet they are joined, `bounds.joined`, and there are panels of seven lengths |
| The ground before the castle at (-55, -731) | Twenty metres of trodden earth from fence to fence | All of it counted as street | Yes. Where nobody goes the grass comes back, `Plan.beside_the_way` |
| The back lanes, such as at (203, -854) | Not a blade at the foot of the fences | A lane is walked on, and nothing was sown where one walks | Yes. Nettles, waybread and rough grass in a strip a hand wide, `Growth.fence_feet` |
| The slip at the end of Water Lanes, at (-269, -729) | A smooth slope of earth into the river | It was kept free of paving, and nothing else lay on it | Yes. Stones thrown on it, and sedge and grass on the cut banks, `York.strands` |
| St Andrewgate at (5, -194) | Leaves of a burdock reached through the wall into a room | Weeds of every size stood equally close to a wall | Yes. Each keeps as far off as it is wide, `growth.WIDE` |
| The chambers over most halls | Beside the stairs stood a smooth block as high as the room | The hood of the hearth goes up through it, and it was only a plastered sheet | Yes. It hangs on a frame of posts and rails, `within.shaft` |
| One door in six outside the first quarter, such as at (-389, -45) | He came as far as the threshold and no farther. Of 2,804 houses 840 had something inside that he could not get to | What stops him was drawn on squares of 25 cm there, and our check asked for less room than he takes. Casks and wood stood before 58 doors besides | Yes. The squares in the houses are half as large, `Earth.indoors`, and `household.out_of_reach` walks in from the street at his true width |
| The bank of the Foss at (-10, -590) | Beds of cabbages on a slope as steep as a roof | The plots go down to the water, and nobody had asked how steep the ground is | Yes. Beds need nearly level ground |
| The Minster yard at (-332, -63) | Black slits between the pieces of its wall | A piece is 3 m long, and the gap between two gates seldom a multiple of that | Yes. The pieces are as long as they have to be |
| The Minster yard at (-202, -111) and 22 more trees | Boards nailed together round the trunk of a tree | The check of the borders did not know the trees, and fenced the ground on which they stand | Yes. They count as something that stops him |
| Outside Monk Bar at (85, 97) | A dark line across the road, a step of 15 cm | There the strip begins that the city shares with the road to the village, and nobody had fitted the two | Yes. It is eased onto the ground, `City.eased` |
| Micklegate at (-634, -620) and two more shops | Two traders stood on one spot, or a trader far from those who bought from him | The front of a shop had been built anew, and only one of them was moved | Yes. `people.shops_again` moves both |
| The hall in the castle at (-110, -865) | Its foot hung 14 cm above the ground | A footing followed its wall only to the nearest five degrees | Yes. It takes the direction of the stones, `footing.faces` |
| The far end of the lane to the village at (239, 190) | A slab of turf with a black gap under it | The ground of the city and that of the lane differ by a hand there | No. He goes over to the road long before he gets there |
| Bishophill at (-546, -760) | A straight line down the middle of the street, dark on one side | None. It is the shade of a roof in the morning sun | Not a fault |

What the scan of the finished scene reports as maps drawn out by factors of thousands are the bevels of squared timbers and iron, a few millimetres wide. We took 27 pictures of the nine worst of them from one to four metres away, at Monk Bar, in Coney Street, Tanner Row, Nessgate and Castlegate, at Micklegate Bar, under awnings and in the Minster, and saw none.

## The road

We walked it in steps of 25 m, 64 spots with four pictures each. Ground, ford, bridge and moor were in order, and the pale spot in the hollow is the ford itself.

| Where | What was wrong | Cause | Mended |
| --- | --- | --- | --- |
| At the end of the first lane, at (425, -150), and in seven bends | One could leave the road through gaps in what stops him and walk to the end of the map | The boxes came from two grids of different size, and in a narrow bend the room beside the road falls to nothing at one line | Yes. `wood.stops` follows the ground that he can reach, and `test_road.py` walks it. 83,000 m² are within reach now, not 594,000 |
| By the river at (-336, 94), on the heath at (-447, 204), on the slope at (-63, -116), and smaller gaps | Grass went on between two bushes, and there he was stopped by nothing | Nothing had been planted in the gap | Yes. [`gaps.py`](../../tools/way/gaps.py) closes them with dead hedges of cut thorns, as was done then |
| Beside the road at (90, -15) | The ground was torn, with black patches in the cut | In a bend the ground belongs to the road on both sides of it, and where the two met a wall of half a metre stood | Yes. What the road does to its sides fades out before that line, `Land.room` |
| Along the whole road, 4,000 spots by the numbers, such as (-256, 71) | A coarser sheet of the ground came up to 9 cm through the finer one | In a hollow its large cells go straight across | Yes. They sag there, `Land.sag`. 1,086 spots of up to 8 cm are left, most of them below 3 cm |
| The piers of the bridge over the Derwent | Blocks as sharp as if cut yesterday | Plain boxes with a bevel | Yes. Every arris is rounded, more at one corner than at the next |
| The path at (-130, -22) | One dark triangle as large as a foot | The ground is drawn in cells of half a metre there, and one of them turns away from the morning sun | No. It lies 3 m beside the way |

## The village

| Where | What was wrong | Cause | Mended |
| --- | --- | --- | --- |
| Everywhere but at five houses | Bare lawn, like a golf course | The plots of the story had never been built | Yes. [The other holdings](holding/tofts.md) |
| All round, from (-201, -327) to (197, 165) | He was stopped in the open by nothing, and beyond lay bare lawn as well | There the map ended | Yes. A bank with a dead hedge and thorns, and behind it stubble, sheep, far hedges and farmsteads |
| The halls of seven holdings, such as east-3 and west-8 | Nettles grew on the floor | Weeds stand at the foot of a wall, and nobody had said on which side | Yes. None stands within a house, `Commons.roofed` |
| The western horizon, seen from (-184, -20) | A flat dark board stood against the sky | The land beyond the lane to York lay higher than the hill of the village and ended in the air | Yes. It goes under the hill at its rim, `Lane.sinks` |

## The check of the borders

`python tools/edges.py SCENE.json [ADDITION.json ...]` walks over all that one can reach in a finished scene. Where that ends there has to be something at the height of a man within 80 cm, or a wall three metres high within 3.6 m, or water, or a slope too steep to climb. It lists every stretch where nothing is.
