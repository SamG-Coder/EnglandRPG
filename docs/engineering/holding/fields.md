# September above Wharram Percy

At the West Row gate the first rise belongs to the crofts. The longer runs of cut straw appear on higher ground. Looking up from the pool, the steeper chalk shoulders carry broken patches of grass. Approaching the edge of a harvested strip reveals standing cut ends, flatter margins and sheaves leaning together.

## What fixes the pattern

**Evidence.** [W1, fig. 106 and pp. 294–295](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=309) brings together field survey, aerial evidence and much later descriptions of the vicar’s lands. The western ridging runs predominantly north–south, changing direction across the approach to Birdsall. The southern and eastern uplands have more than one alignment. [W1, p. 318](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=334) discusses two cropping areas, grazing on the intervening fallow and the different use of steep dales. The earlier pollen assemblages include cereals and chalk grassland indicators such as plantains. Their dates and preservation limit what they tell us about this particular harvest. See [W2, pp. 175–185](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_X_Water_Resources.pdf#page=187).

**Reconstruction.** The [2002 survey, W7](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_fold-out2x1a.pdf) guides the settlement limits. The [Environment Agency surface](../../history/atlas/README.md) supplies modern levels. The interpretation follows those slopes around the dale heads, with the working strips beyond the croft ends. The former east–west ridges behind the southern row have an uncertain relationship to later occupation. See W1 pp. 41 and 295. Their area remains predominantly in turf. The [1368 allocation in the history brief](../../history/place.md#reading-the-fields) describes relationships and shares. This study leaves the location of Middlegates open.

**Creative choices.** The crop assignments, widths of individual lands, colours of the stubble, local scuffs and the small amount of grain awaiting removal are authored. Several strips can carry a similar crop. The boundary turns are grassed. No individual household, yield, animal count or right of access follows from a change in colour. The distribution of fallow within this small window need not equal that of a whole township.

| Local area | Working placement in metres | Treatment |
|---|---|---|
| Western fields | West of X −179 to −227 according to northing | Bowed strips with darker furrows, a turning head and stubble below the northern break |
| Eastern shoulder | East of X 32 to 116 and south of a curving lip near Y −166 to −302 | Two alignments divided by a grassy baulk, stubble and regenerating fallow |
| Southern edge | West of X −170 beyond the Drue Dale hollow | A small visible corner of the next block |
| Slopes and crofts | Between the cultivated shoulders, clear of active surfaces | Chalk colour on steeper exposed ground, stronger greens in shallow hollows and rougher refuge strips beside grazed turf |
| Northern edge | Mainly north of Y 190 | A narrow trial of meadow with a slight transverse grain |

Local metres are east, north and up from the [holding datum](ground.md). The values in the table are placement ranges. The terrain in this crop still contains later features including the railway. The layer assigns no medieval function to them.

## Walkable terrain and contact

Apply `holding_fields.apply(holding_routes.apply(Ground()))` before `ground.make()`. Omitting this step restores the [routed surface](routes.md). The higher resolution mesh uses the same soil and turf maps with independently interpolated colour and root mat weights. The method `ground.arable(x, y)` returns the amount under strips, including fallow, and `ground.cut(x, y)` gives the recently cut portion. Each accepts scalar or broadcast NumPy input. Keep the centre of an open strip available to the plough.

The finer surface contains 904,048 vertices and 1,807,722 triangles. Additional samples follow the measured shape outside protected areas. A short binomial filter softens the distant profile. The bank uses perpendicular distance to the two curved sides and their end caps. The old horizontal distance exaggerated the slope where the shoreline turned east. The new 12.5 cm collar eases into the old bed and landing. The water level and polygon are unchanged.

| CPU check | Result |
|---|---|
| Mesh interrogation at one point inside every triangle | Maximum height discrepancy 0.000753 mm |
| Holding, road and three paths, enclosure edges and 167,914 churchyard samples | Identical heights and grass availability to the routed terrain |
| Cross section at Y −80, X −285 to −200 | Median furrow spacing 10 m and crown to trough rise 16.3 cm in the model |
| Bank near the head of the pond, X −55 to −44 and Y −296 to −290 | 99th percentile gradient fell from 1.027 to 0.324 |
| Water edge and bed | Minimum cover 5.3 cm over the sheet edge and maximum sampled depth 98.8 cm |
| [Wet vegetation](margins.md) on this terrain | 39,120 supported sections in 1,102,736 triangles, minimum path clearance 89.2 cm and nine clear sights across the water |

## Gathered grain and local planting

`holding_fields.make(ground)` adds seven runs of harvested grain beyond the present walk. Six or eight tied sheaves lean together in each stook, with the cut ends seated on the measured surface. The 31 stooks comprise 216 sheaves. They share the yard’s mapped straw and cord. The assembly test traces 5,093 parts to their supports, including individual fibres and projecting ears.

Call `holding_fields.patch_library(ground)` only for an instance-aware export. Each ordinary Blender prototype carries the native metre charts and sits around its own local origin. The returned dictionary maps each matching part name to placement rows `[x, y, z, yaw, scale, dx, dy]`. Start by multiplying the local XY by the positive scale and rotating by yaw in radians. If the resulting horizontal displacement is `(u, v)`, the world position is `(x+u, y+v, z+scale*local_z+dx*u+dy*v)`. The final two terms follow the terrain gradient in world axes. Normals require the inverse transpose of that linear transform. Suppress the original local draw when using the placements.

| Stock | Objects | Placements | Source triangles |
|---|---:|---:|---:|
| Cut grain with broken hollow stalks | 3 | 2,250 | 52,500 |
| Fallow with old stems and new growth | 2 | 750 | 25,584 |
| Rough dale grass | 4 | 3,200 | 38,976 |
| Grazed croft with low rosettes | 3 | 1,800 | 30,900 |
| **Total** | **12** | **8,000** | **147,960** |

The leaf and straw families use codes 7, 18 and 21. Candidate patches follow the slope and clear the active paths and buildings. A planting fails if a single root floats or a whole section would be buried. The 3,136,500 individual planted sections include narrow stems, rosettes and dry spikes. With single-precision transforms the shallowest root vertex still had 9 mm of cover and the lowest tested crown extended 11 mm above ground. Instancing avoids expanding 98,689,800 triangles at export. The terrain increase, gathered grain and stock meshes together add 2,294,134 source triangles. The Blender test checks geometry and transform data. A native draw and a moving camera still need separate validation.

## Optional oven ground

[W1, pp. 316 and 342](../../history/sources.md#wharram-percy) supports a common oven and discusses a possible common site. The two trial sites below are alternative design tests. The second overlaps a later farm terrace in W7. Its lower cost in this exercise cannot settle the medieval location.

Use `holding_oven_ground.apply(ground, trial)` once after the optional fields and before placing the building. Both 6 × 7 m pads open west to a 7 × 5 m forecourt. The pressure of feet continues to the verge. The wheel beds stay clear. Cut and fill compare a 20 × 18 m window around each platform at 12.5 cm spacing with the fields layer enabled. The quantities omit cartage, compaction and spoil handling.

| Trial | Floor centre XYZ | Cut and fill | Maximum approach grade over 40 cm |
|---|---|---|---:|
| `common` | 14, −55, −6.76 | 15.49 and 41.59 m³ | 22.02% |
| `controlled` | −8, −127, −11.72 | 5.97 and 7.10 m³ | 20.19% |

## Reproduction

Run from the project root. The optional `--export` check expects the same layers. Include `--oven common` or `--oven controlled` only if that ground trial was included.

~~~powershell
python tools/check_holding_fields.py
& 'D:/BlenderCLR/install/blender.exe' tools/blender/holding_fields_check.py
python tools/check_holding_fields.py --export out/holding/village
~~~
