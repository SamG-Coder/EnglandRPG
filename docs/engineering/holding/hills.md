# Distant hills and near ground

A view past the North Manor barn used to end on the last row of the 700 × 800 m survey crop. The terrain now continues as one indexed surface to 4 km on each side of the local origin. The playable grid still ends at X −201 and 197 m, Y −327 and 165 m in the full export. The hills give rays fired through an open door, from the pond and over the green real terrain to hit. No panoramic background is used.

## Source and interpretation

**Evidence.** The [Environment Agency 2022 composite](https://environment.data.gov.uk/dataset/13787b9a-26a4-4775-8523-806d13af58fc) supplies the modern one metre DTM. The [survey notes](../../history/atlas/README.md) set the local origin at E485876.5, N464434.5, 153.10 m ODN. The [source grid](../../../fixtures/holding/wolds.json) records four TIFF digests and their individual download URLs.

© Environment Agency copyright and/or database right 2022. All rights reserved. Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). This independent interpretation does not imply endorsement.

**Reconstruction.** [W1, Dyer p. 318](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=334) describes grazing in the dales, the use of stubble and fallows, and a limited supply of wood. The 20 acres recorded in 1436 give no secure distribution or quantity for 1368. See the [field study](fields.md) for the nearer interpretation. Modern grading and transport routes remain potential anachronisms. The 17 m averaging suppresses small features beyond the atlas and cannot undo a later earthwork.

[W1, Fig. 106 and pp. 294–295](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=309) brings together traces of ridge and furrow and a later record of field holdings. It supports broad groups of lands on the eastern plateau. [W6, p. 77](https://historicengland.org.uk/research/results/reports/6454/WharramPercyDesertedMedievalVillageNorthYorkshire_ArchaeologicalInvestigationandSurvey_SurveyReport#page=82) describes east–west ploughing north of the manor in 1946 photography. The authors also discuss earlier cultivation under East Row. None of these observations fixes field limits or crop states in 1368.

**Creative choices.** The distant trial uses broad areas of grazing and cut cereal on gentler land. Colours, exact boundaries, the 33 candidate positions for small groups of thorn, hazel and elm around the rise and crofts, and their heights are provisional. The planting pass excludes reserved building sites, traffic and open arable. No new stand of mature woodland is inferred. The export counts only accepted stems.

## Looking over the dale

The [additional cultivation](../../../tools/blender/holding_outer.py) puts groups of cut stubble, picked-over fallow and broken soil on the gentler parts of the eastern shoulder and beyond the northern meadow. Long bends interrupt the run of each group. Shorter, more irregular patches of grass reach into the lower ends. The transverse profile has a broad crown and a narrow trough. The 9.85, 10.92 and 11.6 m spacings, grassed headlands and relative harvest states are choices for this view. The steep dale sides stay in grass. The local green, rick platform and all of the original inner study retain their previous geometry and surface values.

The original outer triangles are subdivided only in the two study areas. Each selected cell becomes a four by four or four by eight grid, with shared edge samples and fans against coarser neighbours. A collar one original cell deep keeps the remote edits away from every inner vertex normal. Extra samples interpolate the original triangle planes before the field relief is added. The finer geometry expresses a reconstruction. It supplies no new elevation measurements.

Use the north barn doorway to inspect the fields in a narrow opening. From (−58, 145, 6.17) toward (72, 190, 5.8) at a 72° horizontal field of view, the slopes beyond the barn are visible across a much wider angle. From (22, −46, −5.78) toward (118, −47, −5.88) at 62°, check the grassy transition below the stubble against the distant tree.

## Reproduction

The four downloads are [SE8060](https://environment.data.gov.uk/tiles/collections/survey/lidar_composite_dtm/2022/1/SE8060), [SE8560](https://environment.data.gov.uk/tiles/collections/survey/lidar_composite_dtm/2022/1/SE8560), [SE8065](https://environment.data.gov.uk/tiles/collections/survey/lidar_composite_dtm/2022/1/SE8065) and [SE8565](https://environment.data.gov.uk/tiles/collections/survey/lidar_composite_dtm/2022/1/SE8565). Keep the downloads outside the checkout. The included grid suffices for normal builds.

```powershell
python tools/wolds.py --from-tiles <directory-containing-the-four-zip-files>
python tools/wolds.py
python tools/check_wolds.py
```

The source check validates the one metre grid, pixel convention, projection and the corner of each tile. A 17 by 17 pixel box centred on each point of a 20 m grid gives 401² samples from south to north. Supports cross tile boundaries and must contain exactly 289 values. The stored centimetre grid has SHA-256 `c44e040ef47fd46ec4bd428be9fa75cb67b7730b006cff1ca99cb9dff9d36d96` and ranges from 50.29 to 233.34 m ODN. Its central mean, 151.97 m, belongs to the coarse survey. The underlying sample never replaces the edited walking surface.

[The ring](../../../tools/blender/holding_wolds.py) shares all 372 rim indices with the village. Each edge occurs twice with reversed winding. The added 135,283 vertices bring the outer mesh from 397,710 to 668,276 triangles. Its projected area stays at 63,441,499 m². The [check](../../../tools/check_wolds.py) verifies 1,001,317 pairs of internal edges, the original collar, unchanged inner positions and surface data and agreement to 0.01 mm between every outer triangle centre and its height lookup. Changes from the underlying planes range from −0.121 m in the hollows to +0.080 m on the heads and crowns. BlenderCLI exports the same soil and turf charts as the inner surface. The native mesh audit checks the packed windings for zero area and collapsed charts separately.
