# The pony of the village

24 December 2026 · [Running the living village](../../running.md) · [Tools of a stable](../holding/farm-tools.md) · [Sources](../../history/sources.md)

Up to three ponies stand at [le Stable](../holding/stable.md) in the [living village](../../production/systems.md). They share one body in three coats: a bay, a grey mare and a brown mare with a star. Each can wear a halter with its lead, a bridle with reins, a blanket and a saddle. [Scripts](../../../tools/beasts/make.py) draw all of it from numbers. Nothing was scanned or downloaded. **E** marks an observation in a source, **R** a reconstruction from it and **C** a choice made for this scene.

## What is known

**E** The horses of Wharram stood about twelve hands high, 1.22 m, and pulled ploughs and carts. Some of their bones show the strain ([W1 p. 320](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=336)). The tallest reached fifteen hands ([p. 323](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=339)). Parts of bridles, spurs, curry combs, shoes and shoe nails were found (p. 320), harness buckles and six pendants too, one of them gilded ([p. 335](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=351)). Five iron links of jointed bits are older than our village ([p. 200](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=216)). In 1395 an officer who wanted money from the tenants of Fimber took their carts and horse harness ([p. 336](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=352)). To ride without a saddle was a disgrace, at least for a parson of Wharram whom the sheriff put on a mare that way ([p. 237](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=253)).

**R** So he is a stocky working pony with a deep belly, short legs, a big plain head and a straight face, somewhat over the average with 1.28 m at the withers. `size` in his file makes the same body smaller or larger.

**C** The coats are ordinary colours of ponies. Which of them stood at Wharram nobody knows.

## His measures

Shares of the height at the withers, beside living horses. The first source measured native Japanese horses of 1.37 m, the second 92 ponies of 1.00 m.

| | Him | Published |
|---|---:|---:|
| Point of the shoulder to the buttock | 1.09 | 1.05 |
| Girth behind the elbow | 1.32 to 1.35 | 1.26 |
| Depth of the chest | 0.52 | 0.47 |
| Width of the croup | 0.39 | 0.35 |
| Girth of the fore cannon, with its hair | 0.15 | 0.13 |
| Angle at the shoulder and the elbow | 100° and 129° | 100° ± 4 and 133° ± 7 |
| Angle at the stifle and the hock | 115° and 142° | 117° ± 8 and 141° ± 4 |

