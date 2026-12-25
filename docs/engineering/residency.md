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

`src/viewer/stream.rs` reads a second place and brings it to the card while the first one is played. Nothing in the game asks for it yet. The parts are these.

- One thread of low priority reads the scene. A second one builds it on the card, with six cores of its own pool. The clothes of every picture need the others.
- The second thread never submits. It hands each command buffer to the window (`src/gpu/slice.rs`), which sends at most one behind each picture. The portions follow the time that the last ones took, with 2.5 ms of the card as the aim.
- While the driver gives room or takes it back, the picture waits for its own calls, and the card cleans whatever it gives. So the structures are built in one room that is used again and again, the finished ones share yards of 32 MB, and a buffer above 64 MB is joined from pieces of 64 MB by sparse binding on a transfer queue (`src/gpu/gentle.rs`). After each piece the thread rests. The old place goes the same way.
- `Renderer::exchange` puts the other place in. Both must need the same programs, and it says so if they do not.

Measured on 25 December 2026 on a GeForce RTX 5080 and a Ryzen 7 9800X3D at 2560 × 1440 with DLSS 4.5 Quality, Ray Reconstruction, Neural Rendering and Frame Generation at 6x. The village is played and York comes. Five runs of the same loader, the first as a timing job and the others in the common queue. "Over" counts the pictures that took so much longer than the middle of their 24 neighbours. The 420 pictures before had none to two of them over 4 ms and none over 8 ms.

| Run | York comes in | Pictures | Middle before | Middle meanwhile | Longest | Over 4 ms | Over 8 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 21.7 s | 734 | 28.28 ms | 29.35 ms | 45.26 ms | 9 | 4 |
| 2 | 21.3 s | 735 | 29.95 ms | 28.60 ms | 34.78 ms | 2 | 0 |
| 3 | 38.4 s | 984 | 31.16 ms | 33.22 ms | 140.06 ms | 47 | 15 |
| 4 | 21.8 s | 709 | 29.80 ms | 30.56 ms | 37.11 ms | 2 | 0 |
| 5 | 20.4 s | 671 | 29.92 ms | 30.18 ms | 42.85 ms | 3 | 1 |

In the third run the card was full. Streamline reported that it had no memory left, Frame Generation stopped until the end, and the pictures took 49 ms even after York was there. What else was on the card then is not known. In runs 4 and 5 the whole card was watched. It has 16,303 MiB, the desktop alone takes about 820, and the highest points were 14,995 and 15,123. So the village and York fit side by side with little more than 1 GiB to spare, and another program can take that. A lighter scene between them avoids it, and whoever sends for a place has to ask the card for its room first.

The program itself holds 9.71 GB with the village alone, 14.66 GB with both, and 9.71 GB again after York has gone. The longest slice of the first run took 4.41 ms of the card.

`ENGLANDRPG_ROAD` holds the options of the game for the test that measures this, `another_place_comes_to_the_card_while_this_one_is_played`.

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
