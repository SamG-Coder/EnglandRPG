# Castle Urquhart and the road to it as scenes

[What stood there and how we know](../history/highlands.md) · [The journey in 1369](../history/highland-road.md) · [York](york.md) · [The way to the village](way.md) · [How a place is held in memory](residency.md)

Four scenes made from numbers by [`tools/highlands`](../../tools/highlands): the castle with its land, 576 by 744 m that one can walk on, and three stretches of road that are seen from a cart or from a pony. All of them stand on the real heights of the country.

## Make them again

~~~powershell
node tools/way/trees.mjs TREEGEN out/highlands/trees tools/highlands/trees.json
python tools/highlands/urquhart.py out/highlands/urquhart out/holding/village
python tools/highlands/people.py out/highlands/urquhart/urquhart.json
python tools/highlands/ride.py out/highlands/legs out/holding/village
~~~

They need numpy, scipy, scikit-image and a prepared village, which lends its maps, its grass and its sky. The castle takes about three minutes the first time. What does not change is kept in the folder `kept` beside the scene, by a mark that is made from the files that say what it is, so that a second build takes one minute. `STEPS` as a third argument names the steps to make, for a quick look at one of them. `--winter` at the end makes the look of December to March: bare trees, brown bracken, snow on the hills.

| File | What it makes |
| --- | --- |
| `heights.py`, `heights.npz` | the real heights round the castle: 12 km at 50 m to a cell and 72 km at 200 m |
| `legs.py`, `legs.npz` | the same for the three stretches of road |
| `strone.py` | the plan: walls, shores, ditch, floors, houses and ways; the rock as one map of heights |
| `glen.py` | the land with its shore, what covers it, and the mountains with their burns, heather and crags |
| `crags.py` | the bare rock: blocks along beds and joints, cut out of cubes as a surface with one fineness on all its sides |
| `loch.py` | the water, from the shingle to both of its ends |
| `rubblework.py` | walls of rubble: every stone has a shape of its own, in three grades of detail |
| `castle.py` | the castle from its plan: curtains, towers, gate, bridge, stairs, and the insides of its rooms |
| `croft.py` | the turf houses with their crucks, from outside and from inside |
| `indoors.py` | what stands in all rooms, from the library of York |
| `steading.py` | houses, sheds, boats and the things in the courts |
| `farmland.py` | the dyke round the land with its gate, the fields in ridges with their stooks, the burns |
| `stones.py` | loose stones, shingle, what fell from the cliffs, and cobbles |
| `underwood.py` | the floor of a wood: leaves, twigs, boughs, logs, stumps, roots, moss, ferns and young growth; and the short turf beside a road, up to the trodden earth |
| `wildwood.py`, `trees.json` | trees, bushes, bracken, heather and grass; the woods beyond as one cover of crowns |
| `surfaces.py` | the maps that only these places have: ruffled water, gravel, the face of a stone |
| `quick.py` | the noise of `tools/city/weather.py` in fewer steps, and one without a grid in it |
| `urquhart.py` | puts the castle and its land together and writes the scene |
| `check.py` | walks through the finished scene and says which room, seat or stair it cannot come to |
| `people.py` | who lives there and where each of them is at every hour |
| `stretch.py`, `ride.py` | the three stretches of road: Galtres, the border, Drumochter |
| `carrier.py`, `carriage.py` | the cart, its load and its harness; the line that it follows, its stages and what the carrier says |

The zero is the middle of the gate passage, national grid NH 53050 28608. x is east, y is north, and z is metres above the loch as it stood before the canal raised it by two.

## One height for every spot

The game knows one height for every spot of a place, on a net of 25 cm. A walk on a wall is that height where there is a wall, and the step down beside it is too steep to go over, so nobody falls and nobody walks into the wall from below. Two things follow from it. The passage of the gate cannot have a walk over it as well, so the small door from the north walk into the tower of the gate is shut. And stairs are slopes in the map with real steps on them.

`castle.py` notes all of this while it builds: `solid` has what one cannot walk through, `floors` the polygons that lie over the earth with their heights at both ends, `rooms` the insides. `strone.ROOMS` takes the earth away under the floors, and `strone.APRONS` brings it up to them before the doors.

## Where one cannot go on

Nobody meets an edge that he cannot see. In the south, the west and the north a dyke of stones and turf goes round the land from shore to shore, with a gate of hurdles on the road, and in the east there is the loch. He can swim in it as far as the map goes, 40 m and more from the shore. For everybody else what is deeper than half a metre is shut by the boxes in `deep`.

## Rock

A map of heights cannot carry a cliff: seen from above a cell of ten centimetres is half a metre long on the rock. `crags.py` therefore asks at every corner of a net of cubes how far the surface is, and takes the surface out of them with marching cubes, in pieces of 7 m side by side: with cubes of 7 cm where he can come close, and of 17 cm elsewhere. The numbers of a block come from its place, so the pieces fit. Where the rock is not bare its surface lies below the earth.

## Water

The loch is the broad water of the engine (the map `ruffle`). Each corner says how much light a metre of it takes, brown as it is with peat, and how deep it is, so that one sees the stones by the shore and nothing farther out.
