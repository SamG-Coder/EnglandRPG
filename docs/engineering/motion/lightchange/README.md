# Light changes outside the field of view

The [walking capture](../measurement.md) mixes camera motion, visible edges and changing illumination. This control fixes the pinhole and looks up at the plain soffit in [the slit](../frozen.md). The panel and both animated solids stay out of the frame. The shutter changes average scene-linear luminance from **0.02634 to 0.18957** at this receiver, a factor of 7.20. A renderer that followed only visible geometry would miss the change.

## Test

[Checker and route](../../../../tools/check_lightchange.py) · 19 December 2026 · GeForce RTX 5080 · driver identifier 2584739840 · synchronization validation enabled. Three live seeds 1, 1001 and 2001. One path per pixel, up to 12 vertices. The comparison varies the number of primary connections to the light. Exposure stays at 0 EV. Each observation covers all 24,576 pixels, 192 × 128. Every primary guide must identify the soffit, including when the source is dark.

| Frame | Perturbation |
|---|---|
| 0–15 | Hold the shutter at its closed end. Light still passes on the left. |
| 16, 28 | Jump to 84°, hold, jump back. No history cut. |
| 40–51, 64–75 | Rotate the shutter over twelve steps in each direction and hold at each end. |
| 88, 96, 104, 112 | Step the source to ¼, 2, 0 and 1 times its prior nominal power, eight frames each. |
| 120 | Cut to a second camera. Keep the shutter, source, FOV and pitch fixed. |
| 128–143, 160–175 | Move the source west, then east, each over sixteen steps followed by a hold through frame 159 or 191. Compensate the track's 14% power change. |

The second route holds the western pose for 16 frames, repeats the eastward movement over **96** steps, then holds for 24. Score all sixteen positions shared with the fast sweep, plus every frame of the holds. Check the primary guides at the intermediate positions too. This probes slow changes that build up over a long history.

The first eye is at (−0.20, 1.84, 1.95) m, the second at (0.30, 1.70, 1.95) m. Both aim 130 mm in the negative y direction and 1.15 m up, horizontal FOV 52°. The upper y limit of the frustum at the soffit follows from the corner rays. The shutter's full swept radius about its hinge leaves at least **274 mm** beyond that limit. The lamp clears it by 2.48 m. The slider is 1.43 m below the eye. The moving geometry cannot explain the response by sliding into primary visibility.

### Independent checks

At each of 34 route states accumulate unfiltered linear RGB at 4,096 paths per pixel twice, seeds 10000 and 30000, using uniform sampling. Compare to the pair mean. The normalised difference in plane means stays below 0.050%. Half the absolute difference of the two films estimates the mean film's noise under independent, roughly symmetric errors. This ranges from 0.43% with the shutter open to 2.44% at the darker second view. Both streams use common random numbers between poses, so successive estimates are correlated. The test verifies proportionality on the repeated source powers in both streams. A zero source must give exact black in raw, reconstructed and displayed RGB.

The [reference checks](initial.json) include a second calculation for five direct-only views. Integrate the Lambertian area term on a 12 × 8 grid over the receiver's image and a 96² then 192² grid on the panel. Each lamp sample contributes its radiance times albedo, both projected cosines, differential area and inverse squared range, divided by π. Intersect the segment with the three slab intervals of the rotated shutter. Bounds from the exported triangles exclude all other obstacles from these segments. The fine quadrature agrees with native depth 1, seed 50000, to within 0.156% in mean luminance. This isolates visibility and the direct term. The [frozen-pose Cycles test](../frozen.md) remains important for shared errors in indirect scattering.

### Scoring

Sum signed or absolute luminance changes from the corresponding reference and divide by the sum of reference luminance floored per pixel at 0.01. Report both bias and mean absolute error (MAE). An offset of zero is the first frame at an endpoint, including the last step of a sweep. Settling requires all three seeds to remain below 10% for the rest of the hold. The provisional recovery check requires both scores to settle by offset four. A passing mean can hide visible noise. The absolute check is stricter.

## Results

The **four-connection stratified run** met both recovery checks. The worst absolute error four frames after a change was 6.23% on the main route, at the camera cut. Over the separate 96-step move it was 6.32% four frames after arrival. In the earlier run the slow move needed seventeen frames to recover. [Full main timeline](timeline.csv) · [Slow movement and holds](slow.csv).

