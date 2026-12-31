# The way as a scene

[What lies there and how we know](../history/way.md) · [York as a scene](york.md) · [The village](holding/README.md)

The land between the village and York, 1,476 m of road with 1,300 m of them in no other scene. Everything in it is made from numbers by [`tools/way`](../../tools/way/make.py), on top of the builder of York in `tools/city`.

## Make it again

~~~powershell
node tools/way/trees.mjs D:/TreeGen out/way/trees
python tools/way/make.py out/way out/holding/village
python tools/way/trods.py out/way out/holding/village
python tools/city/whole.py out/york out/holding/village
~~~

The first line needs a checkout of TreeGen and is needed once. The second writes `way.json` with its payload, and `lane-a.json` with `lane-a.bin` for the village. The third writes `trods.json` for the village. The fourth gives York its end of the way, and wants the trees of the first.

| File | What it makes |
| --- | --- |
| `way.py` | the line of the road, its stations, the river, the stream, and how the three places lie to each other |
| `path.py` | what the road is at each of its nine places: width, depth, sides, wheel lines, puddles, the ways beside it, and the works of older people |
| `relief.py`, `far.json` | heights from the survey, and rougher ones for the country beyond 4 km |
| `country.py` | the open fields far from the road, the same for York: furlongs, their strips, and what each of them carries |
| `trods.py` | how the tracks of the village go on where the prepared scene ends them |
| `land.py` | how high the ground lies after all that, what covers it, and the earth as sheets |
| `water.py` | river with weir, stream, ponds, puddles and the ditch of lane B |
| `shores.py` | where he can wade and swim: the shore and the level of each water, and the boxes that keep all others out of it |
| `fence.py` | where his ground ends, dead hedges and the pale of the park |
| `chalk.py` | the map of broken chalk, for the loose stones |
| `rubble.py` | broken chalk, field stones, the stones and the froth of the brook, roots and heather, and where each of them lies |
| `turf.py` | short turf blade by blade beside the road, the tufts at its edge, and water cress |
| `charts.py` | measures how far a map is drawn out on a piece |
| [`floor.py`](../../tools/city/floor.py) | the maps of leaf litter and dark earth, and loose leaves. York uses them too, for the floors of its houses |
| `heat.py` | where the ground along the road is sharp, as a picture and a list |
| `repeats.py` | which surfaces of a scene show the same piece of their map again and again |
| `wood.py` | where every tree, bush, fern and patch of grass stands, and what stops him |
| `lane.py` | the two sunk lanes for the two places at the ends |
| `bridge.py` | the bridge over the Derwent |
| `stamford.py` and six more | the village at the river, its mill and weir: [Stamford Bridge](stamford.md) |
| `trees.mjs` | ash, birch, alder, old blackthorn, holly, bracken, fern and bramble from TreeGen |

## Three places and one road

All three have north at +Y and differ by a shift only. Metres in the way are the metres of the village and (730, -209, 40), or those of York and (-716, 4, -46.8).

| | Station on the road | In the village or in York |
| --- | --- | --- |
| Lane A begins | 0 | village (-192, 114) |
| Lock A | 37 to 96 | village (-223, 117) to (-259, 70) |
| Lock B | 1286 to 1330 | York (200, 200) to (158, 186) |
| Ridge, first sight of York | 1401 | York (115, 134) |
| Lane B ends | 1448 | York (85, 97) |

The strip of a lane is 52 m wide. `lane.py` makes it for both places from the same numbers, so its corners are the same but for the shift. Every tree and tuft belongs to a small square of land and takes its random numbers from there. It does not matter which part of the land is made, or in which order.

The village is a prepared scene that nobody builds again for this. Its lane comes as an annex like the yard ([annex.rs](../../src/scene/annex.rs)), which a cast names under `land`. An annex can bring plants and pieces of its own that lie in many places, can have an outline within which the old ground goes 4 m down and new heights count, and can make the map of heights larger. That outline goes round the cells of a fine grid and has to stay a cell of the old ground inside of the strip, or one looks through a slit under the land. For a while it left out half of the road behind the first bend, where the old field then stood in the way as a brown wall. Past the end of the strip `Lane.beyond` lays the ground that somebody on a horse sees over the bushes. `Lane.settled` eases its start and its sides onto the old ground, where the two differ by up to a hand. `test_lane.py` checks it.

