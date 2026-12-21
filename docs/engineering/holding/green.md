# Across Wharram Percy’s green

A walker arriving from the west can turn along the West Row frontage, take the steeper route down through the green or follow a narrower track below North Row. From the lower fork, turn towards East Row. A second way back up to West Row keeps the short walk to the church and pond open. These choices matter on foot. The drop between the two junctions is seven metres.

## Evidence and interpretation

**E** [W1, fig. 9 and pp. 33–38, figs. 14–16](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=41) distinguishes through roads from local frontage tracks and describes houses standing side-on to Road 2B. The eastern tofts have roughly 16–22 m frontages. The ground falls into short crofts behind them. The triangular green has a pronounced slope and uncertain southern extent.

**E** [W6, survey pp. 27–32, 35 and 66–70](https://historicengland.org.uk/research/results/reports/6454/WharramPercyDesertedMedievalVillageNorthYorkshire_ArchaeologicalInvestigationandSurvey_SurveyReport) discusses the relationship between Roads 1B and 1C, East Row and the earlier alignment 2C. The far end of Track 3 is difficult to follow through the slippage. Track 4 gave access to West Row. A continuation to the west formerly grouped with it is later. Track 5a may be old but the relationship of the several branches is uncertain. The southern East Row plots are affected by later work, including a farm approach on Toft 34.

**R** The [2002 plan W7](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_fold-out2x1a.pdf) constrains the relative positions of the arms, frontage bands and turns. A few coarse stations locate each feature against the grid. Cross sections through the [Environment Agency terrain](../../history/atlas/README.md) then set the working line. Some sections at the eastern scar exceed 45% across the slope. Here the path uses a lower shelf up to about 5.5 m from the preliminary reading of the plan. Expect several metres of uncertainty in the plan position and more in the medieval ground level. The modern earthworks include later activity. The engineering measurements below describe the reconstruction.

**C** The short joining tread called `link` is one possible way from the lower fork to the existing frontage. It does not establish Track 5a’s full alignment. The surface grades, rut depths, drainage, chalk wear and status of the trial plots are design choices. No late continuation of Track 4, Tracks 5b or 6, earlier Road 2C, animal pound or new railway crossing is implied. Survey labels describe routes. They imply no specific right of access to the adjoining yards. See the [place brief](../../history/place.md).

## Walking the layout

Metres east, north and up are relative to British National Grid E 485876.5, N 464434.5, 153.10 m ODN. The upper junction is at `(16.3, 59.9)` and the lower fork at `(17.9, −39.5)`. The longer outward treads taper over their last 12 m. The central lengths have worn wheel beds with patches of short turf between them. The existing [church and pond route](routes.md) meets the link at about `(−2.65, −47.8)`.

| Arm in station order | Length | Start and end Z | Peak centre grade over 40 cm | Maximum support error |
|---|---:|---|---:|---:|
| 1B, west to head of green | 224.85 m | +9.469 to −0.542 | 14.01% | 6.90 mm |
| 1C, head to lower fork | 103.76 m | −0.542 to −7.545 | 16.20% | 5.71 mm |
| 2B, fork along East Row | 209.79 m | −7.545 to −21.794 | 14.77% | 5.17 mm |
| 3, head along North Row | 137.76 m | −0.542 to −9.498 | 18.65% | 4.82 mm |
| 4, West Row to head | 30.16 m | −0.232 to −0.542 | 8.98% | 4.18 mm |
| link, fork to West Row | 22.15 m | −7.545 to −4.358 | 23.86% | 9.98 mm |

Sampling at 5 cm intervals gives changes from the modern survey between −30 and +33 cm along the centrelines. There is more work across the slopes. Steeper banks beside the road are intentional. The wheel hollows outside the junctions are about 1.51 m apart, with median depths of 25–43 mm below a chord across the lane. Track 3 has foot wear. Shallow wheel marks curve between the arms of both junctions and fade over their shared turning areas. The road to West Row climbs through a modern scarp. A cubic transition carries the last part of this climb to the existing verge.

## E1 and future plots

**R** E1 is a side-on trial towards the southern part of East Row. **C** Its precise location, occupied date, floor, use and occupants remain open. Its name is a project identifier. There is no claimed match to a particular excavated building. The known early building at the northern end is a separate case. House placement leaves the green, wheel tracks and a route around the low end of the building open.

| Trial | Centre XYZ | Long axis from east | Trial frontage |
|---|---|---:|---:|
| E1 | 46.0, −22.9, −9.47 | +47.7° | 18.7 m |
| E2 | 60.4, −10.3, −10.64 | +39.4° | 18.1 m |
| E3 | 90.2, 11.1, −13.52 | +33.7° | 19.3 m |
| N1 | 36.7, 70.6, −0.42 | +3.3° | 19.7 m |
| N2 | 55.9, 68.9, −1.21 | +12.3° | 18.4 m |
| N3 | 77.3, 72.7, −3.10 | +7.4° | 20.2 m |

Only E1 has been checked for occupation. Keep the other five as hypotheses with their existing slopes. In the plot frame U runs along the long wall, V to the left looking along U. Positive V faces Road 2B at E1. The 11 × 4.5 m floor is set at 143.63 m ODN. The surface change across the floor ranges from a cut of 52.5 cm to a fill of 49.9 cm. Both 2 m wide doorway landings continue level 70 cm past the walls.

| Access | U | V on 2B | Station on 2B | Peak grade across a 1.10 m tread | Maximum support error |
|---|---:|---:|---:|---:|---:|
| Through passage to work yard | −1.04 | +7.543 | 30.272 m | 20.16% | 11.95 mm |
| Around the southwest gable | −6.85 | +7.451 | 24.461 m | 20.71% | 12.16 mm |

## Integration and tests

Call `ground = holding_green.apply(ground, sites=("E1",))` after the [route](routes.md), optional [fields and oven](fields.md) and before terrain creation, plant sampling or the walk grid. Use `sites=()` for roads alone. Omitting the module restores the preceding surface. Each layer returns a new terrain object. The route-only revision keeps the existing `ground.lane_x(y)` contract for West Row. On the new arms use `ground.green.roads[key].at(s)` for the plan and nominal centre grade, then `ground.height(x, y)` for actual supports. `ground.green.approach("E1", via_gate=True)` returns station and local V at the gable branch. Omitting the flag gives the passage.

`ground.green.reserve(x, y)` protects a 5.6 m strip either side of the coarse controls and allows space for future yards. Apply it before placing tree trunks. A separate BlenderCLI check of the [8,000 field instances](fields.md) on the common oven layout with E1 projected each complete prototype’s bounding circle. The closest patch clears these road controls by 5.81 m, the church and pond routes by 25.43 m, both oven work areas by 65.44 m and the E1 trial yard by 123.15 m. Plant roots and tips still passed the full support test.

The suggested walk grid from `holding_green.LOWER` to `UPPER` spans `(−201, −327)` to `(197, 126)`. At 12.5 cm it needs 3,185 × 3,625 samples. The CPU test computes the millimetre heights only at the nodes needed for nine-point support. Passing an export also checks the supplied walking grid where available, colliders and packed ground. These tests cover static geometry. Player movement and the final landscape still need review in the native build.

On [fields plus the common oven](fields.md), roads alone add 378,064 terrain triangles. With E1 included the increase is 405,830, for 1,119,903 vertices and 2,239,432 triangles. The open edges all lie on the atlas crop. The worst difference from a face-interior sample is under 0.001 mm. Protected samples in the earlier holding, its wheel beds, church routes, 167,914 churchyard points, selected oven and oven approach keep their previous heights and cover. Refining an unoccupied verge can change its old interpolation diagonal. With the controlled oven selected, a 1.2 mm change occurs 23 cm outside the alternative common queue. Both alternative floor footprints remain unchanged.

~~~powershell
python tools/check_holding_green.py --oven common --roads-only
python tools/check_holding_green.py --oven common
python tools/check_holding_green.py --oven controlled
python tools/check_holding_green.py
~~~

To inspect an existing matching pack, append `--export out/holding/village` to the corresponding command. Elevations © Environment Agency 2022, Open Government Licence v3.0.
