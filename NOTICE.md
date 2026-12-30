# Licenses and credits

EnglandRPG’s original code, tools, documentation and original artwork are available under the [MIT License](LICENSE). Keep the copyright and permission notice with copies or substantial portions of that work.

## Included material with its own notices

| Material | Source and terms |
|---|---|
| Native DLSS bridge | Adapted from [SmartImposter](https://github.com/SamG-Coder/SmartImposter). See the [MIT notice](native/SmartImposter-LICENSE.txt). |
| Tree generation and the elder study | [TreeGen](https://github.com/SamG-Coder/ProcThreeTree). See the [generator notice](fixtures/elder/TreeGen-LICENSE.txt) and [fixture recipe](fixtures/elder/recipe.json). |
| Modern elevations used in the terrain fixtures, profiles and atlas | [Environment Agency, 2022 composite terrain data](https://environment.data.gov.uk/dataset/13787b9a-26a4-4775-8523-806d13af58fc). © Environment Agency copyright and/or database right 2022. All rights reserved. Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). See the [data and method](docs/history/atlas/README.md). |
| Modern heights round Urquhart Castle and along the road north | [Ordnance Survey, Terrain 50 and OpenMap Local](https://osdatahub.os.uk/downloads/open). Contains OS data © Crown copyright and database right 2026, under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/) |
| Heads of the women | Shaped from the base mesh, female targets and female skins of [MakeHuman](https://github.com/makehumancommunity/makehuman), Copyright Data Collection AB, Joel Palmius and Jonas Hauquier, released under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). See the [record](tools/people/README.md). |
| Four unmodified Geograph photographs | Chris, Jonathan Thacker, Dr Patty McAlpin and Trish Steel. The [study plates](docs/history/plates/README.md) give individual credits, original links and dates. The photographs retain [CC BY-SA 2.0](https://creativecommons.org/licenses/by-sa/2.0/). |
| Two manuscript reproductions | See [Queen Mary Psalter and Luttrell Psalter](docs/history/plates/README.md) for the original records and public domain marks. |

The historical plates are visual references. The village exporter uses its own modeled geometry and material recipes. The [surface register](assets/surfaces/README.md) credits the [CC0](https://polyhaven.com/license) source textures from [Poly Haven](https://polyhaven.com) used to derive the detail fields. External documents linked from the [source library](docs/history/sources.md) retain their own terms.

## Sound design

[Footsteps, rain, blows and flames](assets/audio/README.md) were generated for this project, 35 with [Sound by OpenAI](https://help.openai.com/en/articles/20001764-generating-sound-in-chatgpt-and-codex) and 13 with [OpenMOSS MOSS-SoundEffect v2.0](https://huggingface.co/OpenMOSS-Team/MOSS-SoundEffect-v2.0) using the [MOSS-TTS pipeline](https://github.com/OpenMOSS/MOSS-TTS/tree/6d24d68d3cb785c9ce8b627e18e1ae83c162c7f0/moss_soundeffect_v2). The repository contains selected, edited sound effects and their generation recipe. The external models and their software are separate authoring tools.

## Build dependencies

The NVIDIA DLSS SDK and runtime are obtained separately. The project license does not cover them. See the [build instructions](README.md) for the local SDK and runtime requirements. Blender, the Vulkan SDK and Rust dependencies retain their respective licenses. [Cargo.lock](Cargo.lock) records the dependency versions.