`trods.py` writes a second annex for the village, `trods.json`. Three of its tracks ended in the grass as if cut off. Two go on now, over the hill to the north and along the floor of the dale, until the grass has taken them, and at the pond the beasts have a way down to the water. A footpath leads from the gate of the churchyard down to the lane. Each piece takes height, colour and turf from the old ground under every one of its corners and lies a finger above it.

Two more things in it mend what the prepared scene shows. `joined` covers the line on which the strip of the way begins. The meadow and the road went over it with a straight edge, brown on one side and chalk on the other. Now there are 19 m on which one turns into the other. `colonies` puts rough grass round the quaking grass and the harebells of the meadow, which stood alone on a smooth lawn. `test_trods.py` checks both.

The two pictures at one spot of a lock are the same but for the grain, because everything that knows where it is knows it in the same metres:

- `site.stands` is where the zero of a place lies, seen from that of the village. Clouds, their shade and the gusts of wind add it to every position ([cloud_layer.glsl](../../shaders/cloud_layer.glsl), [breeze.comp](../../shaders/breeze.comp)). Whoever exchanges two places has to exchange it with them.
- `Lane.behind` gives York and the village the trees that look over the hedges from beyond their strip, and the nearest bushes past its end. For York that includes those of the Wolds that stand against the sky (`Lane.skyline`), and `Lane.hills` puts one cover of crowns below them.
- The cobbles of the causeway have the look 0 in York. With a look of its own a stone takes its colour from the metres of York, and that would be another colour than in the way.
- The maps `litter` and `loam` say `"layer": "soil"` in `way.surfaces.json`. Without it the picture takes them for something else, and in the shade they turn grey beside the real soil.
- Near the road the chart of the ground is drawn `floor.FINER` as fine as in the village. The two maps count that in: `litter` comes again after 1.8 m and `loam` after 1.9 m. They were 0.56 m and 0.43 m wide at first, and one saw their seams as scales all over the road. They keep to 1024 texels, because the game takes at most 512 MiB of maps from one place, those of its trees included. `build.roomy` adds them up and refuses more.

Ten places in each lock, four directions from each, at 1.6 m and 2.6 m, 1280 x 720 with DLSS 5. Mean difference of a pixel in steps of 255, and the largest one of a field of 16 x 16 pixels:

| | Mean | Largest field |
| --- | --- | --- |
| Lock A, two takes of the way, a few pictures apart | 1.85 | 56 |
| Lock B, the same | 1.56 | 31 |
| Lock A, the way and the village | 1.91 | 25 |
| Lock B, the way and York | 1.13 | 35 |

## How a place gets its shape

`Land.form` makes a height in this order, and every later step sees what the earlier ones left:

1. `base`: the survey, the flattened vale, and close to the lanes the ground of the village or of York.
2. `worked`: ridges of the plough, the barrow, the old bank and ditch, ponds, the steps of the sheep, level places for houses.
3. `carve`, once for every `Track`: the ways beside the road first, the road last. A row of a track says for each side of its own how wide, how steep and how high it is there. `wave` changes that along the line, with other numbers for the left and the right.
4. `wheels`: each `Strand` is a pair of wheel lines or a path beside the middle of the road, with a use between nought and one. The open top has five and the moor eight. A rut is about 22 cm wide at half its depth and at most 5 cm deep, with crumbled sides. `Strand.cut` lets it run out over 4.5 m before the ramp of the ford (`path.RAMP`). Then the stones of the causeway and the ditch.
5. `sod`: the turf ends in a ragged step of 3 to 7 cm. `sheets` cuts the cells there three times finer (`ragged`), else the step would be a gentle slope.
6. `brooks`, `washed`, `stand`: stream, river and puddles. `stepped` works out the brook once, in steps of 5 cm: level, speed, width, bend, depth and the rows of stones. Where wheels go through it (`fords`), its bed is flat and shallow enough to wade.

