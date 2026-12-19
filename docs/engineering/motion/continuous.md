# Follow the turn through every step

The [fast turn](takeover.md) has a useful short test with 15 difficult moving poses. The [continuous checker](../../../tools/check_continuous.py) measures how the light responds between each pair of the 183 frames. It also looks for newly uncovered surfaces on every eligible moving step. The [geometric rule](occlusion.md) needs five earlier poses. It therefore covers frames 5 through 170 inclusive, plus two deliberately stationary controls on 181 and 182. The [lighting response](response.md) covers all 182 transitions, including a separate breakdown for the last twelve at rest.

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
