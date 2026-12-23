# The things of an open forge

In the [living village](../../production/systems.md) the player can work for the smith. He blows the bellows until the iron is hot, and with the long hammer he strikes where the smith points. These are the things of that forge. Scripts write each of them as a model of its own, and [objects.json](../../../assets/life/objects.json) lists them. No other mode of the game loads them.

| Thing | Size | Triangles | At once |
|---|---|---:|---:|
| [Hearth](../../../tools/blender/forge.py) | 0.92 × 0.84 m, the rim at 0.70 m, the wall 1.02 m high | 102,161 | 1 |
| [Bellows](../../../tools/blender/bellows.py) in ten parts | 0.86 m of leather, 0.40 m wide, the handle 1.12 m from the hinge | 52,494 | 2 |
| [Anvil](../../../tools/blender/anvil.py) on its block | Face 0.21 × 0.115 m, 0.715 m above the ground | 29,804 | 1 |
| [Tub](../../../tools/blender/tub.py) with water | 0.46 m wide, 0.42 m high | 33,036 | 1 |
| [Sledgehammer](../../../tools/blender/smith_tools.py) | 0.80 m, 3.5 kg | 13,780 | 1 |
| Hand hammer | 0.33 m, 1.1 kg | 7,428 | 1 |
| Tongs in two parts | 0.50 m | 6,744 | 1 |
| [Iron](../../../tools/blender/iron.py) in nine stages | From a bar of 340 mm to a shoe of 131 × 120 mm | 4,016 to 4,416 | 8, one stage of each |
| [Basket of charcoal](../../../tools/blender/coal_basket.py) | 0.51 × 0.36 m, 0.28 m high | 24,864 | 2 |
| [Roof](../../../tools/blender/shelter.py) on four poles | 3.6 × 2.9 m, 2.33 m free in the south and 2.05 m in the north | 57,404 | 1 |
| [Black ground](../../../tools/blender/forge_litter.py) and what lies on it | 4.3 × 3.5 m | 51,105 | 1 |
| [Bench](../../../tools/blender/forge_bench.py) with a board for shoes | 1.16 × 0.34 m, the planks at 0.72 m, the posts 1.26 m high | 43,680 | 1 |

The heading of each script says where the origin lies, which way the axes look and what the parts are. [smithy.py](../../../tools/blender/smithy.py) holds what several of them share.

## Evidence and interpretation

**E** [W1](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=170) reports a smithy of Middle Saxon date in the South Manor Area. 113 kg of slag led to it (p. 154). It worked iron that came in bars, and nine ends of such bars were found, on average 76 mm long and 5 mm wide ([p. 156](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=172)). There were flakes and small balls of scale and 14.2 kg of the clay that had lined a hearth ([p. 158](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=174)). Of the nails that nobody had used, most lay by the smithy ([p. 161](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=177)). A smith works below a roof and in low light, because he has to see the colour of the flame and of the metal ([p. 157](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=173)). Horseshoes were the work of the common village blacksmith (p. 159). A piece of one was found in the same area. Its nail holes are countersunk, and it is of a kind from before the Conquest ([p. 200](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=216)). Some iron was smelted and worked on a number of sites in the village ([p. 326](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=342)).

**E** Charcoal of alder, ash, birch, hazel and willow has been found at Wharram, and coal from the 13th century on. A smith there would have had a use for it ([pp. 334–335](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=350)).

**R** For the Saxon smithy the book thinks of a hearth as high as a man's waist, of stone or timber and lined with clay, with bellows for hand or foot, an anvil, tools, iron and fuel. Round the mouth of the pipe the clay was renewed perhaps every week (p. 158). Our forge keeps to that. The chalk and the clay are those of the houses. Two bellows stand side by side, so that one blows while the other fills. The anvil is a block without a heel. The shoe has broad branches that narrow towards the heels, seven rectangular nail holes with a wider mouth, and calkins that are turned down.

**C** We have read of no building of a smith of the 14th century at Wharram. Nicholas, his forge, its place beside the woodshed and its light roof are ours. So are all measures, colours, wear and dirt, the bench with its board, and everything between the bar and the shoe. He burns charcoal alone.

**Not seen** The Holkham Bible Picture Book (British Library, Add. MS 47682, f. 31r) is said to show a smith's wife who forges nails at an anvil beside her hearth. The horseshoes of the London Museum, J. Clark's *The Medieval Horse and its Equipment* (1995), I. H. Goodall's essay on the medieval blacksmith (1981) and the report on the forge at Burton Dassett are known to us from descriptions and short extracts only. No medieval picture of a forge was looked at, and no photograph of an old one.

## The hearth

A body of clay goes from the ground over the rim into a shallow bowl. 98 pieces of chalk are set into its sides in five rough courses, and 18 more into the low wall. A piece is a box with leaning faces and corners that are knocked off, rounder or sharper from one to the next. Towards the bellows, where rain and heat have washed out the joints, they stand further out.

One chart holds clay with the net of cracks that it gets when it dries and burns, and broken chalk below it. Both are pale. The colour comes from the place:

- Soot goes up the wall from the mouth of the pipe and gets wider the higher it comes.
- Beside the mouth it was too hot for soot. The clay is grey there, and red round that. The lip of the mouth has turned to black glass.
- Dust has been rubbed into the top and has run down from the rim. In front, where the iron is drawn out, the rim is worn and paler.
- Mud has splashed up from the ground.

