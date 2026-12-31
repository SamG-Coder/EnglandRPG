# Sheaves, a flail and the tools of a stable

In the [living village](../../production/systems.md) the player can thresh in the barn by the gate and look after horses. These are the things he works with. Scripts write each of them as a model of its own, and [objects.json](../../../assets/life/objects.json) lists them. No other mode of the game loads them.

| Thing | Size | Triangles | At once |
|---|---|---:|---:|
| [Sheaf of wheat](../../../tools/way/in_hand.py) | 1.25 m long with its ears, 0.25 m thick at the band | 21,098 | 16 |
| [Corn spread on the floor](../../../tools/blender/threshing.py): fresh, half beaten, threshed | 1.50 × 1.35 m | 48,894, 37,684, 31,832 | one of them |
| Heap of grain in three sizes | 0.35, 0.55 and 0.80 m across | 11,674, 21,090, 35,452 | one of them |
| Bundle of threshed straw | 1.05 m long, 0.32 m thick | 29,519 | 6 |
| [Flail](../../../tools/blender/farm_tools.py): staff and beater | 1.41 m to the joint, then 0.80 m | 5,716 and 3,556 | 2 |
| Staff of a man of the watch | 1.85 m | 3,512 | 1 |
| [Pail](../../../tools/blender/pail.py): pail, handle and water | 0.27 m high, 0.29 m wide at the rim | 9,168, 1,020 and 528 | 3 |
| [Full pail](../../../tools/blender/pail_carried.py) with its handle upright | the same, the hand 0.425 m above the ground on a bar along X | 10,716 | 8 |
| [Hay fork](../../../tools/blender/stable_tools.py) | 1.70 m | 5,360 | 1 |
| Dung fork | 1.45 m | 15,206 | 1 |
| Hay rake | 1.75 m, the head 0.60 m wide | 6,212 | 1 |
| Birch broom | 1.35 m | 24,912 | 1 |
| Curry comb | Blade 143 mm wide | 4,952 | 1 |
| [Armful of hay](../../../tools/blender/hay.py) | About 0.71 × 0.43 × 0.39 m without the loose ends | 24,696 | 3 |
| Wisp of straw | 0.22 m long, 75 mm thick | 18,136 | 1 |
| [Sack of corn](../../../tools/blender/sack.py), four kinds | 0.69 to 0.89 m high, 0.41 to 0.50 m thick | 25,144 each | 4 of each |

Whatever is held has its length along Z. The heading of each script says where the origin lies and which way teeth and tines look. A sheaf that lies on the floor has its axis 0.19 m above it, one in a second layer 0.50 m. For a bundle of straw it is 0.17 m.

## Evidence and interpretation

**E** [W1](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=46) describes doors that face each other in a barn, so that the wind helps with the threshing (p. 30). Corn was threshed a few bushels at a time through autumn and winter ([p. 321](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=337)). Bread wheat and rivet wheat grew at Wharram, and the beard of the second kept birds off. Curry combs were found there, and part of the fields was dunged by the cart ([p. 320](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=336)). Straw, hay, peas and oats fed the beasts in winter (p. 316), and straw was bedding, rope, roof and fuel as well (p. 336). Corn went to the mill by the sack (p. 333), and cloth of hemp was cheaper than linen (p. 335). A villager of Wharram le Street owned two sickles, a "lowke roke", a bushel and "1 leye and 1 iron fork" in 1481 ([p. 342](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=358)).

**E** [Allison](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-3433-1/dissemination/AASeries3/AA302new/archael302-000-000-PDFs/archael302-094-125-allison.pdf) described in 1904 how his own time and the years before it threshed. The staff was of dressed ash, about an inch and a quarter thick and some nine inches longer than the beater, which was of hazel, holly, thorn, oak or ash and stouter. A cap of horn or wood was laced into grooves so that it turned on the staff, and a loop of leather joined it to a cap on the beater. Two to eight sheaves lay on the floor with their heads together. In Yorkshire they were untied first. The grain was shovelled into a heap to wait for the winnowing.

