# Light from the opening on a moving tree

At a camera inside the [mapped room](../grain/seating.md), most of the visible elder faces away from the bright panel. Its bark and the viewer-facing sides of leaves receive considerable indirect light from the outside of the room. A diffuse continuation misses much of that surface. Near the source, sampling the whole panel uniformly also misses sharp highlights. The occasional successful connection is much too bright for a handful of frames to smooth away.

## Sampling the path

The following describes checkpoint c448e33. These are proposals in the live integrator. The frozen integrator continues to use the original method. Both trace the same geometry. An unlit scene still has zero radiance.

* Project the static envelope onto the two axes of the opening. From a first tree hit in front of it, generate 75% of the continuation directions toward a rectangle on the exterior plane, using two truncated Cauchy distributions. The remaining 25% use the original scattering law. Disable the guide for an invalid rectangle, a near-coplanar hit or a rectangle entirely behind opaque material. The sampled direction may miss, strike another leaf or hit a wall. Only the actual intersection participates in transport.
* The [density](../../../shaders/lighting.glsl) on that rectangle is the product of the two area densities multiplied by distance squared over the projected cosine. Evaluate the mixture on every successful continuation. The emitter faces back along the other hemisphere. Its visible direct links have zero rectangle density, so the BSDF term for direct multiple importance sampling includes the factor one minus the guide probability.
* On a rough blade with at least four light proposals and no clipped aperture at the hit, split the panel samples equally between a truncated Cauchy distribution on the emitter and a GGX visible-normal reflection. A reflected direction missing the panel is a null event. The [same mixture density](../../../shaders/sheet.glsl) enters explicit illumination and the corresponding BSDF hit. The first two levels of a tree path can use this proposal. A [missing subpixel fragment](../../../shaders/support.comp) can use it for its direct light without a competing continuation.
* Each pixel still chooses one camera position within the footprint. Four paths share an opaque tree hit when the primary light budget is four or higher. Two share a blade hit at 16 or higher. Divide the primary and second light counts among the paths, rounding up to one connection at minimum. Stratify both the event and the primary connection index. This costs extra path segments, which are counted. Each branch contributes its own direct, indirect, specular and second moment values. The camera estimate is their average. Use independent path seeds for uncertainty on this average.
* The shader-only blade path, micromap path and off-camera rays see the same cutout test. At grazing angles orient the smooth coverage normal by the triangle side, then apply the same minimum camera clearance as on a primary. Keep the texture, face, depth and plane tests. On coarse footprints the fine silhouette pass can also resample the matte and glossy illumination of blade subrays while preserving wood and the bounced diffuse estimate.

## A visible failure

In the [turn](takeover.md) at 1920 × 1080, frame 67, the two blade pixels (1437, 335) and (1440, 336) were 2.261 and 1.789 with the new primary proposal alone. All 16 coverage rays needed a fallback. One of the old fixed light taps hit the glossy peak. Sharing the new proposal with that fallback reduced these pixels to 0.246 and 0.223. With 4,096 reference samples the estimates were 0.244 and 0.252. Pooling another 8,192 gave 0.250 and 0.218. A single pixel is a noisy measurement.

The working board needs a different treatment. For the first few frames on a rough, static, low-specular surface the two wider wavelet steps can share additional direct light and glossy samples. Retain the centre pigment. If the immediate neighbourhood includes a different part or normal at a similar depth, suppress the extra support. At frame 67 in the region x 1440–1495, y 932–1010, 672 board primaries had history length one. Linear normalized absolute error fell from 28.48% to 21.72%. Mean display error fell from 6.64 to 5.21 levels out of 255, peak from 31.54 to 19.18. At frame 104 the narrow shadow under the linen at (1519, 1019) still had a 0.036 luminance overestimate. Guarding contacts kept the wider smoothing from making it worse. It needs its own repair.

## Native turn

RTX 5080, depth 12, 16 and eight light proposals, seed 1, surface normals, level 5 micromaps. The [geometric witness](occlusion.md) uses 172,894 interior observations, 4,096 plus 8,192 frozen paths per pixel and a 0.01 luminance floor. Values below are absolute error in percent at age four. All variants had zero stationary reveals. The right column samples a much brighter part of the image.

| Increment | Interior | Room | Leaf | Bark | Same part | Post to light |
|---|---:|---:|---:|---:|---:|---:|
| v91 guided continuation and coarse silhouette | 11.75 | 5.55 | 15.89 | 13.96 | 17.34 | 0.083 |
| v95 primary blade proposal | 10.01 | 5.55 | 11.96 | 13.95 | 12.59 | 0.083 |
| v97 finer bark support and missing blade light | 9.64 | 5.55 | 11.46 | 13.14 | 12.22 | 0.083 |
| v99 board and blade orientation | 9.53 | 5.55 | 11.22 | 13.14 | 11.94 | 0.083 |
| v100 fine panel gaps | 9.53 | 5.55 | 11.22 | 13.14 | 11.94 | 0.049 |
| v102 secondary blade light, eight bark and two blade paths | 9.30 | 5.55 | 10.72 | 13.10 | 11.55 | 0.049 |

The v102 aggregate bias was −0.34%, with summed reference standard errors equivalent to 2.55% of the denominator. The total met the proposed 10% in this run. Self-occlusion and each tree subset were still higher. The eight-path bark trial cost 35.95 ms at the 95th percentile on one short 1080p guided walk. Checkpoint c448e33 took four bark paths to contain that cost. These exploratory timings cannot qualify the [performance budget](performance-method.md).

## Paired energy

[Compare raw film values](../../../tools/check_tree_energy.py) on the same primary hits. The test requires matching eyes, geometry guides, material numbers, normals, ranges, profile, exposure, power and scene poses. It reports changes in packed previous-frame flow separately. It fails on a raw change outside the tree. Use the same geometry and material inputs for both executables.

~~~powershell
python -B tools/test_tree_energy.py
python -B tools/check_tree_energy.py 'out/takeover/base{suffix}/live' 'out/takeover/trial{suffix}/live' --seeds 1 65537 131073 196609 --output out/energy.json
~~~

The first film has no suffix. Others append `-s65537`, `-s131073` and `-s196609`. Each uses the [same jitter](occlusion.md). An output containing a delta and a standard error describes this experiment only. The script groups by independent seed, by pose, by contiguous pose blocks and by 32 × 32 screen tiles. Frame, block and tile statistics test sensitivity to grouping. Spatial and temporal correlation can extend beyond those boundaries.

* At 320 × 180 over 183 poses and four seeds, the v85 to v103 comparison matched all 42,163,200 primary guides. All 39,582,576 non-tree raw samples were bit-identical. Bark mean luminance changed by +0.170% with a seed standard error of 0.398 percentage points. Blade mean changed by −0.114% with a standard error of 0.191 points. Within-hit variance ratios were 0.212 and 0.119. Mean path queries per pixel rose from 3.865 to 4.170. Shadow queries fell from 11.761 to 11.584.
* On 18 native frames, v91 to v102, all 35,335,287 non-tree controls agreed. Across 1,491,344 blade hits mean raw luminance changed +0.050% with a frame-grouped standard error of 0.116 points. The peak fell from 31.63 to 5.83. Bark changed −0.062% with a frame-grouped standard error of 0.106 points. This is one seed.
* At 320 × 180 on four seeds, the mean [sample-grid](measurement.md) age-four score fell from 11.57% to 9.52%. The independent geometric result fell from 17.82% to 11.03%. The 2,899 geometric observations include 160 within a single part. The low-resolution result still misses the target. Neither a mean energy check nor an aggregate movement score certifies material accuracy, all local shadows or gameplay.
