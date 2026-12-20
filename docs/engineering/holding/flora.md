# September chalk grassland

Follow the verges out of East Row or look down the slope towards the church. Sheep’s fescue forms low tussocks with fine leaves. Quaking grass has loose sprays of hanging spikelets. Harebells occur in much smaller groups. Look for the slender flowering stems and five-lobed bells above the ground leaves.

## Basis for the choice

**E · Habitat and season.** [Yorkshire Wildlife Trust’s Wharram Quarry account](https://www.ywt.org.uk/nature-reserves/wharram-quarry-nature-reserve) records both grasses. The modern quarry occupies ground disturbed in the twentieth century. It provides a nearby comparison for plants on thin chalk soils. [The Wildlife Trusts](https://www.wildlifetrusts.org/wildlife-explorer/grasses-sedges-and-rushes/quaking-grass) describes the seed heads and a season extending into September. [Yorkshire Wildlife Trust](https://www.ywt.org.uk/wildlife-explorer/wildflowers/harebell) gives June to October for harebell. See also the [land use and grazing evidence](dale.md). None of these sources locates an individual plant in 1368.

**R · Habitat.** Try denser fescue on exposed ground, quaking grass at the edges of longer turf and sparse harebells in dry places. Exclude wet shelves, ploughed ground, worn ways, proposed plots and building floors. Keep breaks in the vegetation. Faded straw and the remaining violet flowers are proposed September colours.

**C · Population.** The following trial uses clumps as rendering units. The counts, exact distribution, scale and relative abundance are artistic choices.

| TreeGen name | Species | Full meshes | Placements |
|---|---|---:|---:|
| Sheep Fescue | *Festuca ovina* | 3 | 1,398 |
| Quaking Grass | *Briza media* | 3 | 741 |
| Harebell | *Campanula rotundifolia* | 2 | 138 |

[Kew’s description of quaking grass](https://powo.science.kew.org/taxon/urn%3Alsid%3Aipni.org%3Anames%3A393294-1/general-information) puts the flattened spikelets at 4–7 mm long. The unmodified close-up model had rounded heads about 14 mm long before placement. The importer reshapes each around its own stalk tip, with varying length, broader shoulders and a thin profile. The placement check measures both length and attachment.

## Native build

[TreeGen export](../../../tools/holding_flora.mjs) checks botanical identity and saves the generator revision, recipes and SHA-256 digests. [BlenderCLI](../../../tools/blender/holding_flora.py) takes the indexed geometry from each full TGE1 specimen. It checks that the selected panels are opaque, samples the sRGB albedo and linear roughness, and maps the organs onto the existing blade and rosette surfaces. Those physical tiles supply the fine normals. A separate material covers the harebell tube and lobes. No cutout cards or new runtime texture allocations are needed for these plants.

The existing grounding solver fits the tangent of each clump from its roots. The final elevation keeps the basal points under grade and the tips clear. Every plant uses the [wind pass](meadow.md), so the same motion is visible to camera, bounce and shadow rays. A clump bends as a unit. The individual spikelets do not have separate joints.

[Preparation](../../../tools/prepare.ps1) runs the [grassland check](../../../tools/blender/holding_flora_check.py). After the normal build, repeat it with the same BlenderCLI executable used to prepare the site.

```powershell
& $Blender tools/blender/holding_flora_check.py --scene out/holding/village.json
```

The common-oven trial matched all eight meshes and all placements. The check sampled 2,256,588 transformed basal points with 6.00 mm minimum cover and 16.57 mm minimum tip clearance. The new meshes added 128,472 unique triangles, representing 38,869,344 instanced triangles. The bank, pasture, grazing and dale checks passed against the same export. The first three replay the placement order before this final layer. The dale check includes all 62,256 patch discs.
