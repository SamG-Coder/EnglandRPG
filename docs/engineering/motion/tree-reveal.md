# Bark and leaf error four frames after a reveal

The [combined walk](takeover.md) measured **20.46%** absolute luminance error on 3,009 shaded interior observations at age four with the surface-normal build `901b8c9` (v57). With the bark change in `73e1732` (v61) it measured **16.73%** on the same observations. The 10% target remains open. The [shorter approach](reference-noise.md) samples a different route and time interval. The tree accounts for 300 observations and 34.9% of the denominator. Its error fell from 36.11% to 25.42%.

The [CPU checker](../../../tools/check_tree_reveal.py) separates two visible problems. On bark the primary ray often samples unusually light or dark pigment. On leaves, tiny openings onto a very bright background can disappear between every probe.

## Controlled walk

These 320 × 180 captures use V01 in the mapped room, surface normals, `paired_lift`, depth 12 and a moving shutter, panel, camera and canopy. The live settings are one path per pixel, 16 first-hit and eight subsequent light samples, coverage four and no warm-up. The original device was an RTX 5080 with driver value 2584739840. The two native references use 4,096 and 8,192 paths per pose with one light sample per hit. This differs from the earlier reference and blade settings in the first walk report.

Pool the first and second moments with weights proportional to sample counts. Track [observed visibility](measurement.md) through all 183 live frames. Score the 15 moving reference poses only. Require age four and four equal direct neighbours, all shaded and with every reference colour channel below 1. The measured history length can be shorter than the visibility age. All scores below use linear luminance before exposure. Divide summed absolute errors, or signed live minus reference for bias, by the sum of `max(0.01, Yref)`.

| Single live seed 1 | Bark, 254 | Leaves, 46 | Raw film matches v57 |
|---|---:|---:|:---:|
| v57, coverage disabled | 39.71% | 54.81% | Yes |
| v57 | 34.16% | 44.90% | Yes |
| v58, local indirect fallback | 34.05% | 44.39% | Yes |
| v59, split secondary connections | 31.42% | 45.14% | No |
| v60, 3 × 3 bark filter | 25.64% | 45.16% | Yes |
| v61, filter incident light and integrate bark pigment | 21.21% | 44.46% | Yes |

Every control has identical primary motion and geometry buffers throughout the walk. The v58–60 captures are intermediate experiments. The v57 and v61 revisions above preserve the endpoints. Turning off coverage makes both surfaces worse. A second set of direct diffuse, indirect diffuse and glossy captures sums back to the v57 reconstruction on the selected observations. Their respective luminance contributions are 5.73%, 83.73% and 10.53% on bark and 33.65%, 29.39% and 36.96% on leaves. These describe energy. A large energy contribution can have small error.

## What changes with independent path seeds

Seeds 1, 65537, 131073 and 196609 hold the primary offsets fixed. *Mean error* averages scores across the four films. *Averaged image* scores their mean image. The path column estimates the share of squared error due to changing the path seed, using the sum of per-observation sample variances over the sum of mean squared errors. The reference column divides the sum of `max(0, moment2 − Yref²) / (N − 1)` by that same denominator. The estimates are noisy, especially on small subsets. Shared errors can include fixed jitter, imperfect shading and reconstruction. Averaging independent films is a diagnostic only.

| v57 observations | Count | Mean error | Bias | Averaged image | Path share | Reference share |
|---|---:|---:|---:|---:|---:|---:|
| Bark | 254 | 35.85% | −0.14% | 30.79% | 34.86% | 0.36% |
| Bark, effective history below 2 | 145 | 36.94% | +0.82% | 31.32% | 41.75% | 0.37% |
| Bark, effective history at least 2 | 109 | 34.43% | −1.38% | 30.10% | 25.11% | 0.34% |
| Bark, normal dot view below 0.30 | 29 | 37.24% | −6.01% | 31.68% | 55.78% | 0.41% |
| Bark, normal dot view at least 0.65 | 150 | 34.37% | +2.14% | 29.30% | 33.56% | 0.36% |
| Bark at every probe | 237 | 35.49% | +0.90% | 30.68% | 32.14% | 0.34% |
| All leaves | 46 | 45.40% | −25.81% | 39.32% | 6.83% | 0.62% |
| Leaves with second moment above 5 × Yref | 6 | 75.55% | −69.46% | 71.76% | 1.98% | 0.61% |
| Remaining leaves | 40 | 28.26% | −1.02% | 20.88% | 65.44% | 0.79% |

The bark subsets overlap. Errors remain substantial at normal incidence and where the filter has retained history. On the 40 ordinary leaf observations the live path variation is large. The six high-moment observations account for 60.3% of absolute leaf error and stay too dark across seeds.

## Independent visibility and texture checks

With `--geometry`, the checker reads the pinned TreeGen geometry, maps, tint and motion fields. It poses the stem and blades at the recorded wind time, rules out possible room blockers using the static and hinged triangles, and tests rays against the tree and moving panel. It evaluates opacity per intersection. All 300 primary surface tags matched. The largest difference in primary distance was 1.31 micrometres. This is a CPU reconstruction in double precision using a continuous bend across woody joints. The small distance differences and finite samples limit how precisely it can locate a silhouette.

For the 237 bark observations with bark at every tested position, compare texture luminance after tint against a 1,024-position area estimate. Pigment error divides by summed dense pigment. The correlation column compares each estimate with the pooled **radiance** reference. These are material measurements before lighting and reconstruction.

