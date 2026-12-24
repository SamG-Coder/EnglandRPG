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
- **On a bank** he takes shorter and quicker steps and carries his hips lower. A runner stays longer on each boot. As long as his weight still carries him somewhere at a run he faces there, whatever the keys say, and turns away once he has slowed down.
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

What still differs: running he lands on a knee bent by about 30° instead of 14°, because his hips must not fly higher than the push allows. At 0.8 m/s he turns the foot more than people do who stroll. Between 2 and 3 m/s the two movements are mixed, and no table was at hand for a slow jog.

Straight strides are the easy part. The same men, on the balance that the fight uses, also went through this without a fall and without a boot in the ground:

| What | How much | Hips below their usual height, at most |
|---|---|---|
| Two men in and out of a house, meeting in its door | 5,296 ways in three hours | 17 cm |
| Keys pressed at random on level ground | half an hour | 17 cm |
| The same on banks of 8°, 16°, 21° and 27° | half an hour each | 16, 26, 32 and 41 cm |

Out of balance he was for at most 0.22 seconds, on the steepest banks. He falls after 0.26. Random keys still make a knee jolt about once a minute. His toes bend by 57° at most. Until that limit was set, a run up a bank folded the toe box of his boot into itself.

`people::locomotion::tests::angles` holds the stride to these limits. To see it, run its ignored test `prints_his_strides`, which writes every joint of a stride at six speeds.
