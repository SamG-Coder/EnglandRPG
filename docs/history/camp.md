# The street outside Valladolid

[The story](../story/README.md) · [The setting](setting.md) · [Things of the story](story-things.md) · [How the scene is made](../../tools/camp/camp.py)

In the last days of July 1367 twenty archers from the Yorkshire Wolds lie in a village near Valladolid and wait for their wages. One street of it is in the game, some 80 m long, in the evening and at dawn. **E** is evidence, **R** a reconstruction from it, **C** our own invention, **Hold** what somebody who knows should look at. The numbers in brackets name the sources at the end, looked at on 31 December 2026.

No village is meant by name, and none of that time is known house by house. What stands here follows the houses of earth that this country built until a century ago. That they looked much the same in 1367 is **R**, and nobody has shown it.

## Why they are there

- **E** After the victory at Nájera the prince of Wales went to Valladolid and waited there for the money that King Pedro owed him, in very hot weather and in vain (1). Froissart has the army lie at Valladolid and round it (2).
- **E** Many fell ill, and chroniclers wrote that few came home (3). The king of Majorca was too ill to ride and was left behind at Valladolid (2).
- **E** In August what was left of the army went home over the pass of Roncesvalles, and early in September it was at Bordeaux (3).
- **R** So large an army cannot live in one town, and its companies lay in the villages round it, on straw, in yards and in the street. **C** That this company lies in this street, and every bed in it.
- **C** The clerk, his ten shillings and his cloth on four poles come from [the story](../story/scenes.md).

## Houses

| What | Known | In the game |
|---|---|---|
| Walls | **E** Rammed earth between boards, in lifts of 80 to 90 cm, for yard walls and thick lower walls, and bricks of mud dried in the sun for the rest. House walls are 45 to 60 cm thick. Good building wood and stone are rare there (4) | Both. Houses of mud brick, yard walls of rammed earth 48 to 52 cm thick, in lifts of 85 cm. **C** Bricks of 38 by 12.7 cm with their joints |
| Coat | **E** *Trullado*, a coat of mud and chopped straw, on both kinds of wall, so that one cannot tell them apart. It has to be made new every few years (4) | The same, and it has fallen where rain splashes, at corners and under the eaves. There the bricks are seen. **R** Four houses have had a thin coat of lime, and the mud comes through |
| Foot | **R** A foot of field stones keeps the damp out | 24 to 44 cm high |
| Roof | **E** Two slopes, over one floor or two (4). **E** The potters of Valladolid made roof tiles too, perhaps from the beginning of the 13th century (5), and discs cut from tiles were found with their pots of the 13th to 15th century (6) | **R** Curved tiles in mud, one that carries the water and one that covers the gap, on round poles that stand out at the eaves. **Hold** Poor houses in villages may well have had straw. **C** The pitch of 23 degrees |
| Plan | **E** The house stands at the street. Behind it is a yard with stables and straw, with a wall and large wooden gates to the street. Houses stand as they came, without order (4) | Eleven houses of one floor, the last one with a loft, and twelve walls. None of them can be entered. **C** A lane goes out to the fields in the west, and through it the low sun falls on the street on summer evenings |
| Doors and windows | **R** Few and small, for the heat and the cold are great | Boards on ledges, two leaves in a gate, sticks in the windows. **C** All sizes |
| Well | **E** Water came from wells, for the rivers there run dry (4) | A curb of stone with a windlass, the same as in York. **Hold** Its form in that country |

There is no dovecote. They are the sign of that country today, but most of them were built from the end of the 18th century on (4).

## Land and plants

- **E** Woods on the high plains round Valladolid were of holm oak and other oaks, with stone pine on sand. Wood, firewood and charcoal of holm oak came from the hills of Torozos. In the 15th century the oak woods went back and the pines stayed (7, 8).
- **R** So holm oaks stand alone in the fields, one stone pine and some almonds in the yards, elms and white poplars where there is water below. **Hold** the almonds and the poplars.
- **R** In the last week of July all corn is cut there. The fields are stubble and fallow, and all grass is dead. Only mallow is still green at the foot of the walls. **C** where it stands.
- **R** Pale dust from clay and sand in the street, trodden by feet and hooves. It has not rained since they came. That is what the story says, and it is likely.
- **R** Flat-topped hills far off are what the rivers have left of the high plain.

