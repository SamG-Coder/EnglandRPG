# The way as a scene

[What lies there and how we know](../history/way.md) · [York as a scene](york.md) · [The village](holding/README.md)

The land between the village and York, 1,474 m of road with 1,300 m of them in no other scene. Everything in it is made from numbers by [`tools/way`](../../tools/way/make.py), on top of the builder of York in `tools/city`.

## Make it again

~~~powershell
node tools/way/trees.mjs D:/TreeGen out/way/trees
python tools/way/make.py out/way out/holding/village
python tools/city/build.py out/york out/holding/village
~~~

The first line needs a checkout of TreeGen and is needed once. The second writes `way.json` with its payload, and `lane-a.json` with `lane-a.bin` for the village. The third gives York its end of the way, and wants the trees of the first.

| File | What it makes |
| --- | --- |
| `way.py` | the line of the road, its stations, the river, and how the three places lie to each other |
| `relief.py`, `far.json` | heights from the survey, and rougher ones for the country beyond 4 km |
| `land.py` | slope, road, ruts, banks and river bed, what covers the ground, and the earth as sheets |
| `floor.py` | the maps of leaf litter and dark earth, and loose leaves |
| `wood.py` | where every tree, bush, fern and patch of grass stands, and what stops him |
| `lane.py` | the two sunk lanes for the two places at the ends |
| `bridge.py` | the bridge over the Derwent |
| `trees.mjs` | ash, birch, alder, holly, bracken, fern and bramble from TreeGen |

## Three places and one road

All three have north at +Y and differ by a shift only. Metres in the way are the metres of the village and (730, -209, 40), or those of York and (-716, 4, -46.8).

| | Station on the road | In the village or in York |
| --- | --- | --- |
| Lane A begins | 0 | village (-192, 114) |
| Lock A | 37 to 96 | village (-223, 117) to (-259, 70) |
| Lock B | 1284 to 1328 | York (200, 200) to (158, 186) |
| Ridge, first sight of York | 1399 | York (115, 134) |
| Lane B ends | 1444 | York (85, 97) |

The strip of a lane is 52 m wide. `lane.py` makes it for both places from the same numbers, so its corners are the same but for the shift. Every tree and tuft belongs to a small square of land and takes its random numbers from there. It does not matter which part of the land is made, or in which order.

The village is a prepared scene that nobody builds again for this. Its lane comes as an annex like the yard ([annex.rs](../../src/scene/annex.rs)), which a cast names under `land`. An annex can bring plants, can have an outline within which the old ground goes 4 m down and new heights count, and can make the map of heights larger.

The two pictures at one spot of a lock are the same but for the grain, because everything that knows where it is knows it in the same metres:

- `site.stands` is where the zero of a place lies, seen from that of the village. Clouds, their shade and the gusts of wind add it to every position ([cloud_layer.glsl](../../shaders/cloud_layer.glsl), [breeze.comp](../../shaders/breeze.comp)). Whoever exchanges two places has to exchange it with them.
- `Lane.behind` gives York and the village the trees that look over the hedges from beyond their strip. For York that includes those of the Wolds that stand against the sky (`Lane.skyline`), and `Lane.hills` puts one cover of crowns below them.
- The maps `litter` and `loam` say `"layer": "soil"` in `way.surfaces.json`. Without it the picture takes them for something else, and in the shade they turn grey beside the real soil.

Ten places in each lock, four directions from each, at 1.6 m and 2.6 m, 1280 x 720 with DLSS 5. Mean difference of a pixel in steps of 255, and the largest one of a field of 16 x 16 pixels:

| | Mean | Largest field |
| --- | --- | --- |
| Lock A, two takes of the way, a few pictures apart | 1.85 | 56 |
| Lock B, the same | 1.56 | 31 |
| Lock A, the way and the village | 1.91 | 25 |
| Lock B, the way and York | 1.13 | 35 |

## What it costs

2560 x 1440 with DLSS Quality and DLSS 5, two people, one o'clock, one run beside other work on the machine. Milliseconds on the card for the middle picture of sixty, by station:

| | 62 | 300 | 440 | 690 | 860 | 1040 | 1160 | 1300 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Whole picture | 35.0 | 23.4 | 34.1 | 31.5 | 30.8 | 25.3 | 26.9 | 33.3 |
| Tracing alone | 19.2 | 7.7 | 18.0 | 15.6 | 14.9 | 9.2 | 11.0 | 17.5 |

That is more than the 22 ms that were the aim. From the village the lane costs the same (35.9 ms at station 62), so it is not the size of the scene but the leaves close to him. Without ferns and brambles, without grass, or without the trees farther than 75 m from the road it became at most 1.5 ms faster. The textures, corners and trees of the way take about 2 GB on the card.

## What carries him over the bridge

The game asks the parts called `Ground |` how high his feet are. The boards are not among them, so the earth in their joints is a part of its own, 12 mm below their upper side.

## Where the wood is not dark

The game does not open the eyes in a wood by day. So the light has to come from gaps in the crowns, which are there by the road for a reason of 1285, and from pale leaves on the ground. `Land.light` says where the gaps are. Trees, bushes, grass and litter all ask it.
