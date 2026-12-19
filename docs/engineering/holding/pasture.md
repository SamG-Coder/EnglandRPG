# Short pasture at the edges of the settlement

At North Manor, look from the north end of the barn past the east corner of the working floor. The taller sheltered grass continues into lower, more open growth. Follow the lane downhill past the shared oven. The short bent runs on the outside of the slope leave the chalk and wheel beds visible. At St Martin's the short growth extends along both sides of the bank up to the south opening.

## Evidence and interpretation

**E · Evidence.** The [local planting record](../../history/place.md#plant-communities-and-season) and [wayside study](local-growth.md#evidence-and-interpretation) discuss the chalk grassland indicators in W2, their limitations and the different character of wetter ground. None fixes the height, cover or exact species in a particular verge in September 1368.

**R · Reconstruction.** Mixed short growth and taller refuges follow the established chalk grassland interpretation. Young leaves grow inside a fan of older leaves. Cropped tips interrupt those fans in exposed places. Low grass lies over in runs along a steep bank. The [pond margins](margins.md) retain their separate treatment. The [field study](fields.md) supplies the cultivated strips and mowing scenarios.

**C · Creative choices.** The chosen blade lengths, proportions of spent material, degree of clustering, wind direction and the inferred extent of grazing around each building are visual hypotheses. The five growth forms depict variations in stature and condition. They do not introduce further species or claims about grazing rights.

## Construction

[The BlenderCLI layer](../../../tools/blender/holding_pasture.py) runs after the waysides, eaves and [grazing pass](grazing.md). The same folded blade model produces 23 mesh variants. Loose runs of daughter shoots, independent tufts and blades of varying age interrupt the edge of each stand. The exported triangles carry metre-scale charts for the existing blade and straw materials. All light and shade remain dynamic.

1. Sample the actual basal vertices of the existing templates under their native placements. Include the direct West Row blades and short grazing edges. Ignore chalk and stored straw. Count these observations in temporary 12.5 cm cells. The smallest and largest neighbourhoods span 37.5 cm and 1.625 m. These relative densities help place broader growth in open areas and shorter forms in seams between clumps. The cell centres never become plant positions.
2. Draw candidate positions from overlapping areas centred on each working space and on the surveyed route interpretations. Vary position, spacing and scale along the boundary. At the outer edge of North Manor the thin tail of lower growth reaches beyond the former rectangular sampling limit. The steepest banks favour narrow groups running along a contour.
3. Reserve the entire radius of each transformed mesh around buildings, workspaces, gate sweeps, tree bases, cart turn and all surveyed lane centrelines. Apply the wear and arable masks. Retain the existing turns and clearance around the rick. Ground height, colours, original growth, route surfaces and collision data remain unchanged.
4. Fit the local tangent by least squares across each candidate's own footprint. At the base and crown of **every independent blade**, query the actual triangulated surface. Shift the stand by up to 23 mm or discard the location if both grounding and visibility cannot be maintained. The native renderer receives only the reusable meshes and the original seven-number transforms.

## Reproduction

The standard village enables the layer. Use `--pasture 0` to omit it and `--pasture 11000` for a half-density comparison. The full setting allows 22,000 placements, subject to the [60,000 shared placement limit](eaves.md). Omitting a building removes its dedicated allocation. The layer requires the green and waysides.

Run [the placement check](../../../tools/blender/holding_pasture_check.py) against a complete village with the common oven, active East Row and North Manor. The first two calls can also use a reference scene from before this pass. The final call additionally compares every generated placement and indexed mesh to a scene built with the current full setting.

~~~powershell
& D:/BlenderCLR/install/blender.exe tools/blender/holding_pasture_check.py --scene out/holding/village.json --limit 11000
& D:/BlenderCLR/install/blender.exe tools/blender/holding_pasture_check.py --scene out/holding/village.json
& D:/BlenderCLR/install/blender.exe tools/blender/holding_pasture_check.py --scene out/holding/village.json --match
~~~


## Measured coverage

The first 22,000-placement run left a conspicuous gap in the *root counts* on the steep slope 155–220 m south of the holding. Too many broad stands were bridging the grade and failing the contact check. The revised pass uses narrow runs aligned to the slope and fits the tangent even for the smallest groups. The eligible cells along that stretch with a nearby root went from 52.3% to 70.7%. No collision, exposure or root contact threshold changed.

This comparison uses the mesh and 2,567 collision rectangles of village25 with the revised cart turn. Each number is the percentage of eligible 10 cm samples with at least one basal vertex in the cell or its eight neighbours. Eligible samples have cover above 0.48 and more than 164 mm of clearance from the protected areas. The figures measure physical distribution. The apparent colour, darkness, gaps between individual tips and frame rate require separate game views.

| Location | Earlier grass | 11,000 additions | 22,000 additions |
|---|---:|---:|---:|
| North end of Manor | 70.4% | 99.4% | 100.0% |
| East of Manor | 25.8% | 98.7% | 99.9% |
| Church gate and bank | 43.9% | 95.9% | 98.6% |
| South churchyard | 86.0% | 98.4% | 99.6% |
| Cart yard | 56.6% | 96.0% | 99.1% |
| East Row croft | 8.8% | 97.0% | 99.9% |
| Around the oven | 78.8% | 97.7% | 99.7% |
| Bank opposite the oven | 27.6% | 95.8% | 99.8% |
| Main road shoulders downhill | 41.0% | 74.0% | 86.7% |

At the full setting, consecutive two-metre strips north of the barn, starting at local U = 16 m, received 276, 334, 519, 633, 591, 476, 418, 366, 119, 60, 28, 12, 12 and 0 new blades/m². The old edge was near U = 21 m.

Both densities use 71,942 packed vertices and 77,120 unique triangles. The full pass contributed 4,831,929 blades and 79,850,292 triangles counting repeated instances, compared to 2,416,029 blades and 39,925,908 triangles at half. The BlenderCLI placement steps took 20.15 and 14.25 seconds respectively in these individual local runs. They exclude earlier geometry, the native precision audit and the game render.

At both tested densities the shallowest measured burial rounded to 8.00 mm, the shortest exposed crown to 8.99 mm and the closest disc clearance to 12.00 mm. The checks reconstruct the native affine transforms in float32. They inspect every independent blade and separately verify the full discs against sampled route centrelines and the [paired arcs of the cart turn](../../../tools/blender/holding_cart_path.py).

The integrated village26 check matched all 22,000 exported transforms and all 23 native indexed meshes after seam splitting. The corresponding minimum burial, exposed crown and disc clearance were 7.99, 8.99 and 12.00 mm. Nearby roots reached 87.0% on the downhill road, 71.9% on its steep stretch and 98.7% at the church gate. A separate partial scene with the controlled oven, no North Manor and no East Row plot placed its full share of 1,638 out of a test allowance of 2,300.
