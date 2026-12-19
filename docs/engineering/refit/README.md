# What changed in four elder pixels?

**Phase 2B · diagnostic on 19 December 2026.** The four positions in the [earlier refit comparison](../acceleration.md) repeat on renderer `29b3faf`. They each have one primary sample where two accepted triangles share the nearest GPU distance. Both acceleration structures find both triangles. The traversal order changes which surface wins the tie. That changes the normal and the rest of the path.

This investigation uses the [same V01 elder](../elder/README.md), including the bark and foliage deformations, on one RTX 5080, driver value 2584739840. It compares a BLAS and TLAS update with a full build at the **same** pose. It cannot detect a defect common to both methods by that comparison alone. [Numerical record](comparison.json) · [measurement](../../../tools/check_refit.py) · [private instrumented builds](../../../tools/refit/record.py).

## Matched captures

The normal engine used one primary and one second-vertex light sample, a 12-vertex cap, seed 1, +0.75 EV, linear output before display, and Vulkan synchronization validation. Both methods ran the same shader and the same pose sequence. The two builds in the diagnostic change only copies of those sources under `out/refit`. No instrumentation or tie sorting runs in the game.

| Test | Observation |
|---|---|
| Wind time 1.43 s, camera at start, 384², 128 paths/pixel, batch 4 | Four pixels differed out of 147,456. Relative linear RGB L2 was 0.0008983%. Peak absolute channel difference was 0.00053271. The full build used three fewer path segments and two fewer shadow rays on this revision. |
| Full inspection track, 120 poses, wind 0–4 s, translated source and moving camera, 320², one path per pixel | Both methods recorded 3,903,467 bark or leaf hits in 12,288,000 primary samples. Every part ID and primary range matched. Two samples had different shading normals, guides and raw radiance. Both methods made 8,508,730 extra coverage queries. |
| Reconstruction on that track | Relative linear RGB L2 was 0.003288% raw and 0.003189% after reconstruction. The largest displayed change was 17 code values on frame 29. The next four peaks were 13, 3, 4 and 3. After five frames it stayed at one code value or less. Across 120 frames 96 displayed pixels differed. The last displayed difference was on frame 43. Frame 117 had a raw difference with no displayed change. |
| Controlled intervention | At logged primary ties within one part only, consistently choose the smaller triangle index. The two unfiltered 384² PFMs then matched byte for byte. So did the two 120-frame RGBA movies. |

## The six primary events

All coordinates, frames, samples and global triangle indices start at zero. Pixels start at the top left. The final column gives the **absolute difference along the ray** between the first two alpha-accepted intersections recomputed in double precision. The float32 GPU results tie exactly. At these depths the float32 spacing is about 0.954 µm.

| Film | Pixel | Refit | Build | Surface | Nearer in double precision | Gap (µm) |
|---|---|---:|---:|---|---:|---:|
| Still sample 59 | 184, 121 | 66680 | 27402 | Crossing bark faces | 66680 | 0.431 |
| Still sample 121 | 89, 211 | 98986 | 98983 | Two leaf faces sharing an edge | 98986 | 0.565 |
| Still sample 93 | 134, 244 | 34312 | 34315 | Two bark faces sharing an edge | 34312 | 0.557 |
| Still sample 70 | 142, 253 | 34320 | 34317 | Bark faces with a coincident edge but separate indices | 34317 | 0.438 |
| Walk frame 29 | 195, 85 | 151479 | 151526 | Two overlapping leaf faces | 151526 | 0.550 |
| Walk frame 117 | 77, 164 | 42889 | 42886 | Two bark faces sharing an edge | 42889 | 0.038 |

The [log shader](../../../tools/refit/audit.glsl) records the committed hit and launches a second query for the same ray. For that second query the shader exposes even opaque triangles as candidates, applies the same alpha test, and confirms none. This avoids terminating at the first accepted hit. The nearest two IDs reverse order across the two methods, with the same float32 distance for the committed hit and both candidates. Adding the log preserved both original raw stills and all the moving display bytes.

The [independent check](../../../tools/refit/events.py) reads the actual deformed vertices back from the GPU and compares their digests across methods. It re-intersects each logged primary ray with all 234,461 triangles in double precision, including the translated emitter. It recomputes the leaf UV, clamped bilinear alpha and 0.43 threshold. All six accepted candidate counts agree with the GPU, and each nearest pair has alpha 1. The double-precision calculation starts from the GPU's float32 ray and vertices. It says nothing about submicrometre accuracy of a tree model.

The lower-ID rule is a controlled perturbation. It does not consistently select the nearer physical surface, and the additional candidate traversal would require a separate performance decision. Keep fast opaque traversal in the live renderer.

## Repeat

Use a fresh directory for each run. The ordinary test accepts an existing native executable. It fails a change in part ID or primary depth, records any changes in radiance and normals separately, and checks itself against a synthetic missing leaf, an occluded same-part sample and a pure lighting change.

~~~powershell
python tools/check_refit.py out/refit/current --exe out/EnglandRPG.exe
~~~

The event diagnosis uses the measured revision from local Git history. The builder reads Rust, GLSL, build script and Cargo metadata from that commit into three fresh directories. It needs the Vulkan SDK, cached Cargo dependencies, Python with NumPy and a driver with synchronization validation. Allow about 2.5 GB for the three executables, release target and native films. The instrumented variants target the six events above. A driver, scene or sample change may lead to different rays that need separate review.

~~~powershell
python tools/refit/record.py paired
python tools/check_refit.py out/refit/test --exe out/refit/paired/stock.exe --audit out/refit/paired/audit.exe --canonical out/refit/paired/canonical.exe
python tools/check_refit.py out/refit/test --events
~~~

The ordinary test compares visibility at the primary sample. It does not prove the absence of rare subpixel changes between primary hits. The independent intersection check covers only the six discrepant rays, and the moving comparison measures agreement between acceleration methods. A high-sample reference remains necessary for grading reconstruction quality.
