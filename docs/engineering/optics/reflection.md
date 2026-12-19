# A moving object outside the camera frustum

19 December 2026 · [Optical controls](README.md) · [Scene](../../../fixtures/optics/mirror.json) · [Route](../../../fixtures/optics/mirror-route.json) · [Measurement code](../../../tools/check_optics_mirror.py)

The first temporal reconstruction reprojected the stationary reflecting surface while the flag it reflected moved. The result was a ghost that stretched across the panel. Following the reflected geometry and its soft edge reduced worst measured lag from **19.90 to 0.47 pixels**. At the sudden reversal, the newly exposed region returned to within 1% of its reference mean in the first frame. All 60 unfiltered one-sample films, including their second moments, were byte-identical across the two runs.

| Trial | Preview | Metrics | Per-frame data |
|---|---|---|---|
| Original primary-surface history, v1 | [Video](captures/mirror-v1.mp4) | [Report](reports/mirror-v1.json) | [CSV](reports/mirror-v1.csv) |
| Reflected-motion history with edge treatment, v4 | [Video](captures/mirror-v4.mp4) | [Report](reports/mirror-v4.json) | [CSV](reports/mirror-v4.csv) |

Both previews contain the original 60 display frames encoded at 24 fps for inspection. Playback rate is arbitrary. The captures include GPU readback and validation, so their timings are unsuitable for a gameplay estimate.

| Frame | Original | Revised |
|---|---|---|
| 21 · moving right | ![Long reflected trail](captures/mirror-v1-00021.png) | ![Moving silhouette](captures/mirror-v4-00021.png) |
| 52 · jump to left | ![Two dark images](captures/mirror-v1-00052.png) | ![One newly exposed region](captures/mirror-v4-00052.png) |
| 56 · four frames later | ![Old position remains dark](captures/mirror-v1-00056.png) | ![Recovered right side](captures/mirror-v4-00056.png) |

## Geometric check

The test panel is a white, single-scatter GGX lobe with roughness .10 and α .01. It lies in the plane `x + y = 0` with a matte rim. An asymmetric black flag moves sideways between the panel and a stationary area source of radiance .78. Its unequal shoulders make handedness visible. The camera at (0, −2, 0) looks along +Y through a square 41° horizontal field of view.

The left frustum boundary is `x = −(y + 2) tan(20.5°)`. At all vertices of the flag, even with the largest Y of .872 m, the gap to this boundary is at least **.486 m horizontally**. The source is at least .745 m outside. The checker reads the triangle payload, verifies the fixed camera and tests both endpoints of the pure translation. The sign of the gap is preserved by linear interpolation over the sweep and across triangles. Neither object enters the direct field of view at any instant.

Reflecting the camera across the plane gives a virtual eye at (2, 0, 0), looking along −X with screen right along −Y. The flag is 3.56 m away in this virtual view. At width 384 its waist should be 55.39 pixels across. With `t` the rigid-motion fraction, the predicted centre measured from the left film edge is `192 − (0.68 − 1.36t) × 384 / (2 × 3.56 × tan(20.5°))`.

| Fraction | Expected x | Native x | Cycles x | Native left, centre and right patch luminance |
|---:|---:|---:|---:|---|
| 0 | 93.911 | 93.892 | 93.876 | .00574, .77935, .77890 |
| .5 | 192.000 | 191.971 | 191.973 | .77933, .01161, .77836 |
| 1 | 290.089 | 290.114 | 290.089 | .77956, .77931, .01771 |

The [frozen measurements](reports/mirror-check.json) use 2048 samples per pixel. The checker averages 28 central rows and interpolates the two .39 luminance crossings of the longest dark interval. Each of the three fixed patches covers 18 × 28 pixels. In these reference images the projected silhouette, its direction of travel and the return to bright radiance at vacated positions all agree.

## A moving trial with no resets

The camera and all light parameters stay fixed. Only the flag moves. The [route](../../../fixtures/optics/mirror-route.json) has no camera cuts. Indices start at zero.

| Frames | Action |
|---|---|
| 0–11 | Hold at the left |
| 12–27 | Move toward centre by 6.13 projected pixels per frame |
| 28–31 | Hold at centre |
| 32–47 | Continue to the right at the same speed |
| 48–51 | Hold at the right |
| 52–59 | Jump back 196.18 pixels and hold at the left |

