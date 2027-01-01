# The whole game from nothing

The programs that make the game and put it together lie in this repository. The places and the bodies that come of them do not: whoever wants to play makes them. This page is the way from an empty folder to a running game, and an honest list of [what cannot be made again exactly](#what-cannot-be-made-again-exactly). A smaller start, the village alone, stands in [Build and run](running.md#first-build).

Two lists say what belongs together. [people.json](../tools/play/people.json) has everybody in the eleven casts, whose body he has and how it was made. [places.json](../tools/play/places.json) has the places and what the game is started with. `python tools/play/assemble.py --records` counts what is on record.

## What has to be there first

| What | From whom | Terms |
|---|---|---|
| Rust, MSVC, Vulkan SDK, PowerShell 7, Git, Node.js | [Requirements](running.md#requirements) | their own |
| Python 3.14 with NumPy, SciPy, scikit-image and Pillow. The package tools need the zstd of 3.14, all else runs from 3.11 | python.org, PyPI | their own |
| [BlenderCLI](https://github.com/SamG-Coder/BlenderCLI) | GitHub | GPL 3.0. It is a tool, and nothing of it goes into the game |
| [TreeGen](https://github.com/SamG-Coder/ProcThreeTree) at the commit in [First build](running.md#first-build) | GitHub | MIT |
| [HumanGenProc](https://github.com/SamG-Coder/HumanGenProc): the web pages of release `v0.1.0-alpha.1` (120 MB) and the exporter of [pull request 2](https://github.com/SamG-Coder/HumanGenProc/pull/2) | GitHub | Program MIT. **The adapted body is under CC BY-SA 4.0**: name its authors, say what was changed, pass it on under the same terms. That holds for every body made here |
| DLSS SDK, and Streamline for Reflex and Frame Generation | [NVIDIA](running.md#nvidia-dlss) | NVIDIA's own. The game does not start without `nvngx_dlss.dll` |

The heads of the women come from MakeHuman (CC0). Their tables `heads.npz` and `heads-skin.jpg` are in the repository, so MakeHuman itself is not needed. Terrain data and the sources of the maps are in [NOTICE.md](../NOTICE.md).

An RTX card with hardware ray tracing is needed to play, and the exporter of the bodies works on the graphics card too. Room: all places take about 20 GB, all people 14 GB, the near forms of the crowds 3 GB and Cargo several more. Count on **60 GB**.

## The steps

The words in capitals are explained at the head of both lists. `PEOPLE` and `PLACES` can be any folders, such as `out/people` and `out/places`. The folders below them have the names of the lists.

### 1. The program and the village

~~~powershell
.\tools\prepare.ps1 -BuildSet Village -DlssRuntime $runtime -Blender $blender -TreeGen $trees
~~~

It builds `out/EnglandRPG.exe` and `out/holding/village.json` with its files (2.7 GB). Every other place borrows its maps, its grass and its sky from this one.

### 2. The other places

In this order, for each one needs something of those before it. The full commands stand in [places.json](../tools/play/places.json).

| Step | Program | Time | Room |
|---|---|---:|---:|
| Trees of the way | `tools/way/trees.mjs` | | |
| [The way](engineering/way.md), with the lane `lane-a.json` | `tools/way/make.py` | | 1.6 GB |
| [York](engineering/york.md) | `tools/city/whole.py` | 5 min, 7 GB of memory | 3.1 GB |
| Trees of the north | `tools/way/trees.mjs` with `tools/highlands/trees.json` | | |
| [The road north](engineering/one-road.md), six pieces | `tools/highlands/north_scene.py` | | 7.6 GB |
| The lane out of York | `tools/highlands/bootham.py` | | |
| [Castle Urquhart](engineering/highlands.md) | `tools/highlands/urquhart.py` | 9 min, 7 of them once | 2.8 GB |
| [The camp](history/camp.md) | `tools/way/trees.mjs`, `tools/camp/camp.py` | | 0.9 GB |
| [Le Stable](engineering/holding/stable.md) | `tools/blender/stable.py` | | 0.2 GB |
| [The rest of Wharram](engineering/holding/tofts.md) | `tools/way/wharram.py` | 3 min | 0.5 GB |
| Tracks that go on in the grass | `tools/way/trods.py` | | |
| [Church and rooms](engineering/holding/church.md) | `tools/city/village_rooms.py` | 40 s | 0.1 GB |

Where no time stands none is on record. Who lives where, the locks between the places and the goods are in `assets/life` already. Only whoever changes a place runs the programs again that write them: `tools/highlands/people.py`, `north_locks.py`, `north_people.py` and `carriage.py`, and `tools/camp/people.py`.

### 3. The people

[How people are made](../tools/people/README.md) has every command. In short:

1. **Export** a man with `export-exterior`, by the number that `people.json` calls `preset`.
2. **Fit** him with `prepare.py --walk --wear ...`, a woman with `woman.py` first. Each garment hangs for one to two minutes, and a full body takes about 1 GB. `harness.py` and `belt.py` give the player his mail and his sword belt.
3. **Light forms** for a crowd with `light.py` in Blender, one minute each.
4. **Many people from a few**: `crowd.py` makes 48 men of York from 20 light ones, `townswomen.py` the women, `story.py` the strangers of the story and `soldiers.py` ten archers. A light body takes about 60 MB.
5. **What lies below the skin**, so that a blow meets something: `anatomy.py` and `flesh.py` for full bodies (four minutes and 170 MB each), `townsfolk.py` for light ones (1.5 seconds each). Last, because these files belong to one list of clothes.
6. **The horse** with `tools/beasts/make.py`.

The three serjeants and the two men of the watch carry swords. For that `"armed": true` was written by hand into `resident.json` of the light forms `mail` and `quilt` before `crowd.py` ran. No program does it.

### 4. Put it together

~~~powershell
python tools/play/assemble.py PEOPLE PLACES out/play --also out --program out/EnglandRPG.exe --crowds
~~~

This writes the casts, the fixtures and `play.json`. `--also out` lets it find the village in `out/holding`. People and places stay where they are. `--crowds` starts the game three times without a window and writes the near forms of the large casts (3 GB, about ten seconds for York). Put NVIDIA's files into `out/play/dlss` and `out/play/streamline`. Then start `out/play/EnglandRPG.exe`.

Three of the demo scenes want bodies of their own. `--without-demos` leaves them out.

`python tools/play/assemble.py PEOPLE PLACES out/play --also out --check` lists every difference between a play folder and the two lists.

### 5. One package, if somebody else shall have it

~~~powershell
cargo build --release --manifest-path tools/store/setup/Cargo.toml
python tools/store/pack.py out/play out/package --program out/others/EnglandRPG.exe --with all
python tools/store/unpack.py out/package --check
~~~

About 41 GB become 9.3 GB, in five minutes on four threads. Whoever gets the folder `package` and `setup.exe` beside it only has to double-click: `setup.exe` makes the folder `EnglandRPG`, without Python.

`--program` is a build for other computers. It has to be made with `-C target-cpu=x86-64`, or it only runs on processors like yours, and `msvcp140.dll`, `vcruntime140.dll` and `vcruntime140_1.dll` of Visual Studio's redistributable files have to lie beside it. Read `licence-open.txt` in the package before you give it to anybody.

## What cannot be made again exactly

- **The hair of everybody.** All bodies of the game were exported with `--natural-groom`. The commits of HumanGenProc that know this flag have not been published. Without it the older hair comes out.
- **Thirteen men whose designs are not public.** The public exporter knows ten men. Most people of York and everybody made from them go back to designs that were added later, with the seeds 311052 to 324070 in `people.json`.
- **How most light men were dressed.** For them `people.json` has the seed and the clothes, but `"made": null` for the fitting. The same holds for Nicholas, Alan, Henry and Richard in the village and for three full men who meet the player on the road.
- **The skin of the player's shoulders.** It was mended, and `shoulders.hgs` was written, by programs that are not here. Without that file he moves as all others do.
- **The inside of the bodies from the public pages.** They are compressed, and `tools/combat` wants them uncompressed or a small program that unpacks them. That way has not been tried from end to end.
- **Sounds, music and voices.** They were generated by models for sound, which never give the same twice. Sounds and music lie finished in [assets/audio](../assets/audio/README.md) with their recipe, so nothing is missing. The [voices](engineering/voices.md) are a pilot, lie outside of Git, and the game runs without them.
- **The places to the last corner.** They are made from numbers, and the same state of the tools gives the same place. But which state made which folder of today is not on record.
- **The cloth.** It is hung by a solver on several threads. Nobody has compared two runs of it on two computers.

Nobody has gone this whole way from an empty folder yet. The steps are put together from the pages named here. Step 4 was tried with finished folders and without `--crowds`, and step 5 with the play folder of 1 January 2027.
