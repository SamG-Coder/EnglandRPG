# EnglandRPG

A first-person historical RPG in development. The first setting is **Wharram Percy, Yorkshire Wolds, September 1368**. Project direction and scope are preserved in the [original brief](docs/brief.md).

This is a local production repository. A research source, a test fixture and an accepted game asset have different uses. Only individually approved assets may enter a production scene.

## Inspect the current build

**Phase 2B is open.** The current executable is a native Rust/Vulkan study viewer with hardware ray queries. It opens controlled scenes and uses path tracing for every view. There is no playable settlement, player collision, character, quest or time of day yet. Both research objects need revision before production use.

| [Hard Orange jug](docs/engineering/jug/README.md) | [Black Elder](docs/engineering/elder/README.md) |
|---|---|
| ![Native glazing study](docs/engineering/jug/j-native.png) | ![Native TreeGen trial](docs/engineering/elder/pair2.png) |
| [BlenderCLI source](fixtures/jug/J01.blend) · [Section measurements](docs/engineering/jug/measurements.json) | [TreeGen recipe](fixtures/elder/recipe.json) · [GPU measurements](docs/engineering/elder/timing.json) |

On this Windows checkout open [Inspect.cmd](Inspect.cmd) and select **1** for the jug, **2** for the elder or **3** for the diffuse room. After preparation, opening `out\EnglandRPG.exe` directly loads the jug. A Vulkan 1.2 driver with KHR ray queries and acceleration structures is required. The supplied viewer tests used an RTX 5080.

Move with **WASD**, use **E/Q** to rise and descend and hold **left Shift** for slow inspection. Drag with the left mouse button or use the arrow keys to look around. Scroll to zoom. **R** restores the camera. **F** toggles the preview filter. **[** and **]** change exposure. **Esc** closes the window. Hold still for the lighting to converge. Movement clears accumulated light, so moving views remain noisy. The studio has finite walls, lights and bounce cards which can enter the shot if you move past the subject.

To rebuild on this machine, use PowerShell from the repository root. See the [toolchain information](docs/engineering/room/README.md) for prerequisites. The TreeGen study is already exported. There is no runtime dependency on Blender, Node or the TreeGen source checkout.

~~~powershell
./tools/prepare.ps1 -Blender 'D:\BlenderCLR\install\blender.exe'
./Inspect.cmd
~~~

The executable and local scene copies are generated under `out`. Supply `-Offline` to use an existing Cargo cache. The [original editable mesh](fixtures/jug/J01.blend) and full [TreeGen pack](fixtures/elder/V01.treegen) are versioned separately. The saved study images use many samples per pixel and show the stationary result. The viewer traces one new sample per pixel per frame.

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