| Four connections, worst seed | MAE at change | MAE +4 | Frames to sustain <10% |
|---|---:|---:|---:|
| Shutter jumps open | 2.01% | 1.00% | 0 |
| Shutter jumps back | 8.36% | 4.49% | 0 |
| End of opening stroke | 2.08% | 0.99% | 0 |
| End of closing stroke | 8.54% | 4.60% | 0 |
| Power to ¼ | 2.13% | 1.95% | 0 |
| Power to 2 | 2.82% | 2.72% | 0 |
| Power to 0 | 0% | 0% | 0 |
| Power to 1 | 9.58% | 4.67% | 0 |
| Camera cut | 11.03% | 6.23% | 1 |
| End of westward move | 3.56% | 2.27% | 0 |
| End of eastward move | 6.74% | 4.90% | 0 |
| End of slow eastward move | 9.60% | 6.32% | 0 |

| After the cut | Four frames later |
|---|---|
| ![A plain soffit at frame 120, four connections](cut-four.png) | ![The recovered receiver at frame 124](hold-four.png) |

These are unmodified native frames from seed 1. During the slow move the measured positions still averaged 6.31% brighter than the reference. The endpoint had a worst signed excess of 9.46%. A passing hold leaves that in-motion discrepancy open.

### Failure and retest

The initial run held on to light from earlier frames. Adding three more direct connections barely changed this. Giving direct and indirect light separate history lengths shortened the trail. The new first frame then looked too dark and speckled when the source was mostly blocked. Using the surface guide for the first spatial pass and stratifying the samples reduced that loss.

| Reconstruction | Direct connections | East arrival bias magnitude | East MAE +4 | Slow east MAE +4 | Cut MAE +4 |
|---|---:|---:|---:|---:|---:|
| [Initial](initial.json) | 1 | 23.87% | 11.76% | — | 8.93% |
| [Initial](initial-4.json) | 4 | 24.16% | 11.46% | [17.23%](initial-slow.json) | 7.07% |
| [Separate histories](separate.json) | 1 | 13.81% | 9.02% | — | 10.70% |
| [Separate histories](separate-4.json) | 4 | 5.11% | 5.89% | [6.03%](separate-slow.json) | 7.38% |
| [Surface guide and stratification](stratified.json) | 1 | 2.73% | 5.31% | [6.50%](stratified-1-slow.json) | 6.71% |
| [Surface guide and stratification](stratified-4.json) | 4 | 3.43% | 4.90% | [6.32%](stratified-slow.json) | 6.23% |

Each column gives the worst seed. The initial and separate-history runs have identical raw float4 captures for every matching stream, 1,560 frames total. The stratified run changes the raw sequence. The executable and film digests are in the linked reports.

| Frame 120 at the cut | Four frames later |
|---|---|
| ![Sparse points after separating histories](cut-separate.png) | ![Residual mottling after four steps](hold-separate.png) |
| ![First pass with the surface guide](cut-stratified.png) | ![Fainter residual after four steps](hold-stratified.png) |

These are the native display bytes for seed 1, one primary light connection. The surface is intentionally plain. At frame 75 with that setting the across-seed mean bias changed from −23.83% to −1.73%. Low-frequency mottling remains. After seeing faint vertical stripes, a secondary check measured a four-pixel period in 8 × 8 tiles of the residual, removing the local linear slope. The RMS horizontal and vertical Fourier coefficients, normalised by frame mean, were 0.815% and 0.410% with one connection and 0.362% and 0.322% with four. This diagnostic spans frames 0, 16, 28, 75, 112, 120 and the two moving-emitter sweeps. It carries no acceptance threshold.

## Reproduce

From the project root use the release executable and fresh directories. Each run writes a timeline CSV, summary, exact steps and binary films. The first command also records both reference streams and direct controls. Reuse the references only when the fixture and estimator remain compatible. The checker can reanalyse a directory without launching the executable by omitting `--exe`.

~~~powershell
$exe = '.\out\EnglandRPG.exe'
python tools/check_lightchange.py out/lightchange/check4 --exe $exe --nee 4 --strict
python tools/check_lightchange.py out/lightchange/check-slow --exe $exe --nee 4 --references out/lightchange/check4 --slow --strict
python tools/check_lightchange.py out/lightchange/check1 --exe $exe --nee 1 --references out/lightchange/check4 --strict
~~~

These are instrumented correctness trials on a fixed diffuse receiver. They cannot establish frame time, behaviour on glossy objects or full scene quality while walking.
