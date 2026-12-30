# Two people speak

When he speaks with somebody the picture leaves his back and shows whoever speaks. The words of the story stand in [`assets/story/talks`](../../assets/story/talks), one file for each talk, and what people say otherwise in `assets/life/words.json`. `src/parish/story.rs` knows which talk is due and what he has decided. `src/viewer/living/speech.rs` lets it go on, `speech/shots.rs` places the lens, `src/people/speech.rs` moves mouth, head and hand, and `shaders/soft.glsl` makes soft what is not to be looked at.

## Rules of the picture

The numbers on the left are what we use. Behind each stands where it comes from. **S** is our own choice.

| Rule | Number | From |
|---|---|---|
| The line between the two is never crossed. | One side for the whole talk, the one with the better places | [180 degree rule](https://en.wikipedia.org/wiki/180-degree_rule) |
| Two pictures of the same man in a row differ. | By 30 degrees, or one 1.45 times as large | [30 degree rule](https://en.wikipedia.org/wiki/30-degree_rule) |
| Beside the shoulder the speaker has two thirds of the width and the listener one. | Face 24 % from the middle, angle of view 30 to 38 degrees | [He, Cohen and Salesin 1996](https://grail.cs.washington.edu/wp-content/uploads/2015/08/he-1996-tvc.pdf) |
| Lenses are those that a film would take. | 28 degrees are 50 mm, 39 are 35 mm on film of 25 mm | [Roger Deakins](https://www.studiobinder.com/videos/roger-deakins-lens-choice/) |
| The eyes lie a third from the top, in a close picture a little lower. | 26 % and 16 % above the middle | [Headroom](https://en.wikipedia.org/wiki/Headroom_(photographic_framing)) |
| He has more room before him than behind him. | He stands on the side away from whom he looks at | [Neil Oseman](https://neiloseman.com/?p=9023) |
| First both of them, then beside the shoulder, close only when it matters. | The close picture is the fifth, or where the story asks for it | [Editing a dialogue](https://www.studiobinder.com/blog/how-to-edit-a-dialogue-scene/) |
| A cut comes in the breath between two speakers. | 0.22 s before the first word, 0.34 s of quiet before that | Eyes go over to whoever answers within that time ([study](https://pmc.ncbi.nlm.nih.gov/articles/PMC4321333)) |
| Nobody cuts to a very short line. | An answer of two words can stay in the picture that is there, unless the story wants to see him | [Leake and others 2017](https://graphics.stanford.edu/papers/roughcut/files/roughcut.pdf) |
| In a long line one sees how the other takes it. | From 4.6 s on, for 1.5 s | The same paper of 1996 has it from 6 s on |
| No wall, no post, no leaf and nobody else stands between the lens and a face. | Rays to both cheeks and the chin, 13 cm of room round the glass | **S** |
| The lens is as high as the eyes of whoever listens. | With 0.75 of the difference between a tall and a short one, at most 24 degrees up or down | **S** after [this](https://www.adobe.com/creativecloud/video/production/cinematography/camera-shots-and-angles/over-the-shoulder-shot.html) |

If the first place is not free the next one is tried, four or five for each kind of picture. After that come a closer one, both of them from the side, and a wide one. Only if none of all these is free does the picture stay where it was.

## Sharp and soft

A lens for film is open to about f/2.8. That is 9 to 12 mm from the middle of the glass to its edge, and this is the number that we give it. The one who speaks is sharp from nose to ear, and what stands three metres behind him is drawn out over some twenty pixels at 1440 lines. When both are in the picture the focus goes over to whoever speaks within 0.4 seconds.

There are two ways to do it, and both are built. In the first the rays start from all over the opening. In the second the finished picture is drawn out by the distance of everything in it.

## Mouths and hands

There are no recorded voices. A line lasts as long as somebody needs to say it, about four and a half syllables a second with a breath at each comma and stop. Lips meet for M, B and P, and the jaw opens for vowels, widest for A. A long word is stressed: head and forearm go with it. Whoever listens looks at the speaker and nods at the end of a long line. Nobody stares, and somebody who has to think first looks past the other one.

`people::speech::Line` is the place for a voice. A recording has to give its length, how far the mouth is open at a moment, and where the stress lies.
