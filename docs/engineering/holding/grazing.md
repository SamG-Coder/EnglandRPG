# Grazed grass on the green and lane shoulders

In the September study the short growth beside the rick continues down Track 4. Look across the West Row gate and under the elder, then compare the narrow strips either side of the East Row hurdle. The grass gives way to the bare treads where carts turn off the lane.

## Evidence and interpretation

**E · Evidence.** The [planting study](../../history/place.md#plant-communities-and-season) and [local grassland evidence](local-growth.md#evidence-and-interpretation) give the context for short pasture, chalk grassland and the existing herbs. The [green survey](green.md) describes the route evidence and which paths and properties are reconstruction choices. These sources do not give an exact account of the grass in any one yard.

**R · Reconstruction.** The young blades stand inside the older leaves curled around them. Near the footways some blades end in torn, blunt tips and others lie over towards the tread. Dense tufts merge into one another in the sheltered places. Shorter growth spans gaps between them. The verge remains traversable.

**C · Creative choices.** The relative proportion of cropped and spent tips, plant heights and colour variation are authored for September. No particular grass species or date of grazing is inferred. The blades are two-sided folded geometry with metre-scale charts and static roots. They take light and shade in the game. They have no wind or trampling animation.

## Geometry and support

[The grass layer](../../../tools/blender/holding_grazing.py) uses the same placement table as [other wayside plants](local-growth.md). Each plant starts with an asymmetric clump of shoots. The upward tangent at the base gradually turns towards the ground. A shared rotation about this axis twists the rib and edges. The growth has five or six sections per blade. Each has two sides meeting along the fold. Broken tips leave a shorter, jagged section. Spent leaves use the existing straw map. Living blades use the grass map with pigment changes at drying tips.

Seventeen reusable meshes need 68,848 triangles. At the standard budget there are 3,360 placements and 31,934 placements across all site layers together. The instances follow the terrain slope. Each root and crown limits the vertical shift of the whole group. A group is rejected if any independent blade cannot reach the ground or remain partly visible. The narrowest remaining strips are planted directly against individual terrain triangles. Keep whole plants out of the lane, gate arc, doorways, loading bays, walls and tree collars.

## Reproduction and checks

The first trial put too much growth near the rick and a narrow belt of equally high tufts at the western edge of the green. The second trial sends sparser, shorter growth further up that slope. Around the rick, one worn patch reaches from the platform towards the closest part of Track 4. On the sheltered side, young growth can reach nearer the stone. The material changes only in the presence of the [rick platform](../../../tools/blender/holding_rick.py). The exported soil and root mat change at 129 vertices, within 5.03 m of its centre. Elevations, collision boxes and the original vegetation masks stay fixed.

Generate the standard village with the waysides and green layers. Use the optional flag `--grazing 0` to omit these additions. No extra material maps or shader options are needed.

~~~powershell
& D:/BlenderCLR/install/blender.exe tools/blender/holding_grazing_check.py --scene out/holding/village.json --match
~~~

Pass the [checker](../../../tools/blender/holding_grazing_check.py) the JSON from a full village export and keep its binary beside it. The `--match` option checks all 3,360 placements, the positions and triangle indices on all twenty exported meshes, and the terrain and signed material weights near the rick. Omit that option on an earlier scene to use only the barriers and existing plant locations. Omitting the scene runs a separate check with no collision rectangles.

BlenderCLI matched the village 24 export with 2,567 collision rectangles. All 1,070,419 instanced blades and 18,312 individually fitted ones had at least 8 mm below ground and 9 mm visible height. The map seams raised the vertex count to 63,972 in templates and 332,688 in the added edge meshes. There were 17,533,304 triangles in placed instances and 366,240 directly fitted triangles. The previous trial used 21,287,800 triangles in placed instances. This change saves 17.6% of those triangles while bringing grass closer to the lane.

| Test area | Eligible points | Existing roots nearby | With additional grazing |
|---|---:|---:|---:|
| Upper green | 17,044 | 33.7% | 96.2% |
| Rick and approach | 17,234 | 27.6% | 98.2% |
| Track 4 | 15,609 | 53.0% | 91.9% |
| East Row gate | 2,068 | 66.8% | 99.9% |

The samples are at 10 cm intervals in places with a cover mask above 0.51 and more than 18 cm of clearance. A sample counts if its own cell or one of eight neighbouring cells contains a root. This tests continuity in plan. It cannot show the height, density or visible coverage of a stand. For example, even the thin growth by the West Row hurdle originally reached almost all eligible neighbourhoods. The second trial contributes about 2,038 blades per square metre beside the lower wattle and 2,233 below the elder. On the western slope that density falls across five consecutive strips from about 710 to 597, 510, 320 and 122 blades per square metre. These counts use the new layer alone.

Compare actual gameplay views at DLSS 4.5 Quality. The gate sightline starts at (6.88, 6.42), with a closer look from under the elder at (−1.91, 14.57). The wider view of the rick starts at (13.85, 56.15) and the low view by the spilled straw at (9.839, 60.451).
