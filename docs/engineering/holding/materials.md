# From a fragment to a surface

The first playable holding tests a particular September in 1368. The [historical register](../../history/sources.md) limits what these objects can say. **E** marks observations in those sources. **R** marks a choice made to reconstruct a material. **C** marks a decision for this scene.

## Cloth

**E** The [York catalogue, M17](https://www.collections.yorkarchaeologicaltrust.co.uk/files/original/74494/GB2837-PUB-AY-17-05_Textiles-Cordage-and-Raw-fibre-from-16-22-Coppergate_Penelope-Walton.pdf#page=105) records the following observations from thirteenth to fourteenth century contexts. York supplies local-region comparisons. No blanket or work cloth in this scene has a proven Wharram attribution.

| Find | Observation | R for this trial | C in this scene |
|---|---|---|---|
| 1417 | Pale wool tabby, 9 warp and 9–10 weft threads/cm, with 15–18/cm in the weft stripes. Red yarn tested positive for madder. | 72 warp over 80 mm, 76 plain wefts or 136 paired stripe wefts. Alternate twist direction. Use a paler ground with brown and muted red bands. | Four stripes at the ends of the folded H01 cover. Width and placement are conjectural. |
| 1420 | Golden brown tabby, both counts 13–14/cm. Identification of the dye is uncertain. | 108 crossings in either direction over 80 mm. Vary the yarn diameter and surface nap. | Plain warm cover on the southern pallet. |
| 1421 | Wool 2/2 twill. Green-blue warp, 11/cm. Pale weft, 8–10/cm. Indigotin identified on the warp. | 88 × 72 over 80 mm. A four-thread repeat gives alternating ridges. The thicker, softer weft takes more of the pale colour. | North house. Exact hues and value contrast are authored. |
| 1445 | Grey-white flax tabby, 20 × 12/cm. Both directions Z-spun. | 100 × 60 over 50 mm, smaller relief than the wool. | Working cloth, bolster and other linen uses. |

The counts describe the nominal local weave. Creases, pressure and small changes of thread regularity vary it. The joined stripe strips use the same warp coordinates on both sides of the change in weft. The linen at the table edge continues over the thickness added by Blender. Samples come from the [craft generator](../../../tools/blender/holding_craft_maps.py). The weave is procedural. Other materials combine their authored structure with [detail fields derived from CC0 surface textures](../../../assets/surfaces/README.md). The clothes of the two fitted residents follow the [same finds at full thread scale](../people/fabric.md).

## Wood, clay and stone

- [Hewn and carved wood](wood.md) carries longitudinal grain around the section. A separate two-dimensional cut plane gives exposed ends eccentric growth rings and transverse tool marks. The native exporter duplicates a rim for these two charts after Blender checks the welded volume. See [end grain](../../../tools/blender/holding_endgrain.py).
- The [building study](buildings.md) distinguishes chalk fragments, bedding, wash, repair, straw laid down the pitch, transverse cut straw, iron and dark roof surfaces. The [church](church.md) adds a separate dressed stone treatment. A site or excavation can support construction choices. Original pigments and variations in age remain estimates.
- The same fired body can have a darkened exterior at the hearth, a dry break, or an uneven glazed face. Turned surfaces follow their physical sections. In the [neighbouring houses](neighbours.md) vesicular lava, coarse meal, flax and fleece have independent scales and responses. A [service book](fittings.md) adds worked skin, a stacked fore-edge and small metal fittings.
- [Ground](ground.md), [yard](yard.md) and [margin](margins.md) treatments place soil, root mat and plant tissues in metres. The eight initial TreeGen recipes use the full close-up level with independent bark and leaf records.

## Checking a build

Run `python -B tools/check_holding.py out/holding/village.json --report out/holding/audit.json`. This reads the native binary, texture planes, surface register and the planted TreeGen files. It checks each packed triangle, including map boundaries, actual tangent determinants, file digests and consistency of the map dimensions. The report also records area with large discrepancies between the metric chart and mesh. Review those by material and view direction. A projection across a bevel can be intentional. No single geometry or texture count demonstrates visual or historical quality.

Inspection should include both sides of a beam end, the rear fold of a cut eave, locations where identical plaster cracks could repeat, the view across the workboard towards the shutter and the fine weft at the foot of the bed. Compare moving native frames with a high-sample view from the same position. Isolated bright indirect samples in deep rooms can obscure the weave. Treat that as a rendering defect.
