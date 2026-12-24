# The common oven

This is a siting test for the September 1368 study. Only one oven is placed. Both positions, the building type, and the state of work inside can change independently of the evidence for the right to profit. See the [setting study](../../history/place.md) and [source register](../../history/sources.md). E identifies evidence and an author's interpretation, R a reconstruction, and C an artistic or staging decision.

## Evidence and decisions

| Class | Basis |
|---|---|
| E | [Wrathmell, Wharram XIII, p. 342](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=358) reports a third share of the profits of the common oven in the April 1368 dower assignment. The kiln occurs separately and may have served malting. We know the record through the published study. See W8 for the unexamined original. |
| E | [Dyer, p. 316](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=332) suggests dough came from the houses. [Page 339](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=355) suggests a social use of the gathering place. The household ovens remain uncertain. |
| R | Test open common ground against a location with more controlled access. Wrathmell favours common land and compares two-bay buildings at Hangleton with ovens on stone platforms. Their identification as bakehouses is debated. The [Hangleton museum interpretation](https://www.wealddown.co.uk/buildings/medieval-building-hangleton/) also explores an oven in a dwelling. |
| E | At [Wangford, Suffolk](https://cotswoldarchaeology.co.uk/street-food-cooking-in-the-medieval-period-at-wangford-quarry/) a hard circular clay floor over cobbles measured over two metres across. A clay vault is proposed. The [Bodiam conservation study, §2.10.93](https://bpb-us-e1.wpmucdn.com/sites.northwestern.edu/dist/7/57/files/2016/12/Bodiam-CMP-2016-Understanding-and-significance-Final-198ra7y.pdf#page=103) compares Northolt Manor around 1350–70 and ovens at Pontefract. It discusses low floors, smoke escape and raking the firing out before loading. These are comparisons from other sites. |
| R | Give the oven a raised stone and earth bed, a fired clay baking surface at 0.512 m, a hollow chamber about 2.2 m across, a short burned throat and an arch of separate heated stones. The dome uses the fine clay chart with a horizontal wipe. Grittier earth remains visible beneath it. The oven opens west. The eastern bay protects the chamber. Open upper gables and open sides in the west bay provide paths for light and smoke. Flue form, ash disposal and the means of retaining heat need further evidence. |
| R | An experimental clay tile covering allows comparison with the thatch of the occupied row. [McComish, York Archaeological Trust, §4.9](https://web.archive.org/web/20230404073102/https://static1.squarespace.com/static/5c62d8bb809d8e27588adcc0/t/5d037cb0971aca0001a049e0/1560509648244/A+Guide+to+Ceramic+Building+Materials+-+JM+McComish.pdf#page=33) dates the peg-tile type to the 13th–16th centuries. Full tiles at nominal 302 × 193 × 15 mm fall within the collection's ranges. They bear on timber laths. The overlapped fixings are concealed and omitted. The local supply, roof material and ridge detail remain open. |
| E | [Morris, Wood and Woodworking in Anglo-Scandinavian and Medieval York, p. 2279, fig. 1110](https://collections.yorkarchaeologicaltrust.co.uk/files/original/74502/GB2837-PUB-AY-17-13_Wood-and-Woodworking-in-Anglo-Scandinavian-and-Medieval-York_C-A-Morris_web.pdf#page=222) describes the flat upper face and scorched underside of a much earlier York peel, 8922. Morris also discusses a rectangular blade with sloping shoulders in a 14th-century Flemish manuscript. |
| C | The peel rests above the rake on the south side. A clay stop with a metal grip leans by the oven. A small board bearing three rounds waits under a partly drawn cloth on the north side. Two ledges face the waiting space. Fuel bundles and cold ash suggest a stage in work. No fee, named collector, flour recipe, compulsory attendance, firing quota or loading rate has been assigned. |

## Placement

Coordinates are metres east, north and up from the holding origin. The 6 × 7 m pad and the forecourt are scenario controls. The same unrotated shelter sits on either. The heated chamber is on the far side of the entrance, leaving the loading route clear. The 7 × 5 m waiting space opens west toward the lane.

| Trial | Floor centre | Scope |
|---|---|---|
| `common` | (14, −55, −6.76) | An open-slope site requiring a cut and fill. The ground under the door stays level and the forecourt rises toward the road. |
| `controlled` | (−8, −127, −11.72) | A flatter alternative on the later farm terrace. Its later use in the survey leaves the medieval use unresolved. |

The [ground layer](../../../tools/blender/holding_oven_ground.py) preserves the route centre. It returns a new graded terrain when called after routes and any fields. Run `ground = holding_oven_ground.apply(ground, trial)` before `ground.make()`. Then add the rectangles from `holding_oven.make(ground)` to the walk blockers. All material families pass through the shared metre charts and native sidecar. The structure is a static scene study. Smoke, tool handling and the firing cycle remain unmodelled.

## Wear on the approach

**E** [Wessex Archaeology at Fulston Manor](https://www.wessexarch.co.uk/our-work/fulston-manor) found charcoal on a clay bakery floor alongside pottery of the mid-eleventh to early thirteenth centuries. Its account describes clearing a hot oven before putting in bread. The [Bodiam study, §2.10.93](https://bpb-us-e1.wpmucdn.com/sites.northwestern.edu/dist/7/57/files/2016/12/Bodiam-CMP-2016-Understanding-and-significance-Final-198ra7y.pdf#page=103) discusses raking out fires alongside later medieval comparisons. Neither comparison locates an ash deposit at Wharram Percy.

**R** Project the approach onto the curved lane. At both sites the road runs south, with the oven on its eastern side. Only positive distances across the road feed the entrance grading. This leaves the uphill bank and both wheel beds at their routed elevations. The [apron](../../../tools/blender/holding_oven_apron.py) carries a broken strip of compacted earth to the loading floor and smaller steps towards the two ledges. On the exposed centre of the approach the additional relief stays within −8 to +4 mm. At the turn, dry fill and damp patches follow the older wheel beds without changing their depth.

**C** A little cold ash lies off the loading line beside the fuel. The broken bark and individual charred pieces record a possible sweep of the rake. Pressed chalk and the thinning turf at the corners are choices for this particular waiting area. All pieces use the established char, bark and chalk maps.

## Repeatable checks

```powershell
& 'D:\BlenderCLR\install\blender.exe' tools/blender/holding_oven_check.py --pack out/holding_oven
```

Each alternative has 36 groups, 550,570 source vertices, 1,026,784 triangles and 23 obstacle rectangles. The test checks the winding of 5,013 solids and the paired edges after identifying coincident cut rims. Each of the 542 small pieces on the ground must cross the actual terrain mesh. Every piece must connect through mesh contacts to the ground. Each of the 2,552 individual slope tiles touches a lath. Both tools touch the rack, the leaning stop touches a slab, and both dough and linen touch the work surface.

The two runs each checked 99 collision positions, 858 walk rays, 1,584 overhead rays, 117 loaded peel paths, 117 rear closures and 429 floor samples. The grading checks compare 886 western bank points at the common site and 929 at the alternative with the unmodified approach. They also compare elevations on 49 sections at the lane centre and both wheel lips, then follow 905 samples up to each loading floor. The optional packing pass checks that the texture coordinates of each exported triangle enclose an area. These geometric tests establish measured clearances at the sample locations. They do not simulate airflow, load bearing or heat transfer.
