# Phase 2B · Wind through the opening

The camera can follow the shutter, see a full [TreeGen V01 elder](../elder/README.md) through the gap and then look down at the changing light on the working board. This is a visibility and material test. The tree position is an engineering choice, with no historical planting claim. Both the [opening](../aperture/README.md) and its [grain revision](../grain/README.md) remain unapproved for production.

| Shutter starting to open | Through the opening |
|---|---|
| ![Backlit leaves and a narrow strip of the trunk beyond the shutter](walk-7.png) | ![Open shutter, elder branches, lit fruit and the jug casting a shadow](walk-47.png) |

Native Vulkan replay of the grain revision, frames 7 and 47 counting from zero. Each frame uses a fresh path per pixel with temporal reconstruction at 960 × 600. The bright white gaps show the finite emitter. The shadowed plaster looks mottled and fine leaves can break up against the panel. Still frames cannot establish motion stability.

## Inspect it

From the repository root with the [native toolchain](../room/README.md) installed, run

~~~powershell
cargo build --release --locked
./target/release/englandrpg.exe fixtures/aperture/aperture.json --elder fixtures/elder/V01.treegen --walk --width 960 --height 600 --nee 16 --bounce-nee 8 --coverage 4 --exposure 1.65 --reinhard
~~~

For the pictured version, substitute `out/grain/grain.json` after [preparing the maps](../grain/README.md). Omit `--elder fixtures/elder/V01.treegen` for the unchanged room and its original nearby source. The two scenes have different source geometry, so their difference cannot isolate a tree shadow.

Near the end of the [walk](../footing/README.md), the prop clears the jug and the opening faces the viewer. Take over with **WASD**, look down at the board, and use **G** and **L** to hold the shutter and emitter. Toggle **B** to stop and resume the wind. **O** controls source power. The script below also checks this view with precise camera and timing controls.

## What moves

The [assembly](../../../src/combined.rs) uses all 202,521 vertices and 234,359 triangles from the full export. The tree studio's sweep and panel are built only in the stand-alone study. The combined scene has 902,147 triangles in 21 parts. Bark and leaf share a rigid instance placement with root (−0.15, 2.60, 0) m and yaw −0.25 radians. TreeGen coordinates, packed wind words, leaf transmission and cutout textures are unchanged. The [wind update](../acceleration.md) works in local metres before placement. At rest, tree vertices lie between 0.49 and 5.20 m on the Y axis. The room ends at 0.18 m.

The original two source triangles and the rectangle used for sampling now span 14 × 12.2 m in the XZ plane. Their centre moves from (−1.15, 5.85, 5.00) m by (1.80, 0, −0.50) m. This leaves room for the crown and keeps the light visible through the opening along the camera track. Source radiance, power modulation, camera path, shutter motion and the proposal at the reveal remain as exported. All camera, shadow and secondary rays see the same geometry. There is no sky, baked light or background image. Free flight outside the test can reveal the panel edges and black space.

For the grain revision the two TreeGen map records precede the four room records. The six header addresses are 0, 786434, 1572868, 11010054, 17301512 and 18223114 words. The final two exceed the consecutive integer range of float32. Both are even and representable there. The [scene loader](../../../src/scene.rs) checks every actual header by round trip and checks each textured vertex against the header set. Inexact relocation fails before upload.

## Replayed measurements

Recorded 19 December 2026 on an RTX 5080 with synchronization validation, release build of `ed9b92f`. Both [aperture results](aperture.json) and [grain results](grain.json) include the binary digest. Across 33 evenly spaced poses at 320 × 200, each frame contained at least 290 leaf, 67 bark and 229 emitter primary hits. No primary ray missed the scene. These counts check coarse visibility along the track. They cannot resolve subpixel coverage.

For the shadow test the camera looks down from (−0.10, −2.00, 1.60) m at (−0.35, −0.60, 0.80) m with a 34° horizontal field of view. At the near reveal, even the top corner of the film projects 17.37 cm below the sill. The panel and tree are outside the shot. The shutter stays at phase 0.82 and the source at 0.61. At depth one, wind is the sole change to shadow visibility.

| Raw 128 × 80 films, 512 paths per pixel | Aperture | Grain |
|---|---:|---:|
| Mean direct luminance at rest | 0.020995 | 0.020580 |
| Mean luminance at depth 12 at rest | 0.027636 | 0.027081 |
| Direct pixels changed at 0.85 s out of 10,240 | 5,127 | 5,127 |
| Direct pixels changed at 2.25 s out of 10,240 | 5,119 | 5,118 |
| Correlation of shadow changes between seeds at 0.85 s | 0.788 | 0.781 |
| Correlation at 2.25 s | 0.380 | 0.369 |

The [check](../../../tools/check_combined.py) pairs identical camera and light samples within each seed, then compares the resulting luminance changes between seeds 1 and 60001. The later pose has weaker agreement. These values test whether the spatial changes repeat under different sampling. They do not estimate the brightness of an individual shadow in a converged image.

Rewinding to zero wind returned identical linear RGB, and switching off the sole source returned exact black. Rebuilding and refitting the acceleration structures gave identical direct RGB at all five probe steps. The rise in mean luminance at depth 12 is consistent with indirect transport. These samples leave the [full motion checks](../motion/design.md), independent transport references and asset review open.

## Reproduce

Use Python with NumPy and fresh output directories. The check retains raw records and per-frame reports. The final command writes the native RGBA8 stream used above.

~~~powershell
$exe = 'target/release/englandrpg.exe'
python tools/check_combined.py --exe $exe --out out/combined/aperture-check
python tools/check_combined.py --exe $exe --scene out/grain/grain.json --out out/combined/grain-check
& $exe out/grain/grain.json --elder fixtures/elder/V01.treegen --sequence out/combined/preview --validate --width 960 --height 600 --frames 48 --nee 16 --bounce-nee 8 --depth 12 --coverage 4 --temporal --record movie --exposure 1.65 --reinhard
~~~
