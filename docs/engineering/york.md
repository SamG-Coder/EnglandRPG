# York as a scene

[What stood there and how we know](../history/york.md) · [Visibility, memory and motion](residency.md) · [The village](holding/README.md)

A second place with a scene of its own: the whole city within its walls, 1,480 by 1,336 m, with its rivers, bridges, bars, castle and the first houses outside. Everything in it is made from numbers by [`tools/city`](../../tools/city/build.py), except most of the maps, the grass, the five kinds of trees and bushes, some furniture of the inn and the sky, which are the village's own.

## Make it again

~~~powershell
python tools/city/whole.py out/york out/holding/village
.\out\EnglandRPG.exe --york --live out/people/york.json
~~~

The first line needs numpy, scipy, a prepared village and about five minutes. It writes `york.json`, `york.bin`, `york.maps`, `york.heights`, `york.surfaces.json` and a folder `trees`. `build.py` in its place made only the first quarter, from the road outside Monk Bar to the Thursday Market. It stops now as long as `york-places.json` knows the people of the whole city. The cast is a file as in [the living village](../running.md#the-living-village), with two men at least and without `yard` and `beasts`. William is the first. The second stands inside the bar as its porter.

| File | What it makes |
| --- | --- |
| `plan.py` | lines of streets and fronts, the wall, where he begins, heights of the ground |
| `ground.py` | the earth, its slope, and the barriers from everything that stands in the way |
| `house.py` | timber houses with jetties, braces, shutters, tiles and the openings of the shops |
| `shops.py`, `stock.py` | the room behind each open shop and its trade; the goods, the tools and the work in hand |
| `within.py` | the ground floor of a house for whoever goes in: walls round the shop, ceiling, stairs, hood over the hearth, windows and door to the yard |
| `household.py` | who lives there and what they have, as copies of a few dozen pieces, never in the way |
| `doors.py` | the leaves of the doors, and which of them can turn |
| `solids.py` | boxes that say where the walls are of whatever has copies |
| `roof.py`, `front.py` | the look, the strips and the ridge of a roof; the order of doors, shops and windows of a front |
| `stone.py` | walls of blocks, arches, tracery, battlements |
| `gate.py`, `church.py` | the bar with its barbican, the churches |
| `fabric.py` | the Minster from outside, and what weather and smoke have done to it |
| `minster.py`, `gothic.py` | the Minster from inside: piers, arches, vaults, windows, floor; mouldings drawn along a path |
| `glazing.py` | stained glass: painted panes that light passes, held in lead |
| `minster_goods.py` | what stands in the church, and what of it shuts the ground |
| `close.py` | the churchyard: its wall and gate, ways, graves, trees and houses |
| `footing.py`, `bounds.py` | walls that go down to the ground on a slope, and fences where a street would end at nothing |
| `inn.py` | an inn that he can enter: its walls, floor and hearth, and what the game has to know of it |
| `rooms.py` | what stands in it, where each thing stands and the traces of those who use it |
| `furniture.py`, `wares.py` | the library: furniture, and the small things on it, over it and on the pegs |
| `carve.py` | carved and painted figures, cut out of a distance field |
| `mural.py`, `scenes.py` | paint on plaster as thin sheets with worn edges, and what the painters drew |
| `annex.py`, `village_church.py`, `village_rooms.py` | rooms for the finished village: what stands in St Martin's, in a house and in the barn |
| `tackle.py` | what a village owns: yoke, flail, distaff, beds of straw, bow and arrows |
| `street.py`, `market.py` | grit, straw, waste, carts, casks, stalls and what lies on them |
| `setts.py` | the paving: rolled stones rammed on edge, each one its own shape, copied in half-metre pieces and laid one by one where a stretch ends or is worn out |
| `mire.py` | the runnels as one piece from end to end with the engine's own water in them, and trodden mud with the marks of hooves, shoes and wheels in which rain stands |
| `grain.py` | the maps that only York has: tooled limestone and brushed limewash |
| `weather.py` | patina, rain streaks, moss, splashed mud and soot on stone |
| `people.py` | where people can sell, buy, talk, walk and live, for `assets/life/york-places.json` |
| `build.py` | puts the first quarter together and writes the scene |
| `town.py` | the whole city in numbers: streets, rivers, bridges, bars, churches, great houses, staiths, stalls |
| `plots.py` | the houses along those streets, and what fills the ground behind them |
| `backs.py` | who owns the ground behind the houses: yard, beds, orchard and path of each plot, its fences, sheds and trees, the gardens of the great houses and the churchyards |
| `garden.py` | what stands on it: beds of vegetables, tenter frames, sheds, lean-tos, washing, haystacks, and stooks for the fields |
| `masons.py` | the masons' yards at the Minster and in the castle, and what stands by the castle's stable |
| `earth.py` | the ground of the whole city with its banks, ditches and beds of rivers, and the fields, roads and rivers outside |
| `bars.py`, `spans.py`, `quay.py`, `dam.py`, `landmarks.py` | walls and gates; bridges; staiths and boats; what holds the pool of the Foss; castle, abbey, friaries and hospital |
| `swims.py` | the slips into the rivers, their shores and the boxes that keep everybody else out |
| `wards.py` | where people live, sell, talk and keep guard in the four quarters round the first one |
| `whole.py` | builds on `build.py` and writes the whole city |

The origin is the middle of Monk Bar, x is east and y is north. Metres are true, streets are not shortened.

## From a quarter to a city

`whole.York` is `build.City` with more steps. The first quarter keeps its houses, shops and people where they were. All is one scene, so that the law, the guards and the people need to know nothing of districts.

- **Copies.** Some 60 fronts of the first quarter and new ones are used again along the other streets, never twice within 42 m, each with a look of its own for its roof. So 2,500 houses cost few corners more.
- **Footings.** Copies have a level foot. [`footing.py`](../../tools/city/footing.py) looks under every church, wall and shed and builds the stones on down where the ground falls away.
- **What stops him** is drawn on squares of 12.5 cm in the first quarter and of 25 cm elsewhere. There a doorway of 80 cm in a house that lies askew left only 40 cm, less than the 44 cm that he needs. So the squares are 12.5 cm in every house and before its door (`Earth.indoors`), and [`test_town.py`](../../tools/city/test_town.py) turns a doorway through all directions.
- **Borders.** [`bounds.py`](../../tools/city/bounds.py) walks over all that he can reach and sets a wattle fence wherever that ends at nothing one sees. A tree is something. Only the weeds come after it. [What that check asks](york-walk.md#the-check-of-the-borders).
- **Heights.** The grid of 25 cm has 31.6 million points. `york.heights` holds them as whole millimetres in two bytes, and the scene names only its shape ([site.rs](../../src/site.rs)). `decks` are floors that have a height and no way in, such as the rooms of the shops on the bridges.
- **Ground.** Sheets of 12 cm to 16 m lie inside each other, finest in the streets and on the edge of the staiths. A hem hangs from each edge, and two sheets lie over each other for more than a cell of the coarser one, because the rim of each dips under the other. Otherwise the finer one seems to float. Outside of the map the coarse sheet lies only 14 cm deep (`Earth.OUTER`), and the finer one along the roads goes down to it at its rim (`Earth.sunk`). It was 45 cm once, and one saw a row of dark steps from Walmgate Bar.
- **Banks.** `Earth.grown` lets grass come and go on them without an edge, and `York.sward` sets some 26,000 tufts there. Where the wall of a staith ends, earth slopes down round it into the water. The slips are dug into the bank and filled up where they run beside the water (`swims.cut`).
- **Rivers.** He can swim in the Ouse from 360 m above Ouse Bridge to 330 m below it, though not under it, and in the Foss from its bridge to the dam. `waters` and `deep` in the scene are the same as on [the road](people/horse.md#the-road-to-york). A long river is cut into charts of 84 m that overlap by 14 m, more than a chart looks round, so none of the cuts counts as a shore.
- **People.** The quarters have ids that begin with their name, such as `ousegate-stall-fish-1`. `local` in [rounds.rs](../../src/parish/rounds.rs) takes the name off, so whatever holds for a stall, a shop or a cell holds there too. [Bodies for more people than there are bodies](../production/more-people.md#one-body-for-several) says who is seen.

`tools/city/test_town.py` checks it: every street can be walked from Monk Bar, no house stands in a street or in the water, one goes level under every bar, a slip leads down into every water where he can swim, the ground goes on without a step round the ends of the staiths, and the first quarter lies as it lay.

### Behind the houses

`backs.Plan` knows the owner and the use of every half metre inside and outside the walls. Each front gets a strip back to where the plot of the next street begins. Near the house lies the yard, with a cask, a wood pile, a midden or a shed. Then come beds, grass or fruit trees, and a path along one side. Ground that no front reaches is divided into closes. The walls of great houses get barns and lodgings along their inside. `whole.py` stands copies of a few pieces on it, some 55,000 in all, because the scene has no room for that many corners of its own.

Where a street ends, `town.TRODDEN` says where people go on: to a gate, to the water or to the next street. Nothing stands on those ways, and fences leave a gap for them.

`town.WALLS` are the lines of the bank and the ditch, and no house may stand near them. So a changed line moves houses, and with them the places of the people. `town.STONES` and `town.LOW` let only the stones go further, down to a river without a bank, and `town.masonry` leads every line that ends near a gate into its tower. At a bend both pieces run on until their outer faces meet: `town.pieces` works that out with the size of each, because a piece that is made to fit is also thicker or thinner. Where the bank goes down to a gate, a piece with a deeper foot takes the place of the usual one.

The colour of the fields comes from [`country.py`](../../tools/way/country.py), which the way uses too, in the same metres. So the furlongs go on from one place into the other. A colour lies on the corners of the ground, and those are 4 m apart out there. Each corner carries the mean of what lies round it, else the edge of every strip looks like a saw.

[`holes.py`](../../tools/holes.py) looks straight down on a finished scene and lists every spot without ground. [`check_scene.py`](../../tools/check_scene.py) judges every corner by the program's own rules and names the part that breaks them; the program refuses the whole scene for a single one.

## A house that he can enter

`plan.INNS` names a row, its leg and the houses of that leg that make room for an inn. The houses round it stay as they are. `inn.Inn` is a house of one storey that has walls to be seen from within (`House.within`). It says in its own axes what the game has to know, and `City.inn` turns that into the scene:

- `floors`: the rooms and doorways as free ground with a level of their own. The furniture is taken out of them again.
- `site.fires`: its hearth, at which he warms himself and lights a torch.
- `site.interiors`: how much darker each room is than the street, and the openings that its light comes from.
- `site.seats`: where he can sit and lie, in the form of `assets/life/seats.json`. That list is the village's own. Every other place brings its seats with it ([seats.rs](../../src/people/rest/seats.rs)).

The hearth is the village's own, corner for corner, and stands here as a copy (`City.lend`).

### The houses of the streets

An inn is one house. The others have to be entered by the thousand, so what is in them is shared like the houses themselves.

- **The shell** belongs to the front. `House(enter=True)` asks `within.Plan` where the walls, the stairs, the hearth and the openings to the yard are, and `within.build` draws them into the same mesh. So all copies of one front have the same rooms, and the hall and the chamber cost about 12,000 corners for each of the 150 kinds.
- **The household** belongs to the house. `household.Home` draws one by the place where it stands and sets out copies of its pieces. A map of the floor in cells of 10 cm says what is free. A piece is left out if it would leave less than `WAY` between the street, the hearth, the stairs, the yard and the shop. `household.out_of_reach` asks the same again of the finished map of barriers, with the width of the player, and the build prints what it finds.
- **The shops** keep their goods and their trades. The wall behind the counter has a real doorway now, towards the street door if nothing lies between, else into the hall.
- **Doors.** `door` in `house.py` leaves the opening empty and notes it. `doors.hang` puts a leaf there as a copy, the one of `HIGH` that fits below the lintel after the house has settled. `site.doors` lists them for [doors.rs](../../src/viewer/living/doors.rs). When somebody goes through, a part of the same shape (`Door 05 2 turns 1`, role `leaf`) takes the place of the copy, which the rays leave out meanwhile (`Pose::hidden`). Two of each kind can turn at once.
- **Barred doors.** A door opens to whoever walks straight at it, or to `X`. From nine to five all are barred, by day one house in nine is locked, and from within every door opens. The doors to the yards stay shut, for one cannot walk there yet.
- **Light.** Each house is one volume of `site.interiors` with its windows, doors and counters as openings. A place can have 8,192 such rooms. The shaders only ever see the one round the lens.
- **Who is at home.** `people.indoors` gives those who live behind a door that opens their places for bed and table in its hall.

**The room above.** The map of heights has one level at every point, and in a house that is the hall. `site.lofts` gives the stairs of each house and the chamber over them: how high its boards lie, its walls, the opening, and what stands there. When the player steps onto the first tread, [lofts.rs](../../src/footing/lofts.rs) gives him a floor of his own. Within 1.7 m of him the ground is that of the steps or of the boards, and only the rail, the walls and the furniture up there stop him. Everybody else, and everything farther away, stays on the ground. He comes off the stairs over the landing, which has no rail. If he loads a game that he left up there he is up there again.

The lens knows that floor as well. It stays out of the wood of the steps, out of the floor between the hall and the chamber, and within the walls and under the beams of the chamber (`Loft::lets`). When his head goes through the opening it comes closer, so that the edge of the floor does not hide him. Whoever is above gets no answer from the doors below. Stairs with steps shorter than 15.5 cm would be a ladder against the wall, and are boarded in (`within.LADDER`).

`within.chamber` draws that room into the front, with its boards, its rail and the rafters. `household.Chamber` furnishes it. Behind the windows of the storeys above stand the cards that shine after dark. In the chamber such a card lies on its back wall.

A house with a ground floor of stone has the same rooms. `House.masonry` leaves the doorway and the windows open in its wall, and `within.Plan` lines it from inside.

Where the ground of a neighbour cuts into a house, `within.party` draws a wall along it, up through the chamber if that has one. The tests in `test_within.py` ask that no wall of a chamber ends on open boards, that whoever comes up the stairs can walk to every part of it, and that a hearth stays clear of the stairs. In the game `he_comes_through_the_doors_of_york_and_up_the_stairs` walks through a door of every kind and up every kind of stairs.

### Walls of copies

The game finds out by itself where the walls of things are that stand once. For copies it needs `site.solids`: boxes in the axes of the piece. `House.solid` and `within.Plan.solid` give those of the houses, and `solids.measured` fills the cells of any other mesh and joins them into few boxes. [shells.rs](../../src/footing/chase/shells.rs) turns a line of sight into the axes of each copy near it, which costs no memory on the card.

### What stands in the inn

[What stood in the rooms](../history/rooms.md) has the lists of goods behind it. `rooms.inn` puts pieces from the library into the house, in its own axes. Each maker takes random numbers for its length, wear, tint and stains, so no two of a kind are alike. A `Room` notes on the way what the game asks:

- `bench` and `place` note a seat, the feet before it and a place for the sword. `bed` measures the height of sheet and pillow on the finished mesh, so whoever lies down lies on the cloth.
- What has a barrier is shut for feet. Forms, stools and the chair have none, since he goes close to them to sit.
- `lamp` hangs a lantern that burns from dusk to dawn.

`build.py` stops with a list when a seat or a spot for people cannot be reached from the bar. The game counts ways on squares of 25 cm, so a passage needs about 60 cm to be one.

The floor is a mesh of its own that is trodden down along `Inn.ways` and rises by the walls. Rushes, chaff and ash lie by the same ways. `rooms.use` darkens walls and posts where backs, hands and feet have been.

### The Minster

The church has two skins. `fabric.py` makes the outer one as a single part. `minster.Inside` sets up the inner one from about 120 kinds of pieces with copies, bay by bay, for eight bays of a nave differ in nothing but their glass. A bay is one wall with its arch, passage and window, and turned round it serves the other side.

- **Panes** have a kind of their own, `pane`. They have no map, and the last number of their corner is the share of light that they let through. The path tracer needs no more to make them glow inside and look dark from the yard.
- **Four boxes** of `site.interiors` make the room, since the church is a cross. All four carry the same list of openings, and then they are one room to the game.
- **The lens** keeps out of things that stand once and passes through copies. The inner walls and piers are copies. So `minster.core` puts plain blocks inside them, which nobody sees.
- **The south door** stands open. Between its leaves lies a sill of slabs, 7 cm above the floor, so that no turf comes through it, and `sill` gives feet its height. Under the floor itself the ground lies 14 cm lower (`close.hollow`), for its sheets reach into the walls.
- **Fifteen people** go there (`crowd.cathedral`): one vicar choral at an altar, for the game has only two bodies in such a robe and no double should meet its like, and others who pray, talk, dig a grave or beg at the gate. They are written after everybody else.
- **Shared corners** are written once (`kit.once`). That saved 313,000 corners in the whole city, about a quarter of what the church takes.

## What is shared

Houses that he can stand before are all different and lie in the scene once. Their roof tiles are not: a strip of tiles of a given length and number of courses is one mesh with many copies. So are the pieces of paving, the litter, the tufts of grass, posts and bars of fittings, and 36 houses that stand for some 2,300 behind the streets. A piece of paving is half a metre across with every cobble modelled, and it is placed with the slope of the ground.

## No two roofs alike

A strip has only a form ([roof.py](../../tools/city/roof.py)). What a tile looks like is worked out where it lies ([looks.glsl](../../shaders/looks.glsl)), which costs no corners and no maps:

- Every copy of a strip or of a far house carries a number of 16 bits, `site.looks` beside `site.patches`. It names the clay, the age, the moss, how much was mended, and which roof it is. `City.look` draws up to 16 of them for a house and takes one that is unlike all roofs within 55 m.
- Every tile has a cell of the chart to itself, from 1000 on, so the shader knows which tile of the strip it is. Together with the place of the copy that gives each tile its own tone.
- Bleached ridges, mended courses and patches, dark runs, moss on the north side and lichen come from the place in the world and go on across the strips.

A roof is cut into strips of four to seven tiles in an order of its own. They lock into each other by half a tile, so no seam shows. `House.settle` lets the ridge and the plates sink and gives each roof a pitch between 0.90 and 1.12 of the common one. The strips follow with the two slopes of their copy. Roofs that he cannot come near to have one sheet for each course, and the shader draws the joints.

The cobbles use the same numbers for the colour of each stone. Every stall has an awning of its own, and the cloth differs from the two before it.

Ten roofs seen straight on under a grey sky were measured for repeats, one tone for each tile, with the course spacing taken out and without the ridge, the louvre and the edges in the shade of a wall. The figure is the highest second peak of the picture laid over itself.

| | Before | Now |
| --- | --- | --- |
| Highest second peak of a roof, broad stains taken out | 0.37 to 0.93 | 0.12 to 0.24 |
| The same with the stains left in | 0.38 to 0.92 | 0.13 to 0.35 |
| Highest likeness of two roofs, stains taken out | 0.98 | 0.25 |
| The same with the stains left in | 0.94 | 0.34 |

Tiles thrown at random stay below 0.15 to 0.22 in 95 of 100 tries, depending on the size of the roof. With the stains left in, two of the ten roofs are above 0.25, at 0.27 and 0.35.

A front is drawn up to 40 times and compared with all fronts within 95 m by the order of its doors, shops and windows, also from right to left, its storeys, bays, heights, braces and coat ([front.py](../../tools/city/front.py)).

## Ground, paving and weather

The earth of the streets and fields is the village's own ground with its grass, so that all places share one pair of maps. `site.clay` names a line before the lane into the wood. On the near side of it the shader turns the chips of chalk in that map to brown ([ground.glsl](../../shaders/ground.glsl)). Rain darkens it and stands in it as it does at home. `Ground.wear` says for every cell of 0.125 m how much earth lies on the cobbles, how damp it is, and how deep a rut or gutter goes. The cobbles are laid to one level, pieces of 0.5 m out of a stock of 6 by 6 m, and the earth comes over them or not. So a patch of mud fades in stone by stone and has no edge of its own.

The stones of a wall are cut one by one with worn edges. Every string course, corbel and coping registers itself as a ledge, and `weather.age` draws the streaks below it, the mud at the foot and the green above that in the place where the stone stands. A different age is one number.

Timber is squared by `kit.beams` with `hewn` and `checks`: the edges wander, the faces are cut in facets and drying cracks run along them. `kit.panels` lays plaster by hand, with waves over the whole wall and cracks beside the timbers. `weather.soil` does for wood and plaster what `age` does for stone. `street.drift` is a length of earth, grit and straw, eight of them, and lies along every wall that stands in a street. What stands on trestles gets a `skirt` of earth round its foot.

### Grass and weeds

`weeds.py` makes the plants: nettles, docks, thistles, fat hen, mugwort, mayweed, plantain, henbane, burdock, mallow, clover, and mats of short, rough and dry grass. Leaves are of the kind `blades`: they need no map, and the last number of their corner is the share of light that passes. The large leaves of burdock have ribs, puckers between them and dry rims (`shield`), because one flat shape of that size looks like cut paper. `growth.py` sets them out as the last step of the city, for it asks for every wall, stone and tree that stands there already.

- **Beside trodden ground** the numbers are those of the village. [verge.py](../../tools/way/verge.py) holds them, counted round its cartway: about three tufts on a square metre at the edge, 1.7 at four metres and less than one beyond eight. The road to York uses the same table. Numbers alone were not enough: the ground under the tufts was paler than in the village, and the same grass looked thin on it. So the tones of the turf are the village's now as well.
- **Where he can walk** no meadow falls below a fixed amount, however far it is from a path.
- **Rich ground** gets darker grass, nettles and docks, dry ground gets straw. One pair of functions, `rank` and `faded`, says so for the turf, the mats and the weeds, so that they agree.
- **Where the map ends or another one lies on top** the city's own ground does not say what one sees. On the strip of the road to the village `Growth.cover` asks the lane, else docks would stand in its ruts. And `Growth.beyond` goes on with the verge outside of Walmgate Bar, which stands thirty metres from the edge of the map.
- **`bare.py`** looks for what is left. It draws a map of the distance from every spot of open ground to the nearest thing that stands on it, red where there is nothing for more than five metres, and lists the largest empty places by name of the ground.

Copies cost little. Memory for corners is what runs out, so all plants together take fewer than 100,000 corners. The program allows 1,572,864 copies in one place (`INSTANCE_LIMIT` in [site.rs](../../src/site.rs)).

## The shops

Each open shop gets the room of one of eleven trades ([shops.py](../../tools/city/shops.py)). `choose` draws the trade: never that of a shop within 16 m, seldom that of one within 36 m, and likelier where the history of a street says so. [The shops of York](../history/rooms.md#the-shops-of-york) says what that rests on.

The limed walls, the posts and the beams belong to the row. All else is a copy of a piece from [stock.py](../../tools/city/stock.py), which has one to eight shapes of each kind, so 154 shops cost about as many corners as the goods on their counters did before. Each trade is a function that says what belongs on the counter, on the back wall, on the bench and on the floor. How much of it is there and where is drawn for each shop: the bench stands at the front, along a wall or free, the units on the wall change places, cloth and shoes stand in rows of a kind, loaves, pots, bowls and joints (`MIXED`) stand mixed in all their sizes, and here and there one has been sold.

A shop has no light but what falls in at its opening. So the room is shallow, its walls and its ceiling with the beams are limed white (`LIME`), and the board of the counter is scrubbed pale (`SCRUBBED` in `house.py`) and throws light up into it.

`seller` keeps half a metre square of floor free behind each board, and `people.py` writes it into `york-places.json` as `sells-N` beside the `shop-N` of those who buy, with the trade in `sells`. No street leads there. So whoever sells lives in that house: he comes to the board from inside and goes back that way while nobody sees the place, and to go anywhere else he first comes out of the nearest door ([doors.rs](../../src/viewer/living/folk/doors.rs)). On holy days the shops have nobody. `crowd.py` writes these people last, so that all others keep their names.

The goods on the counters are part of the scene, and nobody can take them. But one thing on the board of about every second seller is real ([york-boards.json](../../assets/life/york-boards.json)). It comes out of his chest when he begins to work and goes back into it when he goes home (`Parish::sets_out` in [trade.rs](../../src/parish/trade.rs)), always where he who plays cannot see it happen. He can look at it and take it, which is theft: the owner asks for it, and if he does not get it he goes to the nearest officer, who comes and asks in his place. The last one of a kind stays in the chest. [boards.py](../../tools/city/boards.py) finds the places. It looks at each board of the finished city from above, takes the gap nearest to the buyer where the thing fits with a finger's room round it, and lays the dearest ware there that has a shape of its own. Run it again after `crowd.py`, and whenever the shops have changed. That these things lie there is our invention.

To add a trade, write a function that takes a `Shop`, and name it in `TRADES` and `USUAL`. To add goods, write a maker in `stock.py` and a line in `STOCK` with half its width and depth.

## Smoke, lit rooms and lanterns

The scene names three things that the renderer draws by itself. None of them exists in a scene that does not have them.

- `site.smokes`: louvres that smoke, each with how thick the smoke is. The eight nearest are drawn over the finished picture, before the enlargement ([smoke.glsl](../../shaders/smoke.glsl)). A plume that takes the place of another fades in with the way he walks ([smoke.rs](../../src/renderer/smoke.rs)).
- Parts with the role `lit_room`: the far wall of the room behind a window. After dark seven in ten of them shine, each until its own hour (`lamplight` in [hearth.glsl](../../shaders/hearth.glsl)). They have no lamp of their own. What falls through the window comes from paths that meet the wall by chance, which is enough for something so dim.
- `site.lamps` and the role `lamp_horn`: a lantern that hangs outside and burns from dusk to dawn. When it is among the four nearest flames it lights what is round it like the lantern of the watch.

## Which parts of the game work there

`site.place` in the scene names the place, and `place` in the saved state says where he is ([place.rs](../../src/parish/place.rs)). Without either it is Wharram. When a scene of another place opens, what lies about in the old one is laid aside until he comes back, and he begins where the scene begins.

The [road to Wharram](people/horse.md#the-road-to-york) arrives before the bar, and it leaves at the hurdle on the other end of the same road. The horse that he comes with is there, and a rail to tie her up.

Systems that know places in the village rest in York: service, herbs, labour, wood and the watch. People with their days, his horse, fights, hours, weather, waiting, clothes, the torch, food, his pack and things on the ground work as they do at home, and the inn has a hearth, seats and beds for him (`ANYWHERE` in [living.rs](../../src/viewer/living.rs)). Buying and selling, the law and the punishments work there too (`CITY`).

### The law of the city

[town.rs](../../src/viewer/living/law/town.rs) is what differs from the village. The officers are the people of York with the office `serjeant` ([bounty.rs](../../src/parish/bounty.rs)). They stand at the bar, on the market and go round, and two watch at night. Whoever sees a deed within about 8 m runs away, others stare, and one of them fetches the nearest officer. As soon as an officer steps in, whoever was fighting with him stops, so that he has the time to answer. The officer names a fine. If he pays (`X`), it is over. If he refuses (`N`), or cannot pay and does not come along, all officers who know of it take him by force, and he can still give himself up.

[cell.rs](../../src/viewer/living/law/cell.rs) is the prison. He sits in the kidcote with three others, can talk to them, and waits until he is let out on the market with his things, his sword included. If he leaves the city while something is open, the sum of the fines and half as much again is the price on his head there. It is counted for each place by itself, stands on the page of his debts, and all officers know him when he comes back.

The room of the kidcote lies behind the houses of the market, where back yards would grow. `build.py` keeps its floor as `self.prison`, and the plan of the back yards leaves it free. The three other prisoners need a body in the cast like anybody else: whoever is neither named there nor listed as a double of somebody is never seen.

If he is struck down in York he wakes in the hall of the inn.

`tests/town.rs` plays all of it without a picture. [gaol.py](../../tools/city/gaol.py) builds the room.

### Signs and names

[signs.py](../../tools/city/signs.py) hangs a carved piece of the trade over every open shop, on the post nearest to it that has no other sign within 2.3 m, and a bush over some houses that have no shop. Three of each kind are drawn and copied. `site.streets` holds the names of the streets with the line of their houses, and [streets.rs](../../src/viewer/living/streets.rs) says the name when he has turned into one, not again before he has been away for four minutes, and never while somebody speaks or fights.

He can go at anybody in the streets, with his fists or his sword. The light people have an inside of their own for that ([townsfolk.py](../../tools/combat/townsfolk.py)). They put up their hands, give up, bleed, fall and die, but no wound opens on them.

## What closes the streets

Nothing does within the walls. The roads that lead out of the other bars end at a field gate, and the road by Monk Bar goes on to Wharram.

The whole floor is a grid of 0.125 m cells. Free are the polygons of the streets, less whatever stands in them. The cells that are left over are joined into boxes, which are the barriers of the site.

Two names matter to the program. The ground has to be called `Ground |` and something, for only then does the camera know it as terrain and not as a thing to stay out of. And what nobody can touch, such as the churches far off, goes in through `beside()` as a part with a single copy, which the camera leaves alone. A first version did neither, and starting it took 33 GB of main memory. We changed both at once and have not tried them one by one.

## Who stays where

`people.py` and `wards.py` choose houses, shops and rounds evenly out of all that there are. One house more or less in some street would shift every choice behind it, and half of the city would get other homes and trades. A player's deeds are kept under these names. So `people.stay` reads the file as it was: everybody keeps his place, whoever now stands in a wall or a barrel steps aside to the nearest free spot, and what is new comes behind all others. Set `forget` on the city to choose afresh.

## Room for people

The largest free field of the market is 25 by 28 m, with its corners at (-222.4, -357.7), (-205.4, -338.8), (-226.2, -320.1) and (-243.2, -339.0). The cross stands just outside its western side.

## What it costs

Measured on 26 December 2026 on an RTX 5080 at 2560 x 1440 with DLSS 5 and all 110 bodies, once for 180 pictures at each place. These are rendered pictures, without Frame Generation. The left column is the city of that morning, before grass and weeds were set out and before the list of copies lay on the card.

| Where he stands | Card before, middle | Card, middle | Card, 95 of 100 | Processor, middle |
| --- | --- | --- | --- | --- |
| By the cross in the market | 27.2 ms | 25.4 ms | 26.5 ms | 5.6 ms |
| In Goodramgate | 25.1 ms | 23.4 ms | 25.1 ms | 4.8 ms |
| On Pavement | 26.0 ms | 24.5 ms | 25.3 ms | 4.0 ms |
| In Stonegate | 20.1 ms | 20.2 ms | 26.0 ms | 3.9 ms |
| In Fossgate | 23.8 ms | 22.4 ms | 23.9 ms | 4.1 ms |
| In Walmgate | 26.1 ms | 24.8 ms | 25.9 ms | 4.0 ms |
| In Micklegate, at the corn market | 25.6 ms | 24.1 ms | 25.7 ms | 4.1 ms |
| On King's Staith | 24.9 ms | 23.4 ms | 24.6 ms | 3.9 ms |
| In the yard of the Minster | | 25.8 ms | 27.2 ms | 3.9 ms |
| In the Minster | | 22.9 ms | 23.6 ms | 3.8 ms |

The whole city has 37.3 million triangles and 29.0 million corners in 2,385 parts, and 1,408,332 copies, which come to 5.5 thousand million triangles. The halls and chambers of 2,804 houses are among them. With all its people and DLSS 5, but without Frame Generation, it takes 8.0 GiB on the card at 2560 x 1440. That is 0.4 GiB more than when the houses were closed.

Houses behind the streets and far churches are built coarser: sheets for the courses of tiles, plain arches, stones without a worked rim. Corners go where he can come near.
