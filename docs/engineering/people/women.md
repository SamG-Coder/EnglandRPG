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

On Ellen the cheekbones come to 137 mm and the mouth to 48 mm. The breadth of her face is set at fifteen levels from the temple to the chin, each at up to five distances in front of the ear. So the bone has its own numbers, and the skin over it is not pushed for one view. **R** It is widest at the cheekbones and runs in from there in one line: 0.95 of that breadth 25 mm lower, 0.83 beside the mouth and 0.6 beside the chin. An earlier state let the sides of the head sink with the falling shoulders, by up to 25 mm. Ears and cheeks hung too low, and every woman had the broad jaw of a man.

**E** The forehead stands steeper, 79 against 73 degrees. *Estimate*: how far the ridge of the brow and the larynx go back, in millimetres. Her eyes are 7 % smaller than those of her source, whose iris measures 13 mm. *Estimate*: a real one has about 12. **C** Her own looks: round forehead, clear bridge of the nose, full lips, freckles, grey-blue eyes and dark fair hair. Her forehead, the skin below the eyes, beside the mouth and under the ear are smoothed, for a woman of 26 has no lines there at rest. No living or painted person was used. Her brows are as they grow, thicker towards the nose, and she wears no paint.

The red of cheeks and nose, veins and a few freckles come from [skin.py](../../../tools/people/skin.py). An earlier state had left all of that out, and her face looked like wax. DLSS 5 was not the reason: with it switched off she looked the same. It does take the small reflection off her eyes, as it does with the men.

### Measured against living faces

On 31 December 2026 the owner found the chins wrong and asked for data, depth and a heat map. Every new head goes through these two tools before anybody looks at it with skin on:

- [anthropometry.py](../../../tools/people/anthropometry.py) finds the landmarks that anatomists use on a head and prints each length and angle beside the published mean, with how many spreads it is off. Beyond 2 is a fault, between 1 and 2 only on purpose.
- [compare.py](../../../tools/people/compare.py) draws a head without skin and light from the front, both three quarters, both profiles, below and above: `depth` with a line for every 4 mm, `heat` with how far each place lies before or behind the measured average, up to 6 mm.

| Millimetres or degrees, mean and one spread | Women | Men | Source |
|---|---:|---:|---|
| Nose to lips (sn-sto) | 20.4 (±2.5) | 22.5 (±2.5) | 3D norms |
| Lips to hollow (sto-sl) | 17.6 (±2.2) | 19.1 (±2.8) | 3D norms |
| Lips to under the chin (sto-me) | 46.1 (±4.2) | 50.5 (±4.6) | follows from the others |
| Nose to under the chin (sn-me) | 66.4 (±4.8) | 73.0 (±5.2) | 3D norms |
| Root to base of the nose (n-sn) | 48.6 (±3.7) | 52.3 (±4.0) | Survey |
| Root of the nose to under the chin (n-me) | 113.0 (±5.8) | 122.6 (±6.9) | Survey |
| Lower third of the face (sn-me of n-me) | 0.58 (±0.02) | 0.58 (±0.02) | follows from the others |
| Breadth of the mouth (ch-ch) | 47.9 (±3.4) | 50.7 (±3.8) | 3D norms |
| Breadth of the nose (al-al) | 32.5 (±2.3) | 36.1 (±2.5) | 3D norms |
| How far the nose stands out (prn-sn) | 19.8 (±2.7) | 21.1 (±2.7) | Survey, all |
| Angle at the root of the nose (g-n-prn) | 143.6 (±6.4) | 141.0 (±9.0) | 3D norms |
| Angle under the nose (prn-sn-ls) | 102.8 (±14.0) | 108.2 (±13.2) | 3D norms |
| Angle of the profile with the nose (n-prn-pg) | 132.1 (±4.1) | 132.8 (±4.7) | 3D norms |
| Breadth at the cheekbones (zy-zy) | 133.8 (±6.2) | 142.9 (±6.7) | Survey |
| Breadth at the corners of the jaw (go-go) | 108.5 (±8.2) | 119.9 (±10.0) | Survey |
| Jaw of cheekbones (go-go of zy-zy) | 0.81 (±0.05) | 0.84 (±0.05) | follows from the others |
| Angle in the hollow (li-sl-pg) | 128.8 (±13.4) | 129.2 (±11.6) | 3D norms |
| Angle of the profile (n-sn-pg) | 164.7 (±4.3) | 165.7 (±4.9) | 3D norms |
| Upper lip behind the line nose-chin | 4.6 (±2.5) | 6.0 (±1.9) | 3D norms |
| Lower lip behind the line nose-chin | 2.3 (±2.3) | 4.0 (±2.0) | 3D norms |
| Pad to under the chin (pg-me) | 12.1 (±3.0) | 12.9 (±3.2) | Spain |
| Between the pupils | 61.2 (±3.1) | 64.0 (±3.4) | Survey |

