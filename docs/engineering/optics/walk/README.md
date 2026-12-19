# What happens to glass and reflections while walking?

19 December 2026 · [Phase 2B plan](../../../production/plan.md) · [Frozen views and Blender Cycles](../README.md) · [Earlier moving flag](../reflection.md)

Moving the eye exposed two defects the fixed-eye test had missed. The clear sphere lost nine of 164 measured stripe edges and mixed colours across the others. The prism sometimes went dark where the next glass surface was only a few micrometres away. In the latest recorded build, **v35**, all four sphere runs retained every measured edge. The prism had no remaining severe dark errors on the tested path. The sphere still looks softer than the reference. Its median luminance bias ranges from −2.69% to −3.23% across the four runs.

Each of five routes has 128 frames. The reference is a separate native render at every camera and object pose. The earlier Cycles comparisons cover selected frozen views. These additional walks test the native reconstruction against its own high-sample transport. The analytic projections below also check what should be visible. They leave wider scene coverage, further hardware, frame time and final visual assessment open.

## Clear sphere

[Watch the 128-frame comparison](glass-v35.mp4) · [All trials](sphere.json) · [Per-frame measurements](glass-v35.csv)

The columns below show the original reconstruction, v35 and the 1,024-sample reference. Rows 31 and 55 look through opposite sides of the sphere. Row 96 jumps the eye 55 cm without cutting history. Row 100 holds that pose four frames later. Look for the brass stripe on the leftward sweep, the black stripe on the return and the bright rectangular reflections.

![Frames 31, 55, 96 and 100 through the clear sphere. Early reconstruction at left, v35 at centre and reference at right.](glass-v35.png)

All rows in this table use live seed 1 and the same reference. Each error is relative to the matched reference. The RGB column is the median relative L2 across the entire projected sphere. The change column measures frame-to-frame variation of the luminance error. The edge column gives the worst offset in pixels among found profiles. Contrast is the median dark-to-light amplitude as a percentage of the reference. Dark counts individual samples of a pixel over time with reference luminance above .15 and reconstructed luminance below .01.

| Trial | RGB | Change | Edge | Misses | Contrast | Dark | Jump +4 |
|---|---:|---:|---:|---:|---:|---:|---:|
| lift20 · earlier reconstruction | 41.66% | 19.21% | 3.952 | 9 | 48.72% | 1 | 28.67% |
| glass23 · split emitter paths | 19.00% | 16.45% | .263 | 0 | 97.28% | 51 | 12.60% |
| v28 · revised rim and internal reflections | 17.85% | 15.51% | .260 | 0 | 96.83% | 0 | 13.24% |
| v31 · shorter ray offsets and subpixel integration | 16.15% | 9.30% | .177 | 0 | 97.18% | 0 | 9.53% |
| v35 · limited noisy remainder | 14.99% | 8.23% | .177 | 0 | 94.41% | 0 | 9.04% |

At frame 55 the original reconstruction gave linear RGB (.146, .037, .024) at pixel (113, 127), on the black stripe. The reference was about (.014, .012, .012). [Separating direct paths through glass](../../../../shaders/glass.glsl) restored the stripes. The [first split](first-split.png) still lost bright rim samples, including pixel (135, 147) at frame 52. Widening the grazing support and preserving mandatory internal reflections removed those severe dropouts. [Subpixel integration](../../../../shaders/glass_aa.comp) then reduced movement of the glint boundaries. The [v31 comparison](glass-v31.mp4), [still frames](glass-v31.png) and [frame table](glass-v31.csv) preserve the result before the final limit.

### Recovery after an abrupt move

At the jump, 350 projected pixels went from below .07 to above .15 luminance in the 1,024-sample reference. The independent 8,192-sample render selected 352. Each test keeps its own mask fixed while the camera holds. The table gives the sum of absolute luminance errors at frame 100 divided by the sum of target luminance. Bias in the last column preserves the sign, so dim pixels cannot be mistaken for stale bright trails.

