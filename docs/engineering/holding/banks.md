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

[The plant meshes](../../../tools/blender/holding_bank_plants.py) use metre coordinates. Basal sections start below local ground. Each additional leaf, branch, fruit stalk and valve intersects its own supporting assembly. The [placement code](../../../tools/blender/holding_banks.py) measures the existing planted margin before adding any growth. It queries the actual terrain, water level, traffic, obstacles, existing blade density and local exposure. It leaves the existing positions, collision rectangles, soil and water untouched.

The placement test fits the local grade over each plant's own roots and limits vertical corrections to 18 mm down or 16 mm up. Each base must enter the soil and each section must have a point above both mud and water. A clear patch at the landing and nine views of the water stay open. The [BlenderCLI check](../../../tools/blender/holding_banks_check.py) tests real triangle intersections with zero tolerance and independently casts those nine rays through the transformed meshes.

The normal export includes the new layer wherever `margins` is selected. Use `--banks 0` to omit it. The full layer uses up to 4,100 places in the shared 60,000-entry table. At the village26 population that leaves 1,966 places. The old margin is a separate, directly placed layer.

~~~powershell
& D:/BlenderCLR/install/blender.exe tools/blender/holding_banks_check.py
& D:/BlenderCLR/install/blender.exe tools/blender/holding_banks_check.py --scene out/holding/village.json
& D:/BlenderCLR/install/blender.exe tools/blender/holding_banks_check.py --scene out/holding/village.json --match
~~~

The first command builds the margin on isolated field terrain. The second reuses existing roots and obstacles from a village export. The final command also requires the new layer in that export and compares its recorded transforms and indexed meshes after the native chart splits.

A full test against village27 used the existing roots and all 2,640 collision rectangles for clearance checks. In the isolated test the earlier trees and barriers are absent, so the same library and population occupy different positions. Both trials placed 18 meshes with 73,968 packed vertices and 99,382 source triangles. The 4,100 placements account for 16,703,542 triangles if expanded, 343,554 rooted parts and 571,679 total sections. The closest base lay 6.99 mm under the soil. Every section reached at least 8.00 mm above the higher of the water and soil. The new mesh envelopes stayed at least 1.204 m from the approach centreline in the village trial. These measurements apply at rest. The [meadow check](meadow.md) covers the swept envelope in the wind.

## Leaf and blade detail

At the landing the low paired leaves of brooklime turn up at the edges. Taller mint has a more pointed, uneven outline and a few pink heads. The [surface and shape code](../../../tools/blender/holding_bank_detail.py) gives each paired leaf seven columns across the fold and an extra row near its tip. The two narrowest sections spread the points evenly. This keeps neighbouring vertices distinct after rounding their world coordinates to single precision. Lower, older pairs have more dry edges, with separate changes in pigment and roughness. These are visual interpretations of seasonal ageing.

Both tiles use physical metre coordinates. The main rib follows the centre of the chart. Each leaf draws a different length of vein pattern along its own axis. The broad leaf tile carries curving secondary veins and finer loops. The grass and sedge tile carries longitudinal fibres. At a torn blade tip the chart resolves each corner along and across the final segment so a longer tear keeps the same rib width. A scalar relief in metres generates tangent normals for the path tracer. The maps store no sun, shadow or exposure.

| Code | Surface | Pixels | Repeat in metres | Mean centre-to-side brightness ratio |
| --- | --- | ---: | ---: | ---: |
| 37 | `bank_leaf` | 384 × 1,024 | 0.120 × 0.346 | 1.426 |
| 38 | `bank_blade` | 128 × 960 | 0.027 × 0.324 | 1.203 |

The two maps occupy 5.91 MiB before alignment. The geometry change across the original margin and the newer bank layer adds 66,935 packed vertices and 117,520 source triangles over village27. The placement random streams and the positions are unchanged.

The [map check](../../../tools/blender/holding_bank_detail_check.py) runs with NumPy or BlenderCLI. Without a scene it checks material registration, normals, roughness and pigment contrast after filtering to approximately 2 mm. With the packed village it checks the actual map bytes, projections and shading normals. The optional baseline compares every placement and the difference in mesh costs.

~~~powershell
& D:/BlenderCLR/install/blender.exe tools/blender/holding_bank_detail_check.py
& D:/BlenderCLR/install/blender.exe tools/blender/holding_bank_detail_check.py --scene out/holding/village.json --baseline out/holding_world/village27.json
~~~
