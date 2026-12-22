# EnglandRPG · project handover

## Start here

Continue EnglandRPG as an original, historically grounded single-player RPG set at **Wharram Percy in the Yorkshire Wolds, September 1368**, in the reign of Edward III. The long-term aim is a convincing working settlement where actions have lasting consequences. Kingdom Come 1 is the quality reference for scale, materials, light, sound and physical presence. Create original English assets and systems.

This is the two-resident combat checkpoint. **Work is paused.** Wait for the owner's next direction. Leave the two character and clothing agents paused unless the owner asks to resume them. Before editing, check the current branch, worktree, recent commits and upstream. Keep local changes, fitted people and evidence intact. If the branch has moved, verify this account against current source.

## Read in this order

1. [Original commission](../brief.md), [production gates](plan.md), [asset standards](assets.md) and [asset register](../../assets/registry.json).
2. [Setting](../history/setting.md), [place](../history/place.md), [people](../history/people.md), [sources](../history/sources.md), [ground atlas](../history/atlas/README.md) and [reference plates](../history/plates/README.md). Mark each claim E for evidence, R for reconstruction or C for creative choice. Keep named uncertainties open. A period analogue can support an interpretation without establishing local ownership.
3. [Build and controls](../running.md), [engine](../engineering/engine.md), [transport](../engineering/transport.md), [motion tests](../engineering/motion/README.md), [site status](../engineering/holding/README.md) and [walking checks](../engineering/holding/walk-review.md).
4. [Fitted characters and clothing](../../tools/people/README.md) and [combat, references and reproduction](../../tools/combat/README.md). Earlier production notes describe the state on their own dates. The optional fitted characters and combat prototype came later.

## What is in the project

| Area | Current state and code |
|---|---|
| Engine and rendering | Windows x64 first. Custom native Rust, Vulkan ray queries, scene acceleration and real-time path tracing. Keep path tracing central. Start with `src/main.rs`, `src/scene`, `src/accel`, `src/renderer`, `shaders` and `build.rs`. Test motion, fine occlusion, instant light changes, off-camera shadows and denoising in both [Studio](../engineering/studio.md) and the Village. |
| Presentation | `src/dlss`, `src/nvidia`, `src/present`, `src/viewer` and `src/menu` handle reconstruction, presentation, input and settings. The [gallery](../images/README.md) uses DLSS 4.5 Quality, Preset M, Ray Reconstruction and Neural Rendering off. At 2560 × 1440 the trace is 1707 × 960. Match display aspect. Only the RTX 5080 has been tested. Reflex and Frame Generation up to 6× depend on Streamline, hardware, focus and runtime. Report actual activation and rendered FPS separately from generated presents. Keep experimental reconstruction off the main menu. |
| World | `Village.cmd` opens first person on West Row. Four houses, two barns, oven shelter, St Martin’s church, pond and landscape share a continuous surface. A 398 × 492 m bounding rectangle includes blocked ground. The wider 8 km surround supplies the horizon. Keep [survey and interpretation](../engineering/holding/landscape.md) distinct. Inspect roads, wet margins, grass, trees, distant strips and thresholds at eye height. Use BlenderCLI for geometry and TreeGen for trees. |
| Weather and sound | `Rain.cmd`, [weather](../engineering/holding/weather.md) and [sound](../engineering/holding/sound.md) cover showers, wetness, shelter, rain audio and surface footsteps. Check the indoor transition and listen during movement. Keep `Studio.cmd` for light experiments and `Walk.cmd` for the guided motion study. |
| Characters | `ThirdPerson.cmd` uses the separate single-resident fit. Preserve the approved full HumanGenProc model and visual identity. The two optional adult men use separate fitted clothes. English 1 wears linen. English 6 wears a belted blue wool cote over linen, grey hose and waxed boots. These are illustrative residents. Preserve the separate cloth meshes, joint binding and model notices. Upstream generator fixes belong in a HumanGenProc pull request. Keep character-specific choices here. |
| Interaction | The [production plan](plan.md) starts with a borrowed vessel, hill, gate, common oven and witnesses. The existing gate and bread trials cover only a portion of that design. Save/load, ownership, obligation, testimony and lasting remedies are still ahead. Keep expansion, horses, wider travel, trade and voiced scenes behind their evidence and quality gates. |