| Live seed | v31 vs 1,024 | v31 vs 8,192 | v35 vs 1,024 | v35 vs 8,192 | v35 bias vs 8,192 |
|---:|---:|---:|---:|---:|---:|
| 1 | 9.53% | 8.56% | 9.04% | 7.78% | −5.94% |
| 65,537 | 12.62% | 12.23% | 8.34% | 7.58% | −1.52% |
| 131,073 | 11.32% | 10.74% | 9.91% | 9.23% | −4.88% |
| 196,609 | 10.78% | 10.15% | 9.58% | 8.85% | −2.47% |

The seeds differ by 65,536. They preserve the primary subpixel sequence and vary later path choices. A single successful v31 run hid large residuals in the other three. The [v35 limit](../../../../shaders/reproject.comp) tapers with viewing angle and applies to the sampled remainder after separating deterministic glass connections. It reduced these errors, with a measurable cost to contrast and brightness. At .32 to .50 absolute view-normal cosine the limit blends gradually. A darkening of up to 5.94% remains on the newly exposed region against the longer reference.

Recovery still takes several frames. Across the v35 runs the newly bright region differs from the 1,024-sample reference by 13.13–14.42% on the jump itself, 8.34–9.91% four frames later and 7.97–8.85% after seven. The chart boundaries alone account for 31–36% of the absolute error four frames after the jump. The explicit cut at frame 112 poses a different challenge. Even away from the outer rim, relative RGB L2 reaches 16.1–28.2% on that first frame against the 8,192-sample reference.

The outer rim, defined by squared incidence cosine below .10, covers 10.29% of the projected sphere. It contributes **47.5–51.6%** of the squared RGB error in v35. The 1,024-sample reference also contains noise. Its second moment estimates a median 9.13% relative luminance RMS across the sphere. The independent longer render at six poses brings that estimate close to 3%. These estimates are for the whole sphere. They cannot be subtracted from the recovery percentages above.

For the edge measurement the [checker](../../../../tools/check_virtual.py) traces a geometric radius .345 m sphere of index 1.5 into a chart at y = .77 m. It predicts two dark-to-linen boundaries at chart x = −.309 m and .294 m. It measures only transitions in the middle 30–73% of the image height with at least six clear reference rows, away from glints, the rim and registration lines. The search covers four pixels on either side. A missing reference half-height crossing in the live result counts as a miss. The full sphere error still includes the excluded pixels.

## Prism and the critical angle

[Watch early split, v35 and reference](prism-v35.mp4) · [Trial summaries and eight probes](prism.json) · [Per-frame measurements](prism-v35.csv)

A stationary right-angle prism turns an off-camera emitter into the moving lens. At index 1.5 the glass-to-air critical angle is 41.81°. The [turn checker](../../../../tools/check_virtual_turn.py) projects the first reflection at the hypotenuse, checks that all finite faces and the source cover the central test rays and integrates the Fresnel response over 8 × 8 subpixels. In the centre eight rows the .85 luminance crossing moved from x = 48.06 to x = 98.14 pixels. The predicted crossing differed from the reference by at most .103 pixels. The worst v35 offset from the same reference was .1023 pixels. All 128 crossings were found.

A second measurement follows the upper and lower caps where the path gains another compulsory internal reflection. The band includes rays whose unfolded exit height lies within 20 mm of either cap, with horizontal direction ratio −.054 < dx/dy < .09. The table uses median frame-relative luminance L2, median absolute band error, highest individual band luminance, worst transition error and a whole-film count of pixels with reference above .78 and reconstruction below .33.

| Trial | L2 | Band error | Band peak | Transition error (px) | Severe dark errors |
|---|---:|---:|---:|---:|---:|
| glass23 | 10.62% | .17740 | 1.37684 | .441 | 364 |
| v28 | 2.84% | .00638 | .94970 | .441 | 8 |
| v30 | 2.81% | .00638 | .94970 | .441 | 2 |
| v31 | 1.76% | .00638 | .94970 | .092 | 0 |
| v35 | 1.75% | .00647 | .92820 | .102 | 0 |

Three effects were distinguishable.

