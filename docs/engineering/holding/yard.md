# H01 and the two adjoining working yards

This is the exterior study for September 1368. Local X points east, Y north, Z up. The gate is at X 0, Y 9.70. The uphill croft lies to the west, at negative X. See the [terrain study](ground.md) for the survey transform and [H01 plan](../../history/place.md#work-one-holding-before-building-a-row) for the plot assumptions.

## What the evidence supports

**E** The West Row study supports long tofts, an approach off the lane and working ground behind the buildings. Garden space, fuel demand and a crop held partly in straw are consistent with [W1, pp. 33–38, 314–325 and 334–335](../../history/sources.md#wharram-percy). The [English harvest image](../../history/plates/README.md#p5--handling-the-crop) provides a comparison for gathering stems. It gives no H01 harvest date or stack size.

**E** [Historic England’s record](https://historicengland.org.uk/listing/the-list/list-entry/1011377) identifies local chalk in later medieval construction and iron hinges among finds. [Linda Hall’s description of vernacular fittings](https://www.buildingconservation.com/articles/_gsdata_/_saved_/doors/door_furniture.htm) explains how a strap eye bears on a bent pintle. Applying the door mechanism to this particular field gate is an inference. No excavated gate, individual enclosure, tool inventory or planting list has been attributed to this household.

## How the yard works

**R** The two braced leaves stand open on the uphill side of the gate. The post heads shed water. Each diagonal bears toward its lower hanging stile. The four iron eyes have separate pins, bearing washers, tapering straps and raised nails. The leaf rails meet pegged stiles. The hinge height is selected from samples of the ground beneath the possible opening arc. The moving parts remain static in this build.

**C** Rain has darkened the post feet. Hewing removed most of the bark. One shoulder bears a knock and a few staves still have short trimmed branches. Four fresh weavers and a short bound sister stake repair the south return. Further up the plot the two boundaries open into irregular rail runs. The individual repairs, hardware expense and history of wear are artistic choices.

**R** Two stooks wait near the north face of the barn away from the main wheel path. Behind the house a small raised rack keeps split billets clear of the sloping ground. The axe, block, rake and clipped wood sit at the working edge. The location keeps the route through the yard to the croft independent of both buildings and the garden.

**R** The garth occupies approximately X −35 to −23 and Y 3 to 13. Six long strips and two shorter beds leave access beside the low hurdles. Plant roots and clods use the same triangular interpolation as the mounds. The [plant candidates](../../history/place.md#plant-communities-and-season) and [household food study](../../history/people.md) guide the mix. This study tests surviving cole leaves, cut stumps, drying alliums and a few tired legume vines on paired sticks. Species, harvest timing and proportions remain open.

**C** The southern household is repairing a low stone return. Two battered faces enclose rubble with through stones on top. Local use of chalk makes this material plausible, but placement and construction of the enclosure are provisional. A stool and maul sit by spare stone. The northern household keeps spare poles under a freestanding single-pitch straw shelter. Its open front, tied battens, forked posts and rear braces model a small dry store. The shelter implies no oven, kiln or particular rights. Both neighbouring openings have their own route to the house.

## Reproduce the checks

Run from the repository root with BlenderCLI. Neither command renders an image.

~~~powershell
$b = 'D:\BlenderCLR\install\blender.exe'
& $b tools/blender/holding_yard_check.py
& $b tools/blender/holding.py out/holding_yard --tag check --layers ground yard
~~~

The yard generator emits 20 editable groups with point-domain linear colour, glossy weight and roughness. H01 contributes 512,332 triangles and the two neighbours contribute 196,432. The combined ground and yard check export has 1,191,942 triangles including terrain and the light. The 110 solid rectangles exclude low crops, loose stones, chips and straw.

The check validates normals, positive triangle areas and finite native material channels. It follows touching mesh sections to the ground using a 0.4 mm BVH tolerance and a 1 mm seating allowance. All 5,959 sections pass. It also tests unobstructed rectangles through all three gate mouths at 3.4 m, dwelling and barn approaches, the garth entrance and a turn west to the croft. These are yard-only checks. They do not establish the strength of joints, an animated hinge sweep, passage of a particular laden vehicle, or controller clearance against separately added structures and trees.
