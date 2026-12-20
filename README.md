# EnglandRPG

A first-person historical RPG in development. The working setting is **Wharram Percy, Yorkshire Wolds, September 1368**. Project direction and scope are preserved in the [original brief](docs/brief.md).

The native Rust and Vulkan renderer supports a walkable village and a separate lighting studio. The project is available under the [MIT License](LICENSE). See [licenses and credits](NOTICE.md) for the reference photographs, terrain data, third-party code and external build dependencies.

This repository contains source, research and test fixtures. Prepare the village or studio locally using the commands below. Only individually approved assets may enter a production scene.

## Walk through the village

Open [Village.cmd](Village.cmd) or double-click `out\EnglandRPG.exe` in a prepared village build. Follow the wheel tracks between the gate posts. The house is on the right. The lane runs downhill to the common oven, church and pond, and uphill towards the North Manor barn.

Press **1** to watch the grass move beside the gate, **7** for the pond edge or **F7** for a long view across the fields. Look up to follow the clouds and back down to see their shadows. Inside the first house, turn left towards the open hearth. The same ray scene supplies direct views, cast shadows and reflections. See [how to replay the walks](docs/engineering/holding/walk-review.md).

| Input | What happens |
|---|---|
| WASD, Shift | Walk. Hold Shift to run. Carrying the trough slows you to a walk. |
| Left click, Tab, arrows, wheel | Click inside the window to hide the cursor and look around. Tab toggles capture. The arrows turn the view and the wheel adjusts the field of view. |
| F1, F11, Esc | Show controls, toggle fullscreen, release the mouse or exit. |
| F8, X | Visit the yard gate. Look at the projecting wooden peg near either end. X starts or stops the swing. After a stop, X reverses it. |
| 3, X | Visit the dough board and lift the trough. Press X at the same board to put it back. To deliver it, back away, turn into the yard and go through the open gate. Follow the lane downhill and press X at the oven board. |
| 1, 2, 3, 4, 5, 6 | Visit the lane, cart, dough board, common oven, churchyard or nave. |
| 7, 8, 9, 0, F7 | Visit the pond, garden, north house, east house or North Manor barn. |
| R, P | Reset the visit, gate and trough or follow a short path to the house. The path needs both leaves open. |
| C, Q/E | Alternate between walking and free inspection, fly down/up. |
| Space, B, O | Pause the scene clock, hold wind or switch all light sources off or on together. |
| [ and ], H | Adjust exposure by half a stop or change the highlight curve. |

The village is an interactive reconstruction under review. [Scope and measurements](docs/engineering/holding/README.md) include the extent, performance, evidence and known omissions. **Phase 2B remains open.** The [plan](docs/production/plan.md) still requires further reference comparisons, historical review and individual asset acceptance. The first complete story interaction is pending.

### Prepare a local build

