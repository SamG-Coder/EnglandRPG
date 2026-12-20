# EnglandRPG reconstruction research

## Village

This branch preserves the full renderer comparison in the [Village build](../../docs/running.md). Use **Esc → Options → Upscaler**, choose a method and press **Apply**. Each change clears history while preserving the camera. The Quality input ratio stays the same.

| Option | Argument | Purpose |
|---|---|---|
| DLSS 4.5 Quality | `--upscaler dlss` | NVIDIA Super Resolution with preset M requested |
| Orthographic · adaptive edges | `--upscaler adaptive` | The Studio4K edge pass from [edges.comp](edges.comp) adapted for the current RGB material interface |
| Orthographic · two layers | `--upscaler orthographic` | The [Village shader](main_ortho.comp) with independent histories on either side of an edge |
| Orthographic + camera detail | `--upscaler camera` | Two layers with the camera trial’s material footprint, primary triangle guide and filter |
| Perspective | `--upscaler perspective` | Additional full paths on selected pixels. High GPU cost. |

The timing replay separates the five denoising stages from `super_resolution` in `filter_ms`. Add the separate display time when comparing methods. The archive measurements below belong to the specific Studio builds and scenes described in each section.

## Archived Studio viewer

Open [Studio4K.cmd](Studio4K.cmd) for **3840 × 2160 fullscreen on key 3**, or [Studio.cmd](Studio.cmd) for the windowed comparison starting on key 1. Both launch the separate research viewer. Leave the helper running until Studio exits. Close EnglandRPG before using this window. The helper checks for an active game, waits for the shared GPU lease and holds it until the child exits. No game defaults, installed launchers, exports or production renderer files are changed. **DLSS 4.5 Quality remains the shipping choice.**

| Key | Window title and behavior |
| --- | --- |
| **1** | DLSS 4.5 Quality. Native NGX Super Resolution with preset M requested. |
| **2** | Perspective tracing + extra paths. Adds 4–256 paths per selected output pixel according to projected footprint. Expensive by design. |
| **3** | Orthographic - adaptive edges - one pass. Uses the same base film, with local orthographic reconstruction and selective visibility and lighting queries. |

Use **M** to toggle moving the jug. Watch the inside of the handle, the highlight and the wall as it becomes visible. **F6** applies a shake and jolt. **U** and **I** switch the panels, **N** toggles fire, **O** switches power and **Space** pauses. **F11** toggles fullscreen. Both keyboard rows work for modes. Switching clears history, so give each method time to settle. The title shows the current method first. Borderless fullscreen also shows a label over the finished image. The startup NGX line describes the initialized Quality feature even when key 3 is selected.

## Camera research checkpoint

Native 4K crops (`out/reconstruction/surface-test.png`) · [Measured controls and per-move results](camera-checkpoint.json) · [Shader recipe](camera_checkpoint.py)

The camera candidate is separate from the current interactive defaults. It tracks two layers at moving boundaries, reevaluates lighting at a visible hit, and uses the primary triangle to integrate a material footprint without a second full path. In the Quality input path the triangle index occupies the auxiliary chart word. The ordinary native coverage path retains its UV chart. The primary input, texture conversion and three 9-tap lighting filters are identical across both methods in this test.

The first screening replay uses four 40-frame segments with fixed scene state, a 2560 × 1440 one-sample input, and 3840 × 2160 output. It retains three adjacent frames per move for comparison to independent 256-sample linear films. [Camera masks](camera_masks.py) trace the rest-pose room in Embree. A geometry edge is a change in part or a depth step over 1.8%, dilated by one pixel. [Scoring](camera_score.py) measures changes in signed luma error after mapping the same visible point to the preceding pose. A bilinear tap must belong to the same part and agree within 1.2% of projected camera depth. At least half the footprint must be valid. Separate measures cover new visibility and reference contrast. Errors use 0–255 display codes.

| Short screening result | 1 DLSS 4.5 Quality | 3 Camera trial |
| --- | ---: | ---: |
| Tracked edge flicker | 2.508 | 2.381 |
| Tracked high-contrast flicker | 3.098 | 3.028 |
| Geometry edge MAE | 5.031 | 5.004 |
| Full-frame luma MAE | 2.496 | 2.480 |
| Unwarped luma temporal MAE | 2.524 | 2.554 |
| Revealed background MAE | 9.568 | 9.574 |
| Whole GPU frame median, ms | 18.543 | 19.020 |
| Whole GPU frame p95, ms | 19.339 | 19.794 |

