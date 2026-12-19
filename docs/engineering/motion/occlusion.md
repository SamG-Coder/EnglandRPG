# When a surface actually comes into view

The [takeover](takeover.md) is a demanding player turn. The established [sample-grid measurement](measurement.md) asks whether the preceding **recorded sample** was on a nearer object. Jitter moves that ray. It can hit a neighbouring leaf even when neither camera nor scene moved. The original v82 film returned 1,235 interior age-four observations in the final eight stationary poses. Keep that test to measure the cost of reconstructing a moving sample grid.

The [second measurement](../../../tools/check_occlusion.py) asks when the same point on the actual surface first became visible. It includes an opening within a single object, such as two branches with the same material and part number. Neither the rendered brightness nor the filter's estimate of history decides whether the point was visible.

## Geometry check

1. Trace from the current eye through the centre of each pixel. Preserve the triangle and barycentric coordinates. Apply the alpha cutout at every leaf intersection, continuing through holes.
2. Pose the same vertices at each of the five preceding frames. Apply the shutter rotation, light motion and the [independent CPU wind model](../../../tools/check_tree_reveal.py). At each prior eye test the ray to the exact point on the prior triangle. Reject positions outside the recorded frustum.
3. Require the same triangle within 1 mm of the expected distance through the fourth earlier frame. For a reveal at age four, a different triangle must be over 20 mm nearer on the fifth earlier frame. Exclude uncertain contacts. A different part number is optional.
4. On the held frames require identical centre tags, no newly exposed points and no age-four exposures. Calibrate a separate set of rays with the actual jitter against native part numbers and depths. The two queries have different jobs.
5. Apply the existing interior brightness test to pooled linear references. The four adjacent **centre** hits must agree on the part and the shading classification. Sum absolute luminance error and divide by summed reference luminance with a 0.01 floor per observation. The reported reference standard error is the sum of the individual estimates over that denominator. Use it to judge the noise in individual references. Errors on the route can be correlated.

The full test checks 15 moving poses and eight later poses at rest. Sparse captures use the same moving poses and the last two controls. Each test uses all six required geometry snapshots for each measured pose. Supported film sizes are 320 × 180, 960 × 540 and 1920 × 1080. The [optional Windows binding](../../../tools/embree_cpu.py) targets a specific local 64-bit build of Embree 4.4.1. It verifies the exact library before assuming the packet layout and tests a triangle with known intersections before loading the room. The game has no dependency on this diagnostic. No DLL is distributed here.

## Exposure after four frames

[Revised board](../grain/seating.md), V01 with surface normals, v86 executable `7FFA09CA5DE20BF392483E74B99EBE05C97FA7B5198F29DEF5A759E1E3F82FCE`, NVIDIA RTX 5080, live seed 1, depth 12, 16 and 8 light proposals, coverage 4, micromap level 5, 4,096 plus 8,192 independent native reference paths. The motion and pose checks used 9,874,099 CPU rays with 1,129,225 transparent intersections. The jitter calibration found two part discrepancies and two other ranges over 1 mm apart among 1,324,800 rays on v85. The v86 grade reused that geometry. All eight held poses had zero geometric reveals at onset and at age four.

| Interior observations | Count | Absolute | Bias | Reference SE |
|---|---:|---:|---:|---:|
| All | 2,899 | 16.95% | −2.15% | 3.17% |
| Previously a different part | 2,739 | 14.58% | −1.23% | 2.80% |
| Previously the same part | 160 | 32.38% | −8.14% | 5.58% |
| Room | 2,353 | 8.25% | −0.02% | 2.27% |
| Bark | 225 | 15.96% | −4.35% | 2.80% |
| Leaf | 321 | 33.63% | −4.28% | 5.12% |

The subsets overlap. Bright panel pixels have a different scale. At 214 points where the upright revealed the panel the error was 0.39%. The overall interior result exceeds the proposed 10% criterion. The largest errors are on the elder. At frame 117, pixel (277, 29), the v85 measurement was 0.354 against 0.092. Varying the live path seed across 1, 65537, 131073 and 196609 gave 16.95% to 18.87% overall on v85. These low-resolution films diagnose the renderer under a wide footprint. The [tree lighting study](tree-return.md) repeats the experiment at native display resolution and compares four live seeds at this wider footprint.

