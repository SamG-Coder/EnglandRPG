# Preparing bread at H01

The [first errand](../../production/plan.md) puts pressure on a household before bread goes to the [common oven](oven.md). The work at the east opening gives that delay a visible consequence. The original board at the west end keeps its jug, turned bowl, eight apples, knife and folded linen. Its six rendered groups retain their earlier triangle counts.

## Evidence and choices

**E** [Dyer, Wharram XIII, p. 316](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=332) and [pp. 332–333](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=348) propose preparation in the house and carrying loaves to the common oven. [Page 336](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=352) considers wooden troughs among the poorly surviving equipment. [Page 342](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=358) records assignment of a share of profits. Hold questions of compulsion, charges and exact siting open as in the [household study](../../history/people.md).

**E** [Brears, pp. 352–354](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=368) describes a hoop of sifting cloth, considers turned wooden mixing vessels and also suggests hearth baking under an inverted pot. The named sieve belongs to a later inventory from another settlement. Its purpose is uncertain. The alternative hearth method remains possible here.

**E** [Dyer on bread in late medieval England](https://www.tandfonline.com/doi/full/10.1080/03044181.2023.2250947) discusses household kneading troughs. [Morris, pp. 2273–2275, figs. 1104–1105](https://collections.yorkarchaeologicaltrust.co.uk/files/original/74502/GB2837-PUB-AY-17-13_Wood-and-Woodworking-in-Anglo-Scandinavian-and-Medieval-York_C-A-Morris_web.pdf#page=216) describes three vessels from Coppergate. The **earlier** poplar example 8915 has heavy ends, outward lip grips and tool marks. The **later** fifteenth-century alder fragment 8917 suggests rounded ends, a flat floor and a curved section. The York pieces provide construction comparisons. Neither proves the shape or use of an object at Wharram Percy.

**R** A split block has been hollowed from above and flattened underneath. Both grips are integral. The 743 × 334 mm vessel sits on a single broad slab over braced legs. The sifting hoop beside it has a lap, lashings and a strip retaining the cloth. The mapped weave stands in for individual yarn gaps. Coarse residue sits inside and a little meal lies on the board.

**C** The colour of alder, household allocation, board height, mixture, rise and a cloth pulled back to expose one kneaded batch are choices. The three rounds at the oven show a separate, later stage. The scene assigns no fixed ration or recipe. Carrying this particular trough to the oven is a gameplay trial. A transfer to a board after shaping is also possible.

**C** Uneven adze cuts, a worn place on the lip and darker handholds suggest repeated use. The dough has slack folds, a tucked edge and small pits in the skin. Dry meal collects against it, among the cuts on the trough and near the sieve. The cover has two sewn margins, two loose thread ends and skewed folds resting over the curved rim. The placement, amount of meal and exact finishing of this cloth are choices for close viewing.

## Pickup and transport

`holding_baking.make(ground)` returns one fixed rectangle, [−5.042, 15.046, −4.554, 16.290]. The stand, hoop and meal spill stay behind. `holding_baking.carry_frames(ground)` returns the three member names and rigid transforms as row-major arrays acting on column vectors. Use its names to select the already exported world geometry. For each point apply `current_world_from_trough @ inverse(rest_world_from_trough)`. Use only the rotation for normals. Keep the member charts and their material IDs attached throughout.

| Pose | Position or offsets in metres |
| --- | --- |
| Rest | Place the underside centre at (−4.798, 15.806, 0.742). Local X is north, Y west and Z up. |
| Bearer | Stand at (−5.372, 15.806) facing east. Initial forward reach is 0.574. |
| Left grip | (+0.333, 0, 0.131) local, or (−4.798, 16.139, 0.873) at rest |
| Right grip | (−0.333, 0, 0.131) local, or (−4.798, 15.473, 0.873) at rest |
| Lift | Keep level. Raise 0.216 before retracting 0.154. Back clear before turning. |
| Carry | From feet, 0.420 forward and 0.958 up. The local basis columns are left, negative forward and up. |
| Envelope | Allow 0.426 on both sides, 0.216 forward and behind, 0.186 above the load pivot. |

Grip matrices point +X outward at each end, +Y along that lip and +Z up. Use these as contact frames when fitting a hand, with fingers below and thumb above. Both lips pass a 42 × 108 mm patch test at 19–31 mm thickness. These are wood centres. The wrist joint must remain outside the wood. Lower onto a clear flat support before releasing either hand.

| Carried piece | Enclosed volume | Centroid relative to pivot in mm |
| --- | --- | --- |
| Trough wood | 8.7493 L | −0.3, +0.4, 68.1 |
| Batch including meal | 2.9080 L | −23.6, +3.0, 58.1 |
| Linen envelope | 0.0454 L | +99.8, +0.2, 114.7 |

For a trial weight, take [dried alder at 535 kg/m³](https://www.wood-database.com/european-alder/), [one modern dough measurement near 1,280 kg/m³](https://www.sciencedirect.com/science/article/pii/S0963996904000626) and an assumed 18 g for the cloth. That gives about 8.42 kg, with the centre of mass about 10 mm towards the right hand. In static balance the left and right hands support about 40.0 and 42.6 N. These are engineering inputs. Moisture content, aeration, the mix and the actual cloth weight are unknown. The third volume is a geometric envelope that includes air between fibres.

## Verification

~~~powershell
& 'D:\BlenderCLR\install\blender.exe' tools/blender/holding_baking_check.py out/holding_hd/village14.json
~~~

The optional manifest requires its adjacent binary. The BlenderCLI test checks 356,744 triangles, 1,210 connected sections for support, three closed carried volumes and chart area. A separate check verifies that each of 252 stitches and the two loose ends touch the cloth and clear the wood. The native seam in `holding_baking_vessel.split` retains the positions on the smoothed lip while giving the end cuts their own grain. Family 32 uses a 116 × 105 mm repeat across and up the dough, with a separate planar crown. The trough uses [carved wood](wood.md) and end grain. The other families are timber, cord, linen and meal. The original ground and station export verified six mapped groups and eight surface tiles before the addition of the separate carved wood map.

With `village14` the check excludes the station’s earlier geometry and one matching collision rectangle. The new stand clears all 2,555 other barriers. Existing fixture paths remain at least 2.305 m away. The 1,956 sampled poses in `holding_baking_route.py` test lifting and drawing back, turning, exiting south and turning east through the gate to (1.35, 9.70). The minimum sampled body clearance after a step allowance is 0.318 m. A 0.245 m test radius leaves room beyond the viewer’s 0.22 m. The carried envelope clears the other barriers and nearby rendered triangle bounds.

This is a geometric test. Grasp animation, arm reach, acceleration, slips and dynamic cloth response remain untested. The initial trial ends at the lane. The door and gate are open.

For inspection use (−5.985, 15.492, 1.592) towards (−4.803, 15.659, 0.812), 35 mm on a 36 mm sensor. For the hand-worked dough use (−5.231, 15.861, 1.550) towards (−4.798, 15.765, 0.896), 34 mm.
