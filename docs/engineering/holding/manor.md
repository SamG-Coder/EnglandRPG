# North Manor barn

The two broad western doorways open from the working yard. Each faces a second opening on the east, letting light and air across a swept floor. From inside, the north door gives a view back towards the former field edge. The north doorway can be reached from either floor along a clear path under the high collars. See [ground and approaches](manor-ground.md) for the site and route.

## Evidence and interpretation

**E** [Oswald in W1, pp. 27–31 and figs. 10–11](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=43) and the [W6 survey, p. 46](https://historicengland.org.uk/research/results/reports/6454/WharramPercyDesertedMedievalVillageNorthYorkshire_ArchaeologicalInvestigationandSurvey_SurveyReport#page=51) describe a long building outside the west side of the main enclosure. It measures about 28 m by 7.5 m inside. Three buildings apparently shared this yard. Track 1 served two yards. The proposal that the largest building was the barn in a 1368 valuation comes through Oswald’s reading of Beresford 1979, p. 12. The identification remains uncertain. The original valuation has not been checked for this model.

**E** The western gaps have slight wear outside them. The gap at the north end is central. The southern interruption lies off centre and might result from stone removal. The eastern gaps are less clear. A short return just inside the wall line at each could represent later blocking. Opposing openings could help threshing and winnowing by admitting a cross draught. The survey allows a change of use, possibly for livestock. It also raises the possibility that end doors belong to a later phase.

**E** [Dyer in W1, pp. 314–315](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=330) describes barns holding crop in the straw and possible seasonal uses. [Page 321](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=337) discusses local chalk footings, timber frames, thatch, carpentered doors, crops threshed in small batches and wheel ruts near the manor about 1.5 m apart. [Page 330](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=346) discusses the use of sills, padstones, crucks and possible pivot stones in local houses. These observations and comparisons help establish a plausible range of materials.

**R** Eight pairs of curved blades form seven unequal bays. Collars braced from below keep both work areas open. Struts, short yokes, two tiers of curved wind braces and a pegged ridge help carry a deep thatched cover. [Leigh Court Barn in Worcestershire](https://historicengland.org.uk/listing/the-list/list-entry/1349245) provides a wider span comparison with much of this structural vocabulary. Its fourteenth-century date is considered likely. Its ten-bay plan, present roof covering and porches are specific to that building. The North Manor solution uses independent profiles and proportions. The height, roof form, number of bays and joints here remain inferences.

**R** The default trial retains both east openings. The alternate retains the jambs, removes both sets of eastern leaves and adds chalk and earth just inside the original face. It closes the corresponding collision gaps and removes those two light sampling planes. Both trials retain a north entrance, a continuous south wall and the same stored crop to isolate the effect of blocking. No year is assigned to either arrangement. Simultaneous use of the five openings, passage through the field boundary and later use as a sheep house all remain open questions.

**C** The patched lower coat above the northern yard doorway, stained washes, sill repairs, door straps, exact wheel wear on the clay, straw bindings, scattered culms, loose grain and twelve sheaves are original staging. The surviving remains do not give the contents, crop variety, exact repair history or order of work in this building. Leaves are posed open. The stops are alternative construction states selected at export.

## Geometry and lighting

See the [roof and wall foot study](roofs.md) for the uneven outer coat, attached projecting stems and swept thresholds. The dressing and work floor are held constant between both eastern doorway arrangements.

The [W7 survey](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_fold-out2x1a.pdf) informs placement through the ground module. Local U runs towards the north end at 96.3° counterclockwise from east. V runs west into the yard. The centre is (−47.95, 129.32, 4.10) in world metres. The inside dimensions use a nominal 0.36 m wall within a 28.72 × 8.22 m outer rectangle. Stone faces, blade feet and linings introduce small local departures.

| Opening | Local centre along wall | Width | Height |
| --- | --- | ---: | ---: |
| West pair | U −5.35 and +4.00 | 3.00 m | 2.891 m |
| East pair when open | U −5.35 and +4.00 | 2.78 m | 2.613 m |
| North end | V 0.00 | 1.44 m | 2.166 m |

Use the same `blocked` value for `holding_manor_ground.apply(ground, blocked)` after the green, `holding_manor.make(ground, blocked)` after other house layers and `holding_manor.apertures(ground.manor, blocked)`. The latter returns world centres, horizontal half edges and vertical half heights. Sampling those rectangles leaves actual ray visibility to the path tracer. The 25 or 27 physical groups contain no emitters. Construction and work surfaces use the existing material pack. End grain, cut stalks, chalk, dark earth, iron, timber, plaster and laid straw keep distinct charts. The clay surface reaches roughly 1–2 cm above the base grade. Light, cast shadows and contact darkening remain dynamic.

## Checks

From the repository root, run both variants in memory.

```powershell
& 'D:\BlenderCLR\install\blender.exe' tools/blender/holding_manor_check.py
```

Use `--east open` or `--east blocked` for an individual arrangement. The paired run also compares positions and surface colours across the 17 unchanged groups.

| BlenderCLI measurement | Open | Blocked |
| --- | ---: | ---: |
| Groups | 25 | 27 |
| Source vertices | 1,425,454 | 1,397,921 |
| Vertices after chart splits | 1,640,851 | 1,613,921 |
| Triangles | 2,789,324 | 2,734,354 |
| Solids connected to grade | 15,153 | 15,125 |
| Collision boxes | 536 | 552 |
| Aperture rays | 1,575 | 945 |
| Wall rays | 13,570 | 14,458 |

Both configurations passed 633 collision positions, 2,997 clearance rays, 8,692 upward roof rays, surface topology and positive volume checks. The crop includes duplicated cut rings for the stubble chart. The edge audit joins only exactly coincident positions there. The contact audit uses triangle overlap at 0.45 mm tolerance per object and a 1 mm contact allowance at grade. The chart test preserves each triangle position through the native seam hook, requires one material per triangle and measured a minimum absolute UV determinant of about 6.25 × 10⁻⁸ in both variants. It uses the physical chart sizes and substitute material addresses in memory. The shared village export separately checks actual sidecar offsets and texture data. These tests do not assess load capacity or historical authenticity.

## Review views

Use world metres and horizontal field of view. Outside, add the listed eye height to the ground at that eye position.

| View | Eye | Aim | FOV |
| --- | --- | --- | ---: |
| Working yard | −64.2645, 106.3913, ground +1.63 | −49.1441, 127.0040, 7.086 | 73° |
| West opening | −55.2430, 123.1323, ground +1.57 | −46.1702, 124.1340, 5.534 | 78° |
| Along the bays | −47.6737, 118.5976, 5.690 | −48.1329, 133.4650, 7.000 | 91° |
| Collar and braces | −47.7754, 123.1821, 5.742 | −47.9863, 129.6490, 8.946 | 91° |
| Stored sheaves | −48.5713, 119.4281, 5.371 | −48.8588, 117.7313, 4.459 | 64° |
| Beaten floor | −50.4337, 124.1050, 5.462 | −47.8483, 124.2888, 4.130 | 76° |
| Grain and culms | −48.9622, 124.6366, 4.382 | −48.4636, 125.1414, 4.114 | 53° |
