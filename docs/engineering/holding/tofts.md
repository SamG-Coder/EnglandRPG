# The other holdings, and where the land ends

The prepared village had five houses, two barns, the church and a great deal of turf. [wharram.py](../../../tools/way/wharram.py) adds the other houses of the [list of residents](../../../assets/story/residents.json): twenty-two with their rooms, six barns and byres, five houses that have fallen in, gardens, fences, a hedge round all of it, and the country beyond. Like [le Stable](stable.md) it is an addition that [annex.rs](../../../src/scene/annex.rs) puts into the finished village, so the village itself stays as it was. `cast.json` names it under `land`.

~~~powershell
python tools/way/wharram.py out/wharram out/holding/village out/way/lane-a.json
python tools/edges.py out/holding/village.json out/wharram/wharram.json
~~~

The third file is the lane to York. Beyond the survey its ground and the new one have to meet, for a point that neither of them names is a pit that nobody sees. It takes three minutes and has 4.9 million corners, 370,000 copies and 2,900 trees and bushes. An addition can have 6 million corners. The program also writes into [places.json](../../../assets/life/places.json) where those who live in these houses sleep, eat and work in the yard, and `rounds.rs` sends them there.

## Holdings

- [tofts.py](../../../tools/way/tofts.py) lists the tofts by the names of the residents' houses: a corner by the lane, the way one looks in from there, width and depth, the kind of house and who lives there. The house takes the place in its toft where the ground is most level, clear of trees, with its front to the yard. `Holding.ground` says what has become of the ground: level under the house, bare before the door, a path to the lane, dug beds, and a low bank round it.
- The ground of a toft is the old one once more, corner for corner, as far as somebody has changed it, and lies a finger above it. Round a house it takes the place of the old ground (`sunk`), for there it has been cut away as well. The heights for the feet come with it, one field for each toft (`fields`).
- [cot.py](../../../tools/way/cot.py) has twelve kinds of houses and two of barns, made by the kit that made those of the village. They are copies, so their walls for the lens come as boxes (`solids`). What stands in them is the work of [household.py](../../../tools/city/household.py), as in York, only round an open hearth. Each holding has a household of its own.
- [ruins.py](../../../tools/way/ruins.py) takes the walls of such a house down to an uneven height and lays loose stones, rafters and rotten straw where they fell.

## The land between the houses

[commons.py](../../../tools/way/commons.py) gives each half metre of the village's land one use: green, slope, hay, stubble, idle, long left, wet, or a yard. By that it gets its shape, colours and plants.

- **The cover** is a sheet of half-metre cells a finger above the old ground, as far as nothing stands there and no lane goes. It has humps, ant hills and the ridges of the crofts, and patches of straw, rank grass and bare earth. Its heights go into the addition too, one for every four points of the village's own field (`step`).
- **Turf** comes in mats from [weeds.py](../../../tools/city/weeds.py): a close sward of 2 m wherever beasts graze, longer grass in mats of 4 m between, single tufts, and weeds in colonies. [verge.py](../../../tools/way/verge.py) says what stands beside trodden ground.
- **Yards** are trodden round the house, wet before the doors, and strewn with straw, chips and small stones. A way goes from the door to the lane and another one to the croft.
- **The churchyard** has its graves, each a small piece of ground of its own.

[look_over.py](../../../tools/look_over.py) `--with` searches the village with all its additions. Before this work 59 % of the land lay farther than two metres from anything and 25 % was lawn. Now it is 5.6 % and 0.3 %, and what is left lies outside the hedge.

## The hedge

`RING` in `wharram.py` is a line some metres inside the end of the survey. [hem.py](../../../tools/way/hem.py) draws it as a hedger would work, and `Wharram.ring` puts a low bank along it, a dead hedge on the bank, and thorn, sloe and hazel that grow through it. One is stopped on the slope of the bank. The road to York leaves through a gap, for it has hedges of its own, and two tracks have a gate of five bars.

Beyond it stand tufts of the village's own grass as far as one sees single ones, hedges on the bounds of the furlongs, small woods, seven flocks of sheep that do not move, and three farmsteads with smoke, half a kilometre away.

[edges.py](../../../tools/edges.py) checks that nobody is stopped by nothing. It walks over all that one can reach in a finished scene and lists the stretches where the way ends and no wall, hedge, water or tree stands within 80 cm. It reads the village, the road and York.
