# North Manor barn and yard

From Road 1B, follow Track 1 uphill between two low banks. A right turn leads through the western side of the manor. The worn crossing opens into two approaches to the barn. The shorter northern opening faces the former field edge. The passage to it ends just outside the door, leaving room for a later enclosure.

## Historical basis

**E** [W1, pp. 27–31 and figs. 10–11](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=43) interprets a 28 × 7.5 m internal footprint as the possible barn in a 1368 valuation. The building is one of several within a set of changing enclosures. There is a field boundary behind its north end. A slight hollow in front of each broad western opening suggests wear. The obscurer eastern gaps could have been closed at a later stage. The northern gap is central. The offset southern gap might reflect later removal of stone.

**E** [W6, pp. 30 and 46](https://historicengland.org.uk/research/results/reports/6454/WharramPercyDesertedMedievalVillageNorthYorkshire_ArchaeologicalInvestigationandSurvey_SurveyReport#page=51) describes access from Road 1B into Field 1 and the yards beside the barn. The low banks on either side of Track 1 stand around 20 cm high in the survey. The western bank has suffered from ploughing. The report allows the chronology and use of the doors to change. Opposed entrances would make it possible to work across a draught when threshing.

**R** The [measured plan W7](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_fold-out2x1a.pdf) and the grid crosses on W1 fig. 10 place the centre near E 485828.55 and N 464563.82. The local long axis points a little west of north. These are placement coordinates for the [existing grid](../../history/atlas/README.md). Allow several metres when comparing the interpretation to the real earthworks. The reconstructed household E1 and this barn use the same local frame convention. See [the roads and trial plots](green.md).

**C** The exact entry between the small structures on the west side of the enclosure remains uncertain. The turning area, bank profile, placement of the working openings, degree of wear, blocking sequence, wall thickness and finished slope are choices for testing. Following the northern field access as far as the edge of the study does not establish a right to cross the barn yard. Only a short worn apron extends from the north door. There is no south service path. Both trials retain a level surface below all broad openings. Choosing the blocked version shortens the exposed eastern infill wear while preserving the pad under the blocking wall.

## Local placement

The centre is `(−47.95, 129.32, 4.10)` with U at **96.3° anticlockwise from east** and V positive westward. The design floor is 157.20 m ODN. The modern EA survey under the footprint averages about 157.22 m ODN. Against the prior fields and road study, the finished 28.72 × 8.22 m surface change ranges from a 44.1 cm cut to a 22.6 cm fill. The slight crossfall at the gates continues out to the courtyard. The first 90 cm outside each threshold remains level.

| Access | Local position at wall | Graded width | Maximum grade over 40 cm within the first 5 m |
|---|---|---:|---:|
| Southern pair | U −5.35, V ±4.11 | 3.00 m | 16.29% west, 14.07% east |
| Northern pair | U +4.00, V ±4.11 | 3.00 m | 18.89% west, 10.30% east |
| North service | U +14.36, V 0 | 1.44 m | 12.14% |

The eastern passage uses a 2.78 m architectural opening in the open trial. The 3 m grading width also supports its reveals and any later blocking.

The ground object exposes four stationed lines in `ground.manor_ways`. Use `line.at(s)` for plan position and nominal grade and `ground.height(x, y)` for the physical surface.

| Line | Plan start and end XY | Length | Peak 40 cm grade | Maximum support error |
|---|---|---:|---:|---:|
| `track` | (−85.50, 88.24) to (−95.30, 160.25) | 72.94 m | 14.59% | 10.65 mm |
| `entry` | (−89.29, 128.00) to (−65.31, 127.83) | 24.04 m | 9.01% | 3.98 mm |
| `south` | Turning area to (−51.45, 123.55) | 15.13 m | 9.21% | 3.37 mm |
| `north` | Turning area to (−52.47, 132.84) | 14.04 m | 16.01% | 4.13 mm |

## Applying and checking

Use `ground = holding_manor_ground.apply(ground, blocked=False)` once after the green layout and before mesh creation or planting. Pass the same blocked flag to the architecture. Omitting this layer leaves the preceding terrain unchanged. `ground.manor` exposes the floor and coordinate methods. The broad planning mask `ground.manor.reserve(x, y)` keeps unrelated trees away from the approach, yard and adjoining manor buildings. Extend the suggested upper walk limit to `holding_manor_ground.UPPER` at (197, 165). This gives 3,185 × 3,937 samples at 12.5 cm using the same lower corner as the green.

With fields, the common oven and E1, the additional 146,798 terrain triangles bring the surface to 2,386,230 triangles. The complete mesh passes the edge and face support checks. Samples across ±95.5 cm of the six earlier roads retain their heights and cover. A second test uses the controlled oven, blocked east openings and empty East Row. The optional export argument checks a matching existing pack and its collision rectangles.

~~~powershell
python tools/check_holding_manor_ground.py --oven common
python tools/check_holding_manor_ground.py --oven controlled --blocked --without-e1
~~~

Elevations © Environment Agency 2022, Open Government Licence v3.0.
