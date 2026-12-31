# The things that the story needs

[The story](../story/README.md) · [Tools](tools.md) · [Books and tallies](books-and-tallies.md) · [Rooms](rooms.md) · [Sheaves, a flail and the sacks](../engineering/holding/farm-tools.md)

Bowls, tally sticks, a pardon under the great seal, seals over the edge of a door, wool, a table for a court and what two archers have with them. **E** is evidence, **R** a reconstruction from it, **C** our own invention, **Hold** what somebody who knows should look at. The numbers in brackets name the sources at the end, looked at on 31 December 2026, most of them only as the summary of a search. No find was seen and no picture was copied.

## What they rest on

| Thing | Known | In the game |
|---|---|---|
| Bowl | **E** An ash bowl of the late 13th century from St Mary Spital in London is 170 mm wide at the rim and 57 mm high (1). Bowls of ash from York, 12th and early 13th century, are 170 to 180 mm wide with walls of about 7 mm (2). Of the turned vessels from Perth ten could be named, and all were ash (3) | Ash, 171 by 165 mm, 58 mm high. **R** That it has dried to an oval, because it was turned across the grain. **C** Two lines at the rim, the stains and the dents |
| Spoon | **R** Cut from ash with a knife. A wooden spoon from York is in the same lists of finds (2) | **C** Its form, 172 mm long |
| Tally | **E** Squared hazel, cut across and split down its length, so that both halves have the same cuts ([more](books-and-tallies.md#tallies)). One from Milk Street in London, late 13th century, is 13 mm wide and 7 mm deep and has large and small cuts. 53 mm of it are left (4) | **R** 178 mm long, 18 mm wide, the bark left on its back. Wide cuts for shillings and narrow ones for pence. **C** The cord, and that sticks hang from a beam |
| Bundle | **R** The grave collected the rent of thirty houses, and whoever cannot write counts on sticks | **C** Thirty of them on one cord |
| Knife | | **C** A handle of horn, a blade of 86 mm |
| Pardon | **E** Soldiers were pardoned for their service, by letters patent. Some 38,000 pardons left the chancery in that century (5). One of 19 June 1353 is 301 mm wide and 138 mm high, and a piece of the great seal still hangs from it (6) | 300 mm wide and 152 mm high, with its foot folded up. **C** The somewhat greater height, for its long text |
| Its words | **R** The usual form: the greeting, what he is pardoned for, the king's firm peace, "so that he stand to right in our court", witness and date. After the peace of 1360 the king called himself king of England, lord of Ireland and Aquitaine, from memory | Written with a pen in a hand of the time, shortened as they shortened, 2.5 mm high, so that it is seen as writing and cannot be read from where people stand. **C** Stephen's name in it and the day |
| Great seal | **E** One of 1373 is 113 mm wide (8). On a patent of 1330 to 1334 it is of natural wax on a doubled tag of parchment (9), and other letters have it in green wax on cords of silk (10). After 1360 green wax is known as well (7) | 119 mm with its rim, of natural wax, on a doubled tag through a slit in the fold. **R** The king on his throne under a canopy, a shield on either side, his name and titles round the edge. Drawn anew after the general form, with fewer figures than the real one. **Hold** Which wax a pardon of 1367 had |
| List | | **C** A narrow strip of parchment with what lies in the barn. Two clerks each have their own, and both leave out the sixteen sacks |
| Seals on the door | **R** Goods in dispute were put under seal. No account of how it was done on a barn was found | **C** A strip of parchment over the gap, wax in the middle and on both ends. Red with a round seal for the king's clerk, green with a pointed one for the archbishop's man, as men of the Church often had them. **Hold** |
| Fleece | **E** Henry Best's fleeces of 1641 were wound up and tied when they were shorn ([Best](tools.md#sources)). **R** The same in 1368. A pound to a pound and a half each, from memory | 0.35 m long and 0.25 m thick, tied with a rope of its own wool |
| Sack of wool | **R** Canvas, trodden full and sewn at both ends. One man carries it | **C** 1.08 m long with its ears. The sack of the wool trade, 364 pounds, is nine or ten times as heavy |
| Sacks of corn | As [before](../engineering/holding/farm-tools.md) | Three more of them, higher, lower and leaning, so that sixteen in a row do not look alike |
| Stool | **R** Folding chairs with crossed legs belong to people of rank who travel. The museum's own words for one with a leather seat are the model for how it is put together: two pairs of legs, each joined near the ground, and a bar on each side for the leather (11) | **C** Ash, 0.46 m high |
| Table | **E** The Exchequer has its name from a checked cloth on which sums were laid out with counters (12) | **R** A steward does the same with a small one: boards on two trestles, a dark and light cloth, counters of latten 23 mm wide in lines for units, scores and hundreds. **C** Its size of 1.10 by 0.66 m, the inkhorn and the two quills |
| Purse | **R** A drawn leather bag. Ten shillings are 120 silver pence and weigh about 140 g | **C** 0.21 m long with its cord |
| Bottle | **E** Leather bottles for drink on a journey were found in London, one of the late 14th century (13). A later one is 190 mm high, 108 mm wide and 96 mm deep (14) | 0.24 m high with its stopper, 0.13 m wide, two pieces of hide sewn at the sides. **C** The loops and the strap. **Hold** A gourd would be as likely in Castile |
| Shoe | **E** Shoes of the time were sewn inside out and turned. Those with a latchet at the side are mostly of men's sizes, and pointed toes came into fashion late in the century (15) | 0.28 m long, up to the ankle, a latchet over the foot tied with a thong, a short point |
| Wooden swords | **E** Vegetius, whom the Middle Ages read, lets recruits strike at a post with wooden clubs of twice the weight of a sword (16). For the tournament at Windsor Park in 1278 the king bought swords of whalebone and parchment, silvered over (17). The city of London forbade schools that taught fencing with the buckler (18), so there was teaching. **R** That men in a village learned with wood. None of the 14th century was found, and the fencing book from Germany of about 1320 shows swords and says nothing of wood (from memory) | **C** Ash, as long as the sword that he carries, with a cross-piece pushed over the grip, and nicks in both edges |

## The models

Six scripts in [`tools/blender`](../../tools/blender) write them, and [`objects.json`](../../assets/life/objects.json) lists them. The heading of each script says where the origin lies and which way a thing looks.

| Script | Things | Triangles | At once |
|---|---|---|---:|
| [bowls.py](../../tools/blender/bowls.py) | `bowl`, `bowl-spoon` | 22,848 and 25,584 | 4 and 4 |
| [tallies.py](../../tools/blender/tallies.py) | `tally`, `tally-hung` to `tally-hung-4`, `tally-bundle`, `tally-knife` | 1,708, about 3,200, 48,336 and 1,060 | 3, 2 of each, 2 and 1 |
| [writs.py](../../tools/blender/writs.py) | `sheet`, `sheet-roll`, `list`, `seal-king`, `seal-church` | 40,920, 30,696, 4,280 and 10,768 each | 1, 1, 2, 1, 1 |
| [raw_wool.py](../../tools/blender/raw_wool.py) | `fleece`, `wool-sack` | 86,408 and 42,244 | 4 and 2 |
| [court.py](../../tools/blender/court.py) | `folding-stool`, `court-table` | 17,464 and 80,368 | 2 and 1 |
| [camp_kit.py](../../tools/blender/camp_kit.py) | `purse`, `water-bottle`, `shoe`, `practice-blade` | 17,724, 21,140, 18,640 and 6,968 | 2, 2, 1, 2 |
| [barn_leaves.py](../../tools/blender/barn_leaves.py) | `barn-leaf-1` to `barn-leaf-4` | 33,852 and 30,916 | 1 of each |
| [sack.py](../../tools/blender/sack.py) | `sack`, `sack-2`, `sack-3`, `sack-4` | 25,144 each | 4 of each |

The leaves of the tithe barn are those that the village had, taken out of it so that a day of the story can shut them. The land file of the village names the old ones under `gone`, and they go out of sight. Until a scene shuts them they stand open.

Two charts are new: one of 1024 × 512 texels for parchment, writing and wax, and one of 512 × 256 for the turned ash. All the rest lies on the charts of the farm tools, the sacks and the spun wool, which the game keeps only once.

## Sources

1. [Bowl from St Mary Spital, London Museum](https://www.londonmuseum.org.uk/collections/v/object-297361/bowl/).
2. [Bowls](https://mondes-normands.caen.fr/angleterre/archeo/Angleterre/wood/bowl2.htm) and a [spoon](https://mondes-normands.caen.fr/angleterre/archeo/Angleterre/wood/spoon.htm) from 16–22 Coppergate in York.
3. A. Curteis, C. Morris and N. Bogdan, The worked wood, in *Perth High Street Archaeological Excavation*, fascicule 2. [PDF](https://www.tafac.org.uk/wp-content/uploads/2023/09/PHSE-Fasc-2_p221-316.workedwood.pdf).
4. [Tally from Milk Street, London Museum](https://www.londonmuseum.org.uk/collections/v/object-71971/tally-stick/).
5. H. Lacey, [*The Politics of Mercy: the Use of the Royal Pardon in Fourteenth-Century England*](https://etheses.whiterose.ac.uk/10964), thesis, York 2005.
6. [Pardon for Thomas and Nicholas de Knyveton, British Library, Wolley Ch vi.31](https://searcharchives.bl.uk/catalog/040-001618114), read.
7. [Piece of the great seal used after 1360, British Library](https://searcharchives.bl.uk/catalog/040-002208158).
8. [Patent of 7 July 1373 with its seal, a sale at Spink](https://spink.com/lot/26066001161), read. It hangs on cords of green and gold.
9. [Eton College, ECR 47/112](https://catalogue.etoncollege.com/ecr-47-112).
10. [Eton College, ECR 39/18](https://catalogue.etoncollege.com/ecr-39-18).
11. [Folding stool, Victoria and Albert Museum](https://collections.vam.ac.uk/item/O380050/folding-stool-unknown). Its date was not found, so it is no evidence for ours.
12. Richard fitz Nigel, *Dialogue of the Exchequer*, about 1179. From memory.
13. [Leather costrel, London Museum](https://www.londonmuseum.org.uk/collections/v/object-309508/leather-costrel/).
14. [Leather costrel, late 15th or early 16th century, London Museum](https://www.londonmuseum.org.uk/collections/v/object-33841/costrel/).
15. F. Grew and M. de Neergaard, *Shoes and Pattens*, 1988, through [a study of turned shoes](https://www.oocities.org/wolfram_von_taus/Research/Research_Turn-shoes.htm) and [the museum's list](https://collections.museumoflondon.org.uk/online/group/20518.html).
16. Vegetius, *Epitoma rei militaris* [I, 11](https://www.thelatinlibrary.com/vegetius1.html), read.
17. R. C. Clephan, [*The Tournament: its Periods and Phases*](https://www.gutenberg.org/ebooks/64928), London 1919, p. 19, read. He follows the roll of purchases that S. Lysons printed in *Archaeologia* 17 (1814).
18. [An ordinance in the Liber Custumarum](https://www.arlima.net/the-orb/encyclop/culture/towns/florilegium/community/cmevnt04.html), ed. Riley II, pp. 282–283, read in translation. [Another print](https://firearmslaw.duke.edu/laws/13-edw-i-1285-eng-statutes-for-the-city-of-london) puts it in 1285, the first dates it to the late 13th or early 14th century.
