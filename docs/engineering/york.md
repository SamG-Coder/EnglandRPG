# York as a scene

[What stood there and how we know](../history/york.md) · [Visibility, memory and motion](residency.md) · [The village](holding/README.md)

A second place with a scene of its own, from the road outside Monk Bar to the Thursday Market, about 530 m on foot. Everything in it is made from numbers by [`tools/city`](../../tools/city/build.py), except most of the maps, the grass, the five kinds of trees and bushes, some furniture of the inn and the sky, which are the village's own.

## Make it again

~~~powershell
python tools/city/build.py out/york out/holding/village
.\out\EnglandRPG.exe --york --live out/people/york.json
~~~

The first line needs numpy, a prepared village and about a minute. It writes `york.json`, `york.bin`, `york.maps`, `york.surfaces.json` and a folder `trees`. The cast is a file as in [the living village](../running.md#the-living-village), with two men at least and without `yard` and `beasts`. William is the first. The second stands inside the bar as its porter.

| File | What it makes |
| --- | --- |
| `plan.py` | lines of streets and fronts, the wall, where he begins, heights of the ground |
| `ground.py` | the earth, its slope, and the barriers from everything that stands in the way |
| `house.py` | timber houses with jetties, braces, shutters, shops, tiles |
| `stone.py` | walls of blocks, arches, tracery, battlements |
| `gate.py`, `church.py` | the bar with its barbican, the churches, the Minster |
| `inn.py` | an inn that he can enter, with its furniture, light, seats and beds |
| `street.py`, `market.py` | cobbles, grit, straw, carts, casks, stalls and what lies on them |
| `grain.py` | the maps that only York has: tooled limestone and brushed limewash |
| `weather.py` | patina, rain streaks, moss, splashed mud and soot on stone |
| `people.py` | where people can sell, buy, talk, walk and live, for `assets/life/york-places.json` |
| `build.py` | puts all of it together and writes the scene |

The origin is the middle of Monk Bar, x is east and y is north. Metres are true, streets are not shortened.

## A house that he can enter

`plan.INNS` names a row, its leg and the houses of that leg that make room for an inn. The houses round it stay as they are. `inn.Inn` is a house of one storey that has walls to be seen from within (`House.within`). It says in its own axes what the game has to know, and `City.inn` turns that into the scene:

- `floors`: the rooms and doorways as free ground with a level of their own. The furniture is taken out of them again.
- `site.fires`: its hearth, at which he warms himself and lights a torch.
- `site.interiors`: how much darker each room is than the street, and the openings that its light comes from.
- `site.seats`: where he can sit and lie, in the form of `assets/life/seats.json`. That list is the village's own. Every other place brings its seats with it ([seats.rs](../../src/people/rest/seats.rs)).

The hearth, the stools, the beds and the chests are the village's own, corner for corner, and stand here as copies (`City.lend`). So a bed lies as softly here as at home, and its seat is the village's seat, moved.

## What is shared

Houses that he can stand before are all different and lie in the scene once. Their roof tiles are not: a strip of tiles of a given length and number of courses is one mesh with many copies. So are the pieces of paving, the litter, the tufts of grass, posts and bars of fittings, and 36 houses that stand for some 2,300 behind the streets. A piece of paving is half a metre across with every cobble modelled, and it is placed with the slope of the ground.

## No two roofs alike

A strip has only a form ([roof.py](../../tools/city/roof.py)). What a tile looks like is worked out where it lies ([looks.glsl](../../shaders/looks.glsl)), which costs no corners and no maps:

- Every copy of a strip or of a far house carries a number of 16 bits, `site.looks` beside `site.patches`. It names the clay, the age, the moss, how much was mended, and which roof it is. `City.look` draws up to 16 of them for a house and takes one that is unlike all roofs within 55 m.
- Every tile has a cell of the chart to itself, from 1000 on, so the shader knows which tile of the strip it is. Together with the place of the copy that gives each tile its own tone.
- Bleached ridges, mended courses and patches, dark runs, moss on the north side and lichen come from the place in the world and go on across the strips.

A roof is cut into strips of four to seven tiles in an order of its own. They lock into each other by half a tile, so no seam shows. `House.settle` lets the ridge and the plates sink and gives each roof a pitch between 0.90 and 1.12 of the common one. The strips follow with the two slopes of their copy. Roofs that he cannot come near to have one sheet for each course, and the shader draws the joints.

The cobbles use the same numbers for the colour of each stone.

A front is drawn up to 40 times and compared with all fronts within 95 m by the order of its doors, shops and windows, also from right to left, its storeys, bays, heights, braces and coat ([front.py](../../tools/city/front.py)).

## Ground, paving and weather

The earth of the streets and fields is the village's own ground with its grass, so that all places share one pair of maps. `site.clay` names a line before the lane into the wood. On the near side of it the shader turns the chips of chalk in that map to brown ([ground.glsl](../../shaders/ground.glsl)). Rain darkens it and stands in it as it does at home. `Ground.wear` says for every cell of 0.125 m how much earth lies on the cobbles, how damp it is, and how deep a rut or gutter goes. The cobbles are laid to one level, pieces of 0.5 m out of a stock of 6 by 6 m, and the earth comes over them or not. So a patch of mud fades in stone by stone and has no edge of its own.

The stones of a wall are cut one by one with worn edges. Every string course, corbel and coping registers itself as a ledge, and `weather.age` draws the streaks below it, the mud at the foot and the green above that in the place where the stone stands. A different age is one number.

Timber is squared by `kit.beams` with `hewn` and `checks`: the edges wander, the faces are cut in facets and drying cracks run along them. `kit.panels` lays plaster by hand, with waves over the whole wall and cracks beside the timbers. `weather.soil` does for wood and plaster what `age` does for stone. `street.drift` is a length of earth, grit and straw, eight of them, and lies along every wall that stands in a street. What stands on trestles gets a `skirt` of earth round its foot.

## Smoke, lit rooms and lanterns

The scene names three things that the renderer draws by itself. None of them exists in a scene that does not have them.

- `site.smokes`: louvres that smoke, each with how thick the smoke is. The eight nearest are drawn over the finished picture, before the enlargement ([smoke.glsl](../../shaders/smoke.glsl)). A plume that takes the place of another fades in with the way he walks ([smoke.rs](../../src/renderer/smoke.rs)).
- Parts with the role `lit_room`: the far wall of the room behind a window. After dark half of them shine, each until its own hour (`lamplight` in [hearth.glsl](../../shaders/hearth.glsl)). They have no lamp of their own. What falls through the window comes from paths that meet the wall by chance, which is enough for something so dim.
- `site.lamps` and the role `lamp_horn`: a lantern that hangs outside and burns from dusk to dawn. When it is among the four nearest flames it lights what is round it like the lantern of the watch.

## Which parts of the game work there

`site.place` in the scene names the place, and `place` in the saved state says where he is ([place.rs](../../src/parish/place.rs)). Without either it is Wharram. When a scene of another place opens, what lies about in the old one is laid aside until he comes back, and he begins where the scene begins.

The [road to Wharram](people/horse.md#the-road-to-york) arrives before the bar, and it leaves at the hurdle on the other end of the same road. The horse that he comes with is there, and a rail to tie her up.

Systems that know places in the village rest in York: trades, service, law, herbs, labour, wood, the watch and punishments. People with their days, his horse, fights, hours, weather, waiting, clothes, the torch, food, his pack and things on the ground work as they do at home, and the inn has a hearth, seats and beds for him (`ANYWHERE` in [living.rs](../../src/viewer/living.rs)).

## What closes the streets

The whole floor is a grid of 0.125 m cells. Free are the polygons of the streets, less whatever stands in them. The cells that are left over are joined into boxes, which are the barriers of the site.

Two names matter to the program. The ground has to be called `Ground |` and something, for only then does the camera know it as terrain and not as a thing to stay out of. And what nobody can touch, such as the Minster and the churches far off, goes in through `beside()` as a part with a single copy, which the camera leaves alone. A first version did neither, and starting it took 33 GB of main memory. We changed both at once and have not tried them one by one.

## Room for people

The largest free field of the market is 25 by 28 m, with its corners at (-222.4, -357.7), (-205.4, -338.8), (-226.2, -320.1) and (-243.2, -339.0). The cross stands just outside its western side.

## What it costs

Measured on 25 December 2026 on an RTX 5080 at 2560 x 1440, with two full men and DLSS 5, the middle of three rounds of 120 pictures. Other programs waited for the card but not for the processor.

| Where he stands | Card | Processor |
| --- | --- | --- |
| On the road before the bar | 20.0 ms | 5.2 ms |
| In Goodramgate | 24.2 ms | 5.1 ms |
| In the market | 22.2 ms | 5.2 ms |

The scene has 10.9 million triangles, and 333 million with every copy counted. It takes 1.4 GiB on the card as a still picture without people, where the village takes 3.1 GiB, and 4.5 GiB in play with two men and DLSS 5. Loading needs 8.5 GiB of main memory.
