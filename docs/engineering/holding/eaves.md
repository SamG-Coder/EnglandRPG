# West Row eaves

From the gate, look to the right of the house door. The tall brown spikes just above a fan of broad leaves are ribwort. A few green blades reach out of the flattened, drying growth beside it. Across the yard the barn has a separate mixture of shed straw and flaked chalk to either side of its doors. The wheel tracks and work spaces stay clear.

## What the evidence supports

**E · evidence.** The [village planting study](../../history/place.md#plant-communities-and-season) and [botanical notes on W2](local-growth.md#evidence-and-interpretation) record the evidence for chalk grassland, including ribwort. The plant samples span habitats and dates. They cannot identify what grew beneath a given roof at Wharram Percy in September 1368.

**R · reconstruction.** Beneath the [West Row buildings](buildings.md), fallen chips and clay already gather against the [masonry](plinth.md). A narrow dry margin gives way to sporadic shoots. At the drip line a few taller plants persist beside worn patches. Trampling limits their spread towards the yard. The outer edge breaks up into isolated torn tips, pale stalks and the occasional clast.

**C · creative choices.** The side of each building reached from the lane, the precise patches of growth, their age, the intensity of wear and the distribution of shed straw are authored. The hollow broken stalks have a swollen node and a ragged rim. They carry no identification of a particular cereal. These are permeable, static details.

## Ground and geometry

The [eaves module](../../../tools/blender/holding_eaves.py) serves the house front, both barn doors, both lane-facing gables and the two adjacent house fronts. The same metre-space pattern guides two operations in the [exporter](../../../tools/blender/holding.py), enabled together by the buildings and eaves layers.

1. Before terrain export, [splash](../../../tools/blender/holding_ground_detail.py) reads the drift mask. Unequal pockets follow each wall with irregular variation across and along the slope. Colour, surface roughness and the mixture of the two ground maps vary locally. Doorways have zero influence. Terrain position, collisions and ground height stay fixed.
2. After the [wayside library](local-growth.md), add the instances. Use the actual mesh to find support points on earlier templates. If a library is absent or partial, generate the missing pieces locally. New stalks, blades and stones use the existing metre-scale surface maps. Each placement takes the local slopes and a turn about the vertical axis. Every independent section must have a point under the terrain and a visible point above it. An attached head or seed uses its stem for support.

A disc enclosing every scaled mesh clears the building footprint by at least 143 mm, leaving the foot of the wall to the existing spalls. Discs also avoid the wider door approaches, sheaves, both neighbouring work areas and active collision rectangles. The small grass fans can fit closer to the stones than the larger, spreading clumps of ribwort.

The shared placement table allows 60,000 entries across field, wayside, eaves, grazing and pasture growth. Each pass uses only the remaining allowance. The native limit also counts static objects and trees, so the exporter leaves room for these in the scene.

| Geometry in the standard village | New templates | Added placements |
|---|---:|---:|
| Ribwort, sheltered grass, bent tips, short edge and chalk on the earlier library | 0 | 143 |
| Broken straw beside both barn openings | 3 | 17 |
| Torn grass | 4 | 137 |
| Worn shoots | 4 | 180 |
| Small fans just beyond the wall foot | 4 | 97 |
| **Additional** | **15** | **574** |

## Checks and reference views

Run the [BlenderCLI checks](../../../tools/blender/holding_eaves_check.py) at the repository root. The first command exercises a partial scene. The second has the full lower layer of wayside growth. The third includes the shorter grazing pass and reads collision rectangles from an existing village export.

~~~powershell
& 'D:/BlenderCLR/install/blender.exe' tools/blender/holding_eaves_check.py
& 'D:/BlenderCLR/install/blender.exe' tools/blender/holding_eaves_check.py --waysides 15000
& 'D:/BlenderCLR/install/blender.exe' tools/blender/holding_eaves_check.py --waysides 20000 --scene out/holding/village.json
~~~

With the 2,555 collision rectangles from village 16, the eaves added 6,624 source triangles and 674,456 triangles after instancing. All 28,068 contact checks passed in native transform precision. The shallowest support was 13.52 mm below grade. The least exposed high point was 6.54 mm above grade. The nearest disc lay 1.005 m from the tested walk centrelines. The standard 8,000 field and 20,000 wayside placements bring the total to 28,574. With no earlier stock the geometry used 60,904 source triangles.

These checks cover contact, mapped surfaces, geometry, the substrate and approach clearances. The following views use world XYZ in metres. The low views are for inspecting scale and ground contact.

| View | Eye XYZ | Aim XYZ |
|---|---|---|
| Gate approach | −0.61, 9.87, 0.846 | −8.00, 12.55, 0.552 |
| House entrance | −4.65, 10.97, 1.190 | −10.65, 12.78, 0.730 |
| Ribwort and blades | −4.65, 11.74, 0.283 | −4.92, 12.66, 0.025 |
| Broken straw | −11.25, 7.66, 0.594 | −9.57, 6.73, −0.119 |
