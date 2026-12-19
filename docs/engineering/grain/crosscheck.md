# Linear cross-check of the mapped opening

**Phase 2B · 19 December 2026.** The upright at the extreme right of the rear view exposed a difference in how Cycles places shadow rays near a curved edge. Changing one Cycles setting reduced RGB error over that strip from **10.58% to 1.78%**. The geometry and native lighting stayed fixed. The high error on the daub followed a different pattern. Raising the reference from 1,280 to 8,192 paths reduced its shaded error from 10.69% to 5.65%, close to the estimated sampling noise. Keep the original references and the additional controls.

## Matched views

The [packed material study](README.md) contains 667,788 triangles, including 414,712 mapped triangles. Both renderers used the same lens, shutter phase, mesh, maps and single moving panel. The elder was absent. The [checker](../../../tools/check_grain.py) reads scene-linear RGB before display conversion. All images are square. The three numeric names follow the walk at phases 0, 0.5 and 1. The [detail cameras](../../../tools/blender/aperture_views.py) supply the other seven views.

Cycles OptiX used seed 37 and a maximum of 16 bounces. Native A used seed 1 and the same path count as the original Cycles image for each view. Native B used seed 56001 and 8,192 paths per pixel in every view. Both native runs used an RTX 5080, driver 2584739840, validation enabled, 18 vertices maximum, one explicit panel sample per non-delta vertex, the portal proposal and no preview filtering. These are the lift20 and v52b recordings. B includes the [shadow self-hit retest](../motion/adapters.md). The change of build means the differences between native runs also include any effect of that fix.

Shaded pixels have all three channels below 1 in the **original** Cycles image. Keep this mask fixed for repeats. It can include a small part of the lamp. Relative RGB L2 is the square root of summed squared channel differences divided by summed squared reference channels under the same root. Luminance Y uses weights 0.2126, 0.7152 and 0.0722. The shaded Y bias is the ratio of means minus one. Absolute Y error divides summed absolute differences by summed reference luminance floored at 0.01 per pixel.

| View | Width | Original paths | A shaded L2 | B shaded L2 | B full L2 | B shaded Y bias | B absolute Y |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0000 | 512 | 4,096 | 6.13% | 5.14% | 0.189% | +0.010% | 4.05% |
| 0500 | 512 | 4,096 | 3.42% | 3.04% | 0.138% | -0.099% | 3.48% |
| 1000 | 512 | 4,096 | 2.45% | 2.13% | 0.114% | -0.190% | 2.42% |
| rear | 448 | 2,048 | 4.02% | 3.58% | 0.115% | -0.947% | 2.38% |
| board | 448 | 2,048 | 2.92% | 2.12% | 0.119% | -0.053% | 2.17% |
| nail | 720 | 1,280 | 2.82% | 1.76% | 1.563% | -0.085% | 1.49% |
| cloth | 720 | 1,280 | 3.94% | 3.11% | 3.215% | -0.168% | 3.35% |
| cruck | 512 | 1,280 | 5.72% | 4.55% | 4.551% | +0.042% | 4.30% |
| daub | 512 | 1,280 | 14.36% | 10.69% | 0.141% | +0.066% | 9.01% |
| rake | 512 | 1,280 | 5.54% | 4.35% | 0.482% | -0.317% | 4.89% |

The lamp dominates the full frame in several views. On daub the full L2 is only 0.141%, while surfaces beside the light still show large differences. The table keeps both measures.

## How much changes with a new reference?

A second Cycles run used seed 73011. The [paired analysis](../../../tools/check_grain.py) compares B with this repeat H on the same shaded pixels. Let X and Z be native A and B. Let C be the original Cycles film. Write a, b, n and m for the corresponding path counts of X, Z, C and H. The dot product sums all selected RGB channels and pixels.

- The estimated noise scale is `sqrt((||X−Z||²/(1+b/a) + ||C−H||²/(1+m/n)) / ||H||²)`. It assumes independent runs and variance inversely proportional to path count.
- The signed cross estimate is `((X−C)·(Z−H) + (X−H)·(Z−C)) / (2 ||H||²)`. It measures shared squared differences on two disjoint pairings. It can fluctuate below zero, so the report retains its sign.

The masks depend on the first reference, the denominator is estimated, sampling sequences differ and the native builds changed. Use both diagnostics to locate persistent discrepancies. They provide no confidence interval or guarantee of convergence.

| View | Repeat paths | Shaded pixels | B vs H shaded L2 | Estimated noise scale | Y bias | Signed cross |
|---|---:|---:|---:|---:|---:|---:|
| 0000 | 8,192 | 260,425 | 4.35% | 4.29% | +0.015% | 0.0000588 |
| daub | 8,192 | 255,484 | 5.65% | 5.68% | +0.064% | 0.0000569 |
| rear | 4,096 | 182,178 | 3.45% | 1.36% | -0.949% | 0.0010245 |

The following crops use top-left pixel coordinates, with both bounds included. The [checker](../../../tools/check_grain.py) records their masks and results. They were selected after inspecting the originals and remain exploratory.