## Reproduction

Use a prepared room, fresh output directories, Python 3.11 or later and NumPy. The first Python command records the live analysis and reference A. The next renderer invocation records B. The two grades can then be repeated without the renderer. Supply the trusted absolute folder containing the verified Embree library for the first trace. To rescore the same lens, motion and geometry, replace `--embree ...` with `--reuse out/occlusion/check` and give the check a new destination.

~~~powershell
$scene = 'out/seated/grain.json'
$exe = 'out/EnglandRPG.exe'
python tools/check_takeover.py out/occlusion/films --scene $scene --run $exe --leaf-normals surface --adapter NVIDIA --spp 4096
& $exe $scene --elder fixtures/elder/V01.treegen --leaf-normals surface --micromap auto --sequence out/occlusion/films/referenceB --route out/occlusion/films/reference.json --width 320 --height 180 --exposure 1.65 --reinhard --depth 12 --record reference --seed 530000 --samples 8192 --batch 8 --validate --adapter NVIDIA
python tools/check_takeover.py out/occlusion/films --scene $scene --grade --leaf-normals surface --also out/occlusion/films/referenceB
python tools/check_occlusion.py out/occlusion/check --scene $scene --live out/occlusion/films/live --reference out/occlusion/films/reference --also out/occlusion/films/referenceB --embree 'D:\BlenderCLR\install\blender.shared'
~~~

The geometry key covers the scene and binary mesh, the TreeGen pack, the resolution and all recorded poses, axes and light parameters. Changing any of those requires a new trace. Regenerate the lighting references when a map, sampling law for the reference, or material changes. A stored file path does not verify unchanged pigments.

## Native resolution and disk use

Use the same route JSON files from the preceding example. A retained analysis frame costs 68 bytes per pixel. Keeping 18 of 183 frames at 1920 × 1080 reduces the payload from 25.80 GB to 2.54 GB. Frame 170 is available to inspect the start of the hold. Only the 15 moving checks and frames 181 and 182 enter the sparse score. The renderer traverses every pose and advances all filter history. Its report records indices in `keyframes` and leaves the ray totals of skipped frames null. The reference still has 16 complete poses.

~~~powershell
$opts = @($scene, '--elder', 'fixtures/elder/V01.treegen', '--leaf-normals', 'surface', '--micromap', '5', '--width', '1920', '--height', '1080', '--depth', '12', '--exposure', '1.65', '--reinhard', '--validate', '--adapter', 'NVIDIA')
$keep = '24,25,58,59,67,68,77,78,88,103,104,117,118,124,125,170,181,182'
& $exe @opts --sequence out/hd/live --route out/occlusion/films/live.json --temporal --nee 16 --bounce-nee 8 --record analysis --keyframes $keep
python tools/check_occlusion.py out/hd/masks --scene $scene --live out/hd/live --trace-only --embree 'D:\BlenderCLR\install\blender.shared'
& $exe @opts --sequence out/hd/refA --route out/occlusion/films/reference.json --record reference --samples 4096 --batch 8 --seed 230000
& $exe @opts --sequence out/hd/refB --route out/occlusion/films/reference.json --record reference --samples 8192 --batch 8 --seed 530000
python tools/check_occlusion.py out/hd/grade --scene $scene --live out/hd/live --reference out/hd/refA --also out/hd/refB --reuse out/hd/masks
~~~

At 1080p a stationary control exposed three false positives. A point reconstructed from the rounded barycentrics was 0.17 to 0.87 micrometres off the original ray. That was enough to cross a leaf silhouette. Version 2 starts at the exact ray times its range and uses barycentrics only on **vertex displacements** from that frame. The retrace still runs on held frames. At 320 × 180, all 23 full masks survived the change bit for bit. All 18 retained buffers, ray counts and the 183 pose records matched a full capture of the same build. Both grades gave 13.5917% on that intermediate build.

The sparse 1920 × 1080 CPU test used 251,712,229 rays with 24,072,153 transparent rejections. At native jitter, 42 of 35,251,200 rays differed in part and 40 others differed by over 1 mm. The two stationary controls gave zero false reveals. Reusing a mask validates its format, dimensions, tested poses, geometry key and content hash. Retrace when upgrading from the first version or changing between sparse and full controls.
