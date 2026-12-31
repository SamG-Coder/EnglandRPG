# One road from York to Loch Ness

[The road in 1369](../history/highland-road.md) · [The castle and the older stretches as scenes](highlands.md) · [How a place is held in memory](residency.md) · [The way to the village](way.md)

Whoever leaves York by Bootham can go on to Castle Urquhart on his own feet or on his own horse. The 629 km are 4.9 km here. Six scenes lie between the two places, and he goes from each into the next through a [lock](residency.md) without a dark picture.

~~~powershell
python tools/highlands/north_scene.py out/highlands/road out/holding/village vale,wear,tweed,tay,mounth,ness out/way/trees
python tools/highlands/bootham.py out/highlands/road/york out/holding/village out/york/york.json
python tools/highlands/north_locks.py out/highlands/road
python tools/highlands/north_people.py out/highlands/road
~~~

| Piece | Metres of the road | What it stands for | The heights are those of |
| --- | --- | --- | --- |
| York | 0 to 130 | the lane out of Bootham | the finished city |
| `vale` | 130 to 790 | the forest of Galtres, the Vale of York, a ford over the Swale | the forest north of York |
| `wear` | 790 to 1450 | the hill before Durham | the Wear below Durham |
| `tweed` | 1450 to 2110 | the coast before Berwick, the river | the Tweed above Berwick |
| `tay` | 2110 to 2770 | the Tay, oak and birch | the Tay where it comes out of the hills |
| `mounth` | 2770 to 3350 | the pass, a ford over the Spey | Drumochter |
| `ness` | 3350 to 4155 | the hill over Loch Ness | the place itself |
| Castle | 4155 to 4900 | | |

## One land, six windows

`north.py` has the whole land in one measure, that of the castle: one line for the road, one function for the height of a spot and one for what covers it. A scene is a window on it. So two neighbours have the same ground, the same trees and the same tufts at their lock, for both ask for them at the same place, and nothing had to be fitted. Only when it is written does a scene get a zero of its own. `test_north.py` compares the neighbours at every lock.

**Each country has its survey.** Its middle lies in the middle of its piece, turned so that its valley runs with the road, and lifted so that the road goes from one into the next on a level. Within 150 m of the road the countries go over into each other by the metres of the road. Beyond 330 m a scene sees only its own, for no hill of Drumochter may stand behind the Tay. Where the road leaves the piece it would run through the hills of that survey in a cutting. So the survey rises from the road as a hillside at the most, and 500 m from the piece it has closed over the road (`eased` and `gone`).

**The view is shut at the locks.** What stands on the horizon changes there, so a bank with a wood on it stands round each lock with a gap for the road, and the road bends within it. At York two hedges do that, at the castle the wood that grows on the hill.

**The lane out of Bootham** is not built into York. `bootham.py` writes it as an addition to the finished city, as the yard of the stable is one to the village, see `src/scene/annex.rs`. It cuts a hole into what stops him at the end of the street. In the last metres before the houses it is no wider than the road.

**The hill over Loch Ness** is the land of the castle itself (`glen.py`), with its trees. The castle has its road as far as the wood before the dyke, and he comes into it there.

## What stands beside it

`stops.py` builds four houses with a bed, a fire, a trough and a pen: two of crucks and straw, two of turf. `crossings.py` has a bridge of stone over the Wear, one of oak over the Tay, a flat boat for carts on the Tweed, and the gravel, stones, rushes and alders of all banks. A weir of wattle stands across each river some fifty metres from its crossing, so nobody wades along it out of the scene. `roadside.py` has weeds, brambles, flocks and the cairns of the pass, and the thicket that stops him when he leaves the road too far: `rim` says where it begins, for the bushes and for what blocks him alike. `underwood.py` and `wildwood.py` do the rest as at the castle.

## The days

A road of a quarter of an hour stands for weeks. Nothing jumps while he is awake. Whoever goes from one stage into the next owes the days between them (`assets/life/stages.json`, `src/parish/stages.rs`), and they go by when he next sleeps in a bed, with what they cost. Who turns round before he has slept owes nothing.

## How it goes

A step `fly` took the view from the end of Bootham to the hill before the castle, 4,826 m at 7.5 m/s, the gallop of the fastest horse. At 2560 × 1440 with DLSS Quality and Neural Rendering, without Frame Generation (31 December 2026):

| | |
| --- | --- |
| Time | 10 min 43 s |
| Waited for a place | never |
| Dark pictures | none |
| A place was there before its lock | 5 s for the first, which begins near it, then 30 to 45 s |
| Mean picture, longest | 54 ms, 250 ms once. Other programs were using the computer |
