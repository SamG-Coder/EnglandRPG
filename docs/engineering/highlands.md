# Castle Urquhart and the road to it as scenes

[What stood there and how we know](../history/highlands.md) · [The journey in 1369](../history/highland-road.md) · [The ride](highland-ride.md) · [York](york.md) · [The way to the village](way.md) · [How a place is held in memory](residency.md)

Four scenes made from numbers by [`tools/highlands`](../../tools/highlands): the castle with its land, 576 by 744 m that one can walk on, and three stretches of road that are seen from a cart or from a pony. All of them stand on the real heights of the country.

The three stretches belong to the older journey by cart, pony and boat. The [one road](one-road.md) that can be ridden from York to the castle has scenes of its own, from the same tools.

## Make them again

~~~powershell
node tools/way/trees.mjs TREEGEN out/highlands/trees tools/highlands/trees.json
python tools/highlands/urquhart.py out/highlands/urquhart out/holding/village earth,water,walls,settled,growth out/way/trees
python tools/highlands/people.py out/highlands/urquhart/urquhart.json
python tools/highlands/ride.py out/highlands/legs out/holding/village galtres,border,drumochter out/way/trees
~~~

They need numpy, scipy, scikit-image, a prepared village, which lends its maps, its grass and its sky, and the trees of the [way](way.md). The castle takes about nine minutes the first time, most of them for the rock, and has 26 million corners, 105,000 plants and half a million tufts and stones. The whole game counts two and a half million corners on top of its own. What does not change is kept in the folder `kept` beside the scene, by a mark that is made from the files that say what it is, so that a second build takes one minute. The third argument names the steps to make, for a quick look at one of them. `--winter` at the end makes the look of December to March: bare trees, brown bracken, snow on the hills.

| File | What it makes |
| --- | --- |
| `heights.py`, `heights.npz` | the real heights round the castle: 12 km at 50 m to a cell and 72 km at 200 m |
| `legs.py`, `legs.npz` | the same for the three stretches of road |
| `strone.py` | the plan: walls, shores, ditch, floors, houses and ways; the rock as one map of heights |
| `glen.py` | the land with its shore, what covers it, and the mountains with their burns, heather and crags |
| `crags.py` | the bare rock: upright ribs along the joints, thinner ones that have broken out of them, pebbles, crust, moss |
| `nets.py` | a skin round a function of the place, of cells in several sizes and without a seam between them |
| `ledges.py` | earth on the ledges of the rock, and how high it stands under the feet |
| `fallen.py` | blocks that broke out of the cliff, in three states, and pieces of shingle beach |
| `evenly.py` | meshes put right: maps that were drawn out, maps in pieces, ground cut where one kind of it ends |
| `loch.py` | the water, from the shingle to both of its ends |
| `rubblework.py` | walls of rubble: every stone has a shape of its own, in three grades of detail |
| `castle.py` | the castle from its plan: curtains, towers, gate, bridge, stairs, and the insides of its rooms |
| `croft.py` | the turf houses with their crucks, from outside and from inside |
| `indoors.py` | what stands in all rooms, from the library of York |
| `steading.py` | houses, sheds, boats and the things in the courts |
| `farmland.py` | the dyke round the land with its gate, the fields in ridges with their stubble and stooks, the burns |
| `yard.py` | stooks, stubble, firewood, hay, peat, and the hearth block of the kitchen |
| `stones.py` | loose stones, shingle, what fell from the cliffs, and cobbles |
| `underwood.py` | the floor of a wood: leaves, twigs, boughs, logs, stumps, roots, moss, ferns and young growth; and the short turf beside a road, up to the trodden earth |
| `wildwood.py`, `trees.json` | trees, bushes, bracken, heather and grass; the woods beyond as one cover of crowns |
| `surfaces.py` | the maps that only these places have: ruffled water, gravel, the face of a stone |
| `quick.py` | the noise of `tools/city/weather.py` in fewer steps, and one without a grid in it |
| `urquhart.py` | puts the castle and its land together and writes the scene |
| `check.py` | walks through the finished scene and says which room, seat or stair it cannot come to |
| `people.py` | who lives there and where each of them is at every hour |
| `stretch.py`, `ride.py` | the three stretches of road: Galtres, the border, Drumochter |
| `standing.py` | the water in their ruts and ditches |
| `seams.py` | finer earth where it meets the rock |
| `turned.py` | the colour of dead bracken |
| `tread.py` | the walking map beside the ways, lifted to the earth that is drawn |
| `carrier.py`, `carriage.py` | the cart, its load and its harness; the line that it follows, its stages and what the carrier says |

The zero is the middle of the gate passage, national grid NH 53050 28608. x is east, y is north, and z is metres above the loch as it stood before the canal raised it by two.

