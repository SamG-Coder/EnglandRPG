# EnglandRPG · project handover

## Start here

Continue EnglandRPG as an original, historically grounded single-player RPG set at **Wharram Percy in the Yorkshire Wolds, September 1368**, in the reign of Edward III. The long-term aim is a convincing working settlement where actions have lasting consequences. Kingdom Come 1 is the quality reference for scale, materials, light, sound and physical presence. Create original English assets and systems.

This is the state of the evening of 23 December 2026. Fitted men can fight, four working days can be played, and the story is written down. In [the living village](systems.md) a clock goes on by itself: people have their day, he can eat, sleep, trade, change his clothes and put on armour, and what he does to others has consequences. The next stage is [more people at once](more-people.md). One man costs a third of what he did, and what makes a crowd possible has not been built yet. **The owner directs what comes next.** Leave the two character and clothing agents paused unless the owner asks to resume them. Before editing, check the current branch, worktree, recent commits and upstream. Keep local changes, fitted people and evidence intact. If the branch has moved, verify this account against current source.

## Read in this order

1. [Original commission](../brief.md), [production gates](plan.md), [asset standards](assets.md) and [asset register](../../assets/registry.json).
2. [Setting](../history/setting.md), [place](../history/place.md), [people](../history/people.md), [sources](../history/sources.md), [ground atlas](../history/atlas/README.md) and [reference plates](../history/plates/README.md). Mark each claim E for evidence, R for reconstruction or C for creative choice. Keep named uncertainties open. A period analogue can support an interpretation without establishing local ownership.
3. [Build and controls](../running.md), [engine](../engineering/engine.md), [transport](../engineering/transport.md), [motion tests](../engineering/motion/README.md), [site status](../engineering/holding/README.md) and [walking checks](../engineering/holding/walk-review.md).
4. [Fitted characters and clothing](../../tools/people/README.md) and [combat, references and reproduction](../../tools/combat/README.md). Earlier production notes describe the state on their own dates. The optional fitted characters and combat prototype came later.
5. [The story](../story/README.md), [five scenes written out](../story/scenes.md), [everybody who lives in the village](../story/residents.md) and [work, money and swords](../story/work.md).

## What is in the project