| Bark positions | Pigment error | Pearson correlation |
|---|---:|---:|
| Jittered primary | 32.57% | 0.514 |
| Four | 12.28% | 0.779 |
| Sixteen | 5.27% | 0.824 |
| 1,024 | By definition zero | 0.833 |

For these same 237 observations the live seed-1 radiance error fell from 34.00% to 21.60% with v61. The [coverage shader](../../../shaders/coverage.comp) samples the actual bark colour on each visible subray. It uses 16 samples on coarse bark above 4 mm per pixel. This allows neighbouring hits to help estimate illumination while preserving surface colour and branch depth.

On each of the six high-moment leaves, both the first 16 positions and the complete 32-position backlight pattern in v57 saw zero panel area. The high-moment threshold is a diagnostic in this scene's light units. It does not identify the cause by itself. A separate bit-reversed sequence resolves direct panel openings in four of these pixels.

| Frame | Pixel x, y | Seed-1 live Y | Reference Y | Panel area at 131,072 probes |
|---:|---|---:|---:|---:|
| 25 | 211, 68 | 0.1646 | 0.3729 | 0.695% |
| 67 | 239, 68 | 0.0303 | 0.1302 | 0 observed |
| 118 | 272, 33 | 0.0549 | 0.1958 | 0.102% |
| 124 | 255, 68 | 0.0556 | 0.7301 | 2.210% |
| 124 | 254, 74 | 0.0706 | 0.4928 | 1.041% |
| 125 | 253, 74 | 0.0952 | 0.1048 | 0 observed |

A zero count leaves smaller openings and bright indirect paths possible. The geometry test measures which positions can see the panel. It does not assert that the shader accepted any particular coverage result. For subsequent builds, check the four resolved gaps separately from the other two. A refinement rule triggered only by finding mixed coverage in the first 16 positions cannot recover those four.

At v61, the room contributes 7.845 percentage points of the overall error, bark 6.068 and leaves 2.813. Even perfectly matching the four resolved gap pixels would recover only 1.63 points on this mask. With room error held fixed, the tree would need to reach 6.17% to meet the combined 10% target. Keep testing the room and bark alongside the backlit leaves.

## Reproduce

From the repository root with Python and NumPy, analyse the archived folders under `out/takeover`. This command reads existing films and writes a small JSON report. Each row of `gaps` includes the luminance from each `--compare` build at that exact pixel. Omit `--geometry --dense 131072` to skip the CPU intersections. The command `python tools/check_tree_reveal.py v57 --compare v61` needs only both live films and the two v57 references.

```powershell
python tools/check_tree_reveal.py v57 --repeat v57s65537 v57s131073 v57s196609 `
  --channels v57dir v57ind v57spec --no-coverage v57no --compare v58 v59 v60 v61 `
  --geometry --dense 131072 --out out/tree_bias/results.json
```

For fresh captures, prepare the [walk fixtures](takeover.md) and two native release executables from the revisions above. The following PowerShell example uses a new directory and omits the intermediate builds. The executable names are local aliases for those builds. The full control set needs about 7 GB of free disk space.

```powershell
$d = 'out/tree-test'
$a = 'out/motion/v57.exe'
$c = 'out/motion/v61.exe'
python tools/check_takeover.py "$d/v57" --run $a --leaf-normals surface --adapter NVIDIA --spp 4096
if ($LASTEXITCODE) { throw 'Baseline capture failed' }
$common = @('out/grain/grain.json', '--elder', 'fixtures/elder/V01.treegen',
            '--leaf-normals', 'surface', '--width', 320, '--height', 180,
            '--validate', '--micromap', 'auto', '--depth', 12, '--exposure', 1.65,
            '--reinhard', '--adapter', 'NVIDIA')
& $a @common --sequence "$d/v57/referenceB" --route "$d/v57/reference.json" `
  --record reference --seed 530000 --samples 8192 --batch 8
if ($LASTEXITCODE) { throw 'Second reference failed' }

function Save-TreeControl($exe, $name, $seed = 1, $display = 'final', $coverage = 4) {
    & $exe @common --sequence "$d/$name/live" --route "$d/v57/live.json" `
      --record analysis --temporal --seed $seed --samples 1 --nee 16 --bounce-nee 8 `
      --coverage $coverage --display $display
    if ($LASTEXITCODE) { throw "Capture failed for $name" }
}
foreach ($seed in 65537, 131073, 196609) { Save-TreeControl $a "v57s$seed" $seed }
Save-TreeControl $a v57dir 1 direct
Save-TreeControl $a v57ind 1 indirect
Save-TreeControl $a v57spec 1 glossy
Save-TreeControl $a v57no 1 final 0
Save-TreeControl $c v61
python tools/check_tree_reveal.py v57 --root $d --repeat v57s65537 v57s131073 v57s196609 `
  --channels v57dir v57ind v57spec --no-coverage v57no --compare v61 `
  --geometry --dense 131072 --out "$d/results.json"
```

The checker rejects overlapping seed ranges, differing primary guides, changed camera or light poses, different blade profiles, and display controls with changed raw films. It reports raw-film equality for comparison builds. Check any new shader's probe pattern against `test_points()` before attributing a missed opening to that build. The current CPU patterns deliberately preserve the v57 backlight and v61 bark tests.