- **3D norms**: 535 Caucasian men and women of the 3D Facial Norms database, in [doi 10.1055/s-0040-1712071](https://www.thieme-connect.com/products/ejournals/html/10.1055/s-0040-1712071), tables 4 and 5.
- **Survey**: 3997 workers measured with calipers, here the White ones of all ages, [Anthrotech report to NIOSH, 2004](https://nap.nationalacademies.org/resource/11815/Anthrotech_report.pdf). **Survey, all**: everybody in it, [Zhuang and Bradtmiller 2005](https://doi.org/10.1080/15459620500324727), table VI.
- **Spain**: 50 women and 50 men of about 22, [PMC6714104](https://pmc.ncbi.nlm.nih.gov/articles/PMC6714104/), table 2.
- Where calipers and pictures in space differ, the tool uses what it can measure in the same way. The breadth of the jaw is the greatest of the skin there, as with calipers. In the 3D norms the corner of the jaw is a point on its lower edge, and women have 96.9 mm.
- **Not found**: the breadth of the soft chin. That of the bone between its tubercles is 23.2 mm in 216 women and 28.2 mm in 203 men ([PMC7345472](https://pmc.ncbi.nlm.nih.gov/articles/PMC7345472/)), so her chin is as much narrower. The angle between chin and neck: papers give 84 to 119 degrees by posture and landmark, so nothing is held against it. How far the eye lies behind the brow.

What the tools showed on the eighteen women of York:

| | Women before | Men | Cause |
|---|---:|---:|---|
| Angle at the root of the nose | 164°, 3.1 spreads too flat | 0.3 spreads | makehuman.py had pushed the head 8.3 mm back from the eyes and the brow 4.4 mm more. So the forehead sloped back, the nose ran into it without a dip, and the eyes stood out |
| Forehead, chin | 4 to 7 mm behind the average | | the same |
| Lips to under the chin | 1.7 spreads short | 0.7 | the chin of the other mesh ends in a shelf |
| Sides of the face from ear to jaw | up to 11 mm too far out | | the same |

So [average.py](../../../tools/people/average.py) makes one average head. It is the average of all casts, with their forehead back where it belongs, and with a quarter of the 16 different undamaged heads of the generator in it. These are men, and with more of them the women looked like men from the front, though every measure was right. The landmarks are brought to the means of the table. *Estimate*: the ridge of the nose between its root and its tip is straight. Each woman is this average and what is her own: how her cast differs from the mean of all casts, by at most 4 mm. At the end every measure of hers that is still farther than 1.3 spreads from the mean comes back to that, and her lips to 0.6. The lids, the lips, the wings of the nose and all else that is fine stay as they are.

A wimple is held 7 mm below her chin, however low that lies. Before, the line was fixed, ran across a long chin, and the cloth got tangled. linen.py measures how much of the cloth is bent back on itself and tries again a little lower until it lies well.

## Skin

**C** The owner's decision of 25 December: skin goes by rank and work. Women are at home and in the house for most of the day, so they are fair, and only those who stand in the market or come from the country are reddened by sun and wind. None is tanned. The two tones stand in [complexion.py](../../../tools/people/complexion.py).

The men of the generator each have a skin of their own, and some are brown. [fair.py](../../../tools/people/fair.py) brings the broad colour of face, neck, chest, arms and hands to the tone place by place, so that the face never stands on the neck like a mask. Brows, folds and pores stay, the lips get a soft red, and `marks` in the table says how many freckles and blotches are left. The tool prints the result as CIELAB and as typology angle:

| | Tone | Face | Neck |
|---|---|---:|---:|
| maid, wife, widow, Ellen | pale | 45 to 48° | 50° |
| matron | weathered | 41 to 42° | 45° |

*Estimate*: how much redder a cheek, a nose and a hand are than the brow.

Each woman has an iris of her own colour from the table: grey-blue, green, hazel or brown.

## Hair and clothes

- **E** Unmarried girls could wear their hair uncovered, and plaits are frequent in the thirteenth and fourteenth centuries ([V&A](https://www.vam.ac.uk/blog/museum-life/what-to-wear-when-you-dont-have-a-halo)). **Hold** The same page says that adult women did not show their hair in public, and [a Cadw booklet](https://cadw.gov.wales/sites/default/files/2019-05/Hats.pdf#page=5) says that respectable women covered their hair from the age of twelve. Ellen is unmarried and at home, so she has two plaits and no kerchief. She should have one for the church.
- *Estimate*: about 3 % of her hairs stand out of the combed ones, loose ends are 1 to 5 cm long, and the parting is 1 to 4 mm wide. A tress of a plait is made of nine locks that turn slowly, each hair bends at places of its own, and the hands never pull twice alike. Six turns of woollen thread hold a thin end of 46 mm. [plaits.py](../../../tools/people/plaits.py) has the numbers.
- **E** A smock was a linen T, longer and fuller than a man's shirt. None survives from here ([Cadw, Clothes, p. 5](https://cadw.gov.wales/sites/default/files/2019-05/Clothes.pdf#page=5)).
- **R** The kirtle has long narrow sleeves and ends 9 cm above the ground. **E** The statute of 1363 ([M18](../../history/sources.md)) names russet and undyed blanket as the cloth of ploughmen and shepherds, and shows that people of that rank were seen in better. **C** Hers is the wool of the men's madder cote, a weak red.
- Not made yet: hose and garters.

A deep neck that starts level beside the slit leaves the cloth there almost no hold, and it shears. Hers climbs from the slit at once, and 8 mm of the smock show all round.

[kirtle.py](../../../tools/people/wardrobe/kirtle.py) drafts smock and kirtle flat and hangs them with the solver of the men's cote. In the game the skirt keeps to the swing of the thighs below her and its hem trails.

## Women of York

The city needs women whom nobody has seen in the village. Eight more stand in the table of [woman.py](../../../tools/people/woman.py), each with a body of her own. **C** All of them, and *estimate* for every number that sets them apart from Ellen.

| | Age | Stature | Made from | What differs |
|---|---:|---:|---|---|
| maid | 21 | 1.62 m | the man of Ellen | slender, light brown hair |
| wife | 36 | 1.66 m | seed 320029 | fuller at waist and hips, brown hair |
| matron | 50 | 1.64 m | seed 23752, who is also Edmund | stout, lines, thicker arms and neck |
| widow | 64 | 1.61 m | seed 187175 | thin arms, grey hair |
| lass | 24 | 1.70 m | seed 320029 | slender and tall, red hair, freckles |
| goodwife | 33 | 1.55 m | the man of Ellen | small and sturdy, dark hair, brown eyes |
| alewife | 46 | 1.68 m | seed 187175 | tall and strong, greying hair |
| crone | 71 | 1.54 m | seed 23752 | small and thin, white hair |

From the age of 30 on `skin.py` presses the folds of the years into a face. On a woman they come later: hardly any at 36, clear ones at 64, and only a third of them between the brows, or she would scowl. `calm` says how much of the lines of her source is smoothed away. The kirtle grows with the girth of its wearer at chest, waist and hips, and Ellen keeps hers.

The pose of the men tells an arm from a hip by how far out it lies, so there is a limit to the breadth of her hips. Weight goes to the front and the back instead, and a source has to have a clear gap beside his own hips. Of the men at hand those with the seeds 320029, 322055, 187175 and 23752 have one. The others, broader at the hip, do not. `cover.py` stops when a hip was taken for an arm.

[townswomen.py](../../../tools/people/townswomen.py) makes twenty people from these eight, 21 to 71 years old, and says what each can be in York. Each body has two sets of clothes. The oldest has a bent back. The two of the crone wait for a fitting of their own. All trades that women have in `york-people.json` are covered, and each woman there gets a body of about her age.

### Their heads

The generator knows men only. Heads that were stretched from those of men, or mixed from them, looked damaged or male. So their broad shape comes from elsewhere: [MakeHuman](https://github.com/makehumancommunity/makehuman) has adult female shapes, released under CC0, and [makehuman.py](../../../tools/people/makehuman.py) lays the skin of our map over them once. It reads the shapes of grown women only, never those of children, and never the body. [traits.py](../../../tools/people/traits.py) reads one grown man too, for the difference between them.

- [casts.py](../../../tools/people/casts.py) lists ten heads and says how old the skin is, how deep the lines are, the colours, the brows and the lids. Seven more women stand between two of the ten. **C** All of these faces are made up. No living or painted person was used.
- [heads.py](../../../tools/people/heads.py) brings a fitted woman onto one of them, light or full. Her skin goes to the new shape by the map. The neck and the edges of her lids stay, and from the ears backward the head moves as one smooth whole.
- [features.py](../../../tools/people/features.py) brings the lids to rest, closes the corners of the mouth and lays brows and lashes anew. [hairdo.py](../../../tools/people/hairdo.py) brings the hair onto the new head, below the cloth or into two plaits of three tresses. [facepaint.py](../../../tools/people/facepaint.py) paints the face, with the skin of [living.py](../../../tools/people/living.py).
- **C** All of them are fair. Who sells in the market is a little reddened, and nobody is tanned.

On 31 December 2026 the first of these faces were found to look like dolls beside the men. [relief.py](../../../tools/people/relief.py) draws a face as maps of depth, form, cuts and sides, and against the men it showed why:

| What was wrong | Measured | Now |
|---|---|---|
| Her map of the skin was one even colour with rouge, lips and brows on it, and a sheet had left stripes | a third to a half of the unevenness of the men | blotches, blood, freckles and moles at their real breadth in millimetres, for each woman her own, on the same fair tone |
| The mesh of the other head has faces 5 mm wide. Lids, lips and nostrils had no form of their own, and from temple to jaw she was one plate | | only what is broader than 6 mm comes from there. The hollow from the nose round the mouth and the cheek come from an undamaged head of the generator |
| The lids showed the whole iris | up to 11.2 mm open, the men 7.8 to 9.8 | 4.2 mm above the middle of the eye and 5 mm below it, lower on the old. *Estimate* |
| Folds were lines in the map | slope 0.3 to 0.5, a man of 34 has 0.05 to 0.07 | 0.09 to 0.14. The two folds beside the mouth are in the shape, the fine lines half as steep and broader |
| The gap between the lips ran on beyond their red and bent down | about 5 mm | it ends with the red, and the corners lie level |

The bridge of the nose, the ridge of the brow and the jaw are wholly those of the other mesh, for they tell a man from afar. The bridge is 13 to 18 mm broad on most of them, against 16 to 21 on the men, and the jaw 0.78 of the cheekbones on most, against 0.84 to 0.97. A head tilts by one to three degrees as somebody stands. Turn a picture by that before you judge whether a chin is straight.

[anew.py](../../../tools/people/anew.py) gives a finished woman such a face and leaves her body and clothes as they are.

Nobody may seem to be the sister of another. [apart.py](../../../tools/people/apart.py) compares eyes, nose and mouth alone. Between any two of the ten the same places lie at least 2.5 mm apart on average, for most pairs 3 to 5. The corners of every mouth are level to 0.2 mm. The red of the mouth is 40 to 52 mm broad, measured a little inside of its corners.

Her eyes lie some 6 mm deeper than those of the men, and up to 2 mm closer together. The game reads both from the eyeballs, and eyes and lids turn about the middle that it finds. The eyes of the men stay as they were.

A light woman without a cloth over her hair cannot have as many strands as cover a scalp, so it has the colour of her hair.

### What they wear on their heads

- **E** Linen strips went round the crown and from the crown below the chin, and a veil of linen, silk or fine wool was pinned to them. The Luttrell Psalter shows wimples on women of all ranks ([Cadw, Hats, p. 5](https://cadw.gov.wales/sites/default/files/2019-05/Hats.pdf#page=5)).
- **E** Chaucer's Wife of Bath, some twenty years later, goes to church under fine kerchiefs and travels with a wimple and a hat (General Prologue, lines 453 and 470).
- **R** A wimple that goes with a brass of 1310 stayed in use until the end of the reign of Edward III in 1377 ([Wikipedia, Wimple](https://en.wikipedia.org/wiki/Wimple), after Macklin). Here the widow and the wife of the innkeeper have one.
- **R** For work a square is folded over the hair and tied at the nape, with its corner on the collar. **Hold** No page that was read describes the kerchief of a working woman of these years, nor her apron. Look at the women who reap, milk and feed hens in the Luttrell Psalter, f. 163v, 166v and 172v, before calling the cut evidence.
- **C** On the road a hood of wool can go over the kerchief, turned up. `dress.py` allows a woman no other.
- **C** Two fingers of parted hair show at the brow of a maid and of a wife. The plaits are pinned up behind, and the linen stands out over them.

[kerchief.py](../../../tools/people/wardrobe/kerchief.py) lays all three over a full woman. They are not simulated: the upper part follows the head and the lower part the shoulders.

On a light woman [linen.py](../../../tools/people/linen.py) lays them anew with the solver of the coats. A veil is a flat cloth of 744 by 505 mm that is pinned at the brow and the temples and falls from there, a kerchief is held at the nape by its knot, and a wimple goes below the chin first. The cloth lies on the head, falls beside the cheeks and rests on the shoulders, with other folds for each woman. *Estimate*: the weight of the linen, 0.14 kg/m², and the size of the cuts.

In York only maids and girls show their plaits. Wives, widows and older women cover their hair in one of four ways: a kerchief tied at the nape, a short veil, a long one, or a veil over a wimple. The linen has six shades between bleached and as it came from the loom. *Estimate*: who wears which.

What hangs past the jaw follows the shoulder and not the chin ([binding.rs](../../../src/people/binding.rs)). For the men nothing changed.

The gowns of the light women do not know where the legs are, so a stride pushed a shin through the wool. [tuck.py](../../../tools/people/tuck.py) lets shins and boots grow thin above the hem and end there.

## Walk

| At a pace they choose | Women | Men | |
|---|---:|---:|---|
| Speed | 1.14 m/s | 1.15 m/s | E, [PMC7522423](https://pmc.ncbi.nlm.nih.gov/articles/PMC7522423) |
| Length of a step | 0.60 m | 0.63 m | E, the same |
| Steps a minute | 114 | 109 | E, the same |
| Hips tip to the side, whole range | 9.4° | 7.4° | E, Smith, Lelas and Kerrigan, *J Womens Health Gend Based Med* 11, 2002, read in the abstract |

**R** Ellen takes 4.9 % more steps than a man at the same speed, and her hips tip 1.3 times as far. A second study has 4.6 against 3.4 degrees, which is the same ratio. The turn of the hips does not differ in a way that the studies could prove, so it stays. Nothing else was added.