The camera trial still costs more in this run and loses on screen-space temporal error. The timing excludes eight warm-up frames per segment, capture and presentation. These 12 scored poses are a tuning set. They share some viewpoints across moves. Testing more cameras, other materials and the interactive viewer remains necessary before selecting a default. The older, longer replay below uses the previous research pipeline.

Use the frozen build prerequisites below. On this checkout the following commands reconstruct the checkpoint kernel and run a fresh native comparison. Each capture obtains the shared lease. Use fresh series names for reruns and retain existing reference jobs.

```powershell
python -B research/reconstruction/build.py --studio --edge --linear-table --camera
python -B research/reconstruction/camera_plan.py
foreach ($n in 0..11) {
    if (-not (Test-Path "out/reconstruction/native-camMove2160ref$n/provenance.json")) {
        ./research/reconstruction/capture.ps1 "camMove2160ref$n" -Control -Series native
    }
}
./research/reconstruction/capture.ps1 camMove2160 -Camera -StudioMode 1 -Series checkpoint1
./research/reconstruction/capture.ps1 camMove2160 -Camera -StudioMode 3 -Series checkpoint3
python -B research/reconstruction/camera_masks.py camMove2160 --base checkpoint1
python -B research/reconstruction/camera_score.py camMove2160 checkpoint1 checkpoint3 --base checkpoint1 --name checkpoint
```

The table uses the runtime-loadable test executable from `--studio --tune --profile --camera` and the shorter retained set `camTune2160`. The command above embeds its checked modules and retains all 24 poses. [The trial builder](camera_trials.py) and [filter tests](filter_trials.py) contain additional experiments. Generated binaries, captures, native reference data, Embree caches and shader builds stay under `out/reconstruction`.

## Current 4K result

Full orthographic frame (`out/reconstruction/final3-size2160/00198.png`) · Same frame in DLSS (`out/reconstruction/final1-size2160/00198.png`) · Native crops with residual strips (`out/reconstruction/final3-4k-compare.png`) · [Checked run data](edge-results.json) · Switch log (`out/reconstruction/edge4k-smoke.log`)

The RTX 5080 ran the same 283-frame replay separately on keys 1 and 3 with the same embedded executable, runtime and base trace shader. Both runs used 2560 × 1440 input, one base sample per pixel, seed 1, depth 10, two direct samples, one bounce light sample and exposure 2.3. Key 1 invoked NGX with preset M requested. The camera remained perspective in both. Only key 3 adds the visibility and shadow queries described below. This matches the source resolution and base budget. Total ray counts differ.

| Measurement | 1 DLSS 4.5 Quality | 3 Orthographic |
| --- | ---: | ---: |
| Whole GPU frame median, ms | 19.988 | **17.786** |
| Whole GPU frame p95, ms | 23.568 | **18.927** |
| Whole GPU frame during jug motion, median ms | 20.745 | **17.717** |
| Base trace stage median, ms | 10.599 | 10.499 |
| Moving object MAE | 4.733 | **3.468** |
| Moving object temporal MAE | 4.972 | **3.418** |
| Partial-coverage rim MAE | 11.977 | **6.865** |
| Newly covered luma MAE | 6.444 | **5.328** |
| Newly revealed luma MAE | **3.304** | 3.394 |
| Camera shake MAE | **2.618** | 2.684 |
| Camera, object and light moving together MAE | **2.651** | 2.826 |
| Full-frame MAE | **2.605** | 2.616 |
| Full-frame temporal MAE | **1.781** | 1.843 |

GPU timings exclude the first 24 frames and omit readback, file I/O, desktop composition and the monitor transfer. The 4K viewer renders 3840 × 2160 at a fixed size and uses a filtered Vulkan blit to fit the actual window, verified on a 2560 × 1440 display. Frame-time reciprocals are indicative GPU throughput. Clocks, wait states and scheduling still affect separate runs.

[size_score.py](size_score.py) checks sample budgets, seeds, every pose, scene, lighting, geometry and runtime. The eight exact output frames are 86–87, 197–198, 233–234 and 281–282. Each has a separate full-resolution, unfiltered 256-sample linear film from seed 73001. The scores compare actual Studio RGB output to that reference after the same exposure and filmic curve, in 0–255 code values. Lower is better. Temporal error is the absolute change in signed residual over adjacent frames. The object score uses a separate 4 × 4 Embree visibility test, including the room occluders. The rim has 1–15 covered subpixels. Reveal and cover require 15 or more on one frame and 1 or fewer on the other. The temporal object mask is the union of both poses. These sparse samples leave gaps between the measured events.