It gives back not only the height but also what made it so (`bare`, `rut`, `wet`, `plough`, `free` and so on). `cover` takes the colour from that, and `wood.py` takes from it where something may grow. `free` is the distance to the next spot where people go.

`Land.near` says how fine the sheets have to be: metres from the nearest wheel line, path or bank, not from the middle of the road. The finest cells are 12.5 cm.

`fence.Room` says how far he can go on each side and what stops him there: a dead hedge, the pale, thicket or water. The barriers, the thickets and the pieces of the hedges all follow that one line.

## Rock, turf and running water

A steep face takes no map from above. The ground is unrolled from the middle of the road to both sides (`Land.unrolled`), so a metre of the map is a metre along the bank. Every stone and every side of a piece of rock has a chart of its own. Where a triangle of the ground is still too steep for its map, `charts.turned` gives it one from its own side. `charts.check` measures it at the end of each build: at most 1.5 to 1, or shorter than 5 cm. Soil and turf are drawn 2.3 times finer near the road than in the village, since the blades in that map are up to 9 mm wide at its own size.

The sides of the cutting have grown over. `path.scars` puts small bare places into them, 9 to 17 m from each other, where `Land.carve` finds a side at least 0.3 m high; `Land.sod` gives each the same ragged step as any other edge of the turf. Where a side is steep, `turf.lie` sets longer tussocks. The map `open-chalk` of the loose stones goes to the village with lane A as a chart of the annex.

Running water has its chart along the stream, in units of 2.14 m, and its corners hold the speed where other pieces have their roughness, 1 for 2.5 m a second. `flowSlopes` in [visibility.glsl](../../shaders/visibility.glsl) lets short waves ride with it, in two copies that start again in turn every 0.7 s, so that the difference in speed between middle and bank does not draw them out into streaks. Over a shallow bed other waves stand still. Where that value is nought the water is a pond and goes the old way.

On each side `water.shores` looks for the bank, so that the sheet ends within it. Its rim goes down into the ground, and its ends lie below the water of the spring and of the river. The lit point of round ground is not raised where running water stands over it (`runs` in the shaders), else the shallow shore would have a black edge.

`Land.surface` gives the height of the water. Beside its bed it already stands as low as the pool below the next row of stones, else a sheet of water would lie across the hollows of the road.

Along the stretches in `land.SUNK` `Land.sloped` lays the banks back before that. Their angle goes from 28 to 46 degrees with the place, and what has come down lies at their feet. The ground is one sheet of heights in cells of 12.5 to 50 cm, and a wall in it pulls the cells and their maps into long pleats. In the last lane the ditch had been cut into a bank that already began before it, and stood at 86 degrees.

[`heat.py`](../../tools/way/heat.py) finds such places. It reads the finished scene through `check_terrain.load_scene`, lays the road straight and colours every face steeper than 42 degrees and every fold of more than 35. What is red in both is a pleat or a slit and not a bank. On purpose steep are the two ends of the bridge and the edges of the turf, which are a hand high at most.

    python tools/way/heat.py out/way/way.json out/way/heat.png
    python tools/way/repeats.py out/way/way.json

`repeats.py` lists the surfaces without a break that go on over several copies of their map. Boards and hewn stones begin anywhere on theirs, so many copies of a map in a wall need not show. Whether they do one has to look at.

[`scan.py`](../../tools/scan.py) looks through any finished scene for four things that give it away: shapes too coarse for the place from which one sees them, fields of copies that end in steps along a grid, the same piece or the same piece of a map again near by, and maps drawn out over a surface. It prints the worst with their places and marks them on a picture from above.

    python tools/scan.py out/york/york.json --near -88,-164,40 --out out/scan

In the end `Land.eased` draws the ground within 1.75 m of the middle of the road together where it is steeper than 22 degrees, so that man and beast can go there everywhere. `test_road.py` walks the middle and the lines 0.75 m beside it, and looks across the road from 1.6 m on one side to 1.6 m on the other: nothing is steeper than 25 degrees on the finest cells of 12.5 cm. No barrier of `wood.stops` stands within 1.4 m of the middle either. Up to 8 m beside the road nothing is steeper than 52 degrees over half a metre, but for the river and the houses. The bridge has a deck of its own and is left out.

