# EnglandRPG

**Wharram Percy, Yorkshire Wolds · September 1368**

EnglandRPG is a first-person historical RPG in development. Walk from the thatched houses on West Row to the church and pond in the valley. The native Rust and Vulkan engine traces sunlight, reflections and firelight in real time.

[Build and run](docs/running.md) · [Controls](docs/running.md#village) · [Gallery](docs/images/README.md) · [Roadmap](docs/production/plan.md) · [Historical sources](docs/history/sources.md)

[![Looking through a woven fence and open gates at the thatched houses on West Row](docs/images/west-row.webp)](docs/images/west-row.webp)

## Explore the village

The current build connects four houses, two barns, the oven shelter and St Martin’s church on one continuous landscape. Follow the cart tracks downhill, or head up the lane to see the roof timbers of the North Manor barn.

| The church road | The open hearth |
|:---:|:---:|
| [![Church and winding lane across the valley](docs/images/church-road.webp)](docs/images/church-road.webp) | [![Daylight and firelight in the open hall](docs/images/hearth.webp)](docs/images/hearth.webp) |

**Phase 2B is in progress.** The village is a playable environment for testing light, materials and movement. The first story sequence and individual production asset approvals are still ahead. The [site guide](docs/engineering/holding/README.md) covers the walkable area and its limits.

## Run at 1440p

The repository contains the engine, scene generators and test fixtures. Build the scenes locally on **Windows x64** with a compatible **GeForce RTX** GPU. Interactive views default to **DLSS 4.5 Quality**.

Follow the [first build guide](docs/running.md#first-build) to set up Rust, the Vulkan and DLSS SDKs, [BlenderCLI](https://github.com/SamG-Coder/BlenderCLI) and [TreeGen](https://github.com/SamG-Coder/ProcThreeTree). Once the village is prepared, run this from the project root.

~~~powershell
.\Village.cmd --width 2560 --height 1440
~~~

Click to look around. Use **WASD** to walk, **Shift** to run and **Tab** to release the mouse. Press **Esc** for Options, Viewpoints, Scene controls or Quit. Run [Rain.cmd](Rain.cmd) to hear rain on the lane, under thatch and beside the pond. [Audio options](docs/running.md#audio) let you test a footstep on the current ground. The [settings page](docs/running.md#village) shows the render and output resolutions. For a 16∶9 display, use `.\Village.cmd --fullscreen --width 2560 --height 1440`. For the 16∶10 gallery size, run `.\Village.cmd --fullscreen --width 2560 --height 1600`.

## Lighting studio

[![Two light panels illuminate a glazed jug and a row of roughness samples beside the fireplace](docs/images/lighting-studio.webp)](docs/images/lighting-studio.webp)

The [studio](docs/running.md#lighting-studio) uses the village renderer in a smaller room with repeatable camera and light paths. Run `.\Studio.cmd` after preparing the Studio build. Switch off the warm and cool panels with **U** and **I**, then watch the firelight under the stone hood. Move the jug with **M**, shake the camera with **F6** or cut all power with **O**.

The [lighting tests](docs/engineering/studio.md) compare moving frames with independent reference renders. The [geometry tests](docs/engineering/residency.md) check how full-detail trees and off-camera surfaces contribute to shadows and reflections as the camera moves.

## Research and development

| Topic | Read more |
|---|---|
| Historical reconstruction | [Why September 1368](docs/history/setting.md) · [Land and buildings](docs/history/place.md) · [People and obligations](docs/history/people.md) · [Terrain atlas](docs/history/atlas/README.md) |
| Engine | [Architecture](docs/engineering/engine.md) · [Light transport](docs/engineering/transport.md) · [Motion tests](docs/engineering/motion/README.md) · [Village walks](docs/engineering/holding/walk-review.md) |
| Production | [Original brief](docs/brief.md) · [Asset standard](docs/production/assets.md) · [Asset register](assets/registry.json) · [Release checks](tools/assets.py) |

## License

EnglandRPG is available under the [MIT License](LICENSE). See [credits and third-party terms](NOTICE.md) for the terrain data, reference photographs, external tools and libraries.
