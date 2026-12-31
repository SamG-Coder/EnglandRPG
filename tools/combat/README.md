# Two fitted residents and a sword

This optional experiment uses the native renderer, character deformation and path tracer in both the Village and a measured room. The normal Village and the one-person walk remain independent. Run from the repository root so the fixture paths resolve.

## Local inputs

1. [Prepare the engine and Village](../../docs/running.md#first-build). The room uses the same engine and runtimes.
2. [Fit both men and their separate garments](../people/README.md#fit-both-duel-participants). Keep the full exterior, opaque underlayer, meshes, maps and notices together. The generated residents and contact fields stay local.
3. Run [anatomy.py](anatomy.py) on the registered Full pages and both manifests as shown in the fitting instructions. A valid `anatomy.hga` beside each manifest is required. It also writes `clothes.hga`, which says in which cells each of his items lies, so that a cote in his pack stops no blade. A man without that file counts as wearing all that he owns. A man in armour gets `armour.hga` too, which says for the same cells what he wears in or over them. The loader checks the manifest digest and fit. Use a fresh directory after changing the wearer or clothing.

The tested bake used uncompressed Full pages. For compressed pages the optional `--decoder FILE` is a local executable supplied by the developer. It accepts the expected uncompressed byte count as its sole argument, reads one compressed page on standard input and writes the raw page on standard output. The baker checks the decoded length and digest. No decoder executable ships here. The compressed path still needs an end-to-end check.

4. Run `python tools/combat/flesh.py BAKED_FOLDER RESIDENT_JSON...` on the same pages for opened wounds. It writes `flesh.hgf` beside each manifest, about 170 MB and four minutes per man. The game reads the few bricks around a wound, only after somebody is cut. Without the file a hit still marks the surface.

The light people of a crowd (`tools/people/light.py`) have no inside of their own. `python tools/combat/townsfolk.py BAKED_FOLDER RESIDENT_JSON... --keep POINTS` gives each of them that of the same Full pages, moved to his height and the way his arms hang, with the same three files beside his manifest, in about a second and a half per body. Then a blow meets him and he can fight, bleed, fall and die. Nothing opens below his skin. Run it again whenever his manifest changes. With `"armed": true` in his `resident.json` he can hold a sword.

## Play

~~~powershell
$pair = @('--resident','out/people/duel-player/resident.json',
          '--opponent','out/people/second/resident.json',
          '--dlss','quality','--dlss-model','m','--ray-reconstruction','off','--dlss-nr','off')
.\out\EnglandRPG.exe --showroom @pair --fullscreen --width 2560 --height 1440
.\out\EnglandRPG.exe --village --third-person @pair --fullscreen --width 2560 --height 1440
~~~

Click to capture the pointer. Move with WASD and hold Shift to run. The two men meet at peace. The sword hangs in his hand, and he walks, runs and looks round as he likes. Q, the left or the right mouse button puts him on guard, and so does an enemy who comes within four metres before him. Q or the middle mouse button locks on to the man before him, up to 6.5 m away and not only in a fight, and pressed again lets go. No fight begins locked on. The view then belongs to the player, and it only turns along when the man before him walks out to one side. Locked on, it comes round to that man gently and stays on him, and stands still while a blow is under way. Nothing but Q lets go of him, unless he falls, gives up or gets 14 m away. If others are after you when he falls, you are locked on to the next one. To leave a fight, let go and look away from him. He lowers the sword and goes where he looks. A man who is angry may come after him.

A click is a quick cut, from over his right shoulder, from the left and from overhead in turn. A flick of the mouse to one side with the click cuts from that side. Hold the left mouse button and the sword follows the mouse. Let go and it cuts back the other way: pull up to cut down from over the head, pull right to cut from the right. A short pull is enough, and a longer one changes nothing. Slash the mouse back while the button is still down and the blade goes along with the hand at once, and slashed to and fro it cuts to and fro. Holding the button decides how hard he strikes. After half a second he has wound up a full swing with his whole body. If the man he means stands up to 3.4 m away he steps in with the stroke. He can draw and let go at a run, and then the run goes into the blow. While the button is down the mouse never turns the view, and a man who was still busy or was stopped by a hit draws again as soon as he can.

A blade that has met somebody goes on through him, and only one that sticks is drawn out. The fight all but stands still for 35 to 95 ms as a blow of the player lands or one lands on him, and the lens gives with it. The gap depends on the energy of the blow. This is staging, not physics. The simulation itself never knows of it.

Locked on, the mouse picks what to aim at: head, breast, belly, either arm or either leg. A ring marks that place, bright when it is within reach, and an arrow shows where the drawn blade will go. Without a lock the ring lies where he looks. The cut turns towards the mark but still meets whatever comes in its way, and low cuts often land too high. Hold right mouse for a guard. The blade must intersect the other blade for a parry. Use R to restart the encounter, Tab to release the pointer and Esc for the menu.

While both men are loaded, Options has a **Fight physics** page. It sets overall grip, each finger and the thumb, wrist, elbow, shoulder, both legs and ground traction from 0 to 100%, separately for the player and the opponent. Click or drag a slider, use its buttons, or use the arrow keys with Home, End and Enter. Every change takes effect together when the fight resumes. A dropped sword or a fallen man comes back only with **Restart fight** or R, which keep the chosen values. The values last until you quit and are never written to the saved display and audio settings. Without a second man the menu has no such page.

For a new run, append `--grip 25`, `--thumb 0`, `--wrist 0` or `--traction 0` individually to test different constraints. The other controls are `--shoulder`, `--elbow`, `--lead-leg` and `--rear-leg`. Values are percentages from 0 to 100, apply to the player and set the starting point of the Fight physics page. Restore on that page returns to 100%, not to the command line.

## What the simulation measures

- The [Royal Armouries IX.13 entry](https://royalarmouries.org/collection/object/object-29) informed the dimensions and mass of the first sword. The blade, hilt and surface finish are original [BlenderCLI geometry](../blender/arming_sword.py). A [second one](../blender/forfeited_sword.py) is longer, broader and heavier, and a [third](../blender/durham_sword.py) is an old short blade with a new point. [inertia.py](inertia.py) integrates the closed shells and writes [the list](../../fixtures/arms/swords.json) that the fight reads: mass, balance, moments, the outline of the blade and what touches the ground. The balance and inertias depend on estimated material distribution.
- [MS I.33](https://wiktenauer.com/wiki/Liber_de_Arte_Dimicatoria) and [Fiore's one-handed material](https://www.wiktenauer.com/wiki/Fiore_de%27i_Liberi/Sword_in_One_Hand) provide comparative movement references. Neither documents a fight at Wharram Percy. [Modern practice footage](https://thearma.org/Videos/NTCvids/testingbladesandmaterials.htm) supplied timing observations. [motion.py](motion.py) measures image change and optical flow. It cannot measure contact force or identify impact time on its own.
- The gesture requests a pose. [A bid](#the-hand-and-the-arm) turns it into joint angles that the grip can carry. The seven coordinates of the weapon arm respond to gravity, contact, inertia, passive stops and 25 aggregate muscle paths. The design draws on [upper limb modelling](https://mobl.wordpress.ncsu.edu/files/2018/06/Holzbaur2005.pdf#page=4) and [force and velocity curves](https://opensimconfluence.atlassian.net/wiki/spaces/OpenSim33/pages/53674396/Characteristic%2BMusculotendon%2BCurves). The fitted angles, capacities, fatigue and controller gains are game parameters.
- Five digit controls drive the visible finger chains. Deep and superficial flexor paths cross [different hinges](https://pmc.ncbi.nlm.nih.gov/articles/PMC4981463/). Gripping changes the [wrist moment](https://pmc.ncbi.nlm.nih.gov/articles/PMC6755327/) and [wrist posture affects available force](https://pmc.ncbi.nlm.nih.gov/articles/PMC6920170/). Sixteen opposed contacts of fingers and thumb transfer impulses to the rigid sword, and [two more](#the-hand-and-the-arm) at the pommel and below the cross. Missing thumb opposition, slip or excess rotation can release it. A loose blade may miss, glance off or hit its former holder.
- Five samples under each boot bound support and available traction. [Extrapolated centre of mass](https://pubmed.ncbi.nlm.nih.gov/17935808/) informs the balance estimate. Gait targets and trunk motion remain controlled. A man who goes down becomes a [chain of solid segments](../../docs/engineering/motion/falling.md) that falls by its cause.
- The 8 mm rest-space field combines the fitted skin and clothing with internal tissue categories. Its closed surfaces are filled at load, so the body is solid. [A cut](#a-blade-in-a-body) does work on that tissue and [an injury](#what-an-injury-takes) follows from the area it parted. The field is an approximation of the body and the fitted cloth at rest. All of this is a game model. It has no clinical validation.
- Blood is a reduced fluid model on the fitted surfaces. Skin and steel hold it in cells of 1.25 mm, linen of 3 mm and wool of 3.5 mm, each with its real area. A cut bleeds by the skin, flesh and vessels that the edge went through. Beads cling, run and feed each other. Yarns draw blood along warp and weft until they are full, and garments that touch share it. Hems, fingers and the blade drip. Hair and eyes beside wet skin take on its colour. It stands on boards and stone, sinks into earth and dries from red to brown. Every microlitre is booked from the wound to the place where it lies. It moves in fixed steps on a thread of its own, so its look does not depend on the frame rate. The amounts are tuned by eye and make no medical claim.

## Repeatable checks

With the same `$pair` and a fresh output directory, run a six-second replay. The two optional environment variables record poses and compressed trace guides. Guide capture can consume considerable disk space. Omit both for a lightweight check.

~~~powershell
$dir = 'out/combat/review-01'
$env:ENGLANDRPG_COMBAT_POSES = '1'
$env:ENGLANDRPG_COMBAT_GUIDES = '1'
.\out\EnglandRPG.exe --showroom @pair --width 1280 --height 720 --validate --smoke-village $dir --mute
python tools/combat/guides.py $dir $pair[1] $pair[3] --label Showroom
~~~

[replay.py](replay.py) wraps the same run for any build, indoors or with `--village`, and records which rendering options were used on its command line. `--full` replaces the five quick cuts by four full swings, two from overhead, one from the right and one from the left. `--roam` walks and runs away at peace, comes back at a run with a swing from overhead and leaves again. Every act of the script keeps its own moment, so `--hz 144` replays exactly the same fight at another display rate. `--close outside`, `inside` or `rival` keeps the lens beside a sword hand.

[blood.py](blood.py) cuts either man at a chosen place and saves close pictures while he bleeds, drips and dries. The fight runs at its real rate and stands still while each picture settles, so half a minute of bleeding takes a few seconds.

~~~powershell
python tools/combat/blood.py out/EnglandRPG.exe out/combat/blood-01 --scene wool --village
~~~

`--scene` selects `linen`, `wool`, `face`, `arm`, `thigh`, `blade`, `moving` or `fall`. The sets `none`, `one` and `eight` give the cost of that many wounds in `blood.json`. There `thread_ms` is the work of the blood thread for each picture and `waited_ms` is how long the fight had to wait for it. The player wears linen alone and the opponent wool over linen. `--script` takes a file with your own cuts and cameras, in the form of the `script.json` that each run leaves in its folder. `--start 2.2 8.5 2.2 14` places the player in the lane of the settlement, facing along it. A fight normally begins on the grass beside it.

[wounds.py](wounds.py) opens, severs or breaks either man at chosen frames and holds a close camera on each place. `--case cuts`, `limbs`, `bones` and `parts` show one kind each, `moving` repeats the cuts during the five swings, and a JSON file sets any other places. Both manifests need `flesh.hgf` from step 4. The engine prints one line per wound with its size and the time it took to make. [How a wound opens](../../docs/engineering/motion/wounds.md) explains the parts and their limits.

~~~powershell
python tools/combat/wounds.py .\out\EnglandRPG.exe out/combat/wounds-01 --case limbs --resident $pair[1] --opponent $pair[3]
~~~

[guides.py](guides.py) uses Python, NumPy, Pillow and OpenCV. Inspect `zones.png` and `analysis.json` with the actual colour frames. The depth, reprojected motion and pose trails help locate suspect regions. Check the native frames before interpreting a visible-skin sample near a collar or cuff. Use `--village --third-person` in place of `--showroom` for the settlement. `ENGLANDRPG_COMBAT_SETTLE=1` extends capture to nine seconds. Timings with validation or readbacks do not measure live frame rate.

In the [configured build shell](../../docs/running.md#first-build), use the same manifests and a recorded full-grip run to enable the local tests.

~~~powershell
$env:ENGLANDRPG_PLAYER = $pair[1]
$env:ENGLANDRPG_OPPONENT = $pair[3]
$env:ENGLANDRPG_GRIP_POSES = "$dir/poses.ndjson"
$env:ENGLANDRPG_ARM_DUMP = 'out/combat/analysis-01'
cargo test --release --locked combat -- --include-ignored --nocapture
$dump = $env:ENGLANDRPG_ARM_DUMP
python tools/combat/loads.py "$dump/pair-60-100.ndjson" "$dump/pair-60-25.ndjson" --labels 'Full grip' '25% grip' -o "$dump/loads.png"
~~~

## One clock for the whole fight

[bout.rs](../../src/viewer/bout.rs) advances both men, their feet, muscles, blades and wounds together, 120 steps a second. A fast blade near anything it can touch divides each step into as many as 48 parts. Every key, press and drag keeps the time at which it reached the window and takes effect on the first step after that. A draw blends the two steps around its own time, so any display rate shows smooth motion without changing the fight. The view turns with the pointer at once. A pause shows the same moment until the clock resumes, and a stall never replays more than an eighth of a second.

`combat_ends_the_same_on_every_display` plays the same five swings at 30, 60, 75, 90, 120, 144 and 240 Hz and with three uneven sequences. The complete report and the final pose of both men must match exactly. It runs in the standard suite with two rounded stand-ins. The ignored version repeats it with the local fitted men. Equal results do not make the injury rules realistic.

## The hand and the arm

[sword.rs](../../src/people/sword.rs) keeps the wrist within the range of a living one, 20 degrees towards the thumb, 35 towards the little finger, 55 back and 38 forward. The fitted hands rest about 18 degrees away from a straight wrist. An earlier version counted the range from there and let a guard fold the wrist by 53 degrees.

The handle does not stay square across the palm. As the wrist turns towards the little finger, the lower fingers let the pommel up against the heel of the hand and the handle comes to lie slantwise, by as much as 31 degrees. The point then goes forward on an almost straight wrist. The [practice footage](https://thearma.org/Videos/NTCvids/testingbladesandmaterials.htm) shows the same hold. [digits.rs](../../src/people/digits.rs) has a fitted fist for three slants and blends them. Each bone of each digit touches the leather, and none sinks in by more than 3.3 mm, apart from one man's index finger at 6.4 mm.

[bid.rs](../../src/combat/arm/bid.rs) decides how fast the arm may be asked to move. At each step it adds up what the sword takes from the hand through its weight, its swing and the turn of the shoulders. It then asks the muscle paths what the forearm and wrist have left at that angle and speed. He speeds up no harder than that allows, and never so far that he could not stop at the end. A tired or wounded man therefore swings more slowly. The request also keeps the blade off his own legs, trunk and head. Muscles, gravity and contact still decide where the arm goes.

The trunk turns, leans and shifts within its own limits of speed and effort. An earlier version let a change of guard turn it by 50 degrees in a fiftieth of a second, which tore the sword out of the hand.

A cut in [form.rs](../../src/combat/stroke/form.rs) is a movement of seven joints from one place to another, each with the least jerk that such a way can have. The hips and the trunk lead, and then the shoulder, the elbow, the forearm and the wrist set off one after the other, as people throw and strike. For each of 16 directions 27 figures say where the arm is drawn to, where it runs out, how far each joint leaves the straight way, when each part sets off and how long it takes. Trunk and hips follow a rule from the way of the blade. [tables.rs](../../src/combat/stroke/form/tables.rs) holds four sets of them: quick cuts and full swings, with a light sword and with a heavy one. A search over simulated strokes chose them for speed, edge, direction, an easy wrist and a blade that spares its owner. How long real cuts take came from a [frame count of filmed ones](https://science-and-fiction.org/swordfighting/cuts.html), which is no scientific study. An earlier version blended a few poses of the hand, and the blade flailed between them.

A movement that begins while another is still going on takes over its speed and dies away without a jerk. He draws the sword from wherever it is, goes home at his ease and is on guard again.

`fitted_strokes_arrive_and_spare_their_owner` repeats the quick cuts from ten guards by both men, let go early and late. All 960 arrive, at 8 to 13 m/s with the edge within 24 degrees and the path within 23 degrees of the line asked for. With the heavy sword all 960 arrive at 5 to 9 m/s. No blade touches its owner and no sword leaves the hand.

For a full swing the trunk turns away, the hand goes up beside the head or out behind the shoulder, and the blade hangs down his back. It arrives with 29 to 59 J from his right, 30 to 41 J from overhead and 24 to 34 J from his left, where the arm lies across his own chest. A quick cut has 9 to 21 J. The weakest are those that rise steeply, with 12 to 25 J. There a full swing gains little, between two of the 16 directions sometimes nothing, and up to his right with the heavy sword nothing at all. On average it has 2.3 times the energy of a quick cut, and 2.6 times with the heavy sword. A run adds to that. The blade meets its target at 20.2 m/s where the same swings have 18.0 m/s from a stand, about a quarter more energy.

A heavier sword is drawn back more slowly and takes longer over the way. The heavy tables were found with the forfeited sword, which is twice as hard to turn about the hand. With any sword between the two he takes the nearer strokes and something between the two times.

**The pace.** An arm with a sword in its hand goes by a clock of its own (`pace` in [stroke.rs](../../src/combat/stroke.rs)). With a light sword it is 1.6 times as fast as that of his feet, and 1.3 times with one that is twice as hard to turn or with a long one. Every stroke keeps its shape and takes less time: a click bites after 0.31 s instead of 0.51 s. Speeds and joules in this guide are by the clock of the arm. He draws the sword and puts it away in his own time. The two figures were chosen for the feel of it and are C.

A known fault: with the forfeited sword one of the 16 directions, a cut that rises to one side, runs out into his own leg when he has held it back for long. The test names it.

A swing like this cannot stop behind the target. It runs out round him, and where it meets nobody the point stays clear of the ground. Four tests cover the full swings. `fitted_full_swings_use_the_whole_body` measures them in 32 directions, let go at six moments. `fitted_swings_at_random_keep_the_sword` pulls in 960 other directions, lengths and times with each of three swords. None is lost, six brush his own body and one misses. `fitted_swings_on_the_move_keep_the_sword` repeats 320 of them at a walk and at a run, and none loses the sword. `fitted_full_swings_hit_harder` strikes at the other man 72 times each way. Where he stands open a full swing leaves 19 J in him and hurts twice as much as a quick cut with its 10 J. At a raised guard 33 of the 72 get through, and 21 of the quick ones.

**What holds the sword.** A fast blade pulls hardest where the hand slows down. The pads of the fingers and the thumb alone threw it away in one full swing out of twenty. In a closed hand the pommel comes up against the heel, and when the blade falls back the handle meets the root of the thumb. [grip.rs](../../src/combat/sword/grip.rs) adds both contacts. Each bears up to 260 N, a chosen figure, less as the fingers loosen and nothing once they barely close. Past 30 degrees the handle jams between the fingers and the palm. People close the hand just before their own movement loads it, and so he grips up to three times harder for his own swing, as long as nothing else has touched the sword for a third of a second. When the blade is held by something, his arm gives way before his hand does. He can lose the sword to a blow against it, a cut into his arm or a hand without strength. `fitted_he_keeps_his_sword_through_many_strokes` strikes up to 16 times in a row, tired, hungry and into a body, 72 times over, and loses none.

A blow to the sword arm turns its joints. If the handle twists or slips too far in the fingers after that, the sword is lost.

A weaker man takes longer over the same arc, because a quarter of the force sets the blade off and stops it in twice the time. Every stroke tires him a little, a full swing more than twice as much as a quick cut, and he recovers when he rests. An earlier version asked him to stop a blade he could not stop, and a man at half strength threw his sword away in one stroke out of four. `fitted_hurt_men_strike_more_slowly` repeats the 960 strokes in growing pain. All of them arrive, at 9.2, 8.0 and 6.6 m/s, and no sword is lost.

**Both hands.** On a [long sword](../../docs/history/long-sword.md) the right hand holds the grip behind the cross and the left one below it, clear of the pommel. [How it was held](../../docs/history/long-sword.md#how-it-was-held) says why. The left arm is solved as a right arm in the mirror. It goes wherever the right one has the handle, and its shoulder goes forward and up when it reaches far. Together the hands make a couple, one pushing while the other pulls, and neither wrist has to turn the sword alone. The left arm gives up to 180 N, less the faster its hand goes and nothing at 6.5 m/s. That is a chosen figure. [second.rs](../../src/combat/arm/second.rs) adds its force to the sword at the place where it holds, and the arm's request counts on it.

A hurt left arm lets go below a quarter of its strength. Then, or with a torch in that hand, he fights on with one, and every stroke takes him longer. As he draws the sword the left hand still has the scabbard. It comes to the handle from in front of him, since the straight way from the scabbard would go through his belly.

A second search found the strokes and guards for both hands. They have the same 27 figures and the same rules, and besides those the left palm stays on the handle, both wrists stay easy, and hands and forearms keep out of belly, thighs and face.

All 320 quick cuts from ten guards by two simple bodies arrive, at 5 to 9 m/s. None touches its owner. A full swing of the two fitted men arrives with 54 to 70 J from his right, 70 J from overhead and 20 to 28 J from his left. Those that come steeply down from his left have 17 to 20 J and those that rise steeply 13 to 28 J. On average that is 38 J, against 34 J with the sword for one hand, and four times a quick cut with the same sword. Another 960 swings in random directions, lengths and times lose no sword and strain no hand. None touches his own body, and two miss.

He takes 1.7 times as long to wind up with both hands. Drawn back as fast as a short sword, a long blade fell behind his hands at the end of the way and folded the first wrist by up to 54 degrees, which nobody would do twice. Now it is at most 31. A quick cut needs no winding up and is as quick as before.

While his hips set off, the blade still goes back. In one quick cut out of eight it passes through the place of the man before him on that way. The tests count these and look at the cut that follows.

## A blade in a body

[cut.rs](../../src/combat/cut.rs) follows 175 places along the edge through the posed bodies, in steps of at most 4 mm for anything slower than 23 m/s. Every uncut cell costs energy, which comes out of the moving sword and the arm behind it. Nothing decides beforehand how deep a blow goes.

| Tissue | kJ to part a square metre |
| --- | --- |
| Skull | 33 |
| Other bone | 11 |
| Muscle, vessels, organs, soft tissue | 1.6, 1.2, 1.0, 0.7 |
| Skin and cloth, added to soft tissue in the same cell | 1.6, 0.7 |

The figures are tuned against whole sections of the two fitted bodies. They are not measured properties. Past about 65° from the cutting line the flat lands and only pushes. An edge opens skin only above 2.2 m/s and bone above 2.8 m/s, so a blade that merely rests on a limb does not cut in. Drawn along inside an open wound it goes on parting soft tissue. Cells that an edge has passed stay cut, and a second blow in the same place goes deeper.

The swordsman gives way when the blade stops inside a body or against the other sword, then draws it out along the cut. An edge that comes out the other side follows through. One blow can open an arm and the chest behind it as two wounds.

## What an injury takes

[response.rs](../../src/combat/response.rs) turns the parted area into bleeding, pain and the use of each limb.

- Bleeding follows the vessels, muscle and organs that were opened. Pain follows the blow and fades over half a minute. Both reduce strength gradually.
- Each limb and the neck compare the cut with the whole section of the fitted body at that height. Lost muscle weakens the joint and the grip. An upper arm, thigh or shin breaks once more than 36% of its bone is cut. A shaft notched that deep keeps roughly a quarter of its strength, estimated from the section left over and the toughness of bone, and hard work alone takes that much. A forearm, hand or neck holds up to 55%, because its bones hold each other. A limb whose section is parted is off. A nick in the top of the shoulder or a fingertip counts against the full section beside it, not against the last sliver of bone.
- The hand counts by itself. Each finger that is cut to the bone takes its share of the grip, and the arm stays as strong as before. With one finger gone he keeps about two thirds of his grip, with three gone hardly any.
- A man falls when his legs or his balance fail. A blow that opens the brain or breaks the neck ends the fight at once. The brain is the closed space inside the skull. A cut through scalp, face or jaw is painful and bleeds, but does not kill at once.

`fitted_limbs` sends a free sword of known energy straight across each limb. A 14 J flight cuts a fifth to a third of the way through the muscle of a forearm. At 34 J the forearm and the upper arm break and by 67 J they are off. A shin breaks between 23 J from the front and 67 J from behind, and is off at 104 J. A thigh breaks between 46 and 104 J and the neck at 104 J, and both stay on. A sword in flight leaves about half its energy in the limb. A fight rarely gets there. `fitted_blows` sends 72 quick cuts from every direction at a man who does not defend himself. Fifty land, most of them on the trunk, and leave 10 J on average. Two break a limb and four strike the sword out of his hand. Usually it takes a square hit or several cuts in one place.

`combat_small_changes_make_small_differences` repeats one fight 400 times, with each stroke at most one step late or one degree aside. That can turn a parry into a hit. The first man then ends with about 70% of his strength, and without it unhurt. Nobody falls. A man drops his sword only after a blow against it or a deep cut into the hand or forearm that holds it.

## Peace and fight

[alert.rs](../../src/combat/alert.rs) decides whether he is on guard. At peace his feet, his trunk and his free arm move as they do in the Village without a sword, and the blade hangs beside his leg with the point 16 to 51 cm above the ground. On guard he keeps his front to the other man on bent knees. A stroke that is under way always ends first.

Locked on, he stays on guard and keeps to that man, wherever the mouse goes and whoever else comes near. Without a lock he leaves when the other man has been more than 60 degrees off for a quarter of a second, or 6.5 m away. For the next two and a half seconds nobody draws him back in, unless he turns round sooner. The other man stays on guard while a raised sword or a man he is angry with is within four metres, and for four seconds after that. What happens does not depend on the display rate.

Two men who run into each other share their speed. One who runs into a standing man at 3.9 m/s goes on at 2 m/s and pushes him along as fast, and both stagger for a third of a second. With a sword in his hand he always keeps one boot on the ground below a run, at peace as well, and does not throw himself round. Before that he fell over when he turned sharply.

On a slope he pushes off and brakes no harder than dry ground would let him, and his boots slide where wet grass gives him less. He lifts the point when the ground rises before him. The sword hand and the point feel the ground as it is. An earlier version took every three metres of sloping ground for a flat block as high as its highest corner, which struck the sword out of his hand. While he holds the sword, posts and walls do not stop its handle, so nothing pulls it from him as he walks past a bush.

The tests are in [combat/tests/peace.rs](../../src/combat/tests/peace.rs) and [viewer/bout/tests/peace.rs](../../src/viewer/bout/tests/peace.rs). In one of them each man walks, runs, stops and turns at random fifty times for ten seconds, from level ground to a bank of 27 degrees, and nobody falls or loses his sword. `fitted_men_roam_the_village_and_hardly_ever_trip` does the same at 200 places of the real Village. He tripped at one of them. That happens on banks steeper than 30 degrees and where he runs off a ledge as high as his knee. When he turns about at a run downhill he drops into a deep crouch for a moment, with the hips up to 38 cm lower.

Outside the living Village there is no scabbard, and he carries the bare sword.

## The other man

[opponent.rs](../../src/combat/opponent.rs) sees a stroke about a fifth of a second after the arm is drawn back. He then decides once whether to meet it, less often when he is hurt. He is a neighbour and no soldier: he meets about one stroke in five on purpose, and rests a second or more after each of his own. After a parry he needs a third of a second before he answers. He steps in to 1.3 m to strike, waits at 2 m, circles a little, and stays well away when he is badly hurt or has lost his sword. The player comes that near by himself with a stroke, also after a man who goes back before him. He uses the same gestures, limits and blade as the player, and nothing awards him a hit or a parry.

A raised guard turns towards the side the cut comes from, for either man. Its eight arms were found by a search over simulated blows between the fitted men, with the wrist close to straight in all of them. He goes from one to the next by the shortest way through his joints. `fitted_guards_spare_the_wrist` tries every change, and the wrist never bends more than 17 degrees. `fitted_parries` sends 72 cuts from every direction and three distances at a man who sees them all, each at three moments of his sway. Of the 216 the guard stops 165 without a scratch and 10 more that still touch him, 22 strike him and 19 pass him by.

He hurries only to strike and to cover himself. After a cut he brings the blade home with two thirds of his strength and still brakes with all of it. At full haste the sword turned in his hand, flung the wrist to its stops and could swing round behind his own head.

In the fighting stance one boot now stays down through every change of direction below a run. A man who began to step while the other boot was still settling used to lift both, sink and fall unhurt.

## In the village

With `--live` everybody who has a body and an anatomy can stand against him. The duel still has two places, and the player has the first. [fight.rs](../../src/viewer/living/fight.rs) gives the second to whoever he faces with a drawn sword: up to 8 m away and up to 52 degrees beside the middle of his view, the nearest first. Somebody with a reason of his own is named in `parish.fight.wants`. He gets the place at once and comes on guard within four metres. The place changes between two pictures, and only while nobody fights. In `whoever_he_faces_stands_against_him` nobody moves by a tenth of a millimetre in that picture, and no joint turns by more than 0.011 rad, at 30, 60 and 144 pictures a second.

What a man has suffered is his: wounds, blood, strength, his sword and what has become of it. He takes all of it along when somebody else has the place, and goes on bleeding. Nobody dies on his feet there, because nothing would let him fall. Everybody who can be opened has parts of his own for that from the start. They share one store of points and faces on the card ([spare.rs](../../src/scene/spare.rs)) and take from it only what their wounds need. The blood on skin, linen, wool, leather and blade goes by rooms, and there are 32 of them (`scene::ROOMS`). A room costs nothing before somebody bleeds in it. If still more people bleed the nearest have the rooms, and whoever is struck always gets one.

**Bare hands.** Nothing has to be drawn for them. A click is a blow at whoever he faces within 2.6 m, and the first one gives that man the place. Whoever was struck strikes back with his fists, and takes the sword at his side only when he has been called against the player or when the player has drawn his own. After four to nine good blows to the head in a row he goes down, gets up again as from any other blow and goes on. With pauses between them he gives up in the end. Each time that he has gone down he has enough sooner. Nobody dies of a fist. While the right button is down both forearms stand before his face. A fist that meets them does little, a blade cuts them, and a click strikes out of it with one hand. As long as a man whom he has felled gets up again he stays on guard with his front to him. With a torch in his left hand he strikes with the right one. Whatever somebody asks him for, a blow is a no, and it counts against whoever it meets. Only when he is kept or bound he cannot strike. [Fists](../../docs/engineering/fists.md) says what was measured on people and what the game does with it.

**Several at once.** Everybody in `parish.fight.foes` who is within 4.5 m goes at him, seven beside the one in the place at the most ([ring.rs](../../src/combat/ring.rs)). The duel moves them with the same 120 steps a second, and folk.rs gives them to it and takes them back just as they stand. They stand round him in a loose ring 1.3 m away and about a metre from each other. Two of them come in at the same time, or three if there are at least four, nobody strikes past somebody else, and never more than two blows begin within half a second. Every fist counts, his and theirs. Whoever has a sword has the place, because blades meet only there. When the player strikes with his own sword the man whom he faces has it at once, and the other one takes it again afterwards. Without a sword they go in at a drawn one only from the side or from behind. When he goes away they come after him, at a walk with their fists up, or at a run. When he lies there or gives up they strike no more. Locked on, a push of the mouse to one side goes over to the next man on that side. These limits are C.

**Giving up.** [mercy.rs](../../src/combat/mercy.rs) is the same for both. The player holds `Z` for half a second. He lets the blade sink, holds it away from him, looks at it, opens his hand and shows both hands beside his shoulders. The sword falls after 0.97 s and lies 41 to 47 cm from his feet, with three swords and three pairs of statures. His empty hand is up after 1.0 s and the other one after 1.7 s, and the wrist never bends more than 17 degrees while he holds the sword. The other man holds back a cut that is on its way and begins none while the blade sinks. He lowers his guard when he sees both hands, and puts his sword away. Then the hands come down. As long as the sword has not fallen a tap of `Z` takes it all back. Afterwards he has to bend down for it.

A neighbour gives up when the player stands on guard within 2.8 m of him and he has no sword, less than 62% of his strength, or a fifth of his blood gone. The player lowers his guard by himself 1.4 s later. These limits are C.

**Blades of wood.** Two who have agreed on a bout with them have one each in the hand as soon as their talk is over ([waster.rs](../../src/combat/waster.rs)). It is moved by the same arm, the same strokes, guards and binds as a sword, with the figures of its own model in [wasters.json](../../fixtures/arms/wasters.json): 0.36 kg of ash that balances 14 cm before the cross. No scene has parts of it for everybody. The two that there are lie among the small things and go where the fight has them. His own sword hangs at his side meanwhile, and nothing of the bout is saved.

It parts nothing, whatever its edge or its point meets. The same contact pushes back as at a blow with the flat, and [knock.rs](../../src/combat/response/knock.rs) makes pain of the joules that are left in him, and on the head a moment without his senses. A neighbour gives up when pain has taken 36 to 54% of his strength, and whoever is struck again with half of it gone goes down. These figures are C. When it is over each of them lowers the blade, holds it away from him and opens his hand. It falls and lies there until nobody sees it.

`Opponent::hard` says how hard the other one comes, from nothing to one. With less he rests longer after each stroke, draws back for longer before the next, reads fewer of the player's and has less strength in his own. With one nothing about him changes.

Whoever is after him because he has killed somebody ([hunt.rs](../../src/viewer/living/law/hunt.rs)) strikes at him even when his hand is empty, until he gives up or lies on the ground. Whoever has a sword gets the place against him, and everybody else goes at him with his fists.

**Hunger.** What he has eaten and slept counts here too ([body.rs](../../src/parish/body.rs)). Of the first hours he feels nothing. Fourteen hours after a full meal and twenty hours after a full night he has 64% of his strength, and his quick cuts have 8.7 J on average instead of 14.6 J (`combat_a_hungry_man_cuts_less_hard`).

Where a fight is only a fight none of this happens. In the village `parish.fight.news` says for one picture who struck, wounded, disarmed, felled or killed whom and who gave up, and `gave_up` holds everybody whose arms are still on the ground or whose hands are up. The law reads both.

The tests are in [combat/tests/mercy.rs](../../src/combat/tests/mercy.rs), [combat/tests/places.rs](../../src/combat/tests/places.rs) and [living/fight/tests.rs](../../src/viewer/living/fight/tests.rs). Several at once are in [combat/tests/ring.rs](../../src/combat/tests/ring.rs) and [living/fight/tests/ring.rs](../../src/viewer/living/fight/tests/ring.rs). A blade meets only the man in the place and goes through all others, and a man who is hurt does not limp once nobody fights with him any more.
