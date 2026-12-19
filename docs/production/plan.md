# Production plan

**EnglandRPG** · first-person single-player working assumption · native Windows first · September 1368. The Windows and first-person choices can be revisited. Keep [the commission](../brief.md) and [historical decision](../history/setting.md) authoritative. Scope by the quality of a complete walk. Kingdom Come 1 supplies a comparison for lived-in scale, close inspection, natural light, sound and consequences. All content here needs independent English evidence and original construction.

This plan is a sequence of gates. Time estimates wait for measured throughput on one approved asset, one complete animated action and one walked route. A pass in one column never waives a failure in another. Experimental objects in isolated lighting tests belong to research until their own gates close.

## The first ten minutes to design for

**C · proposed play.** You have borrowed a vessel. At the foot of the slope someone needs help with a gate. With both hands on the load you can put it down, wait, call or turn back. A badly supported vessel can spill. Its owner needs it again before bread goes to the common oven. You can arrive late with it intact, return it damaged, arrange work in lieu of replacement, or dispute what happened. A person looking downslope may have seen the fall without hearing the agreement. Test the short walk in both directions without markers. The oven's income is attested. This particular errand, arrangement and dispute are invented.

Choose this problem for the first complete interaction because a twenty-centimetre change in latch position can alter grip, sight, clearance and testimony. If the [jug study](../history/jug.md) makes the weight unreasonable, change the task before the dimensions. Do not build a second community to hide a weak first walk.

## Ordered gates

| Gate | Deliverable and dependency | Evidence needed to advance |
|---|---|---|
| 1 · Pre-production | [Place](../history/place.md), [people](../history/people.md), [plates](../history/plates/README.md), [ground study](../history/atlas/README.md), [engine](../engineering/engine.md), [transport](../engineering/transport.md), [asset rules](assets.md), this plan | Falsifiable period choice, comparable alternatives, measurements and rights trail. Log uncertainties and provisional budgets. Only controlled experiments next. |
| 2A · Radiance | Native device selection, synchronization validation, AS builds, raw frames and timed paths through one controlled room | Identical inputs to Cycles, direct vs indirect control, black-emission test, linear comparison, convergence, fixed-view inspection, no validation errors on tested path. Document biases even on a pass. |
| 2B · Material and motion | After 2A, exercise lobe sampling, texture ingestion, reference camera and interactive view, glass and leaf controls, emitter motion, animated topology, rebuild/refit and previous positions | No unexplained energy gain or silhouette holes. Inspect roughness, shadow and refraction sweeps and disocclusions. A research vessel or tree tests the pipeline with no scene approval. |
| 2C · Walking light | Native reconstruction, finite sun and sky, participatory media, exposure, multiple lights, streaming and large-world controls | Timed walks, motion metrics and human inspection in the suite below. Validate out-of-view radiance and second hardware. Archive reference and native frames with identical framing. Block environmental production on failure. |
| 3 · Craft | Reproducible BlenderCLI, TreeGen and review chain. In order, one vessel, one chalk and timber opening, one fastening tool, one bench, one elder, one garment and one exposed bank material | Review each alone and in the same lighting yard. Resolve translation differences, mass and interaction. At least one credible example per category before scale. No quota grants approval. |
| 4 · Place | A single working holding, church approach, bank and sight lines. Then the surrounding plots needed for a coherent settlement, fields, justified boundaries and a documented managed wood within reach | Walk at head height in both directions, crouch at thresholds, inspect wall feet, follow runoff, see roofs at distance and stop to listen. Check dry, wet and windy weather at dawn, noon, dusk and night. Match survey and reconstructed layers separately. Stop expansion until complete. |
| 5 · Body | One fitted adult and clothes with a grounded gait, then a second actor for a hand-off, with load and door interaction | Watch side, front, rear, first person, shadow and reflection. Check balance, heel slide, hand penetration, eye focus and carried mass. Record in motion. Resolve before more clothing or characters. |
| 6 · Consequence | Loan and return first. Then employment, rights, witnesses and a persistent remedy. Add needs only when they affect a choice | Reproduce the errand from both sides of a save, through a cell exit and with the witness absent. No duplicating items, omniscient reactions or abandoned reservations. Prove one response to weather moves work and costs something. |
| 7 · Expansion | Commission individual voiced scenes, then travel to the next independently researched centre. Introduce horses, combat, hunting and wider trade one at a time when pressure on this route warrants them | Re-run the entire earlier walk. Record historical and editorial review, route scale and hardware cost. Decline expansion that compromises close work, introduces later objects or hides stalls. |

Run a focused code and content review and make a local commit for each verified increment. Label partial gates. At every gate retain representative failures and their remedy. A rendering result with no live player cannot sign off gameplay.

## Proposed acceptance experiments

Freeze scene revision, build, adapter and driver, exposure, white balance, resolution, lens, shutter, sample schedule, path cap, roulette, seed, scale and environment. Save floating-point linear output before denoising and display, plus a viewable image. Use independent seeds to estimate a reference noise floor. A converged crop must agree under doubling sample count and increasing depth. Cross-check an independent implementation before blessing a reference. Differences in colour management, filtering and emitter sidedness are experimental variables.

