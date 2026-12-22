# Moving light in the native viewer

[Walk.cmd](../../../Walk.cmd) starts the controlled room. Use **WASD** to walk and hold **Shift** to run. Left-click once to capture the mouse and look around. **Esc** releases the cursor and **Tab** toggles mouse look. Press **P** to rejoin the [twelve-second route](walk.md). **O** switches off the only light. **G**, **L** and **B** independently stop and restart the shutter, panel travel and breeze. Pause everything with **Space** and step sideways to see what happens to accumulated light. **F** cycles the reconstructed, raw and spatial views. [Full controls and preparation](../../../README.md) cover flight, fullscreen, the build and the separate studies.

**Phase 2B remains open.** This is one [BlenderCLI room](../grain/README.md) and a full [TreeGen elder](../elder/README.md), lit by a moving finite rectangle. White behind the tree is the emitter. The [plan](../../production/plan.md) reserves outdoor sun and sky, multiple lights, atmosphere and streaming for the next gate. The placed objects are under review.

## The same walk from three positions

Open any frame at its native size. The [route and capture settings](walk.md) give the precise times and controls.

| [Approach](walk-16.png) | [Look down](walk-302.png) | [Step back](walk-533.png) |
|---|---|---|
| [![Tree and opening](walk-16.png)](walk-16.png) | [![Bowl and glaze](walk-302.png)](walk-302.png) | [![Shutter crossing the light](walk-533.png)](walk-533.png) |

## How to inspect a failure

| Watch for | Reproduce and measure |
|---|---|
| A bright edge sticks to the dark post as it moves | [Take over during a turn](takeover.md), check [centre visibility using Embree](occlusion.md), then compare [recovery and local failures](recovery.md). Follow [every step](continuous.md) for the longer check. |
| The dark strip under a bowl floats away or the board glows | [Bowl rim and jug reflections](bowl.md), [contact reconstruction](recovery.md), [knife shadow](knife.md), [creases](creases.md), [fruit placement](../grain/seating.md) and [footing](../footing/README.md). |
| Skin turns to wax or its pores swim | [Pores that stay on the skin](skin.md). |
| Light freezes when the camera looks away | [Off-camera tree](../combined/README.md), [moving reflection and refraction](../optics/walk/README.md), [light response](response.md) and [power changes](lightchange/README.md). |
| A leaf disappears or flashes | [Display changes across the gaps](display.md), [backlit silhouettes](../foliage/README.md), [front-lit wind](../foliage/front.md), [raw and reconstructed tree light](tree-return.md), [unsupported fragments](support.md) and [normal conventions](../transport-audit.md). |
| Motion looks noisy or slow | Compare [fixed references](frozen.md), [noise](reference-noise.md), [dark regions](dark.md), [matched moving frames](measurement.md), [timed profiles](performance-method.md), [paths that change cores](regrouping.md) and [device checks](adapters.md). |

The raw optical tests use [Blender Cycles controls](../optics/README.md). The motion tests use much longer runs of the native path tracer with independent seeds. The CPU visibility check follows geometry instead of estimating the quality of the lighting. A good result on one of these tests leaves the others open.

[How a man falls](falling.md) covers bodies that go down in the optional sword fight. It has its own checks and pictures.
