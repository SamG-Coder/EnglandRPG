# Looking into the crown with the light behind the camera

The [eye-height walk](front.md) brings the elder very close to the camera. At 1100 × 900, the [native checker](../../../tools/check_native_front.py) follows four pairs of moving frames and four stationary poses. It separates bark from blade motion at their common boundary. This is the standalone tree in [Inspect.cmd](../../../Inspect.cmd), viewed from the front on a prescribed test route. The [elder outside the room](../combined/README.md) has different lighting.

## Starting point

In build v147 the separate tree study used one light connection at the first hit, one at the second and a coverage setting of four. At the same resolution the larger budget used in this experiment roughly halves the moving error on bark. It costs many more rays. The only light is a rectangle. The sweep behind the elder is grey.

| Primary / second / coverage | All moving | Leaves | Bark | Bark bias | Leaf hold | Bark hold | Changed bark hold | Rays per pixel |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 / 1 / 4 | 5.52% | 13.25% | 32.43% | −0.26% | 7.79% | 35.03% | 31.58% | 7.86 |
| 16 / 8 / 16 | 3.69% | 8.82% | 16.19% | −0.04% | 6.25% | 14.97% | 11.73% | 31.09 |

On this selection the two references disagree by an estimated 1.96% overall, 3.23% on blades and 6.12% on bark using the half-difference below. The moving set contains 4,640,875 blade observations and 411,632 on bark. The hold columns compare adjacent fixed frames. Changed bark means the camera jitter crossed between bark and another material while the scene and camera were stationary. The count of rays includes all four query types averaged across all twelve retained poses. The RTX 5080 recorded both variants with surface normals and level 5 opacity maps.

## Capture

Run these commands from the repository root with Python, NumPy and the existing release executable. The checker and tests run on the CPU. Capturing fresh films requires Vulkan. Use a fresh output directory for new recordings. One native analysis occupies roughly 771 MiB and the two references together occupy roughly 272 MiB.

```powershell
$exe = './out/EnglandRPG.exe'
$root = 'out/native_front'
python -B tools/check_native_front.py --write-routes --root $root
$common = @('fixtures/elder/V01.treegen', '--validate', '--width', '1100', '--height', '900', '--depth', '12', '--exposure', '.75', '--leaf-normals', 'surface', '--micromap', '5')
$ref = @('--route', "$root/frozen.json", '--record', 'reference', '--samples', '256', '--batch', '8')
& $exe @common @ref --sequence "$root/refA" --seed 47001
& $exe @common @ref --sequence "$root/refB" --seed 88001
$live = @('--route', "$root/route.json", '--temporal', '--record', 'analysis', '--keyframes', '20,21,54,55,58,59,91,92,108,109,110,119', '--seed', '1', '--nee', '16', '--bounce-nee', '8')
& $exe @common @live --sequence "$root/live" --coverage 16
python -B tools/check_native_front.py live --root $root --output "$root/live.json"
```

To check a different coverage setting with the same raw transport and guides, keep the scene, build and sampling options fixed.

```powershell
& $exe @common @live --sequence "$root/control" --coverage 4
python -B tools/check_native_front.py live --root $root --control control
```

Use `--write-routes` to create or verify just the two route files. Numeric output goes to stdout and `--output` requires a new path. No film is rewritten.

## CPU tests

`python -B tools/test_native_front.py -v` runs route and boundary checks without any recordings. Three more tests activate when all four full 192 × 108 diagnostic films below are available. These compare against the original dense visibility pass, validate same-pixel holds, and inject invalid metadata and raw-plane changes in memory.

```powershell
$test = 'out/foliage/front/native-test'
python -B tools/check_foliage_front.py live --out $test --exe $exe --leaf-normals surface --references --nee 16 --bounce-nee 8 --coverage 16
python -B tools/check_foliage_front.py control --out $test --exe $exe --leaf-normals surface --nee 16 --bounce-nee 8 --coverage 4
python -B tools/test_native_front.py -v
```

## Capture assumptions

The default input folder is `out/native_front`. Set `--root` to use a different capture folder with the same version, refA and refB layout. Each folder holds its own `report.json` and numbered binary films. The analysis uses original frame indices, while each reference numbers nine poses consecutively from 0 through 8.

The native check requires 1100 × 900 linear films, exposure 0.75 and the 120-step route from `tools/check_foliage_front.py`. It verifies each pose including the held camera, wind and light, confirms validation and V01 geometry metadata, checks retained ray totals and exact file sizes, and compares the frozen reference poses. The live sequence may use any unsigned 32-bit seed that keeps its 120 path seeds separate from both 256-sample references at seeds 47001 and 88001. Optional `--control` additionally requires matching poses, sampling seeds, primary and bounce counts, and identical raw input and guide planes at all 12 frames. Coverage may vary.

## Reading the results

- `moving` covers frames 20, 21, 54, 55, 58, 59, 91, 92. `held` covers 108, 109, 110, 119 against one pose at 108. `groups` pools all 12 captures, weighting each retained frame once.
- The target is the mean scene-linear luminance of the two reference films. `error`, `raw_error` and `noise` sum absolute differences and divide by the sum of target luminance floored at 0.01 per pixel. Noise uses half the absolute difference of the independent references. Signed `bias` divides by actual target luminance. No display transform enters the score.
- Silhouettes are selected by any of the four immediate image neighbors having a different primary material. A wood pixel touching both leaf and sweep belongs to both subgroups. Edge subgroups can overlap.
- `flicker` within each moving or held group compares residuals only for consecutive frames accepted by the existing Visibility motion and depth test with four same-ID neighbors in both frames. No linked pair exists on a boundary. The checker gives null for empty support. Missing frames supply no motion history or age measurement.
- `adjacent` and `endpoint` measure same-ID absolute differences at fixed screen positions. Adjacent compares 108→109 and 109→110. Endpoint compares 108→119 independently.
- `held_transitions` also measures all screen pixels and the subset where primary material changed under jitter at rest. The latter splits into `changed_bark` and `changed_leaf_sweep`. These values include silhouette changes excluded by same-ID support.
