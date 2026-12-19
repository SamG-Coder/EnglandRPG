# Short turf, herbs and chalk along the village ways

At a door, look for small shoots just outside the trodden earth. The turf rises towards the shelter of a wall or bank. Spent, branched seed stalks reach above the blades where trampling eases. At North Manor the cart approach and broad threshing doors interrupt the rough growth on the southwest slope.

## Evidence and interpretation

**E · evidence.** [W2, pp. 183–184](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_X_Water_Resources.pdf#page=195) discusses plantain, daisy and salad burnet as indicators of chalk grassland. The authors offer more than one explanation for high ribwort values. Some plants could have occupied the drier sides of the dam, or a larger area might have been recolonising. [W2, pp. 185–188](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_X_Water_Resources.pdf#page=197) describes sedge remains with the shape of the *Carex flacca* group and records ribwort seed and salad burnet fruit. The [modern comparison on pp. 175–176](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_X_Water_Resources.pdf#page=187) helps distinguish chalk grassland from the spring flush. These samples span different times and habitats. No sample establishes the exact flora of a particular yard in September 1368.

**R · reconstruction.** The planted forms follow the [village planting study](../../history/place.md#plant-communities-and-season). All geometry was constructed from measured units and botanical descriptions. References below inform plant habit in the present day. Their photographs are outside the game assets.

| Form | September treatment and reference | Reusable meshes | Full population |
|---|---|---:|---:|
| Damp bank | Glaucous folded fans with triangular culms and spent ears on the upper bank. [RHS glaucous sedge](https://www.rhs.org.uk/plants/3081/carex-flacca/details) supplies a visual analogue. The identification at species level remains open. | 2 | 750 |
| Loose chalk | Partly embedded clasts with irregular flaking faces and a minority of darker inclusions on the trampled verge. | 3 | 1,350 |
| Sheltered grass | Greener groups in the lee of masonry or timber. Wetter and cooler locations retain more live leaf. | 2 | 1,800 |
| Short edge | Torn and folded tips on the outside of wheel beds, approaches and compacted work areas. | 2 | 1,650 |
| Ribwort | Long ribbed leaves radiate beneath dry brown spikes. Compare [The Wildlife Trusts on ribwort plantain](https://www.wildlifetrusts.org/wildlife-explorer/wildflowers/ribwort-plantain). | 2 | 950 |
| Salad burnet | Paired toothed leaflets with small wine-brown heads on open chalk. Compare [Dorset Nature on salad burnet](https://www.dorsetnature.co.uk/pages-flower/wf-98.html). | 2 | 325 |
| Daisy | Short leaves with a small number of pale rays around yellow discs. Compare [Oxford University Plants 400](https://herbaria.plants.ox.ac.uk/bol/plants400/Profiles/AB/Bellis). | 2 | 425 |
| Bent-like grass | Bent upper culms carry loose branching sprays. [Common bent](https://cropscience.bayer.co.uk/agronomy-id/grass-weeds/common-bent) guides the form. The grass species remain open. | 3 | 2,650 |
| Grazed grass | Cropped tips, occasional dry blades and broken, shorter fringe shoots. | 3 | 3,150 |
| Rough pasture | Larger irregular groups on the less worn slopes and especially south and west of the barn. | 2 | 1,950 |
| **Total** | | **23** | **15,000** |

**C · creative choices.** A count means one placed group. It can include several plants and multiple ages of growth. Grazing intensity, plant size, head counts, petal colour, the local scatter of chips and the exact flow of movement are authored. The ground, settlement, door states and rights of access are unchanged. Shoots are static and permeable. The north side of colliders and the aspect of the ground give a soft preference for cooler growth. There is no botanical simulation or stored lighting.

## Integration and ground contact

Use [holding_local_growth.library](../../../tools/blender/holding_local_growth.py) with routed ground after adding all active walls, furnishings, gates and TreeGen trunk rectangles. Merge the returned dictionary into the field patch table. Use the optional limit to vary population between 0 and 15,000. Zero creates no objects.

~~~python
import holding_local_growth
patches.update(holding_local_growth.library(ground, walls))
~~~

[The mesh builder](../../../tools/blender/holding_local_plants.py) emits metre charts, colours and face-constant material families for actual folded blades, stalks, leaves, petals, seeds and chips. Each table key names one Blender object at the local origin. Rows contain world XYZ, yaw in radians, uniform scale and the two slopes dz/dx and dz/dy. Additional meshes named “scattered shoots” follow the terrain directly and remain ordinary scene geometry. The [outer fields](fields.md), [West Row verge](../../../tools/blender/holding_verge.py) and [waterside plants](margins.md) retain their own placement.

- Select candidates in curving bands around surveyed design stations and freely within each yard. Combine wear, sward, shelter, aspect, proximity to the pond and noise at several spatial scales. Weighted random selection and a minimum separation prevent coincident centres. The search grid supplies neighbours only.
- Protect the approach to every active floor, including the E1 passage, gable, work stone and croft, the oven queue, church gates and the North Manor thresholds. Test the enclosing radius of every scaled mesh. Reserve 14 cm at building feet for masonry. Read the masonry metadata when the comparative east end of St Martin’s is present.
- Preserve the West Row verge and allow for the rapidly widening northern pond head. The longitudinal change of bank position bounds the true clearance of the patch. The original waterside habitat starts within 4.45 m of the bank coordinate.
- Estimate slopes on the actual exported terrain triangles. For each placement, sample at one basal and one high vertex of every independent leaf, stalk or stone. Use the common interval of vertical shifts that buries every foot and exposes every crown. Reject the placement if this fails. Aerial parts such as daisies and burnet leaflets must meet their parent stalks.

## Verification

Run the [BlenderCLI check](../../../tools/blender/holding_local_growth_check.py) in a fresh process. It builds source meshes and tests native-precision transforms without expanding the full instance set.

~~~powershell
& 'D:/BlenderCLR/install/blender.exe' tools/blender/holding_local_growth_check.py --structures
& 'D:/BlenderCLR/install/blender.exe' tools/blender/holding_local_growth_check.py --structures --controlled
& 'D:/BlenderCLR/install/blender.exe' tools/blender/holding_local_growth_check.py --structures --controlled --rebuilt
& 'D:/BlenderCLR/install/blender.exe' tools/blender/holding_local_growth_check.py --routes-only
~~~

At full population the 23 meshes contain 178,134 triangles. Reuse represents 127,443,604 placed triangles. Six direct meshes add 149,760 triangles across 6,240 supported blades. The route in isolation uses three direct meshes. Tests cover every stock triangle, chart, surface family and normal, attached parts, 4,732,579 transformed basal and high point pairs, the actual path centrelines and the vertices near the pond. The two full early-chancel cases passed with 2,025 and 2,041 rectangles including test trunks of 24.5 cm radius. Across those two cases the smallest burial measured 4.30 mm and the least crown exposure 3.50 mm including stone. The smallest measured margin beyond a protected tread was 16.1 mm. Actual trunk sizes and the complete placement table depend on the export. Native frame time, temporal stability and appearance require separate in-game checks.

| View | Eye XYZ | Aim XYZ |
|---|---|---|
| E1 wall foot | 39.231, −24.366, −8.843 | 40.531, −24.765, −9.392 |
| North Manor southwest pasture | −64.2645, 106.3913, 5.992 | −58.355, 114.447, 6.420 |
| North Manor foot of the west wall | −54.68, 117.80, 5.074 | −51.46, 119.34, 4.254 |
| Low view towards the southern corner | −57.31, 114.50, 4.759 | −54.73, 115.12, 4.364 |
