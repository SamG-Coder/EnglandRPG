# How a wound opens

A blow in the optional sword fight parts the skin and the clothes and shows what lies below: skin edge, fat, muscle, vessels and bone, each where this man has it. A limb can come off and a bone can break. The [flesh module](../../../src/combat/flesh.rs) makes the geometry when it is needed. The ordinary Village never loads or runs any of it.

This is a reduced game model of injuries like those in the graves of Visby (1361) and Towton (1461). It makes no medical claim.

## Three kinds of injury

| Call | What it does |
|---|---|
| `open(man, &wound)` | Parts skin and cloth along one `Wound` and builds the cavity below. Call it for every wound on every step. Each one opens once, when the blade has stopped going deeper. One blow may open several parts of the body |
| `sever(man, joint, [point, normal], push)` | Cuts through any part of an arm or a leg, or through the neck. Close to the trunk the plane is turned until it comes out in the armpit or the crotch. Both ends get their cross-section and the loose part falls with its clothes, and with the sword if the hand still held it |
| `fracture(man, joint, point, turn, through)` | Lets a limb bend where its bone broke. The ends hinge on each other at `point`, for a cut the deepest place that the edge reached. With `through` the near end tears the skin on the outside of the bend |
| `yielding(joint, inward, degrees)` | The turn of a bone that gives way to a blow. A neck gives half as much, or the chin would sink into the chest |
| `advance(&fighters, dt, &footing)` | Moves loose parts and takes in finished geometry. Once per step |
| `apply(&mut pose, behind)`, `sword(man, whole, held, &pose, behind)` | Put wounds, loose parts and a sword that went with its hand into the drawn pose |
| `reset()` | Whole bodies again |

Points and directions are in the bind pose and in metres. The caller decides when a limb is through, when a bone breaks and what the man can then no longer do.

A blow that breaks a bone is a wound too. Call `fracture` when it breaks and `open` as for any other wound. The cut then opens further and shows both ends of the bone, cut clean in front and torn behind. A blow that takes a limb off needs only `sever`. The wound it started with is left out.

## Where the inside comes from

`tools/combat/flesh.py` turns the registered HumanGenProc meshes of each man into a field with cells of one millimetre: bones, 615 muscles and tendons, vessels and nerves, organs, the discs of the spine, and the distance to his own fitted skin. Every muscle keeps its number and the direction of its fibres. The file is `flesh.hgf` beside his manifest, 160 to 180 MB. It is private and stays out of Git. Bake it again whenever the body, its hair or its fit changes.

A wound reads and unpacks only the bricks around it. A few milliseconds before that, when the first blow starts, the worker thread reads the full-detail meshes of the clothes that may be hit.

## How a cut is made

1. The plane of the blade is followed along the skin until its edge came out again.
2. The faces around it are lifted out of the body, divided down to about half a millimetre at the cut, split and drawn apart. The movement depends on the position alone, so both sides of a texture seam stay together and the untouched skin around it still fits.
3. The walls of the cavity take colour, relief and wetness from the field. Muscles draw back further than fat, and the blade leaves a notch where it met bone. It also leaves a thin wash of blood, a few streaks and a little at the bottom. More would hide the tissue, because light only comes in through the lips. What wells up later belongs to the [blood effects](../../../src/combat/blood.rs). Where a later cut bares the same bone, the earlier one keeps showing it.
4. Each garment above opens a little wider than what lies below it. Woven cloth leaves the ends of its threads, along warp and weft. Leather keeps its shape.
5. The original faces are hidden and the new ones go into a reserved range of the scene. Nothing visible is replaced by something simpler. A later wound takes over the places of the faces it replaces. Once a man has many heavy wounds the new faces grow larger, and the last fifth of the range is kept for limbs. A wound that still does not fit is made again in larger faces.
6. Hairs near the cut move with their roots, and those that the blade crossed end there. The scene leaves out the hairs that his clothes hide, so the wound counts the rest the same way.

A severed part uses the same steps with a plane right through. Bone leaves a smooth face and a ragged spur where the last of it snapped. A broken bone keeps its near end straight while skin, muscle and cloth share the bend over a few centimetres. The tear in the skin follows from where the straight bone goes through the bent limb.

