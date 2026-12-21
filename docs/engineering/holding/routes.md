# West Row to St Martin’s and the pond

From the [holding](ground.md), head south along the wheel beds. The lane loses height rapidly, crosses a shelf, then climbs to a narrow terrace above the churchyard. A turn back to the north-east leads through the gate to the south door. Continuing down the lane instead takes a walker towards the dam. Turn south from the lane onto a narrow tread on the western bank to see the broadest part of the pool.

## Evidence and limits

The [reference register](../../history/sources.md#wharram-percy) identifies the editions and source files. Page references use printed numbers.

| Basis | Interpretation used here | What remains open |
|---|---|---|
| **E** [W1 fig. 9 and pp. 33–38](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=41), [W6 pp. 29–30](https://historicengland.org.uk/research/results/reports/6454/WharramPercyDesertedMedievalVillageNorthYorkshire_ArchaeologicalInvestigationandSurvey_SurveyReport#page=35) | **R** Follow Track 4 at the frontage. Interpolate a connection towards the meeting of Roads 1C, 2B and 3E, then use the oblique course of 3E and the rise and fall of 3D west of the churchyard. | The joining line is conjectural. The pronounced hollow of Track 19 has a later history. The design leaves it out as a separate through route. An earlier 2C, the later tracks and the modern visitor path are separate questions. |
| **E** [W7, fold-out fig. 8](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_fold-out2x1a.pdf), [W1 pp. 247–259, fig. 87](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=263) | **R** Read the rotated plan against its grid, using the direction of the nave and the relationship between the tower, the terrace and the watercourse. Place a working centre at E485829.5 N464210.3, 140.0 m ODN. The chancel lies 16.5° south of grid east. | W7 combines periods. [The listed building record](https://historicengland.org.uk/listing/the-list/list-entry/1316019) gives a point approximately 4.7 m from that centre, inside the building. A listing point does not fix a centre or floor. Allow several metres of horizontal uncertainty and recheck the bearing against independent controls. |
| **E** [W2 pp. 48, 69–70, 227](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_X_Water_Resources.pdf#page=81) | **R** Retain a bank and a rubble facing on the pond side. The roughly 0.61 m width tests the later chalk revetment at Site 71. **C** Short runs of overlapping split rails, two hewn timber openings and their parked leaves give the rest of the perimeter a readable edge. | The plan, height and continuation of these barriers, the gates, and both internal paths are choices. The extent and phase of burial remain uncertain. [W6 pp. 35–36](https://historicengland.org.uk/research/results/reports/6454/WharramPercyDesertedMedievalVillageNorthYorkshire_ArchaeologicalInvestigationandSurvey_SurveyReport#page=41) cautions against importing the much later standing headstones. |
| **E** [W2 pp. 8–15](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_X_Water_Resources.pdf#page=20), [pp. 226–228](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_X_Water_Resources.pdf#page=238) | **R** Test a larger southern pond behind the raised chalk-and-earth dam. Use the local widths of the low ground to carry the water south towards the springs. The wheel beds fade on the western shoulder. | The date of raising, water level, maintenance, exact bed, overflow and any crossing in 1368 are unresolved. The northern working mill and fishery references cannot establish milling or fishing rights at this pool. Access to the bank grants no right to water stock, fish, take water, enter yards or pass a toll. |

## Survey and reconstruction

The [L2 atlas](../../history/atlas/README.md) gives a modern one-metre survey with ±15 cm vertical RMSE. The origin is E485876.5 N464434.5, 153.10 m above Ordnance Datum Newlyn. Local X increases east and Y increases north. The north arrow on W7 points towards the left edge of the rotated PDF. The archaeological plan supplies approximate station relationships. A new curve through design points uses the modern slopes. No artwork from the plans is included in the assets.

The source grid stays intact. No inference about a medieval stream follows from the modern low in the railway cut. The worked route stays west of it. Railway earthworks, agricultural cuts, later building terraces, drainage and excavation remain in the wider terrain. The survey also contains the rebuilt dam and a flat return over today's water. No medieval dam crest or submerged depth follows directly from these returns. The modern sheep wash, capped springs and culvert are omitted as structures. This study leaves the flow of water and the removal of later earthworks outside the worked strip unresolved.

The [route layer](../../../tools/blender/holding_routes.py) constructs a second indexed terrain with `holding_routes.apply(Ground())`. Its `.base` retains the H01 scenario. In plan the curves interpolate their control points with shared tangents. For the vertical profile, the lane uses the bilinear survey and a four-metre Gaussian smoothing scale along the curve. A crowned, cross-falling surface blends into the existing slopes beyond the two shoulders. The [cartway profile](../../../tools/blender/holding_cartway.py) gives both wheels a common line of travel. Each bed fills independently. A deposit raises the bottom, softens the lip and changes the amount of exposed chalk. The median spacing is 1.514 m and the median depth below a cross-lane chord is 32.0 mm in the route study. The centre differs from the modern surface by −0.342 to +0.371 m.

**C** Across the full lane, both grooves exceed 20 mm depth at 57.2% of sampled sections. Only one exceeds it at another 39.1%. The 20 mm threshold measures how often the ruts break up. Short grass survives in patches on the crown, with clear wheel beds and a bare approach at West Row. The [road detail pass](../../../tools/blender/holding_road_detail.py) fits 24 fractured stone and clay meshes and 24 cropped grass meshes to the terrain. The [tread check](../../../tools/blender/holding_tread_check.py) tests both burial and exposure of each piece after applying the renderer’s placement precision.

| Distance from the frontage, m | Local X, Y in metres | Modern m ODN | Finished local Z |
|---:|---|---:|---:|
| 55.3 | −2.8, −45 | 149.33 | −3.963 |
| 70.5 | −0.7, −60 | 146.74 | −6.228 |
| 116.5 | −16, −103 | 142.76 | −10.347 |
| 142.3 | −27.5, −126 | 142.57 | −10.499 |
| 189.6 | −59, −161 | 146.26 | −6.749 |
| 216.6 | −73, −184 | 148.13 | −4.981 |
| 255.4 | −79.3, −222 | 146.55 | −6.636 |
| 290.0 | −76, −256 | 142.19 | −10.825 |
| 313.8 | −62, −275 | 138.38 | −14.623 |
| 333.6 | −45, −285 | 137.45 | −15.644 |

Distances are horizontal along the model, starting at (2.5, 9.7). The route to the south door turns at 289.97 m and totals 327.05 m. The turn at 313.82 m takes the bank walk to 341.98 m. These differ from the atlas's earlier illustrative straight segments. The northern approach runs independently from the parsonage side. The lane keeps access past the houses outside the private yards. Additional rows require their own plot histories.

The church centre is (−47, −224.2, −13.10). In church coordinates U points east along the nave, V towards its north aisle. The ground is level through U ±15 m and V ±9 m with an allowance at the north-east buttress and a gentle fall beyond U +15.48 m. Soil follows the walls and apse separately from the extent of the foundation works. The rest of the yard can take living turf.

**C** The [churchyard tread](../../../tools/blender/holding_churchyard_tread.py) follows the two walks already described, with stronger wear on the southern approach. A darker band of pressed soil wanders inside each worn path. People can step aside by the gates and doors. Chalk collects at broken edges. The differences in use, dryness and colour are illustrative. W1 and W2 leave this detail open. The material pass preserves all ground elevations and planting weights. The separate scatter adds 545 pieces in 47,960 triangles, with a clear strip through each opening. They use the same chalk and earth maps as the [holding](ground.md). The [BlenderCLI tread check](../../../tools/blender/holding_tread_check.py) measures the colour change at 241 points on each path and checks each fragment against the rendered ground triangles.

**E** The earlier pond wattling is the local comparison for the [yard hurdles](../../../tools/blender/holding_yard_hurdle.py). [W2 pp. 202–210, especially tables 37 and 38](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_X_Water_Resources.pdf#page=220) reports a mean diameter of 20.8 mm for the rods. Only four of 42 were cleft. The uprights and horizontal rods were measured separately. The original height, length of each rod and exact weave are unknown.

**R** The lane panels use mostly round stems, with tapering butts, exposed cuts and the occasional split face. A pair of wands crosses at the crown, drawing on the comparative reconstruction in [The Mediaeval Fence](https://www.butser.org.uk/medieval%20fence.pdf). The [wider bank and toft boundaries](../../../tools/blender/holding_split_rails.py) use much stouter cleft wood, with short lengths lapping across the posts. **C** The choice of a particular barrier at each plot, its height, wear and repairs remain illustrative. The earlier waterlogged remains cannot identify the boundaries standing in 1368.

The pond scenario uses a level of 136.86 m ODN, 0.39 m above the flat returns in the northern pool. This is an exploratory intermediate level. W2 p. 9 discusses the difference between modern and historical extents, and pp. 54 and 226 discuss dam heights and the larger impoundment. These do not establish a unique stage for this date. The western shelf and rising banks enclose a shaped silt bed. The tested centreline depths reach 0.99 m. `water_polygon()` returns a counter-clockwise world-space outline, west side southwards then east side northwards. `water_mesh()` returns the paired strip and upward indices. The plane extends under the bank with a sampled minimum cover of 14 cm. Its total area including that overlap is 2,190 m². The mesh generator leaves the visible water material to the scene.

## Mesh and checks

Use `ground.make()` for the terrain and add the rectangles returned by `ground.boundary()` to the native site. The route terrain uses 388,793 vertices and 777,212 triangles. It adds 294,036 triangles to the [H01 core](ground.md). The enclosure adds 102,776 triangles in three material groups, including the [southern revetment](masonry.md). On the 12.5 cm lane strip, the next coarser cells receive matching edge vertices. Their extra centres take the value on the original diagonal. Height, living cover and material are interpolated on this same surface. For a physical camera use `ground.height(x, y) + 1.60`. The third value from `ground.road.at(s)` describes the designed grade before local wear.

Run from the project root. The last command is optional and takes the stem of a prepared route export.

~~~powershell
python -B tools/check_holding_routes.py
& 'D:/BlenderCLR/install/blender.exe' tools/blender/holding_routes_check.py
python -B tools/check_holding_routes.py --export out/holding/village
~~~

The CPU geometry check verifies all triangle interiors and edges, every doorway footprint, both gate paths, pond cover and the unchanged source scenario. A dedicated BlenderCLI pass checked 484 supported enclosure sections with metre charts and 289 collision rectangles. The following values use that enclosure alone. Adding buildings, furniture or vegetation requires checking the combined site again.

| Walk | Horizontal length, m | Highest absolute 40 cm grade | Closest boundary collider, m | Largest nine-point support difference, mm |
|---|---:|---:|---:|---:|
| Road | 333.60 | 23.63% | 7.97 | 5.75 |
| South door | 37.08 | 22.12% | 0.97 | 11.66 |
| North door | 20.92 | 20.73% | 0.92 | 4.48 |
| Pond bank | 28.16 | 13.24% | 8.42 | 7.32 |

These are measurements of the model at intervals of at most 5 cm. The support calculation reproduces the 12.5 cm millimetre-quantised walking grid. Live motion, final collision coverage, lighting and carrying effort require separate checks in the game.

Modern elevation data © Environment Agency copyright and/or database right 2022. All rights reserved. Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).
