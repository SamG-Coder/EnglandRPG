# Measuring a moving route

Use [the replay harness](../../../tools/check_performance.py) to compare the same motion, at the same size, on a specified build and driver. Keep the [image tests](measurement.md) alongside these measurements. Lower cost can come from missing rays or geometry.

## Record

Start at the project root with the [prepared build](../../../tools/prepare.ps1) and the GPU free of other tests. These commands benchmark the moving room with the full elder. Generate the [camera route](walk.md) once on the revised board. Use a fresh output folder for each profile.

~~~powershell
python tools/walk_route.py out/walk/seat-600.json --scene out/seated/grain.json --frames 600
python tools/check_performance.py out/seated/grain.json out/perf/combined --exe out/EnglandRPG.exe --elder fixtures/elder/V01.treegen --micromap 5 --route out/walk/seat-600.json --temporal -- --leaf-normals surface --nee 16 --bounce-nee 8 --exposure 1.65 --reinhard
python tools/check_performance.py out/seated/grain.json out/perf/raw --exe out/EnglandRPG.exe --elder fixtures/elder/V01.treegen --micromap 5 --route out/walk/seat-600.json --raw -- --leaf-normals surface --nee 16 --bounce-nee 8 --exposure 1.65 --reinhard
~~~

- Each invocation launches three fresh timing processes, then one matched counter process. The defaults follow the [plan](../../production/plan.md) with 60 warm frames at the first pose, a history reset, 600 measured steps at 1920 × 1080 and one jittered primary per pixel. On the live guided route with 16 and eight connections, four continuations share the initial intersection on bark and two on blades. Each takes a share of the first two light budgets. The raw offline comparison samples a single path. Inspect `tree_sampling` and actual query counts before comparing trace times. The renderer still performs its normal display encoding. The counter readbacks run separately.
- By default the scene follows its linear phase sweep. Add `--route FILE` before `--` to use the steps in a JSON array. Its length sets the measured frame count. An explicit `--frames N` must agree. Smaller `--width`, `--height`, `--frames` and `--warmup` values help check the harness and cannot establish the 1080p budget.
- `--temporal` enables the live reconstruction and is the default. `--raw` omits temporal buffers, reconstruction and coverage probes. The two modes can have different sampling sequences. Viewing the raw signal in a temporal run still pays the cost of the reconstruction.
- Set `--micromap N` before `--` to require the effective four-state opacity level in the report. Use 0 for the disabled control. Put renderer settings such as the adapter, seed, lighting samples or `--rebuild` after `--`. Do Vulkan validation in a separate run.

## Recompute

~~~powershell
python tools/check_performance.py --grade out/perf/combined
python tools/check_performance.py --grade out/perf/combined --json
~~~

Retain the directory with its four native reports and `manifest.json`. The manifest records the exact commands and SHA-256 digests for the executable, scene payloads, optional route and elder, and reports. The original recording checks input digests after each run. Offline grading verifies the report digests and recomputes results from the frame arrays, independent of the saved `summary.json`. It needs neither the engine nor the original input files. A disagreement in poses, settings, build inputs during capture, driver, acceleration updates or last-frame query counts demands investigation.

## Read the results

In a temporal counter replay, `filter_order` names the entries of each frame's `filter_ms`. The profiler places a GPU timestamp after each dispatched reconstruction pass. A disabled pass contributes zero. The checker verifies the sum against the reconstruction interval and reports `instrumented_filter_ms` separately. These extra timestamps can affect scheduling. Use the three ordinary timing replays for budget decisions. Older reports without this breakdown remain readable.

`runs` contains each repetition. `pooled` combines the frame values from all three timing runs using nearest-rank percentiles. Inspect the worst run too. Stage percentiles may occur on different frames. Compare total GPU time directly with 16.7 ms and 33.3 ms. The miss counts use strict greater-than. Host time through the fence can overlap device work. The reported active estimate subtracts the explicit wait.

`rays_per_pixel` counts queries in the instrumented replay. Each category includes a mean over all pixels and frames, plus percentiles of the per-frame average. `operations_per_route` counts post-upload BLAS and TLAS operations for one traversal. Initial setup, upload and builds are separate. Renderer setup starts after device creation. It excludes loading the scene from disk.

The minimum driver headroom is the lowest available fraction across reported device-local heaps at the end of the timing runs. A missing or zero budget gives an unknown fraction. The engine buffer peak may include build scratch and the final verification readback. These observations cannot establish continuous compliance with the 20% reserve. This test measures headless rendering. Use the [Windows presentation check](measurement.md#timing-and-ray-workload) separately for swapchain, input and present costs.
