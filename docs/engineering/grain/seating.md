# Upper fruit support in the Phase 2B walk

**Optional placement study.** At the work board the red and yellow apples appear to float. The original [bowl generator](../../../tools/blender/aperture_board.py) lowered each upper apple onto the first surface below it, leaving about 0.25 mm of vertical clearance. Each stopped on the sloping side of a single apple. Gravity through the centre of either fruit would create a turning moment around that point. The [assembly check](../aperture/contacts.md) tested intersections and did not test this condition.

## What the two views show

The numbers below use generation order starting at zero. The lever is the horizontal distance between the fruit's centre of mass and its closest point to the support. Each fruit body is treated as a closed solid of uniform density, ignoring stem mass. Pixel distances project the two points of minimum three-dimensional separation through the recorded camera axes at 1600 × 900. They are distances between projected surface points, which can be hidden behind a fruit.

| Original fruit | Nearest support | Clearance in mm | Lever in mm | Frame 275 in px | Frame 413 in px |
|---|---|---:|---:|---:|---:|
| 0 | Bowl | 0.228 | 15.90 | 0.231 | 0.158 |
| 1 | Bowl | 0.214 | 20.51 | 0.275 | 0.162 |
| 2 | Bowl | 0.203 | 21.95 | 0.234 | 0.151 |
| 3 | Bowl | 0.207 | 21.06 | 0.127 | 0.113 |
| 4 | Bowl | 0.168 | 27.18 | 0.069 | 0.053 |
| 5 | Bowl | 0.250 | 9.42 | 0.221 | 0.166 |
| 6, upper red | 4 | 0.180 | 21.31 | 0.046 | 0.055 |
| 7, upper yellow | 2 | 0.217 | 16.95 | 0.257 | 0.159 |

The small clearance contributes less than a third of a pixel in either view. The missing second and third supports exist in the geometry before lighting or filtering. A denoiser can affect how much of a contact shadow survives. This geometry check cannot quantify that effect.

## Separate placement

The following **creative choice for the optical test** keeps five lower fruit fixed. Each translation moves the whole apple and its stem. The central apple moves just far enough to keep its stem clear of the red apple. The upper fruit then occupy the hollows between their neighbours. The saved coordinates are rounded to the native single-precision format.

| Fruit | ΔX in mm | ΔY in mm | ΔZ in mm | Supports | Distance inside nearest edge in mm |
|---|---:|---:|---:|---|---:|
| 5 | +8.000000 | −2.000000 | +0.189255 | Bowl | One contact |
| 6 | +16.774409 | −6.316045 | −23.803395 | 0, 4, 5 | 6.563 |
| 7 | −1.983199 | +18.819236 | −5.844255 | 2, 3, 6 | 9.240 |

The three closest points on each upper fruit define a triangle projected onto the horizontal plane. The last column measures how far the centre of mass projects inside that triangle. The six clearances span 0.04998–0.05003 mm. Their largest projected distances are 0.0631 px at frame 275 and 0.0361 px at frame 413. The central apple's lever decreases from 9.42 to 6.15 mm. Its stem clears the red apple by 0.387 mm.

These are geometric supports at a modelling tolerance. The check assumes a fixed base and treats those small clearances as closed. The lower apples still have only one nearby bowl contact each. Neither a complete gravity settling simulation nor stability during handling is established. The remaining [assembly problems](../aperture/contacts.md) still apply.

## Native contact shadows

| Geometry | Live, 16 previous and current camera poses in total | Frozen, 1,024 paths per pixel |
|---|---|---|
| Original | ![Red fruit above a visible gap](base-live.png) | ![Same discontinuity in accumulated light](base-reference.png) |
| Seated | ![Red fruit between supporting neighbours](seat-live.png) | ![Red fruit contact shading at higher samples](seat-reference.png) |

Each image shows the same 376 × 312 pixels beginning at (716, 416) of the 1600 × 900 film. Use the 50 Hz route at step 275, each placement in turn, v62 (`6076ef1`), V01 surface normals, level 5, 12 vertices, +1.65 EV, Reinhard and sRGB. Live uses steps 260–275 at seed 1, one path and 16/8 light proposals. Each reference uses just the final pose at seed 370000, one light proposal per vertex and no filtering. The frozen views still carry Monte Carlo noise. The mean absolute display difference across that crop is 3.32 codes per channel in the original arrangement and 3.30 codes in the seated arrangement. That small difference gives no useful ranking of the lighting quality. The visible change in support persists at high samples. The smooth live finish and soft contact shadows warrant further material work.

## Reproduce

From the project root, run the following commands with BlenderCLI. Both use the CPU and require no rendering. The first creates `out/seated/grain.blend`, `grain.bin`, `grain.json` and `grain.maps`. The second reopens the packed model and writes `out/seated/materials.json`. For a walk recorded with the same camera path, the optional last command also fills in the pixel distances.

~~~powershell
$b = 'D:\BlenderCLR\install\blender.exe'
& $b tools/blender/grain.py --seat-fruit --cpu
& $b tools/blender/grain_check.py --seat-fruit
& $b tools/blender/grain_check.py --seat-fruit --seat-views out/motion/movie/view57/report.json
~~~

The [checker](../../../tools/blender/grain_seating.py) tests all 136 pairs among eight fruit bodies, eight stems and the bowl on both versions. Only each fruit and its own stem intersect. Within 0.5 mm it evaluates vertex-to-face and edge-to-edge distances on the exported triangles. It checks packed positions, triangle order, colour and roughness against the native data. Substituting the original fruit coordinates back into the variant must reproduce the [published binary digest](materials.json). The header and map digests must match directly.

In the checked export, only the XYZ values of 2,706 vertices changed. The material study's camera, motion, lighting, normals, triangle indices, shape and colour data were retained. The new binary SHA-256 is `121e3374a7f5e77078620ac17ffb56e0237167de8b4a811e2b9ed48036e68e64`. Omitting the placement flag reproduces the original material study.
