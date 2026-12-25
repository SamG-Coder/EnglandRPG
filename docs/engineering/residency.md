# Visibility, memory and motion

The aim is to keep the same surfaces available to every ray at any viewing distance. The placement layer instances full TreeGen prototypes. MeshMerge groups compatible mesh ranges for I/O. An optional GPU cache controls where a ray reads **immutable vertex attributes**. These choices are independent.

## What stays resident

All acceleration structures, indices, wind inputs and animated positions stay on the device. Primary, shadow, glass, hearth and later bounce queries traverse the same instance set. No visibility or distance test removes an object from the scene. The static source prefix is split into complete 36 KiB blocks of 1,024 vertices. Each logical block address resolves to a coherent host record or a byte-identical copy in device memory. The final partial block stays in the live buffer. This makes a miss a bandwidth cost.

Use `--mesh-cache-mib 512` to cap the immutable attribute cache at 512 MiB. Zero, the default, keeps all vertices on the device. If all complete blocks already fit the renderer uses the direct path. The budget does not include acceleration structures, the live suffix, the complete host copy, maps or image buffers. The source is still loaded at startup. Disk paging during game play and eviction of acceleration structures are outside this implementation.

## What fills the card

Six forms of the same data take less room and give the same picture.

- **Structures that stand still** are built with room for the worst case, because the driver has not seen a triangle when it answers how large they will be. Afterwards the card knows the true size, and each is copied to a place of just that size ([press.rs](../../src/accel/press.rs)). In the Village that leaves 883 MiB of 2,860. At most 512 MiB wait for their copies at a time, so loading needs less room as well.
- **Hair** is stored as round threads where the card knows them, a middle and a radius in place of three corners and six triangles ([Hair](hair.md#round-threads)). With three men in the Village that leaves 7,140 MiB of 9,240 on the card, pictures included.
- **Skin and clothes** keep whatever never changes about a corner once, in 44 bytes ([bodies.rs](../../src/accel/bodies.rs)). Only its place and its normal lie there twice, 16 bytes for this frame and 16 for the last one. The places are exact. Normals and shades are rounded far below one step of a picture. The structures of whatever changes shape are shrunk as well ([moving.rs](../../src/accel/moving.rs)): one that has rested for 60 updates is copied to a place of its true size, where it can still be refitted. What does not show, such as hair below a shirt or a cote in his pack, has no structure at all. With three men in the Village that leaves 6,346 MiB of 7,130, and one more man takes 492 MiB instead of 701.
- **Maps** that say no more than colour, slope and roughness are folded when a game is loaded ([fold.rs](../../src/scene/fold.rs)). The roughness moves into the alpha byte of the colour, which was constant, and the third plane goes. In the Village with three men that leaves 702 MiB of 926. Leaves, water and the two layers of the ground keep the full form. Studio replays keep it too, because their reports name maps by the old addresses.
- **Everything else that has a surface** takes 36 bytes a corner instead of 64 ([corners.rs](../../src/accel/corners.rs)). Its place and its position on the maps stay exact. Its normal is a point on an unfolded octahedron, the colour has half precision, and map, blending and lamp are one number in a short list, because the village has only 147 different sets of them. Sixty-four faces that follow each other name their lowest corner and count from there in one, two or four bytes. Faces of people stay whole numbers, because wounds change them and their structures are refitted from them. In the Village with six men and three horses that leaves 1,492 MiB of 2,657.
- **What our own denoiser remembers** is on the card only while it runs. Ray Reconstruction keeps a past of its own and never looks at ours, so with it on there is no room for ours. At 2560 × 1440 with DLSS Quality that is 425 MiB. A view of single layers brings it back.

While a scene loads, all of it passes over one tray of 128 MiB on its way to the card ([tray.rs](../../src/accel/tray.rs)). Main memory never holds a second copy. With three men that is 7.2 GiB at the highest point instead of 10.8. Once the first picture is up, the program lets go of the source and keeps less than 3 GiB.

`memory.ledger_megabytes` in a timing report, and in the `card.json` of a played list, names the line of the program behind every large buffer on the card.

With six men, three horses, Ray Reconstruction and Neural Rendering at 2560 × 1440 the last two take the card from 10,221 to 8,666 MiB (25 December 2026). Fifteen pictures of the old and the new form, from a face at arm's length to the whole village from above, differ by 0.09 to 0.82 of 255 steps. Two pictures of the old one with different noise differ by 0.20 to 3.22. No colour of any picture shifts by more than 0.06 steps.

## How the cache is filled

The initial fill prioritizes shared prototypes and then distance to block bounds. The trace pass records demand in a bit set. The scheduler ranks repeated requests over the last eight observations, protects the two most recent uses and limits uploads to 64 blocks (2.25 MiB) per frame. Copy and address updates are ordered against the previous submission. Primary sampling and secondary transport keep their random sequences. See [residency](../../src/renderer/residency.rs), [GPU transfers](../../src/renderer/vertex_cache.rs) and [ray-hit access](../../shaders/vertex_pages.glsl).

## Another place beside the game

The village, the road and York are three scenes, each with its own zero. The road lies between the other two, and at both of its ends it goes through a lock, a stretch that both scenes show alike. 250 m before a lock [locks.rs](../../src/viewer/locks.rs) fetches the place behind it, and in the lock he goes over between two pictures. 400 m behind it the place before goes again. The parts are these.

- [stream.rs](../../src/viewer/stream.rs) reads the place on one thread and builds it on the card on a second one. Both have low priority and a pool of six cores ([beside.rs](../../src/beside.rs)). The clothes of every picture are worked out in the common pool and would wait there behind whatever takes long. A thread that is started by one of these has to ask for a pool as well, as the one that reads the skins for the blood does.
- The second thread never submits. It hands each command buffer to the window (`src/gpu/slice.rs`), which sends at most one behind each picture. The portions follow the time that the last ones took, with 2.5 ms of the card as the aim. The people of the place get into their pose three at a time.
- While the driver gives room or takes it back, the picture waits for its own calls, and the card cleans whatever it gives. So the structures are built in one room that is used again and again, the finished ones share yards of 32 MB, and a buffer above 64 MB is joined from pieces of 64 MB by sparse binding on a transfer queue (`src/gpu/gentle.rs`). After each piece the thread rests. The old place goes the same way.
- As soon as the card has the scene, the loading thread lets go of what lies in main memory, 8 MB at a time with rests in between (`src/heap.rs`). Windows takes memory back under a lock that all threads want.
- [grounds.rs](../../src/viewer/grounds.rs) holds what the game needs of a place besides the card, and `Renderer::goes_over` puts the other place in. The camera, he himself, his horse and whatever lies near him move by the shift of the lock from `assets/life/roads.json`, with their clothes, their blood and their last picture. So the next picture has a true one before it, and neither DLSS nor Frame Generation begins anew.
- Nobody may vanish or appear before his eyes. As long as he could see somebody of either place he goes on in the lock, at the most until 6 m before its end. Whoever is after him gives up 36 m before the lock and looks after him ([hunt.rs](../../src/viewer/living/law/hunt.rs)).

The card is asked for its free room before a place is fetched. There has to be enough for the place and 1.5 GiB more. If not, it is tried again every two seconds, and if he comes through the lock before that, he goes over in the dark like on every other road. If the card runs short although there was enough, the fetched place goes again and he stays.

Main memory is asked as well, and `has_memory` in [locks.rs](../../src/viewer/locks.rs) says how much there has to be: the part of the card, what the place takes until the card has it, and 2 GiB for all other programs. It is strict because other programs fail as well once nothing is left. What counts is what Windows can still promise, with its file on the disk, and whatever lies on the card counts too. When all of it is promised, Windows makes that file larger and refuses everything meanwhile. Rust ends a program whose block is refused, so `src/heap.rs` asks for up to 20 seconds again. Reading York with 110 people took 11.6 GB at its worst and takes 8.0 GB since the maps are folded where they lie and people who share a cloth or a skin share the room that is planned for it.

The times at the four locks have not been measured with everybody in the city yet.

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
