# Follow the turn through every step

The [fast turn](takeover.md) has a useful short test with 15 difficult moving poses. The [continuous checker](../../../tools/check_continuous.py) measures how the light responds between each pair of the 183 frames. It also looks for newly uncovered surfaces on every eligible moving step. The [geometric rule](occlusion.md) needs five earlier poses. It therefore covers frames 5 through 170 inclusive, plus two deliberately stationary controls on 181 and 182. The [lighting response](response.md) covers all 182 transitions, including a separate breakdown for the last twelve at rest.

## Native 1080p result on the seated room

The 20 December run used the [recorded opening build](walk.md), v147, on the RTX 5080 with synchronization validation. It followed the [2.366 m takeover](takeover.md) at 60 Hz, with the full elder, opacity level 5 and 16 primary and eight secondary light samples. The live film used seed 1. Frozen films used 4,096 paths from 230000 and 8,192 paths from 530000. The original 16 pairs supplied the anchor poses. The remaining 155 pairs were rendered in this run. The last twelve stationary steps reuse the same frozen pose. Across 16 blocks, tracing, transfers, CPU visibility and archiving took 10,134 seconds. That duration includes the reference work and repeated live replays.

| Newly visible surface | Pixel observations | Absolute error | Signed bias | Reference SE |
|---|---:|---:|---:|---:|
| Shaded interior | 2,358,162 | 8.660% | −0.509% | 2.662% |
| Room | 1,720,383 | 5.144% | −0.756% | 2.082% |
| Tree | 637,779 | 10.740% | −0.362% | 3.006% |
| Bark | 157,800 | 11.277% | −0.738% | 2.604% |
| Leaves | 479,979 | 10.598% | −0.263% | 3.112% |
| Previously hidden by the same part | 258,913 | 11.122% | −0.342% | 3.069% |
| Emitter emerging from behind the upright | 63,863 | 0.056% | +0.001% | 0.018% |

Each percentage divides a sum of scene-linear luminance errors, signed residuals or reference standard errors by the sum of reference luminance floored at 0.01 per observation. The interior mask requires the same centre part at the four immediate neighbours. All five reference locations must be below 1 in each RGB channel. The last row measures the exposed emitter separately. Counts overlap. The frozen controls at 181 and 182 had zero geometric reveals. Fine gaps can still [flash while held](display.md).

The CPU trace used 2,534,882,184 visibility queries and rejected 253,514,187 cutout hits. Across 168 checked frames, 480 jittered CPU part IDs disagreed with the native primary, or 1.38 per million tested pixels. Among matching hits, 464 range differences exceeded 1 mm. The largest per-frame 99th percentile of range error was 0.00179 mm. The CPU and native passes follow the [same jitter for that audit](occlusion.md). At frame 168 the bark revealed behind a leaf at (1118, 428) still reached 2.5971 against 0.7501 ± 0.0385 SE in the pooled reference.

The [response calculation](response.md) covered all 182 transitions. On 146,542,319 quiet observations during travel, the normalised absolute error was 3.061%. Across 9,765,865 significant changes the signed error opposing the change was 6.364%. It reached 6.275% as the light rose and 6.445% as it fell. During the hold the quiet absolute error was 4.287%. A projection onto an almost zero change is ill-conditioned, so the stationary projection is excluded here.

A CPU regrade reproduced the saved results from 683,178,431 bytes of compressed evidence. Rechecking the separate 17-frame sparse film gave the same geometric scores, including 8.668% over 172,894 interior observations. All 35,251,200 current guides matched. Two held-frame digests differed, raw radiance on 181 and packed previous coordinates on 182. Those two frames contain no geometric reveals.

A separate overlap check includes step 170, the moving endpoint outside that 17-frame score. Its raw digest differed too. Among 94,142 stored events on that frame, 2,883 leaf samples differed in RGB by at most 0.00000060. Another 109 differed only in the second moment. The interior error changed by 0.000068 percentage points. The 18 overlapping frames all agreed on current geometry and ray counts.

Three more short captures using the original executable at steps 170, 180, 181 and 182 reproduced the sparse raw and motion digests. The first capture took 3.76 s to set up. The next two took 0.16 s and matched each other in the filtered planes. Against the first capture the continuous display values differed by at most 0.00078 of one level, enough to round up or down at 29 pixels on step 170 and at most 15 on any of the other three. This checks the size of those repeat differences. It does not establish the cause of the earlier raw differences.

## Collect

First follow the [native sparse replay](occlusion.md) to produce `out/hd/live`, `out/hd/refA` and `out/hd/refB`. Check the paths before starting a long run. The references have 4,096 and 8,192 independent samples per pixel. Use a fixed executable and scene throughout. The two high-sample reference films can be reused when the raw light transport, materials and geometry are unchanged. Pass `--fresh` to `--run` to trace those 16 poses as well. This option still uses the supplied reports for the two reference profiles.

~~~powershell
$env:OPENBLAS_NUM_THREADS = '1'
$env:ENGLANDRPG_EMBREE = 'D:\BlenderCLR\install\blender.shared'
python -B tools/test_motion_proof.py -v
python -B tools/check_continuous.py out/full --plan
$opts = @('--run', 'out/EnglandRPG.exe', '--embree', $env:ENGLANDRPG_EMBREE)
python -B tools/check_continuous.py out/full @opts --limit 1
python -B tools/check_continuous.py out/full @opts --resume
python -B tools/check_continuous.py out/full --regrade
~~~

The CPU tests run on synthetic data with additional comparisons when local films exist. Give the trusted absolute directory containing the verified Embree library for a new collection. The plan estimates disk and GPU needs without running Vulkan. Use `--control`, `--reference` and `--also` to set different input paths. Repeat the same input options on resume.

Each block runs the **entire live sequence**. Only analysis readback is sparse. Frozen reference sampling starts again at zero for each pose. The checker traces only the missing reference poses in the current block. The last moving pose also supplies the identical held references. At 1920 × 1080 the default twelve-frame block has at most 2.49 GB of new film data. A restart can require one additional predecessor. Keep space for that, the archive and working memory.

A completed block has a manifest, native reports and compressed arrays. Replaying the exact preceding pose on restart preserves the light response across the boundary. Its stored film digests must match. The checker verifies executable, asset and borrowed reference checksums, the adapter, camera, emitter, jitter seed, wind, light sampling, micromap profile and scene state. Each scratch directory is created under the selected output and released after use. An interrupted block with no manifest is outside the result.

## What can be checked again

The [stored sample set](../../../tools/motion_proof.py) includes complete CPU part, reveal and onset masks, matching native raw and reconstructed colour at every event, and both linear reference estimates and second moments on those pixels and their four direct neighbours. That is enough to repeat the entire geometric calculation without rounding the film. Each light-response transition stores additive statistics. Those allow independent recombination of the recorded transitions. A different filter requires new full-frame captures for a new light-response result.

Use an existing archive to compare geometric recovery on a later executable. A fresh comparison directory is required for each measurement. The first command below runs the 17 sparse checks only. The second measures all eligible poses.

~~~powershell
python -B tools/check_continuous.py out/full --trial out/EnglandRPG.exe --sparse --block 17 --comparison out/trial-short
python -B tools/check_continuous.py out/full --trial out/EnglandRPG.exe --comparison out/trial-full
~~~

For a compatible film already on disk, substitute `--trial-live out/hd/live` for the executable option and include `--sparse` if that film only retained the selected frames. The comparison rejects mismatched current hits and reports changes to raw input and packed prior motion separately. Check for unchanged radiometry independently before attributing a difference to reconstruction. A new material, light model, geometry or camera requires new references.