`test_brook.py` checks the brook along its whole length: no water beside its bed that stands higher than what flows next to it, no bank steeper than about 45 degrees, no map drawn into stripes, no stone that hangs over the ground, no rim of the water in sight. Loose stones lie only where the ground is flatter than 25 degrees. `rubble.pebble` makes the stones of brook and field from a ball of even triangles, whose light goes on over all its corners. `rubble.sunk` lowers each piece until none of its stones hangs over a hollow.

He can go into every water beside the road. `shores.basins` writes the shore of the two ponds, the spring, the stream and the river into the site (`waters`), each as a ring of corners with points that say how high the water stands there. [basin.rs](../../src/pond/basin.rs) makes a chart from each, in cells of 25 cm, that says how far it is to the shore, and [pond.rs](../../src/pond.rs) asks those charts what it asks the pond of the village: how deep it is, where waves end, whether his clothes get wet. The pond on the wold, the one on the moor and the river are deep enough to swim in, up to 1.95 m. `shores.drowned` covers what is deeper than half a metre with boxes (`deep`) that stop everybody but him. Beside the bridge the barriers of the road stay as they are.

Still water goes the same way through the shaders as before, but its pictures are not the same to the last bit. Four pictures of the village's pond, 1600 x 900, by day, close up, at night and in rain: the old program twice gave no different pixel. Between the old and the new one 16 to 72 percent of the pixels differ, by 0.06 to 0.47 of 255 on average and by at most 1.0 over a patch, with no shift in colour or brightness.

Within 12 m of the road the sheet of the brook is fine enough to have waves of its own. `water.breaking` looks for the stones that stand out of the water, and `water.wakes` puts a small bow wave before each and two lines behind it that open like a V. In the pictures from the ford no clear V can be seen yet: the waves are at most 12 mm high, and the ripples of the map are stronger.

### Grass beside the road

The grass beside the road follows the village. `verge.py` holds what was counted round the cartway of the prepared village: how many tufts stand on a square metre at each distance from trodden ground, and which kinds in which band. `wood.beside_the_way` plants to that table as far as 13 m from the road, a third less where sheep bite and a quarter of it on ploughland. That is 53,000 more tufts. York's streets, yards and country roads use the same table ([york.md](york.md#grass-and-weeds)).

The same number of tufts looked thinner here, because the turf under them was paler and greyer than at home. The tones of the ground are now those of the village. Whoever compares two places should look at both, the standing blades and the ground between them.

### The open land behind the verges

