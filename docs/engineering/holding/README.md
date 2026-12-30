# Walking the village

The build opens on the lane in front of a West Row yard. [Village.cmd](../../../Village.cmd) starts in first person. [Controls and preparation](../../running.md#village) cover local rebuilding and the Viewpoints menu. [Walk.cmd](../../../Walk.cmd) retains the separate shutter experiment.

## What the player can reach

The test covers four houses, two barns, the church and the oven shelter. The trials share one continuous surface. The gate, cart and house come first. The lane continues past the gardens, forks across the green towards the eastern plots and leads downhill to the church and pond. At the other end the North Manor barn has its own standing crop and working floor. A choice in Viewpoints moves the player to a tested standing position in this same scene.

The walking terrain fits inside a 398 × 492 metre rectangle. The rectangle includes walls, wet ground and inaccessible edges. The [8 km surround](hills.md) supplies the horizon outside this area. Neither figure measures the extent of the medieval settlement. The modern terrain model, the archaeological record and individual design choices have different dates and levels of confidence. See the [site evidence](../../history/place.md), [sources](../../history/sources.md) and [working date](../../history/setting.md).

| Area | Geometry and interpretation |
|---|---|
| West Row | [Building fabric](buildings.md), [roof](roofs.md), [surface filtering](roof-filter.md), [stone foot](plinth.md), [worked wood](wood.md), [hanging clothes](hooks.md), [yard and cart](yard.md), [neighbours](neighbours.md), [stored crop](rick.md), [drip line](eaves.md) |
| Across the green | [Tracks](green.md), [east house](east.md), [interior](east_inside.md), [yard and flax](east-yard.md) |
| North Manor | [Ground](manor-ground.md), [barn](manor.md) |
| The other rows, the fields and the way out | [The other holdings, the hedge round the land and what lies beyond](tofts.md) |
| Downhill | [Oven](oven.md), [church](church.md), [fittings](fittings.md), [pond](pond.md), [bank contact](pond-edge.md), [wet margins](margins.md) |
| Cooking | [Fuel, ash and pot](hob.md), [fire and lighting](hearth.md) |
| Surface and cover | [Path](routes.md), [fields](fields.md), [soil](ground.md), [distance filtering](ground-filter.md), [wayside plants](local-growth.md), [trees and litter](litter.md), [surface charts](materials.md) |
| Work in the living village | [Sheaves, flail and stable tools](farm-tools.md), [the things of an open forge](forge.md), [le Stable](stable.md) |
| Environment in motion | [Sky and cloud shade](sky.md), [rooted grass](meadow.md), [chalk grassland](flora.md), [pond plants](banks.md), [dale planting](dale.md), [walking checks](walk-review.md) |

In the 20 December export before the catchment revision, BlenderCLI produced 564 mapped groups and 44 material tiles. TreeGen supplied 14 full-detail recipes with 28 more tiles, used at 162 positions. The field, verge and pond margin used 145 templates at 58,569 positions. The site audit counted 39,317,814 distinct triangles and 453,132,683 after instancing, before the additional planting file. Those are geometry counts. The [asset registry](../../../assets/registry.json) has no production approvals. The houses, tools and vegetation remain study work. The scene loads as a whole.

## Physical tests

Look at a free end and press X. Both gate leaves use their own exported pivot, horn and angle. The game checks the approach and arc against the actual footing. The same angular state drives contact, the visible mesh, reflected rays, motion vectors and shadows. Interrupt with X and press it again to reverse. The rope remains unfastened. Closing both leaves blocks the direct path for the player and a carried object. Reset returns the leaves to their open positions.

At the dough board press X to lift, back away and turn to the doorway. While carrying, the player can look ahead of the load. The sides still have to clear the jamb. The route to the oven board measures 97.45 m in the walking fixture. Both hands are occupied. To open a closed gate first press X at the original board to set the trough back down. Carrying disables inspection shortcuts which would move the object across the map. The load tests a passage in the proposed [first errand](../../production/plan.md). It does not establish the mass of a filled jug. There is no animated body, witness, loan, loss, baking simulation or persistent outcome yet.

For the current prepared game, run in PowerShell from the repository root. The window check wants a new output folder because it preserves each displayed frame it inspects.

~~~powershell
$env:ENGLANDRPG_SITE = 'out/holding/village.json'
cargo test --locked --release walk_all_holding -- --ignored --nocapture
cargo test --locked --release operate_the_exported_gate -- --ignored --nocapture
./out/EnglandRPG.exe --village --validate --smoke-village out/holding/look/switch-test
./out/EnglandRPG.exe --village --validate --smoke-menu out/holding/look/menu-test
~~~

The walking test traversed 19 routes both ways, covering 2,329.82 m against 2,640 collision rectangles. It checks height continuity and the distance to the nearest static or moving solid at each step. A separate gate trial operates both leaves at 24, 60 and 144 updates per second, checks stopping and reversing, and verifies clearance for the player and a load. In the Windows run, readback uses the presented byte order. The test verifies that the same Quality setting survives diagnostic changes, visits, handling and traversal through a full swing. It runs in a hidden window at a fixed simulation step. It cannot establish subjective comfort or input latency.

## Reconstruction

Game views default to DLSS 4.5 Super Resolution Quality. At Quality, the engine traces a jittered image at two thirds of the output width and height, rounded to whole pixels. It denoises diffuse, indirect and glossy signals at that size. NGX receives scene-linear HDR, reversed camera depth, unjittered pixel motion, the subpixel offset and history resets. The display curve and controls come afterwards. This also applies to guided walks, diagnostics, paused frames and movies. Raw numerical exports such as reference radiance stay in their original sample coordinates.

The Vulkan bridge began with the local SmartImposter integration and retains [its licence](../../../native/SmartImposter-LICENSE.txt). The [gallery captures](../../images/README.md#camera-settings) use the default Super Resolution settings, which request MaxQuality and preset M. The [Graphics page](../../running.md#graphics) also offers Balanced, Performance, Ultra Performance and DLAA. The driver can override the requested model. The menu and launch log show the request, and the internal selection remains unverified.

Build v434 uses the signed Windows x64 release `nvngx_dlss.dll` from [NVIDIA's SDK](https://github.com/NVIDIA/DLSS/tree/3749594), version 310.9.1.0, SHA-256 `3975567b8943c53acce397f2b72380092f84f162d00b0d2c7d08a1025c563983`. The prepared village reported 1067 × 600 to 1600 × 900, including the diagnostic views and the working gate. The launcher check took 101 frames with 12 warm frames. On the opening view, p95 was 7.47 ms on the GPU and 9.10 ms through present in a hidden window with Vulkan validation. These are stationary test measurements.

### Baseline before the working gate and Super Resolution switch

The retired configuration paired Ray Reconstruction Quality with a native comparison. These are GPU frame times in milliseconds for **export 15, build v430**, RTX 5080, 1920 × 1080 output. Each line uses the same authored walk and wind clock for both paths. Each run warmed 60 frames, then measured 600 timed steps. Quality traced 1280 × 720. Native traced 1920 × 1080 with its own edge sampling. Both used depth 8, two primary light samples, one bounce light sample, surface leaf normals, automatic opacity micromaps and the filmic curve. Quality also used one continuation on indoor opaque surfaces where native used two. The comparison includes the resulting sampling difference.

| Walk | Native GPU median / p95 | Quality GPU median / p95 | Native host p95 | Quality host p95 |
|---|---:|---:|---:|---:|
| Gate | 18.65 / 19.42 | 8.54 / 8.90 | 19.77 | 9.26 |
| House board | 35.37 / 38.11 | 10.02 / 10.72 | 38.53 | 11.05 |
| Church porch | 30.86 / 31.21 | 8.94 / 9.25 | 31.65 | 10.08 |

Host timing includes waiting for the GPU. Timed replays exclude window presentation. Raw local reports are in `out/holding/look/{gate,board,porch}_v430_{off,quality}A15/report.json`. These are single development passes. The native p95 exceeded the 16.7 ms target on all three routes. The [acceptance plan](../../production/plan.md) also requires repeat runs, motion and lighting comparisons, and wider hardware testing. A faster GPU time alone cannot close the quality review.
