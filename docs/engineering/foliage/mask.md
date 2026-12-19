# Conservative leaf visibility for V01

A ray passing between two leaflets should keep seeing the same sliver of light as the tree bends. The [mask builder](../../../src/accel/mask.rs) classifies parts of each UV triangle once at load time. It leaves every uncertain intersection to the existing [bilinear alpha test](../../../shaders/visibility.glsl). Wind and rigid placement preserve the corner order and texture coordinates. The classification is independent of position, illumination, viewpoint and frame history.

This is an optional acceleration experiment for the [moving elder](README.md). The measurements below concern the CPU input to the Vulkan build. They establish neither the GPU cost nor an improvement to temporal reconstruction.

## What a cell can decide

1. Subdivide each triangle in barycentric space. For corners A, B and C and their edge midpoints AB, AC and BC, visit (A, AB, AC), (AC, BC, AB), (AB, B, BC), then (BC, AC, C). Both reversed children matter. Pack four two-bit states per byte, first cell in the two least significant bits. This follows the [Vulkan traversal order](https://docs.vulkan.org/spec/latest/chapters/raytraversal.html) and [micromap build description](https://docs.vulkan.org/spec/latest/chapters/VK_KHR_opacity_micromap/micromaps.html).
2. Transform the three corners into texel coordinates in double precision, including the half-texel shift. Enclose the entire triangle in a rectangle. Expand by 1/32 of a texel along each axis, then include both taps of the clamped bilinear filter. On the 512² leaf atlas the pad corresponds to 1/16,384 in normalized UVs. It allows for rounding of the shader’s single-precision barycentric interpolation. UVs outside the normalized range, repeat sampling and mixed atlases bypass this optimization.
3. Count texels with alpha byte ≥110 in that rectangle using a summed-area table. The shader threshold is 0.43. Even the largest clear byte, 109, decodes to 0.427451, while 110 decodes to 0.431373. A bilinear combination of four values on the same side stays on that side. A uniform rectangle therefore determines every hit inside. At the finest level, a mixed rectangle gets one further test with four smaller rectangles. They must all give the same definite answer.
4. State 0 discards a proven gap. State 1 accepts a proven surface. State 2 passes the candidate to the shader for its original test. Forcing two-state interpretation would discard all these uncertain candidates. Keep four-state traversal. The [Khronos ray-query rules](https://docs.vulkan.org/spec/latest/chapters/raytraversal.html) distinguish that override from ordinary four-state behavior.

The [TreeGen import](../../../src/tree.rs) provides 161,660 leaf triangles but only 164 distinct ordered UV triples. Reuse only bit-identical UV triples within the same atlas, then intern identical encoded records. Each geometry-local triangle retains a 32-bit index in the original order. At level 5 the input uses 646,640 bytes of indices, 4,352 bytes of packed states and 136 bytes for 17 eight-byte descriptors before any device alignment. The temporary 513 × 513 prefix table uses 1,052,676 bytes. The level 5 work array holds 1,024 bytes. Host hash tables, graphics-driver allocation, scratch and the final acceleration structures need separate accounting.

## Measurements

The retained [V01 file](../../../fixtures/elder/V01.treegen) has SHA-256 `9bc378c500053c2d7ad747fcb5eae553c67d38d420efedf0347ae8c17e0bc2aa`. Rows are distinct packed records. The three fractions count equal-area cells in each triangle's barycentric domain, weighting every original triangle once. A tallied cell has no camera, projected area or shadow importance. Measure the actual ray distribution separately.

| Level | Rows | Packed bytes | Clear | Solid | Shader fallback | Median CPU ms | p95 CPU ms |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 5 | 5 | 9.47% | 39.40% | 51.13% | 5.98 | 6.53 |
| 2 | 12 | 48 | 25.33% | 39.40% | 35.27% | 5.05 | 6.28 |
| 3 | 16 | 256 | 33.73% | 43.43% | 22.84% | 5.28 | 6.32 |
| 4 | 16 | 1,024 | 39.87% | 47.04% | 13.09% | 5.46 | 6.46 |
| 5 | 17 | 4,352 | 42.88% | 49.21% | 7.91% | 5.87 | 6.65 |
| 6 | 17 | 17,408 | 44.26% | 50.76% | 4.98% | 6.40 | 7.07 |

The timed span is a single call to `prepare` after loading the tree. Timings come from 31 fresh release-test processes on the Ryzen 7 9800X3D, Rust 1.95, levels 1 through 6 in order. The median and p95 are sorted samples 16 and 30. These observations used the shared workstation during development. They exclude the GPU upload, build and traversal. The level 1 run also has the first allocation in each process.

## Checks

Run from the project root.

~~~powershell
cargo test --release --offline --locked accel::mask::tests -- --nocapture
~~~

The tests address all 5,460 cells across levels 1 through 6 with a separate integer mapping and verify the packed two-bit order on synthetic masks. They exercise both sides of the threshold, clamp behavior, the guard band, bypass on opaque geometry and the weighted totals above. On each distinct V01 UV layout at level 5, the scalar single-precision filter agrees with 1,160,579 definite corner, midpoint and centroid decisions. The conservative bounds apply throughout each cell. The point evaluations exercise the implementation at shared edges and interiors.

To repeat timings, build once and run the release test executable 31 times from the project root with `accel::mask::tests::elder_weighted_coverage --exact --nocapture`. Use the printed per-level spans. Compare the hardware path separately against ordinary alpha traversal at identical poses and seeds, including shadow rays from off camera, before enabling any default.

## Vulkan path

[The uploader](../../../src/accel/opacity.rs) creates the four-state map only for eligible cutouts on supporting hardware. The storage survives with the bottom-level structure. Count each unique mask once when [building the micromap](https://docs.vulkan.org/refpages/latest/refpages/source/VkMicromapBuildInfoEXT.html), and count every original triangle after indirection for the [geometry attachment](https://docs.vulkan.org/refpages/latest/refpages/source/VkAccelerationStructureTrianglesOpacityMicromapEXT.html). Synchronize the uploads, [map build](https://docs.vulkan.org/refpages/latest/refpages/source/vkCmdBuildMicromapsEXT.html) and BLAS build. The indices, map and UVs stay immutable through wind refits. No shading or alpha tests change on the ambiguous triangles. All camera, visibility and indirect rays traverse the same geometry.

[The hardware test](../../../tools/check_micromap.py) covers 120 frames each of the backlit crown, the front walk and the combined room. On the RTX 5080 with driver 616.64 and synchronization validation, levels 5 and 6 matched the shader-only control byte for byte in all three films (v39). The comparison includes raw RGB and second moment, filtered values and age, motion and primary hit records, geometry, display and ray counts. The tree used 651,760 bytes for the remap plus GPU micromap at level 5, 664,816 bytes at level 6. These figures exclude the BLAS. The two small films are 192 × 108, the combined film is 384 × 240 with 16 primary and 8 second-vertex light proposals. This verifies correctness on those walks. It does not measure interactive frame time.

~~~powershell
python tools/check_micromap.py out/mask-review --exe out/EnglandRPG.exe
~~~

For the [current placement](../grain/seating.md) and the launcher's surface normals, run the following from the repository root after preparation. The original command retains the previous placement. Both commands require a new label or folder when recording. Omit `--exe` to repeat the comparison using the existing films.

~~~powershell
python -B tools/check_micromap.py out/mask-review --tag seated --exe out/EnglandRPG.exe --levels 5 --seat-fruit --leaf-normals surface
~~~

The checker verifies the asset path suffix, leaf response, sampler profile and coverage setting before it compares numbered frame bytes. Paths alone cannot establish asset identity. Keep the scene and maps fixed when testing both paths. Changing the requested scene or leaf normals causes the comparison to fail.

## A covered pixel on a moving blade

The [coverage pass](../../../shaders/coverage.comp) normally traces additional subpixel rays across the backlit crown. A large, solid blade in front of the panel can rule out the panel over the whole pixel. Keep the extra rays on edges, grazing views, mixed masks, nearly degenerate triangles and anywhere the test is inconclusive. On the remaining blades, project the four corners of a slightly expanded pixel onto the current deformed triangle. Check its boundaries and depth relative to the emitter, then bound the full bilinear footprint in UV space. A summed area table counts the texels on the opaque side of the cut. All must agree. This uses the original opacity map and costs 1,052,676 additional bytes for V01 when reconstruction with coverage is enabled. It works independently of the Vulkan extension.

The test can exclude exposed panel area. A nearer leaf could still shade the pixel differently, so this changes the reconstructed estimate. On an RTX 5080 at 1920 × 1080, 120 matched poses, the extra visibility rays changed as follows. The primary, path and shadow workloads stayed fixed. The [counter capture](../motion/performance-method.md) includes instrumentation overhead.

| Route | Earlier rays | With the test | Rays per pixel before → after |
|---|---:|---:|---:|
| Backlit crown | 4,277,491,370 | 2,201,651,799 | 17.19 → 8.85 |
| Combined room | 449,013,391 | 402,460,143 | 1.80 → 1.62 |

Repeat the backlit view at poses 0, 27, 54, 88 and 108 in order. Use surface normals, level 5, one live path, the default four coverage probes, −3.25 EV and an independent 512-path reference at seed 330000. All 10,368,000 raw records, primary guides and hit records matched the earlier build bit for bit. The largest single change to reconstructed luminance reached 13.02% of panel luminance. Mean absolute change per frame ranged from 0.00093% to 0.00152%. Against the reference the number of deviations above 10% of panel luminance fell from 385 to 383, with none over 20% in either build. Five views bound the observed changes only. Grazing, distant and overlapping leaves still need separate checks.