## The archers

- **C** Ten of them have names of the kind that people on the Wolds had. Two have the flux and lie on their straw, one looks after the pot, the others sit by the fire, watch the bout or wait for their pay, and pack in the morning ([people.py](../../tools/camp/people.py)).
- **R** Each has a blanket, a bundle and his bow in a bag, for a string and a stave must stay dry. Arrows go in bags of linen. **C** All of these forms, the crutches, the cloaks on pegs, the washing by the well and the pot over the fire.
- **C** Pence in piles of ten on the clerk's table.
- No horses are seen, though the army had many. The story has only people here.

No photograph was copied. Pictures of today's villages of the Tierra de Campos were only looked at for how walls of earth wear away.

## The scene

```
node tools/way/trees.mjs TREEGEN out/camp/trees tools/camp/trees.json
python tools/camp/camp.py out/camp/camp out/holding/village
python tools/camp/people.py out/camp/camp/camp.json
EnglandRPG.exe CAST.json --pack-crowd
```

It takes about three minutes, has 8.6 million triangles and 327 MiB of maps, and can be walked from x -24 to 40 and from y -52 to 56 metres. [plain.py](../../tools/camp/plain.py) has the land, [adobe.py](../../tools/camp/adobe.py) walls, roofs and wood, [quarters.py](../../tools/camp/quarters.py) what the archers have, [drape.py](../../tools/camp/drape.py) lets the linen and the cloaks hang by their own weight, and [camp.py](../../tools/camp/camp.py) says where everything stands. `spots.json` beside the scene lists the places of the story and all seats.

## Sources

1. *Dictionary of National Biography*, vol. 17, Edward the Black Prince, from a search summary of [the scanned page](https://kwx.liehendr.com/content/wikisource_en_all_maxi_2022-09/A/Page%3ADictionary_of_National_Biography_volume_17.djvu/104).
2. Froissart, translated by T. Johnes, 1848, i, pp. 376–379. Used by [the story](../story/README.md) before, and seen again as the summary of [a search](https://archive.org/download/chroniclesofengl01froiiala/chroniclesofengl01froiiala.pdf).
3. [Edward the Black Prince](https://worldhistory.org/Edward_the_Black_Prince) and [on his illness](https://phys.org/news/2022-12-chronic-dysentery-killer-edward-black.pdf), from search summaries.
4. J. Cortés Pedrosa, La arquitectura popular como modelo de edificación sostenible. El ejemplo de Tierra de Campos, *Observatorio Medioambiental* 16, 2013, pp. 185–206. [PDF](https://revistas.ucm.es/index.php/OBMD/article/download/43206/40965/64139), read. It describes houses that stand today and gives no year for most of them.
5. [On the potters of Valladolid](https://medievalistas.es/wp-content/uploads/2024/03/05.pdf), from a search summary.
6. [Pots of the 13th to 15th century from a plot in Valladolid](https://uvadoc.uva.es/bitstream/handle/10324/11105/BSAA-1992-58-UnLoteCeramicoEpocaMedievalProcedenteSolarN3.pdf), from a search summary.
7. [On the woods of Torozos and Cerrato](https://uvadoc.uva.es/bitstream/handle/10324/10205/CIUDADES-1998-4-CONSTRUCCIONHIS.pdf) and [a study of the pine and the holm oak](https://uvadoc.uva.es/bitstream/handle/10324/16343/TFG_F_2015_85.pdf), from search summaries.
8. [On Cuéllar in the 14th to 16th century](https://revista-norbahistoria.unex.es/index.php/NRH/article/download/1774/2157/7974), from a search summary.

## Still open

- A dig of a village house of the 14th century in the province: its plan, its roof and its floor.
- Whether lime was put on village houses then, and how a well looked.
- Which villages the companies lay in.
