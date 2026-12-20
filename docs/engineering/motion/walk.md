# A walk to the opening

This [twelve-second route](../../../fixtures/aperture/walk.json) tests what the player sees while moving through the [mapped room](../grain/README.md). One 62° horizontal lens stays at eye height. All frames use the moving shutter and a [TreeGen elder](../elder/README.md) outside the opening. The bright field behind the tree is the test emitter. The room and its contents remain experimental.

| Seconds | Where to look |
|---|---|
| 0–3 | The foreground post slides left faster than the jug as the eye approaches the sill. Check the outline of the glaze against the wall and the leaves against the light. |
| 3–7 | The view tilts towards the work surface. Follow the reflection on the green glaze, the shadow under the bowl and the knife edge. Watch the light move on the boards after the tree leaves the frame. |
| 7–10 | A step back clears the shutter as its dark face crosses the opening. The gap at the hinge stays bright. |
| 10–12 | The eye returns to the opening view. Watch the handle and the edge of the foreground post as the shutter moves away. |

## Look at the captured walk

The 20 December recording uses the revised [board](../grain/seating.md) and V01 elder, one primary camera sample per pixel, depth 12, 16 primary light proposals and eight at the next hit. It uses coverage setting 4, level 5 opacity micromaps, temporal reconstruction, +1.65 stops and Reinhard display mapping. The build is v147 on the RTX 5080. The scene is silent. The bright white rectangle is visible through the shutter and has no sky detail.

| Film frame | Time | Inspect at 1920 × 1080 |
|---|---:|---|
| [16](walk-16.png) | 0.267 s | The edge of the post, the leaf gaps and the handle against the light |
| [302](walk-302.png) | 5.033 s | Contact under the bowl and jug and the texture along the knife |
| [533](walk-533.png) | 8.883 s | The hinge, the advancing shadow and the last bright gaps |

The PNGs match the renderer's RGB bytes on steps 76, 362 and 593, including the one-second lead-in. The local 12 s H.264 file `out\EnglandRPG-Phase2B.mp4` decoded through all 720 frames. The compressed copy loses fine detail. For these three frames, the 99th percentile of absolute channel differences against the native output was 10, 5 and 5 respectively on a scale of 0 to 255. Use the PNGs for single pixels and [linear captures](occlusion.md) for lighting measurements. This film advances the simulation in fixed steps. Its 60 fps playback rate does not measure interactive speed.

## Movement checks

The [route generator](../../../tools/walk_route.py) and the [guided viewer](../../../src/tour.rs) evaluate the same 16 controls. Each row gives X and Y in metres, yaw and pitch in degrees, and shutter fraction. Positive yaw turns from +Y towards +X. A periodic uniform cubic B-spline gives a smooth join without duplicating the first frame. The light moves independently on a sinusoidal track. The breeze advances one second per second starting at 5.69 s. This brings the V01 crown close to the same deflection after one lap. Individual leaves have different flutter rates. Keep the wind clock advancing on subsequent laps.

The generator reads the mesh and separately checks the [walking constraints](../../../src/footing.rs). It follows the two triangles of each floor cell and places the eye 1.60 m above the nine-point floor support. It bounds the full shutter sweep, includes each disconnected obstacle reaching below 1.85 m, and checks the four-control box of every spline segment as well as the line between successive replay steps. Nonnegative spline weights summing to one keep each arc in its control box.

At 600 steps the eye travels 3.591 m. The maximum speed is 0.605 m/s and the maximum turn is 22.59°/s. The centre stays at least 247.7 mm from obstructions, leaving over 27 mm after the shoulder radius and contact margin. The step crossing the loop join measures 0.424 m/s and 9.25°/s. This follows the walking surface without scripted head bob.

A 240-frame, 720 × 405 native Vulkan preview verified the camera position and direction on every frame to within 0.000001 of the generated components. No cuts occurred. Inspection covered the full route at intervals and individual frames at native size. The first version turned at 31.71°/s and spent longer facing the dark shutter. The revised version slows the turn and returns to the opening sooner. The bright background makes the small leaves particularly difficult to resolve. See [the separate leaf tests](../foliage/README.md) for measured limits.

## A defect below the board

The 20 fps preview at 5.75 s exposed thin black marks and occasional bright flecks under the board. Check frame 115 at 720 × 405 with seed 1 and the film settings below, without preroll. On the v37 preview, in the 160 × 70 patch at bottom left, 15 pixels reached black. Thirteen hit the stems and chips beside the floor. The same positions in a separate native 2,048-path reference ranged from 13.5 to 23.1 on the 0–255 display scale. The floor at (137, 340) reached 60.3 against 19.5. Coordinates start at the upper left.

Those readings use weights 0.2126, 0.7152 and 0.0722 **after** the display transform. Mean absolute difference across the patch was only 1.40 codes. Keep individual pixels in the comparison. A separate replay of frames 104–115 with seed 105 reproduced the extremes. The reference used the same pose, seed 230000, one light sample per bounce and no temporal filter. Recheck support for indirectly lit subpixel geometry when revising the filter.

## Pause, step and restart

The normal replay resets the raw mean at every pose, even on a hold. To exercise the persistent mean on the Windows presentation path, run the following after preparing the launcher.

~~~powershell
./Walk.cmd --smoke-pause --validate --width 960 --height 540
~~~