| Area | Current state and code |
|---|---|
| Engine and rendering | Windows x64 first. Custom native Rust, Vulkan ray queries, scene acceleration and real-time path tracing. Keep path tracing central. Start with `src/main.rs`, `src/scene`, `src/accel`, `src/renderer`, `shaders` and `build.rs`. Test motion, fine occlusion, instant light changes, off-camera shadows and denoising in both [Studio](../engineering/studio.md) and the Village. |
| Presentation | `src/dlss`, `src/nvidia`, `src/present`, `src/viewer` and `src/menu` handle reconstruction, presentation, input and settings. The [gallery](../images/README.md) uses DLSS 4.5 Quality, Preset M, Ray Reconstruction and Neural Rendering off. At 2560 × 1440 the trace is 1707 × 960. Match display aspect. Only the RTX 5080 has been tested. Reflex and Frame Generation up to 6× depend on Streamline, hardware, focus and runtime. Report actual activation and rendered FPS separately from generated presents. Keep experimental reconstruction off the main menu. |
| World | `Village.cmd` opens first person on West Row. Four houses, two barns, oven shelter, St Martin’s church, pond and landscape share a continuous surface. A 398 × 492 m bounding rectangle includes blocked ground. The wider 8 km surround supplies the horizon. Keep [survey and interpretation](../engineering/holding/landscape.md) distinct. Inspect roads, wet margins, grass, trees, distant strips and thresholds at eye height. Use BlenderCLI for geometry and TreeGen for trees. |
| Weather and sound | `Rain.cmd`, [weather](../engineering/holding/weather.md) and [sound](../engineering/holding/sound.md) cover showers, wetness, shelter, rain audio and surface footsteps. Check the indoor transition and listen during movement. Keep `Studio.cmd` for light experiments and `Walk.cmd` for the guided motion study. |
| Characters | `ThirdPerson.cmd` uses the separate single-resident fit. Preserve the approved full HumanGenProc model and visual identity. The optional adult men use separate fitted clothes. English 1 wears linen. English 6 wears a belted blue wool cote over linen, grey hose and waxed boots. For the working days there are two more, English 8 in brown as the smith Nicholas and English 10 in grey as Alan, a neighbour. For the living village there are English 9 as the constable Henry Rogerson and English 5, hooded and with a purse, as the grave Richard Dobson, while English 6 is the carter John Carter. These are illustrative residents. Preserve the separate cloth meshes, joint binding and model notices. Upstream generator fixes belong in a HumanGenProc pull request. Keep character-specific choices here. |
| Interaction | The [production plan](plan.md) starts with a borrowed vessel, hill, gate, common oven and witnesses. The existing gate and bread trials cover only a portion of that design. [Four working days](../story/work.md#the-first-playable-piece) add a wage and one purchase. The [living village](systems.md) saves itself, knows what belongs to whom, keeps debts, and remembers who saw or heard of a deed. The errand with the vessel, its agreement and a lasting remedy are still ahead. Keep expansion, horses, wider travel and voiced scenes behind their evidence and quality gates. |
| Story and people | The scenes, choices and outcomes are data in `assets/story/arc.json`, the ninety-five villagers in `residents.json`, work and prices in `work.json`. `python tools/story/check.py` walks the story 4000 times, `people.py` beside it tests the villagers and `ledger.py --check` the sums. With `--mutate` each of them plants faults and must find them. Change the data first and then the documents. Its people, prices and rules of law are in the living village. None of its scenes is in the game yet. |
| Living village | `--live` with a [cast of fitted men](../running.md#the-living-village). `src/parish.rs` holds the state and knows no graphics, `src/viewer/living.rs` runs it, `assets/life` holds things, places, hours and lines. [What works and what is missing](systems.md#how-far-they-are). |

The formal roadmap still has **2B open**. There are 2C, craft, place and body trials. The owner requested a separate combat experiment ahead of the wider gameplay sequence. The newer work does not close earlier gates. Keep the default Village and ordinary third-person walk independent of the pair. The number of people grows because the owner asked for it on 23 December. Sheep still wait until the site reviews are accepted.

## Latest experiment and next diagnostic

The showroom and optional Village encounter share the same two actors and sword simulation. Read `src/combat.rs`, `src/combat/arm`, `src/combat/sword`, `src/combat/support.rs`, `src/people/sword.rs`, `src/people/fall.rs` and `src/viewer/combat_review.rs`. The two men meet at peace. The player starts a fight, stays locked on or not, and leaves it [by looking away](../../tools/combat/README.md#peace-and-fight). While the button is held the sword follows the mouse, and on release it cuts back the other way. A long pull winds up a full swing with the whole body, and a run goes into the blow. The rig requests the pose and the arm, opposed fingers and sword loads constrain it. A fitted contact field drives strike reactions, marks, droplets and collapse. Muscle and injury behaviour is a reduced game model. Torso and gait use controlled animation. The [showroom guide](../../tools/combat/README.md) gives commands and limitations.

**The outcome no longer depends on the display rate.** At `cd86d80` the same five strokes left the second man standing at 30 and 90 Hz and felled him at 60 and 120 Hz. Two causes each flipped the result: input waited for the next draw, and the player walked once per draw. The fight now runs on [one fixed clock](../../tools/combat/README.md#one-clock-for-the-whole-fight) with timed input, and a standing test requires identical reports at seven rates and in uneven sequences. The sharp injury threshold behind that split is gone as well. A cut now spends its energy on solid tissue and [an injury follows from the area parted](../../tools/combat/README.md#a-blade-in-a-body). In 400 nearly equal fights the second man's strength varies by a few percent and he never falls by chance.

1. Keep every fight system inside the shared step. It may read the step length it is given, never the frame time or the wall clock.
2. Blend poses, blades and droplets only for display. Rerun the equal-outcome test after any change to contact, footing or injury.
3. Recheck a normal grasp, no thumb opposition, low grip, disabled wrist, one unsupported leg and low traction. Test misses, genuine parries, falls on slopes, a loose sword that misses or hits its owner, delayed loss and immediate collapse. Inspect layered elbows and hems during deep flexion and floor contact. The strength controls are on the command line and on the **Fight physics** page of the pause menu.
4. Review colour, depth, motion trails and heat zones over a sequence. Compare front, side, rear and close views in dry and wet light. Use reference photos and clearly labelled ImageGen comparisons to identify problems. Only the native frames establish the result in the game.

### Speed

Milliseconds for a rendered frame at 2560 × 1440, DLSS 4.5 Quality, Preset M, without generated frames. RTX 5080 with driver 616.64 and Ryzen 9800X3D, three runs of 720 frames after 60 warm ones on a quiet card, measured with [bench.py](../../tools/bench.py).

| Case | `cd86d80` p50 | p95 | p99 | `7108563` p50 | p95 | p99 |
|---|---:|---:|---:|---:|---:|---:|
| Village fight | 26.4 | 27.1 | 27.5 | 18.8 | 20.9 | 26.2 |
| Village walk | 18.9 | 22.6 | 25.9 | 14.9 | 17.4 | 17.6 |
| Village with one man | | | | 18.7 | 19.8 | 21.3 |
| Showroom fight | | | | 15.0 | 17.0 | 24.4 |
| Village fight, Neural Rendering at 50% | | | | 26.6 | 28.6 | 33.2 |
| Village fight at 1920 × 1080 | | | | 13.2 | 15.3 | 20.5 |

The walk takes the same route in both builds. The fight has the same script, but its rules have changed, so the blows differ. At 1920 × 1080 the fight needs 13.7 ms of GPU time at p95, within the 16.7 ms of [the plan](plan.md), and the processor 4.5 of its 8 ms. A steady 60 rendered frames a second at 2560 × 1440 is not reached. Tracing takes about half of the GPU time.

A third man in the picture adds 1.2 ms to the median frame of the Village fight and about 1.8 ms at p95. While he is far away or out of sight he adds nothing that can be measured. Nicholas has much more hair than the man in blue, and the same fight against him takes 20.2 ms instead of 18.8.

### Still open

- Full swings carry 40 J on average and 56 J at best. Cuts seldom reach a leg, and rising cuts stay weak. On the move about one full swing in 320 loses the sword.
- A man can fall on banks steeper than 30° and when he runs off a knee-high ledge. Whoever goes down in a fight does not get up again.
- Skin can show in small patches in the folds of the armpit, and linen through the wool there. The wool and the linen move as one cloth. Wet linen does not cling.
- Severed parts are stiff. Single fingers do not come off, hair does not part above a wound, and the walls of the showroom do not stop a falling man.
- The sword has a scabbard only in the living village. In the working days it changes hands while the picture is dark, and the gate swings without a hand on it. Three of the four days are much alike.
- William is 23 in the story, and the approved figure looks about forty. The owner has to choose between a younger head and an older William.
- In the living village one man fights at a time. The blade goes through everybody else, and the camera through all of them. Whoever is hurt does not limp once somebody else stands against the player, and nobody dies then.
- Women and children have no bodies, because the owner wants men only until the characters are approved. That leaves 29 of the 95.
- Richard's sleeve has little room between arm and ribs. Small grey teeth show along the hem of his hood from closer than 0.6 m.
- With an arm raised the quilted coat gapes by about 3 cm, and the mail bunches above the strap. The hanging sword goes through the mail. When he wears the mail over the shirt alone, a strip of shirt shows below the strap.
- At night without a moon it is nearly black outside, so that he needs a torch. On the way past a hearth the eyes swing a little before they are at rest.
- People can stand inside a few solid things in the Village. That fault is older than the fight.
- No real photographs of skin, linen, wool or blood were at hand for comparison. Landscape and church were compared with the [study plates](../history/plates/README.md).

## Working conventions

- Use PowerShell 7 and check available disk space before generating captures. `out/` contains local runtimes, generated scenes, fits and evidence. Inventory before any cleanup. Keep third-party binaries, private source assets, raw video, local paths and generated residents out of the public MIT repository. Check [NOTICE](../../NOTICE.md).
- Preserve visual quality, features and approved models. Ask before changing art direction. Prefer reusable, measured changes. Pair the live Village check with ordinary first-person and one-resident regression passes. Keep SDK and experimental toggles explicit.
- Run `cargo fmt --check`, `cargo clippy --release --locked --all-targets -- -D warnings`, `cargo test --release --locked` and `python -m unittest discover -s tools/people` in the configured shell. Run fixture-dependent checks separately. For performance claims, use the route protocol in [the plan](plan.md), including 60 warm frames, at least 600 timed frames and three runs. Report cold load, p95, p99 and memory alongside visual evidence.
- Commit verified stages with clear limitations. Distinguish local code, built executable, native playback, a push to the remote and actual acceptance. A successful smoke run does not establish final visual quality, historical approval or live FPS.
