# September seed heads on the pond banks

Look east from the western landing. The taller grass carries pale branched tips above a lower layer of green sedge, and pockets of mud interrupt the stems. Turn south along the water to see the fine side sprays on the rushes. The dock near the landing has a reddish fruiting stem. The fleshy paired leaves down near the mud belong to brooklime.

## Evidence and interpretation

**E · Evidence.** The [Wharram Percy water study W2, p. 191](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_X_Water_Resources.pdf#page=203) discusses earlier deposits in the silting depression at Site 71. Brooklime, rush and sedge remains support the interpretation of shallow, damp or muddy habitats. The deposits give no reason to model the entire margin of a later working pond as a continuous reed bed.

[Table 34, pp. 192–194](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_X_Water_Resources.pdf#page=204) records curled dock (*Rumex crispus*) as well as other docks, rushes, sedges and grasses. The [discussion on p. 195](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_X_Water_Resources.pdf#page=207) associates curled dock with compacted soil and suggests disturbance close to the Site 30 pond. These are local observations and interpretations from earlier contexts. They cannot locate plants or establish grazing pressure in September 1368.

**R · Reconstruction.** Disturbed ground above the landing is a plausible place for a few curled docks. At the wet edge, low brooklime occupies openings among taller rushes and sedges. A broken band of spent grass grows above these. The higher edge of the western bank remains more open than the opposite bank. Two present-day photographs of Wharram Percy show very different degrees of exposure, ranging from short turf to substantial stands of tawny stems. They inform the colour range and the view through different layers. Modern fences, mowing lines, exact vegetation boundaries and water management have no evidential role in this placement.

| Growth form | Botanical comparison and visible detail | Variants | Placements |
|---|---|---:|---:|
| Spent grass | Separate stalks with open branches at successive heights. The upper branches carry small ochre florets. The tips stand above shorter green basal leaves. Grass remains are reported in Table 34. This is a general grass form. | 3 | 610 |
| Rush sprays | [Flora of Northern Ireland](https://www.habitas.org.uk/flora/species.asp?item=2221) and [British Flora](https://www.britishflora.co.uk/full-index/wetlands-marshes/soft-rush/) describe soft rush. The round stems continue above a side spray of small brown fruits. This is a growth analogue for *Juncus*. | 3 | 520 |
| Curled dock | [Kew's botanical description](https://powo.science.kew.org/taxon/urn%3Alsid%3Aipni.org%3Anames%3A224413-2/general-information) and the [BSBI account](https://fermanagh.bsbi.org/rumex-crispus-l) inform the long lower leaf stalks, wavy blades, smaller upper leaves and upright fruiting branches. Dense whorls have individual short stalks with three papery valves around the central nutlet. | 3 | 27 |
| Sedge | Folded leaves arise in three ranks. Dark scales surround the heads of the triangular stems. The [earlier pond planting](margins.md) gives the background and the open identification. | 3 | 989 |
| Brooklime | [Plantlife](https://www.plantlife.org.uk/plants-and-fungi/brooklime/) and [NatureSpot](https://www.naturespot.org/species/brooklime) inform the creeping fleshy stems, opposite leaves and paired ascending side shoots. A few earlier flowers persist in the existing margin layer. This layer carries spent shoots. | 2 | 234 |
| Short bank | Unevenly bitten fans with a range of green and dry leaves grade into the [surrounding pasture](pasture.md). | 4 | 1,720 |

**C · Creative choices.** Every position, the age and state of each leaf, the proportion of spent heads and the number and colour of the fruiting stems are authored. No present-day photograph, survey image or plant illustration is used as a game asset.

## Construction and checks

[The plant meshes](../../../tools/blender/holding_bank_plants.py) use metre coordinates and the existing blade, leaf, paired leaf, straw and stubble materials. Basal sections start below local ground. Each additional leaf, branch, fruit stalk and valve intersects its own supporting assembly. The [placement code](../../../tools/blender/holding_banks.py) measures the existing planted margin before adding any growth. It queries the actual terrain, water level, traffic, obstacles, existing blade density and local exposure. It leaves the existing positions, collision rectangles, soil and water untouched.

The placement test fits the local grade over each plant's own roots and limits vertical corrections to 18 mm down or 16 mm up. Each base must enter the soil and each section must have a point above both mud and water. A clear patch at the landing and nine views of the water stay open. The [BlenderCLI check](../../../tools/blender/holding_banks_check.py) tests real triangle intersections with zero tolerance and independently casts those nine rays through the transformed meshes.

The normal export includes the new layer wherever `margins` is selected. Use `--banks 0` to omit it. The full layer uses up to 4,100 places in the shared 60,000-entry table. At the village26 population that leaves 1,966 places. The old margin is a separate, directly placed layer.

~~~powershell
& D:/BlenderCLR/install/blender.exe tools/blender/holding_banks_check.py
& D:/BlenderCLR/install/blender.exe tools/blender/holding_banks_check.py --scene out/holding/village.json
& D:/BlenderCLR/install/blender.exe tools/blender/holding_banks_check.py --scene out/holding/village.json --match
~~~

The first command builds the margin on isolated field terrain. The second reuses existing roots and obstacles from a village export. The final command also requires the new layer in that export and compares its recorded transforms and indexed meshes after the native chart splits.

A full test with the 2,567 village26 collision rectangles produced identical transforms whether measuring existing roots in Blender or in the native pack. In the isolated test the earlier trees and barriers are absent, so the same library and population occupy different positions. Both trials placed 18 meshes with 72,203 packed vertices and 96,182 source triangles. The 4,100 placements account for 16,329,142 triangles if expanded, 343,554 rooted parts and 571,679 total sections. The closest base lay 6.99 mm under the soil. Every section reached at least 8.00 mm above the higher of the water and soil. The new mesh envelopes stayed at least 1.204 m from the approach centreline in the village trial. Measurements apply to the undeformed meshes.