The new pass reduced moving-object error by 26.7%, rim error by 42.7% and moving temporal error by 31.3%. The entire frame still loses slightly, particularly during camera shake and concurrent light changes. This result does not earn promotion.

## How the current pass works

[edges.comp](edges.comp) stages one 8 × 8 film tile per output group, including the 3 × 3 neighborhood needed by every lane at Quality scale. [edge_build.py](edge_build.py) takes the engine's existing input preparation for scene-linear radiance, reversed depth and motion. The group projects neighbors parallel to the local camera ray onto a plane, separates surface donors and reprojects warped history with a depth test at divergent velocities. A moving-light estimate rescales local history. For glass in motion the pass limits old color. The flame integrates along the final display ray after recovering the underlying surface. The volume never enters that surface history.

The same dispatch traces up to 16 subpixel visibility samples at moving rigid outlines, four at eligible foliage and ordinary moving boundaries, and a center ray on eligible moving rigid interiors. The coverage directions come from the real camera. Internal orthographic projection supplies the neighborhood weights. A representative opaque hit can reuse filtered bounce light and evaluate up to eight stratified direct samples per panel, including shadow queries. A self-hit can require a retry. These extra tests do not run another full path integrator. A 900p diagnostic of the settings used here averaged 197,311 extra queries on 13,081 active output pixels over eight moving-object frames. The count varies with geometry, coverage and motion. The shader writes history, HDR and encoded display in that dispatch.

[studio.py](studio.py) branches before the normal input dispatch, checks that exactly one reconstruction dispatch ran and returns before NGX. The normal final display dispatch is skipped on key 3. Scene updates, one base path trace and the engine denoiser still run. [fit.rs](fit.rs) handles only window presentation. [edge_check.py](edge_check.py) verifies the embedded shaders with spirv-val, checks 160 dimensions at 129 jitter positions, and checks the 18-frame hidden validation run. Six mode switches and seven HDR-to-display comparisons passed with a maximum discrepancy of one code value before monitor scaling.

## Cost and reusable base optimization

The engine's reconstruction timestamp combines denoising with super resolution. [The instrumented driver](edge_build.py) adds separate timestamps for the filters and selected method. Each profiling replay has six 16-frame stretches covering hold, shake, moving prop, combined motion, shutter and fire. Each resets history once and discards its first six frames. Medians of individual stages need not sum to a median frame.

* Before optimizing the trace, one 4K run measured 11.28 ms for the trace stage, 6.18 ms for reprojection and filtering, and 1.22 ms for orthographic reconstruction. Timing-only diagnostic variants measured 0.96 ms without extra queries, 1.04 ms without history and 1.15 ms without the display write. The variants change compiler behavior and their savings overlap.
* [trace_options.py](trace_options.py) builds a general replacement for trace.spv. Each 8 × 8 workgroup computes the same 256 sRGB byte conversions once in 1 KiB of shared memory before any out-of-bounds return. It preserves alpha, material data, sampled directions, lighting choices, bounces and descriptors. All three modes use that same table in the current viewer. No scene identifier or geometry subset selects a different tracer.
* The 4K timing replay measured 11.16 ms for the original trace and 10.28 ms with the shared table. A second, longer pair with diagnostic readbacks measured 10.97 and 10.80 ms. The size of the improvement varies. Reorganizing material loads made the trace slower. Those changes are excluded.
* [compare_trace.py](compare_trace.py) verified bit-identical raw film, hit and geometry buffers and equal ray counts on eight 4K poses, seven glass poses and eight wind poses. The filtered film showed small floating-point differences in the room. Across 66,355,200 displayed 4K pixels, 27 changed by one code value. Glass and foliage had no display differences. This tests the base optimization with the same orthographic shader on both sides.

## Light reaching the image