The formal roadmap still has **2B open**. There are 2C, craft, place and body trials. The owner requested a separate combat experiment ahead of the wider gameplay sequence. The newer work does not close earlier gates. Keep the default Village and ordinary third-person walk independent of the pair. Avoid expanding the population or adding sheep before the current character and site reviews are accepted.

## Latest experiment and next diagnostic

The showroom and optional Village encounter share the same two actors and sword simulation. Read `src/combat.rs`, `src/combat/arm`, `src/combat/sword`, `src/combat/support.rs`, `src/people/sword.rs`, `src/people/fall.rs` and `src/viewer/combat_review.rs`. While the button is held the sword follows the mouse, and on release it cuts back the other way. A long pull winds up a full swing with the whole body. The rig requests the pose and the arm, opposed fingers and sword loads constrain it. A fitted contact field drives strike reactions, marks, droplets and collapse. Muscle and injury behaviour is a reduced game model. Torso and gait use controlled animation. The [showroom guide](../../tools/combat/README.md) gives commands and limitations.

**The outcome no longer depends on the display rate.** At `cd86d80` the same five strokes left the second man standing at 30 and 90 Hz and felled him at 60 and 120 Hz. Two causes each flipped the result: input waited for the next draw, and the player walked once per draw. The fight now runs on [one fixed clock](../../tools/combat/README.md#one-clock-for-the-whole-fight) with timed input, and a standing test requires identical reports at seven rates and in uneven sequences. The sharp injury threshold behind that split is gone as well. A cut now spends its energy on solid tissue and [an injury follows from the area parted](../../tools/combat/README.md#a-blade-in-a-body). In 400 nearly equal fights the second man's strength varies by a few percent and he never falls by chance.

1. Keep every fight system inside the shared step. It may read the step length it is given, never the frame time or the wall clock.
2. Blend poses, blades and droplets only for display. Rerun the equal-outcome test after any change to contact, footing or injury.
3. Recheck a normal grasp, no thumb opposition, low grip, disabled wrist, one unsupported leg and low traction. Test misses, genuine parries, falls on slopes, a loose sword that misses or hits its owner, delayed loss and immediate collapse. Inspect layered elbows and hems during deep flexion and floor contact. The command-line strength controls work. A dedicated physics settings page remains proposed.
4. Review colour, depth, motion trails and heat zones over a sequence. Compare front, side, rear and close views in dry and wet light. Use reference photos and clearly labelled ImageGen comparisons to identify problems. Only the native frames establish the result in the game.

## Working conventions

- Use PowerShell 7 and check available disk space before generating captures. `out/` contains local runtimes, generated scenes, fits and evidence. Inventory before any cleanup. Keep third-party binaries, private source assets, raw video, local paths and generated residents out of the public MIT repository. Check [NOTICE](../../NOTICE.md).
- Preserve visual quality, features and approved models. Ask before changing art direction. Prefer reusable, measured changes. Pair the live Village check with ordinary first-person and one-resident regression passes. Keep SDK and experimental toggles explicit.
- Run `cargo fmt --check`, `cargo clippy --release --locked --all-targets -- -D warnings`, `cargo test --release --locked` and `python -m unittest discover -s tools/people` in the configured shell. Run fixture-dependent checks separately. For performance claims, use the route protocol in [the plan](plan.md), including 60 warm frames, at least 600 timed frames and three runs. Report cold load, p95, p99 and memory alongside visual evidence.
- Commit verified stages with clear limitations. Distinguish local code, built executable, native playback, a push to the remote and actual acceptance. A successful smoke run does not establish final visual quality, historical approval or live FPS.
