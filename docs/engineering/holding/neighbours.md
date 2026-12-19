# Work in the two neighbouring houses

The [holding plan](../../history/place.md) is an experiment in layout. It leaves the identity and means of the two households open. The [household study](../../history/people.md) also leaves milling custom open. **E** identifies evidence within its stated limits, **R** the reconstruction under test and **C** an arrangement chosen for this September scene.

## South house

**E** [W1 p. 333](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=349) discusses 27 millstone fragments at Site 12, imports of German lava and the possibility of hand-grinding malt while taking bread grain to the mill. [W1 p. 338](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=354) also considers a challenge to the lord’s milling privilege. Neither passage proves the use or legal status of a particular hand mill in 1368.

**E** [Finds Research Group datasheet 38](https://www.findsresearchgroup.com/FRG38-datasheet.pdf#page=2) gives a reconstruction of an earlier lava quern and examples of differing stone sources around Wharram. The York comparison from Fishergate is earlier and of sandstone. The slight collar, upright grip and dimensions here are comparative choices.

**R** A stationary stone of nominal diameter 444 mm supports a narrower 436 mm runner on a central pin and bridge. The feed eye is open. The lower and upper faces taper to an approximately 2 mm gap around the perimeter. The vertical grip sits in a depressed socket. Both the high collar and the broken edges are modelled. The seated stones and pin have been checked as separate parts. The pieces are static. The gap, bearing and grip socket would need a loaded turning test before a milling interaction.

**C** The quern and a small batch sit at the window on a trestle-height board. A short wooden scoop, clay dish, turned bowl and loosely drawn linen bag occupy the other end. The grain and coarse meal could belong to malt preparation. The scene leaves the batch unnamed. The arrangement implies neither household ownership of the mill nor a particular offence.

## North house

**E** [W1 pp. 325–326](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=341) connects flax, hemp and wool preparation with comb teeth and 22 spindle whorls from two principal peasant sites. The author considers sale of spun yarn plausible. [W1 pp. 355–356](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=371) proposes a different reading. This discussion of later regional inventories and flax processing points to a spindle and distaff and questions whether local wool was spun at all. It describes a folded or rolled fleece for storage or sale. The inventory and subsequent written descriptions are later analogies.

**E** [C. A. Morris, Wood and Woodworking in Anglo-Scandinavian and Medieval York, fig. 1147](https://collections.yorkarchaeologicaltrust.co.uk/files/original/74502/GB2837-PUB-AY-17-13_Wood-and-Woodworking-in-Anglo-Scandinavian-and-Medieval-York_C-A-Morris_web.pdf#page=274) describes the tapered, double-ended spindle and its off-centre swelling. [P. Walton Rogers, Textile Production at 16–22 Coppergate](https://www.historyspinning.com/ws/media-library/4d4dc2264c8c4b01ae163c41f4e071de/archaeology-of-york-uk---the-small-finds.pdf#page=55) discusses the larger spindle perforations of later stones. These give a basis for the proportions of a working companion pair.

**R** Flax dresses a simple forked distaff. Fine linen thread winds onto a 302 mm spindle with a 10.4 mm bore in the stone whorl. Three lengths hang over the rail, each formed of closed loops and tied across its fall. A fourth folded hank lies behind the spindle. The separate rolled fleece has a turned-in edge and raised locks. The scene keeps wool storage and flax spinning distinct. There is no wheel, loom or wool-carding apparatus.

**C** The low seat, paired bench frames, location beside the east opening, reddish binding strip, number of skeins and interrupted work are choices for the scene. The two work areas imply no special rank or fixed division of labour.

## Integration and checks

`holding_neighbours.make(ground)` emits twelve editable groups and returns four planar collision rectangles. The two floor elevations come from the terrain. Each station has its own frame so U and V can be measured on the piece before moving it into the room. In addition to the [yard surface families](yard.md#native-surface-labels), the new groups use the following metre charts.

| Code | Use | Axes |
| --- | --- | --- |
| 23 | Lava stone | Two planar coordinates on the grinding faces. The outer wall and bore use circumferential U and height V. |
| 24 | Rolled fleece | U around a lock or folded section, V along it |
| 25 | Dressed flax and thread | U across the strand, V following its length |
| 26 | Coarse meal and husks | U across each section, V along each kernel or the mound |

From the repository root, run the following with the reference scene adjacent to its binary geometry.

~~~powershell
$b = 'D:\BlenderCLR\install\blender.exe'
& $b tools/blender/holding_neighbours_check.py out/holding_hd/village06.json
~~~

The BlenderCLI check covers 113,416 southern and 249,654 northern triangles. It checks 766 connected sections for support, fitted chart area, one material per face, separate grinding faces and contact of the handle, pin, rail, spindle and distaff. The `south` and `north` paths in `fixtures/holding/paths.json` retain at least 1.634 m to the new barriers. All four rectangles clear the 1,147 barriers in the original checkpoint. The test also compares the rendered triangles against the existing furniture, architecture and vegetation using Blender’s BVH. Ground triangles are excluded from that overlap test because the feet enter the floor. The same test passes the later `village03` checkpoint with 1,174 barriers. With both stations present in `village06`, the test first verifies exactly one copy of each new rectangle, then checks the remaining 1,182 barriers and other rendered geometry.

A separate ground and furnishings export verified native packing of all 13 non-emitter groups and all 13 texture tiles. This establishes mesh and surface compatibility. It does not test runtime collision, the player’s reach or the lighting inside a furnished room.

| Inspection | Eye in metres | Aim in metres | Lens on a 36 mm sensor |
| --- | --- | --- | --- |
| South workboard | −7.554, −4.748, 0.954 | −7.341, −6.095, 0.296 | 38 mm |
| Quern eye | −7.893, −5.426, 0.779 | −7.637, −6.016, 0.341 | 51 mm |
| North workboard | −6.884, 34.742, 2.213 | −4.892, 34.926, 1.748 | 30 mm |
| Spindle | −5.507, 35.219, 1.779 | −5.014, 35.188, 1.375 | 57 mm |

These are inspection views. Some require a crouch or a position beside the furniture. For player shots, approach along the tested routes and keep the camera outside the existing hearth and stools.