[light_check.py](light_check.py) measures 32 × 18 blocks of linear RGB at fixed exposure in separate 1600 × 900 replays. It projects the measured change onto the independent old-to-new light change. Panel references use 1024 samples per pixel. The held flame reference uses 4096. Each full on or off direction has four events, including single-frame reversals. The DLSS control is a separately validated run with the same source settings. Both methods reached 90% on the first rendered event frame in every full switch. The engine invalidates history on a hard emitter switch in both paths. The numbers describe response in rendered frames and exclude input, scanout and display latency.

| First event frame | DLSS 4.5 Quality | Orthographic |
| --- | ---: | ---: |
| Panel turn-on, fraction of reference step | 99.12% | 99.56% |
| Flame turn-on, fraction of reference step | 97.28% | 99.65% |
| Panel and flame turn-off, maximum remaining linear channel | 0.000000119 | 0 |
| Panel on / off, median whole GPU ms | 4.53 / 4.17 | 3.28 / 2.81 |
| Flame on / off, median whole GPU ms | 3.58 / 3.16 | 3.13 / 2.74 |

During continuous motion, the matching preview settings reduced the hearth's temporal error from 0.532 to 0.446 versus DLSS. The shutter still measured 2.622 MAE against 2.363 for DLSS. The moving glass crop measured 1.284 against 1.156. Thorn and oak wind crops improved spatially to 3.925 and 6.806 against 5.543 and 7.557. Both were less stable frame to frame, with temporal error 2.465 and 4.143 against 2.340 and 3.656. These stress comparisons use the retained preview and profiling runs listed in [edge-results.json](edge-results.json). They are separate from the final 4K executable comparison.

## Earlier resolution checks

The original zero-extra-ray orthographic control and DLSS drove the same 283-frame route at each level. These are earlier runs before the shared texture table and adaptive edge work. The 8K control used a separate disposable build with a larger film limit, 5120 × 2880 input and eight independent 128-sample 8K pose references. The current 4K viewer uses the ordinary engine film limit. The 8K work is archived.

| Output | Input | DLSS median ms | Old orthographic median ms |
| --- | --- | ---: | ---: |
| 1280 × 720 | 853 × 480 | 2.645 | 2.289 |
| 1361 × 769 | 907 × 513 | 3.036 | 2.561 |
| 1600 × 900 | 1067 × 600 | 3.930 | 3.608 |
| 1920 × 1080 | 1280 × 720 | 5.390 | 4.890 |
| 2560 × 1440 | 1707 × 960 | 9.452 | 8.577 |
| 3840 × 2160 | 2560 × 1440 | 20.666 | 18.865 |
| 7680 × 4320 | 5120 × 2880 | 82.307 | 75.682 |

Earlier resolution sweep (`out/reconstruction/controls-scores.json`) · 8K controls (`out/reconstruction/controls8k-scores.json`) · 8K test image (`out/reconstruction/first8k-size4320quick/00017.png`)

## Rebuild the current viewer

Use the dependencies described under Reproduce locally. The 21 frozen engine modules are checked against v486. With `--linear-table`, the research viewer embeds a separate interchangeable texture-decoding variant in place of the verified native trace. Omitting that switch keeps the original base tracer.

```powershell
python -B research/reconstruction/plan.py
python -B research/reconstruction/sizes.py
python -B research/reconstruction/build.py --studio --edge --linear-table
python -B research/reconstruction/edge_check.py --kernel-only
./research/reconstruction/studio.ps1 -Smoke -FourK
./research/reconstruction/studio.ps1 -Ortho -FourK -Fullscreen
```

Close the viewer before replaying. Choose a fresh prefix for a new comparison. The following commands use the native 256-sample pose archives and report from the same compiled viewer.

```powershell
./research/reconstruction/size_run.ps1 -Pass Reference -Height 2160
./research/reconstruction/size_run.ps1 -Pass Final -Height 2160 -Prefix repeat4k
python -B research/reconstruction/size_score.py repeat4k1 repeat4k3 --height 2160 --name repeat4k
python -B research/reconstruction/fourk_plate.py --first repeat4k1 --third repeat4k3
foreach ($case in 'pulse','spark') {
    ./research/reconstruction/capture.ps1 $case -Series repeat4k3 -StudioMode 3 -Edge -Metrics
}
python -B research/reconstruction/light_check.py light1 repeat4k3
```

