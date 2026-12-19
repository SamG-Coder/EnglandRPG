# Light on newly visible surfaces

The [guided walk](walk.md) comes close to the upright. A [faster turn](takeover.md) reveals the bevel near the shutter in just a few frames. The window, the work surface and the moving tree need different treatment. These measurements use the original grain placement, one live path per pixel, seed 1, 16 and eight light proposals, the surface-normal V01 elder, level 5 opacity micromaps and two independent native references totalling 12,288 samples per pixel. The raw paths match across these revisions.

## Under the bark texture

The [pigment test](tree-reveal.md) separates the texture contribution from noise in indirect light. At the last wavelet step, smooth incident diffuse light on rough bark over a wider patch. Weight by world distance, depth and normal agreement. Limit the wider support to footprints several millimetres across. Retain the local direct shadows and highlights. At reprojection, a separate diffuse gather accepts more variation of the bump normals on the same branch. The depth, plane, material, light change and direct and glossy normal tests stay in place.

## At a bevel

A subpixel surface can be visible even when no primary ray observed it nearby. An earlier reconstruction chose one such sample nearest the pixel centre and used its direct lighting over the entire missing fraction. In frame 117, pixel (263, 100) on the fast turn, seven such samples strike several parts of a curved edge. The live luminance was 0.00414 against the two reference estimates of 0.08820 and 0.08964. Re-evaluating the individual hits with the same 16 light proposals gives 0.09202. At the next two pixels the values change from 0.01010 and 0.03588 to 0.11102 and 0.09984.

The [coverage shader](../../../shaders/coverage.comp) now saves the exact set of missed samples on solid surfaces in a 64-bit mask. A [shared sample pattern](../../../shaders/probes.glsl) preserves the original offsets including the adaptive prefix. The [support pass](../../../shaders/support.comp) traces the same rays again to evaluate the actual material and cast the individual shadows. It retains the separate rules for blades, wood and glass. In the final row of the table the light lattice shifts across subrays to reduce correlation.

The implementation uses the display buffer as a temporary list between the wavelet pass and resolve. One thread group handles each listed pixel, with one lane per subray and summation in ascending sample order. Pixel zero has its own slot so the list cannot overflow. A tile plus three pixels of border in shared memory cuts down on repeated searches. The display pass overwrites the entire list before presentation. The shift and these additional connections belong to reconstruction only. Reference paths still use the original physical transport.

## Replays

Each column is the normalized absolute error in interior luminance four frames after a reveal, in percent. See the [pooled grading method](reference-noise.md). The 384 × 216 guided route covers 120 frames at 10 Hz. The 320 × 180 turn uses 183 frames at 60 Hz with 15 sampled moving poses. The columns have different denominators.

| Change | Guided | Turn | Room in turn | Opening crease | Bark |
|---|---:|---:|---:|---:|---:|
| v69 receiver response | 9.80 | 16.73 | 12.06 | 21.54 | 21.21 |
| v72 wider indirect support | 9.62 | 16.27 | 12.06 | 21.54 | 19.60 |
| v73 separate diffuse history | 9.47 | 15.24 | 12.06 | 21.54 | 15.98 |
| v76 re-evaluate missed surfaces | 9.36 | 13.72 | 9.74 | 11.97 | 15.98 |
| v79 shift the subray light lattice | 9.35 | 13.67 | 9.65 | 11.50 | 15.98 |

The turn still exceeds the 10% goal. Its 42 opening crease observations near the shutter alone have 34.37% error at v79. The remaining bark and leaf errors need separate work. Room recovery cannot certify these surfaces.

On a 120-pose 1920 × 1080 RTX 5080 [counter replay](performance-method.md), p95 support cost was 2.672 ms when one invocation handled all of a pixel's missed subrays, 2.747 ms when packing the same work into adjacent lanes and 0.614 ms with one group per long job. The grouped and serial guided films at 384 × 216 agree on all raw paths, guides, ray counts and displayed bytes. Their largest absolute filtered floating-point difference was 0.00000382. Test sizes from 1 × 1 through a 1073 × 683 presentation check cover partial thread groups with Vulkan synchronization validation. These diagnostic replays do not establish a steady frame budget.
