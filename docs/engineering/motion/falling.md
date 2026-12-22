# How a man falls

A man who goes down in the optional sword fight becomes a chain of 21 solid segments on the joints of his visible skeleton. The [fall](../../../src/people/fall.rs) starts from the pose and the speed of his last standing frame. Skin, hair and clothing follow the same joints, so nothing is swapped for a simpler figure. The ordinary Village never runs this code.

This is a reduced game model with chosen strengths and timings. It makes no medical claim.

## Five ways to go down

| Cause | What gives way | What he does | Where it usually ends |
|---|---|---|---|
| Blow to the body | The knees fold after a moment, the trunk last | Bends over the place and holds it with both arms | On his side, curled |
| Blow to the head | One knee at once, the other right after it, then everything within half a second | Nothing. Arms and head trail | Turned, limbs wherever they landed |
| A leg that no longer carries | That knee at once, the sound one after a moment | Turns over the sound leg and puts out his hands | On his side or back. On a slope sometimes on one elbow |
| Weakness | Hips and knees slowly, then the trunk | Kneels, folds forward and lets himself down to one side | On his side beside his knees |
| Stumble | Nothing | Hands go to the ground he is falling towards | On hands and knees, from where he can get up |

The push of the blow, the hill, walls and the pose he was in all change the outcome. A walking or running man keeps the speed of every limb.

## The body

- **Mass.** Shares, centres and gyration of the segments come from the filled volume of both fitted men in their `anatomy.hga`, scaled to the 74 kg of the balance model. Head and neck are 5.4 kg of that, so the head swings and lands with weight.
- **Shape.** 88 contact balls follow the outside of the skin and the boots. Rounded links keep the limbs out of the trunk and out of each other.
- **Joints.** Hips, shoulders, spine, neck and head are ball joints whose reach depends on the direction of the swing, with a separate twist. Elbows, wrists, collarbones and ankles have two axes, knees and toes one. Tissue stiffens before the end of the range. A last step holds every joint inside it, whatever the contacts ask for.
- **Muscles.** Each joint has slack tissue that never stops working and a firm hold with a largest torque. The hold fades by joint and by cause. That is why the knees go first and the trunk follows. A man struck senseless has sunk 10 cm after a third of a second and 40 cm after 0.55 s. Nobody goes slack evenly. The spine sags to the side whose knee gives first, or he would end balanced on his knees and his forehead. When the tumbling is over the joints stay loose for another moment, so he sinks into the ground, and then grow heavy to move, so he does not twitch. Neck and head stay free, because a limp head sinks until something carries it.
- **Ground.** The contact finds the height under every ball, and the walls, rails, gates and timber that also keep the camera out. Friction is that of wool and leather on rough grass. Turf and flesh give a little under load and stiffen with depth. Rolling costs energy, so a man does not turn over like a barrel. The gait lets a man stand with his feet among loose timber. Parts that begin inside something solid are coaxed out gently and never hold him up.
- **Getting up.** From wherever he lies he goes to hands and knees, brings one foot forward, pushes himself up and straightens. The same muscles and contacts do the work. Beside a wall he moves clear of it on his knees first. He ends in the ready stance of the gait, which takes over without a jump. On the level that takes at most five seconds from the stumble.
- **Rest.** The pose freezes once his muscles have let go and every segment has stayed below 3 cm/s for a quarter of a second. From then on it costs nothing.

The solver works in joint coordinates at a fixed 120 Hz. It counts steps from the total time passed in and blends the two newest ones, so 30, 60, 90, 120 and 144 Hz show the same fall.

## What the rest of the game can use

| Call | Purpose |
|---|---|
| `Fall::by(walk, start, impact, cause)`, `Fall::new(walk, start, impact)` | Begin a fall. `new` is a blow to the body |
| `carry(before)` | Take over the speed between an earlier frame and the first one |
| `advance(dt, ground)` | Pose after `dt` more seconds. `ground` is a height function or `Footing`, which also knows the walls |
| `resting()` | The pose is final |
| `presses()` | Points where the body bears on ground or wall, with joint, normal and force in newtons |
| `sever(joint, along, push)` | Cut a limb off. It comes back as a fall of its own |
| `rise(walk)`, `standing()` | Let a stumbled man get up, then the place and heading from which his gait goes on |