The verges end about 60 m from the road. Behind them the fields used to be a flat sheet with a tone. `wide.py` plants them as far as he can walk and 60 m farther, with the mats of turf and the weeds that were made for York ([york.md](york.md#grass-and-weeds)):

- Strips that were cut carry stubble in rows along the strip. Near the road `land.reaped` says which strips those are, from 185 m on `country.lies`.
- Fallow strips have tufts, fat hen, mayweed and thistles, ploughed ones stay bare.
- Pasture has short and rough mats, patches that have run to seed, and colonies of nettle, dock and thistle. The noise behind them is that of York's fields, in York's own metres, so the patches between both places agree.
- The moor has heather as far as one can go.

Sheets of the ground far from the road have cells of 4 m and lie 0.22 m below the land. `wide.Drawn` therefore asks the finished sheets for their height, or everything would hover. `tools/city/bare.py` measures what is left.

## How the trees stand

An even spread of single trees looks like a park of today, so nearly every pass of `wood.grow` works with groups. `clumps` gives each square of land a chance of one longish group and says how deep a point lies within it. The trees stand where that is deep, and a second pass with bushes covers the rim, from the same numbers. Hedges take their gaps and thick places from a noise along them (salts 121 and 261).

A tree that stands alone or in a hedge has leaves nearly to the ground. The first ash, birch and alder were forms of a closed wood, with a bare stem of 7 m. In the open they looked like umbrellas.

## For whoever builds Stamford Bridge

All in metres of the way. `python tools/way/make.py` gives the ground, the river and the bridge. Houses may be moved in `path.HOMES`, and the ground is levelled for them there.

| | Where | Height |
| --- | --- | --- |
| Street, from the corner of the wood to the bend | (-238, 49), (-256, 82), (-262, 102), stations 938 to 1005 | road -44.8 to -46.5 |
| Verges above it | both sides, 1.0 to 1.3 m high, steep | |
| Bend and way to the bridge | (-271, 114) to (-284, 119), stations 1010 to 1026 | -46.4 to -46.1 |
| Bridge | middle (-298, 121), station 1041, along (-1, 0.1), 29 m | boards -46.1 |
| River below the weir | flows along (-0.28, -0.96) at the bridge, water 25 m wide | -49.2 |
| Weir | (-262.5, 266.4), 150 m above the bridge, straight across | crest -48.0 |
| River above the weir | | -47.9 |
| Old ford | (-264.5, 251.5), 0.3 to 0.4 m deep | water -49.15 |
| Track to the ford | from (-255, 78) by (-259, 128), (-247, 196) to (-256, 251) | |
| Track on the other bank | from (-269, 252) by (-303, 220), (-319, 166) to (-335, 132) | |
| Land on the street's side | flat between river and street, room for the mill and its pond | -45.6 to -46.0 |
| Steep side of the river | the street's side, 1.6 m high at 15 m from its middle | |
| Flat side with gravel | the other one, gravel from 12 to 24 m from its middle | |

Level places for houses, in `path.HOMES`: middle, length along the street, depth, height of the ground.

| Middle | Length | Depth | Height |
| --- | --- | --- | --- |
| (-240.5, 34.5) | 10 | 6.5 | -43.9 |
| (-229.5, 58.5) | 11 | 7 | -43.5 |
| (-265.5, 63) | 9 | 6 | -45.2 |
| (-238, 80) | 12 | 6.5 | -44.3 |
| (-271.5, 86) | 11 | 6.5 | -45.4 |
| (-240, 101) | 12 | 6.5 | -44.4 |
| (-243, 126) | 11 | 6.5 | -44.8 |

The hedge that ends his ground on that side comes from `fence.LEFT` and `fence.RIGHT` between `STREET` and `BRIDGE`. It has to go back where houses and crofts want to stand.

## What it costs

These are the numbers of the first line of the road, of the morning of 25 December 2026. The nine places have not been timed yet.

2560 x 1440 with DLSS Quality and DLSS 5, two people, one o'clock, one run beside other work on the machine. Milliseconds on the card for the middle picture of sixty, by station:

| | 62 | 300 | 440 | 690 | 860 | 1040 | 1160 | 1300 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Whole picture | 35.0 | 23.4 | 34.1 | 31.5 | 30.8 | 25.3 | 26.9 | 33.3 |
| Tracing alone | 19.2 | 7.7 | 18.0 | 15.6 | 14.9 | 9.2 | 11.0 | 17.5 |

That is more than the 22 ms that were the aim. From the village the lane costs the same (35.9 ms at station 62), so it is not the size of the scene but the leaves close to him, between which light goes from one to the next. Leaving out ferns and brambles, or grass, or the trees farther than 75 m from the road won at most 1.5 ms each. The third and fourth ray of each path cost about 10 ms there. The textures, corners and trees of the way take about 2 GB on the card.

## What carries him over the bridge

The game asks the parts called `Ground |` how high his feet are. The boards are not among them, so the earth in their joints is a part of its own, 12 mm below their upper side.

## Where the wood is not dark

By day the eyes open by at most 1.5 stops in a wood or a narrow street ([eyes.rs](../../src/viewer/living/hours/eyes.rs)). So most of the light has to come from gaps in the crowns, which are there by the road for a reason of 1285, and from pale leaves on the ground. `Land.light` says where the gaps are. Trees, bushes, grass and litter all ask it.