Each displayed frame uses one fresh path per pixel. A separate native run uses 512 paths at each matched pose, with no cross-frame accumulation. Reference frames 11, 31 and 51 differed from the independent Cycles views by .81%, .85% and .87% relative RGB L2. The device was a GeForce RTX 5080 with Vulkan validation enabled. Both runs use a 12-vertex cap and square 384-pixel images. The path sequences start at seeds 1 and 701 respectively.

| Linear image measurement | Original | Revised |
|---|---:|---:|
| Median signed lag on the 32 advancing frames | 14.66 px | .030 px |
| Maximum absolute lag on those frames | 19.90 px | .467 px |
| Motion-compensated residual RMS, 95th percentile | 13.12% | 3.71% |
| Mean absolute error on the soft border left behind during the sweeps | 25.76% | .58% |
| Worst frame relative RGB L2 | 21.59% | 6.90% |
| Newly bright mean error at frame 52 | 47.65% | .286% |
| Newly bright mean error at frame 56 | 20.38% | .078% |
| Newly bright mean error at frame 59 | 14.34% | .096% |
| Newly dark excess over source radiance at frame 56 | 16.45% | 1.93% |
| Vacated border absolute error at frame 52, mean and 95th percentile | 25.87%, 45.92% | 1.06%, 2.59% |
| Vacated border absolute error at frame 56, mean and 95th percentile | 12.15%, 20.66% | .71%, 1.74% |

All error measurements precede display conversion. Lag is reference centre minus observed centre. For the motion residual, subtract the high-sample luminance from the filtered luminance, centre a crop at the geometric flag position with horizontal subpixel interpolation and difference consecutive aligned error fields. Normalise the resulting RMS by .78. The crop spans approximately 19% of film width and 34% of height.

The jump uses **fixed masks** from the frame 51 and 52 references. A mask recomputed from each new pair would lose the vacated region as soon as the motion stopped.

- **Newly bright** covers 4036 pixels where the reference changes from below .10 to above .70. Divide the absolute difference of means by the current reference mean.
- **Newly dark** covers 5030 pixels that go from above .70 to below .10. Divide signed mean excess by the source radiance to avoid a near-zero denominator.
- **Soft border** covers 4373 pixels in the old .10–.70 interval that become brighter than .70. Use mean and 95th percentile of pixelwise absolute differences divided by .78. During each gradual sweep compare the held starting border against the current frame once the flag has moved more than 70 pixels.

### Remaining limits

An intermediate version traced the reflected centre ray and reduced the newly bright error at frame 52 to .054%, yet left a [visible outline](captures/mirror-v3-00052.png). The soft border still had 5.34% mean and 18.85% 95th percentile error. That observation motivated checking the edge independently. The revision carries nearby reflected foreground motion into the footprint of a rough reflection. The [guide ray](../../../shaders/trace.comp) supplies a correspondence for [history selection](../../../shaders/reproject.comp). It contributes no radiance.

Inspect the grain at the revised jump, some softening at the upper notch and the remaining excess light in the dark patch. The 10% recovery target is met for the bright mask on this control. This is a 60-frame diagnostic with a stationary camera, a single flat reflector, one moving opaque part and one source. It cannot sign off the [longer history trial](../../production/plan.md), curved reflections, a moving camera, a general object entering or leaving the frustum, or a production scene.

## Reproduce the current revision

Use the build and `$exe` from [the optical controls](README.md). Use fresh sequence directories. The first and second commands capture the same prescribed path. The third emits numeric JSON and a CSV. The earlier failing revisions are archived observations.

~~~powershell
$mirror = 'fixtures/optics/mirror.json'
$route = 'fixtures/optics/mirror-route.json'
& $exe $mirror --route $route --sequence out/optics/moving --record analysis --temporal --samples 1 --depth 12 --seed 1 --width 384 --height 384 --validate
& $exe $mirror --route $route --sequence out/optics/reference --record reference --samples 512 --batch 4 --depth 12 --seed 701 --width 384 --height 384 --validate
python tools/check_optics_mirror.py out/optics/moving out/optics/reference --out out/optics/mirror-recheck
~~~

The two capture streams occupy about 710 MiB together at this resolution. Their raw float4 SHA-256 values and the trajectory are retained with the measurements. The compressed videos and selected PNG frames are for visual review only.
