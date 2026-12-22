# Fire in the walking build

The [cooking hearth](hob.md) defines the fuel, pot and the difference between a live and a spent fire. The following choices describe visual effects. No document records the flame height, airflow or fuel mix in either house.

## Visible flame and light

[Burn](../../../shaders/burn.comp) evaluates a 64 × 64 × 128 volume in metres for each live hearth. The source stays in the hollow between the billets. It swells and separates as rising fuel mixes into the surrounding air. Heat, remaining fuel and local soot density control the thickness, colour and brightness of the luminous layer. The field is procedural and can be evaluated at any time. It does not solve the fluid equations or predict combustion chemistry. [Nguyen, Fedkiw and Jensen](https://graphics.stanford.edu/papers/fire-sg02/) describe the physical distinction between unburnt fuel, the reaction surface and hot products. [GPU Gems 3, chapter 30](https://developer.nvidia.com/gpugems/gpugems3/part-v-physics-simulation/chapter-30-real-time-simulation-and-rendering-3d-fluids) gives background on integrating a moving volume on the GPU.

[Hearth](../../../shaders/hearth.glsl) clips the line of sight to the first surface. An opaque log, the rim of the pot or the doorpost cuts off the integral at its actual depth. The camera integrates through the volume in steps no larger than 3.7 mm. The live view composites the flame and incandescent charcoal in scene-linear space after denoising and before DLSS 4.5 Quality. Still reference rays integrate the same field at their own subpixel offsets. The reflected light remains in the path estimator.

Each voxel records emission, extinction and a cumulative weight. The [distribution pass](../../../shaders/fire_distribution.comp) groups the weights into tiles and planes. The [sample pass](../../../shaders/fire_samples.comp) takes 8,192 stratified samples per source, with a separate random shift for each stratum. The path tracer samples a point in the chosen voxel's trilinear basis. Three reversible shears impart fine detail. Their determinant is one. The light path uses the inverse mapping so its density and total power survive the deformation. Direction, range, visibility, the receiving surface and the sampled power then determine the contribution. Real geometry can block this connection.

Walls hide a hearth from most of the village. When the fires are first lit, [one pass](../../../shaders/fire_reach.comp) looks out from all over each volume, with 512 rays around each of 64 × 64 directions, and keeps the longest free way. Only fixed meshes count, because doors, plants and people can move out of the way. A path point beyond that distance sends one in 64 of its rays to the fire and gives it 64 times the weight. The mean light stays right even where the survey missed a crack.

The model approximates weak smoke scattering along the primary ray. It omits smoke self-shadowing, multiple scattering and room-scale smoke transport. The hot fissures and exposed charcoal are separate emissive surfaces reached by ordinary paths. Only the luminous gas has its own importance sampler. The recorded wind time supplies a deterministic replay clock. In the viewer Space pauses combustion with the scene, while B can hold the wind independently.

## Section roles

The [Blender exporter](../../../tools/blender/bench.py) writes a string `role` on every entry in `parts`. Object names remain available for display. The [loader](../../../src/scene/section.rs) resolves the role before motion and MeshMerge. A role change requires a fresh mesh stream because the scene header identifies its pages.

| Section role | Blender object properties | Response |
|---|---|---|
| `surface` | `emitter = 0`, no `thermal_role` | Ordinary shading, including any unlit fuel |
| `ember_core` | `emitter = 0`, `thermal_role = "ember_core"` | Exposed charcoal near a live volume |
| `heat_fissure` | `emitter = 0`, `thermal_role = "heat_fissure"` | Hotter channels near a live volume |
| `emitter` | `emitter = 1` | Primary rectangular light |
| `fill` | `emitter = 2` | Secondary rectangular light |

The thermal roles require opaque surfaces. They preserve the material's base colour and can move with a rigid section. Panel membership must still match the vertex tags and the sampled rectangles. The loader rejects unsupported roles.

An omitted role preserves older V01 files. For those sections only, the loader recognizes `Emitter`, `Fill` when a second panel exists, and the old `Hearth | Exposed ember cores` and `Hearth | Heat fissures` labels. Only the two hearth labels accept a Blender suffix such as `.001`. An explicit `surface` always disables that inference.

## Checks

The following CPU checks cover migration, invalid metadata, opacity, the shader flag layout and the MeshMerge round trip.

```powershell
cargo test --locked --offline -- section::tests thermal_roles heat_flags section_roles_survive_streaming
```

From a prepared development environment set `ENGLANDRPG_SITE` to the generated `out/holding/village.json` and use the same NGX SDK and runtime as the game.

```powershell
cargo test --release --locked --offline check_village_hearth_volume -- --ignored --nocapture
```

The [test](../../../src/renderer/hearth_test.rs) uses Vulkan validation and reads the two volumes and sampling tables from device memory. It independently sums the stored emission values and compares them with the proposals before jitter and deformation. It checks finite values, the selected voxel and its weight, each colour channel, the light centroid, repeated time, advancing time and zero power. The first run on export 19 measured a maximum 0.311 mm centroid difference and 0.275% channel difference over 20 source observations. This tests the light proposal, not the appearance, wall irradiance or physical calibration. Check the doorway, both sides of the pot and the room in motion as separate visual tests.
