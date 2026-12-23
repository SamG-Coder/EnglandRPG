# Walking the West Row holding

Stand at the gate and look west. The dwelling occupies the high side of the yard. The straighter run between the walls takes a cart towards the working area. A narrower tread turns behind the stack and skirts the north end of the garden to reach the croft. Looking back down the same slope, the compacted yard gives way to two wheel beds in exposed chalk.

## What fixes the location

**Evidence.** The [Environment Agency 2022 composite](https://www.data.gov.uk/dataset/01b3ee39-da3f-47b6-83da-dc98e73a461f/lidar-composite-dtm-2022-1m) gives modern ground at one-metre intervals. The contributing surveys have ±15 cm vertical RMSE. The [local atlas](../../history/atlas/README.md) records the tile, projection, contributing survey, checksums and limitations. The [loader](../../../tools/terrain.py) verifies that data on each construction.

The [2002 earthwork survey, pp. 30, 57–58](https://historicengland.org.uk/research/results/reports/6454/WharramPercyDesertedMedievalVillageNorthYorkshire_ArchaeologicalInvestigationandSurvey_SurveyReport#page=62) distinguishes Track 4 along the West Row frontage from a hollow way used later. It describes six regular tofts averaging about 18.5 m of frontage and one smaller plot. It interprets the more open ground behind the front yards as possible gardens. See also [W1, pp. 33–38, 314–316 and 321](../../history/sources.md#wharram-percy) and the [H01 layout study](../../history/place.md#work-one-holding-before-building-a-row).

**Reconstruction.** Coordinates are local metres east, north and up. The origin is E485876.5 N464434.5 in British National Grid, at 153.10 m above Ordnance Datum Newlyn. Thus atlas column 376 and row 265 mark the south-east corner of the working plot. The dwelling centre lies 1.35 m from the atlas West Row reading point. That point was placed by eye. This proximity identifies a plausible part of the slope. Neither a surveyed footprint nor an occupation in 1368 can be inferred from it.

**Design choices.** H01 keeps the 40 × 20 m working envelope. Its westward coordinate becomes negative local X. The two adjacent house pads test sight lines and access at the same spacing. Their locations, the gate returns and the timing of repairs are provisional. Stationing a household on the row does not determine its tenure. The open route past the gate and the route into the private yard have different functions.

## Elevations and earthworks

The unmodified 41 × 21 toft samples give a fitted gradient of −7.69% east and +3.63% north. Across the dwelling the ground drops far enough to require a real cut and fill. The floor datum was chosen close to the measured mean. The barn sits a step lower. All four trodden floors belong to the ground mesh.

| Footprint | X and Y bounds, metres | Modern mean, m ODN | Finished local Z, m | Cut / fill, m³ |
|---|---|---:|---:|---:|
| Dwelling | −17.5…−4, 13…18 | 153.101 | 0 | 8.26 / 8.16 |
| Barn | −19.5…−4.5, 2…6.5 | 152.883 | −0.20 | 2.76 / 3.91 |
| South house | −17.5…−4, −7…−2 | 152.643 | −0.50 | 11.30 / 8.39 |
| North house | −17.5…−4, 33…38 | 153.750 | +0.65 | 9.02 / 9.05 |

The table compares the model to bilinear interpolation of the modern survey, with 6.25 cm integration cells. These are repeatable model outputs. Excavation, collapse, later farming and modern access could each have changed the starting surface. Across H01 including the yard, the calculation gives 58.05 m³ of cuts and 32.76 m³ of fills. The destination of any surplus is unresolved. Reuse in a boundary is one possibility to test.

The [ground generator](../../../tools/blender/holding_ground.py) retains the source array. It blends a six-pass local binomial filter within the occupied strip, the garden and the lane. A shallow interception run along the uphill end of the house and a dip beside the east wheel bed give water possible exits. Water flow, wetness and the course of a medieval drain remain unverified. Each apron grades back into local earth, with extra room at its downhill end. The gate centre at (0, 9.7) is −0.80 m. The lane centre passes (2.5, 9.7). Across 301 mesh sections the wheel beds have median spacing 1.51 m and median depth 46.8 mm below a chord across the shoulders. The spacing tests a North Manor observation recorded in W1. The depth, wear and route are choices for this holding. The [cart’s turning apron](yard.md) follows the same two tangent arcs used to check clearance. The terrain stays at its original height under the wheels and the shaft rest. The [route study](routes.md) extends the frontage downhill.

## Mesh and materials

The ground-only mesh has 241,775 shared vertices and 483,176 triangles. The finest 6.25 cm grid covers X −20…6 and Y 2…18. Seven rings double the spacing out to 8 m. The last ring reaches all outer survey cell centres. Split coarse edges use the finer ring's actual midpoint. This leaves a single open rim at the crop boundary. The outer relief provides context only. The crop ends before the full natural horizon and includes later earthworks, the railway and altered water surfaces.

`Ground.height(x, y)` and `Ground.cover(x, y)` accept scalars or broadcast NumPy arrays. Each interpolates the same triangles that Blender exports, including split edges. Cover ranges from zero on bare ground and thresholds to one in undisturbed turf. Use it when seating separate plants. The scatter pass owns their geometry.

After the BlenderCLI export, [ground detail](../../../tools/blender/holding_ground_detail.py) maps only this part. Each 6.144 m repeating field has 2048 × 2048 texels at a nominal 3 mm pitch. Its three RGBA8 planes carry linear-light pigment encoded as sRGB, tangent normals from a periodic height field, and roughness. A saved Blender file alone shows the broad vertex material.

**Evidence.** The [English Heritage survey, section 2](https://historicengland.org.uk/research/results/reports/6454/WharramPercyDesertedMedievalVillageNorthYorkshire_ArchaeologicalInvestigationandSurvey_SurveyReport#page=9) records very little flint in the upper chalk and describes thin soils on the Wolds. The [Site 46 soil survey](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/site_46.pdf#page=1) records mostly rendzina, with gleyed calcareous soils by springs and watercourses. This was a 1977 observation. It gives no exact sample of a medieval yard.

**Reconstruction.** The exposed ground varies between warmer earth, patches of pale crushed chalk and broken dry crust. Each chip carries an inclined face and irregular fracture edges. Occasional larger flakes have a partial split. One side can press into the soil under a thin rim of darker silt. This changes the local slopes and the exposed pigment. Stems lie between them and the darker inclusions represent soil crumbs and small cavities. At the edge of the turf, small gaps open between crowns. The second record carries wiry runners, bunches of flattened blades, dry straw and occasional broad leaves folded along their midribs. The directions of bending vary across the texture. These are low surface details beneath the separate standing vegetation.

Call `holding_ground_detail.apply(path, data, ground)` to pack both. The soil record begins at word zero. The turf record follows at word 12,582,914 with no intervening padding. The next free word is 25,165,828. The export and ground check below print the paired SHA-256 for comparison on the same installation. Omitting the ground argument retains the earlier single-record interface.

For the pair, all three vertices of each triangle keep the soil address in `uv.z`. The fourth component is `−1 − ground.sward`, encoding zero root cover at −1 and a complete mat at −2. It interpolates across the verge. Positive cutout labels remain available for leaves. `ground.sward` describes the material left after traffic or digging. `ground.cover(x, y)` further varies the density of upright plants. Neither changes with the time of day. The packer compensates the tint and roughness using the per-vertex mixture of both records' means.

## Ground in the path tracer

The [terrain uploader](../../../src/renderer/terrain.rs) packs pigment and roughness into one two-layer image and normals and relief into another. Where the device and scene support it, this replaces 96 MiB of source records in the GPU material buffer. The [shader](../../../shaders/ground.glsl) projects each primary ray's footprint into the triangle's texture coordinates. Close views preserve the original texel values through four metres. Farther out, anisotropic filtering integrates detail along the slope. The software path uses the original records and a smaller mip chain. Offline accumulation keeps full source detail.

The faces of the lane are 12.5 cm wide. As a rule they lean 1.7° away from the smooth surface through their corners, and in one place of a hundred by 12°. Under the sun of the older modes, 39.8° high, the light on them varies by 6% for that reason. Under a sun 4° high it is 36%, and at sunrise the road lay in squares. By the [hours of the living village](sky.md#the-hours-of-the-living-village) light therefore falls on the smooth surface. Its normal takes the place of the face's own in the [material](../../../shaders/material.glsl), and the rays to sun, moon, sky and fires [start from there](../../../shaders/trace.comp). Where the ground is round, that surface lies above the face, by half the way to the planes that touch it at the corners. On bare soil this is a quarter of a millimetre as a rule, 3.7 mm in one place of a hundred and 14 mm at most. A hollow is not lifted. The mesh stays as it is, and with it whatever boots stand on. [The test](../../../src/renderer/dawn_test.rs) looks at a round hump under a sun 4° high, where the light has to follow the hump and not its faces. It needs the graphics card: `cargo test --release --locked dawn_test -- --ignored`.

The normal map's alpha channel records local relief. This breaks up the soil and turf boundary without changing pure soil, pure turf or the support height. The standing blades have a separate optical control. Their ORM alpha of 193 sends 62/255 of the diffuse response through the blade. Each blade still intercepts rays across its full area. This fraction and the colours of the [folded blades](../../../tools/blender/holding_blades.py) are visual design choices.

The [tread scatter](../../../tools/blender/holding_relief.py) adds instanced chalk, clods and broken straw. The same triangles participate in camera visibility, shadows and indirect lighting. The contact test checks them against the exported terrain.

## Worn approaches in the village

**Evidence.** [W1, p. 321](../../history/sources.md#wharram-percy) puts paired wheel ruts by the North Manor about 1.5 m apart. The 2002 survey locates an older track along West Row. Those sources give no colour, fresh track marks, tread depth or weather for the morning of this walk.

**Reconstruction.** The [wear pass](../../../tools/blender/holding_loam.py) follows the bearings and wheel centres that cut the terrain. Depressions may expose darker damp earth with a narrower specular lobe. Disturbed chalk gathers on the lips. Short lengths of one shoulder can slump into a rut. Smears, wet hollows and dry infill interrupt each wheel bed independently. Additional displacement is limited to the bare, densely sampled approaches outside the gate swing. Beneath the roof edge a thin splash line follows the building. The intervening strip varies in roughness and colour. The two material records retain 3 mm sampling. The height field for a drying patch includes partial cracks and lifted edges of compressed soil. All these terms enter surface scattering before light transport. There is no shadow in the maps.

**Scene choices.** Irregular central prints, loose stems from the barn, individual clods, chips and the relative dryness of the yard belong to the trial. They cannot identify an animal or a particular passage. [The near scatter](../../../tools/blender/holding_verge.py) clusters broken fragments and shapes the folded cross section of the larger stems. Within the fine part of the road and yard, relief changes by −11 to +7 mm. The gate centre, four house and barn pads and the parked cart keep their support levels. On the worn ground trial, the median depth across 301 sections is 48.3 mm. The median wheel spacing is 1.500 m. Over the same walking sample below, the 99th percentile height discrepancy is 1.90 mm with a maximum of 16.28 mm, or 5.01 and 22.73 mm for the nine-point support.

The [loose pieces](../../../tools/blender/holding_tread.py) include straw with a split at the narrow end and an arched rib, and short groups of thin earth clods along the disturbed shoulders. The clods take their colour and roughness from the adjoining ground. Their shape and exact placement are interpretations. On the trial with the common oven and E1, the [contact test](../../../tools/blender/holding_tread_check.py) checks 3,527 straw pieces, 2,817 chalk fragments and 3,338 pieces of earth along West Row. Each has points above and below the rendered surface and intersects a ground triangle. The test also checks for inverted faces on the straw, inverted solids, folded surfaces and changes to the planting masks. The West Row group uses 463,896 native vertices in 586,232 triangles. The [churchyard approaches](routes.md) add a separate group of small fragments.

## Reproduction

Run these from the project root. The fourth command reads the small ground-only trial and checks the ground geometry, UV orientation, material flags, normal lengths and linear colour compensation.

```powershell
python -B tools/terrain.py --check
python -B tools/check_holding_ground.py
& 'D:\BlenderCLR\install\blender.exe' tools/blender/holding.py out/ground_wear --tag ground --layers ground wear
python -B tools/check_holding_ground.py --wear --export out/ground_wear/ground
& 'D:\BlenderCLR\install\blender.exe' tools/blender/holding_tread_check.py
python -B tools/check_holding.py out/holding/village.json
```

The CPU test checks every internal edge, one unequal barycentric sample in every triangle, all five door approaches, the gate levels and the garden mask. It also mirrors the original 12.5 cm walking grid on X −49…25, Y −28…49. On 100,000 seeded points, grid height differed from the rendered triangle by 1.81 mm at the 99th percentile and 13.29 mm at most. The nine-point foot support gave 5.03 mm and 18.16 mm respectively. These figures apply to the H01 core before any wider route edits. They do not measure frame rate or controller collisions.

Modern elevation data © Environment Agency copyright and/or database right 2022. All rights reserved. Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).