This hidden test presents 800 frames. It drives the viewer's key state and action handlers locally, without sending keys to the desktop. A `PAUSE` JSON record contains 26 checkpoints. A missed state, invalid radiance, retained light during blackout or failed display comparison causes a nonzero exit from the executable.

The RTX 5080 check used the [revised board](../grain/seating.md), elder and DLSS 4.5 Quality, with a 640 × 360 ray grid and 960 × 540 display. At frames 778, 779, 782–785, 787 and 788, the CPU applied the curve and channel ordering to the reconstructed HDR output. The displayed bytes agreed exactly at those eight checkpoints. The separate raw measurement includes the current power and the square of that power on its second moment.

While paused, a turn and a step at frame 780 restarted accumulation. The camera held still for the next five frames. The transport solver followed the scene at the original power through the switch. At frames 782 and 783 both raw radiance and all displayed RGB values were zero. Frame 784 restored light immediately at sample five. The moving blackout at frame 787 also reached zero, with light restored on 788. See [consecutive power changes](pulses.md) for matched controls and the limits of this technique.

The viewer can change modes without moving the eye. At frame 778 switching to flight on the spot kept sample 769. A return to walking at the same height, rejoining the paused tour and restoring the swapchain at the same size kept sample 770. At 789 an arrow tap against a pointer turn changed heading and moved the eye along the turn. Rising, hovering and landing then checked the sloped floor. A landing after a height change must restart history.

At frames 795 through 799 the camera moved continuously. The test held all other motion, then let just the shutter, the panel, the wind and finally all three advance. The [renderer checks](../../../src/renderer.rs) read back the camera pair, light, surfaces and history flag submitted to the GPU. The [instance checks](../../../src/accel.rs) verify both wind times and the transformed instances. On this scene the camera or panel alone requires no acceleration structure update. The shutter changes the top level. The wind refits the bark and leaf structures and updates the top level. Each of these gradual changes must retain history. Two deliberately broken builds swapped the shutter and panel commands or cut history during motion. Both were rejected at frame 795.

The [viewer unit tests](../../../src/viewer/input/tests.rs) check a mouse turn or key tap ending before the next draw. Ground movement follows the turn in steps of at most 1/240 second, with a collision check at each step. Free flight follows yaw and pitch over the same intervals. At 8 through 240 Hz, flight tests compare simultaneous turns and travel with the integrated path, including cancelling pointer and arrow inputs. The tests inject events locally. They leave OS focus delivery and visible input latency unmeasured. Repeated readbacks affect timing.

### Switch while walking

Use fresh labels. Each command creates a short paired sequence under `out/light_continuity`. Add `--scene out/rounded/grain.json` for the [rounded post](../grain/post.md) experiment. To inspect an existing capture use `--read` in place of `--run out/EnglandRPG.exe`.

~~~powershell
python -B tools/check_switch.py recovery --components --run out/EnglandRPG.exe
python -B tools/check_switch.py larger --run out/EnglandRPG.exe
~~~

The [moving power test](../../../tools/check_switch.py) compares a moving blackout with an always-lit replay that clears history at each corresponding restoration. There are 18 poses. Both cameras keep strafing at 1.25 m/s. The shutter, panel and wind also move separately within the sequence. Each blackout should give exactly zero raw light, reconstructed colour and displayed RGB. Each restoration must agree bit for bit with the explicit restart, including motion, raw light, filtered light and displayed colour. At 160 × 90 the test additionally sums direct diffuse, indirect diffuse and glossy radiance before applying the display curve. At 320 × 180 it checks the complete image.

On the RTX 5080 with the seated board and V01, all five dark frames were black. Restored frames 9, 11, 13 and 16 matched their explicit restarts exactly, in every tested view. The largest discrepancy between the full image and the three components together was 0.5524 display levels, below the one-level limit. Frame 17 reached history age two again. This checks power and continuity under motion. The absolute accuracy of the light still depends on the [independent reference tests](continuous.md).

## Repeat

Run from the project root after preparing the native build and maps. Choose fresh output names. Python needs NumPy. The first command writes a route for a 600-frame timing run. The second includes a second of earlier motion to fill temporal history before a film. Both use the same walk.

~~~powershell
python tools/walk_route.py out/walk/timing.json --scene out/seated/grain.json --frames 600
python tools/walk_route.py out/walk/film.json --scene out/seated/grain.json --fps 60 --preroll 60
out/EnglandRPG.exe out/seated/grain.json --elder fixtures/elder/V01.treegen --leaf-normals surface --micromap auto --sequence out/walk/film --route out/walk/film.json --temporal --record movie --width 1920 --height 1080 --nee 16 --bounce-nee 8 --exposure 1.65 --reinhard
ffmpeg -n -f rawvideo -pixel_format rgba -video_size 1920x1080 -framerate 60 -i out/walk/film/preview.rgba -vf "trim=start_frame=60,setpts=PTS-STARTPTS" -c:v libx264 -crf 14 -pix_fmt yuv420p -movflags +faststart out/walk/film.mp4
~~~

The uncompressed recording takes 6.47 GB. It contains 780 native frames. The video uses the final 720, with no inserted frames, change of camera or additional lighting. The recording includes GPU readback and disk writes. Measure performance in a separate timing replay.