**E** Buckets from [Perth](https://www.tafac.org.uk/wp-content/uploads/2023/09/PHSE-Fasc-2_p221-316.workedwood.pdf#page=4) had cleft staves, nearly all of oak, with one to three hoops (pp. 224–238). Iron loops held the hooked ends of a handle on a bucket or a pot ([p. 171](https://www.tafac.org.uk/wp-content/uploads/2023/09/PHSE-Fasc-2_p123-188.iron_.pdf#page=49)). A curry comb of the later 13th century is a half round sheet of iron with serrated edges, 143 mm wide. Arms are riveted to its back, commonly two or three of them ([pp. 129–132](https://www.tafac.org.uk/wp-content/uploads/2023/09/PHSE-Fasc-2_p123-188.iron_.pdf#page=7), no. 56). A square iron prong of a rake was found too (p. 149, no. 212).

**E** The [harvest picture](../../history/plates/README.md#p5--handling-the-crop) of 1310–1320 shows dense, bushy ears and the long staff of the man who oversees the reapers.

**R** A flail of 1368 was made like those that Allison knew, and the corn lay on the floor in the same way. Sheaves are bound with a twist of their own straw. The hay fork is a pole that forks by itself. The dung fork has three wooden tines with iron on them. The rake is all of wood. The curry comb gets back the tang and the wooden handle that the find has lost. The sack is sewn from one piece of hemp in plain weave and tied with a cord. A horse is rubbed down with a twist of straw. A man of the watch carries a staff of ash.

**C** The measures of stalks, ears and grains are those of wheat in general and come from memory. So do the birch broom and the folded wisp. All colours, wear and dirt are ours, and so is every measure that is not named above. The pail has four narrow hoops in two pairs, and its staves have the grain of ash.

**Not seen** The Luttrell Psalter is said to show two men with flails (f. 74v). No medieval picture of a fork, a hay rake, a broom or a sack was found or looked at, and neither was J. Clark's book on the gear of medieval horses.

## Straw, ears and grain

[One chart](../../../tools/blender/corn.py) of 1024 × 512 texels serves everything of straw and hay. It holds sixteen single stalks, pressed stalks and ears for the dark between them, husks, grains, cut ends and dry blades. The game keeps a chart only once, however many models use it.

The ears in front are built husk by husk, and about a third of them have a beard. The parts of the spread have the same handfuls. Beating flattens them, breaks the stalks at their knots, empties the ears and leaves chaff and grain between the straw.

A heap is a slope with painted grain, and single grains are sunk into it so far that only their backs stand out. Before that they lay on top. Each had a dark side and a shadow of its own, and in the sun the heap looked as if it was full of black specks.

The armful of hay is a lumpy shape with bunches of stems in its hollows. Loose stems, blades and the heads of grasses lie over it and stand out at the edge.

## Sheaves, stooks and standing corn

[harvest.py](../../../tools/city/harvest.py) makes everything of corn that stands in the fields, and [outland.py](../../../tools/way/outland.py) says where it goes. The sheaf in people's hands comes from the same maker, with fewer and thicker stalks. The colours lie in the corners of these meshes, so they need no map.

| Thing | Forms | Triangles each | Copies |
|---|---:|---:|---:|
| Sheaf on its feet | 4 of wheat, 2 of barley | 50,900 to 54,900 | 2,937 |
| Sheaf over the others | 1 of wheat, 1 of barley | 69,100 and 70,700 | 570 |
| Lying sheaf, for the rick and the heap | 2 | 44,900 and 47,300 | 261 |
| Straw on the ground | 3 | 3,600 | 346 |
| Square of standing corn, 1.15 m | 4 of wheat, 1 of barley | 21,000 to 64,000 | 267 |
| Poppy and corncockle | 3 of each | 1,400 to 2,100 | 87 |
| Brushwood, filling and ladder of the rick | 1 of each | 17,300, 17,800 and 1,200 | 1 |

- A sheaf has 430 stalks on its outside, each a tube with a knot. The foot of a leaning one is cut level with the ground. It leans towards +y, so a stook needs nothing but turns.
- Each stook is put together from its sheaves, and no two are alike. The sheaves differ in size by a tenth and are turned a little against each other.
- The corn stands on squares that go on in each other when they are turned. The breeze moves whatever has one of the names in [meadow.rs](../../../src/accel/meadow.rs). The corn goes by one of them, "Fields | Dale slope", with numbers from 40 on.
- Nobody walks into the corn or through the rick. Both have walls.
- The fields below the castle have sheaves of oats from the same maker, three forms of 48,900 triangles, six to a stook. York gets plainer ones of about 10,000, because one sees them only from some way off.
- At 2560 × 1440 with DLSS Quality the rick, its heap and the ladder together cost 0.3 ms on the graphics card from the lane, 0.6 ms from 11 m and 2 ms from 3 m, where they fill the picture. A rick of pieces of wall with nothing inside cost just as much, so it is the straw in view that counts and not what lies behind it.

## Wood, iron and cloth

[A second chart](../../../tools/blender/farm_wood.py) of 512 × 1024 texels holds ash, hazel bark, split rods, birch twigs, leather, horn, iron, cord and dried dirt. It serves the flail, the staff, the pail and the tools of the stable. Wear is put on each shape by itself: where hands hold it, the wood is warmer and smoother, and further away it is grey. The dirt on the dung fork is a second skin over wood and iron.

The sack has a chart of its own, 512 × 512 texels of plain weave. Folds run from the cord over its shoulders. The seam at its side has single stitches, and the mouth is turned in and hemmed.

## Tools of the house, the dairy and the garden

[house_tools.py](../../../tools/blender/house_tools.py) makes ten more. They share the chart of wood, and two small ones of 128 × 128 texels hold wool and bright iron. [Harvest, ricks and household tools](../../history/tools.md) says what each of them rests on.

| Thing | Parts | Origin | Triangles |
|---|---|---|---:|
| Distaff | stick, wool | butt end, the wool towards +Z | 1,504 and 17,194 |
| Spindle | spindle, what is spun, one metre of thread | the notch. The first two hang below, the thread goes up and can be scaled along Z | 2,336, 10,354 and 3,420 |
| Peel | one | butt end, the side with the loaves to +X | 11,008 |
| Spade | wood, iron | cross-bar, the front to +X | 6,856 and 2,432 |
| Churn | churn with lid, dasher | middle of the bottom. The dasher goes up by 0.30 m | 12,624 and 2,512 |
| Basket | one | middle of the bottom | 28,820 |
| Basket with a lid | basket, lid | middle of the bottom. The lid turns about Y at x −0.176, z 0.270 | 30,212 and 15,288 |
| Yoke | beam, two cords with hooks | the nape of the neck, the face to +Y. The cords hang from x ±0.432, z 0.004 and carry at z −0.588 | 6,480 and twice 6,216 |
| Bill hook | wood, iron | middle of the hand, the edge to +X | 1,144 and 2,462 |
| Mallet | one | middle of the hand, the head along X | 3,800 |

## Checks and review views

Each script can be run again from the root of the repository, for all of its models or for the ones that are named.

```powershell
& 'D:\BlenderCLR\install\blender.exe' tools/blender/stable_tools.py hay-fork rake fixtures/life
cargo test --release objects
```

The tests read every file of the list, check its numbers and refuse a damaged one. The largest file is the spread with 2,995,954 bytes.

Positions are metres in the world of the village, FOV is the horizontal angle. The barn floor lies at z −0.20. The pictures were taken at half past ten in the morning, from [a list](../../../src/viewer/living/review.rs) that puts the things in their places.

| View | Eye | Aim | FOV |
|---|---|---|---:|
| Barn, standing | −13.90, 4.70, 1.45 | −11.30, 3.85, −0.05 | 80° |
| Barn, near the floor | −13.20, 4.75, 0.25 | −11.40, 4.20, 0.00 | 78° |
| Pile of sheaves | −11.50, 4.60, 0.75 | −9.95, 3.40, 0.05 | 70° |
| Spread from close by | −12.50, 4.75, 0.30 | −12.00, 4.05, −0.12 | 60° |
| Yard, in the sun | −10.20, 10.40, 1.70 | −10.60, 12.60, 1.60 | 62° |

By lantern light nothing but the nearest straw is bright. The sheaves, the spread and the flail were looked at that way too, at 21:36.

## What is rough

- The water in the pail is still and dark. One does not see the bottom through it, and it does not move when the pail does.
- What the things cost on the graphics card has not been measured.
