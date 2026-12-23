# Diffuse room review · 19 December 2026

**Result.** The native integrator passed the defined diffuse-room checks on the RTX 5080. The very bright panel dominates the full-frame norm. Excluding it is essential. This test says little about a wet road, a face, a swaying tree or an open world.

| Direct only, 256 spp | Native multi-bounce, 2,048 spp | Cycles, 4,096 spp |
|---|---|---|
| ![Unlit front of short box](direct.png) | ![Reflected light colours the short box](native.png) | ![Independent Cycles reference](../../../fixtures/room/cycles.png) |

The short block’s front, the green-facing narrow side of the tall block and the ceiling are revealing. With only a direct sample the first and last are black. With bounces, the ceiling picks up opposite wall colours and there is light reflected from the ground at the foot of the short block. I inspected all three images and the lower-sample controls. The native image retains fine noise on indirect surfaces. The comparison is against scene-linear values before display transform. Neither display image is a calibrated light measurement.

## Reproduce

Use Rust 1.95, Vulkan SDK with glslc, spirv-opt and spirv-val on PATH, Vulkan 1.2 plus KHR ray query, a compatible driver, Python 3.12 with NumPy and the installed Khronos validation layer. The viewer and capture command share the same compute shader. Example in PowerShell from the project root, using a build directory on a drive with space.

~~~powershell
$env:CARGO_TARGET_DIR = Join-Path $env:LOCALAPPDATA 'EnglandRPG\target'
$work = Join-Path $env:LOCALAPPDATA 'EnglandRPG\review'
cargo build --release --locked
$exe = Join-Path $env:CARGO_TARGET_DIR 'release\englandrpg.exe'
& $exe fixtures/room/room.json --view --filter
& $exe fixtures/room/room.json --smoke-frames 8 --validate --width 480
python tools/check_room.py $exe $work
~~~

Use `--adapter AMD` or another unique adapter substring to select a second device. `--output` takes a stem in a disposable capture directory. Existing captures of that name can be overwritten. PFM rows are bottom first, floats little-endian. PNG uses the sRGB transfer with hard display clipping at 1 unless `--reinhard` is active. Exposure is in stops. Both adjustments and `--filter` affect only display. The visible window uses the actual drawable pixel count. Movement resets a fixed-view running mean. The mouse and keys offer a free inspection camera, with no character or collision. An invisible swapchain test presented eight frames, changed direction before frame three and read six accumulated samples at the end. That exercises presentation and reset, with no claim about input feel.

Build the independent reference in a fresh directory with [bench.py](../../../tools/blender/bench.py). The local executable is BlenderCLI 5.4.0 Alpha. Use `--cpu` if OptiX is unavailable. The [editable fixture](../../../fixtures/room/room.blend) is saved before reference render configuration. Use the script for the exact settings.

~~~powershell
& D:\BlenderCLR\install\blender.exe tools/blender/bench.py $work --tag regenerated --size 384 --samples 4096 --seed 37
& D:\BlenderCLR\install\blender.exe open "$work\regenerated.blend" validate
~~~

OptiX was used only inside Blender for reference. 16-bounce Cycles limits, no clamping, adaptive sampling or denoising, unit box filter, camera at (0,−3.15,1) facing north, horizontal 36°, 2 m room and 0.62 × 0.49 m emitter at z 1.99. Vertex colours are linear. Material is Lambert in both. The 36 triangles and one rectangle are controlled equipment. The separate PFM reference is pinned by digest. A Blender thumbnail cache write outside the project failed during the sandboxed save. The blend itself reopened with eight meshes, 40 source vertices and 18 faces.

## Error and controls

[Full check data](comparison.json) include region means, sample settings, rays and timings. Relative L2 = square root of total squared linear RGB difference divided by total squared reference RGB, with the ratio inside the square root. The second mask retains pixels with all reference channels below 1. This also removes some mixed edges. Inspect these separately.

| Native run | All pixels | Below 1 mask |
|---|---:|---:|
| Direct, depth 1, 256 spp | 4.622% | 40.988% |
| Depth 20, 16 spp | 3.751% | 16.701% |
| Depth 20, 256 spp | 0.990% | 4.215% |
| Depth 20, 2,048 spp | 0.358% | 1.624% |
| Depth 24, independent seed, 4,096 spp | 0.256% | 1.271% |

The largest absolute mean luminance delta across seven measured patches was about 0.060% at 2,048 spp. The initial patch check was exploratory. Coordinates are now fixed in the regression. The deeper repeat changed no patch by more than 0.062%. With the source off every channel was zero. The occluded patch had zero direct lighting. A four-sample dispatch and four one-sample dispatches agreed within numerical tolerance. The filter left PFM bytes unchanged. The AMD Radeon integrated device (26.3.1) ran the validation-enabled 256 spp control, depth 16, two paths per dispatch. Relative L2 was 0.990% overall and 4.214% under the mask. No Vulkan validation errors were reported.

**Error corrected.** An early Cycles comparison disagreed badly on the shadowed face. An outside pixel read 0.05 because the active background node overrode the world's fallback black colour. Setting the node itself to zero removed the discrepancy. The regression now checks the background. No exposure matching or fitted scalar.

| Raw 16 spp | Initial spatial filter | Revised coverage test |
|---|---|---|
| ![Noisy control](raw.png) | ![Uneven illuminated border](filter-before.png) | ![Improved panel outline](filtered.png) |

The first filter spread bright coverage into adjacent ceiling pixels. It used only the last sample’s geometry. Flagging pixels that straddle surfaces and excluding them from the kernel restored the light outline. Fine boundary noise remains and the flat patches look blotchy. The 5 × 5 filter is for inspection. It does not solve motion, ghosting, variance-aware filtering or temporal disocclusion.

## Timing envelope

[Three logs and the independent device control](timings.json). RTX 5080, 616.64, 1 ns timestamp period. Release build. Three runs of 600 serial, headless compute dispatches, after 60 discarded warmups each. Native 1920 × 1080, horizontal FOV unchanged so the square framing is cropped vertically, one path per pixel per dispatch, 12 surface visits maximum, roulette after four. Each frame resolves a progressively accumulated image. No validation during these timings, denoising, upscaling, game work, presentation or frame generation. GPU intervals are timestamp deltas at command boundaries. Host time includes command recording, submission, a fence wait and reading timestamps.

| Run | Trace p50 / p95 ms | Resolve p95 ms | Host p95 ms |
|---|---:|---:|---:|
| 1 | 0.743 / 0.755 | 0.027 | 0.992 |
| 2 | 0.744 / 0.755 | 0.027 | 1.003 |
| 3 | 0.744 / 0.756 | 0.027 | 1.000 |

Per run 4,331,487,737 path segments and 2,847,439,251 shadow rays. In run one GPU BLAS build took 0.081 ms and TLAS 0.023 ms. Buffer allocations at rest were 124,428,752 bytes, peaking at 182,489,552 during capture. Device-local heap usage estimate was 216,379,392 bytes after capture. These quantities overlap. Full process working set, resource streaming and deformation costs are unmeasured here. On AMD, two 384 × 384 samples per validated dispatch took a median 12.75 ms trace. Do not extrapolate either device's room performance to a game budget.

## Boundaries

One BLAS, one identity instance and one emitting rectangle. No sun, sky, participating media or glass yet. Constant ray offset, synchronous fence, dedicated allocations, simple random sampling and a finite depth cap. No dynamic refit. Only diffuse transport is quantitatively qualified here. A true moving scene must test different classes of error. **Keep phase 2 open.**