The charcoal is laid piece by piece. Almost 900 pieces from 8 to 75 mm fall one after the other onto what lies there already, and 620 crumbs lie between them. Those in the middle are a part of their own with the layer "straw", which the program lets glow.

A basket holds the same charcoal. Its second part is the heap in it, which is closed below its edge as well. The program can show that part alone, tipped out on the hearth.

## Iron, wood and leather

Black iron has a chart with scale, the marks of the hammer and grey metal where it is rubbed clean. The hammers are as heavy as their shape makes them at 7,850 kg in a cubic metre. The anvil stands on a stump with an iron band and is held by spikes that are bent along its foot.

The nine stages of the iron come from one line that is bent more and more, first at the far end and then back towards the tongs. It keeps its hammer marks in the same places. No point of it moves more than 53 mm from one stage to the next.

| What moves | How |
|---|---|
| Upper board of the bellows | About Y through the hinge at z 0.650, from 4° when closed to 24° when open |
| Fold k of eight, from below | About the same axis, by (k + 0.5) / 8 of that angle |
| Halves of the tongs | About Y through the rivet at z 0.240, by the same angle to either side. They hold the iron at z 0.340 |

## The black ground

A thin skin of dust lies on the yard. Between the hearth and the anvil it is solid. Round that it thins out over about a metre. A chart of its own covers this rim: its first row is full of dust, from row to row more holes come into it, and the last row is empty. The yard itself shows through the holes, so its colour and the light on it are always right.

The program treats the alpha of a chart as a hole where the fourth number of a corner's place in the chart is above 0 and at most 1. Leaves are made in that way, and of the models in the list only this rim. Whenever a ray meets a part with holes, the program has to look into its chart to know whether something is there, and such a chart has no smaller copies for the distance. That is why the rim is a part of its own.

1,300 flakes of scale, some 2,650 bits of charcoal and cinder, an old shoe and nine nails lie on the skin. All of it follows the ground at this place and fits nowhere else. The script holds the heights of the yard every 0.25 m, and its net lies on the triangles of the ground. If the yard changes, the heights have to be read again.

## The bench

Six finished shoes can hang on the pegs of its board. They are not in the model. Each is the last stage of the iron, turned about its own Z by −90° and then about Y by the angle in the table, so that the side that lies on the ground looks at the man before the bench. The places are metres from the origin of the bench. The script prints them too.

| Peg | x | y | z | Angle |
|---:|---:|---:|---:|---:|
| 1 | −0.3835 | 0.1417 | 1.1352 | 5.80° |
| 2 | −0.2140 | 0.1417 | 1.1334 | 8.00° |
| 3 | −0.0378 | 0.1417 | 1.1364 | 4.30° |
| 4 | 0.1310 | 0.1417 | 1.1341 | 7.09° |
| 5 | 0.3053 | 0.1417 | 1.1357 | 5.09° |
| 6 | 0.4732 | 0.1417 | 1.1329 | 8.70° |

## Checks and review views

Each script can be run again from the root of the repository. That for the tools of the smith wants a folder.

```powershell
& 'D:\BlenderCLR\install\blender.exe' tools/blender/forge.py fixtures/life/forge.bin
& 'D:\BlenderCLR\install\blender.exe' tools/blender/smith_tools.py fixtures/life
cargo test --release objects
```

The tests read every file of the list, check its numbers and refuse a damaged one. The largest of these files is the hearth with 2,979,303 bytes.

Positions are metres in the world of the village, FOV is the horizontal angle. The hearth stands at −12.75, 29.00 and the anvil at −11.00, 29.00. For the last view the bench stood at −11.85, 30.50, under the edge of the roof behind the tub. [A list](../../../src/viewer/living/review.rs) puts the things in their places. We looked at them early and later in the morning and at dusk, with the fire burning and drawn as the player sees them.

| View | Eye | Aim | FOV |
|---|---|---|---:|
| From the lane | −6.40, 26.60, 2.10 | −12.20, 29.00, 1.35 | 66° |
| Hearth and coals | −11.75, 30.25, 1.95 | −12.75, 29.00, 1.05 | 50° |
| Hearth from the south | −11.90, 27.50, 1.95 | −12.50, 28.80, 0.90 | 58° |
| Its stones from close by | −11.75, 29.95, 1.35 | −12.40, 29.30, 0.95 | 60° |
| Its wall and the mouth of the pipe | −12.30, 30.10, 1.90 | −12.95, 29.20, 1.30 | 56° |
| At the bellows | −14.55, 28.95, 2.06 | −12.80, 29.00, 1.00 | 60° |
| Anvil from close by | −11.42, 28.74, 1.52 | −11.02, 29.00, 1.12 | 60° |
| Ground and anvil | −9.30, 30.60, 2.06 | −10.70, 29.30, 0.50 | 74° |
| Bench | −11.35, 29.10, 2.06 | −11.88, 30.55, 1.32 | 60° |

## What is rough

- Where the low sun of the morning just touches the corner of the hearth, small flat patches still show below the rim.
- The water in the tub is still and dark, and one does not see the bottom through it.
- Flakes of scale have an upper side only, and the backs of stones and charcoal that nobody sees are left out.
- What the things cost on the graphics card has not been measured.