| Test | Perturbation and observation | Starting block condition |
|---|---|---|
| Diffuse room | Emitter off, single scatter, several bounces, deeper reference. Compare linear per-channel means on predeclared interior patches and film relative L2 error. | Nonzero black test, negative or nonfinite radiance, wrong colour bleed, >3% patch luminance error above noise or >5% frame relative L2 at high samples. Check silhouettes separately from flat regions. |
| Spheres and samples | Roughness ladder, dielectric interfaces, coloured metal, wet chalk and cloth at several angles | White furnace gain above 1% after uncertainty, discontinuity, missing contact, unexplained roughness inversion or visible light leaking through closed geometry. |
| Small shutter | Compare closed, narrow, open. Direct sun, overcast skylight and local candle. Double the card distance from the flame. | Unmotivated ambient, direct leak with shutter closed, missing indirect colour transfer, falloff inconsistent with calibrated source. |
| Reflection and refraction | Sweep a reflected moving object outside the frustum. Air/glass/water test with known critical angle. | Loss on frustum exit, unstable highlight, inverted normal, incorrect internal reflection, unexplained caustic loss. |
| Leaf and motion | Single leaf against grey, two overlapping leaves, arm and branches sweeping a lit aperture, held emitter | Cut-out blocks empty space, shadow disconnected from motion, tissue transmission independent of orientation or severity of change hidden by a reset. |
| History | 120+ matched frames at fixed timestep. Expose a bright gap behind a dark post. Compare centre crop, previously occluded mask and motion-compensated residuals. | Initial goal to return within 10% of stable region luminance after four frames, no visible persistent ghost or missing narrow geometry. Report noisy dark regions with a fixed absolute floor. |
| Woodland and horizon | Synthetic dense canopy and separate survey-scale traversal. Teleport, negative-cell crossing, turn back, mirror and low sun. Cold and warm runs. | Obvious thinning, repeating wind, missing indirect silhouettes, spatial cracks, unbounded memory, allocations past hard budget or unobserved streaming waits. |

Observe at 100% scale and the intended display distance. Review moving footage with sound at normal speed, then isolate difficult frames. Compare photographs for scale, joins, light paths and where weathering occurs. An uncalibrated photo is unsuitable as a numeric reflectance target. Record an issue with build, scene, pixel or frame, expected source, actual observation, severity, next experiment and retest. Any exception reopens its dependent reviews.

## Provisional budgets, before representative benchmarking

Engineering hypotheses, no hardware promise. Target steady p95 GPU work of 16.7 ms at **native 1920 × 1080** on the available 16 GB class adapter with one path per pixel per frame. Preserve an independently reported high-quality option around 33.3 ms. Try a 12 GB class adapter at 1920 × 1080 / 33.3 ms and an 8 GB class adapter at 1280 × 720 / 33.3 ms. Validate memory bandwidth and actual ray-query support separately. Do not ascribe either result to an untested GPU. Use true render and display sizes. No generated frames.

For the first 16.7 ms allocation try 1.5 ms deformation and AS, 9 ms transport, 4 ms reconstruction, 1 ms display and 1.2 ms margin. CPU critical path target 8 ms with submission overlapped. Reserve at least 20% of current device budget and stop admitting optional detail earlier if the next full upload exceeds it. These are planning constraints. Reallocate using measured p95 and p99, not a one-room mean. If native requirements cannot be sustained, publish the miss and revise content or algorithm by A/B test.

Measure 60 warm frames and at least 600 timed frames over three repeated fixed routes for a hardware claim. Keep cold load separate. Log CPU simulation, extraction, submit, wait and present, GPU timestamps per queue and stage, build/refit counts and cost, path segments and visibility rays, variance per ms, working set, driver budget, resident pages, scratch, read/decode/upload bytes per second, missed deadlines and time to settle. Report raw and reconstructed paths separately. A short instrumented capture can qualify a unit test only.

## Interaction and sound

Authority follows the loaned object across grasp, set-down, return, damage and cell transfer. Store volume, owner, borrower, holder, vessel state, delivery condition and witnessed events separately. A rain interruption reschedules a task when materials and employer are still available. Preserve the time cost if it is cancelled. Test competing claims, walking away, partial return, a blocked door and a silent witness. Add an injury, a meal, a skill or a reputation change only after this chain can consume it.

Start with a quiet listening route. Locate water at the bank, a sheep bell on an actual animal where warranted (W1 p. 323), geese near their keeper, labour at the barn and wind on exposed stems. Vary footsteps by shoe, material, wetness, speed and load. Synchronise cloth, buckle, handle knock, liquid slosh, breath and hinge motion with contacts. Occlude high frequencies at walls, use opening-dependent early reflections, separate room tails and exterior spread. Crossfade when a shutter closes without relocating the source. Test with eyes closed and no music. Hold bird species, chant, bells and language until locally reviewed. [Writing and casting constraints](../history/people.md) apply before performance.

## Initial risks

- A spectacular longhouse, dense wooded skyline or later church makes an appealing but wrong anchor. Place each on hold until resolved.
- A visually pleasing image can hide biased lighting. Retain independent renders and high-sample mean, plus controls that must look worse for a physical reason.
- A renderer optimised for a static wall can stall badly with foliage. Profile animated and streamed controls before trusting a frame budget.
- Limited local storage constrains large captures. Store only compact reproducible evidence here, put builds and temporary high-sample outputs on a drive with headroom and check space first. No silent removal of prior work.
- An unreliable review can contaminate every scene. Keep research, rejected revisions and production eligibility separate. A changed dependency invalidates the approval downstream.
