# Domestic fire on West Row

The [room inventory](../../../tools/blender/holding_inside.py) puts a two-handled vessel beside a compact, open cooking fire. Only H01 and the southern dwelling have live coals in this trial. In the northern house a pair of spent brush ends and loose cinders lie on a cooler, raked bed.

## Evidence and interpretation

**E** [Dyer in W1, p. 334](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=350) discusses the numerous ceramic cooking vessels and how boiling or stewing saved fuel. His domestic scene on [p. 340](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=356) uses traded wood as one possibility.

**E** [Brears in W1, pp. 352–353](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=368) describes limited fuel on the Wolds, hedge trimmings, burnt chalk, twigs and larger charcoal fragments. A dying wood fire can leave charcoal under ash. He also argues for imported charcoal and considers dried dung and coal. The proportions, species and source for a particular cottage remain open.

**R** A little wood, partially spent kindling and ash over a low hearth test one reading. The pot stands on the compacted bed beside the heat without an iron stand. [Vroom, p. 385](https://iris.unive.it/retrieve/e4239ddb-403b-7180-e053-3705fe0a3322/16_vroom.pdf#page=34) discusses side heating of flat-based cooking vessels by comparison with manuscript images. The study concerns Butrint and supplies a practical comparison only. This test preserves the vessel's original position and shape.

**C** The two loose groups of scorched chalk leave an opening for raking. [Cleft wood](../../../tools/blender/holding_hob_wood.py) leans into the heat. Burnt surfaces retain streaks of bark and torn flakes. Oblique cut ends expose darker checks. Narrow channels open between raised charred lips. Broken shells cover part of each irregular coal. At the raked edge, the ash thins and mixes with the packed earth. The forked brush, location of the cracks, pattern of hot coals, chalk, ash and time since tending are proposed details. These fixed meshes test appearance and contact. They do not simulate fuel consumption, cooking or air flow.

## Lighting handoff

The [bed generator](../../../tools/blender/holding_hob.py) creates two opaque groups with charcoal maps for each active fire. `Hearth | Exposed ember cores` identifies the cooler bed and `Hearth | Heat fissures` the hotter channels in the wood. The south pair have the suffix `.001`. The north hearth has neither. Both groups retain their dark physical base colours. The native renderer controls the light.

Relative to the room's hearth point the vessel origin is (−0.173, 0.061, 0.032) m and the fire source is (0.166, −0.158, 0.095) m. The H01 source is (−10.434, 15.522, 0.095) m in village coordinates. The source lies 11.02 mm above a core in H01 and 17.81 mm above kindling in the south room. A ray straight up from each point clears the fuel.

| H01 group | Area-weighted centre relative to source, m | Mesh area, m² |
| --- | --- | ---: |
| Exposed ember cores | −0.00032, −0.01623, −0.04611 | 0.10633 |
| Heat fissures | −0.02496, −0.00395, +0.01781 | 0.00599 |

Areas include buried surfaces. Actual exposed area varies with occlusion. The data above give positions and geometry for a lighting study.

## Geometry and access

Run the [focused checks](../../../tools/blender/holding_hob_check.py) from the repository root.

```powershell
& 'D:\BlenderCLR\install\blender.exe' tools/blender/holding_hob_check.py
```

| Hearth | Supported solids | Source vertices | After chart splits | Triangles |
| --- | ---: | ---: | ---: | ---: |
| H01 | 1,221 | 97,120 | 110,843 | 187,556 |
| South | 815 | 69,138 | 78,537 | 133,548 |
| North | 354 | 37,411 | 42,126 | 72,874 |

The contact graph links each piece to the floor. Every hot slit contacts wood and no individual solid intersects itself. Twigs clear the cut faces of all split logs. All three cooking pots touch their ash bed and clear the fuel. The three existing collision boxes are unchanged and cover every piece. Each vessel retains the same 31,008 triangles with identical corner coordinates and charts. The [H01 clearance test](../../../tools/blender/holding_hooks_check.py) still passes with all furnishings in place.

Review the fuel in H01 from (−9.48, 14.98, 0.564) toward (−10.478, 15.564, 0.191) at 48° horizontal. For a low view use (−9.79, 15.574, 0.224) toward (−10.486, 15.51, 0.147) at 59°. Checks from these positions establish a line of sight to some coals. Animation, exposure and smoke are separate native tests.
