# Distant hills and near ground

A view past the North Manor barn used to end on the last row of the 700 × 800 m survey crop. The terrain now continues as one indexed surface to 4 km on each side of the local origin. The playable grid still ends at X −201 and 197 m, Y −327 and 165 m in the full export. The hills give rays fired through an open door, from the pond and over the green real terrain to hit. No panoramic background is used.

## Source and interpretation

**Evidence.** The [Environment Agency 2022 composite](https://environment.data.gov.uk/dataset/13787b9a-26a4-4775-8523-806d13af58fc) supplies the modern one metre DTM. The [survey notes](../../history/atlas/README.md) set the local origin at E485876.5, N464434.5, 153.10 m ODN. The [source grid](../../../fixtures/holding/wolds.json) records four TIFF digests and their individual download URLs.

© Environment Agency copyright and/or database right 2022. All rights reserved. Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). This independent interpretation does not imply endorsement.

**Reconstruction.** [W1, Dyer p. 318](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=334) describes grazing in the dales, the use of stubble and fallows, and a limited supply of wood. The 20 acres recorded in 1436 give no secure distribution or quantity for 1368. See the [field study](fields.md) for the nearer interpretation. Modern grading and transport routes remain potential anachronisms. The 17 m averaging suppresses small features beyond the atlas and cannot undo a later earthwork.

**Creative choices.** The distant trial uses broad areas of grazing and cut cereal on gentler land. Colours, exact boundaries, the 33 candidate positions for small groups of thorn, hazel and elm around the rise and crofts, and their heights are provisional. The planting pass excludes reserved building sites, traffic and open arable. No new stand of mature woodland is inferred. The export counts only accepted stems.

## Reproduction

The four downloads are [SE8060](https://environment.data.gov.uk/tiles/collections/survey/lidar_composite_dtm/2022/1/SE8060), [SE8560](https://environment.data.gov.uk/tiles/collections/survey/lidar_composite_dtm/2022/1/SE8560), [SE8065](https://environment.data.gov.uk/tiles/collections/survey/lidar_composite_dtm/2022/1/SE8065) and [SE8565](https://environment.data.gov.uk/tiles/collections/survey/lidar_composite_dtm/2022/1/SE8565). Keep the downloads outside the checkout. The included grid suffices for normal builds.

```powershell
python tools/wolds.py --from-tiles <directory-containing-the-four-zip-files>
python tools/wolds.py
python tools/check_wolds.py
```

The source check validates the one metre grid, pixel convention, projection and the corner of each tile. A 17 by 17 pixel box centred on each point of a 20 m grid gives 401² samples from south to north. Supports cross tile boundaries and must contain exactly 289 values. The stored centimetre grid has SHA-256 `c44e040ef47fd46ec4bd428be9fa75cb67b7730b006cff1ca99cb9dff9d36d96` and ranges from 50.29 to 233.34 m ODN. Its central mean, 151.97 m, belongs to the coarse survey. The underlying sample never replaces the edited walking surface.

[The ring](../../../tools/blender/holding_wolds.py) shares all 372 rim indices with the village. Each edge occurs twice with reversed winding. Its 397,710 outer triangles project to 63,441,499 m². The check measures orientation, coverage, unchanged inner positions and surface data and agreement to 0.01 mm between every outer triangle centre and its interpolation formula. BlenderCLI exports the same soil and turf charts as the inner surface. The native mesh audit checks the packed windings for zero area and collapsed charts separately.
