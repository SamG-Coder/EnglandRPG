# Walking measurement

A [replay](../../../src/replay.rs) holds the same shutter, camera, emitter, wind and lens in both streams at each step. Each passes through the same renderer as the Windows viewer. The unfiltered replay holds one estimate per pixel for every distinct frame, even at a stop. A separate reference run accumulates many paths **at that instant**. Keep non-overlapping random subsequences. The reference uses independent jitter per pixel. A moving reconstruction uses one known subpixel offset over the frame. Both integrate a box footprint.

A version 1 report lists the exact steps, camera basis, panel and timing. Each numbered file is top down, little endian, width W and height H. The first WH float4 values are scene-linear RGB and second luminance moment. A reference file ends here. An analysis file continues with three more contiguous WH groups and the display.

| Group | Values |
|---|---|
| Reconstruction | Linear RGB and effective history length. This length is unrelated to the measured age of a reveal. |
| Primary guide | Four unsigned words. A packed pair of half-float offsets in pixels from this sample to the previous sample grid, expected previous range as float bits, instance + 1 with type bits, packed roughness and glossy weight. |
| Geometry | Three components of world shading normal and distance from the pinhole in metres. |
| Display | Four 8-bit RGBA channels per pixel after exposure, selected curve and sRGB transfer. |

The [checker](../../../tools/check_motion.py) refuses mismatched poses, lens, sample ranges, depth, exposure or dimensions. In the spatial ablation it also requires byte-equivalent raw and geometric observations. Spatial mode uses the reconstruction passes with the preceding frame unavailable. Metrics use linear values before display.

* Frame and centre are aggregate RGB relative L2, centre spans the middle half of each dimension. Shaded pixels require a surface hit outside the light and max reference channel below 1. Interior pixels additionally require their four direct neighbours to meet the shade test and hit the same part. This excludes the boundary at an opening where a tiny fraction of a visible emitter can dominate radiance. Report all masks separately.
* For each current hit project the same surface point into the old camera. Compare to the preceding actual nearest sample. A different part at least 20 mm in front marks age 0. Follow surviving observations of this part to age 8 with tolerance 20 mm plus 1% range. A cut restarts the measurement. This proxy can miss a self-occlusion, and very thin geometry can alias. Neither a history rejection nor a cut counts as a reveal.
* Sum absolute luminance discrepancies divided by the sum of reference luminances floored at 0.01 for the dark tail. Bias uses signed differences. The floor is scene-linear, unchanged between trials. Flicker measures the same error difference between linked interior observations after subtracting the corresponding reference change. Nearest-sample correspondence is approximate on a subpixel edge. The reference itself has finite variance.

## Initial result on 19 December

One path/pixel, cap 12, 120 steps, RTX 5080 with synchronization validation, raw seeds starting at 1. The light is sampled uniformly on its surface. The simple test uses the first temporal revision b5d0ec4, the second includes the reflected-motion change 48f5460. These are deliberately small matched sequences for error analysis. Never infer 1080p speed from these runs.

| Run | Full L2 | Centre L2 | Shaded L2 | Interior flicker | Interior abs. at reveal + 4 |
|---|---:|---:|---:|---:|---:|
| Slit raw | 10.89% | 9.21% | 90.40% | 99.39% | 66.66% |
| Slit spatial | 9.90% | 9.12% | 21.71% | 15.84% | 13.06% |
| Slit temporal | 9.88% | 9.11% | 19.48% | 4.95% | 7.09% |
| Opening raw | 12.40% | 11.64% | 224.27% | 167.52% | 149.68% |
| Opening spatial | 12.05% | 11.45% | 75.24% | 37.55% | 37.06% |
| Opening temporal | 12.04% | 11.43% | 61.17% | 11.31% | **19.73%** |

Slit, 384 × 256, 1,024 spp reference seed 30000. The rod is present on every row of every primary guide. There are 99,242 interior observations at age four. Widening the mask to all 106,825 shaded samples gives 10.00% absolute error. Bright source samples alone give 0.35%.

Opening, 384 × 240, 4,096 spp reference seed 60000, +0.65 EV for display. 61,961 interior observations at age four. 73,765 shaded samples give **25.57%** error. The 15,090 direct source hits give 0.82%. The full mask gives 1.21% because of that bright source. This is a failure on the actual furnishing. There are mottled plaster, dark timber edges and a noisy coating. Next isolate sampling variance, change detection and silhouette coverage.

## Timing and ray workload

Use a fresh output directory per recording. A `--record timing` replay records the cost of the renderer through its fence, before optional frame copies. It checks the last raw film and counts the last frame's rays. Match it to a separate `--record counters` replay for **all** frame counts. The [reduction](../../../shaders/counters.comp) reuses the disposable display buffer after rendering and reads four integers per 32 × 32 tile. Paths are limited to eight per pixel for this inspection. The display, submits and stalls of that extra pass do not belong in a timing run. The local comparison against full readback matched all 33 frames at 269 × 151 across glass, slit and the room with the elder. Border cases include 1 × 4 and 16 × 33.

`stage_order` labels the arrays of milliseconds. The first six fields retain their previous order. The GPU total sums update, tracing, reconstruction and display. The host total spans extraction through the end of the render call. It contains the explicit wait and may overlap device work. Extracting the prescribed pose, submitting, waiting for the fence and the remaining host time are reported separately. The residual includes command recording, timestamp reads and driver work. The active estimate is wall time excluding that fence wait. The `updates` pair counts recorded bottom and top builds after upload. The `rebuild` flag distinguishes builds from refits. Only the initial GPU upload and acceleration structure work is in `as`.

The hidden Windows swapchain test `./Walk.cmd --smoke-frames 780 --warmup 60` uses the same `--play` entry point as an ordinary launch. The printed `WSI` statistics exclude the first 60 frames. The remaining 720 frames span one full circuit at a fixed 60 Hz simulation clock. The separate 600-frame render timing replay has a different sample count and no presentation. Its input sequence exercises takeover, flight, returning to ground, recreation and reset during warmup. CPU intervals include acquire, simulation, extraction, input, record/other, submit, fence and the present call. GPU display includes the transfer into the swapchain. These values measure one FIFO presentation path in a hidden window. They exclude any subsequent scan-out, OS scheduling of visible frames and input-to-photon latency.

The [live pacing check](pacing.md) exercises the interactive submit and event loop with a real elapsed clock. Its separate `LIVE_WSI` record covers the render queue, presentation and retirement during a hidden run. Keep the fixed-step `WSI` results separate when comparing frame intervals.
