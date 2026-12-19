# A contour across the fruit

Follow the [walk](walk.md) to 5.033 seconds. Open [frame 302](walk-302.png) at native size. In v147 the left side of the top red apple has an irregular dark boundary. At (989, 704), the pixel and its right neighbour have RGB values (60, 25, 5) and (74, 38, 18). They land on the same triangle. The geometric surface faces entirely away from the light at both points. The interpolated glossy fraction crosses 0.03, which the preview used to select its geometric shadow test. The discontinuity is visible even without a material edge or new source of light.

## Identify the pairs

[The checker](../../../tools/check_surface_seams.py) uses the seated room, full V01 elder and the same 60 Hz trajectory as the movie, including its one-second lead-in. It follows the first 365 steps and retains 360–364, corresponding to film frames 300–304. It independently casts the jittered primary rays in a 400 × 315 rectangle starting at (870, 604). Neither the moving shutter nor the crown enters the rectangle. Disagreeing part IDs or ranges more than 1 mm apart are excluded. More than 0.1% disagreement fails the test.

Consider horizontal and vertical fruit pairs on the same smooth surface, less than 1 mm apart in range with interpolated normals having dot product above 0.998. Use the maximum signed height of the four light corners above the actual triangle to classify shade. The five groups record shaded pairs crossing 0.03, the same-triangle subset, shaded controls, lit crossings and changes in geometric shadow. A pair is chosen before inspecting its radiance.

On film frame 302, 495 shaded crossings on the same triangle had a mean absolute luminance step of **2.554** display codes in the native RGB bytes. The 15,824 shaded controls averaged **0.687**. That comparison identifies a suspect contour. It includes real texture changes as well as filtering errors.

## Compare with the light at the same instant

~~~powershell
python -B tools/test_surface_seams.py -v
$env:OPENBLAS_NUM_THREADS = '1'
$library = 'D:\BlenderCLR\install\blender.shared'
python -B tools/check_surface_seams.py before --embree $library --exe out/EnglandRPG.exe --references --output out/skin/before.json
~~~

Use a trusted [Embree library](occlusion.md) and a freshly prepared build. The two independent frozen films have 4,096 and 8,192 samples per pixel. Pool their linear RGB by sample count, then apply +1.65 stops, the Reinhard curve and the sRGB transfer before measuring luminance in 0–255 codes. Leave the transformed values unrounded. The error of a pair is the absolute difference of its two **signed** steps, live and reference. Reversing an edge of equal size still counts as an error. The report also compares the two references directly and measures all fruit pixels in linear light with a 0.01 floor.

For a change confined to reconstruction, use a second build with the same paths and guides.

~~~powershell
python -B tools/check_surface_seams.py after --embree $library --exe out/EnglandRPG.exe --control before --output out/skin/after.json
~~~

Omit `--exe` to regrade. Use a fresh `--root` and new references when changing the material, scene or light model. A change to the tree can affect the fruit via a bounce or shadow even when the camera faces the table.
