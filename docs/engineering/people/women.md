# The women

25 December 2026 · [The fitted men](../../../tools/people/README.md) · [Cloth](fabric.md) · [How people walk](../gait.md) · [Who lives in the village](../../../assets/story/residents.json)

The generator makes men only. A woman is made from the export of one man by a single smooth change of space, so bone, muscle, fat and skin that lie on each other in him still lie on each other in her. This page says which numbers steer that change and where they come from. **E** is a measurement or an observation in a source, **R** follows from one, **C** is a choice, and *estimate* is a number for which no source was found. The first woman is Ellen, 26, daughter of Richard at the east row.

## She is always dressed

[woman.py](../../../tools/people/woman.py) leaves the skin of the trunk out of her file, from below the neck to the knee, and [cover.py](../../../tools/people/cover.py) puts a smooth linen cloth in its place. No file of hers holds a naked body, and there is nothing below the cloth that a bug or a changed garment could show. `exterior.py` refuses a cover that does not reach from the neck to the knee. Every woman in the table is 20 or older.

## Height

| | Women | Men | |
|---|---:|---:|---|
| England, late Middle Ages | 159 cm | 171 cm | E, summary of [Arce 2007](https://etheses.durham.ac.uk/id/eprint/2595) only |
| York, St Helen on the Walls | 157.5 cm | 168.9 cm | E, quoted at second hand |
| London after the plague, thigh bone | 422 mm | 455 mm | E, [PMC9787904](https://pmc.ncbi.nlm.nih.gov/articles/PMC9787904) |
| Ellen | 163 cm | | C, tall for her time but within it |

No height for the women of Wharram was found. Simon Mays, who studied about 120 sets of bones from there, called them "much more muscular and bigger boned than their city counterparts" in a press report of 2009. Ellen therefore has working arms and calves.

## Bones, muscle and fat

The ratios come from the American army survey of 2012 ([ANSUR II](https://archive.org/details/DTIC_ADA611869)), women against men. Its people weigh more than anybody in a village of 1368 did, so her girths follow the ratio and not the centimetres.

| | Women / men | Ellen / her source |
|---|---:|---|
| Breadth over the shoulder joints | 0.88 | joints 36 mm nearer to the middle on each side. 0.82, 416 mm over the arms |
| Girth of neck | 0.83 | 314 mm. 0.77, for his is that of a strong man |
| Upper arm, forearm, wrist | 0.85, 0.85, 0.88 | 0.78, 0.83, 0.88 |
| Hand, length and breadth | 0.94, 0.89 | 0.93 |
| Head, breadth and length | 0.96, 0.95 | 0.915 at the skull, 0.945 |
| Hips, girth | 1.00 | as wide as his on a body 5 % shorter |
| Waist, girth | 0.92 | 682 mm |
| Thigh and calf | 0.99, 0.95 | kept nearly whole |

- **E** At the same height the rib cage is smaller and the lungs hold 10 to 12 % less (Bellemare and others, *Am J Respir Crit Care Med* 168, 2003, p. 305, read in the abstract).
- **E** Women carry 40 % less muscle above the waist and 33 % less below ([Janssen 2000](https://pubmed.ncbi.nlm.nih.gov/10904038), read in the abstract). **R** Arms and shoulders lose more than the legs.
- **E** Fat under the skin is 17 against 12 mm on the belly and 16 against 6 mm on the thigh ([PMC11869708](https://pmc.ncbi.nlm.nih.gov/articles/PMC11869708)). **R** The hollows between muscles and tendons are filled at neck, shoulder, hip and thigh.
- **E** The angle of the elbow differs by about a degree, and one X-ray study found no difference. **C** Hers is that of the men.
- *Estimate*: the shoulders fall 27 mm more beside the neck, for the muscle that fills this corner on her source is small on a woman. The same holds for the depth of the back at each level and the fall of the bust under a smock.

## Face

The change goes through more than a hundred places of the face at once. Women and men of the same height and weight differ by this much ([Zhuang 2010](https://stacks.cdc.gov/view/cdc/187926), table 4):

| | Women | Men |
|---|---:|---:|
| Breadth at the angles of the jaw | 111.6 mm | 119.2 mm |
| Breadth over the cheek bones | 135.5 mm | 141.5 mm |
| Chin to the root of the nose | 112.9 mm | 118.2 mm |
| Breadth of the nose | 31.3 mm | 34.3 mm |
| Length of the nose | 48.6 mm | 50.5 mm |
| Breadth of the mouth | 46.5 mm | 48.6 mm |

On Ellen the cheekbones come to 139 mm, the angles of the jaw to between 108 and 117 mm and the mouth to 48 mm. The breadth of her face is set at fifteen levels from the temple to the jaw, each at up to four distances in front of the ear. So the bone has its own numbers, and the skin over it is not pushed for one view.

**E** The forehead stands steeper, 79 against 73 degrees. *Estimate*: how far the ridge of the brow and the larynx go back, in millimetres. Her eyes are 7 % smaller than those of her source, whose iris measures 13 mm. *Estimate*: a real one has about 12. **C** Her own looks: round forehead, clear bridge of the nose, full lips, freckles, grey-blue eyes and dark fair hair. Her forehead, the skin below the eyes, beside the mouth and under the ear are smoothed, for a woman of 26 has no lines there at rest. No living or painted person was used. Her brows are as they grow, thicker towards the nose, and she wears no paint.

**R** She works outside, so [skin.py](../../../tools/people/skin.py) gives her nose, cheeks, ears and chin the red of wind and sun, and freckles of several sizes. An earlier state had left all of that out, and her face looked like wax. DLSS 5 was not the reason: with it switched off she looked the same. It does take the small reflection off her eyes, as it does with the men.

## Hair and clothes

- **E** Unmarried girls could wear their hair uncovered, and plaits are frequent in the thirteenth and fourteenth centuries ([V&A](https://www.vam.ac.uk/blog/museum-life/what-to-wear-when-you-dont-have-a-halo)). **Hold** The same page says that adult women did not show their hair in public, and [a Cadw booklet](https://cadw.gov.wales/sites/default/files/2019-05/Hats.pdf#page=5) says that respectable women covered their hair from the age of twelve. Ellen is unmarried and at home, so she has two plaits and no kerchief. She should have one for the church.
- *Estimate*: about 3 % of her hairs stand out of the combed ones, loose ends are 1 to 5 cm long, and the parting is 1 to 4 mm wide. A tress of a plait is made of nine locks that turn slowly, each hair bends at places of its own, and the hands never pull twice alike. Six turns of woollen thread hold a thin end of 46 mm. [plaits.py](../../../tools/people/plaits.py) has the numbers.
- **E** A smock was a linen T, longer and fuller than a man's shirt. None survives from here ([Cadw, Clothes, p. 5](https://cadw.gov.wales/sites/default/files/2019-05/Clothes.pdf#page=5)).
- **R** The kirtle has long narrow sleeves and ends 9 cm above the ground. **E** The statute of 1363 ([M18](../../history/sources.md)) names russet and undyed blanket as the cloth of ploughmen and shepherds, and shows that people of that rank were seen in better. **C** Hers is the wool of the men's madder cote, a weak red.
- Not made yet: hose, garters, a girdle, kerchief and apron.

A deep neck that starts level beside the slit leaves the cloth there almost no hold, and it shears. Hers climbs from the slit at once, and 8 mm of the smock show all round.

[kirtle.py](../../../tools/people/wardrobe/kirtle.py) drafts smock and kirtle flat and hangs them with the solver of the men's cote. In the game the skirt keeps to the swing of the thighs below her and its hem trails.

## Walk

| At a pace they choose | Women | Men | |
|---|---:|---:|---|
| Speed | 1.14 m/s | 1.15 m/s | E, [PMC7522423](https://pmc.ncbi.nlm.nih.gov/articles/PMC7522423) |
| Length of a step | 0.60 m | 0.63 m | E, the same |
| Steps a minute | 114 | 109 | E, the same |
| Hips tip to the side, whole range | 9.4° | 7.4° | E, Smith, Lelas and Kerrigan, *J Womens Health Gend Based Med* 11, 2002, read in the abstract |

**R** Ellen takes 4.9 % more steps than a man at the same speed, and her hips tip 1.3 times as far. A second study has 4.6 against 3.4 degrees, which is the same ratio. The turn of the hips does not differ in a way that the studies could prove, so it stays. Nothing else was added.