For instrumented comparisons build with `--studio --tune --profile` first. Generate a new preview shader via `edge_build.py NAME` and a general trace via `trace_options.py NAME lut`. Use `capture.ps1 profile2160 -StudioMode 3 -Variant NAME -Series RUN` with and without `-TraceModule`. Use `size2160`, `glass`, `thorn` and `oak` with `-Raw` to verify film and guides. [edge_check.py](edge_check.py) without flags audits the named evidence in this checkout after rebuilding the embedded viewer. Only `--write` refreshes the evidence file.

## Archive of the base-only one-pass experiment

[studio.py](studio.py) generates a disposable Vulkan build in `out/reconstruction/lab`. For key 3 the driver branches before the standard input dispatch, issues one compute dispatch, checks the count and returns before NGX. The renderer skips its separate display dispatch. The engine's original scene update, path trace, denoising and presentation still run.

[orthographic.comp](orthographic.comp) prepares linear radiance, reversed depth and unjittered motion for each 8 × 8 output group in a 10 × 10 shared tile. The group loads the halo before a barrier, including partial groups. Shader input preparation comes from the engine's own sr_input code. Each output sample projects its neighbors parallel to the local viewing direction onto a plane, weights coverage by relative depth, selects nearby foreground motion at moving contours and reduces history support at divergent velocities or lighting changes. It writes history, HDR and encoded display output together. The visible camera stays in perspective.

The base film carries the engine's per-hit camera, object and foliage motion. Its polished mirror path uses virtual motion. Rough reflection, glass, emissive fire and multiple overlapping surfaces can each require more than one motion vector per pixel. Key 3 still uses one. Foreground velocity can contaminate newly visible background and other close silhouettes. No scene names, coordinates or test times select areas in this shader.

### Base-only motion evidence

[Native data and per-frame errors](motion-results.json) · Matched crops (`out/reconstruction/fused-compare.png`) · Full key 3 frame (`out/reconstruction/fused3-focus/00198.png`) · Vulkan switch test (`out/reconstruction/motion-smoke.log`)

The native RTX 5080 replay drove all 250 frames. GPU timings discard the first 24. The table uses the **whole GPU frame** in milliseconds and compares actual 8-bit Studio output to an independently traced 1024 spp linear reference with the same filmic transform and exposure. Lower is better. The retained adjacent pairs were 197–198, 209–210, 233–234 and 248–249. Frame numbers are zero-based.

| Method | Median ms | p95 ms | Frame MAE | Moving region MAE | Moving temporal MAE | Revealed luma MAE | Covered luma MAE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 DLSS 4.5 Quality | 3.902 | 4.376 | 2.767 | 5.938 | 5.778 | 4.997 | 7.741 |
| 2 Extra perspective | 27.073 | 28.630 | 2.586 | 1.668 | 2.437 | 1.036 | 2.770 |
| 3 Orthographic, one pass | 3.574 | 4.105 | 2.665 | 6.972 | 7.035 | 7.577 | 9.536 |

These are deterministic separate runs of the same executable. [base_check.py](base_check.py) verifies the run arguments, GPU, driver, NGX runtime, frame settings, camera axes, poses, light and fill. The DLSS PNGs also matched the synchronized harness exactly. All modes used 1067 × 600 at one base sample per pixel, seed 1, depth 10, two direct samples and one bounce light sample for 1600 × 900 output. Only 1 and 3 have equal transport budgets. Timings vary with clock and scheduling. Small differences in a single run do not establish a speed advantage.

The motion mask comes from the independent extra-ray study and only affects scoring. Temporal MAE measures the change in signed error against consecutive reference frames, over the union of both masks. Reveal and cover use independent 4 × 4 visibility tests with at least 15 of 16 samples on one side and at most one on the other. The one-pass version scores better across the entire frame than DLSS in this subset, but it loses on the moving pixels. The [earlier two-dispatch version](base-results.json) took 3.246 ms, had moving temporal error 7.092, reveal error 7.235 and cover error 10.141. Fusion improved cover and slightly reduced temporal error here, with higher cost and worse reveal error.

The hidden 18-frame Vulkan test exercised six switches and seven HDR-to-presentation checks with at most one code of error. [motion_check.py](motion_check.py) validates the embedded SPIR-V, rejects ray instructions and checks shared-memory coordinates. A resize test exposed a missing neighbor when a final group contained only one output pixel. Clamping the group's initial center fixes it. CPU tests cover 77 extents at 65 jitter positions and show equivalent film coordinates for all 250 recorded 1600 × 900 poses. The rebuilt shader passed SPIR-V validation. All 24 retained PNGs were byte-identical to the corresponding controls from before this resize fix.

