# How people strike with their fists

The owner asked on 24 December 2026 for bare hands in a fight, and for movement that rests on measurements. This page holds what was found, which numbers the game follows and how to check them. The poses are in `src/people/fists.rs`, the fight in `src/combat/fists.rs`, what a blow does in `src/combat/response/fist.rs`.

E is measured and read at the place that is named, R is reckoned from that, C is chosen.

## What was measured

| Who | What | Source |
|---|---|---|
| Eight good amateur boxers, hard straight right to a pad | From the first movement to the pad 0.31 ± 0.06 s, the quickest 0.21 and the slowest 0.40. The fist goes 0.66 m forward and 0.13 m up, at most 7.8 ± 1.5 m/s. Elbow 6.7, shoulder 3.1, hip 1.6 m/s. The hip goes 0.28 m forward. The head goes forward at 1.6 m/s. | [Cheraghi 2014](https://aassjournal.com/article-1-136-en.pdf) |
| The same | The elbow is at 67° in the guard, first bends to 52°, and opens to 137 ± 12° in the last 0.105 ± 0.02 s. The upper arm goes from 20° to 86° from the trunk. Ankle, knee and elbow begin to stretch after 45, 60 and 80 per cent of the time. | the same |
| Ten men of a national karate team, straight punch | Hips turn by 51 ± 12°, the trunk by 89 ± 18°, the shoulder by about 100°, the elbow by about 113°. Fastest: 303, 522, 461 and 1237° a second. They start and are fastest in that order. | [Kim 2020](https://koreascience.or.kr/article/JAKO202029660100041.pdf) |
| Boxers and people who do not box, on a bag | A straight right takes 402 ± 65 and 450 ± 104 ms with the way back. The way back alone takes 169 and 235 ms. How fast the fist is does not differ for certain between the two. | [Khasanshin 2021](https://www.mdpi.com/1424-8220/21/23/7882/htm) |
| Eight junior boxers, straight left | At most 6.3 ± 0.4 m/s, at the pad 4.9 ± 0.4, so 77 per cent of it. | [Liu 2022](https://pmc.ncbi.nlm.nih.gov/articles/PMC9798280/) |
| Eight junior boxers | Straight right 8.1 ± 1.3, hook 8.9 ± 0.9 m/s. In the hook the elbow is at 113 ± 18° when it lands. | [Dinu 2020](https://pmc.ncbi.nlm.nih.gov/articles/PMC7739747) |
| Seven Olympic boxers against the face of a dummy | 9.1 ± 2.1 m/s with 2.9 ± 2 kg behind it. The head is pushed at 58 g and turned at 6343 rad/s². Read in the abstract only. | [Walilko 2005](https://pubmed.ncbi.nlm.nih.gov/16183766/) |
| Volunteers whose head was pulled by a falling weight of 1.2 kg | Taken by surprise it turns at 5.8 rad/s and by 19.8° to the back, or 4.9 rad/s and 11.1° to the side. With a braced neck 4.2 rad/s and 8.9°, or 3.3 rad/s and 5.9°. | [Homayounpour 2021](https://stacks.cdc.gov/view/cdc/222702) |
| Knock-outs on film | The legs give way within some hundredths of a second, and he is on the ground within about one second. Read in a summary only. | [article 4007 of the ESMED](https://esmed.org/MRA/mra/article/view/4007) |

The table of Kim gives the moments of the peaks in "ms", from 7 for the elbow to 20 for the hips before the end. A turn of 51° at 303° a second cannot be over in 39 ms, so these are pictures of his cameras, 200 a second. Then the hips begin 195 ms before the end and are fastest 100 ms before it, the trunk 175 and 82, the shoulder 135 and 55, the elbow 88 and 36. R

Nothing was found about how people of the fourteenth century struck, nor about the reach of a hook by somebody without training.

## What the game does with it

- **The order.** Hips, chest, shoulder and hand each have their own clock in one blow (`CHAIN`). Because the chest is ahead of the hand, the elbow first bends a little more and then opens within the last tenth of a second, as it was measured. R
- **The times.** A click lands after about a quarter of a second, a heavy blow about as long after he lets go. Both are within the 0.21 to 0.40 s of the boxers. The hand is back 0.24 s after it has met something, as with people who do not box. R
- **The speed.** The hand is fastest after three quarters of its time. He means to go 7 cm through his mark, so that it still has about three quarters of its best speed where it meets the skin. R
- **The distance.** A blow lands well from 0.92 m between the two men, a heavy one from 1.02 m. There the elbow is as far open as it was with the boxers. From farther off he steps in first. R
- **The turn.** A heavy blow turns the chest by about 75°, a quick one by about 45°. The hips have a little more than half of it. A neighbour turns less than a karate team. C
- **The weight.** 2.4 kg behind a quick fist and 3.8 behind a heavy one. C
- **The head** is a weight on a spring. Both numbers of it are reckoned from the volunteers, once for a neck that is ready and once for one that is not. So whoever does not see a blow coming is turned further and is dazed by 1.4 times as much. R
- **The guard** is upright, the left foot goes first, both fists are lower and further out than with a boxer. C
- **The heel** behind him comes up on the ball of the foot while his hips turn, a third as far with a quick blow as with a heavy one, and the foot turns along by half as much. In the measured blow the ankle begins to stretch after 45 per cent of the time, before the knee and the elbow. R
- **The forearms** are before his face 0.11 s after the right button goes down, the elbows before his ribs. A fist that meets them has only the arm to push. A blow comes out of it with one hand while the other one stays. C
- **How much he bears.** Four to nine quick blows to the head one after the other put a neighbour on the ground, or two heavy ones, or one heavy one that he did not see coming. Whoever looks at the other man sees a blow that takes longer than 0.35 s. With pauses between them he gives up in the end instead. C

## Several at once

Nothing measured was found about several men against one. So all of this is C, and it was set so that he wins against one, gets away from three and hardly wins against five.

- Two of them come in at the same time, or three if there are at least four. Never more than two blows begin within half a second.
- They wait 1.3 m away, about a metre from each other, and nobody strikes when somebody else stands in the way of his fist. Whoever has not got at him after 1.2 s leaves it to another one.
- Nobody comes nearer to another one than 0.58 m, and nobody steps on a man who lies there.
- They run after him at 3.4 m/s. He runs faster than that.
- A fist does not stop a cut that is on its way, and hardly turns the man behind it. Before that only a heavy one in the head or the trunk makes him lose it. When every fist stopped it, a man with three others round him brought hardly half of his cuts to their end.
- Whoever has been felled by a fist bears half as much as before, and gives up when he has had enough of it.

`src/combat/tests/ring.rs` lets one, two, three and five of them fight somebody who only strikes at whoever is nearest, and prints who wins, after what time and with how many blows. On 24 December 2026 he won all four fights against one man, within 2.5 to 5.8 s and with 6 to 8 blows, one of four against two, and none against three or five. Against three nobody had won after 40 s. Five of them had him on the ground after 5 to 38 s. One step of the fight cost 32 µs with one man and 122 µs with seven, while others used the same processor (`what_they_cost`).

## How to check

`a_blow_goes_like_the_measured_ones` in `src/combat/tests/fists.rs` reads hips, chest, shoulder, elbow and fist of a man in a fight and holds the order of their peaks, the time until it lands, the speeds and the elbow against this page. `src/people/fists.rs` checks the wrist and that nothing leaps.
