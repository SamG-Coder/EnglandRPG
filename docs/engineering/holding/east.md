# East Row dwelling E1

E1 tests one occupied house along Road 2B in September 1368. The identifier belongs to the project. Neither the occupants nor the date of occupation of an individual earthwork are known. The [road study](green.md) controls the floor and slope, and the [source register](../../history/sources.md) identifies W1, W6 and W7. E marks evidence or a published interpretation, R a reconstruction and C a creative choice.

## Building decisions

| Class | Basis |
|---|---|
| E | [Oswald, Wharram XIII, pp. 33–35](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=49) describes the side-on alignment, variable frontage widths around 16–22 m, sloping plots, limited excavation and possible early abandonment in parts of the row. [W6, pp. 67–69](https://historicengland.org.uk/research/results/reports/6454/WharramPercyDesertedMedievalVillageNorthYorkshire_ArchaeologicalInvestigationandSurvey_SurveyReport#page=74) describes a single building and an uncertain second feature on Toft 33. The next building on Toft 34 was partly lost to a later track. |
| R | Place one long face along 2B on the southern portion of the row. Compare its orientation and the slope with [W7](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_fold-out2x1a.pdf). Use the surviving traces to test position and access only. Leave the uncertain secondary feature and the extent of neighbouring occupation open. |
| E | [Dyer, p. 324](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=340) cautions that cottage holdings had apparently become dispersed by 1368. [Pages 329–330](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=345) discuss two or three bays, typical lengths of 10–15 m, width around 5 m, replaced chalk underpinnings, occasional reused sandstone, pivot stones, iron-hung shutters and a lateral cruck or gavel fork under a hip. |
| R | Test two unequal bays on an 11 × 4.5 m footprint with three paired frames. A curved fork supports the south-west hip and shortened rafters land on diagonal timbers. The north-east end is gabled. A raised band of chalk, intermittent harder stone, padstones, a spliced sill and worn infill allow repairs at different dates. The horizontal bedding of the selected blocks is a visual interpretation. Their specific quarry or earlier building is unknown. |
| E | [Wrathmell, pp. 341–342](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=357) weighs changes to cruck supports, circulation and room use. The off-centre hearth against a partition and a smoke hood belong to a particular argument about Area 6. [Brears, pp. 353–354](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=369) discusses central slab hearths, uncertain vessel supports and two forms of Staxton cooking ware with a wide inward lip. |
| R | The two open leaves face one another. A short partition with an offset entrance divides this through route from the hall. The hearth stands near the hall centre, well away from the screen, with no hood or loft. The roof eye, slate cap, split rods, worn thatch and precise screen arrangement are hypotheses. Smoke handling is untested. Leave livestock accommodation, individual rank and household tenure unassigned. |
| C | The scene shows a cold hearth at floor level with a swept patch of ash, split fuel and a shallow cooking form about 340 mm across and 103 mm high. The rim turns inward over roughly 20 mm. The vessel rests directly on the slabs. Its soot, firing colour and position are authored. Neither a recipe nor a particular excavated vessel is asserted. |

## Coordinates and use

The [green layer](../../../tools/blender/holding_green.py) places E1 at (46, −22.9, −9.47) m and +47.7° from world east. Local U points north-east along the frontage. Local V points uphill to the road. Use `site.xy(u,v)` for world coordinates and add the local height to `site.centre[2]`.

| Feature | Local metres |
|---|---|
| Through route | U = −1.04. Both 1.12 m doors open at V = ±2.25. The front leaf stands inside the room, the rear leaf outside. |
| Hall entrance | U = −0.024. V from 0.049 to 1.302. |
| Shutters | U = −3.623 and +2.878 on the road face. V = −0.641 on the north-east gable. |
| Hearth | U = +2.128 and V = −0.26. The cold surface has no light source. |

Apply `holding_green.apply(ground, sites=("E1",))` before terrain creation. Append `holding_east.make(ground)` after any West Row structures. This uses the shared structural maps, cut-end charts and craft materials. The exporter must include `holding_buildings.pack` even with the West Row disabled. The renderer can retrieve the five world-space sampling rectangles with `holding_east.apertures(site)`. Keep the architecture independently testable from the removable furnishings.

## Checks

The [roof study](roofs.md) covers the shared long-straw weathering coat and the seated straw ends. The [plinths and wall repairs](plinth.md) study gives the wall treatment.

```powershell
& 'D:\BlenderCLR\install\blender.exe' tools/blender/holding_east_check.py --pack out/holding_east
```

The architecture run produced 30 groups, 813,277 source vertices, 1,598,902 triangles and 260 walk blockers. All 6,919 closed pieces have positive winding and a contact path to the ground. This includes the small metal bearing below each loose ring and the dressed courses where each roof plane meets the hip. Mesh contact alone cannot establish load capacity.

The test cleared 171 actor positions and 1,530 body-height rays, then sampled 585 unobstructed paths through the five reveals, 3,441 overhead paths and 4,285 opaque wall sections. The in-memory native seam test retained the triangle count, emitted 925,622 chart vertices and measured a minimum absolute UV determinant of 7.46 × 10⁻⁸. Location, dimensions, state of repair and occupancy remain adjustable.
