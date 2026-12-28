# The motion studio

A stage with a green screen where every movement of the game can be looked at by itself. People wear a black suit from head to foot with white balls on the joints, so that nothing hides what the body does. It is a bench for work on the animations and not a part of the game: nothing in the menu leads there.

The stage is a scene like any other one, and the game runs on it as it does everywhere. The people there have the body, the gait and the balance that they have in the village. **Whatever is put right in the studio is therefore put right in the game, and there is nothing to carry over.**

## What is on the stage

`tools/motion/stage.py` lays a lane from west to east: level ground, slopes of 5, 10, 15, 20 and 27 degrees up and down, two that fall to the side (10 and 20 degrees), broken ground, six steps of 17 cm, and a pool 1.75 m deep. The angles and heights are chosen (C) so that they cover what the village, the road and York have.

`tools/motion/suit.py` takes somebody as he is fitted for the game and writes the same person in the suit. A man and a woman were made that way. The suit follows the joints as bare skin does, pit of the arm and elbow included, and its feet are as thick below as the boots, since the gait counts on them.

## How to look at a movement

```
python tools/motion/stage.py OUT/stage VILLAGE.json
python tools/motion/suit.py RESIDENT_FOLDER OUT/people/william
python tools/motion/acts.py OUT/stage/layout.json slope-20-up slope-20-down steps-up > LIST.json
ENGLANDRPG_LIVE="$(cat LIST.json)" englandrpg OUT/stage/stage.json --view --live CAST.json --smoke-village OUT/run …
python tools/motion/sheet.py OUT/run --section legs --stage OUT/stage/stage.json
python tools/motion/strain.py OUT/run
python tools/motion/test_motion.py
```

- **Acts** are played with the keys and the mouse of the player, one after another in any order: `level`, `slope-ANGLE-up` and `-down`, `about-ANGLE-down` (he turns round in the middle of a bank), `across-10`, `across-20`, `broken`, `steps-up`, `steps-down`, `pool`, `turn`, `start`, `stop`, `back`, `strafe-left`, `draw`, `guard`, `parry`, `swing-right`, `swing-left`, `swing-over`, `swing-under`, `fists`, `fall` (it is the other one who falls and gets up, so look at him with `--who 1`). `-run` behind the first ones makes him run, and `:12` takes twelve pictures instead of eight.
- **The trace.** A list with `"trace": 2` writes where each joint of each body was in every second picture, with the ground below it (`src/viewer/living/review/trace.rs`, `src/people/landmarks.rs`). It works in the village and in York as well, for people in their own clothes.
- **Sheets.** `sheet.py` draws the bones of a chosen part over the pictures (`legs`, `right-leg`, `arms`, `trunk`, `head`, `all` …), the way each joint has gone and will go, and curves of the angles beside the bands of [the level walk](gait.md). It also prints them: footfalls a minute, the length of a step, the knee as he lands and at its straightest, the hardest jolt, how deep a boot goes into the ground.
- **Warnings.** `strain.py` looks at the body itself and says where it deforms strangely, with the act, the time and the part of the body. It ends with an error if there is anything to say.

## The bench: without a stage, a window or a card

A movement that is still being made can be judged from its poses alone. A test writes them (`CLOTH_POSES`, one `Recorded` frame a line, as [record.rs](../../src/people/record.rs) and the tests of eating do), and another one works out the bare skin of a fitted man in them, the same way as the card does. It takes seconds, needs no picture of the game and disturbs nobody at the computer.

```
CLOTH_FIT=RESIDENT.json CLOTH_POSES=POSES.ndjson STUDIO=OUT/run cargo test keeps_him_for_the_studio -- --ignored
python tools/motion/bench.py OUT/run "takes:0-4.4,bites:4.4-10.3" --at right-wrist,head --from 25 --things THINGS.json
python tools/motion/strain.py OUT/run --keep
```

`bench.py` draws him from any side, with the inner side of his skin in red, and `strain.py` then warns as it does on the stage. `--things` names the boxes and jars that stand around him, and the bench says of each how near his skin comes to it, when, and with which part. **What he holds, touches or passes belongs in that list.** The bench shows bare skin only. Cloth is judged on the stage and in the game.

## How it notices a strange body

A list with `"bodies": 4` writes the whole surface of the people in every fourth picture, as the card has put it there (`src/viewer/living/review/figure.rs`). So the check sees what the player sees, whatever has moved the corner: the joints, the correction at an arm or the cloth. `strain.py` lays patches of about 2.6 cm on the body as it was fitted and compares each one with itself.

| Warning | It says it when a patch |
|---|---|
| stretched | is more than 2.4 times as long as at rest |
| squeezed | has less than 0.11 of its breadth left |
| thin, swollen | is less than 0.55 or more than 1.8 times as far from the other side of the limb |
| folded | has bent in itself by more than 60 % of its size |
| inside out | is turned by more than 110° against the bones it hangs on |
| sags | lies in the middle of an arm or a leg and is more than 8 cm beside the place where the bone there would hold it |
| jumps | goes more than 2.4 m/s beside its bones |
| comes out | has another skin in more than 12 % of it that lies in the same place and faces the same way. An arm goes through the trunk there, a finger through the face, or the pit of an arm comes through the arm from inside |
| turned over | shows the inner side of more than 12 % of its faces, as at a ledge that is too sharp for them |

Skin that only touches skin faces the other way and is not told. Toes and ears always have a little of the last two, so what the fitted man has as he stands is taken off.

At least three patches side by side have to agree. Clothes that hang loose have wider limits or none. What another piece covers is left out, and so are fingers, eyes and the inside of the mouth. The edge of a hem is a strip of a millimetre or two and is left out as well, because its breadth says nothing about the cloth. For each act it marks the spots on the picture that has most of them.

