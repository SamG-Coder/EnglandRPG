# St Martin’s

This is the working parish church for the September 1368 study. The default keeps a rounded apse. A second, independently buildable east end tests whether the later work might already have been complete. The date range spans 1368. Neither option establishes the date of that work.

## Reading the fabric

The [setting study](../../history/place.md) sets the historical question. The [source register](../../history/sources.md) records the study copies and archive terms. E marks evidence or an excavator’s reading, R a reconstruction, and C a creative decision.

| Class | Evidence and model decision |
|---|---|
| E | [Stocker with Everson, Wharram XIII, pp. 246–250](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=262) discusses three round bays, the southern projections, carved fragments and competing readings of the east limit of the aisle. [Pages 250–252](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=266) discuss the west tower, earlier arch and apsidal work. |
| R | Take the south aisle as far as the crossing. Give the entrance a projecting canopy with three stone orders, a roll, chevrons, sparse flowers and curling leaf capitals. Keep the earlier wall arch inside the narrower west tower. Separate the crossing arch from the laterally wider chord arch of the apse. |
| E | [Pages 252–254](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=268) describe two north bays, pigment on the pier, an altar platform and a projecting buttress at the north-east corner. The authors propose a continuous roof pitch over the north aisle, which would constrain the openings. |
| R | Use two pointed bays on one central pier, two narrow north lights, one northward buttress, a low subsidiary altar at the east of the north aisle and an older doorway west of it. Give this doorway a round internal head and a pointed outer lining. |
| E | [Pages 254–257](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=270) discuss the squared east end, screen and rood beam evidence, northern chapel and separate entrance. The proposed provenance of the two glazed windows remains uncertain. Later tower work is outside this phase. |
| R | In the rebuilt option, introduce the rectangular sanctuary with its right-angled buttresses, a north-east chapel, altar step and two-light windows. Preserve an early tower silhouette in both options. The roof heights, opening heights, exact tooling and most dimensions are trials. |
| C | An assembled group of fronds on the nave gable interprets the discussed cross. The bell, its frame, visible rope, ochre bands, candles, simple crosses, chancel seats and decorative schemes are original. The earlier screen extrapolates later evidence. The occasional iron fittings, closure of the font and its placement clear of the west passage are also trials. |
| E | [Stocker, pp. 260–262](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=276) distinguishes a reconstructed earlier font from the surviving replacement, dated by analogy to around 1200. The second has a cross cut into a face and low blind arches with nailhead ornament. A possible footing in the nave remains uncertain. |
| R | Use a carved bowl with shallow segmental arcading and separate pyramid-shaped nailheads. The full profile, seven panels, cross location, lid shape and fastening are interpretive. [The East Riding survey](https://www.crsbi.ac.uk/resources/preface-to-yorkshire-east-riding) provides regional context for a cylindrical profile and [Kilham](https://www.crsbi.ac.uk/view-item?i=11374) a comparison of the arches. The [cover discussion in W1, p. 262](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=278) informs the lid trial. No local example of this ironwork was established. |

The [Historic England listing](https://historicengland.org.uk/listing/the-list/list-entry/1316019) and [Oswald’s survey, §5.3](https://historicengland.org.uk/research/results/reports/6454/WharramPercyDesertedMedievalVillageNorthYorkshire_ArchaeologicalInvestigationandSurvey_SurveyReport#page=40) describe the surviving masonry differently. The shader tests a warm, granular dressed stone with shallow lime joints, mineral variation, clustered repairs and rain marks. The stone slate roof is a trial covering. The modern slate roof cannot date a medieval roof material. The interior flags, timber sizes, fittings and colour are also interpretive. There is no copied survey artwork in the mesh or its materials.

The pattern of maintenance has limits. [W1, pp. 246 and 249–250](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=262) discusses differences in ashlar and jointing, disturbance at the south-east return and probable reuse in the lower tower. [Page 253](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=269) discusses rebuilding on the north. The walls keep largely level beds as in the survey. Some runs have larger pieces and thinner replacements with different joints, and the lower tower mixes weathered blocks. The specific repairs, splash marks and rain streaks are creative decisions. The date of the disturbance remains open.

## How daylight enters

The [Corpus record for Long Marston](https://www.crsbi.ac.uk/view-item?i=3771) describes deep internal splays in narrow Yorkshire church windows. This is a construction comparison. The opening dimensions, width of the splays and profiles of the ironwork here remain **R**. The test keeps the narrow external jambs, then widens the returns and the cut sill into the room. In a geometric comparison using the same eighteen aisle, nave and chancel windows, 13,042 of 26,460 oblique ray paths passed through splayed reveals, against 5,556 through straight reveals. The sample used seven lateral and five vertical positions, 21 horizontal directions and two upward slopes per opening. It measures passage through the envelope. A lighting comparison also needs the sky distribution, surface response, screening and indirect transport.

`holding_church_openings.catalogue` supplies the masonry cuts and the renderer’s sampling rectangles. `all_apertures()` includes the west tower loop and the other lights accessible from the ground floor. It excludes the loft and belfry. There are 21 rectangles for the apse and 23 for the later variant. Each row stores the XYZ world centre, XY horizontal half edge and vertical half-height. Crossing the horizontal edge with the upward edge points outwards. A curved light is sampled at a chord. Each rectangle bounds the arch and can overlap stone or iron. Actual geometry still determines visibility.

The two exposure regions share the complete list in the same order. A viewer in the nave can see the chancel through the screen, and the high west lights can illuminate faces across the building. Ranking the ten nearest-looking openings from the centre of the nave had excluded all seven chancel windows and both high west lights. The shader now weighs the full set at each eligible surface hit. Each sampled ray must still clear the physical structure. The exposure values, window dimensions and sun power are unchanged.

From the repository root, run `python tools/check_apertures.py` with NumPy for a CPU check of the directional probability calculation. It compares the previous and current single-precision arithmetic with an independent double-precision intersection test. The cases include both church variants, 24 oblique openings, overlapping projections, parallel rays and intersections behind the receiver. It reports differences at grazing edges separately. The BlenderCLI test below checks the physical cuts and the two exported lists.

## What stands and hangs in it

The village stays as it is. Paint, rood, images, lights and the gear of the parish are an annex of their own, which only the [living village](../../production/systems.md) has. [What stood in the rooms](../../history/rooms.md) says what is evidence and what is a guess.

~~~powershell
python tools/city/village_rooms.py out/rooms/wharram.json out/holding/village
~~~

This reads the finished village for its surfaces and floors and takes about 40 seconds. It writes the church, the house of Margaret Wedow and the bay of the barn where the lord’s men sleep. `"rooms": "../rooms/wharram.json"` in the cast adds it, beside `"yard"`. An annex can say with `lamps` which lanterns burn from dusk to dawn, and with `seats` where he can sit and lie, in the form of `assets/life/seats.json`. All annexes of rooms in the village together may have 600,000 corners, and these three have about 430,000 of them, the church 230,000. `annex.Annex` refuses more.

Ornament is geometry: sheets of a few tenths of a millimetre before the plaster, cut along the outline of what is drawn and left out where it has flaked. `mural.Wall` reads the plaster from the village and leaves windows and arches free. The Doom and Saint Christopher are painted by `fresco.Fresco` into charts of their own, with 4 and 3 mm to a point, on top of the colour, relief and roughness that the plaster has at that place. They lie beside the annex as `wharram-doom.maps` and `wharram-christopher.maps`, 31 MB together, and `charts` in its header names them. The part itself counts as plaster, so Neural Rendering treats it like the wall round it. The table that finds the group of a surface by its map cannot say so: before the maps are packed the charts lie behind its last address.

## Build and verify

The [measured plan](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_fold-out2x1a.pdf) guides the approximate bearing and placement. The shared datum and coordinate functions live in `holding_routes.py`. Local U runs east along the nave, V north across it and Z upward. Both the historical alternatives and terrain edits are reversible.

Use `holding_church.make(ground)` for the apse or pass `variant='rebuilt'` for the alternative. The caller builds the route terrain before the church. Register the church after the dwellings and call `holding_buildings.pack` before `holding_church.pack`. The first call shares the lime, wood, iron and slate surfaces. The second appends a 1536 × 1024 ashlar tile spanning 1.61 × 1.14 metres, with colour, normal and roughness, at an exact 16-word-aligned address. The caller owns the scene manifest.

From the repository root, this command checks both variants, including their binary mesh and map records.

```powershell
& 'D:\BlenderCLR\install\blender.exe' tools/blender/holding_church_check.py out/holding_church
```

| Variant | Vertices | Triangles | Collision boxes | Movement rays | Overhead rays |
|---|---:|---:|---:|---:|---:|
| Apse | 1,702,908 | 3,335,380 | 652 | 756 | 2,866 |
| Rebuilt | 1,917,610 | 3,754,848 | 631 | 1,134 | 3,203 |

The [roof study](roofs.md) checks stones on the continuous beds and sight lines across the top of each arcade. The table records the Blender geometry before any chart split. The support and sight checks run without a texture export.

All 21 earlier and 23 later sampling planes passed an opening test. The checks cover closed and consistently wound mesh islands, vertex normals, chart coverage, terrain beneath the thresholds, floor samples, door and aisle clearances and overhead coverage. The doors stand open. The window lead and glass treatment remains unresolved. Open lights with iron bars admit direct daylight throughout this trial. The walk surface follows the ground beneath the paving. Collision boxes protect the raised platforms. The tower landings have no playable climb. The test cannot establish medieval visibility, structural capacity, long-term weathering, a frame rate or the appearance of either option from every approach.