### Base-only movement and lighting stress tests

The final one-pass binary completed 1,689 GPU frames over eight replays, including the 250 above. The 124 retained outputs include repeated poses. The additional seven replays use actual DLSS presentation images from the earlier synchronized harness with the same inputs. [The stress section of motion-results.json](motion-results.json) records the matching settings, captures and scores. These are display errors in 0–255 code units.

| Test | DLSS | One pass |
| --- | ---: | ---: |
| Room MAE, 55 frames | 2.490 | 2.629 |
| Stationary room temporal MAE | 0.184 | 0.149 |
| Shake temporal MAE, four consecutive frames | 3.856 | 4.252 |
| Jolt temporal MAE | 4.445 | 4.857 |
| Combined motion and lighting MAE | 3.005 | 3.739 |
| Rapid panel switching temporal MAE | 4.395 | 4.251 |
| First relit fire MAE | 1.545 | 1.493 |
| Moving glass slab crop MAE | 1.062 | 2.004 |
| Thorn wind crop MAE | 5.543 | 7.494 |
| Oak wind crop MAE | 7.557 | 10.558 |

Both methods reached code zero on all sampled dark panel and fire frames. Both restored the image on the first sampled relit frames. Sparse frames cannot establish fade-free recovery under every condition. Dark-to-lit recovery looks promising, but the shader still trails DLSS on camera jolt, moving surfaces, visibility changes, glass and foliage. The most useful next experiment is testing separate foreground and background history weights within the same dispatch.

## Why the original orthographic version took 29.48 ms

[Earlier tracing experiment](studio-results.json) · Original comparison and residuals (`out/reconstruction/ortho-focus.png`)

That experiment kept the full base trace and added a local 32 × 32 parallel camera for selected regions. A projected sample could be refocused, checked by a perspective visibility ray and continued with the engine integrator. The instrumented ablation selected a mean of 14,330 pixels and attempted 256 strata per selected pixel, about 3.67 million extra path samples. Parallel acceptance was 97.2%. The earlier interactive runs cost 4.06 ms for DLSS, 26.91 ms for perspective and 29.48 ms for parallel tracing. Extra paths improved the selected area substantially. Ordinary extra perspective paths were a little more accurate and faster than the parallel variant. The expensive parallel method remains in [focus.glsl](focus.glsl) for offline study only.

## Other matched experiments

[measurements.csv](measurements.csv) contains native same-frame tests. The instrumented build gives three independent original methods and actual NGX the same input images and frame history schedule. Spatial uses a bounded cubic filter. Gather accumulates jittered samples with surface and depth checks. Resolve uses motion spread, material response, local radiance bounds and history confidence. They share no output history with each other. The scorer reads linear RGBA16F before display, checks NGX against the actual PNG within one code, and compares to full-resolution independent reference films. These floating-point measurements differ slightly from the quantized Studio scores. Timings here are individual passes inside an instrumented frame and can depend on execution order.

| Sequence and metric | DLSS | Spatial | Gather | Resolve revision 2 |
| --- | ---: | ---: | ---: | ---: |
| Room, 55 retained of 600, display MAE | 2.468 | 3.244 | 2.873 | 2.653 |
| Room, linear RGB MAE | .002053 | .002564 | .002365 | .002161 |
| Room, gradient error | 2.141 | 2.985 | 2.558 | 2.242 |
| Room, temporal MAE | 1.208 | 3.488 | 1.533 | 1.239 |
| Shake, four consecutive frames | 3.174 | 4.010 | 3.723 | 3.314 |
| Rapid panel switching, 18 frames | 3.340 | 3.509 | 3.349 | 3.336 |
| Rapid panel switching, temporal MAE | 4.375 | 4.736 | 4.295 | 4.226 |
| First relit fire frames | 1.523 | 1.518 | 1.459 | 1.454 |
| Transmissive slab crop | 1.114 | 1.075 | 1.116 | 1.601 |
| Thorn wind crop | 5.482 | 8.720 | 8.579 | 7.551 |
| Oak wind crop | 7.508 | 10.344 | 11.524 | 11.306 |

