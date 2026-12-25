# More people at once

The owner asked on 23 December 2026 for optimisation, upkeep and more people in the town at once, without losing quality. This page says what limits their number, what is done about it, who does it and when it is finished. New systems of the [living village](systems.md) wait until then.

## What one man costs

The village has 94 people who live by the clock, and only fitted men among them have a body. These are figures for one more man with the full model, on an RTX 5080.

| | On the morning of 23 December | With smaller people |
|---|---:|---:|
| Corners, joints, faces and hair | 325 MiB | 243 MiB |
| Ray structures | 247 MiB | 152 MiB |
| Maps | 96 MiB | 96 MiB |
| **On the card** | **about 700 MiB** | **491 MiB** |

| Time | | Where it goes |
|---|---|---|
| Moving him, on the card | 1.4 ms a picture | 340,000 faces of skin, two million of clothes and 1.1 to 1.7 million pieces of hair are moved, and their structures refitted |
| Clothes, on the processor | about 1 ms of waiting | Every fold of every garment is solved, whoever looks at it |
| At rest or out of sight | 0 ms | A pose that has not changed costs nothing |

Of the 491 MiB 255 are the same in every pose and 236 belong to the pose he is in. The Village without anybody takes 4.7 GiB. By that sum fourteen full models fit below four fifths of the card at 2560 × 1440. **Memory no longer limits their number, time does**: each man who moves takes 1.4 ms.

He costs the same at an arm's length and at eighty metres, where he is forty pixels tall. Of his 270,000 hairs 170,000 are down on the body, 1.4 mm long and 0.014 mm wide. All of it together covers 0.4 % of his skin, and nobody can see it from two metres away. That is where the room for others lies.

## The rule for quality

A person may be drawn with fewer points only where the difference is smaller than **a third of a pixel** at the size at which he is seen. Close to the player it is always the full model. The points that remain are points of that same model, in the same place, with the same colour, cloth and hair. Nobody is replaced by another figure.

At 2560 × 1440 one pixel covers 0.57 mm for every metre of distance. That gives these steps. A picture with another size or another lens moves them, because the size of a pixel decides and not the distance.

| Step | Deviation | From | What goes |
|---|---:|---:|---|
| Full | none | 0 m | Nothing |
| 1 | 0.5 mm | 2.6 m | Down on the body, faces smaller than a thread, hair below garments |
| 2 | 2 mm | 11 m | Folds and seams finer than that, two of three hairs, each of the others three times as wide |
| 3 | 8 mm | 42 m | All that is finer than a finger |