## One height for every spot

The game knows one height for every spot of a place, on a net of 25 cm. A walk on a wall is that height where there is a wall, and the step down beside it is too steep to go over, so nobody falls and nobody walks into the wall from below. Two things follow from it. The passage of the gate cannot have a walk over it as well, so the small door from the north walk into the tower of the gate is shut. And stairs are slopes in the map with real steps on them.

`castle.py` notes all of this while it builds: `solid` has what one cannot walk through, `floors` the polygons that lie over the earth with their heights at both ends, `rooms` the insides. `strone.ROOMS` takes the earth away under the floors, and `strone.APRONS` brings it up to them before the doors.

## Where one cannot go on

Nobody meets an edge that he cannot see. In the south, the west and the north a dyke of stones and turf goes round the land from shore to shore, with a gate of hurdles on the road, and in the east there is the loch. He can swim in it as far as the map goes, 40 m and more from the shore. For everybody else what is deeper than half a metre is shut by the boxes in `deep`.

## Rock

A map of heights cannot carry a cliff: seen from above a cell of ten centimetres is half a metre long on the rock. `crags.py` therefore says for every point in space how far it is from the surface, and `nets.py` lays a skin where that is nought.

**Shape.** Seen along the rock, points are strewn over a plane, about one to every rib, and each rib is what lies nearest to its point. It has a top at a height of its own, near where the smooth land is. So its sides are the joints, they stand upright and go on from one rib to the next, and there is nothing that could hang. Ribs of 31 by 44 cm have broken out of those of 86 by 116, and ribs of 11 by 15 out of the edges of both, but only where a rib stands free on the side of the slope: stone does not break out of the middle of a ledge. Then come joints that stand open, small broken faces of 20, 9 and 4 cm, and the pebbles of the conglomerate. Waves have rounded what they reach.

**Fineness.** The cells of the net are 2.2 cm where an eye can come within about a metre, 4.4 cm up to 3.4 m and 8.8 beyond. How near that is comes from the land one can walk on and from the water, not from chosen places. Every edge of the net that goes through the surface joins the cells round it, whatever their size, so there is no gap between the sizes and nothing has to be hidden. The corners are then moved onto the surface, and the way it looks there comes from the function and not from the triangles.

**Map.** Every rib has a piece of the map of its own, no longer than an arm, turned and moved by chance. Where one piece ends there is a joint.

**Earth.** `ledges.py` looks at the finished rock from above. Where a ledge is wide and level enough the land lies on it, with grass and fern. On the faces the land goes down behind the rock. The heights for the feet take whichever is higher.

**Rim.** Where the land is bare no more, the last ribs would have no neighbour and go on without an end. So from there the rock goes down below the land within a metre. `check.py` looks at the finished scene for places where the skin of the rock ends over the earth, and there is none.

**Cracks.** An open joint is as wide as two cells of the net or not there at all, and its edges are worn round. Where corners were still pulled past each other, they are drawn back between their neighbours.

**Seam.** Earth lies in cells a hand wide, and where it cuts the rock at a shallow angle its triangles would show as teeth. `seams.py` finds those that cross, parts them into triangles of three centimetres and moves the new corners off the rock, up or down. A side that a parted triangle shares with a whole one stays straight, so there is no gap.

The rock takes some seven minutes to make and is kept, like the land, until one of its files changes.

## Water

The loch is the broad water of the engine (the map `ruffle`). Each corner says how much light a metre of it takes, brown as it is with peat, and how deep it is, so that one sees the stones by the shore and nothing farther out.

## The stretches of road

`stretch.py` says for every point what the land is there, and `ride.py` puts the growth on it. Both ask the same function where a kind of growth has the ground: where heather closes over the pass, the earth is dark, and where it does not, yellow grass stands on pale earth. If the two went by patterns of their own, dark bushes would stand on yellow ground and nothing on the brown.

**Ruts.** Each wheel has its own line, depth and width, and pushes a rim up only here and there.

**Standing water.** `standing.py` fills the road and the ditch of Galtres as rain would: it looks for every hollow that has no way out, and lets the water stand at two thirds of what the hollow holds. So each pool is level, has the outline of its hollow, and none lies on a slope. The earth within half a metre is dark and wet. The rain of the engine comes on top of that.

**Feet.** The map on which people and ponies go has a height for every quarter of a metre, and whatever is drawn more than ten centimetres over it is a wall to the game. Ruts and small banks are finer than that map, so `tread.py` lifts it beside every way until nothing stands out. Peat banks keep 2.3 m away from the middle of the path.

**Hillsides.** From 130 m on the sides of the pass are coloured by fields of heather, grass and scree and cut by gullies that run straight down the slope, found from the survey of the land. Without them a hillside seen from its foot turns into streaks.