Sources: Matsuura and others, [Journal of Equine Science 19, 2008](https://doi.org/10.1294/jes.19.9), pages 9 to 18, for angles and lengths of bones. Čačić and others, Stočarstvo 59, 2005, pages 403 to 416, for the body. He is meant to be stockier than those. Head, eye, nostril, legs, coat and mane were drawn beside photographs of Exmoor, Dülmen, Dales, Fell, Fjord and Konik ponies on Wikimedia Commons. Whatever lies between the numbers comes from general knowledge of a horse's body.

## How he is made

[pony.py](../../../tools/beasts/pony.py) puts bones, muscles, tendons and folds of skin together as distances in space, on a grid of 5 mm that becomes 1.25 mm at the head and the legs. [mesh.py](../../../tools/beasts/mesh.py) takes the skin out of it as 366,938 triangles, the right half as the mirror of the left.

[rig.py](../../../tools/beasts/rig.py) lets 52 joints carry it, up to three for each corner. The shares of neighbours run into each other over the skin, far at the flank and the thigh and little at the hooves. How far was tried out in the moments of his own gaits where a hind leg is lifted most. Where four joints met, leaving one out had crumpled the flank whenever he rested a hind leg. Now the shares settle until three are enough. The skin below the neck goes with the breast for a while, or it would tear when he grazes. The joints and the named places, from the seat to the ring of the halter, stand in [pony.json](../../../assets/life/beasts/pony.json).

[coat.py](../../../tools/beasts/coat.py) paints one chart of 2880 × 2912 texels for the left half, and the right half reads the same places. The short hair lies along lines that run back over the body and part in whorls at the breast and the flank. Its relief, tone and shine come from the same hairs. The chart holds only light and dark. The colour lies on the corners of the skin, with the darker back, the paler flanks and the mud. So the grey and the brown pony need only a small file of colours each, and their maps lie on the card once.

[hair.py](../../../tools/beasts/hair.py) lays mane, forelock, tail, lashes, whiskers and the long hair at the fetlocks strand by strand, 1,201,191 corners in all. The mane falls in uneven locks, mostly to his left.

## What he wears

| Thing | Known | Ours |
|---|---|---|
| `halter`, `lead` | **E** nothing from Wharram. Ropes of hemp for horses are remembered from accounts of manors, not looked up. | **R** Three strands, 11 mm thick, an iron ring below the jaw, bound with cord. The lead is 15 mm thick and hangs 0.62 m down. |
| `bridle` | **E** jointed iron bits and harness buckles from Wharram | **R** The simplest one that works: cheek straps, brow band, throat lash, a bit with rings of 62 mm. The joint in his mouth is not made, for nobody sees it. |
| `reins`, `reins-held` | | **R** One strap, on his neck or in the hand of a rider |
| `blanket` | | **C** Undyed wool with two dark stripes, folded once |
| `saddle` | **E** Saddles of the 15th century in Vienna have two arched bows of wood on two boards, leather over them and a slot for the stirrup leather. A miller of the Canterbury Tales, drawn soon after 1400, rides a small horse with his feet at the level of its belly. | **R** That tree in its plainest form: bows and boards of ash, pads of linen, a leather seat nailed on, a girth of webbing on two buckles, a strap round the breast. The irons are arches with a flat tread. |

**Hold** No English saddle tree of the 14th century was found in print. J. Clark's book on the gear of medieval horses and M. Viallon's chapter on the saddle from the funeral of Henry V were not read, only what others say about them. All measures of the tack are ours. The breast strap keeps the saddle from sliding back and may have been rarer on a farm than here.

[tack.py](../../../tools/beasts/tack.py) lays every thing on the skin and on what is below it. A strap is pulled tight over whatever is in its way, so it neither cuts in nor hangs in the air. Leather, linen and wool are the swatches that the [men](fabric.md) wear, and the card keeps those once. The wood has a swatch of its own.

## How he moves

[gait.rs](../../../src/beasts/gait.rs) says when each hoof lands and lifts, and what trunk, neck and tail do meanwhile. [stride.rs](../../../src/beasts/stride.rs) walks him. It has a clock of 120 steps a second, so he goes the same way at every frame rate. A hoof stays where it was put. Once it is lifted it aims for the place that his body will pass over in the middle of its next time on the ground, whatever he does until then.

| | Walk | Trot | Canter |
|---|---:|---:|---:|
| Speed on the level | 1.4 m/s | 2.9 m/s | 5.0 m/s |
| A stride takes | 0.97 s | 0.60 s | 0.46 s |
| Published | 0.9 to 1.4 s [2] | 0.63 s [3] | 0.50 s [3] |
| A hoof holds, share of the stride | 0.62 | 0.40 | 0.36, hind 0.39 |
| Published | 0.55 to 0.75 [2], 0.61 [3] | 0.35 to 0.44 [1, 3] | 0.39 to 0.40 [3] |
| Hooves in the order | hind, fore, one side after the other | two of a diagonal together | one hind, a pair, the leading fore one |
| Bend of the elbow, from the least to the most | 69° | 75° | 61° |
| Bend of the knee | 51° | 79° | 86° |
| Stifle and hock | 38° | 54° | 54° |
| Withers up and down | 2.7 cm | 4.2 cm | 11.3 cm |
| A hoof slides on the ground, at most | 2 mm | 3 mm | 5 mm |

He goes over from the walk to the trot at 2.0 m/s and to the canter at 4.1 m/s, as ponies did at about 2 and 4 to 5 m/s [1]. On the way down he changes a little later. On a bend the inner legs lead. When he stops he puts every hoof right that is more than 7 cm from its place, and before he goes he puts down the hind leg that rested. He can turn on the spot.

The sources are for times and speeds: [1] Clayton and Hobbs, [Animals 9, 2019](https://pmc.ncbi.nlm.nih.gov/articles/PMC6826507). [2] Renders and Vincelette, [Horse gaits on tracks, 2022](https://www.intechopen.com/chapters/83285). [3] Bragança and others, [Scientific Reports 10, 2020](https://pmc.ncbi.nlm.nih.gov/articles/PMC7576586/). How far the joints bend, how high the trunk rises and when the head nods is general knowledge from memory and was judged by eye. No gait of a pony with a load or on a slope was measured.

## Riding

[ride.rs](../../../src/people/ride.rs) puts a man on him. The saddle says where hips, hands and feet belong, whatever the man's stature. He gets up from the left in 2.6 s and down the same way back in 2.4 s. The stirrups come to his feet. Shirt and cote meet the saddle as a [solid of its own](../../../src/people/cloth/saddle.rs), a long round with two bows. **R** Long stirrups, a nearly straight leg and low hands are our choice for this saddle. Published ranges for riders were not looked up.

His elbows are bent and clear of his ribs, his thumbs are on top, and the hands go nearly half of the way that her mouth goes ([ride/reins.rs](../../../src/people/ride/reins.rs)). When she runs he lies forward, and when he stops her he leans back and draws both hands to his belt. On a bend they go to that side. The reins are one strap from ring to ring through both fists. Nine joints that a man has and a horse does not carry it ([beasts/rein.rs](../../../src/beasts/rein.rs)): four on each side and one for what is over between his hands. Each half hangs in a bow clear of the neck, loose at a walk, nearly straight at a trot and tight when he holds her back, and swings on a spring of its own. All of that is C and was judged by eye.

### In the village

[horses/ride.rs](../../../src/viewer/living/horses/ride.rs) lets the player ride. A horse with a saddle on shows "Get on" at the saddle. He walks to her left side, gets up, and takes the reins. She stands for it. The brown mare has it on at the rail from half past six in the morning until half past six in the evening. Another horse that he may take, and that has a saddle, he saddles in ten minutes that go by in the dark. Before that he puts away his sword, and both his hands have to be free.

| Key | What she does |
|---|---|
| W, A, D and the mouse | She goes where he looks, or to that side of it. She turns 0.95 rad a second at most at a walk and 0.65 at a gallop, and slows down for a sharp turn |
| Shift | Each press takes her one gait on: walk, trot, gallop |
| No key | She keeps the gait that she has, and goes where he looks |
| S | Each press takes her one gait back. Held for a third of a second it stops her, and then she steps back |
| X | She stops, and he gets off on her left with the rope in his hand |

**C** She walks at 1.5 m/s, trots at 3.4 and builds up to 7.5 at a gallop, with the feet of a canter. With him on her back she gets faster by 1.3, 2.4 and 3.0 m/s in a second, more than when she is led. If something stops her she has forgotten the gallop. She looks 0.9 s ahead, and farther by what she needs to stop. If there is no room on the way that he wants, she tries slower gaits and ways up to 63° to each side, and turns about on the spot or backwards if he wants to go behind her. Otherwise she stands. She needs 0.84 m in width with him, room for his head at 2.2 m, and ground no steeper than for a horse who is led. The same barriers stop her at the pond as a man.

She goes first in every picture. Then the man is put where she has him, and so is the lens, which stands 0.48 m higher and 1.25 m farther back than on foot. The sword is pushed back round his waist and swings with a spring of its own. Each hoof that lands is heard, louder at a faster gait, with one sound for earth and grass and one for stone.

The saved game says on which horse he sits, and he sits there again when it is loaded. Whoever rides somebody else's horse more than 12 m from where she stood has taken her, as with the rope.

At 720p with DLSS a picture of him in the lane took 5.5 ms on the processor and 11.2 ms on the card at a canter, and 3.4 and 9.8 ms when he ran a little farther up the same lane on foot. His shirt, which now meets the saddle, is 1.7 ms of that.

He does not fight from the saddle, and he cannot fall yet. If somebody strikes him down he lies beside her.

### How well he sits

These numbers come from tests with men of three statures, on level ground.

| | Riding, at all gaits | Getting up and down |
|---|---:|---:|
| Hips from their place on the saddle | up to 1.4 cm | |
| Soles from the stirrups, hands from the reins | under 0.1 mm | |
| Bend of the wrist | up to 25° | up to 41° |
| Bend of the elbow | 60° to 103° | up to 142° |
| Bend of the knee | 28° to 43° | up to 139° |
| Fastest turn of a joint | 170° a second | 1153° a second, in the fingers |

At 30, 60 and 144 pictures a second his head is within 3 mm of the same place. His right foot crosses the croup 1.48 m above the ground. The round is up to 1.5 cm outside of the leather, and knees and shins sink up to 3 cm into it.

### The road to York

`assets/life/roads.json` holds the roads between the places of the game, one entry for each way ([road.rs](../../../src/parish/road.rs)). Where a road goes over the edge of its place he hears where it leads and how long that takes, and when he goes on over the edge the picture gets dark. He can ride, lead a horse by the rope or walk. The [page about the road](../../history/road.md) says how long it is and which way it goes.

That is the road without anything between its ends. If the start also has the [way as a scene](../way.md), nobody is taken anywhere: he goes the whole road himself, and at both ends of it he changes over to the next place [between two pictures](../residency.md#another-place-beside-the-game).

The start names the other place with its scene and its cast. The way is named the same, as `--place way`:

~~~powershell
.\out\EnglandRPG.exe --village --live out/people/cast.json --place york out/york/york.json out/people/york.json
~~~

Without `--place` the edge is only an edge. In York the same start leads back. A game that was saved in York goes on there. The horses are named in the cast of the village alone, and those that he has with him come along ([places.rs](../../../src/places.rs)).

What happens when the picture gets dark is in [viewer/road.rs](../../../src/viewer/road.rs). Before the picture is dark the game looks whether every file of the other place is there, and saves what he leaves. Then the old scene goes from the card and out of memory, and the other one is read, while window, swapchain and menu stay. The last picture stays on the screen with the line "The road to York". When he is there, the clock has gone on by the hours of the way, and so have hunger, tiredness and a burning torch. The game is saved again. Whoever closes the window on the way is where he set out. If a file is missing he stays and hears so. If the scene cannot be shown he turns back, and it is as late as when he left. The same journey takes him through a lock if the place behind it is not there in time, but then no hours go by.

What he has done in one place the law of the other does not know. A horse of somebody else that he leaves in York is sent home after 72 hours (C). His own waits where he has left it.

### In York

**C** Between the houses and in the gate she only walks. On the road outside the bar she trots, and she never canters there. Before the bar a [rail](../../../tools/blender/tie_rail.py) stands across the edge of the road, with room for a horse on each side of it.

## His file

`horse.json`, `grey.json` and `brown.json` list the same items. An item has corners, triangles, sections by layer and, if it wants them, a `chart`, a `tint` with other colours, and `"worn": false` for what he does not wear at the start. A section may name a chart of its own. A review puts things on him with `{ "tack": [0, ["halter", "lead"]] }`, and `{ "beast": [0, {}] }` lets him stand still.

A grazing horse looks best with `neck-1` turned by 70°, `neck-2` by 4°, `neck-3` by -10° and `head` by -36° about X, with `neck-1` moved 45 mm forwards and 20 mm down, the trunk 30 mm down and turned by 4.5°, and the hooves planted again. His lips are then 2 cm above the ground.

## What was checked

Pictures were taken in the living village by day and in low sun, standing, grazing, with the head at the flank and in moments of walk, trot and canter, with and without his things. The Vulkan validation layer reported nothing. Where the skin still turns over in his gaits, it lies hidden in the groin.

On an RTX 5080 at 2560 × 1440 he costs about 1.35 ms when he fills the picture, 1.2 ms of it for tracing, and his things add a little more. Three horses in three coats share one set of maps. One horse with all his things takes about 200 MiB on the card.

## Not good yet

- When he grazes, the skin crumples a little where the neck meets the breast, and the throat looks too full. Behind the elbow it wrinkles when the fore leg reaches out.
- When a hind leg goes far back, the hair of the tail passes through the thigh. The mane can dip into the neck.
- He has no teeth and no tongue, and his mouth stays shut.
- The two halves of his face mirror each other to the hair.
- The lead follows its joints. It does not swing, and the short one reaches the ground when he grazes.
- Without a cote the front of his linen stands off a little over the front bow.