Hair keeps what it covers: where one strand stands for three it is three times as wide ([Cook and others 2007](https://graphics.pixar.com/library/StochasticSimplification/)). Skin and clothes lose the points that matter least first ([Garland and Heckbert 1997](https://www.cs.cmu.edu/~garland/Papers/quadrics.pdf)).

## Pieces

| Piece | What it does | Finished when |
|---|---|---|
| Smaller people | Corners of skin and clothes take 76 bytes, structures their true size, and what does not show takes nothing | One more man with the full model takes at most 500 MiB, pictures as before |
| Steps | A tool makes the three steps of any fitted man and writes them beside him | At the distance where a step begins, full model and step differ no more than two runs of the full model. Step 1 takes at most 80 MiB, step 2 at most 10 |
| A crowd | As many men as live near, each in the step that his size on the screen asks for. A change cannot be seen, nobody appears or vanishes before the player's eyes | 24 men in the lane at noon, and a film of a walk through them without a jump |
| Coming and going | The full model of whoever comes near is fetched while he comes, in small portions, and given back when he has left | Four full models at a time, no picture longer than 25 ms because of it |
| Time | Moving, clothes and tracing | The lane with 24 men takes no longer than it took with three. The aim is 16.7 ms at p95 and 2560 × 1440 |
| Men | More different men in the new form | No two alike within 15 m |
| Upkeep | Exceptions and dead parts out of the code, long files cut where they have a joint, pages up to date, disk and branches cleared | The list below is done |

Only men have bodies in this round too, because the owner wants men only until the characters are approved.

## How it is checked

- **Pictures.** Three men, four sides, sun and shade, each at the distance where a step begins. The measure is the difference between two runs of the full model with different noise. Then a film in which the camera comes nearer, because a jump shows in motion first.
- **Time.** On a quiet card, 60 warm pictures, at least 600 counted ones, three runs, no generated pictures. Median, p95, p99 and the split by steps.
- **Memory.** What the driver counts, and the ledger of the program.
- **Everything else** as before: all tests, the old modes, the played lists.

## Upkeep

- [ ] No place in the code counts on a fixed number of men. There is room for eight now
- [x] The two exceptions for unused code in `src/main.rs` and `src/viewer.rs` are gone, and with them whatever nobody calls
- [ ] Files above 1,500 lines are cut where they have a joint
- [x] README, [running](../running.md), [handover](handover.md) and [plan](plan.md) say what is true now
- [ ] One command measures speed and memory and compares them with the last accepted state
- [x] Dependencies checked for known faults. Nineteen have a page at rustsec.org, and in our versions only [`ttf-parser`](https://rustsec.org/advisories/RUSTSEC-2026-0192.html) has an open one: nobody maintains it any more. It reads the game's own font and nothing else. The other 24 have no page there
- [x] Finished branches, work folders and superseded programs cleared

## How many fit

Measured on 25 December 2026 on the green of the village at noon, on an RTX 5080 at 2560 × 1440 with DLSS Quality, Ray Reconstruction and Neural Rendering. All of them are in the picture, and a picture takes as long as the card works on it. No generated pictures are counted.

| In the picture | Standing | Walking | On the card |
|---|---:|---:|---:|
| One man with the full model | 17.9 ms | 17.9 ms | 6.2 GiB |
| Six full models | 20.0 ms | 19.9 ms | 8.1 GiB |
| Ten full models | 22.1 ms | 22.1 ms | 9.5 GiB |
| Six full models and 34 light people | 20.6 ms | 20.2 ms | 8.8 GiB |
| Six full models and 88 light people | 21.2 ms | 20.8 ms | 9.8 GiB |

A full model takes 362 MiB and half a millisecond, a light one with its two forms 20 MiB and about a hundredth of a millisecond. Their steps are worked out on the processor, where 94 people walking take 2.7 ms beside the card. By memory about 25 full models fit, but loading them needs 1.1 GB of main memory for each. More than 118 people need a wider mask (`Crew` in `src/people.rs`).

The light people of this test are the same six men again and again. Others follow.

## One body for several

York has about 690 people and room for 110 light bodies. So a man of the cast can have `doubles`, a list of others who look like him:

~~~json
{ "who": "york-alan-sandal", "body": "…", "doubles": ["york-hugh-tollerton"] }
~~~

All of them have their rounds and go on with them. The body belongs to whoever is nearest to the player, and it goes over while nobody sees either of the two, or farther than 130 m away ([bodies.rs](../../src/viewer/living/folk/bodies.rs)). Whoever is hurt, fights, talks or is wanted keeps it. The others are a point that walks. Those who share one should have no place within 60 m of each other, so that the same face is not missed where it should be. Some 600 of the 690 have a body in this way.

## How far they are

| Piece | State |
|---|---|
| Smaller people | Done. One more man with the full model takes 491 MiB |
| Steps | Two light forms, made by [`tools/people/light.py`](../../tools/people/README.md#light-forms-for-a-crowd). Beyond seven metres the far one can hardly be told from the full model. [Mail](../../tools/people/README.md#light-forms-for-a-crowd) keeps every link, as a flat ring from near and as a small plate from afar |
| A crowd | Room for eight full models and 110 light people. 94 stood and walked in one picture, see below |
| Coming and going | Not begun |
| Time | Not begun |
| Men | Richard Dobson, the grave, is the sixth |
| Upkeep | The list above |
