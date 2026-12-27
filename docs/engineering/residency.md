# Visibility, memory and motion

The aim is to keep the same surfaces available to every ray at any viewing distance. The placement layer instances full TreeGen prototypes. MeshMerge groups compatible mesh ranges for I/O. An optional GPU cache controls where a ray reads **immutable vertex attributes**. These choices are independent.

## What stays resident

All acceleration structures, indices, wind inputs and animated positions stay on the device. Primary, shadow, glass, hearth and later bounce queries traverse the same instance set. No visibility or distance test removes an object from the scene. The static source prefix is split into complete 36 KiB blocks of 1,024 vertices. Each logical block address resolves to a coherent host record or a byte-identical copy in device memory. The final partial block stays in the live buffer. This makes a miss a bandwidth cost.

Use `--mesh-cache-mib 512` to cap the immutable attribute cache at 512 MiB. Zero, the default, keeps all vertices on the device. If all complete blocks already fit the renderer uses the direct path. The budget does not include acceleration structures, the live suffix, the complete host copy, maps or image buffers. The source is still loaded at startup. Disk paging during game play and eviction of acceleration structures are outside this implementation.

## What fills the card

Six forms of the same data take less room and give the same picture. The people of a crowd come and go as well, see [below](#people-who-come-near).

- **Structures that stand still** are built with room for the worst case, because the driver has not seen a triangle when it answers how large they will be. Afterwards the card knows the true size, and each is copied to a place of just that size ([press.rs](../../src/accel/press.rs)). In the Village that leaves 883 MiB of 2,860. At most 512 MiB wait for their copies at a time, so loading needs less room as well.
- **Hair** is stored as round threads where the card knows them, a middle and a radius in place of three corners and six triangles ([Hair](hair.md#round-threads)). With three men in the Village that leaves 7,140 MiB of 9,240 on the card, pictures included.
- **Skin and clothes** keep whatever never changes about a corner once, in 44 bytes ([bodies.rs](../../src/accel/bodies.rs)). Only its place and its normal lie there twice, 16 bytes for this frame and 16 for the last one. The places are exact. Normals and shades are rounded far below one step of a picture. The structures of whatever changes shape are shrunk as well ([moving.rs](../../src/accel/moving.rs)): one that has rested for 60 updates is copied to a place of its true size, where it can still be refitted. What does not show, such as hair below a shirt or a cote in his pack, has no structure at all. With three men in the Village that leaves 6,346 MiB of 7,130, and one more man takes 492 MiB instead of 701.
- **Maps** that say no more than colour, slope and roughness are folded when a game is loaded ([fold.rs](../../src/scene/fold.rs)). The roughness moves into the alpha byte of the colour, which was constant, and the third plane goes. In the Village with three men that leaves 702 MiB of 926. Leaves, water and the two layers of the ground keep the full form. Studio replays keep it too, because their reports name maps by the old addresses.
- **Everything else that has a surface** takes 36 bytes a corner instead of 64 ([corners.rs](../../src/accel/corners.rs)). Its place and its position on the maps stay exact. Its normal is a point on an unfolded octahedron, the colour has half precision, and map, blending and lamp are one number in a short list, because the village has only 147 different sets of them. Sixty-four faces that follow each other name their lowest corner and count from there in one, two or four bytes. Faces of people stay whole numbers, because wounds change them and their structures are refitted from them. In the Village with six men and three horses that leaves 1,492 MiB of 2,657.
- **What our own denoiser remembers** is on the card only while it runs. Ray Reconstruction keeps a past of its own and never looks at ours, so with it on there is no room for ours. At 2560 × 1440 with DLSS Quality that is 425 MiB. A view of single layers brings it back.

While a scene loads, all of it passes over one tray of 128 MiB on its way to the card ([tray.rs](../../src/accel/tray.rs)). What the card has is let go of on the way: first the maps, then the corners, then the faces ([slim.rs](../../src/scene/slim.rs)). Whatever still asks for the whole scene has to be made before that, so a game works out its ground, its fight and its doors first. Blocks of 32 MiB and more have pages of their own ([heap.rs](../../src/heap.rs)), and Windows has them back at once.

What Windows had promised to York at its worst was 19.3 GB before and is 15.1 GB now, with 110 people (27 December 2026). A replay in the studio keeps its source until the first picture.

`memory.ledger_megabytes` in a timing report, and in the `card.json` of a played list, names the line of the program behind every large buffer on the card.

With six men, three horses, Ray Reconstruction and Neural Rendering at 2560 × 1440 the last two take the card from 10,221 to 8,666 MiB (25 December 2026). Fifteen pictures of the old and the new form, from a face at arm's length to the whole village from above, differ by 0.09 to 0.82 of 255 steps. Two pictures of the old one with different noise differ by 0.20 to 3.22. No colour of any picture shifts by more than 0.06 steps.

## People who come near

Everybody in York has two forms, one for whoever stands before him and a light one for the rest of the street. The game shows the near one within about 10 m. With 109 people the near forms and their large skin maps took more of the card than the whole city had for its ground, although hardly ten of them show at a time. Now only the light forms are always there. A near form has its numbers and its addresses for good, but memory only while he is close.

- **One file** holds the near forms of a cast, ready for the card ([crowd.rs](../../src/crowd.rs)). `EnglandRPG.exe york.json --pack-crowd` writes `york.crowd` beside the cast ([pack.rs](../../src/crowd/pack.rs)): 63 forms and 34 skin maps in 1.4 GB, in about ten seconds. Each form is found by the digest of its manifest, and of the names, sizes and times of its files. Whoever has been made anew since then is read from his own files as before, and so is everybody if there is no such file or the card has no sparse binding.
- **Pages** come and go under buffers that never change ([pages.rs](../../src/gpu/pages.rs)). Somebody gets one block of memory, bound to all his places at once, and a transfer queue fills it from a tray of 16 MB. No address, no descriptor and no structure of anybody else changes, and no picture waits.
- **Who gets one** is decided before each picture ([accel/crowd.rs](../../src/accel/crowd.rs)). He begins to come at 13 m and goes at 16 m, counted as it looks in a picture that is 60 degrees wide, so a narrow lens fetches from farther away. Whoever is behind the lens counts as twice as far away. The nearest comes first, two at a time. All of them get 768 MiB together, and 512 MiB of the card always stay free. If that is not enough, the farthest one that no picture has shown lately makes room.
- **Nobody is ever missing.** Until all of his near form has arrived he wears the light one. That one has a smaller copy of the skin map, 128 × 1024 for 512 × 4096, which is still finer than a step of the picture at that distance.

York at 2560 × 1440 with 110 people, DLSS Quality and Ray Reconstruction (27 December 2026):

| | All near forms | Those who are near |
| --- | --- | --- |
| Card, pictures included | 9,573 MiB | 7,446 MiB |
| Card in the fullest part of the market | 9,891 MiB | 8,447 MiB |
| Middle time of the card over eight places | 19.06 ms | 19.15 ms |

Eighteen pictures of six people, at 1.1, 5 and 9.4 m, differ by 0.00 to 1.01 of 255 steps from the old ones. Two runs of the old one differ by 0.00 to 1.00.

## Whoever is out of sight

In the village and on the road everybody has only his full form. Its structures alone take 60 to 80 MiB for each man. [sight.rs](../../src/viewer/living/sight.rs) looks between the lens and everybody who is 60 m or farther away, four people in each picture. Houses, walls and hills hide somebody, leaves and grass never do. Whoever could not have been seen for three seconds goes on with his day, but the card has no structures for him ([moving.rs](../../src/accel/moving.rs)). He is looked for 1.5 m to either side of him, at the height of a knee, of his eyes and of a rider. So his structures are there again before he comes round the corner. A place that is made beside the game begins with nobody but the player, and brings the others as soon as one could see them.

His corners in this frame and in the last one take another 90 MiB for each man. While the card has less than 3 GiB left, whoever is away gives those back as well ([away.rs](../../src/accel/away.rs)). A transfer queue takes the pages from under the buffers, one person at a time, and lays them there again when he comes back. He shows as soon as they are there. Nothing has to be fetched for that, because the first picture with somebody works out both places afresh. Whatever never changes about him stays: how he looks, what moves each corner, and his maps.

## What two places have in common

The village and the road show the same men, the same horses, the same bark and the same chalk, and so do the road and York. Each place holds the maps of all that in its own buffer, but the bytes lie on the card only once.

- **A mark** says what the bytes are, not where they come from: the SHA-256 of all whole pages of 64 KiB in a record ([common.rs](../../src/accel/common.rs)). Only records and chains of smaller maps of 1 MiB and more get one.
- **The shelf** knows which marks are on the card ([shelf.rs](../../src/gpu/shelf.rs)). It holds nothing itself. When the last place that uses some memory goes, that goes as well.
- **The memory** lies under the buffers of both places by sparse binding ([pages.rs](../../src/gpu/pages.rs)). What is there already is neither sent nor allocated again. No number of a map changes, and no shader knows of it.
- **Large records begin with a page** (`next_record` in [scene.rs](../../src/scene.rs)), after they have been folded. Otherwise the same map would lie across the pages of two places in different ways, and no page would be the same. The picture never depends on that, only the saving does.

A card without a transfer queue for sparse binding, or without aliased pages, gets everything of its own as before.

## How the cache is filled

The initial fill prioritizes shared prototypes and then distance to block bounds. The trace pass records demand in a bit set. The scheduler ranks repeated requests over the last eight observations, protects the two most recent uses and limits uploads to 64 blocks (2.25 MiB) per frame. Copy and address updates are ordered against the previous submission. Primary sampling and secondary transport keep their random sequences. See [residency](../../src/renderer/residency.rs), [GPU transfers](../../src/renderer/vertex_cache.rs) and [ray-hit access](../../shaders/vertex_pages.glsl).

## Another place beside the game

The village, the road and York are three scenes, each with its own zero. The road lies between the other two, and at both of its ends it goes through a lock, a stretch that both scenes show alike. 480 m before a lock, or 240 m if the way lies behind it, [locks.rs](../../src/viewer/locks.rs) fetches that place, and in the lock he goes over between two pictures. A little farther behind it, at 520 and 300 m, the place before goes again. So about half way between the village and York the one makes room for the other, and a rider at a canter leaves more than a minute for the next place. The parts are these.

- [stream.rs](../../src/viewer/stream.rs) reads the place on one thread and builds it on the card on a second one. Both have low priority and a pool of six cores ([beside.rs](../../src/beside.rs)). The clothes of every picture are worked out in the common pool and would wait there behind whatever takes long. A thread that is started by one of these has to ask for a pool as well, as the one that reads the skins for the blood does.
- The second thread never submits. It hands each command buffer to the window (`src/gpu/slice.rs`), which sends at most one behind each picture. The portions follow the time that the last ones took, with 2.5 ms of the card as the aim. The people of the place get into their pose three at a time.
- While the driver gives room or takes it back, the picture waits for its own calls, and the card cleans whatever it gives. So the structures are built in one room that is used again and again, the finished ones share yards of 32 MB, and a buffer above 64 MB is joined from pieces of 64 MB by sparse binding on a transfer queue (`src/gpu/gentle.rs`). After each piece the thread rests. The old place goes the same way.
- As soon as the card has the scene, the loading thread lets go of what lies in main memory, 8 MB at a time with rests in between (`src/heap.rs`). Windows takes memory back under a lock that all threads want.
- [grounds.rs](../../src/viewer/grounds.rs) holds what the game needs of a place besides the card, and `Renderer::goes_over` puts the other place in. The camera, he himself, his horse and whatever lies near him move by the shift of the lock from `assets/life/roads.json`, with their clothes, their blood and their last picture. So the next picture has a true one before it, and neither DLSS nor Frame Generation begins anew.
- Nobody may vanish or appear before his eyes. As long as he could see somebody of either place he goes on in the lock, at the most until 6 m before its end. Whoever is after him gives up 36 m before the lock and looks after him ([hunt.rs](../../src/viewer/living/law/hunt.rs)).

A place is fetched in two steps, and `takes` in [locks.rs](../../src/viewer/locks.rs) says what each of them needs. The numbers are a little above what was measured. Those of the card hold 1.2 GiB that Windows takes away from the game as soon as it holds two places, for the other programs.

| | Card | Memory to read it | Memory at the most, with the card |
| --- | --- | --- | --- |
| The way | 4.2 GiB | 4.6 GiB | 7.0 GiB |
| York | 6.1 GiB | 7.6 GiB | 11.0 GiB |
| The village | 6.3 GiB | 8.8 GiB | 10.5 GiB |

1. It is read if the memory has room for that and 2 GiB more for all other programs. Only one place is read at a time, even if nobody needs the one before any more.
2. It is built if the card has room for the place and 1.25 GiB more, and the memory has room for the rest and 1 GiB more. Until then it waits. If other programs fill the card meanwhile, the place that he comes to stays as long as 512 MiB are left, even if Frame Generation has to stop until he is over. The place behind him goes as soon as less than 1 GiB is left, and then Frame Generation comes back. If the memory has less than 1 GiB left, a place that waits goes as well.

If he is in the lock before the place is there, but it is on its way, he falls into a walk, on foot or on horseback, and comes to a stand two metres before the end (`waits` in `locks.rs`). The lock is 59 m long, so that gives it 40 seconds. That happens only if he begins near a lock and rides off at once.

If the card or the memory has no room, he goes over in the dark like on every other road. Whatever has been read of the place goes with him (`Locks::read_ahead`), and so do the programs, the film, the sky and DLSS (`Renderer::leaves` and `Renderer::with`). So only the way to the card is left. From the way into York at 2560 × 1440 that was 38 s and is 7.5 s.

What counts as room in the memory is what Windows can still promise, with its file on the disk, and whatever lies on the card counts too. When all of it is promised, Windows makes that file larger and refuses everything meanwhile. Rust ends a program whose block is refused, so `src/heap.rs` asks for up to 20 seconds again.

On a GeForce RTX 5080 with 16 GB any two neighbours fit on the card together at 2560 × 1440, with DLSS Quality, Neural Rendering and 6x Frame Generation. He went over all four locks one after the other without a dark picture, and Frame Generation never stopped (27 December 2026):

| | On the card | Left of the card with both |
| --- | --- | --- |
| Village to the way | 10.7 s | 2.6 GiB |
| The way to York | 18.4 s | 2.4 GiB |
| York to the way | It was still there | 1.6 GiB |
| The way to the village | 18.7 s | 2.8 GiB |

The browser tests of another project came and went on the same card meanwhile and took up to 2.5 GiB of it. The village had to go again once because of that. It came back in time after half a minute. These tests also slowed the pictures, so they say nothing about the speed. On a quieter card the rendered pictures from the village into the way took 33 ms, and the longest one 43 ms.

**How fast it can go.** A step `fly` of a [list](motion-studio.md) sends the view along the road at a set speed, and `flight.json` says when each place was there and how long the view had to wait for it. From 48 m before the first lock through York and back to the village are 2,870 m. At 2560 × 1440 with DLSS Quality and Neural Rendering, without Frame Generation (27 December 2026):

| | 20 m/s | 40 m/s |
| --- | --- | --- |
| The way, York and the village were there after | 11.0, 28.7 and 31.7 s | York after 33.2 s, the village not before the end |
| It waited for them | 14.2 s in all, 8.6 of them at the first lock, where it sets out so near | 30.0 s |
| Longest picture | 141 ms | 156 ms |
| Dark pictures | none | none |

So 480 m are enough up to about 15 m/s. The fastest horse goes 5.2 m/s and leaves three times as long as York needs.

Speed is not what brings the darkness, memory is. In two other flights at 10 m/s other programs had taken 3.5 GiB more. The way had no room beside the village then, and the first lock was dark for 8 seconds.

`ENGLANDRPG_ROAD` holds the options of the game for the test that measures this, `he_goes_from_place_to_place_without_a_dark_picture`, and `ENGLANDRPG_WAYS` the places one after the other.

## Reproduce the storage comparison

Use a prepared village and the same planting file across all runs. Generate the route as in the [studio guide](studio.md). Choose fresh output directories. Run separate timing passes with `--record timing` to exclude image capture overhead.

~~~powershell
$exe = './out/EnglandRPG.exe'
$scene = 'out/holding/village.json'
& $exe $scene --mesh-merge out/pages-test
$run = @($scene, '--mesh-stream', 'out/pages-test', '--plantings', 'out/forest/forest15000.json',
         '--route', 'out/forest/proof.json', '--dlss', 'quality', '--temporal', '--validate',
         '--width', '1600', '--height', '900', '--warmup', '24', '--depth', '8',
         '--nee', '2', '--bounce-nee', '1', '--exposure', '0.95', '--filmic',
         '--micromap', 'auto', '--leaf-normals', 'surface', '--sky-coverage', '8',
         '--record', 'movie', '--keyframes', '63,127,191,255,319,383,447,511,575,639')
& $exe @run --sequence out/resident
& $exe @run --sequence out/cache --mesh-cache-mib 512
& $exe @run --sequence out/repeat
python -B tools/studio/check_residency.py out/resident out/cache --out out/comparison.json
python -B tools/studio/check_residency.py out/resident out/repeat --repeat --out out/repeat.json
~~~

The checker compares retained data exactly and reports the first difference. A mismatch exits nonzero. Movie captures contain only the final display, so no path count conclusion follows from those captures. Use separate analysis passes to inspect the linear planes and ray totals. Keep the dimensions, warmup, seed, depth, coverage, layer, route and validation state matched.

## Baseline results

Measured on a GeForce RTX 5080, the original 30-view village pack with 15,000 extra plantings contained 568 bottom-level structures, 88,898 instances, 37,828,994 distinct triangles and 2,806,802,442 triangles counting placements. In an omission test one oak blocked all 61 sampled solar rays to a patch of ground. When the camera faced away, removing the tree raised mean display luminance there from 44.11 to 78.96. Three unrelated areas were unchanged.

The 640-frame replay with 24 warmup frames used 21,075 static blocks. The 512 MiB configuration had 8,192 slots and replaced 2,172 blocks. Resident vertex payload fell from 1,596,640,752 to 791,535,464 bytes, saving about 768 MiB. The allocation report separately tracks host backing, peak buffers and driver usage.

| Comparison | Evidence | Exact match |
|---|---|---|
| Room under cache pressure | 40 frames, 82,944,000 display bytes and 83 evictions | Yes |
| Forest, 960 × 540 analysis | Ten retained frames. Raw, hit, guide and display matched. The filtered buffer differed in 93 channels by at most 7.45 × 10⁻⁹. | No |
| Forest, 1600 × 900 DLSS 4.5 Quality | Nine of ten retained images matched. At frame 383 mean absolute RGB difference was 0.1105 display levels and the maximum was 41. | No |
| Same forest, direct storage twice | The same frame differed. Mean absolute RGB difference was 0.1102 levels and the maximum was 38. | No |

The repeat is important. The outlier occurs even with an unchanged memory layout. Keep the cache opt-in until the source of the mismatch and the bandwidth tradeoff are better characterized.

## Wind and bright sky

Run `python -B tools/studio/forest_motion.py --scene out/holding/village.json --plantings out/forest/forest15000.json --exe out/EnglandRPG.exe`. The script prints matched capture and scoring commands. Use a single species at a time to limit temporary files. Each replay moves the leaves for 240 frames, then holds the same pose for 240 frames. Two independently seeded reference films and a projected canopy mask separate real motion from image instability. The mask is checked at both 8 × 8 and 16 × 16 samples per pixel.

`--sky-coverage 8` is the default for presentation. It takes fixed, centred visibility probes only near high-contrast foliage against the sky. A non-foliage obstruction cancels the correction. This pass follows reconstruction and cannot feed back into transport, motion or history. Linear references omit it. Use `--sky-coverage 0` for a presentation control.

| Canopy | Static edge RMS | Fast motion RMS | Held fluctuation RMS | Median display overhead |
|---|---:|---:|---:|---:|
| Thorn, 0 → 8 probes | 28.861 → 21.255 | 16.511 → 14.517 | 2.313 → 1.687 | 0.246 ms |
| Oak, 0 → 8 probes | 41.903 → 29.579 | 26.765 → 23.181 | 4.086 → 2.886 | 0.371 ms |

Values are display luminance levels at 1600 × 900 with Quality input 1067 × 600 and validation on. The edge and fast-motion columns use the split-reference noise correction. Held fluctuation measures stability alone. The sky pass has a measurable cost on canopy-heavy views and does not address noise on opaque walls.
