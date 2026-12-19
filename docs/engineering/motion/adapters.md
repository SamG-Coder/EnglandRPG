# Phase 2B · Same walk on two graphics adapters

The [device comparison](../../../tools/check_adapters.py) exposed false shadows in the neutral studio behind the elder. In the first pose, 231 samples lit on the RTX 5080 were black on the Radeon. Each was a clear path to the panel. After the [shadow fix](../../../shaders/visibility.glsl), every one of those samples recovered. The full tree still shows occasional different leaf and bark intersections across adapters.

The tests run the actual Vulkan compute and ray-query pipelines with synchronization validation enabled. Both adapters are in the same Windows machine. Each pair uses identical camera bases, motion, light, seed 1, per-pixel settings and geometry counts. There is one new camera path per pixel per frame. These are short, small correctness tests. Neither adapter supplies ground truth for the other, and the timings have no performance significance.

## What blocked the light?

The [standalone V01](../elder/README.md) has a matte grey surface labelled `Sweep` behind and beneath the tree. Running with a one-vertex cap isolates direct illumination. Restrict this comparison to the 516,749 samples where **both** primary rays hit Sweep. Count linear luminance Y above 0.01 on one device and below 0.00001 on the other.

| Experiment | RTX lit, Radeon dark at frame 0 | Same direction over 24 frames | Radeon lit, RTX dark over 24 frames |
|---|---:|---:|---:|
| v40 baseline | 231 | 1,086 | 2 |
| v41 excluding the panel from shadow traversal | 231 | 1,086 | 2 |
| v42 moving the origin 25 µm along the geometric normal and aiming again | 89 | 392 | 1 |
| v43 retesting only a source-triangle hit | 0 | 0 | 2 |
| v44 shared traversal implementation | 0 | 0 | 2 |

The first frame has zero wind, so the independent CPU test can use the original tree. It rebuilds the camera direction and the first stratified panel point, taking the primary range and normal from the film. All 231 suspect segments had their largest direction component along negative X. Of these, 42 missed the entire tree bounds, 143 crossed no triangle and 46 touched only transparent parts of leaf cards. The direct Lambertian calculation agreed with the lit result to within 0.00001 Y for all 231. The [triangle and alpha test](../../../tools/check_foliage_rays.py) also confirmed 126 selected clear segments and 126 blocked segments, including 108 leaf and 18 wood blockers. The CPU probe covers the tree at rest and the direct connection only.

A shadow ray leaving a planar triangle may numerically hit that same triangle. When that happens, the fix traces the entire segment again, rejecting only that primitive and keeping all other blockers, including alpha cutouts. The panel remains in traversal. All 1,086 lost samples recovered on the Radeon to within 0.00000014 Y of the original RTX samples. The original and fixed Radeon primary records were byte-identical. This treatment also costs work. At depth 12 the elder run counted 1,052 additional shadow queries on the RTX and 5,265 on the Radeon.

The two opposite disagreements survive in frames 13 and 18 at (254, 51) and (228, 141), with zero-based (x, y) from the upper left. A separate sensitivity calculation using the [wind equations](../../../shaders/deform.comp) puts a leaf near the 0.43 alpha threshold in each ray. An origin shift of at most 2 µm can change the decision. This suggests an edge sensitivity. It does not establish the exact arithmetic used by either adapter.

## Full paths and motion

The slit is 192 × 128 over 12 poses. Glass, standalone elder and the [combined opening](../combined/README.md) each use 256 × 144 over 24 poses. The slit, glass and combined rows are the **v40 baseline**. Only the elder was repeated here at full depth after the fix. The v43 and v44 elder recordings match byte for byte at both depths on each adapter, including the display and ray counts.

| Case | Pixels over all poses | Different primary tags | Same tag, range differs >1 mm | Motion p99.9 / peak (px) | Links |
|---|---:|---:|---:|---:|---:|
| Slit | 294,912 | 0 | 0 | 0.0081 / 0.0081 | 187,102 |
| Glass | 884,736 | 0 | 0 | 0.0039 / 0.0040 | 757,431 |
| Elder, both revisions | 884,736 | 5 | 5 | 0.0022 / 1.4190 | 463,503 |
| Opening with elder | 884,736 | 0 | 3 | 0.0078 / 0.7154 | 646,169 |

The primary tag identifies a part and its flags. Different leaves can have the same tag. Among equal, nonempty tags, the largest range discrepancy is 1.827 m in the tree and 0.106 m through the opening. Motion compares the two screen-space displacement vectors in Euclidean pixels at these equal-tag hits. The large outliers matter even where the percentile is small.

The next table includes **all** pixels for relative RGB L2, Y bias and the luminance tail. Compute L2 against the RTX film and signed bias as the sum of Radeon minus RTX luminance divided by the RTX luminance sum. All values precede exposure and display conversion. Each entry gives **raw / reconstructed**.

