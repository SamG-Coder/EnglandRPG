# EnglandRPG

A first-person historical RPG in development. The first setting is **Wharram Percy, Yorkshire Wolds, September 1368**. Project direction and scope are preserved in the [original brief](docs/brief.md).

This is a local production repository. A research source, a test fixture and an accepted game asset have different uses. Only individually approved assets may enter a production scene.

## Walk through the lighting study

Open [Walk.cmd](Walk.cmd) or double-click `out\EnglandRPG.exe`. The guided [twelve-second walk](docs/engineering/motion/walk.md) approaches the shutter, looks down at the working board and steps back. The full [TreeGen elder](docs/engineering/elder/README.md) moves in the wind. Its shadows and indirect light change even when the tree leaves the picture. The [BlenderCLI opening](docs/engineering/grain/README.md) and the elder share the same scene and acceleration structures. The white area behind the branches is a finite test light.

![The opening from eye height, 0.27 seconds into the walk](docs/engineering/motion/walk-16.png)

Follow [the bowl and jug at five seconds](docs/engineering/motion/walk-302.png), then [the shutter at nine seconds](docs/engineering/motion/walk-533.png). These are full-size 1920 × 1080 frames. The [recording instructions](docs/engineering/motion/walk.md) reproduce this pass. On the development machine the complete recording is in `out\EnglandRPG-Phase2B.mp4`.

**Phase 2B remains open.** The native Rust/Vulkan build lets you walk at eye level inside a single controlled room. The floor follows the mesh and a swept circle keeps shoulders away from walls, furniture and the shutter's range of travel. There is also a free inspection camera. The wider settlement, character, quest and daylight cycle are future work. The room, vegetation and [Hard Orange jug](docs/engineering/jug/README.md) remain research objects.

| Input | What happens |
|---|---|
| WASD, Shift | Take control and walk. Hold Shift to slow down. |
| Tab, left drag or arrows | Capture or release the mouse, drag to look or turn with the keyboard. Scroll to change the lens. |
| Q/E, C | Fly down or up. C switches between free inspection and walking. An invalid landing returns to safe ground. |
| P, R, Space | Follow or leave the guided route, reset the view, pause or resume scene movement. |
| L, G, B, O | Hold or resume panel travel, shutter travel and wind independently. O switches power off or on. |
| F, T, V | Compare reconstructed, raw and spatial lighting. Inspect history and motion. Separate direct diffuse, indirect diffuse and glossy signals. |
| [ and ], H | Adjust exposure by half a stop or switch the highlight curve. |
| F11, Esc | Toggle borderless fullscreen. Escape releases mouse capture first, then exits. |

[Inspect.cmd](Inspect.cmd) opens the same walk or individual studies. The walk uses the [revised placement of the fruit](docs/engineering/grain/seating.md) on the board. Choose 8 to inspect the opening without the tree or 0 for the previous placement with the tree. The renderer traces a fresh jittered camera ray for every pixel. On the walk, a bark hit starts four transport paths from that hit and a leaf hit starts two. They share the direct light sampling budget. The renderer also checks the moving silhouettes with new rays. A stationary scene can accumulate more samples. See the [motion tests and current limits](docs/engineering/motion/README.md), [off-camera wind test](docs/engineering/combined/README.md), [glass and moving reflections](docs/engineering/optics/walk/README.md) and [leaf tests](docs/engineering/foliage/README.md).

### Local build

The viewer requires Windows and a Vulkan 1.2 driver with hardware ray queries, buffer device addresses and acceleration structures. [Build prerequisites](docs/engineering/room/README.md) include the Vulkan SDK and Rust. The [full-detail TreeGen pack](fixtures/elder/V01.treegen) is already exported. The [original jug](fixtures/jug/J01.blend) and mapped opening are prepared with BlenderCLI. Play has no runtime dependency on Blender, Node or TreeGen.

~~~powershell
./tools/prepare.ps1 -Blender 'D:\BlenderCLR\install\blender.exe'
./Walk.cmd
~~~

Preparation writes to `out`. Add `-Offline` to reuse Cargo's local cache. For a smaller native window try `./Walk.cmd --width 1280 --height 720`. Use `--micromap 0` to force the shader-only leaf test. Preparation checks both mapped exports. The launcher prefers `out\seated`, then `out\grain`, then the untextured aperture fixture. You can run the same room without the elder if the tree pack is missing.

## Research and production

- [Native build, controls, reproducible tests and limitations](docs/engineering/room/README.md)
  · [Cycles scene](fixtures/room/room.blend) · [Linear comparison](docs/engineering/room/comparison.json)

- [Production plan and acceptance tests](docs/production/plan.md) · [Visual and asset standard](docs/production/assets.md)
- [Individual revision records](assets/registry.json) · [Release check](tools/assets.py)
- [Engine design](docs/engineering/engine.md) · [Rendering research and decisions](docs/engineering/transport.md)

- [Setting decision and competing candidates](docs/history/setting.md)
- [Historical reference library](docs/history/sources.md)
- [Land, lanes and buildings](docs/history/place.md) · [People and obligations](docs/history/people.md) · [Jug study](docs/history/jug.md)
- [Interactive terrain and site study](docs/history/atlas/index.html) · [data and method](docs/history/atlas/README.md)

No production assets have been approved.
