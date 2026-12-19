# A farmstead on the West Row

The [H01 brief](../../history/place.md#work-one-holding-before-building-a-row) defines an experiment in circulation. These buildings are original interpretations for the September 1368 study. None has a household attribution. The two surrounding plots test scale and the sight line along the lane. Their simultaneous occupation is a creative assumption.

## From an excavated base to a roof

| Class | Reading and use | Limits |
|---|---|---|
| E | The [Wharram synthesis, pp. 314–316](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=330) discusses an example of parallel working and domestic buildings, a three-bay frame carried by four pairs of curved timbers and different possible uses for similar footprints. | The unusually long example on Site 12 has its own unresolved history. A byre or domestic oven would need additional evidence. |
| E | [Dyer and contributors, pp. 329–330](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=345) discuss hearths, local chalk under timber, other stone mixed in, a protected smoke opening, shuttered windows and the possibility of a stone pivot. | The wall bases do not resolve the height of the superstructure, plaster recipe, roof pitch, joints or precise openings. The glazed example remains exceptional. |
| R | Explore curved pairs on separate pads, with ties, high collars, side carriers, bracing, rafters and horizontal laths. [Stang End](https://www.ryedalefolkmuseum.co.uk/realising-a-vision-stang-end-cottage/) illustrates a later regional example of raising curved pairs. [Hangleton](https://www.wealddown.co.uk/buildings/medieval-building-hangleton/) helps test how different wall and hearth interpretations change light in a room. | Both comparators are reconstructions. Their timber dimensions, dates, roof weights and contents cannot supply missing Wharram measurements. The bearing interfaces overlap in this study. Internal mortices, peg holes and load capacity remain open. |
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

## Material and access checks

The [finish pass](../../../tools/blender/holding_build_maps.py) uses separate repeating maps for chalk, daub, longitudinal timber, laid straw, hammered iron and cleft slate. The underlying surfaces vary continuously at larger scales. Tile height produces tangent normals. The native colour sampler linearises each of the four sRGB taps before interpolation. The roughness channel multiplies the stored roughness. A partial mean compensation retains different base colours for the four materials. The material records add 34,996,272 bytes after the terrain map. Their word addresses have to survive float32 conversion exactly. A colour or normal map cannot supply missing geometry or block a ray.

Run from the project root with the local BlenderCLI build. The second command exports only the ground and the four buildings, with their material sidecar. Render a separate integrated review with the yard, vegetation and furniture for sight lines and walkability.

~~~powershell
$blender = 'D:\BlenderCLR\install\blender.exe'
& $blender tools/blender/holding_build_check.py
& $blender tools/blender/holding.py out/holding_build --tag milestone --layers ground buildings
~~~

| Geometry tested | Vertices | Triangles |
|---|---:|---:|
| Dwelling | 484,968 | 953,588 |
| Barn | 494,468 | 971,432 |
| South neighbour | 467,296 | 918,292 |
| North neighbour | 465,530 | 915,012 |

The structure export has 3,758,324 triangles with point-domain maps on all 1,912,262 vertices. The four buildings share procedural fields, each interpreted in metres against its own chart. Every group has a `holding_material` label in Blender. No photographic association is claimed. See the [mapping code](../../../tools/blender/holding_build_maps.py) for the synthesis of each surface and its calibration to the stored sRGB taps.

| Label | Mesh groups | Tile pixels | Metres per repeat U × V | Physical hypothesis |
|---|---:|---:|---:|---|
| `chalk` | 12 | 512 × 512 | 0.930 × 0.930 | Local pale mineral, chips, pores and darker damp faces. Includes chalk-rich bedding and padstones. |
| `plaster` | 4 | 1024 × 1024 | 2.640 × 2.640 | Rubbed daub, short straw, coarse inclusions and local drying checks. Expose the woven backing only inside a worn recess. |
| `timber` | 37 | 512 × 1024 | 0.497 × 1.540 | Riven and dressed stock with long grain, knots, tighter latewood, scarred ends and pegs. |
| `straw` | 12 | 768 × 1024 | 1.226 × 1.785 | Compressed stalks running down the pitch and a different sweep over the tied crown. |
| `iron` | 4 | 384 × 384 | 0.192 × 0.192 | Small-scale hammer facets, oxide, through-pins and polished wear. |
| `slate` | 3 | 384 × 384 | 0.575 × 0.575 | Flaking split surfaces on the three experimental smoke covers. |

For an extension in the same export process, call `holding_buildings.make` before adding charts. Each entry in `holding_build_parts.SKINS` is keyed by object name. Store its material label, two-component per-point coordinates in repeats, and the corresponding world positions in exactly the exported order. Call `holding_buildings.pack` after `bench.export` and the terrain's detail pass. Its `MATERIALS` dictionary then contains the exact header address in words, physical `metres` pair, three `tint` factors and a `roughness` multiplier. The sidecar is shared. Do not serialize the dictionary into the vertex stream or hard-code the addresses.

The [BlenderCLI check](../../../tools/blender/holding_build_check.py) verifies finite normals, nonzero triangle area, positive signed volume per group and two opposing uses of every edge. It checks a clear 62 cm central strip in each of five entrances, with 2,080 rays at heights 0.096–1.917 m and 30 cm radial clearance at sampled centre positions against 75 static building rectangles. Seven open windows pass a centre ray. An exterior wall check found a solid surface at all 14,878 sampled points outside openings. All 5,318 vertical roof probes met a surface, including the cover over the smoke opening. These are discrete tests on the structural meshes. They cannot rule out an intervening sliver, validate the weight of a roof, measure ventilation or guarantee access once an object has been put down in a passage.
