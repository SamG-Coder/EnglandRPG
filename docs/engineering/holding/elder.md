# Elder at the West Row gate

A single compound leaf can fill the view beside the gate. At this scale the paired leaflets need their own veins, a quieter sheen on the dry surface and a gradual change of colour near the toothed margins.

## Evidence and interpretation

**E · Evidence.** The [local planting study](../../history/place.md#plant-communities-and-season) sets out the evidence and uncertainties for vegetation around Wharram Percy. The present-day [Woodland Trust description](https://www.woodlandtrust.org.uk/trees-woods-and-wildlife/british-trees/a-z-of-british-trees/elder) describes a compound leaf of five to seven leaflets. [The Conservation Volunteers](https://treegrowing.tcv.org.uk/identify/elder) describe paired leaflets, the terminal leaflet, pointed tips and the dull green upper surface. These contemporary comparisons inform the plant's form. They cannot locate a particular tree in the medieval yard.

**R · Reconstruction.** Keep the two Black Elder recipes, both with a terminal leaflet and two opposite pairs. Follow each midrib separately. Curve the secondaries towards the existing teeth, vary the points where they leave the rib and fork some of the smaller branches. Include a faint network between them. The plant remains a September study with flowers suppressed.

**C · Creative choices.** The amount of wear at the margin, the spacing of veins, pigment variation, dry flecks and surface roughness are authored for the scene. No measured optical constants or material samples are available for this tree. The [fallen leaflets](litter.md) are separate geometry.

## Where the earlier view lost detail

The village 16 gate inspection used an eye at (−1.91, 14.57, 0.337), looking towards (−1.87, 15.52, −0.317). Projecting the rest geometry onto this camera places the foreground spray about 0.20 m forward. The upper, lower and terminal leaflets all lie on grid 158, counted from zero in the compacted leaf stream. This identifies the source geometry approximately. The original game frame also includes wind.

TreeGen Studio 2.19.1 catalogue 1744 uses a 512 × 512 leaf atlas. The two lower UV quadrants carry whole compound sprays, each with five leaflets in 256 × 256 texels. The selected detailed meshes use a separate quadrant. A close view can still meet one of the more numerous eight-triangle grids.

| Recipe | Ordinary 3 × 3 grids | More detailed sprays | Total tree triangles |
|---|---:|---:|---:|
| elder | 8,907 | 175 | 205,005 |
| elder-old | 14,606 | 175 | 258,859 |

The current [material model](../../../shaders/material.glsl) uses the geometry for the glossy direction, and the tangent normal modifies the diffuse response. This matters on the centre fold. Grid 158 has a change of about 35° between adjacent visible faces. Surface roughness can soften a highlight. It cannot remove the change in geometric normal, give a leaflet an independent bend or change the outline in profile. The stems and the fully modelled sprays retain their original geometry. Subtexel veins may soften at distance or during reconstruction.

## Material pass

[The village tree generator](../../../tools/holding_trees.mjs) applies the [leaflet pass](../../../tools/holding_leaflets.mjs) after packing the full visible mesh. Keep [TreeGen's licence](../../../fixtures/elder/TreeGen-LICENSE.txt) with the generated trees. The reference geometry, material layout and card-space coordinates follow the TreeGen checkout used for the village, commit 5df8658d11978d37c63622b7d07b191880ef7ec1. The relevant files there are src/maps.js, src/foliage.js and src/plants/countries/cz-canopy.js.

1. Reconstruct the five leaflets and their central stem in atlas coordinates. Verify every original opacity decision against this profile before emitting a pack. Both elders have exactly 14,558 and 14,568 opaque texels in the affected quadrants.
2. Sample each opaque texel on a 4 × 4 array. This resolves an internal 2,048 × 2,048 field into the original 512 × 512 texture. Shape the new relief locally, then combine the slope with the source tangent normal. Vary roughness and height across the veins and margin. Retain the original alpha cutout, occlusion and metalness channels.
3. Preserve the area mean of each linear colour channel separately in each quadrant. Carry the error from 8-bit rounding to the next opaque sample. Keep all lighting, including reflection and transmission, live. There is no painted highlight or fixed occlusion.
4. Keep the bark, transparent texels, other quadrants, header, vertices, tint, UVs, wind data and indices byte-identical. This preserves every input to the [opacity micromap](../foliage/mask.md) and its bilinear fallback. The additional material uses no new texture storage. The two modified records in species.json retain the upstream hash alongside the new file hash.

## Reproduction and checks

For a full village export, the usual generation command applies the detailed leaves. The optional comparison flag writes the original materials to a separate directory.

~~~powershell
node tools/holding_trees.mjs D:/TreeGen out/elder-reference --original-elders
node tools/holding_leaflets.mjs out/elder-reference out/elder-study
node tools/holding_leaflets_check.mjs out/elder-reference out/elder-study
~~~

Use an existing original tree directory as the first input where available. The second command stages only the two changed packs and the full updated metadata in a fresh trees directory. It leaves the other twelve packs at the reference location. The [checker](../../../tools/holding_leaflets_check.mjs) requires the original directory and optionally compares a staged output. It verifies all source hashes, byte preservation, colour, normal range and an analytical angular response. The two staged packs matched fresh in-memory TreeGen generation.

| Measured property | Result for the four affected quadrants |
|---|---:|
| Greatest relative shift in a mean linear channel | 1.03 parts per million |
| Standard deviation of linear green, relative to the original | 1.511–1.533 |
| 95th percentile tangent tilt | 11.28–11.51° |
| Mean texture roughness | 0.581–0.582 |
| Glossy peak divided by earlier response | 0.523–0.525 |
| Glossy response away from the peak, divided by earlier response | 1.452–1.460 |

The angular check evaluates the flat, front-facing material at unit vertex tint. Eye direction (0.6, 0, 0.8) pairs with the mirror direction (−0.6, 0, 0.8) and a second incident direction (0, 0.8, 0.6). Exchanging light and eye tests reciprocity. These are local numerical probes. The in-game comparison at DLSS 4.5 Quality needs the same camera, sun and wind on both revisions to judge the actual moving result.