* The [first split](prism-first.png) produced a bright rectangle inside the prism. At frame 92 pixel (127, 43) reached 1.377 against .920. Keeping forced total internal reflections on the same path removed the seam.
* Six remaining points had a reconstructed minimum distance of 5.2–24.4 μm to the next interface after the old origin offset. The old 25 μm ray minimum skipped that interface. The v30 ray change recovered all six. At frame 92 pixel (147, 42) now reads .922 against .924.
* The last two failures straddled the bottom right contour. At frame 5 the centre ray projected to x = .496405 m at the back and the jittered ray to .500072 m, across the .500 m side. At pixels (130, 127) in frame 5 and (138, 127) in frame 45, subpixel integration raised luminance from .145 and .164 to .824 and .827. The corresponding references are .810 and .799.

The [v31 film](prism.mp4) and [frame table](prism-v31.csv) retain the earlier solution for inspection. The small increase in peak transition error and band error in v35 accompanies the change in sphere recovery.

### Does the outside edge of the prism stay put?

The central critical-angle crossing can look stable while the silhouette changes shape. The [turn checker](../../../../tools/check_virtual_turn.py) also measures the glass and background sides of that silhouette. Use each primary hit with at least one of the four direct neighbours on the opposite side, excluding image borders. At rest, subtract successive errors on the union of those two contours. Include pixels where jitter changed the hit from prism to background or back again.

In the 128-frame v35 recording against the 1,024-sample reference, 4 of 53,103 glass-side samples and 1,162 of 53,123 outside samples missed by more than 0.10 in linear luminance. The largest outside miss was 0.3702 at (137, 31) on frame 118. Among 40,106 pairs from 37 stationary transitions, 729 changes of residual exceeded 0.10. The primary class switched on 723 of those pairs. These are observations of temporal instability even though every tracked critical-angle crossing was present.

## Moving reflection and flat transmission

[Watch v35 and reference](mirror.mp4) · [v35 measurements](controls-v35.json) · [v31 measurements](camera.json)

**Moving eye and flag.** The camera sweeps past the mirror, turns in place, reverses, then holds still while the flag jumps. Each pose tests the actual emitter and shifted flag vertices against the left clipping plane. The smallest clearance is .265 m. The projected reflected silhouette stays at least .0608 m inside the finite panel. Neither object appears as a primary hit. The two .39 luminance crossings in the central 14 rows locate the reflected waist. The reference centre stays within .070 px of the geometric prediction. In the reconstruction the median centre error is .020 px, the maximum .194 px and the worst width error .241 px. The full image has median relative RGB L2 of 2.56% and a maximum of 3.22%.

The abrupt movement reveals 1,283 pixels going from below .10 to above .70. After four frames their absolute error is .49% and signed bias −.01%. At the 1,032 points that darkened, excess luminance is 1.19% of the old reference energy. The narrow notch and edges still look soft.

**Moving eye alone.** A second pass fixes the flag and pitches the camera through a turn. Both pieces of off-camera geometry stay at least .0377 m outside the left frustum plane at every sampled pose. The projected waist grid follows the actual perspective. Worst left and right errors are .1215 and .1197 px. The 95th percentile change in aligned luminance error is 1.37% of the illuminated panel. All recorded bytes across the 128 frames of each mirror walk matched between v31 and v35. The tilt film below uses frames 31, 55, 67, 87 and 96 with reconstructed display on the left and reference on the right. These passes use a world-up camera and cover yaw and pitch only.

![Five off-axis mirror poses with a stationary flag and source.](tilt.png)

**Flat glass and water.** A 32 × 32 crop follows the centre rays of the air/glass/water/glass/air stack. The checker sums incoherent Fresnel returns at each incident angle. Maximum absolute mean bias against this model rose from .178% in v31 to .215% in v35. The 512-sample reference differs by at most .0103%. This small change on flat transparent layers helps isolate the larger sphere error to paths with changing curvature, textured backgrounds and glints.

## Sampling and replay

The tests use the [BlenderCLI optical fixtures](../../../../fixtures/optics/) and a GeForce RTX 5080 with Vulkan validation, driver value 2584739840. The tested v35 executable had SHA-256 `f0371d9bc790c4b676183198dcd636008e2942c6b116122378772dbd5522bf19`. Labels identify local experimental builds. In the reports `v31final` is the seed-1 v31 run. All earlier results in the tables have been scored against the same references as v35.