- **Daub.** The plaster at x 48–399, y 240–495 accounts for 49.56% of the shaded squared difference between B and H. Its L2 is 6.20% against an estimated 6.25% noise scale. The narrow strip at x 476–511, y 0–335 accounts for 2.70%.
- **Phase zero.** The plaster at x 64–179, y 242–321 contributes 18.00% and measures 6.87% against a 6.84% noise scale. The jug and knife crops contribute 10.90% and 9.81%. The slit at x 321–338, y 160–259 has −1.32% Y bias and 6.82% L2 against 5.88% estimated noise.
- **Rear.** The edge at x 400–447 over all rows contributes 84.59%. This strip has −7.56% Y bias and 10.53% L2 against 1.21% estimated noise. Its brightest patch on the upright at x 420–439, y 160–255 has 13.73% L2. The comparison crop on the middle board at x 182–265, y 106–333 has 1.50% L2 against 1.43% estimated noise.

## A close view of the upright

The [BlenderCLI experiment](../../../tools/blender/grain.py) reopened the packed blend twice using the original 2,048 paths and seed 37. One control disabled material bump correction. The other left materials alone and changed only `shadow_terminator_geometry_offset` on `Upright | near occlusion edge and prop` from 0.1 to 0 in memory. Values below compare with B. All L2 columns use the original shaded mask.

| Cycles setting | Shaded L2 | Right edge | Upright crop | Middle board | Y at (421, 210) in Cycles |
|---|---:|---:|---:|---:|---:|
| Original | 3.58% | 10.58% | 13.76% | 1.82% | 0.36169 |
| Material bump correction off | 3.63% | 10.79% | 13.83% | 1.83% | 0.36204 |
| Upright geometry offset zero | 1.72% | 1.78% | 1.47% | 1.82% | 0.29356 |

At this pixel, native A measured 0.28383 and B measured 0.28657. Use the zero-offset control to isolate the shadow placement difference. The reference with standard settings still matters for assessing visible continuity. Brightening the runtime to match that single image would risk admitting contributions from behind a face.

The independent CPU test follows a central ray for this pixel to the nearest triangle. It hits the upright 99.39 mm from the eye. The geometric normal has cosine 0.807 with the view direction. The interpolated normal after the tangent map gives 0.462. The test integrates direct light from the rectangular panel with the packed colour, roughness and normal, a diffuse term and a white GGX term. It casts finite segments through the posed triangles, excluding the source triangle and panel. A diagnostic comparison omits the upright as a blocker and accepts the mapped shading hemisphere. This intentionally removes a real obstruction to measure how much energy lies there.

| Panel grid | Visible segments | Additional segments | Additional segments below the geometric face | Direct Y | Y with upright omitted from shadow tests |
|---|---:|---:|---:|---:|---:|
| 256 × 256 | 11,210 | 4,046 | 4,046 | 0.28400 | 0.35488 |
| 512 × 512 | 44,929 | 16,276 | 16,276 | 0.28437 | 0.35552 |

The extra 0.07115 at the finer grid is comparable to the 0.06813 change in Cycles. This calculation samples one primary point and direct light alone. Cycles integrates the pixel area and multiple bounces. Omitting the upright in the diagnostic only bounds the effect in this view. It does not reproduce Cycles’ ray offsets. The remaining discrepancy and repeated details in the [surface study](README.md) keep the material under review. The stills do not establish motion stability.

## Repeat

Prepare the packed room and original ten Cycles PFMs with the [gallery commands](README.md#reproduce). The following controls use distinct stems in that directory. Use fresh output names when retaining an earlier run. Check the BlenderCLI console for device, path count and the upright offset. PFM files do not store path count, camera or seed. The checker assumes the documented settings for the Cycles images and records their SHA-256 hashes.

~~~powershell
$b = 'D:\BlenderCLR\install\blender.exe'
& $b tools/blender/grain.py out/grain --packed --size 512 --samples 8192 --seed 73011 --tag repeat --exposure 1.55 --inspect daub
& $b tools/blender/grain.py out/grain --packed --size 512 --samples 8192 --seed 73011 --tag repeat --phases 0
& $b tools/blender/grain.py out/grain --packed --size 448 --samples 4096 --seed 73011 --tag repeat --exposure 0 --inspect rear
& $b tools/blender/grain.py out/grain --packed --size 448 --samples 2048 --tag nocorr --exposure 0 --inspect rear --no-bump-correction
& $b tools/blender/grain.py out/grain --packed --size 448 --samples 2048 --tag upright-zero --exposure 0 --inspect rear --zero-upright-offset
~~~

For new native runs use two fresh directories. The following commands use the same build twice to isolate sampling. Substitute the recorded builds to compare the historical runs. Omit `--exe` to grade existing PFMs and their metadata. The first invocation writes `grain-check.json`, which the paired comparison reads to verify the original films and scene.

~~~powershell
python tools/check_grain.py out/grain out/motion/nativeA --exe out/EnglandRPG.exe
python tools/check_grain.py out/grain out/motion/nativeB --exe out/EnglandRPG.exe --samples 8192 --seed 56001
python tools/check_grain.py out/grain out/motion/nativeB --samples 8192 --seed 56001 --compare out/motion/nativeA --cycles-repeat repeat --upright-controls nocorr upright-zero
~~~

The last command writes `paired-grain.json` in the second native directory. Add `--stdout` for read-only analysis. The checker rejects mismatched native settings, changed first-run images, overlapping native seed ranges, duplicate references and inconsistent film sizes.