**The limits are chosen and not measured on people.** They were set so that they find the faults that could be seen in the pictures and pass over what looked right. Skin that goes round a sharp corner is always drawn out. So the point of the elbow and the front of the shoulder may be drawn out 3.6 times and the pit of a raised arm 12 times, and the check says each time how far they were. The pit is a weakness of the fitted body: arm and trunk are joined 20 cm below the shoulder there, about twice as low as on a man, and the few faces between them have to go the whole way. It is hardly seen, but it is there.

## What it has found

| What | Before | Now |
|---|---|---|
| Uphill at 20° he pattered with bent knees | 134 steps a minute, knee bent by 63° as he lands | 106 steps a minute, 51° |
| On a stair he took two steps at once, stood across their edges and fell | 35 of 40 ways up, 20 of 40 ways down | he takes them one by one and does not fall |
| Then he went up crouched, with both boots on one step and the next one left out | knee never straighter than 61° | 21°, and [every step once](gait.md#stairs) |
| Across a slope of 20° a knee jolted | 374 thousand °/s² | 88 |
| Turning round on a bank of 27° his hips dropped by more than 30 cm | in 52 of 180 random walks | in none |
| In ten seconds of random walking, running and turning, on the level and on slopes up to 27°, he fell or lost his sword | in 28 of 2,000 walks with the new gait alone | in one |
| When he struck the first blow the view was torn round to the other man | up to 397° in a second | 150° in a second, and it sets off and stops gently |
| When a man gave up, the view was torn over to the next one | 197° in a second | about 100° in a second |
| The officer who arrests him stopped a metre beside him, and nothing was seen of it | | he goes round him, ties his hands on his back and leads him off |
| The inside of a raised thigh was pulled into a thin web | 3.6 times as long, 0.27 of its thickness | about 2.2 times, a full leg |
| The raised thigh hung through between hip and knee | 15 cm beside its bone, down to 0.63 of its thickness | 0.92 of it or more, and the lap of a sitting man is level |
| Round the waist lay a sharp fold when the trunk turned | 146 cm² of skin more than 1.5 times as long | none |
| When he drew his sword the elbow broke open for a moment, like a ball in its socket | 4.8 times as long, with a gap that one could look into | 3.4 times at the point of the elbow, and it is whole |

Most of these numbers come from the gait and the balance of the game without its renderer, where hundreds of walks take seconds. The studio showed what to look for: that nobody fell on the stair any more had passed for good until its pictures showed how he went. Thigh and waist are measured on the recorded poses with the binding of before and of now, the elbow on what the card wrote.

The web at the thigh was in the whole game, on bare skin, hose and breeches alike, but a coat covers it. The skin between the legs had belonged to the pelvis alone, right up to a sharp border on the thigh. Now it goes along with either thigh by up to 47 %, and the transition is as long as the thigh allows ([binding.rs](../../src/people/binding.rs)). The numbers of it were found by a search over the recorded poses, with the condition that the thigh stays stiff along its bone.

That repair had left the larger fault in place, and the check had been silent about it. It took an eye on a picture to notice it: a raised leg like a bent rope. Hip and knee were each bent over 40 cm of the leg, and the bend of the hip had its middle 13 cm below the joint, so everything between turned about the wrong place. Now the thigh goes with its bone from the knee up to the groin. In front it folds there, behind the seat reaches round the joint, and the hollow of the knee gives way over less than before. A skirt follows the thigh in front, where it lies on it, and hangs from the hips behind. The check had compared each patch with its neighbours, and a leg that hangs through evenly passes that. So it has a new measure, `sags`: where the bone would hold the middle of the limb, and how far from there it is. On the old recording it warns at once, with more than 30 patches side by side. The numbers come from the recorded poses of running, stairs and blows and from a sitting one that was made for it. In a deep squat, with the hips bent by 115°, a third of the thickness is still missing where thigh and belly press on each other.

The elbow was a fault of the card's own sum and not of the pose, which never bent it by more than 105°. A place on the body goes with up to three joints, and a turn can be written in two ways, so each one has to be brought to the same side first. The card compared them with the first joint. That is the chest at an elbow, where it has no share at all, and as soon as the raised forearm was turned by more than half a circle against the chest the skin went the long way round. Now each one is compared with what is there so far, as the cloth already did ([joints.glsl](../../shaders/joints.glsl)). It was so on bare skin and in every sleeve.

The bench has found what no picture had shown, in a movement of stooping, reaching and eating: fingers that went through the nose with the last bite of something small (27 mm), an arm that went through the other one, and a hand that passed through a bottle beside the place where it laid something down (33 mm). A second grip for the last bites and another way of the arm mended them. Two things it also found are left as they are. The front of a shoulder is drawn out up to 4.2 times when an arm reaches down and across, and single faces on top of it turn over, because the binding of collarbone, trunk and arm changes too abruptly there.

One act still gives warnings, `pool`. Whoever swims lies flat with his head bent back and his arms stretched out before him. Then the skin folds at the nape and beside the collar (up to 129°), and the pit of the arm is drawn out 14 times. It cannot be seen in the pictures, the limits were left as they are, and the fault of the pit is the one named above.

## What it does not show

Two people touch only in the fight. Work at a bench, a bed or the pillory needs the furniture of the village, so those are looked at there, with the same trace. With that trace and in the suit he sat down, ate, chopped, lifted a faggot, mounted and dismounted and lay down in a bed, and nothing there had to be changed. The curves on slopes are compared with [published angles](gait.md) at 9° and with nothing at more than that.
