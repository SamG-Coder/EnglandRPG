# Le Stable, a yard with horses

A cottage and a stable under one roof stand beside the lane to the church, with a yard, a close for the horses and a shelter for the cart. Only the [living village](../../production/systems.md) has them. A [script](../../../tools/blender/stable.py) builds them on the ground of the finished village and writes them in the same form, and [annex.rs](../../../src/scene/annex.rs) adds them when the village is loaded. The village itself stays as it is. The game reads the yard if `cast.json` names it under `yard`.

## Evidence and interpretation

**E** A list of 12 April 1368 made at Wharram Percy names "a cottage called 'le Stable', late held by John son of Thomas" ([Calendar of Inquisitions Post Mortem xii, p. 183](https://www.british-history.ac.uk/inquis-post-mortem/vol12/pp169-187)). It does not say where that was or what it looked like. [W1, p. 315](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=331) mentions it where it says that a farm building could become a dwelling and a dwelling a house for animals.

**E** Building 1 on Site 9 "probably served as a stable", because it was rather small and horseshoes and a spur were found in it ([p. 314](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=330)). One yard was cobbled. The others lie sunk, which W1 puts down to cattle and to the scraping up of their dung. The dunghill lay against the wall of a building. A round platform of stone about 1.5 m across may have carried a small stack. Chalk walls, or a bank and a ditch, went round the tofts (p. 315). Beasts were given straw, hay, peas and oats beside the little grass there was ([p. 316](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=332)). Curry combs, parts of bridles, spurs and shoes were found, and the horses stood twelve hands high on average, which is 1.22 m ([p. 320](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=336)).

**E** Site 76 had a building of 4 by 10 to 12 m that is taken for a cart shed with an open front (p. 314). Its good footings and its roof of slates and tiles are more than our shelter has. What is known of carts stands with the [other cart](yard.md#the-southern-cart).

**E** An open shelter for wains and carts was called a helm in Yorkshire. The [Yorkshire Historical Dictionary](https://yorkshiredictionary.york.ac.uk/words/helm) has "a helme" at Preston in 1309–10, "le Helm" in the park at Kippax in 1420–21 and wood that lay on one in 1535. It thinks of a simple thing of timber that was easily put up and taken down, perhaps with a loft for straw and wood. It does not say how one was built.

**R** The stable once served the manor. One end has been made into a cottage, the other is still in use. The slope helps: the cottage stands uphill, the stable one step lower, and its drain runs out at the downhill end. Crucks, daub and thatch are those of the [houses](buildings.md). Three stalls are 1.56 m wide, for horses of 1.28 m at the withers. The helm has forked posts with poles in the forks, brushwood on them and straw on top. Hay is stacked on a stand of chalk under a cap of straw, which is held by ropes with stones, and is cut out from one side with a knife. A trough is hewn from one trunk.

**C** Its place on the map, its plan and everything in it. So are the people who live and work there. None of them is named after a tenant of that list. What rain, hooves and hands have done to the place follows photographs of farmyards of our time and of the last hundred and fifty years.

**Hold** The woven sides of the cart follow a small picture in the margins of the Luttrell Psalter, in which an ape drives. We have seen it only without the number of its leaf.

**Not seen** No picture of a stable, a haystack or a dunghill of the 14th century was found or looked at. The wash of lime on the boards of the stalls, the drain with a kerb and the saddle on the first partition are guesses.

## The ground

The terrain of the village stays, so the yard can only lie upon it. A lattice of 1/64 m carries a layer of trodden chalk and earth a few centimetres thick. It dips under the old ground all round, takes over its colour there, and tufts of the village's own grass stand on the edge. [stable_ground.py](../../../tools/blender/stable_ground.py) lays down where men, horses and carts go. Everything else follows from these ways: they are worn and pale, wheels have cut into them, and mud is thrown up on the walls beside them. Hooves have left about 1,380 prints, most of them before the trough and behind the rail, where the horses stand and stamp.

Two shallow pools lie before the trough. Each is a sheet of water with a second one 3.5 mm under it, which is the mud that floats in it. The water takes the shader of the pond, with its waves and its reflection.

What boots and hooves stand on is smoother than what is seen, because a stiff sole goes from rim to rim. It has the 125 mm steps of the village's own field.

## Straw that is used again

[stable_straw.py](../../../tools/blender/stable_straw.py) builds 30 armfuls of straw and hay from single stalks: fresh, spent, rotten, trodden, hanging, cut with a knife, drawn for a roof. The yard lays them down 1,145 times, turned, sized and tilted to what they lie on. The engine draws each mesh as often as it is named, so that costs next to no memory. Three small mats of moss lie on the thatch in the same way, and so do hurdles and tufts of grass.

## Wear

[stable_wear.py](../../../tools/blender/stable_wear.py) works on the finished corners of the export. Mud covers the lowest half metre of walls, posts and boards, most where a way goes past. Wood is dark and shines where hands and necks rub: the ring of the door and its edge, the rail, the posts of the gate and of the stalls. Horses have gnawed the rail, the partitions and the mangers. Rain has drawn lines in the thatch, and it is green towards the north, over the eaves and in the lee of the ridge. Moss sits where the green is strongest.

## What can move

Doors, shutters, the gate and the cart are parts of their own. The export has them as they stand now. The records are in [yard.json](../../../assets/life/yard.json) under `leaves` and `cart`, and a test compares them with the meshes.

| Leaf | Stands | Pivot | Turn until it is shut |
|---|---|---|---:|
| `Stable \| door` and its irons | open | 3.899, −70.274, −6.922 | −2.9716 |
| `Stable \| front shutter` and its irons | open | 3.597, −72.571, −5.662 | 2.9240 |
| `Stable \| gable shutter` and its irons | open | 4.798, −75.862, −5.682 | −2.9240 |
| `Stable cottage \| door` and its irons | shut | 4.752, −63.638, −6.492 | 0 |
| `Stable cottage \| front shutter` and its irons | shut | 4.456, −65.886, −5.432 | 0 |
| `Stable yard \| leaf of the gate` | open | 8.136, −79.462, −9.077 | 1.7985 |

A leaf turns about the upright line through its pivot, to the left if the turn is positive. `horn` is where a hand takes it, `shut` is the way it points when it is shut, and `barriers` are the boxes around it that have to go when it moves. The door of the stable is one leaf without an upper half.

Each wheel of the cart turns about the axle, a line through −0.250, −81.050, −7.802 along −0.099, −0.993, −0.063. The hubs are given for both wheels, whose radius is 0.666 m. Body, shafts and axle are one group that leans about the same line. It now lies 12.84 degrees forward with the shafts on a trestle. At 0 degrees the bed is level, as with a horse between the shafts. Trestle and chocks are parts of their own. `man` is the place before the shafts and `load` the one behind the tail. `horse` is the place between the shafts. It is free only when the trestle is taken away and the shafts are up, and `barriers` are the boxes that go with them.

## Places

`yard.json` says for each stall, the trough, the rail, the dunghill, the hay, the pegs and every tool where a man stands and what he looks at, and where a horse stands. A horse is given by the middle between its fore and hind hooves. The tests walk a man to every place from the lane and lead a horse of 2.2 by 0.55 m into each stall, to the trough, the rail and the close.

## Light inside

In the living village the eyes [measure the picture](sky.md) and open until it looks bright enough. The `interiors` of the export only say how far they are open at first. By day the light comes in through the door and two windows. The boards of the stalls have a thin wash of lime, and the floor is of pale stones, which carry it further. By night a torch lights the whole stable. A lantern of one candela shows little more than the boards beside it. The hook for one hangs from the first tie. Its place is `lantern` in `yard.json`.

## Make it again

Run from the root of the repository. The first command takes about half a minute. It reads the village and writes `yard.json` and `yard.bin` into the folder, and the places into `assets/life`.

```powershell
& 'D:\BlenderCLR\install\blender.exe' tools/blender/stable.py out/yard --village out/holding/village.json --places assets/life/yard.json
$env:ENGLANDRPG_SITE = 'out/holding/village.json'
$env:ENGLANDRPG_YARD = 'out/yard/yard.json'
$env:ENGLANDRPG_PLAYER = 'out/people/player/resident.json'
$env:ENGLANDRPG_OPPONENT = 'out/people/opponent/resident.json'
cargo test --release -- yard annex --include-ignored
```

The export may have 2.5 million corners and 4 million triangles, and it may take maps only from the village. Both are checked when it is loaded.

It has 1,848,460 corners and 3,117,036 triangles in 138 parts, 5,903 patches and 919 boxes that stop feet. The two files have 157 MB, and the card needs 213 MiB more with them.

At 2560 × 1440 with DLSS Quality, and with Ray Reconstruction and DLSS 5 off, a picture takes 1 to 3 ms longer in the yard and in the lane beside it than on the meadow that was there before. Where the front of the house fills the picture it takes 4 to 5 ms longer. The old houses cost as much: in the same run a picture took 20.3 ms before this front and 20.4 to 21.1 ms before a house on West Row, from the same distance. In the rest of the village no difference was found. The straw takes up to 0.9 ms of the time, the moss none that could be measured.

## Views

Positions are metres in the world of the village, FOV is the horizontal angle. The pictures were taken at half past three in the afternoon.

| View | Eye | Aim | FOV |
|---|---|---|---:|
| From the lane in the north | −1.60, −59.50, −4.60 | 2.40, −70.50, −6.60 | 78° |
| From the lane in the south | −4.40, −80.50, −7.40 | 2.10, −72.50, −6.90 | 78° |
| Yard and house | −1.80, −71.90, −6.10 | 4.60, −71.60, −6.60 | 85° |
| Trough and pools | 1.60, −74.00, −6.20 | −1.60, −75.40, −7.70 | 75° |
| Trodden ground | 2.20, −73.60, −6.15 | −1.20, −77.60, −8.30 | 80° |
| Haystack, cut side | 3.20, −68.70, −5.50 | 1.40, −66.30, −6.00 | 85° |
| Dunghill | 1.00, −72.40, −6.20 | 3.60, −74.40, −7.20 | 80° |
| Cart under the helm | −3.00, −84.20, −7.30 | −0.10, −80.90, −7.70 | 72° |
| Worn door | 1.90, −70.60, −5.60 | 3.90, −70.60, −6.20 | 75° |
| Inside, from the door | 4.90, −69.60, −5.45 | 5.90, −74.80, −6.30 | 85° |
| A stall | 7.38, −73.30, −5.60 | 4.10, −70.70, −6.20 | 85° |

## What is rough

- Nothing moves yet. The parts and their lines are there, but no system of the game opens a door or drives the cart.
- The cottage is closed. Nothing is built inside.
- By day the stable looks nearly black from the yard, because his eyes are used to the light outside.
- The two pools are always the same. Rain does not fill them, and no print holds water.
- Boots go over the ground on a smoother floor than the one that is seen. Over a hoof print it usually lies 5 mm higher, over the deepest ones about 2 cm.
- No straw stirs in the wind. Cobwebs are left out.
- The back of the house has coarser stones and fewer loose straws than its front.