| Case | RGB L2 | Y bias | Peak absolute ΔY | Pixels with absolute ΔY > 0.1 | Linked difference |
|---|---:|---:|---:|---:|---:|
| Slit | 0.00092% / 0.01040% | −0.00001% / +0.00005% | 0.00486 / 0.10392 | 0 / 1 | 0.00072% / 0.00181% |
| Glass | 0.04481% / 0.07199% | −0.00014% / +0.00012% | 0.06196 / 0.05930 | 0 / 0 | 0.00036% / 0.00336% |
| Elder v40 | 4.74895% / 1.63895% | −0.27289% / −0.27418% | 0.89740 / 0.87462 | 1,083 / 21 | 0.75717% / 0.29141% |
| Elder v43 / v44 | 1.17849% / 0.46437% | −0.01543% / −0.01385% | 0.24741 / 0.29120 | 8 / 1 | 0.12288% / 0.06863% |
| Opening with elder | 0.12411% / 0.06050% | +0.00080% / +0.00044% | 2.06603 / 1.18357 | 134 / 23 | 0.83040% / 0.58482% |

The linked difference measures how much the **difference between devices** changes from one frame to the next. Both must reproject onto the same preceding pixel and pass [surface validation](../../../tools/check_motion.py). At both ends require a non-emitter interior, matching tag and range within 1 mm, reconstructed channel maxima below 1 and four agreeing neighbours. Sum the absolute changes, then divide by the sum of current RTX luminance floored at 0.01 per sample. This excludes silhouette events. A shared trail or shared noise can give a zero difference even though both films are wrong. The [reference-film tests](measurement.md) address that separate question.

At depth 12 the remaining eight large raw elder disagreements include three on the sweep, one on a leaf, two on bark and two with different primary tags. The remaining large reconstructed discrepancy is a leaf at frame 23, (50, 1), Y 0.686 vs 0.395, despite raw values 0.80079 vs 0.80083. The strongest combined reconstructed difference is at frame 20, (114, 55), Y 11.92 vs 13.10. The bright panel dominates the full-frame denominator in this case. Over shaded interiors alone, mean absolute Y difference with the 0.01 floor measures 0.408% raw and 0.327% reconstructed.

## Working set

The RTX 5080 reported driver 2584739840 and a device-local budget of 15,209 MiB. AMD Radeon(TM) Graphics reported driver 8388961 and a device-local budget of 10,251.09 MiB on shared memory. These are the Vulkan budget readings during these captures. They do not imply that the integrated device has dedicated memory of that size. Entries give **peak tracked buffer allocations / final reported device-local usage**, in MiB. A final reading after temporary allocations were released can be lower than the earlier peak.

| Case | RTX | Radeon |
|---|---:|---:|
| Slit | 10.65 / 97.73 | 10.63 / 9.51 |
| Glass | 18.51 / 107.29 | 20.91 / 19.21 |
| Elder | 89.17 / 160.98 | 147.36 / 128.17 |
| Opening with elder | 471.53 / 372.61 | 701.83 / 401.25 |

Automatic [opacity masks](../foliage/mask.md) selected level 5 on the RTX and ordinary shader testing at level 0 on the Radeon. On v40, forcing level 0 on the RTX preserved every film byte and per-frame ray count in the two tree cases. The inter-device differences therefore persisted without any micromap.

## Reproduce

Use the [analysis checker](../../../tools/check_adapters.py) from the project root with Python and NumPy. Build each revision in its own checkout. The baseline corresponds to `935b0ba` and the cleaned fix to `e0d34c4`. The standalone captures need only the supplied fixtures. The combined recording also needs the [BlenderCLI map export](../grain/README.md). Choose a new output location per build. This example compares a fresh pair of full runs plus the first-pose shadow diagnostic.

~~~powershell
$exe = 'target\release\englandrpg.exe'
$folder = 'out\adapters'
foreach ($gpu in 'NVIDIA','AMD') {
    $common = @('--adapter',$gpu,'--validate','--temporal','--record','analysis','--micromap','auto')
    $size = @('--width','256','--height','144','--frames','24')
    & $exe fixtures/slit/slit.json @common --sequence "$folder/$gpu/slit" --width 192 --height 128 --frames 12 --nee 4
    & $exe fixtures/optics/glass.json @common @size --sequence "$folder/$gpu/glass"
    & $exe fixtures/elder/V01.treegen @common @size --sequence "$folder/$gpu/elder" --exposure 0.75
    & $exe fixtures/elder/V01.treegen @common @size --sequence "$folder/$gpu-d1/elder" --exposure 0.75 --depth 1
    & $exe out/grain/grain.json @common @size --sequence "$folder/$gpu/combined" --elder fixtures/elder/V01.treegen --nee 16 --bounce-nee 8 --exposure 1.65 --reinhard
}
python tools/check_adapters.py "$folder/NVIDIA" "$folder/AMD" --out "$folder/report.json"
python tools/check_adapters.py "$folder/NVIDIA-d1" "$folder/AMD-d1" --sweep --probe
~~~

For the original slit on AMD, `--micromap` was omitted. That scene contains no masked geometry. To check the same-device control, record the two NVIDIA tree cases again under `$folder/NVIDIA0` with `--micromap 0` and add `--control "$folder/NVIDIA0"` to the first checker command. Select `--case elder` to grade just the fixed tree. The checker rejects mismatched poses, lighting, seed, sampling settings, geometry counts, update schedules and incomplete ray totals. It cannot infer the executable or asset contents from the recording alone. Keep the build, inputs and their hashes with any new comparison.