Use Windows x64, a compatible GeForce RTX adapter, the [NVIDIA DLSS SDK](https://github.com/NVIDIA/DLSS), a Vulkan 1.2 driver with hardware ray queries, buffer device addresses and acceleration structures, the Vulkan SDK with `glslc` and `spirv-val`, Rust with the MSVC toolchain, Node, TreeGen and BlenderCLI. The full-detail game uses substantial VRAM. [Test conditions](docs/engineering/holding/README.md) cover the development RTX 5080. TreeGen, Node and BlenderCLI are build dependencies only.

~~~powershell
$env:DLSS_SDK = 'D:\SDKs\DLSS'  # use your own SDK root
./tools/prepare.ps1 -BuildSet Village -Blender 'D:\BlenderCLR\install\blender.exe' -TreeGen 'D:\TreeGen'
./Village.cmd
~~~

Preparation builds the native renderer, exports the trees and Blender geometry, audits surface assignments and places the result in `out`. Add `-Offline` to use cached Cargo dependencies or `-Review` to prepare a separate copy in `out\review`. Choose `-BuildSet Engine` for a code-only rebuild. Omit `-BuildSet` to include all the earlier room studies.

**DLSS 4.5 Quality** is required for all game views. Use the NVIDIA Windows x64 release library from the SDK. The build looks for `nvngx_dlss.dll` in the existing game's `dlss` subfolder or in `lib/Windows_x86_64/rel` inside the SDK. Override that path with `-DlssRuntime`. It checks the NVIDIA signature and the version before copying. Tested with 310.9.1. No NVIDIA runtime is committed. If the feature fails, the game reports an error and exits.

~~~powershell
./Village.cmd --width 1920 --height 1080
~~~

## Test motion and light

Run `./tools/prepare.ps1 -BuildSet Studio` and open [Studio.cmd](Studio.cmd). The BlenderCLI room contains two independently switched area lights, a sliding shutter, a movable glazed vessel, matte and polished surfaces and a volumetric wood fire. The fire uses the same transport as the village hearths. Its stone cheek sees the flames directly. The plaster behind the hood receives light by reflection.

| Input | Experiment |
|---|---|
| F6 | Shake the current camera, apply a sharp jolt and recover. Repeat from any angle. |
| M | Move the vessel back and forth or return it to its mark. |
| U, I, N | Switch the key, fill or fire independently. |
| O | Cut or restore all power in one frame. |
| J, K | Jump the key or shutter between endpoints, even when paused. |
| L, G | Start or stop continuous motion of the key or shutter. |
| Space, R | Pause motion including the flame and camera shake, or reset the experiment. |
| [ and ] | Change the exposure in half stops. Use higher exposure to inspect firelight alone. |

The optional `--experiment` viewer controls work on other cameras and scenes with the corresponding light and motion channels. For example, run `./Village.cmd --experiment` and press F6 under the eaves. The normal village launcher leaves the controls disabled. See [renderer tests](docs/engineering/studio.md) for recorded paths, independent references and limits.

## Walk through the lighting study

Open [Walk.cmd](Walk.cmd) in a build with the room studies. The guided [twelve-second walk](docs/engineering/motion/walk.md) approaches the shutter, looks down at the working board and steps back. The full [TreeGen elder](docs/engineering/elder/README.md) moves in the wind. Its shadows and indirect light change even when the tree leaves the picture. The [BlenderCLI opening](docs/engineering/grain/README.md) and the elder share the same scene and acceleration structures. The white area behind the branches is a finite test light.

![The opening from eye height, 0.27 seconds into the walk](docs/engineering/motion/walk-16.png)

Follow [the bowl and jug at five seconds](docs/engineering/motion/walk-302.png), then [the shutter at nine seconds](docs/engineering/motion/walk-533.png). These are full-size 1920 × 1080 frames. The [recording instructions](docs/engineering/motion/walk.md) reproduce this pass. On the development machine the complete recording is in `out\EnglandRPG-Phase2B.mp4`.

This controlled room is a separate scene in the same Rust/Vulkan renderer. The floor follows the mesh and a swept circle keeps shoulders away from walls, furniture and the shutter's range of travel. There is also a free inspection camera. The room, vegetation and [Hard Orange jug](docs/engineering/jug/README.md) remain research objects.

| Input | What happens |
|---|---|
| WASD, Shift | Take control and walk. Hold Shift to run. |
| Left click, Tab or arrows | Click to capture the mouse. Tab toggles capture. Turn with the mouse or arrows and scroll to change the lens. |
| Q/E, C | Fly down or up. C switches between free inspection and walking. An invalid landing returns to safe ground. |
| P, R, Space | Follow or leave the guided route, reset the view, pause or resume scene movement. |
| L, G, B, O | Hold or resume panel travel, shutter travel and wind independently. O switches power off or on. |
| J, K | Jump the light panel (J) or shutter (K) to the opposite end of its travel. Press again to reverse, even when paused. L or G resumes that channel from its saved place in the tour when the clock runs. |
| F, T, V | Compare reconstructed, raw and spatial lighting. Inspect history and motion. Separate direct diffuse, indirect diffuse and glossy signals. |
| [ and ], H | Adjust exposure by half a stop or switch the highlight curve. |
| F11, Esc | Toggle borderless fullscreen. Escape releases mouse capture first, then exits. |

[Inspect.cmd](Inspect.cmd) opens the same walk or individual studies. The walk uses the [revised placement of the fruit](docs/engineering/grain/seating.md) on the board. Choose 8 to inspect the opening without the tree or 0 for the previous placement with the tree. The renderer traces a fresh jittered camera ray for every pixel. On the walk, a bark hit starts four transport paths from that hit and a leaf hit starts two. They share the direct light sampling budget. The renderer also checks the moving silhouettes with new rays. A stationary scene can accumulate more samples. See the [motion tests and current limits](docs/engineering/motion/README.md), [off-camera wind test](docs/engineering/combined/README.md), [glass and moving reflections](docs/engineering/optics/walk/README.md) and [leaf tests](docs/engineering/foliage/README.md).

## Research and production

- [Native build, controls, reproducible tests and limitations](docs/engineering/room/README.md)
  · [Cycles scene](fixtures/room/room.blend) · [Linear comparison](docs/engineering/room/comparison.json)

- [Production plan and acceptance tests](docs/production/plan.md) · [Visual and asset standard](docs/production/assets.md)
- [Individual revision records](assets/registry.json) · [Release check](tools/assets.py)
- [Engine design](docs/engineering/engine.md) · [Rendering research and decisions](docs/engineering/transport.md)
- [Lighting studio](docs/engineering/studio.md) · [Geometry streaming and foliage comparisons](docs/engineering/residency.md)

- [Setting decision and competing candidates](docs/history/setting.md)
- [Historical reference library](docs/history/sources.md)
- [Land, lanes and buildings](docs/history/place.md) · [People and obligations](docs/history/people.md) · [Jug study](docs/history/jug.md)
- [Interactive terrain and site study](docs/history/atlas/index.html) · [data and method](docs/history/atlas/README.md)

No production assets have been approved.
