# The other holdings, and where the land ends

The prepared village had five houses, two barns, the church and a great deal of turf. [wharram.py](../../../tools/way/wharram.py) adds the other houses of the [list of residents](../../../assets/story/residents.json): twenty-two with their rooms, six barns and byres, five houses that have fallen in, gardens, fences, a hedge round all of it, and the country beyond. Like [le Stable](stable.md) it is an addition that [annex.rs](../../../src/scene/annex.rs) puts into the finished village, so the village itself stays as it was. `cast.json` names it under `land`.

~~~powershell
python tools/way/wharram.py out/wharram out/holding/village
python tools/edges.py out/holding/village.json out/wharram/wharram.json
~~~

It takes about half a minute and has 2.2 million corners, 73,000 copies and 2,500 trees and bushes. An addition can have 3.5 million corners. The program also writes into [places.json](../../../assets/life/places.json) where those who live in these houses sleep, eat and work in the yard, and `rounds.rs` sends them there.

## Holdings

- [tofts.py](../../../tools/way/tofts.py) lists the tofts by the names of the residents' houses: a corner by the lane, the way one looks in from there, width and depth, the kind of house and who lives there. The house takes the place in its toft where the ground is most level, clear of trees, with its front to the yard. `Holding.ground` says what has become of the ground: level under the house, bare before the door, a path to the lane, dug beds, and a low bank round it.
- The ground of a toft is the old one once more, corner for corner, as far as somebody has changed it, and lies a finger above it. Round a house it takes the place of the old ground (`sunk`), for there it has been cut away as well. The heights for the feet come with it, one field for each toft (`fields`).
- [cot.py](../../../tools/way/cot.py) has five kinds of houses and two of barns, made by the kit that made those of the village. They are copies, so their walls for the lens come as boxes (`solids`). What stands in them is the work of [household.py](../../../tools/city/household.py), as in York, only round an open hearth. Each holding has a household of its own.
- [ruins.py](../../../tools/way/ruins.py) takes the walls of such a house down to an uneven height and lays loose stones, rafters and rotten straw where they fell.

## The hedge

`RING` in `wharram.py` is a line some metres inside the end of the survey. [hem.py](../../../tools/way/hem.py) draws it as a hedger would work, and `Wharram.ring` puts a low bank along it, a dead hedge on the bank, and thorn, sloe and hazel that grow through it. One is stopped on the slope of the bank. The road to York leaves through a gap, for it has hedges of its own, and two tracks have a gate of five bars.

Beyond it stand tufts of the village's own grass as far as one sees single ones, hedges on the bounds of the furlongs, small woods, seven flocks of sheep that do not move, and three farmsteads with smoke, half a kilometre away.

[edges.py](../../../tools/edges.py) checks that nobody is stopped by nothing. It walks over all that one can reach in a finished scene and lists the stretches where the way ends and no wall, hedge, water or tree stands within 80 cm. It reads the village, the road and York.
