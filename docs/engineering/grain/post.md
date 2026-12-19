# The near post in motion

In the [rear view](crosscheck.md), two rays a pixel apart meet different facets of a timber corner only about 10 cm from the eye. The original 9 mm quarter-round uses two straight chords. At row 210, moving from column 420 to 421 changes the cosine between the eye direction and the geometric normal from 0.047 to 0.807. This matters when the shader checks which side of the face can see the panel. Changing the smooth shading normal cannot move the edge of a triangle.

## A controlled change to the mesh

The [BlenderCLI generator](../../../tools/blender/grain_post.py) replaces the first piece of the near upright with 32 chords per corner. The other timbers, the peg and the [fruit placement](seating.md) are unchanged. Keep the same section dimensions, tool marks, growth field and 113 stations. Each station has 180 perimeter samples, up from 60. The first attempt stretched the original wrap by up to 0.276 texel. The revised unwrap interpolates the distance between each pair of old positions, retaining both UVs at the meridian and the separate end grain. Use the original colour median and the two original cap averages so additional points on corners cannot retint the flat faces.

| Check | Seated | Refined |
|---|---:|---:|
| Native room vertices | 345,393 | 359,193 |
| Native room triangles | 667,788 | 694,908 |
| Triangles on the modified stock | 13,560 | 40,680 |
| Room and V01 triangles | 902,147 | 929,267 |
| Room and V01 vertices | 547,914 | 561,714 |

Every 32-bit word of the three vertex records at each of 654,228 unaffected triangles agrees. The [export check](../../../tools/check_rounded.py) also matches all 7,015 old records on the post by position, colour, roughness, gloss, chart and UV, allowing new normals. Welding the UV splits leaves a closed, oriented volume of 0.020157 m³. The floor samples and 181 collision rectangles match. Repeating the 183-step takeover, 120-step and 600-step tours and 720-frame film with preroll gave identical camera routes.

## Two adjacent rays

The [direct-light check](../../../tools/check_post_light.py) intersects the exported room at the centres of two pixels in the 448 × 448 rear view. The table reports direct scene-linear luminance using a 512 × 512 integration grid on the actual finite panel. Halving the grid width changed each result by less than 0.001. The first row retains the original mapped response. The projected test restricts reception to the geometric hemisphere and limits the contribution from tilted microfacets.

| Receiver | Mesh | (420, 210) | (421, 210) | Absolute step |
|---|---|---:|---:|---:|
| Original | Seated | 0.35401 | 0.28437 | 0.06964 |
| Original | Refined | 0.35393 | 0.33820 | 0.01573 |
| Projected | Seated | 0.40451 | 0.08606 | 0.31845 |
| Projected | Refined | 0.35839 | 0.34184 | 0.01654 |

At column 421 in the original mesh, discarding the post as a blocker would add 16,276 panel directions below the triangle. On the refined mesh it adds zero at either point. Both actual measurements keep the blocker. This diagnostic covers two first hits. Pixel integration, indirect light, moving silhouettes, timing and art review require separate evidence.

## Reproduce

Prepare the seated room first. From the repository root, with BlenderCLI and Python with NumPy, run

~~~powershell
$b = 'D:\BlenderCLR\install\blender.exe'
& $b tools/blender/grain.py out/rounded --seat-fruit --round-upright --cpu
& $b tools/blender/grain_check.py out/rounded --seat-fruit --round-upright
python -B tools/check_rounded.py --scene out/rounded/grain.json
python -B tools/check_post_light.py
~~~

Both independent exports agreed on the following SHA-256 digests.

| File | Digest |
|---|---|
| `grain.bin` | `baee919f201b67d2c4a89b3e2d4d11ea20579c7126c995b35fa6a53c14e79ad6` |
| `grain.json` | `5087fa0a4a608d478f4983a83e79d79031570e12000f25713cad9b8d9d291425` |
| `grain.maps` | `4a4a38f29cba16d102d9fad4223e010c08bd45677c621d85e153806d2778b416` |

Use `--scene out/rounded/grain.json` for [visibility](../motion/occlusion.md) and [continuous motion](../motion/continuous.md) with fresh raw references and a new cache. The earlier agreement on the path through the room does not imply identical visibility.

## Does the moving highlight belong on the curve?

A score over the rounded part alone can reward the wrong shape. At takeover frames 24 and 25 the right edge of the bright region can sit on the adjacent flat. Follow both projected tangents by scanline, including the camera jitter. The [gradient test](../../../tools/check_post_gradient.py) checks the part under every pixel and measures six pixels on either side of that second tangent. At 1920 × 1080 the entire curved band is 18–21 pixels wide. The twelve-pixel comparison covers 12,960 sites per pose. The two strips are disjoint in screen space. For the motion score, compare the change in displayed luminance at all 25,920 fixed addresses with the change in a matched pair of long references.

Pool 4,096 and 8,192 paths per pixel by their sample counts before applying the viewer curve at +1.65 EV. The split is the mean absolute difference between the two unpooled reference displays. The rise is the median across rows of the largest positive step. All four columns use levels on the 0–255 scale.

| Mesh, response and frame | Mean absolute error | Split | Live rise | Reference rise |
|---|---:|---:|---:|---:|
| Seated, original, 24 | 4.333 | 0.889 | 18.79 | 29.48 |
| Seated, original, 25 | 4.533 | 0.872 | 19.14 | 30.13 |
| Rounded, projected, 24 | 4.566 | 0.917 | 18.00 | 24.28 |
| Rounded, projected, 25 | 4.924 | 0.897 | 19.00 | 24.85 |

On the projected baseline in the rounded run the broad filter spreads the change across the corner. The mean absolute error in motion is 4.738 levels, with 103 errors over 20 and none over 40. The corresponding earlier seated result was 4.778, 585 and zero. Both the material law and the geometry changed between those films. Use the two-ray test above to isolate the mesh change. A narrower displayed highlight can be more faithful here. Check against the matching reference before reducing contrast.

~~~powershell
python -B tools/check_post_gradient.py out/postHD/v339 out/postHD/refA out/postHD/refB
python -B tools/check_post_gradient.py out/hd1920/v147 out/hd1920/reference out/hd1920/referenceB
~~~
