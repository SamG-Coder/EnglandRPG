# How he lies down and gets up from the bed

The owner found the way into the bed strange on 24 December 2026 and asked for movement that rests on science. He turned upright on his seat like on a turntable with both legs in the air, sank back like a board, and no arm carried him. Getting up was the same film backwards. This page holds what others measured on people, what the new movement takes from it, and what is chosen. The code is in `src/people/rest/lying.rs` (the two ways over the bed) and `src/viewer/living/rest.rs` (their times). The tests beside both compare him with the figures.

**E** was measured or observed by the source. **R** is derived from it here. **C** is chosen.

## What was measured

| | What | From |
|---|---|---|
| E | From sitting to lying 3.14 ± 0.42 s, from lying to sitting 3.44 ± 0.42 s. The trunk turns at 60 ± 36 °/s on the way down and 61 ± 20 °/s on the way up (root mean square). 20 healthy people of 23 ± 2 years, one sensor on the breastbone. | [Amici and others 2024](https://doi.org/10.3390/app14167011) |
| E | From lying to sitting: the greatest bend of each joint and when it comes, in the table below. 14 men of 19 to 24 years, at their own speed, on a platform 41 cm high. Head and neck move before the trunk. | [Watanabe and others 2019](https://doi.org/10.1589/jpts.31.102) |
| E | From lying to sitting: 15 ± 7 % of the time from half on the side to being on the hand, 47 ± 8 % from there to sitting. The elbow comes before the hand. The waist bends by 43° in the mean and by 58° before he is on the hand. 12 healthy people of about 26 years, who were not allowed to swing their legs. | [Hirata and others 2023](https://doi.org/10.1038/s41598-023-38779-2) |
| R | So they are half on the side after about 38 % and on the hand after about 53 %, when the trunk is bent most in Watanabe's men as well (54 %). | |
| E | From sitting to lying, one healthy man, watched and with his muscles measured: he goes sideways and back onto the forearm, while the leg on the far side rises first and holds the balance. Then the pelvis rolls back, the other leg comes up, and the upper back comes down last. No times or angles. | [Ishihama and Kizu 2015](https://doi.org/10.11354/jkpt.15.3) (in Japanese) |
| E | Beds of 25 to 86 cm, 29 people of about 27 years: the knees bend to about 70°, the elbows to about 55° and the wrists to 35 to 40° at any height. Low beds need more bend of head, pelvis and arms. The beds here are 36 cm high. | [Rungere and others 2025](https://doi.org/10.1177/10711813251369356) |
| E | From lying to sitting, 38 healthy people of 20 to 29 years: the commonest way of the trunk is to roll off (42 %), the commonest of the legs to step off one after the other (58 %). | Otani and others, World Physiotherapy Congress 2019 (summary of a poster) |
| E | There is no single right way. 60 adolescents showed 89 combinations of movements when they rose from a bed. | [McCoy and VanSant 1993](https://doi.org/10.1093/ptj/73.3.182) |
| E | A hand that goes from place to place has one smooth peak of speed. | [Flash and Hogan 1985](https://doi.org/10.1523/JNEUROSCI.05-07-01688.1985) |
| R | On the smoothest path the peak is 1.875 times as high as the mean speed. This is the curve `part` in `src/people/rest.rs`. | |

Nobody measured a man of 1368, a straw bed or shares of the time for lying down.

## He beside the people who were measured

Both ways are seen from the moment that head, chest or pelvis begin to turn until all three have come to rest.

**Times**

| | People | He |
|---|---|---|
| Sitting to lying | 3.14 ± 0.42 s | 3.29 s |
| Lying to sitting | 3.44 ± 0.42 s | 3.28 s |
| Turning of the chest, down | 60 ± 36 °/s | 50 °/s |
| Turning of the chest, up | 61 ± 20 °/s | 56 °/s |

**Getting up over the right elbow** (Watanabe: the median and the middle half of 14 men)

| Greatest bend | People | Share of the time | He | Share |
|---|---|---|---|---|
| Neck forward | 35° (22 to 43) | 28 % (23 to 33) | 20° | 32 % |
| Right elbow | 84° (72 to 89) | 42 % (31 to 47) | 84° | 35 % |
| Neck to the right | 22° (12 to 25) | 50 % (43 to 58) | 15° | 54 % |
| Right leg out to the side | 21° (14 to 28) | 52 % (41 to 58) | 17° | 44 % |
| Trunk forward | 63° (47 to 69) | 54 % (48 to 60) | 48° | 65 % |
| Neck back | 28° (19 to 36) | 87 % (74 to 94) | 22° | 68 % |

The paper names neither the side over which they rose nor how it measures its angles. The right leg goes out and the left one in, so they rose to the right as he does (R). Hips and knees are not compared, because he sits lower than they did.

## The order of things

**Down.** The right hand goes to the edge of the bed beside him (C). He leans over it to the side and a little back, the left foot leaves the floor and then the right one, and his weight comes onto the right forearm. The left leg lies on the bed, then the right one. His pelvis has rolled onto the back by then, and chest and head come down last. Ishihama's man lifted his second leg only once the forearm carried him. Here it follows sooner, because it hung out of the hip too far otherwise (C).

**Up.** His head rises and turns first. The right elbow comes to the bed and carries him, the right leg goes over the edge, and he pushes himself from the elbow onto the hand. The left leg follows. The right foot stands, then the left one, and he straightens his back. Both hands go to his thighs last.

The left hand stays on his belly until he is upright. Others push with it or reach out with it. His arm would have to go through his body to come to this edge, so he does not (C).

His greatest bends lie inside the middle half of the men on the platform, only the neck bends 2° less to the front. They come at the same share of the time, but his trunk is bent most a tenth of the time later and his neck is bent back most a fifth earlier.

## How it is made

- Hips, pelvis, chest, head and both feet each follow a line through a few places, and each has one time from when to when. Along its line a part speeds up once and slows down once.
- The two ways have their own lines and times. If he turns back on the way, his body goes from the one to the other in 0.45 s (C).
- The elbow and the wrist of the leaning arm go to their places on the bed on their own, and the bones follow. The elbow rests on the bed and never in it.
- While he rolls, his hips rest on the bed as a body of 15.5, 11.5 and 10 cm half width does, so that they neither sink in nor lift off (C).
- Both ways take an eighth of a second longer than their number in `LYING`, because he starts and stops softly. He sits still for a moment before he stands up.
