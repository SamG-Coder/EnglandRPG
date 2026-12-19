# A wet edge for the southern pond

Look over the western landing at eye height. The silt darkens where it meets the water. Small tongues of it project into the shallows. Pale grit, short broken stems and finer roots interrupt the edge. For a close comparison, look from `(-63.40, -300.27, -14.359)` towards `(-62.55, -298.92, -15.98)`, or south from `(-63.64, -302.29, -14.326)` towards `(-62.02, -304.50, -15.73)`.

## Interpretation

**E** [Wharram X, pp. 226–227](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_X_Water_Resources.pdf#page=238) describes earlier pond-edge silts, some of which survived the construction of the Phase 3 chalk and earth dam. The improved chalk surfacing on the western terrace belongs to a later phase. [Pages 191 and 195](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_X_Water_Resources.pdf#page=203) discuss rushes, sedges and the persistence of plants in muddy margins and shallow water in earlier contexts. See the [bank planting notes](banks.md) for the limits of that comparison.

**R** This pass keeps the [larger southern reach](pond.md) and its provisional water level. An intermittently disturbed muddy edge with occasional small chalk inclusions is plausible. The evidence cannot establish the precise extent of exposed mud, trampling, planting or pond maintenance in September 1368. No paved shelf or revetment has been added.

**C** The extent of the damp stain, roots exposed through the soft bank, colour of the silt, grit and broken rushes are visual choices. The cuts imply damaged plant matter without assigning their cause to a particular tool or activity.

## Construction and checks

The `pond` and `fields` layers together activate `holding_pond_edge`. It intersects the existing graded triangles with the still-water plane inside the pond footprint. Segment length controls sampling probability. Irregular patches favour the accessible western reach. The surrounding damp colour and roughness respond to actual height and vary with position along the bank. This affects a copy of the visible ground material. The grade, plant search, cover, walking barriers, standing water and ripple field stay unchanged.

The four mesh groups reuse earth, stone, bark, straw and cut-stem charts. The BlenderCLI check recorded 62,950 native vertices and 100,464 triangles across 934 seated pieces with a maximum rise of 23 mm. All 119 forks begin inside parent roots. Rays at segment midpoints estimate relief above 1 mm at 12.1% of the 298.01 m contour, 28.1% of the 18.60 m western reach and 34.2% of the 7.15 m close approach. All nine standing views to water remain clear.

Run `tools/blender/holding_pond_edge_check.py` in BlenderCLI. It checks exposed and buried edges, forks, self-intersection, support, winding, native surface charts, visible drying, the shoal and views. Add `--scene out/holding_world/village27.json` to test the new relief against that export’s planting. Of 610,799 plant sections, 212 low tips merited a closer test and seven stood directly over the new mesh, with a minimum 12.32 mm gap among those seven. For a fresh export containing the edge, pass its own scene path and `--match` to compare native positions and indices. Keep the separate `holding_banks_check.py` replay for botanical support and the identity of the placement rows.
