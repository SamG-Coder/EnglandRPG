# Exposed chalk and repaired walling

The [H01 dwelling and barn](buildings.md) and [E1 house](east.md) test the [building sequence](../../history/place.md) with the existing frame, doors, shutters and floor levels. All dimensions below describe the models.

## What survives

**E** Dyer describes irregular chalk foundations and scattered sandstone at Wharram Percy. Raising timber off the soil allowed damaged chalk to be reset under a propped frame. His comparison with neater, squared work at Cowlam is important here. [W1, pp. 329–330](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=345). He identifies the ruins of the twelfth-century South Manor as one source of reused sandstone and questions how closely that material was guarded. [W1, p. 338](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=354). No individual stone in the scene has an assigned origin.

**E** In the West Row north excavation the final Building 10 had a bank of broken chalk without a surviving facing. The survey suggests that it might have supported a timber wall plate. This is one phase of a different building. It leaves open a simpler, less exposed rubble base in 1368. [W6, p. 57](https://historicengland.org.uk/research/results/reports/6454/WharramPercyDesertedMedievalVillageNorthYorkshire_ArchaeologicalInvestigationandSurvey_SurveyReport#page=62).

**E** The [Herefordshire Council account of medieval village construction](https://htt.herefordshire.gov.uk/herefordshires-past/the-medieval-period/villages/how-were-village-houses-constructed/) illustrates a wider English practice of weaving small wood and covering both sides with an earthen mixture containing chopped straw. It also discusses possible chalk or lime additions. This distant comparison cannot identify the local binder, species of rod, coat colour or degree of upper infill.

## Reconstruction

**R** On H01 the [base](../../../tools/blender/holding_build_stone.py) occupies about the lowest 0.37 m. The [H01 rubble](../../../tools/blender/holding_build_rubble.py) follows local bedding heights. Broad stones sit low, smaller pieces close the upper bed and some deep stones displace part of the middle bed. The next layer bridges these changes. At the corners a long piece covers the end of the adjacent wall, and the next one turns the other way. Each projecting face has two fracture planes with chips, a narrow shoulder and worn edges. The generator probes the laid faces in both directions along potential joints to size short wedges. These partly fill the gaps over a recessed earth bed of varying thickness. Mud darkens the lower surfaces. A few warmer stones test a sandstone inclusion. [E1](../../../tools/blender/holding_east_wall.py) retains its differing bed heights and spliced sill. The adjoining two dwellings retain their earlier stone shapes.

**R** The [coat](../../../tools/blender/holding_build_parts.py) turns into the openings. Its worn section exposes a short span of alternating horizontal rods over uprights set about 148 mm apart. The outer weave seats against the stakes and disappears inside the remaining coat. The wattle is modelled only around losses. Continuous backing keeps the wall closed. These checks address contact and enclosure. They do not establish the structural performance of the frame.

**C** Neither the three irregular beds nor the bonding pattern at the corners can be recovered from the local account. They test one way of setting uneven lengths of stone. The model includes a continuous core for support and enclosure. A driving point or the rear of a buried piece can enter the core or the neighbouring stone.

**C** The patches record possible local failure and repair. At H01 a loss under the eaves exposes older work west of the main window. Two unequal, overlapping strokes renew a smaller area east of the door. A separate repair lies close to the barn entrance. E1 retains its south renewal and has a small one on the east return. Water from the ends of projecting sills leaves narrow interrupted stains. Frequent contact wears the clay next to the entrance linings. The replacement coat partly covers the earlier splash marks. Colours, relative ages, placements and exact dimensions are staging choices.

## Surface detail and checks

The [material generator](../../../tools/blender/holding_build_daub.py) draws tapered and branching checks, broken straw, patches of coarse earth, and the lips left by uneven application. It generates a separate chalk surface with mineral variation, small breaks and fine pores. Both use relief in metres for the normal map. Pigment, surface orientation and roughness remain independent of illumination. The [tile records](../../../tools/blender/holding_build_maps.py) also serve existing plaster and chalk elsewhere in the village.

| Material | Repeat | Samples per side | Added bytes in three RGBA8 planes |
| --- | ---: | ---: | ---: |
| Daub and wash | 2.64 m | 1,664 | 20,643,840 |
| Broken chalk | 0.93 m | 1,024 | 9,437,184 |

Run the following [BlenderCLI check](../../../tools/blender/holding_build_plinth_check.py) at the root of the repository. It builds in memory and leaves the native scene files alone.

```powershell
& 'D:/BlenderCLR/install/blender.exe' tools/blender/holding_build_plinth_check.py
```

| Wall groups | Triangles | Change from village12 | Supported solids |
| --- | ---: | ---: | ---: |
| H01 house | 540,952 | +147,748 | 678 |
| H01 barn | 547,640 | +166,956 | 616 |
| South neighbour | 436,498 | +25,632 | 901 |
| North neighbour | 371,076 | 0 | 666 |
| E1 | 469,940 | +141,428 | 861 |
| **Total** | **2,366,106** | **+481,764** | **3,722** |

The totals include the daub, wattle, earth bed and stone facing before the independent ground apron. Each volume passed winding, edge closure and support tests. The native seams retained the positions on every triangle. The smallest absolute chart determinant exceeded 3.80 × 10⁻⁷. The maps added 30,081,024 bytes. The [complete building](../../../tools/blender/holding_build_check.py) and [E1](../../../tools/blender/holding_east_check.py) checks also cover clearances and wall gaps.

The H01 rubble and earth beds add 57,708 triangles over village14 with unchanged maps. The house has 637 stones and wedges and the barn with its hipped east end has 554. For each one the check rejects intersections between triangles with no shared vertex. The exposed faces project up to 93 mm from the wall datum. The entrance, wall envelope and neighbouring yards keep their earlier collision rectangles.

Compare the doorway from (−4.031, 10.945, 1.019) towards (−6.280, 12.984, 0.325) at 37 mm. For the return use (−2.823, 11.772, 0.914) towards (−4.225, 12.988, 0.279) at 35 mm. The first checks of these views used CPU Blender previews of geometry and vertex colours on a 36 mm sensor.
