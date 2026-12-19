# Does the light follow the moving geometry?

I built [a controlled slit and post](../../../tools/blender/slit.py) with an 84° hinged panel, a translating block, a narrow stationary rod and a camera crossing their sight lines. The source moves 640 mm sideways and 240 mm down, losing 14% of its radiance. The panel and path endpoints are deliberately exaggerated for measurement. The first sweep would have cut into the right-hand block. The final centre y of that block is 1.83 m, leaving clearance from the far end of the hinge. The 10 mm gap under the shutter is intentional. This apparatus carries no historical or production approval.

| Pose | Cycles | Vulkan |
|---|---|---|
| Closed end | ![Cycles closed end](../../../fixtures/slit/slit-0.png) | ![Native closed end](native-0.png) |
| Midpoint | ![Cycles midpoint](../../../fixtures/slit/slit-1.png) | ![Native midpoint](native-1.png) |
| Open end | ![Cycles open end](../../../fixtures/slit/slit-2.png) | ![Native open end](native-2.png) |

## Results

[Frozen pose results](frozen.json) · NVIDIA GeForce RTX 5080, Vulkan validation on, 384², 4,096 paths/pixel for each renderer. One source, no sky or fill, locked exposure, unfiltered linear analysis. Cycles seed 37, 16 bounces, no glossy blur. Native seed 1, max 20 vertices, batch 4. Both use pixel box sampling and the same output transfer. The exact strength and angle are the test inputs. The bright white display clips the source.

| Pose | Relative L2 over frame | Same on RGB maxima below 1 in Cycles |
|---|---:|---:|
| 0 | 0.203% | 1.891% |
| 0.5 | 0.222% | 1.373% |
| 1 | 0.159% | 1.111% |

On inspection, the light on the ceiling follows the upper gap, the blue side patch dims and recovers, the near post crosses the light, and a streak of direct illumination reaches the floor behind the block. The needle still crosses the bright ceiling near the midpoint. Most of the largest absolute differences sit on the edges of the emitter. In these tests a full TLAS rebuild and an update produced identical linear values. At 0 both use the initial build. This checks the current pose in isolation. It cannot measure history lag across a reveal.

## Repeat

From the project root with the [local toolchain](../room/README.md), use an empty working folder. The [comparison](../../../tools/check_slit.py) reads the archived PFM files by digest. The Blender command regenerates independent files for inspection.

~~~powershell
& D:\BlenderCLR\install\blender.exe tools/blender/slit.py "$work\cycles" --samples 4096 --size 384
python tools/check_slit.py $exe "$work\native"
~~~

When changing a source, check contact, full stroke and the fixed FOV before comparing pixels. The physical emitter and sampling surface must still coincide. A validation-layer warning, failing energy test or absent sample must be diagnosed before changing tolerances.
