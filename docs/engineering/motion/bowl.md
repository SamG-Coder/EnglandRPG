# A turn past the bowl and jug

Follow [the takeover](takeover.md). Watch just inside the bowl lip as the camera turns at poses 58–59. The far side catches light through the opening. A dark strip lies below it. Two samples can belong to the same piece of wood and have similar normals while sitting on opposite sides of that strip.

## Where the light came from

At pixel (1538, 915) on pose 58 the original reconstruction gave linear luminance 0.05145. The independent 4,096 and 8,192 path runs pooled by path count gave 0.00956. Before the spatial filter, the direct term alone already reached 0.02825. Extra samples of the pixel boundary could do little to fix this.

Tracing the history at (1557, 914) on pose 59 found a jump from (1541, 915) on pose 58 to (1523, 915) on pose 57. The previous tangent plane accepted a point on the bowl 66.63 mm away. The residual in the previous normal direction was 5.85 mm, inside the 7.4 mm tolerance. In the current direction the same point missed by 15.42 mm. In two twelve-step CPU reconstructions, testing both planes at range changes above 1.2% removed every history link crossing more than 20 mm. The GPU result at (1538, 915) on pose 58 became 0.01150.

[Reprojection](../../../shaders/reproject.comp) applies the second plane only on static primary surfaces. It uses a 0.28 mm absolute floor and the same 0.35% relative tolerance. Glass, the elder, moving rigid parts and tracked secondary points have different motion and normal conventions. They keep their own checks. No scene part number, pixel coordinate or camera time controls the shader.

## Test on the original seated study

The two executables were the original walk (`ee053b00c0303a7`) and a trial changing only this part of the reconstruction (`e1804227b7c3cdc`). These are SHA-256 prefixes. Both use the prior material response, native 1920 × 1080, one jittered camera path, 16 direct and 8 secondary light proposals, coverage 4 and depth 12. The later [room response](../grain/response.md) and [bevel](../grain/post.md) need their own references.

The [check](../../../tools/check_bowl_lip.py) selects a primary Bowl hit with four cardinal Bowl neighbours, and a Bowl sample over 40 mm nearer within six axial steps. Each long reference centre must be darker than 60 display levels, the pair must agree within five, and the pooled cross must span less than 15. The selector never sees the reconstructed colour. Display errors use the viewer curve, exposure 1.65, and continuous 0–255 luminance. The paired region covers a 310 × 97 window from (1470, 865) on poses 58, 59 and 67.

| Measurement | Original | Two planes |
|---|---:|---:|
| 93 dark sites, mean absolute error | 40.513 | 5.573 |
| Sites over 20 / over 40 levels | 85 / 54 | 0 / 0 |
| Whole window, mean absolute / RMS | 2.027 / 3.860 | 1.938 / 3.284 |
| Window error in change from 58 to 59 | 2.832 | 2.677 |
| 863 dark sites in 18 full frames, mean absolute | 11.718 | 4.205 |
| Those sites over 20 / over 40 | 174 / 67 | 6 / 0 |
| Full frames, all Bowl / all Crop mean absolute | 3.396 / 3.333 | 3.250 / 3.313 |

The three paired poses matched bitwise on raw light, hit data and guides. At held pose 181 the packed previous position differed at 123,368 pixels. The strict comparison correctly rejected the 18-pose pair. Independent runs produced identical selection hashes at every pose, identical raw light and guides and a mean reference split of 1.796 levels on the full-frame selection. The full-frame rows above use those separate runs.

Across [the continuous turn](continuous.md) the 15,347 newly visible interior Bowl samples improved from 11.051% to 9.084% normalised absolute error. The Opening moved from 5.042% to 5.063% and the 2,358,162 interior observations together moved from 8.660% to 8.657%. These are separate replays. Raw words differed on 22 frames and previous positions on 19. The room-wide difference is small compared with the local effect.

```powershell
python -B tools/check_bowl_lip.py out/hd1920/v147 --compare out/hd1920/v314 --refs out/hd1920/reference out/hd1920/referenceB
python -B tools/check_bowl_lip.py out/hd1920/v314 --refs out/hd1920/reference out/hd1920/referenceB --full --frames 24 25 58 59 67 68 77 78 88 103 104 117 118 124 125 170 181 182
python -B tools/test_bowl_lip.py
```

The paths above identify local research captures. Use the corresponding analysis and two reference directories on a fresh replay. The default comparison requires the same seed, response, route and all three input planes.

## The jug has a different failure

A reflected image can cross a jug even when the primary point stays in view. A negative history key belongs to a tracked reflection. Ordinary surface history may retain diffuse light there, but has no right to inherit that virtual image as ordinary gloss. The specular weights and age now follow their own valid contributors. [Coverage](../../../shaders/coverage.comp) also chooses the side of a smooth triangle with the same geometric normal as the primary trace.

If the eye falls below the mapped coating hemisphere, the present projected GGX term is zero. The [trace](../../../shaders/trace.comp) marks this case in the existing reflection record. Reprojection clears only that history and the [wavelet passes](../../../shaders/atrous.comp) keep its primary glossy value zero. A legal view with an ideal reflection below the geometric horizon can still scatter through a rough lobe. It keeps its light.

