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
| `inn.py` | an inn that he can enter: its walls, floor and hearth, and what the game has to know of it |
| `rooms.py` | what stands in it, where each thing stands and the traces of those who use it |
| `furniture.py`, `wares.py` | the library: furniture, and the small things on it, over it and on the pegs |
| `carve.py` | carved and painted figures, cut out of a distance field |
| `mural.py`, `scenes.py` | paint on plaster as thin sheets with worn edges, and what the painters drew |
| `annex.py`, `village_church.py` | rooms for the finished village, and what stands in St Martin's |
| `street.py`, `market.py` | cobbles, grit, straw, carts, casks, stalls and what lies on them |
| `grain.py` | the maps that only York has: tooled limestone, brushed limewash, and earth without chalk |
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

The hearth is the village's own, corner for corner, and stands here as a copy (`City.lend`).

### What stands in it

[What stood in the rooms](../history/rooms.md) has the lists of goods behind it. `rooms.inn` puts pieces from the library into the house, in its own axes. Each maker takes random numbers for its length, wear, tint and stains, so no two of a kind are alike. A `Room` notes on the way what the game asks:

- `bench` and `place` note a seat, the feet before it and a place for the sword. `bed` measures the height of sheet and pillow on the finished mesh, so whoever lies down lies on the cloth.
- What has a barrier is shut for feet. Forms, stools and the chair have none, since he goes close to them to sit.
- `lamp` hangs a lantern that burns from dusk to dawn.

`build.py` stops with a list when a seat or a spot for people cannot be reached from the bar. The game counts ways on squares of 25 cm, so a passage needs about 60 cm to be one.

The floor is a mesh of its own that is trodden down along `Inn.ways` and rises by the walls. Rushes, chaff and ash lie by the same ways. `rooms.use` darkens walls and posts where backs, hands and feet have been.

## What is shared

Houses that he can stand before are all different and lie in the scene once. Their roof tiles are not: a strip of tiles of a given length and number of courses is one mesh with many copies. So are the pieces of paving, the litter, the tufts of grass, posts and bars of fittings, and thirty houses that stand for some 2,300 behind the streets. A piece of paving is half a metre across with every cobble modelled, and it is placed with the slope of the ground.

## Ground, paving and weather

The earth of the streets and fields is the village's own ground with its grass, tinted by York's clay, so rain darkens it and stands in it as it does at home. `Ground.wear` says for every cell of 0.125 m how much earth lies on the cobbles, how damp it is, and how deep a rut or gutter goes. The cobbles are laid to one level, pieces of 0.5 m out of a stock of 6 by 6 m, and the earth comes over them or not. So a patch of mud fades in stone by stone and has no edge of its own.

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
