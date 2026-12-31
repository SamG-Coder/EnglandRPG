# People speak with each other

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

If the first place is not free the next one is tried, four or five for each kind of picture. After that come a closer one, both of them from the side, and a wide one. Only if none of all these is free does the picture stay where it was. Somebody with the light body of a crowd is not shown from nearer than 1.6 metres, because the corners of such a face are too few for it.

## Three people

The line between two people says nothing about a third one. He would stand before the lens with his back to it, or hide the one of whom they speak. So with three there are more rules, all of them **S**, and `speech/shots/ring.rs` has them.

- He goes to his place first. He stays as near to where he was as he can, but no longer in a row with the other two. Until then the picture stays behind him, and nobody says anything.
- The picture of all of them is tried from 48 sides with two lenses. All three heads are in it, with 30 cm between each face and whoever is nearer to the lens. Whoever speaks is seen from the front or half from the side, and nobody turns his back to it. They all stand turned to the middle between them.
- That picture says who stands where. From then on the lens stays on the same side of each pair of them.
- In a picture of one or two of them the third one is either behind them or not there.
- A line can say of whom it is (`about`). That one is in the picture then, with the one who says it. If the picture of all three is there already and shows his face as well, it stays.

A test plays both talks with three people with all of their answers. He comes from twelve sides, and each picture is held against these rules.

## Sharp and soft

A lens for film is open to about f/2.8. That is 9 to 12 mm from the middle of the glass to its edge, and this is the number that we give it. The one who speaks is sharp from nose to ear, and what stands three metres behind him is drawn out over some twenty pixels at 1440 lines. When both are in the picture the focus goes over to whoever speaks within 0.4 seconds.

There are two ways to do it, and both have been tried in the game with DLSS 5.

- **The rays start from all over the opening.** What stands before the sharp plane melts over the rest as in a photograph. But every soft edge stays sandy, on trees and roofs as on the shoulder. The network that clears up the light has guides for each pixel, and here each pixel sees something else in every picture. NVIDIA's own guide says that this blur has to come after the network ([3.1 and 3.5](https://github.com/NVIDIA/DLSS/blob/main/doc/DLSS-RR%20Integration%20Guide.pdf)).
- **The finished picture is drawn out by how far everything in it is.** That is what the game does. It takes three steps. A small picture is made of the light and of the distances (`soft_field.glsl`). In it each point gathers 56 others that reach it (`soft_gather.comp`). Then each pixel of the screen takes its share of that or stays as sharp as it is (`soft.glsl`). What is near spreads over what is far, and what is far never over a sharp face. A pixel in which hair and background are mixed counts as hair as far as hair covers it, so hair keeps its edge. Hair that is itself too near to be sharp leaves no lines on what is behind it: there each point gets as much of the hair as lies round about it, and of what lies beside it else. A flame has no surface, so it counts as far away as its gas is and not as the wall behind it (`upscale.glsl`), and the neural renderer leaves it alone like every other light.

In a list of steps for a film (`ENGLANDRPG_LIVE`) `{"soft": "rays"}` shows the first way and `{"soft": "sharp"}` none, for comparisons. At 1440 lines the three steps take 0.7 to 1.2 of 24 milliseconds, 3 to 5 percent, measured in two pairs of 180 pictures each. In a third and a fourth pair something else was running, and it was 5 to 7.

While somebody is shown alone the eyes of the picture help him out of the shade by four fifths of what he lacks, and by 2.8 stops at the most, as a man with a lamp would beside a lens. Where a torch burns out a seventh of him or more, or where all of him is as bright as by day, they close by up to 1.3 stops, for by a fire it is evening.

After sunset the game takes the colours out of everything and lays blue over it, because eyes see like that at night. On a face that fills the picture it looks like an illness. So while they speak three tenths of that are left, in all pictures of the talk alike. At dusk the light of the sky is blue by itself, and the lens is set half way to that light, as a camera would be. White linen then has 1.3 times as much blue as green and no longer 1.6 times. The evening stays cool, and skin looks like skin.

## Mouths and hands

Where there is a recording of a line it is heard in the speaker's own [voice](voices.md), and his mouth, his nods and his hand go with it. All other lines are silent. Such a line lasts as long as somebody needs to say it, about four and a half syllables a second with a breath at each comma and stop. The light bodies of a crowd have kept the line between their lips, so they speak like everybody else. Lips meet for M, B and P, and the jaw opens for vowels, widest for A. A long word is stressed: head and forearm go with it. Whoever listens looks at the speaker and nods at the end of a long line. Nobody stares, and somebody who has to think first looks past the other one.

`people::speech::Line` holds both kinds. A recording gives its length, how far the mouth is open at a moment, and where the stress lies.

## With whom, and when

Everybody who is awake can be spoken to. Without anything from the story he says what fits the hour, and there are up to three questions that he can answer. In the story a talk has days and hours, and what has to come before it. Somebody can wait at a place (`stands`), and come up to him by himself (`comes`) or speak to him from where he stands (`calls`), as Margaret does over the hearth, whose light then falls on both their faces. Whoever has something to sell says first what the story has him say. Whoever breaks off with N, or is called away, goes on later in the part where it was. X goes on to the next line. On a horse it works too, and she stands still meanwhile.

A key that he has not needed so far shows once after a talk (`hint`).
