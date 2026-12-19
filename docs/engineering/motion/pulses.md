# Single-panel light pulses while strafing

The studio has one emitter. Scaling its radiance by a common factor `g` scales a full light path by `g` exactly once, regardless of its number of reflections. [Live DLSS transport](../../../src/renderer/power.rs) can therefore keep tracing the current scene at the panel's authored power throughout a blackout. The reconstructed scene-linear image receives the factor before the display curve. The panel trajectory, changing shutter and moving leaves still affect the transport every frame.

The observable requirement is immediate recovery. After one or more dark frames the first lit image must equal a continuously lit run at the **current** pose. No extra frame is allowed to settle. The dark interval must have no visible residual.

## Reproduction

Run from the repository root with Python, NumPy and Pillow. Use a fresh output directory, the seated room at `out/seated/grain.json` with its adjacent mesh, and the V01 TreeGen fixture. The example uses `out/EnglandRPG.exe`. An alternate executable can be supplied with `--exe` on the first two commands.

```powershell
python tools/check_studio_pulses.py prepare out/studio-pulses
python tools/check_studio_pulses.py capture out/studio-pulses
python tools/check_studio_pulses.py verify out/studio-pulses
```

[The checker](../../../tools/check_studio_pulses.py) writes four JSON routes and prints the four PowerShell commands with exact `--keyframes` lists during preparation. Only `capture` launches the GPU. The printed commands can also be run individually in place of that step. Verification needs only the room, fixture and saved captures. It rebuilds the routes and checks their reports, including the camera, animation clocks, cut flags, panel placement and power at every frame.

Each pass renders all 46 poses, including those omitted from readback. The settings include `--temporal --dlss quality --record movie`, 1067 × 600 input and 1600 × 900 output, one camera sample, seed 1, depth 12, 16 primary and 8 secondary light connections, Reinhard and exposure 1.65. The four passes retain 58 PNGs in total, about 51 MiB in the measured run.

## Matched controls

Frames are zero-based. [Grounded takeover](takeover.md) poses 25–48 strafe left at 1.25 m/s. Poses 125–146 strafe right. Both segments run at 60 Hz. Their join at frame 24 cuts directly to an eye position 438 mm away with a new shutter, panel and wind state. On that frame the pulse route also jumps from 1/32 to 4 times the authored power. All four runs request the same single cut. The other changes are hard switches with no fade and no cut.

| Route | `Step.gain` | Retained images |
| --- | --- | ---: |
| `pulse` | Switches among 0, 1/32, 1 and 4 | 36 |
| `unit` | Always 1 | 11 |
| `dim` | Always 1/32 | 6 |
| `bright` | Always 4 | 5 |

The pulse pass retains every dark frame, each transition, pre-switch frame 6 and final frame 45. All dark RGB bytes must be zero and alpha must stay 255. Each of the 20 retained lit frames is compared with the same frame in the constant-gain control. A single differing channel fails.

At frame 24 an independent check takes the entire rounding interval of each unit sRGB byte, converts its endpoints to linear display values `y`, applies `g*y/(1+(g-1)*y)` from the [Reinhard curve](../../../shaders/display.glsl), then encodes the interval back to sRGB. Both dim and bright controls must fall within those quantized bounds. This catches a common brightness error shared by the pulse and its matching control.

## Measured result

20 December 2026 · GeForce RTX 5080 · driver identifier 2584739840 · DLSS 4.5 Quality · validation enabled. The two matched sets were `out/holding/look/pulseA` before the change and `pulseB` with unit-power reconstruction. Mean absolute errors below use the 4,320,000 displayed RGB channels of each restored image, in 8-bit code values.

| Dark frames | First lit frame | Previous mean error | Previous differing pixels | Revised differing pixels |
| --- | ---: | ---: | ---: | ---: |
| 7 | 8 | 3.705 | 1,349,032 | 0 |
| 9–10 | 11 | 3.762 | 1,364,253 | 0 |
| 12–15 | 16 | 3.780 | 1,341,634 | 0 |
| 29–36 | 37 | 3.209 | 1,316,670 | 0 |
| 39 | 40 | 3.362 | 1,319,911 | 0 |

Both sets gave exact black for all 16 dark frames. The previous set differed at 18 of 20 lit comparisons. The revised set matched all 20, including all five first returns and the simultaneous camera and light cut. In a separate file comparison the ten unit-power pulse images also matched the original continuously lit control byte for byte. At the cut the revised dim, unit and bright mean RGB bytes were 12.88, 49.44 and 83.65. All 8,640,000 dim and bright channels satisfied the independent interval check.

Movie captures measure displayed output. [The offline switch test](../../../tools/check_switch.py) separately exercises native radiance and history resets. This studio result applies to a common power factor on a single emitter. Independently varying sky and fire contributions in the village require separate validation.