The two first-split stills retain the earlier references for visual comparison only. The sphere still compares lift20, glass23 and the earlier 1,024-sample reference at frames 0, 31, 55, 96 and 100. The prism still compares glass23 and the earlier 512-sample reference at frames 0, 31, 55, 96 and 112.

| Case | Square width | Samples per pixel in each reference pose |
|---|---:|---:|
| Mirror with moving flag | 192 | 512 |
| Mirror with fixed flag and changing pitch | 160 | 512 |
| Sphere | 192 | 1,024 |
| Prism | 160 | 1,024 |
| Flat stack | 128 | 512 |

The live path uses one fresh stochastic sample per pixel with temporal reconstruction, one direct-light sample per vertex and a 12-vertex cap. It also traces extra coverage, visibility, deterministic glass and boundary rays. A high-sample path runs separately without temporal reuse, starting from seed 47,001. The [longer sphere check](../../../../tools/check_virtual_repeat.py) uses seed 98,001 at frames 7, 31, 55, 95, 96 and 112. Frame 96 remains fixed through frame 103. The scripts verify camera axes, motion, geometry counts, light and cut flags before comparing. No interior primary hits were missing on the main three routes. Their coverage test erodes the analytic silhouette by two four-neighbour steps to avoid ambiguous contour pixels.

Each sequence starts at frame 0. The eye holds through frame 7, traverses to frame 31, reverses to 55, turns in place through 67 and reverses again through 87. A held pose precedes the jump at 96. A fast return begins at 104. Frame 112 cuts explicitly and holds through 127. Maximum history at the cut was one in all five v35 runs.

RGB and luminance errors use scene-linear floating point before display conversion. Relative L2 is the norm of the difference divided by the norm of the reference. In the main three runs the change metric subtracts each pose's reference, differences successive residuals on shared interior pixels and divides their L2 norm by the current reference luminance norm. This screen-space measure includes motion of any remaining error. Only the pitched mirror pass tracks the same projected waist samples. Both omit the cut.

The [preview tool](../../../../tools/check_virtual_show.py) pairs native display bytes with the reference transferred to standard sRGB at exposure zero. The films contain every frame played at 24 fps for review. They use H.264 with chroma subsampling. Numeric checks always read the original floating-point films. Capture, validation, low resolutions and concurrent GPU use make these runs unsuitable for performance estimates.

### Reproduce on the current build

Run from the repository root in PowerShell with Python 3, NumPy and the native build dependencies. The optional last two commands need FFmpeg and Pillow respectively. Choose an empty output directory.

~~~powershell
cargo build --release --locked
$target = if ($env:CARGO_TARGET_DIR) { $env:CARGO_TARGET_DIR } else { 'target' }
$exe = Join-Path $target 'release/englandrpg.exe'
$out = 'out/optics-review'
python tools/check_virtual.py all --out $out --exe $exe --analysis walk --make-reference
python tools/check_virtual_turn.py mirror --out "$out/turn" --exe $exe --analysis walk --make-reference
python tools/check_virtual_turn.py prism --out "$out/turn" --exe $exe --analysis walk --make-reference --reference-samples 1024
foreach ($seed in 65537,131073,196609) {
    python tools/check_virtual.py glass --out $out --exe $exe --analysis "walk$seed" --seed $seed
}
python tools/check_virtual_repeat.py --out "$out/glass" --exe $exe --analysis walk walk65537 walk131073 walk196609
python tools/check_virtual_show.py "$out/glass" "$out/glass.mp4" walk ref
python tools/check_virtual_show.py "$out/glass" "$out/glass.png" walk ref --frames 31 55 96 100
~~~

For a new variant keep the same output root, change `--analysis` to an unused label and omit `--make-reference`. For [repeat comparisons](../../../../tools/check_virtual_repeat.py) omit `--exe` to reuse the long reference. Omitting `--exe` from the main and turn checkers also regrades existing captures. Supply `--reference` and `--high` when the stored references have custom labels. The scripts write measurements in each analysis directory. Reported errors and outlier counts need inspection even when replay succeeds.
