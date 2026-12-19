# St Martin’s

This is the working parish church for the September 1368 study. The default keeps a rounded apse. A second, independently buildable east end tests whether the later work might already have been complete. The date range spans 1368. Neither option establishes the date of that work.

## Reading the fabric

The [setting study](../../history/place.md) sets the historical question. The [source register](../../history/sources.md) records the study copies and archive terms. E marks evidence or an excavator’s reading, R a reconstruction, and C a creative decision.

| Class | Evidence and model decision |
|---|---|
| E | [Stocker with Everson, Wharram XIII, pp. 246–250](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=262) discusses three round bays, the southern projections, carved fragments and competing readings of the east limit of the aisle. [Pages 250–252](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=266) discuss the west tower, earlier arch and apsidal work. |
| R | Take the south aisle as far as the crossing. Give the entrance a projecting canopy with three stone orders, a roll, chevrons, sparse flowers and curling leaf capitals. Keep the earlier wall arch inside the narrower west tower. Separate the crossing arch from the laterally wider chord arch of the apse. |
| E | [Pages 252–254](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=268) describe two north bays, pigment on the pier, an altar platform and a projecting buttress at the north-east corner. The authors propose a continuous roof pitch over the north aisle, which would constrain the openings. |
| R | Use two pointed bays on one central pier, narrow lights, one northward buttress, a low subsidiary altar at the east of the north aisle and an older doorway west of it. Give this doorway a round internal head and a pointed outer lining. |
| E | [Pages 254–257](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=270) discuss the squared east end, screen and rood beam evidence, northern chapel and separate entrance. The proposed provenance of the two glazed windows remains uncertain. Later tower work is outside this phase. |
| R | In the rebuilt option, introduce the rectangular sanctuary with its right-angled buttresses, a north-east chapel, altar step and two-light windows. Preserve an early tower silhouette in both options. The roof heights, opening heights, exact tooling and most dimensions are trials. |
| C | An assembled group of fronds on the nave gable interprets the discussed cross. The bell, its frame, visible rope, ochre bands, candles, simple crosses, chancel seats and decorative schemes are original. The earlier screen extrapolates later evidence. The [Corpus of Romanesque Sculpture, East Riding](https://www.crsbi.ac.uk/resources/preface-to-yorkshire-east-riding) gives regional context for a cylindrical font. Its present ornament and position are conjectural. |

The [Historic England listing](https://historicengland.org.uk/listing/the-list/list-entry/1316019) and [Oswald’s survey, §5.3](https://historicengland.org.uk/research/results/reports/6454/WharramPercyDesertedMedievalVillageNorthYorkshire_ArchaeologicalInvestigationandSurvey_SurveyReport#page=40) describe the surviving masonry differently. The shader tests a warm, granular dressed stone with shallow lime joints, mineral variation, clustered repairs and rain marks. The stone slate roof is a trial covering. The modern slate roof cannot date a medieval roof material. The interior flags, timber sizes, fittings and colour are also interpretive. There is no copied survey artwork in the mesh or its materials.

## Build and verify

The [measured plan](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_fold-out2x1a.pdf) guides the approximate bearing and placement. The shared datum and coordinate functions live in `holding_routes.py`. Local U runs east along the nave, V north across it and Z upward. Both the historical alternatives and terrain edits are reversible.

Use `holding_church.make(ground)` for the apse or pass `variant='rebuilt'` for the alternative. The caller builds the route terrain before the church. Register the church after the dwellings and call `holding_buildings.pack` before `holding_church.pack`. The first call shares the lime, wood, iron and slate surfaces. The second appends a 1536 × 1024 ashlar tile spanning 1.61 × 1.14 metres, with colour, normal and roughness, at an exact 16-word-aligned address. The caller owns the scene manifest.

From the repository root, this command checks both variants, including their binary mesh and map records.

```powershell
& 'D:\BlenderCLR\install\blender.exe' tools/blender/holding_church_check.py out/holding_church
```

| Variant | Vertices | Triangles | Collision boxes | Movement rays | Overhead rays |
|---|---:|---:|---:|---:|---:|
| Apse | 1,463,860 | 2,856,424 | 652 | 756 | 2,866 |
| Rebuilt | 1,642,748 | 3,204,328 | 631 | 1,134 | 3,203 |

The checks cover closed and consistently wound mesh islands, vertex normals, chart coverage, terrain beneath the thresholds, floor samples, door and aisle clearances and overhead coverage. The doors stand open. The window lead and glass treatment remains unresolved. Open lights with iron bars admit direct daylight throughout this trial. The walk surface follows the ground beneath the paving. Collision boxes protect the raised platforms. The tower landings have no playable climb. The test cannot establish medieval visibility, structural capacity, long-term weathering, a frame rate or the appearance of either option from every approach.