Room (`out/reconstruction/second-room.png`) · Shake (`out/reconstruction/second-check.png`) · Panels (`out/reconstruction/second-panels.png`) · Fire (`out/reconstruction/second-embers.png`) · Glass (`out/reconstruction/second-glass.png`) · Thorn (`out/reconstruction/second-thorn.png`) · Oak (`out/reconstruction/second-oak.png`). Each sheet shows native crops with a 6× absolute residual strip. The table describes the independent reconstruction studies. The [older base-only orthographic results](base-results.json) include the same stress cases.

The earlier base-only Studio output and NGX both reached black on all sampled off frames and recovered on the first sampled relit frame. Combined light and shutter motion still showed lag. Resolve revision 3 reduced combined MAE from 3.985 to 3.334 and shutter MAE from 3.220 to 2.655. NGX measured 2.991 and 2.345. Independent references use 1024 spp for the room and panels, 4096 for held fire, 256 for shake and glass, and two independent 64 spp films for each wind pose. Glass uses 512 × 288 to 768 × 432. Foliage references remain noisy. A sparse selection of frames cannot rule out flicker or a fade between samples.

## Reproduce locally

Use PowerShell 7 from the checkout root. The local build needs an installed NGX SDK in DLSS_SDK, the Vulkan SDK and tools, Rust with MSVC and cached Cargo dependencies, Python with NumPy and Pillow, the local Embree library used by tools/studio, and the existing scene and film archives. Paths in the scripts point into this checkout. Use the wrappers for all GPU runs. They hold an exclusive handle to out/renderer-gpu.lock, check for EnglandRPG and release the handle after the child exits.

```powershell
python -B research/reconstruction/plan.py
python -B research/reconstruction/build.py --studio
python -B research/reconstruction/motion_check.py --kernel-only
./research/reconstruction/studio.ps1 -Original -Smoke
./research/reconstruction/studio.ps1 -Original -Ortho
```

With a full clone, `python -B research/reconstruction/build.py --check-archive` restores the 101 source files from recorded Git revisions and [the control patch](v486.patch), then checks 21 original SPIR-V hashes. It requires Python, glslc and spirv-val. For a different shader compiler use `--local-reference` with the desired build to verify against a separately compiled local control. Use `--prime` for an uninstrumented archive-control.exe. The historical `-Control` capture below requires the exact archived v486.exe and verifies its whole-file hash. The [archive report](studio-results.json) records snapshot and executable hashes. Four control frames matched v486 exactly. All 50 common support frames matched. Earlier panel and ember archives only matched 11/32 and 3/10. Use the same-run NGX output for those tests.

For a fresh replay choose unused series names. This checkout already has the orthographic ablation masks in out/reconstruction/ortho-focus. The score script also needs those masks and the independent reference archive.

```powershell
foreach ($key in 1,2,3) {
    ./research/reconstruction/capture.ps1 focus -Series "repeat$key" -StudioMode $key
}
python -B research/reconstruction/motion_check.py --series repeat
foreach ($case in 'check','room','glass','panels','embers','thorn','oak') {
    ./research/reconstruction/capture.ps1 $case -Series repeat3 -StudioMode 3
}
python -B research/reconstruction/motion_check.py --series repeat --stress
```

To regenerate the synchronized controls and masks in an empty research output tree, run plan.py first. The default build instruments the comparison. The optional --first and --response build earlier Resolve or the reactive version. The following uses the existing archives under out/holding/look, the frozen v486 release and the generated jobs. The full suite writes large intermediate films. Keep it separate from production assets.

```powershell
python -B research/reconstruction/build.py
./research/reconstruction/capture.ps1 quick -Series frozen -Control -Validate
foreach ($case in 'checkRef','glassRef') {
    ./research/reconstruction/capture.ps1 $case -Series first
}
foreach ($case in 'quick','room','check','panels','embers','glass','thorn','oak') {
    ./research/reconstruction/capture.ps1 $case -Series second
}
python -B research/reconstruction/score.py second room check panels embers thorn oak glass quick
python -B research/reconstruction/plates.py second room check panels embers thorn oak glass
python -B research/reconstruction/build.py --focus
./research/reconstruction/capture.ps1 focus -Series ortho
python -B research/reconstruction/score_focus.py ortho
```

See [films.py](films.py) for linear reference and camera checks, [score.py](score.py) for residual definitions and [plan.py](plan.py) for exact frame lists. [evidence.py](evidence.py), [base_check.py](base_check.py) and [studio_check.py](studio_check.py) also retain the historical comparison workflows and expect the corresponding earlier captures and executables.
