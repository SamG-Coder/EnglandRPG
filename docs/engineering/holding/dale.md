# Shrubs on the dale slopes

From the East Row yard, look past the near tree to the opposite slope. Two small groups stand low in the valley, with a higher group on the right and open grazing between them. From the lane below the oven the new crowns stay to the left of the church. At the pool, a few bushes interrupt the rising bank behind the rushes. The landing and the long view over the water stay open.

## What the evidence allows

**E · Local evidence.** [W1, pp. 294–295 and fig. 106](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=310) and the [Historic England site record](https://historicengland.org.uk/listing/the-list/list-entry/1011377) describe extensive traces of cultivation. [W1, p. 318](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=334) distinguishes the steep dales from the ploughable ground and describes scarce permanent pasture supplemented by fallow and stubble. Its figure of 20 acres of wood dates from 1436. The woodland area and any locations in 1368 remain uncertain.

[W2, pp. 175–176](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_X_Water_Resources.pdf#page=187) describes the living comparison, including hawthorn around an earlier pond outline and willow in the vicinity of the church. Its discontinuous sediment samples belong to earlier phases. [W2, pp. 183–184](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_X_Water_Resources.pdf#page=195) suggests a little local elder and willow. Hawthorn escaped detection even in modern pollen samples. Neither the present landscape nor pollen abundance supplies medieval planting positions or tree counts.

**R · Reconstruction.** The [regional landscape study, section on the Western Wolds dry valleys](https://historicengland.org.uk/research/results/reports/8016/HistoricLandscapeCharacterisationofTheEastRidingofYorkshireandKingston-Upon-HullVolume1#page=72) associates expansion of hawthorn scrub with reduced grazing in the modern landscape. Here the animals are assumed to have kept most of the dale open. Isolated thorn and a few short groups survive on irregular breaks in the slope. Some lower groups could represent suckers or regrowth protected from browsing within an older bush. A few willows stand on a low shelf behind an interrupted margin of sedges and rushes. No line marks a new property boundary. The [local vegetation brief](../../history/place.md#plant-communities-and-season) explains the distinction between gathered wood and its source.

**C · Staging.** The 26 groups, heights and turns are authored choices. Seven existing TreeGen recipes supply 44 [hawthorns](https://www.woodlandtrust.org.uk/trees-woods-and-wildlife/british-trees/a-z-of-british-trees/hawthorn), 24 [blackthorns](https://www.woodlandtrust.org.uk/trees-woods-and-wildlife/british-trees/a-z-of-british-trees/blackthorn), three [grey willows](https://www.woodlandtrust.org.uk/trees-woods-and-wildlife/british-trees/a-z-of-british-trees/grey-willow) and two more distant elm shapes. These links describe present-day plants. The [elm study](#leaf-scale-and-crowns) uses wych elm in both age classes. Their identity at Wharram remains open. The photographs guided the spacing of groups against open slopes. Present plantation blocks, the line of thorn around the old pond and modern enclosures were excluded.

## Leaf scale and crowns

**R · Species.** Both elm sizes now use TreeGen's wych elm. The [Ancient Tree Inventory](https://ati.woodlandtrust.org.uk/blog/2026/big-elm-hunting/) describes this tree on lime-rich ground around the northern uplands. That makes it a candidate here. Earlier willow pollen does not distinguish white willow and grey willow.

**C · Rendering.** The original elm grids carried a single leaf about 40 cm long at the median. [The shoot pass](../../../tools/holding_shoots.mjs) gives the larger curved grids alternating blades on a short twig. [Two variations](../../../tools/holding_shoot_atlas.mjs) share the existing 512 px atlas with the separate blades and petioles. Each blade carries its source pigmentation, rotated tangent normal, roughness and transmission. The detailed blades retain their sculpted geometry. The twig and its lateral leaves share a support and bend together, a visible approximation at very close range.

**C · Light in a leaf.** The game multiplies the paint of every tree leaf by 1.6 and lets a third of what comes back go through ([tree.rs](../../../src/tree.rs)). Before that a kind returned 5 to 11 per cent of the light, and shaded hedges were several times darker than in photographs of the same places. The Community Land Model gives broadleaf trees and shrubs that shed their leaves a reflectance of 0.10 and a transmittance of 0.05 in visible light ([CLM5 technical note](https://escomp.github.io/CTSM/release-clm5.0/tech_note/Surface_Albedos/CLM50_Tech_Note_Surface_Albedos.html), table 2.3.1, after Dorman and Sellers 1989). That is where the third comes from. The factor of 1.6 was chosen by eye against photographs and agrees with their sum. No kind returns more than 25 per cent of the green light on average, and no corner more than it gets.

| Modern botanical comparison | Median length including stalk in the prototype | Leaves on a full shoot |
|---|---:|---:|
| [Wych elm](https://www.treesandshrubsonline.org/articles/ulmus/ulmus-glabra/) | 146 mm | 9 |
| [English oak](https://www.woodlandtrust.org.uk/trees-woods-and-wildlife/british-trees/a-z-of-british-trees/english-oak/) | 108 mm | 5 |
| [Hawthorn](https://www.woodlandtrust.org.uk/trees-woods-and-wildlife/british-trees/a-z-of-british-trees/hawthorn/) | 57 mm | 5 |
| [Hazel](https://www.treesandshrubsonline.org/articles/corylus/corylus-avellana/) | 99 mm | 3 |
| [Blackthorn](https://www.treesandshrubsonline.org/articles/prunus/prunus-spinosa/) | 38 mm | 5 |
| [White willow](https://www.treesandshrubsonline.org/articles/salix/salix-alba/) | 88 mm | 17 |

These are design dimensions measured on the asset before placement. A tree's uniform scale affects its leaves, and the lateral blades vary around the terminal size. The [pack audit](../../../tools/check_holding.py) measures the tenth percentile, median and ninetieth percentile for terminal and single leaves, validates the atlas gutters, and checks for broken seams. The view from the pond was used to check white willow density against the sky. A low thorn replaces one blackthorn whose crown entered the bank. Two other shrubs shifted under 40 cm to clear grass patches. The [tree litter check](../../../tools/blender/holding_litter_check.py) covers the earlier planting and the [dale check](../../../tools/blender/holding_dale_check.py) covers the later planting.

## Middle distance, 21 December 2026

**E · Landscape.** [Fraser, pp. 162–164](https://etheses.whiterose.ac.uk/id/eprint/27470/1/T_Fraser_Livestock%20_and_Landscape.pdf#page=163) describes rotation in the two open fields and grazing on several kinds of land. Read alongside W1 and W2 above, this argues for sightlines across the dale and leaving worked ground clear. The evidence cannot place a particular shrub in 1368.

**R · Vegetation.** There is room for small patches of taller growth on breaks in rough ground. Review the climb towards East Row, the reverse look from below the oven and the view north from the pond together. Keep the length of each open slope legible. A few stools behind the settlement are a trial, with no inference of a planted hedge, modern enclosure or continuous strip of wood.

**C · Positions.** The `REFUGES` group adds 149 original TreeGen placements in 30 irregular groups. Starting from loose candidate areas, favour local concavities and mild inclines while excluding worked land, existing plant discs, proposed plots, the northern way, walking lanes, pond views and the church profile. The coordinates are fixed in [the dale pass](../../../tools/blender/holding_dale.py) so that a contact fix leaves the other groups alone. These include 69 hawthorns, 48 blackthorns, 23 hazels, five rowans, two elders and two grey willows. Of these 149, 86 are inside the walking bounds. Three existing bank shrubs moved less than 0.7 m apiece to clear the later bank grass. Two outer blackthorns moved to a flatter shelf because the revised terrain had covered their branches.

On the common-oven pack the dale check found 222 placements including the original groups. It measured 4,215 basal sections, at least 6.00 mm rim cover, 8.07 mm section cover, 42.31 mm branch clearance, 59.40 mm leaf clearance and 134 mm separation from the 59,979 patch discs. Minimum plan clearance to the tested views and paths was 16.567 m. Bank, pasture and grazing matches passed against all 2,789 barriers. The 89 earlier trees, walk heights and other surface data were unchanged. The separate [forest pass](../../../tools/holding_forest.py) reproduced all 15,000 additional placements. The 22-view, 572-frame Village inspection at 1600 × 900 used DLSS Quality and the Natural neural profile with synchronization validation. These checks cover the static contact geometry and sampled views. They do not close the moving foliage or botanical reviews.

## Original placement and contact

The first [dale pass](../../../tools/blender/holding_dale.py) ran with trees, fields and hills enabled. It appends records after the lower growth and the bank plants have been placed. There is no new random sequence, template mesh or material tile. The [earlier litter pass](litter.md) still handles the original trees. The new groups use its bark seating method without adding leaf scatter or changing the generated turf.

| Group | Positions | Setting |
|---|---:|---|
| North | 7 | Two small groups on the near drop beyond the manor |
| East | 22 | Broken grazing in the dale beyond East Row |
| Chalk | 13 | Shoulders below the cultivated eastern land |
| Pool | 16 | Wet shelf and adjoining steeper ground |
| Far | 15 | Four scattered groups on the outer slopes beneath the field runs |

The [village terrain](fields.md) originally supplied 58 contact surfaces, including the 33 trees inside the walking bounds. The [outer hills](hills.md) supply the other 15. Each query uses the corresponding triangle mesh, including local subdivisions. Twelve samples around the nominal stem give a starting elevation. The basal rings of the actual bark mesh determine any further lowering. Collision uses the established trunk rectangles. The contact test measures the wider spread of bark within 25 mm of grade separately.

## Verification

Run these checks against the same full common-oven export. Use a matching export for all four checks.

```powershell
$pack = 'out/holding/village.json'
& 'D:/BlenderCLR/install/blender.exe' tools/blender/holding_dale_check.py --scene $pack --match
& 'D:/BlenderCLR/install/blender.exe' tools/blender/holding_banks_check.py --scene $pack --match
& 'D:/BlenderCLR/install/blender.exe' tools/blender/holding_pasture_check.py --scene $pack --match
& 'D:/BlenderCLR/install/blender.exe' tools/blender/holding_grazing_check.py --scene $pack --match
```

The three earlier placement checks recognise the exact sequence of late trunk centres. They regenerate with the earlier obstacle set and check physical clearance against the full collision array. In the tested export all 53,934 earlier patch transforms, 89 older trees, 2,567 earlier barriers and the complete walking grid survived unchanged. The banks contributed 4,100 new placements.

On the first export the [dale check](../../../tools/blender/holding_dale_check.py) matched all 3,054,506 terrain triangles and the new placements. There are 1,234 basal sections. Minimum cover was 6.00 mm at the basal rim and 8.22 mm for the deepest vertex of each section. The lowest branch and leaf vertices stood 60.95 and 83.42 mm above grade. Basal spread cleared the 58,034 placed patch discs by at least 239 mm. Plan clearance from the sampled crown radii to the four approaches, nine water views and four rays towards the church was at least 16.76 m. These measurements use the undeformed plants.

The 73 placements add 10,410,772 instanced triangles. At the standing cameras, the smallest outer crowns occupy only a few pixels. In the southward view across the pond several short forms appear almost aligned in projection. The soil and growth immediately beneath these additional shrubs carry the existing grazing treatment.

## South-east bank

The [east bank study](landscape.md) adds 95 placements in 20 groups. Willow and sallow favour the lower ground. Hawthorn and blackthorn break up the steeper grazing in short, irregular groups. These are illustrative positions. A few low blackthorn crowns intersected the uphill turf, so the final planting turns them or uses a higher branching hawthorn in the same spot.

The packed site now has 317 dale placements, including 15 on the outer hills. The contact check covers all 5,753 basal sections. The nearest patch disc clears the basal spread by 185 mm. The nearest tested branch and leaf clear the ground by 20.70 and 26.78 mm respectively. These are measurements at rest.