On the seated scene with the revised response, a separate CPU ray cast used the recorded jitter, part identity and range within 0.5 mm, untextured props 14–17 and mapped eye cosine below −0.0003. Across poses 58, 59, 117, 118, 124 and 125 it found 176 qualifying primaries. All three trials matched the original raw, hit and guide words. The isolated glossy display at coverage zero measures the primary before subpixel integration.

| Reconstruction | Positive primaries of 176 | Sum of linear Y | Jug at 118, (1275, 671) |
|---|---:|---:|---:|
| Original history | 173 | 2.48329 | 0.05310 |
| Split virtual history and consistent side | 173 | 2.00157 | 0.02904 |
| Also reject empty coats and test both planes | 0 | 0 | 0 |

At the preceding pose (1258, 671) the mapped cosine was +0.09735 and the final primary glossy luminance was 0.09346. At 118 the cosine was −0.00514. Coverage four still gave 0.00044 there. Other camera probes within a pixel may legitimately see a reflecting surface. The zero test applies only to the primary. It does not establish correct energy at every mixed edge.

## When the centre and the rest of the pixel disagree

A primary without a coating contribution cannot stand in for a neighbouring ray that sees the glaze. The original primary fix left a dark hole at (1359, 673) on pose 125. Its own mapped eye cosine is −0.023. All four initial coverage samples see the jug on the positive side of the coating, at cosines between 0.056 and 0.278. Reusing the centre made the whole glossy pixel black.

[Coverage](../../../shaders/coverage.comp) now compares a probe's projected coating side with its donor. On opaque props with vertex normals and roughness the shader can make that decision without a texture read. It retains the donor's diffuse bounce, requests independent direct connections on opposite sides and keeps even one mismatched probe in the group. A change in coating visibility between neighbouring primaries also triggers coverage on smooth shiny surfaces. Mapped materials still need a separate normal lookup to make the same comparison.

A tight lobe can fall between the sixteen light proposals. The [support pass](../../../shaders/support.comp) also draws sixteen visible microfacet normals on qualifying static sharp probes. It weights the two ways of reaching the panel with the power heuristic, using the conditional glossy density and the mixture of the portal and the whole area. Only the shared direct coat is weighted this way. The matte term keeps its original area estimate. The raw path and the primary history are unchanged.

On the rounded room with V01, the [CPU check](../../../tools/check_coat_motion.py) projects every triangle of the four props, traces their bounding regions through the moving scene, then reconstructs the shading frames from the actual corners and barycentrics. It checks the complete path, light, camera, seed, material profile and six retained poses. The range test rejected one observation and the normal and material check rejected one more. Of 232,366 eligible hits, all 176 with no possible primary coat had exactly zero glossy contribution at coverage zero in both runs. Of 1,905 legal views with the ideal reflection below the geometric horizon, 1,903 remained positive.

| Pose and pixel | Glossy with original coverage | Glossy with revised coverage | Independent direct coat, CPU |
|---|---:|---:|---:|
| 118 · (1275, 671) | 0.00044 | 0.20865 | 0.20938 |
| 124 · (1374, 671) | 0.57795 | 0.50571 | 0.59399 |
| 124 · (1375, 672) | 0.42561 | 0.37241 | 0.63068 |
| 125 · (1359, 673) | 0 | 0.62361 | 0.70360 |
| 125 · (1356, 670) | 0 | 0.45798 | 0.50628 |

The numbers are scene-linear Y. The independent estimate integrated visible-normal reflections toward the emitter over the pixel in twelve scrambles of 65,536 camera and directional samples. It excludes indirect gloss and gives a useful lower bound in expectation. It does not predict individual finite-sample results. Both pose 124 sites remain too dim. Retaining the rest of the glossy return during a contact refresh is a separate problem.

In a second test of the final colour across sixteen poses, the jug's normalised absolute error went from 17.15% to 16.48% against the pooled 4,096 and 8,192 path controls. Display error went from 2.67 to 2.65 levels. All eighteen saved poses including the two holds matched on raw light, hits and guides. The executable prefixes are `f06d59e7571c4c7` and `cbe8efa6c6369a4`.

To repeat the support test, use the [takeover camera file](takeover.md) and a prepared rounded room. The viewer writes only selected frames but evaluates the intervening steps.

~~~powershell
$exe = 'out/EnglandRPG.exe'
$scene = 'out/rounded/grain.json'
$embree = 'D:\BlenderCLR\install\blender.shared'
foreach ($c in 0,4) {
    $film = "out/coat-$c"
    & $exe $scene --elder fixtures/elder/V01.treegen --leaf-normals surface --micromap 5 `
        --route out/takeover/seated/live.json --sequence $film --record analysis --temporal `
        --width 1920 --height 1080 --keyframes 58,59,117,118,124,125 --depth 12 --seed 1 `
        --display glossy --coverage $c --nee 16 --bounce-nee 8 --exposure 1.65 --reinhard --validate
    if ($LASTEXITCODE) { throw "Native capture failed at coverage $c" }
    python -B tools/check_coat_motion.py $film --scene $scene --embree $embree
    if ($LASTEXITCODE) { throw "Glossy check failed at coverage $c" }
}
~~~
