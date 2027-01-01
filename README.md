# EnglandRPG

**Wharram Percy, Yorkshire Wolds · September 1368**

EnglandRPG is a historical RPG in development. Walk from the thatched houses on West Row to the church and pond in the valley. A native Rust and Vulkan engine uses real-time path tracing for sunlight, reflections and firelight.

> [!IMPORTANT]
> **Screenshot settings · Tested only on an NVIDIA GeForce RTX 5080**
>
> - **System** — Windows x64 and an NVIDIA RTX GPU with Vulkan 1.2 hardware ray queries. The captures used driver 616.64.
> - **NVIDIA DLSS 4.5 Super Resolution is required.** [NVIDIA’s SDK 310.9.1](https://github.com/NVIDIA/DLSS/tree/374959484e79a640feaba44c93ac8cfb0a03f5b5) includes the signed `nvngx_dlss.dll` used here. [Set up DLSS](docs/running.md#nvidia-dlss).
> - **Graphics** — In [Esc → Options → Graphics](docs/running.md#graphics), set **Image quality** to **Quality** and **DLSS model** to **Preset M**. Leave Ray Reconstruction and Neural Rendering off.
> - **Display** — Use **2560 × 1440** on a 16∶9 screen or **2560 × 1600** on a 16∶10 screen. The cover is **3200 × 1504**.
> - **Capture** — The camera stayed still for 120–150 frames with filmic tone mapping. The [gallery](docs/images/README.md#camera-settings) lists the exposure and field of view for each shot.

[Build and run](docs/running.md#first-build) · [Controls](docs/running.md#controls) · [Gallery](docs/images/README.md) · [Roadmap](docs/production/plan.md) · [Historical sources](docs/history/sources.md)

[![Looking through a woven fence and open gates at the thatched houses on West Row](docs/images/west-row.webp)](docs/images/west-row.webp)

## Explore the village

The current build connects four houses, two barns, the oven shelter and St Martin’s church on one continuous landscape. Follow the cart tracks downhill, step inside the open hall or head up the lane to see the roof timbers of the North Manor barn.

| The church road | The open hearth |
|:---:|:---:|
| [![Church and winding lane across the valley](docs/images/church-road.webp)](docs/images/church-road.webp) | [![Daylight and firelight in the open hall](docs/images/hearth.webp)](docs/images/hearth.webp) |

From the lane above the oven, look across the [eastern bank](docs/engineering/holding/landscape.md) to the harvested strips. Back on West Row, start a **Passing shower** under **Esc → Scene controls → Weather**. Watch water collect in the wheel ruts and listen as you step from the lane under the thatch.

| The eastern fields | A downpour on West Row |
|:---:|:---:|
| [![The track above the oven, with grassland and harvested strips across the valley](docs/images/east-bank.webp)](docs/images/east-bank.webp) | [![Rain falling across the open gate and wet cart tracks on West Row](docs/images/west-row-rain.webp)](docs/images/west-row-rain.webp) |

**Phase 2B is in progress.** The village is a playable environment for testing light, materials, sound and movement. With locally prepared characters, [a village that lives by the clock](#the-living-village) and [four working days](docs/story/work.md#the-first-playable-piece) can be played. The first scene of [the story](docs/story/README.md) and individual production asset approvals are still ahead. The [site guide](docs/engineering/holding/README.md) covers the walkable area and its limits.

## Build and play

Build the engine and generate the scenes locally. The [first build guide](docs/running.md#first-build) covers Rust, MSVC, the Vulkan and DLSS SDKs, [BlenderCLI](https://github.com/SamG-Coder/BlenderCLI) and [TreeGen](https://github.com/SamG-Coder/ProcThreeTree). Prepare the **Village** build set, then run this from the project root for 1440p borderless fullscreen.

~~~powershell
.\Village.cmd --fullscreen --width 2560 --height 1440 --dlss quality --dlss-model m
~~~

At 1440p, DLSS Quality reconstructs a **1707 × 960** render to **2560 × 1440**. The [Graphics page](docs/running.md#graphics) shows both sizes. Options on the command line overrule only what they name. Run [Village.cmd](Village.cmd) without arguments to use your saved settings, or [Rain.cmd](Rain.cmd) to start in steady rain.

Click to look around. Use **WASD** to walk, **Shift** to run and **Tab** to release the mouse. Press **Esc** for Options, Viewpoints, Scene controls or Quit. In [Audio](docs/running.md#audio), choose **Test footstep** to hear the surface underfoot.

For a **third-person walk**, [fit the resident locally](tools/people/README.md#play-in-third-person) and open [ThirdPerson.cmd](ThirdPerson.cmd). The mouse orbits the character and the wheel moves the camera closer or farther away. The normal Village launcher stays in first person.

With [Streamline installed](docs/running.md#reflex-and-frame-generation), supported systems start with **Reflex On** and the highest supported **Frame Generation** setting up to **6×**. You can change both in **Esc → Options → Graphics**.

### The living village

An experiment in a mode of its own. Day and night pass, the people of the village go to work, to church and to bed, and everybody knows only what they have seen or been told. The player can

- [speak with people](docs/engineering/speech.md) in pictures that show whoever speaks, answer them, and play the first evening of [a story](docs/story/README.md) of the years 1367 to 1370
- take off and put on each garment and a harness of mail, wear a sword in its scabbard and light a torch at the hearth
- earn a wage, take service with the smith or the constable, cut hazel for the fire and get better at what he does
- buy, sell and owe money, eat, drink, sit down and sleep
- buy a horse at le Stable, lead it by the halter and ride it
- [swim in the pond](docs/history/swimming.md), get tired and come out wet
- fight or give up, and run into trouble with the owner of a stolen thing, the neighbours, the constable and the watch at night, whose [punishments](docs/history/punishments.md) grow harder each time.

[York](docs/history/york.md) has a [scene of its own](docs/engineering/york.md): the whole city within its walls, with its bars, bridges, staiths, castle and churches. Some 690 invented townspeople have names, trades and days there: they sell, buy, talk, keep the night watch and go home. 110 bodies are shared between about 600 of them, and whoever has none stays away. He can swim in the Ouse and the Foss. Whoever breaks the law there is taken by the city's officers, pays or goes to the kidcote, and has a price on his head if he runs. The [land between the village and York](docs/history/way.md) is a [third scene](docs/engineering/way.md): nearly a mile of road over the Wolds, down through a wood and over the Derwent.

From a gate of York a carrier takes him north for money or for work. It is a [journey of four weeks](docs/history/highland-road.md) with a cart, then with ponies and by boat, to [Castle Urquhart](docs/history/highlands.md) on Loch Ness, a royal castle with its rock, courts, rooms and the houses of its tenants, [built](docs/engineering/highlands.md) on the real heights of the land.

It needs [fitted characters](tools/people/README.md), who are not part of the repository. [How to start it, and all the keys](docs/running.md#the-living-village) · [Start menu and saved games](docs/running.md#start-menu) · [What works and what is still missing](docs/production/systems.md#how-far-they-are)

## Lighting studio

[![Two light panels illuminate a glazed jug and a row of roughness samples beside the fireplace](docs/images/lighting-studio.webp)](docs/images/lighting-studio.webp)

The [studio](docs/running.md#lighting-studio) uses the village renderer in a smaller room with repeatable camera and light paths. Run `.\Studio.cmd` after preparing the Studio build. Switch off the warm and cool panels with **U** and **I**, then watch the firelight under the stone hood. Move the jug with **M**, shake the camera with **F6** or cut all power with **O**.

The [lighting tests](docs/engineering/studio.md) compare moving frames with independent reference renders. The [geometry tests](docs/engineering/residency.md) check how full-detail trees and off-camera surfaces contribute to shadows and reflections as the camera moves.

## Research and development

| Topic | Read more |
|---|---|
| Historical reconstruction | [Why September 1368](docs/history/setting.md) · [Land and buildings](docs/history/place.md) · [People and obligations](docs/history/people.md) · [Punishments](docs/history/punishments.md) · [York](docs/history/york.md) · [What stood in the rooms](docs/history/rooms.md) · [The way there](docs/history/way.md) · [Loch Ness](docs/history/highlands.md) and [the road to it](docs/history/highland-road.md) · [The maps](docs/history/map.md) · [The book of his things](docs/history/books-and-tallies.md) · [The loading screens](docs/history/loading.md) · [What the story needs](docs/history/story-things.md) · [Terrain atlas](docs/history/atlas/README.md) |
| Story | [Summary, with the ending](docs/story/README.md) · [Five scenes](docs/story/scenes.md) · [Who lives here](docs/story/residents.md) · [Work, money and swords](docs/story/work.md) |
| Engine | [Architecture](docs/engineering/engine.md) · [Light transport](docs/engineering/transport.md) · [Motion tests](docs/engineering/motion/README.md) · [Village walks](docs/engineering/holding/walk-review.md) |
| Landscape and weather | [Chalk grassland](docs/engineering/holding/flora.md) · [Trees and shrubs](docs/engineering/holding/dale.md) · [Rain and shelter](docs/engineering/holding/weather.md) · [Rain and footstep audio](docs/engineering/holding/sound.md) |
| Living village | [Its systems](docs/production/systems.md) · [More people at once](docs/production/more-people.md) · [Fights](tools/combat/README.md) · [Fitted characters](tools/people/README.md) |
| Tools for any place | [Compare with a photograph](tools/photo/README.md) · [Film a walk](tools/film/README.md) |
| Production | [Original brief](docs/brief.md) · [Asset standard](docs/production/assets.md) · [Asset register](assets/registry.json) · [Release checks](tools/assets.py) |

## License

EnglandRPG is available under the [MIT License](LICENSE). See [credits and third-party terms](NOTICE.md) for the terrain data, reference photographs, external tools and libraries.
