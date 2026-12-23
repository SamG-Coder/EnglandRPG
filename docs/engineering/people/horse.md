# The pony of the village

24 December 2026 · [Running the living village](../../running.md) · [Tools of a stable](../holding/farm-tools.md) · [Sources](../../history/sources.md)

Up to three ponies stand on the green of the [living village](../../production/systems.md). They share one body in three coats: a bay, a grey mare and a brown mare with a star. Each can wear a halter with its lead, a bridle with reins, a blanket and a saddle. [Scripts](../../../tools/beasts/make.py) draw all of it from numbers. Nothing was scanned or downloaded. **E** marks an observation in a source, **R** a reconstruction from it and **C** a choice made for this scene.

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

[rig.py](../../../tools/beasts/rig.py) lets 52 joints carry it, up to three for each corner. The shares of neighbours run into each other over the skin, far behind the stifle and little at the hooves. Where four joints met, leaving one out had crumpled the flank whenever he rested a hind leg. Now the shares settle until three are enough. The skin below the neck goes with the breast for a while, or it would tear when he grazes. The joints and the named places, from the seat to the ring of the halter, stand in [pony.json](../../../assets/life/beasts/pony.json).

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

## His file

`horse.json`, `grey.json` and `brown.json` list the same items. An item has corners, triangles, sections by layer and, if it wants them, a `chart`, a `tint` with other colours, and `"worn": false` for what he does not wear at the start. A section may name a chart of its own. A review puts things on him with `{ "tack": [0, ["halter", "lead"]] }`, and `{ "beast": [0, {}] }` lets him stand still.

A grazing horse looks best with `neck-1` turned by 70°, `neck-2` by 4°, `neck-3` by -10° and `head` by -36° about X, with `neck-1` moved 45 mm forwards and 20 mm down, the trunk 30 mm down and turned by 4.5°, and the hooves planted again. His lips are then 2 cm above the ground.

## What was checked

Pictures were taken in the living village by day and in low sun, standing, grazing, with the head at the flank and in two moments of a canter, with and without his things. The Vulkan validation layer reported nothing.

On an RTX 5080 at 2560 × 1440 he costs about 1.35 ms when he fills the picture, 1.2 ms of it for tracing, and his things add a little more. Three horses in three coats share one set of maps. One horse with all his things takes about 200 MiB on the card.

## Not good yet

- When he grazes, the skin crumples a little where the neck meets the breast, and the throat looks too full.
- When a hind leg goes far back, the hair of the tail passes through the thigh. The mane can dip into the neck.
- He has no teeth and no tongue, and his mouth stays shut.
- The two halves of his face mirror each other to the hair.
- The lead and the reins follow their joints. They do not swing, and the short lead reaches the ground when he grazes.
