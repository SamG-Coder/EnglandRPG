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

## Live walk and fight

The replays above render without a window. [The live benchmark](../../../tools/bench.py) times the loop that a player runs, in a hidden window at 2560 × 1440 with DLSS Quality and Preset M. It covers the Village on foot, the Village with one man, the fight in the Village and the fight in the showroom. Run it from a checkout with the prepared scenes and residents, or name one with `--project`.

~~~powershell
python tools/bench.py out/bench/plain out/EnglandRPG.exe
python tools/bench.py out/bench/neural out/EnglandRPG.exe --neural
python tools/bench.py out/bench/change out/before.exe out/after.exe --cases fight --quick
python tools/bench.py out/bench/same out/before.exe out/after.exe --pictures 30
python tools/bench.py --table out/bench/plain
~~~

- The scene clock advances exactly one sixtieth of a second per drawn frame and a script holds the controls, so each build draws the same moments. After 60 warm frames, each round of 360 frames starts at home with fresh history. Three plain runs of two rounds give the figures. A fourth run with `--passes` splits the graphics time and is kept out of the frame figures. Passes that normally share the card take turns in it. Several builds take turns, run by run.
- `Frame` is the whole time from one picture to the next. The CPU sections add up to it, including the wait for the card. `CPU` is that total without the wait. The card already works during part of it when an actor moves, so `GPU` and `CPU` can add up to more than `Frame`. `Late wake` is the time between the card finishing and the loop noticing, because the loop checks at intervals. `60 at p95` compares the frame figure with 16.7 ms.
- Reflex, VSync and Frame Generation stay off, so every figure counts a rendered picture. The hidden window reaches no screen. Time in the desktop compositor and input latency need a visible run.
- `Card GiB` is the memory the driver has committed for the process at the end of the run.
- `Disturbed` is the share of frames that took a tenth longer than the same frame did in its quickest run. Every run draws the same pictures, so this time went to other programs. `Steady p95` takes the middle run of each frame first. When it falls well below the plain p95, repeat the measurement on a quiet machine instead of quoting either.
- `Others on card` is how much of the card other programs used during the plain runs, by [the counters behind the task manager](../../../tools/card_load.py). The desktop takes two or three per cent. A program that keeps working through every run slows all of them alike, which `Disturbed` cannot show. Discard a table with more than 6% here. `--quiet 60` waits for a quiet card before each run that counts and repeats a disturbed one, until that has taken a minute in all.
- The driver recompiles the tracing shader while it is in use and swaps the result in. NVIDIA describes this for [Direct3D](https://developer.nvidia.com/blog/in-game-gpu-profiling-for-dx12-using-setbackgroundprocessingmode/), and Nsight Graphics [shows it for Vulkan as well](https://developer.nvidia.com/nsight-graphics-2023_4). Vulkan offers no switch for it. On driver 616.64 the first version of a new executable took about half a millisecond longer per frame than its successor. The swap came after some 20 seconds on a quiet machine and after more than two minutes on a busy one. The two also round differently, which changes the noise. Each build therefore draws each case once before anything counts. `--prime N` sets how often. If runs of one build still end on different pictures, prime it more.
- `--quick` takes one run of one round. Use it while working and never as a result. Close other programs that use the card.
- `--pictures N` records a digest of every picture instead of speed and saves each Nth one. The comparison names the first unlike picture after the warm frames and measures the saved ones. Run one build with `--runs 2` to learn how far it repeats itself before reading a difference between two builds.
