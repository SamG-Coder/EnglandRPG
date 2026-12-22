# Glass in a moving camera

In the first version of the [sphere](../optics/README.md), neighbouring pixels on the same piece of glass shared one history. During a sidestep the same point on the sphere sees a different patch of the ruler. At 192², nine of 164 measured stripe crossings disappeared. Two distinct bright reflections turned into moving patches of noise. The [walk tests](../../../tools/check_virtual.py) include a jump, a reversal and an explicit cut.

## Split the events

The ordinary camera estimate still chooses reflection with Fresnel probability and refraction with the remaining probability. It includes the relative index squared for radiance, the medium stack, Beer attenuation and the geometric side test. The floating-point mean and raw display keep this estimate. Only the moving reconstruction uses [the extra connections](../../../shaders/transmission.comp).

For a primary glass hit, evaluate three specific families through **actual** scene intersections. The first transmits whenever possible. The other two reflect once at the first or second interface where both options exist, then transmit whenever possible. All follow compulsory total internal reflection. Stop after eight interfaces or at the same vertex cap as transport, whichever comes first. The alternative reflection must have occurred for its branch to contribute. A wrong-side shading normal leaves the corresponding event to the original sampler. Only a front-facing source hit contributes known emission. The first non-glass part along the transmitted ray provides an additional history and filter key.

Compute the linear sum K of these source connections with their exact path weights at the current primary sample. Replace the path tracer's stochastic observation C of these same connections by K. The displayed estimate before filtering is L − C + K. Only the remaining random term enters the temporal filter. Restore K once at the current pose. This keeps a moving glint attached to its optical path. Extra interfaces are charged to the guide query count, never silently included in the one camera path. The ordinary reference and raw estimator do not rely on this variance reduction. The subsequent temporal and spatial filters still introduce bias. At a distance only the few pixels of an eye are glass, and three paths of several rays each in a row kept the whole card waiting for them. The pixels of a group now share all their paths among its 64 invocations. The sum is the same.

The initial split treated a compulsory reflection as a choice. This produced a spurious rectangle across a prism as soon as its top or bottom also reflected a ray. The same radiance appeared as a direct contribution on one side and a filtered residual leaking across the edge on the other. Count only actual choices in **both** the sampled estimator and deterministic connections. [The off-axis turn](../../../tools/check_virtual_turn.py) tests that seam independently of the central critical angle.

## Interim measurements

A 128-pose moving camera with 1 path/pixel, cap 12, measured against 1,024 paths/pixel at each sphere pose. A separate 160² prism turn uses 512 paths/pixel as its reference. The two optics scenes run with their original geometry and no light or colour adjustments. The intermediate names below refer to local recordings in `out/virtual`.

| Measure | Surface history (lift20) | Split (glass23) | Grazing and TIR revision (v28) |
|---|---:|---:|---:|
| Median sphere RGB relative L2 | 41.68% | 18.99% | 17.84% |
| Stripe crossings lost of 164 | 9 | 0 | 0 |
| Median ruler contrast retained | 48.71% | 97.29% | 96.81% |
| Maximum located edge error | 3.95 px | 0.27 px | 0.26 px |
| Bright reference, near-black result | 1 | 51 | 0 |
| Newly bright absolute error at jump +4 | 28.63% | 12.56% | 13.21% |
| Prism, median absolute error near cap |  | 17.72% | 0.94% |

At a curved grazing silhouette the transmitted target sometimes occupies less than one pixel. The first split isolated tiny groups with no useful support. Ease the spatial key only over the first filter step near grazing, leaving the centre of the sphere and its temporal rejection intact. The remaining recovery error and subpixel rim variation require further work.

## Subpixel retest

The double displacement at refracting corners left a small gap between successive intersections. Each transmitted or reflected segment now starts on its selected side of the geometric normal, offset by eight single-precision epsilons times the world-coordinate scale (minimum scale 1 m). Its ray starts at zero. This is shared by raw transport and the analytic connections. Other ray types keep the original near bound.

The [glass coverage pass](../../../shaders/glass_aa.comp) traces a stratified set of rays near a refracted edge or a grazing contour. Each follows geometry through the interfaces. The remaining stochastic signal comes from a nearby sample with a compatible key when available. Only that residual receives an outlier bound, relaxed towards grazing. The regular [coverage pass](../../../shaders/coverage.comp) can now ask for a [direct estimate](../../../shaders/support.comp) on a subpixel fragment even if every jittered primary in the local search missed it. Its weight is the unresolved fraction. Multiple such surfaces in a pixel still share one representative. Extra coverage rays and visibility queries are accounted separately from path segments.

Four runs (seeds 1, 65537, 131073 and 196609) share camera jitter and use independent path samples. In the v35 sphere retest all 164 stripes were located on every run. Median contrast retained was 94.4–95.6%, the largest measured displacement was 0.18 px, and no bright-to-dark holes remained on the tested views. The newly bright region at jump +4 had 7.78%, 7.59%, 9.23% and 8.85% mean absolute luminance error against the independent 8,192-path frame. Median sphere luminance bias of −2.69% to −3.23% and 14.99–15.54% median RGB relative L2 remain visible in the denoised estimate. The prism turn measured 0.65% median absolute error near the cap. These samples bound the observed error of this preview, with the raw estimator still available for comparison.
