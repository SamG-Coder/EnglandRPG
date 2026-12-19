# Loose fittings at St Martin’s

The [church study](church.md) describes two possible east ends in the [September 1368 setting](../../history/place.md). Both leave room to pass the north doorway, cross the aisles and approach the chancel. The desk sits to one side. The only other freestanding piece in this pass is a chest facing the north aisle.

**E** identifies the scope of the evidence, **R** a reconstruction and **C** choices for this view. [W1, pp. 252–255](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=268) describes a north altar platform, a possible piscina and evidence for a screen and rood in the discussion of the later building. The [source register](../../history/sources.md) gives details of the local excavations. The objects, their locations and their contents remain conjectural.

## Chest

**E** Rachel Anna Sycamore lists the [Cradley boarded chest, plate 14](https://www.woolhopeclub.org.uk/system/files/documents/transactionextra/churchchestsinherefordshire.pdf#page=28) as probably fourteenth century. [Pickvance’s study of iron-bound chests](https://www.kentarchaeology.org.uk/journal/136/study-medieval-iron-bound-chests-domed-standard-chests-kent) distinguishes ordinary English nailed or pegged joints from the more elaborate joints of some imported chests. [Leatherhead Parish Church](https://leatherhead.church/heritage-highlights) describes an earlier chest on two feet with a carrying ring. All three are comparisons from outside Yorkshire.

**R** A long flat lid and five main boards form the box. The ends project beneath the floor to lift it clear of the flags. Four broad iron bands cross the lid. Rivets, looped hinges, carrying rings and a drop hasp have separate profiles. The dark backing behind the keyhole is visible through the opening.

**C** The 1.584 m lid, oak colouring, stepped ends, single lock plate and wear at the feet belong to the model. The scene leaves open who held keys and what, if anything, the chest contained.

## Desk and book

**E** The [Luttrell Psalter catalogue, Add MS 42130, f. 174r](https://searcharchives.bl.uk/catalog/032-002085986) describes five clerics singing from a book on a lectern. Of the [358 Norwich archdeaconry inventories of 1368](https://academic.oup.com/book/59790/chapter/511072993), only six lacked a missal. The regional inventory supports a service book in general. It cannot supply the contents of a Wharram book.

**E** The [University of Nottingham binding guide](https://www.nottingham.ac.uk/manuscriptsandspecialcollections/researchguidance/medievalbooks/binding.aspx) describes gatherings sewn over cords attached to wooden boards, commonly oak in Britain. [Princeton’s guide to closures](https://static-prod.lib.princeton.edu/visual_materials/hb/cases/closures/) describes how catch plates and straps help hold a binding shut. Its later examples offer a construction comparison only.

**R** A cross foot and four braces support a shaped stem. Inclined boards with two battens and a retaining lip carry a closed book. The edges of the gatherings, raised sewing supports, headbands and paired clasps are modelled independently. The straps run from the upper board to catches on the lower one.

**C** The 252 × 333 mm boards, reddish skin, rubbed rules, slight cockling and four small corner studs are choices. The cover carries no title, inscription or arms.

## Altar linens

**E** [Thomas M. Izbicki, *Linteamenta altaria*, pp. 41–60](https://scholarship.libraries.rutgers.edu/esploro/outputs/bookChapter/Linteamenta-altaria-the-care-of-altar/991031550228604646) discusses linen, its care and the several cloths recorded at Salle. The comparison concerns use. It cannot establish how many cloths lay on either altar here.

**R** The visible cloth over each stone follows the rounded edges before falling into folds. The central field lies just over 1 mm above the mensa. A double return thickens each hanging hem. The high altar is 1.0945 m above the local datum in either layout. The subsidiary altar is 1.0475 m high in the earlier aisle and 1.0625 m high in the later chapel.

**C** A plain warm white weave, folding creases and the different falls at the two altars are choices for the study. Only the outer cloth is shown. Its underside and any layers below it remain unspecified.

## Integration and checks

Call `holding_fittings.make(ground, variant)` after the shell, with the same `apse` or `rebuilt` option. Ten groups share the [yard surface format](yard.md#native-surface-labels). Segments of six and two rectangles bound the chest and desk. The shell already supplies the altar barriers.

| Family | Physical chart | Base colour and roughness |
| --- | --- | --- |
| 29, parchment | U along the exposed edges and V through the stack. The repeat spans 116 × 86 mm. | Linear RGB 0.490, 0.364, 0.218 with roughness 0.748 and local variation. |
| 30, latten | U across a mount and V along the work. The repeat spans 108 × 119 mm. | Linear RGB 0.254, 0.137, 0.041 before wear. Roughness varies from the stud heads to the hammered sheet. |
| 14, linen | U across the altar cloth and V along the fall, measured around the top and both ends. | Linear RGB 0.616, 0.548, 0.415 with roughness 0.824 and local variation. |

Wood, end grain, iron and hide use families 1, 3, 5 and 19. The material index is constant across each triangle. All charts use metres.

~~~powershell
& 'D:\BlenderCLR\install\blender.exe' tools/blender/holding_fittings_check.py
~~~

The BlenderCLI check builds both churches. Each receives 180,924 triangles and eight collision rectangles. The test checks chart area and material IDs, floor contacts, 340 supported chest and desk sections, interfaces between pieces and both cloth heights. The shared church probes passed 756 movement rays and 1,194 collision positions with the apse, then 1,134 movement rays and 1,791 positions with the rebuilt east end. An isolated ground and fittings export also packed eleven mapped groups into nine surface tiles.

The inspection views below use world metres and a 36 mm sensor in the apse layout. They include crouch heights. The fittings are static and the checks do not test opening the lock, handling a book or moving a cloth.

| View | Eye | Aim | Lens |
| --- | --- | --- | --- |
| Parish chest | −46.8471, −218.7969, −12.0010 | −47.2282, −217.0977, −12.6820 | 35 mm |
| Key plate | −47.6604, −217.8207, −12.3840 | −47.3441, −217.2918, −12.6270 | 49 mm |
| Desk | −40.2067, −224.2088, −11.4550 | −39.1579, −225.0409, −12.0540 | 42 mm |
| Book | −39.7154, −225.2085, −11.4680 | −39.1589, −225.0125, −11.8830 | 48 mm |
| Linen | −37.4662, −228.5687, −11.1380 | −35.6818, −227.9354, −12.1130 | 36 mm |