## Checks

`cargo test --release --locked --offline people::fall` drops both statures from every cause in eight directions, on the level and on a 37° slope that runs down ahead, behind and to the side. That grade of 0.75 is steeper than 99.9% of the village. Every frame of all 448 falls is checked.

| Measure | Limit in the test | Found |
|---|---:|---:|
| Deepest ball in the ground | 10 mm | 8.1 mm |
| Joint past its end | 0.001 rad | 0.0000 rad |
| Still, on the level | 5 s, weakness 6 s | 2.4 to 4.6 s |
| Still, on the steep slope | 9 s | 7.2 s |
| Weight carried by the ground before he rests | 0.99 to 1.01 | 0.998 to 1.001 |
| Head above the level ground at rest | 6 cm, with his senses 20 cm | 2.9 cm and 6.2 cm |
| Head of a senseless man above a gentle slope | 6.5 cm | 4.0 cm |
| Head above the steep slope at rest | 32 cm, with his senses 50 cm | 22 cm and 35 cm |
| Middle of the hips of a limp man above the level ground | 38 cm | 32 cm |
| Back on his feet, on the level | 6 s | 5.0 s |
| Speed of the head as he pushes himself up | 2.5 m/s | 2.2 m/s |

The limits leave room for other starts. In 1,536 more falls from four guards and with other blows the worst were 8.4 mm deep, 7.6 s and a head 28 cm above the steep slope.

Other tests compare the five display rates and an uneven one, follow the centre of mass and the spin in free flight, throw 4,000 random poses at the joint limits, cut limbs off, lean men against walls, let them get up beside one, drop them among loose timber and require that no two of eight falls look alike.

The ignored test `falls_anywhere_in_the_village_come_to_rest` drops 720 men at random places in the prepared village, half of them within reach of a fence, wall or gate. It takes the same two residents as the recorder below, lists the worst cases and allows

| Measure | Limit in the test | Found |
|---|---:|---:|
| Still, or back on his feet | 7 s | 6.0 s, half of them within 3.2 s |
| Time deeper than 12 mm in the ground | 0.1 s | 0.03 s |
| Depth in the ground at rest | 8 mm | 1.6 mm |
| Depth in a wall at rest | 25 mm | 4.9 mm |

## Cost

One thread of a Ryzen 7 9800X3D with nothing else running. The earlier fall had 21 linked points and only the ground to touch.

| One man | Earlier fall | This fall |
|---|---:|---:|
| A step of 1/120 s on a plain slope | 0.010 to 0.012 ms | 0.023 to 0.031 ms |
| A frame at 60 Hz in the village, walls included | not measured | 0.04 to 0.07 ms, slowest 0.33 ms |
| At rest | nothing | nothing |

`report_the_cost_of_a_fall` prints the first line for eight falls. The frame times of the scripted fight at 2560 × 1440 do not change measurably when a man goes down.

## See it in the village

The ignored test `record_falls_in_the_village` plays thirteen falls on real ground: a level yard, the steepest open bank and a house wall. It writes them as routes. [falls.py](../../../tools/people/falls.py) renders these in the game and makes strips and films. Run the test from a checkout with the prepared `out/holding`.

~~~powershell
$env:ENGLANDRPG_PLAYER = 'out/people/player/resident.json'
$env:ENGLANDRPG_OPPONENT = 'out/people/opponent/resident.json'
$env:ENGLANDRPG_FALLS = 'out/people/fall-routes'
cargo test --release --locked --offline record_falls_in_the_village -- --ignored --nocapture
python tools/people/falls.py target/release/EnglandRPG.exe $env:ENGLANDRPG_OPPONENT "$env:ENGLANDRPG_FALLS/opponent" out/people/falls-01
~~~

Add `--movies` for one film per fall, or names such as `weakness bank-head` for a selection.

## Limits

- Clothing follows the body and does not touch the ground by itself.
- Fingers, eyes and hair are posed, not solid. The other man and a dropped sword are not solid to him either.
- The ground is one height for each place, and everything solid on it is made of upright boxes of 6 cm cells. A round post or a leaning beam feels like steps.
- Both fitted men share one set of proportions, stretched by their stature.