## Loose parts

A loose part is one rigid body with the volume, mass and inertia that its own skin and section enclose. It takes over the speed that the limb had, and the push of the blow at the place where the blade went through. Points all around it touch the ground of `Footing` and the shins and boots of both men.

Hose and boots keep the shape they had at that moment. A sleeve has slack. One loop of its cloth, halfway along, hangs around the arm, lies down on it and folds up on the ground. It cannot slip through the arm, however fast that tumbles. The rest of the sleeve follows that loop as far as it stood off the skin, straight in or out, so the arm never comes through it.

A foot on a loose leg cannot hold it upright, because nothing keeps the ankle stiff any more. The ground pushes only along a line through the ankle, so the leg falls over. The sword stays in the hand until the hand is off, also when the fight has already let go of it.

## In the renderer

New points are bound to the same joints as the skin around them, or to the same cells of a sewn garment, so a wound moves with the body in the ordinary GPU deformation. A loose part has rows of its own behind the 53 joints, and its sleeve eight more. Only points that follow other rows from then on are sent again: most of a severed head goes on with the joint that it always had. Structures are built anew only in the frame where faces change, and a loose part sorts them again while it falls. Exposed tissue has its own material layer, `FLESH_LAYER`, for whoever wets it.

All of this sits behind the same specialisation constant as the blood stains. Without a second fitted man the shaders, the vertex buffers and the acceleration structures are what they were before.

## What it costs

Measured on an RTX 5080 with both men in one showroom view at 2560 by 1440, rendered frames only. The median frame took 13.5 ms without a wound, 13.4 with one, 13.5 with eight, and 15.9 once an arm and a leg had come off. A second round, with another program on the card, gave 15.8, 15.7, 13.6 and 14.4 ms. Open wounds cost nothing that these runs can show, loose parts 1 to 2.5 ms, and the one frame in which a wound arrives 1 to 5 ms.

A thread of its own shapes each wound in 12 to 320 ms, 822 ms at worst. Until then only the blood shows. New points and faces lie in one store for everybody. It has 320,000 points and 600,000 faces, and 160,000 points and 300,000 faces more for each man. That is 131 MB for the six of the Village and 66 MB for two.

With the constant of the fight off, 28 of the 31 shader modules are the same program as before. One differs by moves that do nothing, and two small ones for the neural renderer hold a longer table of layers. The timing of the ordinary Village settles nothing: 21.8 and 21.9 ms before, 24.4 and 23.0 ms after, while one and the same build differs by up to 15 percent between runs.

## See it

[wounds.py](../../../tools/combat/wounds.py) triggers every case at chosen frames in the hidden showroom or Village and keeps close views.

~~~powershell
python tools/combat/wounds.py target/release/EnglandRPG.exe out/combat/cuts-01 --case cuts
python tools/combat/wounds.py target/release/EnglandRPG.exe out/combat/limbs-01 --case limbs --village
~~~

`cuts`, `limbs`, `bones`, `parts` and `moving` are for looking. `none`, `one` and `eight` are for measuring. A JSON file can hold any other case.

## Limits

- A loose part meets the ground, shins and boots, but no walls and no other part of a body.
- It is stiff, a whole arm or leg too. Of its clothing only a sleeve below the elbow still sinks onto the arm.
- A bone that lies deep in muscle, like that of the thigh, bends inside the limb and does not come through the skin, also when `through` asks for it.
- A wound that grows again after it has opened keeps its first size.
- One man can take up to 520,000 new points, as long as the store has them. After many severed limbs a wound can stay closed for lack of them, and the console then says so.
- A cut that starts within 12 mm of an earlier one does not open.
- The hair of the head does not part above a wound.
- The bodies have no skin below the braies, from the hips to the groin. A blow there opens nothing and leaves only the blood marks.
- Hairs that the clothes had covered stay missing where a cut bares the skin.
- Vessels show in the section as colour and a hollow. They are not tubes that stand out.
- A trunk cannot come apart, and a sword of 0.745 kg could not do it.
