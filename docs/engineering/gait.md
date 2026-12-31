# How people walk and run

The owner found the walk and the run artificial on 24 December 2026. The old stride was then measured beside the angles of people who walk, and it was a stride of bent knees and small quick steps. He gathered his whole walking speed in less than a tenth of a second. This page holds the numbers that the new stride follows and how to check them. The code is in `src/people/locomotion/curves.rs` (feet and hips), `contacts.rs` (when a boot stands and goes), `src/people/life.rs` (trunk and arms) and `src/viewer/input.rs` (how he gathers speed).

## What the numbers rest on

| Label | What | From |
|---|---|---|
| Read | People choose about 1.1 to 1.65 m/s. Walking costs least per metre at about 1.23 m/s, and 1.4 m/s is used for planning. | [Preferred walking speed](https://en.wikipedia.org/wiki/Preferred_walking_speed) |
| Read | Running: the knee bends to about 45° while the leg carries him, the trunk leans about 7° forward, the hip stretches about 10° back, the toes point 5 to 10° out. About 180 steps a minute is the usual advice. | [Souza 2015](https://pmc.ncbi.nlm.nih.gov/articles/PMC4714754) |
| General knowledge | The angles below. They are the shapes that every textbook on gait shows, written down from memory. The sites with the original tables refuse automatic reading, so no single value here was checked at its source. | Not cited |
| Chosen | How quickly he starts, brakes and turns. A game has to answer the hand sooner than a body would. | Tried in the game |

Nothing here is measured on a man of 1368. Boots with thin turned soles on turf may well have made people set the foot down flatter. There is no evidence for it here, so he walks like people today.

## The angles

Share of a stride from the moment that the right heel comes down, in per cent, and the angle in degrees. The thigh counts from the upright, forward is plus. A sole with the toes up is plus.

**Walking**

| % | 0 | 10 | 20 | 30 | 40 | 50 | 60 | 70 | 80 | 90 |
|---|---|---|---|---|---|---|---|---|---|---|
| Thigh | 24 | 21 | 12 | 1 | −10 | −20 | −12 | 6 | 20 | 25 |
| Knee | 5 | 18 | 18 | 11 | 6 | 11 | 36 | 61 | 53 | 17 |
| Sole | 19 | 1 | −3 | −3 | −5 | −27 | −65 | −65 | −34 | 9 |

**Running at 4 m/s**

| % | 0 | 10 | 20 | 30 | 40 | 50 | 60 | 70 | 80 | 90 |
|---|---|---|---|---|---|---|---|---|---|---|
| Thigh | 27 | 22 | 1 | −20 | −21 | −4 | 20 | 38 | 45 | 36 |
| Knee | 14 | 37 | 37 | 20 | 36 | 73 | 97 | 90 | 57 | 20 |
| Sole | 19 | 1 | −15 | −55 | −78 | −90 | −85 | −56 | −12 | 20 |

**The rest of him**

| | Walking | Running |
|---|---|---|
| Hips turn | 4 to 5° each way | 5 to 6° |
| Hips tip to the side in the air | 3.5 to 4° | 3.5 to 4° |
| Chest against the hips | 3.5 to 5° | 10 to 12° |
| Lean | 1 to 3° | 5 to 8° |
| Upper arm | 20° back to 10° forward | 50° back to 10° forward |
| Elbow | 10° behind him, 25 to 45° before him | 70 to 90° |
| Hips rise and fall | about 3 cm | about 6 cm |

## How the stride is made

- **Beats.** `Stride::at` gives footfalls a second, how long a boot stands and where it lands, from his speed. 1.43 m/s makes 116 steps a minute of 74 cm, 4 m/s 176 of 137 cm.
- **The boot on the ground.** The heel comes down first with the toes up. The sole meets the ground after a fifth of a beat. Later he rolls onto the ball and at last onto the tip of the toe. A boot that stands never slides.
- **The boot in the air.** Three curves say how far it has gone beside the body, how high the ball is and how far the sole is turned. Together with the hips they decide the knee. The curves were fitted by a small search so that thigh, knee and sole come close to the tables, the leg never runs out, the toe clears the ground and nothing jolts. The boot also measures its own lowest point and keeps that a centimetre above the ground.
- **Which foot goes first.** The one on the side to which he goes or turns, unless the other would then carry him from far behind. A boot that is still in the air when he sets off again leads. If he turns back at a slow walk, the feet change their order.
- **When the leg runs out.** At every moment he reckons how long the standing leg still reaches the ground and how long the other boot stays in the air. If the boot would come too late it comes down faster, up to three times, and the next beat begins with it. At an even pace this never happens.
- **On a bank.** Uphill he steps farther ahead of himself, puts the boot down flat, leans into the slope and pushes himself off until the leg is nearly straight. Downhill he takes shorter and quicker steps, stays upright and gives in the knee that carries him. Whoever does not face the bank yet, because he turns round on it or goes sideways, climbs it with quick short steps. A runner stays longer on each boot. As long as his weight still carries him somewhere at a run he faces there, whatever the keys say, and turns away once he has slowed down.
- **Across a bank and over rough ground** each boot lies on the ground as it is there. In the air it turns from the ground that it left to the one where it will stand, and rises before an edge. What is shorter than a stride does not change the stride.
- **How fast** he goes depends on the slope (`Footing::climbs`): at 27° uphill he keeps 70 per cent of a walk and 45 per cent of a run, and 85 per cent downhill. Whoever fights or hunts him is slowed down in the same way. The shares are chosen.
- **What carries him** ([support.rs](../../src/combat/support.rs)). If a wall stops him while both boots are in the air, they go down with him until they meet the ground. Downhill the ground itself drives him on, so he may be farther ahead of his boots before that counts as a stumble. Where he goes with his hips low, he lifts the point of his sword by as much.
- **On a stair** (`treads`) he takes the steps one by one. The beat follows the length of the steps, and each boot comes down where its ball stands on the step after the one that the other boot is on, and nothing of it on the next (`onto`). His hips go over the slope of the stair and not over its edges. Upstairs the whole foot carries him until the leg below him is almost straight; downstairs that leg gives way until the ball of the other foot is there (`Stair`). He goes at 0.72 m/s up and 0.85 m/s down, at a run at 1.05 and 1.25, and never at more than 3 steps a second, or 4.2 at a run (`Footing::stair`, all chosen). On stairs as steep as a ladder a walk is slower still, about 2.2 steps a second. The balance knows the edge below his sole as well: half a boot on a step carries him, and what hangs over the next one does not.
- **The hips.** Walking they are lowest when both feet stand and highest over one leg. In the flight of a run they rise and fall as anything that is thrown does.
- **Trunk and arms** follow the length of the step and not the speed alone. He leans into a start, back when he brakes and into a curve.
- **Turning.** He turns before he goes. The foot on the side of the turn opens it and comes down already turned. The boot that stands swivels on the ball before he could twist his knee. In a sharp turn he takes quicker and shorter steps. How he turns on the spot, starts, stops and sits down is in [movement.md](movement.md).
- **On guard** all the old numbers stay. The stance of the fight is another movement and was judged on its own.

## What was wrong

| | People | Before | Now |
|---|---|---|---|
| Steps a minute at 1.43 m/s | about 116 | 138 | 116 |
| Knee as the heel comes down | 5° | 30° | 11° |
| Knee at its straightest while he stands on it | 6° | 17° | 11° |
| Sole at the end of the push | 65° | 31° | 66° |
| Thigh at its furthest back | 20° | 14 to 18° | 21° |
| Steps a minute at 4 m/s | 165 to 180 | 200 | 176 |
| Knee, off by, walking | | 15.3° | 3.5° |
| Sole, off by, running | | 28.7° | 3.9° |

Two chronophotographs that Étienne-Jules Marey took in 1883 were laid beside drawings of the new stride and compared by eye, a man [walking](https://commons.wikimedia.org/wiki/File:Gehen_1883.jpg) and one [running](https://commons.wikimedia.org/wiki/File:Laufen_(1)_1883.jpg). No angle was measured on them. The walk shows the same shapes: the leg nearly straight as the heel lands, the heel behind him lifted to the middle of the other shin, the arms bent a little in front. The runner of 1883 is faster than ours. His front leg is straighter as it lands and his fists come up to the chest, ours only to the waist.

## How close it is

Difference from the tables over a whole stride, root of the mean square in degrees, on level ground.

| Speed | Steps a minute | Thigh | Knee | Sole | Toe clears |
|---|---|---|---|---|---|
| 1.25 m/s | 109 | 2.1 | 4.2 | 3.8 | 15 mm |
| 1.43 m/s | 116 | 2.3 | 3.5 | 4.3 | 16 mm |
| 1.6 m/s | 123 | 3.0 | 3.3 | 4.5 | 17 mm |
| 4 m/s | 176 | 2.8 | 6.5 | 3.9 | 35 mm |

### Slopes

One paper with angles on slopes could be read, [Pickle and others 2016](https://pmc.ncbi.nlm.nih.gov/articles/PMC5167499): ten people on a treadmill at 1.25 m/s. Late in the time that a leg carries them its knee is bent by 32° (give or take 8°) at 9° downhill and by 8° (5°) at 9° uphill, and the trunk leans 1° (6°) and 9° (6°) forward. [Dewolf and others 2018](https://pmc.ncbi.nlm.nih.gov/articles/PMC6842866) found that the time of a stride hardly changes between 3 and 9° up or down, and [Breloff and others 2018](https://pmc.ncbi.nlm.nih.gov/articles/PMC6401559) is about walking across a slope. The angles at more than 9°, those of the knee as a boot lands on a slope and all of those for running are estimates (C).

At 1.4 m/s on the level, and slower uphill:

| Slope | Steps a minute | Step | Knee as he lands | Knee at its straightest | Chest leans |
|---|---|---|---|---|---|
| Level | 111 | 76 cm | 9° | 8° | 2° |
| 10° up | 109 | 69 cm | 32° | 10° | 8° |
| 20° up | 106 | 62 cm | 51° | 16° | 13° |
| 20° down | 134 | 56 cm | 11° | 11° | −1° |
| 20° to the side | 111 | 76 cm | 10° | 6° | 2° |

Until 27 December 2026 he went up 20° at 134 steps a minute with a knee bent by 63° as he landed, and hardly leaned (2°).

### Stairs

The first stair walk of 27 December 2026 never fell and took the steps one by one, and it still looked wrong in [the studio](motion-studio.md): he went up crouched. So the knee is measured there as well now, over 80 ways each on steps of 17 by 30 cm:

| | People | Before | Now |
|---|---|---|---|
| Up: knee at its straightest while the leg carries him | 9 to 11° | 61° | 21° |
| Up: knee at its most bent | 95° | 104° | 87° |
| Up: steps on which both boots stood, or that he left out | none | 25 of 341 | 1 of 362 |
| Up: hardest jolt of a knee, half of the ways, in thousand °/s² | | 247 | 199 |
| Down: knee at its straightest while the leg carries him | 3 to 15° | | 27° |
| Down: knee at its most bent | 93° | | 104° |
| Down: steps on which both boots stood, or that he left out | none | 105 of 419 | 2 of 402 |
| Down: hardest jolt of a knee, half of the ways | | 373 | 220 |

The angles of people are those that a search result quoted from a [table in a comparison of studies](https://pmc.ncbi.nlm.nih.gov/articles/PMC7160724/table/tab7) for steps of 17 by 28 and 17 by 29 cm. The page itself could not be opened, so they are not checked against it (C). He still goes a little lower than people do. On steps as steep as 20 by 25 cm he leaves out the last one on the way down in every second try.

**The stairs in the houses of York** rise 19 to 20 cm on 17 to 22 cm, 45° and more. Until 31 December 2026 `treads` knew only steps of 20 cm and longer. So he went up most of these with the stride of level ground, set one foot 75 cm above the other, and fell on the third step, because a leg so far bent does not carry him in the model of his balance. Whoever fell came to lie outside the stairs and got up in the yard. Now

- steps from 14 cm on make a stair, measured at closer places if two edges run together;
- his boots know of the steps from 1.4 m before the first one (`On::Foot`), and not only when he is on them;
- on the stairs a bent leg carries at least 86 % of what a straight one does, and the rail lets him down 12 cm at most, unless a leg has given out (`Footing::railed`, all chosen).

`viewer::bout::tests::stairs` lets him go up, about the room and down again by the keys of the game, with his real balance and the lens behind him. It measures how far his back leans, how deep a boot is in the wood, whether he is within the house, and whether the lens sees his head and is in the open. Every third staircase of York, 765 of them: no fall, a back that leans by 9° at most, nobody outside. Its small sister `combat_steep_stairs_fell_nobody` needs no city and runs with all other tests.

### What still differs

Running he lands on a knee bent by about 30° instead of 14°, because his hips must not fly higher than the push allows. At 0.8 m/s he turns the foot more than people do who stroll. Between 2 and 3 m/s the two movements are mixed, and no table was at hand for a slow jog.

Straight strides are the easy part. The same men, on the balance that the fight uses, also went through this without a fall and without a boot in the ground:

| What | How much | Hips below their usual height, at most |
|---|---|---|
| Two men in and out of a house, meeting in its door | 5,296 ways in three hours | 17 cm |
| Keys pressed at random on level ground | half an hour | 17 cm |
| Ten seconds each of walking, running, stopping and turning about, on the level and on banks of 8°, 16°, 21° and 27° | 180 ways each | 35, 34, 29, 28 and 30 cm (before 27 December 2026: 39, 41, 51, 49 and 46 cm, and he went as fast uphill as on the level) |
| Six steps of 17 cm and of 12 cm, up and down | 24 ways | he never falls (`combat_a_stair_fells_nobody`), nor in 5,760 other ways with other steps, speeds and starts without the renderer |
| The ways of ten seconds above with the sword in his hand, and with the edge of the ground as a wall | 2,000 ways | nobody falls, and once he loses the sword (28 times one of the two before boots, sword and speed were made to fit the slope) |

Out of balance he was for at most 0.22 seconds, on the steepest banks. He falls after 0.26. Random keys still make a knee jolt about once a minute. His toes bend by 57° at most. Until that limit was set, a run up a bank folded the toe box of his boot into itself.

`people::locomotion::tests::angles` holds the stride to these limits. To see it, run its ignored test `prints_his_strides`, which writes every joint of a stride at six speeds.
