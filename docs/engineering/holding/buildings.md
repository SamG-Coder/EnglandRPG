# A farmstead on the West Row

The [H01 brief](../../history/place.md#work-one-holding-before-building-a-row) defines an experiment in circulation. These buildings are original interpretations for the September 1368 study. None has a household attribution. The two surrounding plots test scale and the sight line along the lane. Their simultaneous occupation is a creative assumption.

## From an excavated base to a roof

| Class | Reading and use | Limits |
|---|---|---|
| E | The [Wharram synthesis, pp. 314–316](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=330) discusses an example of parallel working and domestic buildings, a three-bay frame carried by four pairs of curved timbers and different possible uses for similar footprints. | The unusually long example on Site 12 has its own unresolved history. A byre or domestic oven would need additional evidence. |
| E | [Dyer and contributors, pp. 329–330](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=345) discuss hearths, local chalk under timber, other stone mixed in, a protected smoke opening, shuttered windows and the possibility of a stone pivot. | The wall bases do not resolve the height of the superstructure, plaster recipe, roof pitch, joints or precise openings. The glazed example remains exceptional. |
| R | Explore curved pairs on separate pads, with ties, high collars, side carriers, bracing, rafters and horizontal laths. [Stang End](https://www.ryedalefolkmuseum.co.uk/realising-a-vision-stang-end-cottage/) illustrates a later regional example of raising curved pairs. [Hangleton](https://www.wealddown.co.uk/buildings/medieval-building-hangleton/) helps test how different wall and hearth interpretations change light in a room. | Both comparators are reconstructions. Their timber dimensions, dates, roof weights and contents cannot supply missing Wharram measurements. The bearing interfaces overlap in this study. Internal mortices, peg holes and load capacity remain open. |
| R | [Historic England on traditional thatch](https://historicengland.org.uk/education/training-skills/training/webinars/recordings/webinar-on-conservation-of-traditional-thatch) describes how split rods and spars hold material near exposed edges. This trial uses continuous long straw down the slope, a cut transverse face at the eaves and split rods over selected margins. | This technical comparison does not identify a local historic fastening pattern. The number of rods and the distinction between a worn edge and a renewed edge are creative decisions. |
| C | Model a low chalk facing over earth, some warmer pieces, a daubed wall on rods, a separate renewal of the thatch crown and a small local cover over the smoke eye. | The broken patches, split work, ridge ties, earth stains, roof ageing and all individual repairs are proposed histories. No source of robbed stone is assigned. |

## Walking dimensions

The scene uses metres east, north and up. The westward layout axis in the brief has been negated. The [ground](../../../tools/blender/holding_ground.py) supplies the walking surface inside every door. There is no second floor floating above it.

| Structure | Exterior x and y | Floor | Opening |
|---|---|---:|---|
| H01 dwelling | −17.50…−4.00 and 13.00…18.00 | 0.00 | South, x −7.90…−6.80, leaf swung inward. |
| H01 barn | −19.50…−4.50 and 2.00…6.50 | −0.20 | North pair at x −13.22…−10.78, single south at x −12.65…−11.35. Keep the central threshing area available. |
| South neighbour | −17.50…−4.00 and −7.00…−2.00 | −0.50 | South at x −11.65…−10.55. |
| North neighbour | −17.50…−4.00 and 33.00…38.00 | +0.65 | South at x −8.30…−7.20. |

The principal pairs in H01 stand across the building at x −17.16, −12.90, −8.60 and −4.34. The centre bay has an opening in the south rake at x −10.6 above the proposed hearth area. A hood or chimney would change both the working space and the roof. Leave them out. The two drip projections use 0.363 m and 0.434 m of the 6.50 m separation, leaving about 5.70 m between the nominal lower edges. Individual straw ends project farther.

The [generator](../../../tools/blender/holding_buildings.py) accepts another building description through `create(ground, spec)`. Each description carries its own truss stations, pitch, eave projection, surface colours, rain damage, openings and floor. Window and door leaves have thickness and real clearances in the displayed pose. The openings and static swept positions do not implement an interactive hinge or a lock. All four structures use the same detail rules, including curved plaster around lined recesses, bevelled stock, through-pin bearings, iron straps, slider loops and ring pulls. Floor access is checked on all of them.

## Age and repairs

The chalk sits in a broken lower bed with smaller pieces and more closely packed shoulders above. The near-flush earth behind it follows the base of the daub. Small chips occupy some joints. Damp is strongest against the ground and the treatment continues around corners. The chalk mix, weathering and sizes are hypotheses.

The principal house has visible rods at both verges and eaves and exposed wattle on the south. The barn has an older, darker coat and a tied ridge with no extra rods at the lower margins. The south neighbour has smaller packed chalk, a conspicuous repair to the south wall and a double run of spars on an older roof. The north house has a brighter coat with a local renewal to the eastern gable. The differential weathering is a visual test. It carries no claim about tenancy, poverty, plague damage or construction dates.

## The barn's east hip

**E** [Dyer in W1, pp. 315 and 321](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=331) discusses cruck-built barns, thatch and secure storage of the harvest. [W1, p. 330](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=346) identifies the gavel fork, an additional cruck at a hipped end, in some Wharram houses. [Wrathmell, p. 341](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=357) considers the applicability of a common framing model to excavated houses and barns. No east hip on this barn is attested.

**R** The [east hip trial](../../../tools/blender/holding_build_hip.py) keeps three transverse pairs and the western gable. A single blade rises through the east wall from its pad, turns in over the tie and bears the shortened ridge near x −6.75. A pair of braced posts takes the end tie. The diagonals carry the shorter rafters and the eastern ends of the side purlins. The straw sweeps through two rounded corners in one skin. The low folded crown returns onto this slope. In the gabled alternative `end_hip=False`, the front pair of crucks and two verges replace these parts.

**C** The exact sweep, joint details, rounded lip, turned crown and state of wear are choices. The [focused check](../../../tools/blender/holding_build_hip_check.py) tests 221 timber contacts, nine pads on stone cores, 30 laths against the straw and 10,283 rays through the hipped end. It checks intended bearing and coverage by mesh contact. Timber strength, cut joints and actual load capacity remain open.

Both alternatives retain the same 21 shell barriers. The eastern row of sheaves starts at (−6.36, 5.13) so the last bundle clears the chalk and daub. No stored item intersects either shell. The lower clearance bounds are 0.609 m on the barn fixture, 0.657 m on the stores route rounded to the nearest millimetre and 0.539 m along the eastern aisle. Review the slope from (3.394, 7.688, 0.721) toward (−5.76, 4.534, 2.364) at 63° horizontal. From (−8.60, 4.096, 1.386), aim at (−4.728, 4.318, 2.379) at 88° to inspect the blade and tie.

## Material and access checks

See [roofs at walking distance](roofs.md) for the common long-straw geometry and [plinths and wall repairs](plinth.md) for the exposed chalk, wattle, render and joint treatment. The lower arm of each hanging staple passes through the ring and bears against its inner edge. The support check includes these small iron parts.

The [finish pass](../../../tools/blender/holding_build_maps.py) uses separate repeating maps for chalk, daub, longitudinal timber, laid straw, cut stalk ends, hammered iron and cleft slate. The underlying surfaces vary continuously at larger scales. Tile height produces tangent normals. The native colour sampler linearises each of the four sRGB taps before interpolation. The roughness channel multiplies the stored roughness. A partial mean compensation retains different base colours for each material. The eight shared structural tiles use 100,466,688 bytes of colour, normal and roughness planes, plus headers and alignment. This includes the cut-stalk and end-grain records shared with other articles. Their word addresses have to survive float32 conversion exactly. A colour or normal map cannot supply missing geometry or block a ray.

Run from the project root with the local BlenderCLI build. The last command exports only the ground and the four buildings, with their material sidecar. Render a separate integrated review with the yard, vegetation and furniture for sight lines and walkability.

~~~powershell
$blender = 'D:\BlenderCLR\install\blender.exe'
& $blender tools/blender/holding_build_check.py
& $blender tools/blender/holding_build_hip_check.py
& $blender tools/blender/holding.py out/holding_build --tag milestone --layers ground buildings
~~~

| Geometry tested | Source vertices | Triangles |
|---|---:|---:|
| Dwelling | 739,730 | 1,451,492 |
| Barn | 843,329 | 1,656,654 |
| South neighbour | 686,185 | 1,342,650 |
| North neighbour | 636,986 | 1,246,640 |

The four structures have 5,697,436 triangles with point-domain maps on all 2,906,230 source vertices. The [component and roof check](../../../tools/blender/holding_roof_check.py) found 28,772 supported solids, 3,268,503 vertices after native chart splits and a minimum absolute UV determinant of 6.27 × 10⁻⁸. The four buildings share procedural fields, each interpreted in metres against its own chart. Every group has a `holding_material` label in Blender. No photographic association is claimed. See the [mapping code](../../../tools/blender/holding_build_maps.py) for the synthesis of each surface and its calibration to the stored sRGB taps.

| Label | Mesh groups | Tile pixels | Metres per repeat U × V | Physical hypothesis |
|---|---:|---:|---:|---|
| `chalk` | 12 | 1024 × 1024 | 0.930 × 0.930 | Local pale mineral, chips, pores and darker damp faces. Includes chalk-rich bedding and padstones. |
| `plaster` | 4 | 1664 × 1664 | 2.640 × 2.640 | Rubbed daub, short straw, coarse inclusions and local drying checks. Expose the woven backing only inside a worn recess. |
| `timber` | 41 | 1280 × 2048 | 0.497 × 1.540 | [Riven and dressed stock](wood.md) with long grain, knots, tighter latewood and pegs. End grain receives its own chart across the cuts. |
| `endgrain` | shared cuts | 512 × 512 | 0.406 × 0.406 | The cut ends of timber components share an independent transverse chart. |
| `straw` | 12 | 768 × 1024 | 1.226 × 1.785 | Compressed stalks running down the pitch and a different sweep over the tied crown. |
| `stubble` | 4 | 768 × 768 | 0.292 × 0.292 | [Packed cut culms](../../../tools/blender/holding_craft_maps.py) over the ragged lip, stretched in the direction of the sloping cut. |
| `iron` | 4 | 384 × 384 | 0.192 × 0.192 | Small-scale hammer facets, oxide, through-pins and polished wear. |
| `slate` | 3 | 384 × 384 | 0.575 × 0.575 | Flaking split surfaces on the three experimental smoke covers. |

For an extension in the same export process, call `holding_buildings.make` before adding charts. Each entry in `holding_build_parts.SKINS` is keyed by object name. Store its material label, two-component per-point coordinates in repeats, and the corresponding world positions in exactly the exported order. Call `holding_buildings.pack` after `bench.export` and the terrain's detail pass. Its `MATERIALS` dictionary then contains the exact header address in words, physical `metres` pair, three `tint` factors and a `roughness` multiplier. The sidecar is shared. Do not serialize the dictionary into the vertex stream or hard-code the addresses.

The [BlenderCLI check](../../../tools/blender/holding_build_check.py) verifies finite normals, nonzero triangle area, positive signed volume per group and two opposing uses of every edge. It checks a clear 62 cm central strip in each of five entrances, with 2,080 rays at heights 0.096–1.917 m and 30 cm radial clearance at sampled centre positions against 75 static building rectangles. Seven open windows pass a centre ray. An exterior wall check found a solid surface at all 14,878 sampled points outside openings. All 5,318 vertical roof probes met a surface, including the cover over the smoke opening. These are discrete tests on the structural meshes. They cannot rule out an intervening sliver, validate the weight of a roof, measure ventilation or guarantee access once an object has been put down in a passage.
