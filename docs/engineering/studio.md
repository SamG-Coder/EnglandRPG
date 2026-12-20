# Light, motion and geometry tests

The viewer and replays use the same native renderer. A test may author camera moves, meshes, lights and receiver coordinates. The renderer consumes transforms, emitter powers, material properties, motion vectors and ray hits. It never selects a filter based on a fixture name, camera position, frame number or screenshot region.

## Interactive inspection

Build with `./tools/prepare.ps1 -BuildSet Studio`. The exporter writes a Blender source file, the render mesh, surface maps and an editable scene description under `out/studio`. The second BlenderCLI pass reads those buffers back and checks both camera endpoints, visibility of the emitters, grazing rays at the closed shutter and the two fire receivers. Open [Studio.cmd](../../Studio.cmd) for the controls.

Add `--experiment --animate` to a live scene for motion tests. F6 shakes the operator's current view for one second and applies a damped jolt for half a second. The unmodified input camera is retained separately from the rendered history. The test uses horizontal and vertical displacements in metres and angular displacements in degrees. Space freezes its clock. Light and rigid tracks start stationary in this mode. J and K switch their endpoints. L and G run their clocks. M drives the optional `prop` channel. U and I operate the pair of rectangular emitters when provided. N controls any fire volumes and O is the common gain. These are inspection controls.

The two emitters share a next-event sampling budget, with the emitter selection probability included in multiple importance sampling. The scalar direct guide tracks the key's chromaticity. Contributions from the second panel and the fire remain RGB. Keep this distinction in mind when using the component displays. Only the final composite represents the complete lighting. Test source separation by measuring the sources independently.

## Recorded shake and object motion

Use Python with NumPy and Pillow. Run from the repository root. Write each comparison into a fresh directory.

~~~powershell
python -B tools/studio/dynamics.py out/studio/room.json out/test-motion
~~~

Run the printed `live`, `reference` and `previous` commands. The optional `movie` command retains all 600 frames as RGBA and needs about 3.22 GiB. Only the offline reference runs use full-resolution multi-sampling. The live path uses DLSS 4.5 Quality. The sequence advances in fixed 1/60 second steps independent of machine speed.

~~~powershell
python -B tools/studio/check_dynamics.py out/test-motion/reference out/test-motion/live --out out/test-motion/scores.json
python -B tools/studio/check_jug_motion.py out/test-motion live --embree D:/BlenderCLR/install/blender.shared
~~~

The route starts stationary, adds multi-axis shake, a sharp jolt and stop, moves the prop alone, then combines camera, object and source motion. It closes the shutter, isolates the moving fire and restores the starting light. Fifty sampled frames use 35 distinct 1,024-sample poses. Four more high-sample poses measure the colour just before the moving edge arrives. The edge test intersects the mesh at 16 subpixel positions. It separates newly revealed background, newly covered surface and the two rims. A positive projection onto previous contrast can include ordinary spatial blur. Check the held rim before interpreting the number as ghosting.

Display error is the absolute RGB difference in display codes, averaged across channels and pixels after the same exposure, tone curve and sRGB transfer. The 8 × 8 average helps distinguish large brightness errors from grain. It cannot measure sharpness by itself. Linear fire tests use the original radiance buffers.

## Material and ground checks

The [metal control](../../tools/studio/check_metal.py) compares linear HDR swatches against independent integration of a finite panel. Run `python -B tools/studio/check_metal.py prepare out/metal-test`, run both printed capture commands, then run `python -B tools/studio/check_metal.py verify out/metal-test`. The ignored Rust tests `room_material_gpu` and `room_grass_gpu` exercise metallic reflection and light passing through modeled blades.

Use [ground motion](../../tools/studio/ground_motion.py) to generate matching village routes. Each view lasts 240 frames at 60 Hz. The moving route changes camera position and orientation with wind running. The hold keeps both fixed for temporal noise checks.

~~~powershell
python -B tools/studio/ground_motion.py out/ground-travel.json
python -B tools/studio/ground_motion.py out/ground-hold.json --hold
~~~

Pass each file to the village renderer with `--route`. Record timings separately from movie captures. For an image comparison, retain both scene exports, planting files and matching movie keyframes. [check_sward.py](../../tools/studio/check_sward.py) measures visible vegetation and exposed ground by distance. It uses Python 3.11+, NumPy, Pillow and the project's Embree binding. An optional reference image is for visual interpretation only.

## Isolate direct and bounced light

~~~powershell
python -B tools/studio/check_sources.py prepare out/test-light
python -B tools/studio/check_sources.py prepare out/test-light --panels
python -B tools/studio/check_sources.py prepare out/test-light --depths
~~~

Run the printed commands, then check the results. The panel sequence includes rapid changes on consecutive frames. It writes selected still frames for analysis. Avoid playing this sequence as a flashing movie.

~~~powershell
python -B tools/studio/check_sources.py verify out/test-light
python -B tools/studio/check_sources.py verify out/test-light --panels
python -B tools/studio/check_fire_bounce.py out/test-light --embree D:/BlenderCLR/install/blender.shared
~~~

The first check compares the sum of separately rendered sources against the composite in linear space, verifies darkness with a closed shutter or disabled power and measures the first frames after relighting. The second compares independent panel changes against four fixed controls. The depth test fixes the seed, camera and flame, verifies line of sight on the mesh, then compares one, two, four and ten surface interactions. A directly shielded receiver must remain dark at depth one. Longer paths can carry energy around the obstruction.

## Geometry controls

A placement layer is a JSON array of existing native Plant records. Each record specifies `species`, `root`, `angle` in radians and uniform `scale`. The loader keeps prototype order and vertex identities intact. Use `--plantings FILE` with a site scene. The village launcher picks up `village.plants.json` beside the prepared village. Running the scene path explicitly without this flag is the control.

~~~powershell
python -B tools/holding_forest.py out/holding --output out/forest
python -B tools/check_holding_forest.py out/holding --scene out/holding/village.json --draws out/forest
python -B tools/studio/forest_views.py out/holding/village.json
~~~

Render `out/forest/proof.json` twice with the same base scene. Use `--plantings out/forest/forest15000.json` for the first sequence and `--plantings out/forest/omitted.json` for the second. Select `--record movie --keyframes 63,127,191,255,319,383,447,511,575,639`. Run `python -B tools/studio/check_forest_shadow.py FIRST_SEQUENCE SECOND_SEQUENCE`. The control removes a single oak without changing the geometry buffers. The comparison verifies camera and light equality, geometry identity and shadow contrast at the same point with the oak inside and outside the camera frustum.

The 1,500-tree draw is a prefix of the 15,000-tree draw. The layouts are visual reconstruction trials. No historical source establishes their exact locations or size. A placement uses the same bark and leaf acceleration structures for primary rays, shadow rays and indirect paths, including offscreen trees. The 15,000 extra trees reuse eight existing TreeGen recipes. The placement count and the number of unique meshes answer different questions.

## MeshMerge

~~~powershell
./out/EnglandRPG.exe out/studio/room.json --mesh-merge out/pages-room
./out/EnglandRPG.exe out/studio/room.json --mesh-stream out/pages-room --view --experiment --animate --dlss quality
~~~

Build a fresh pack after editing its source scene. The version 2 directory and payload preserve the source vertex and index addresses, draw identities, material charts, seams and animated remainder. Merging shares I/O pages across compatible spatial ranges. No surface is welded, simplified or replaced by a billboard. The reader verifies the source binding, page layout and integrity before use. The original scene and material maps are still required. The current loader restores the source slabs on the CPU at startup. Measure cold load time and GPU residency separately from traversal performance.
