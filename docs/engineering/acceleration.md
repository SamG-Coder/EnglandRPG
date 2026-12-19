# Phase 2B · Moving geometry in ray queries

The [motion tests](motion/design.md) use the same indexed triangles for camera, shadow and secondary paths. A rotating shutter can leave the frame and still change the light. A moving leaf must change the bounds traversed by a ray as well as the shading at a hit. This record covers geometry and its previous position. Assess changes in image noise, exposure and temporal reconstruction separately.

## Stable hit identity

Each [scene part](../../src/motion.rs) is a contiguous range of global triangles. [World](../../src/accel.rs) builds one bottom-level acceleration structure (BLAS) for each range and one top-level structure (TLAS) in part order. The instance ID indexes the pair of object transforms. The 24-bit custom index stores the first global **triangle**, checked before packing. The [ray query](../../shaders/trace.comp) adds that base to the local primitive index for both alpha candidates and committed hits. Bark and the studio use opaque geometry. Leaf cutouts take the same coverage test on each ray type.

| Change since the last rendered frame | GPU work before tracing |
|---|---|
| Camera or light power alone | Keep all structures |
| Emitter translation or rigid hinge | Write the host-coherent instance list and update the TLAS |
| Wind | Deform live vertices, update the bark and leaf BLASes, then update the TLAS |
| Current wind time unchanged, previous time changed | Refresh only previous positions |
| No pose change | Skip the update |

The emitter transform moves the visible source and its sampling centre together. Instance transforms are proper rigid maps. The tree vertices already use world metres, Z up, and their instance transforms stay at identity. Moving and fixed geometry cannot share a deformed vertex. For reprojection the previous position is evaluated at the same barycentric coordinates on the same triangle. Previous vertex data is defined only for referenced deforming vertices. Other parts use the previous object matrix.

## Vulkan lifetime and ordering

The [Vulkan build and update rules](https://docs.vulkan.org/spec/latest/chapters/accelstructures.html) permit vertex and instance motion under compatible build descriptions. Keep the input addresses, index data, primitive counts, formats, geometry flags and build flags stable. All builds prefer fast tracing. Deforming BLASes and the TLAS also allow update. Refit uses the same source and destination handle. `--rebuild` uses a fresh `BUILD` operation on each changed structure with the same inputs. A new index topology requires uploading a new world and invalidating history.

1. Stage immutable geometry and the bending data once. Make transfer writes visible to the deformation shader, shading and AS build inputs. Write the initial previous positions from the uploaded mesh.
2. On a moving frame, wait for the preceding submission's fence before reusing the buffers. Submit coherent host writes to instances before their GPU reads. Order compute writes to positions and normals before build input reads and later shading.
3. Reserve disjoint, device-aligned scratch ranges for bottom-level builds. Size each range for the larger of its build and update requirements. After an AS read/write barrier the TLAS can read the new bottom levels and reuse the dynamic scratch arena. Order AS writes before compute ray queries. See the [Vulkan synchronization examples](https://docs.vulkan.org/guide/latest/synchronization_examples.html).
4. Retire staging buffers and the static build scratch after upload completes. The report's `initial_scratch_bytes` counts these once-only scratch ranges and `scratch_bytes` counts the retained arena. Both omit base-address alignment slack. No extra queue submission, readback or AS allocation occurs inside `World::update`.

This relies on the [serial queue](../../src/gpu.rs). Overlapping submissions would require separate in-flight resources or an explicit wait before overwriting each shared resource.

## Elder wind

The [retained V01 revision 2](elder/README.md) supplies 72,699 bark and 161,660 leaf triangles. Its first translation study was static. The current implementation uses TreeGen's [wind attribute](https://github.com/SamG-Coder/ProcThreeTree/blob/5df8658d11978d37c63622b7d07b191880ef7ec1/src/leaf-wind.js) and [oscillator conventions](https://github.com/SamG-Coder/ProcThreeTree/blob/5df8658d11978d37c63622b7d07b191880ef7ec1/src/wind.js) from the [pinned export](../../tools/elder.mjs). The four normalised bytes encode weight, phase, flexibility and span. The source asset and [licence](../../fixtures/elder/TreeGen-LICENSE.txt) remain unchanged.

[Binding](../../src/accel/deform.rs) visits the indexed mesh once at load. It assigns 201,771 drivers, 64 bytes each, to 46,241 referenced bark vertices and 155,530 leaf vertices. It skips 750 unreferenced wood points. The V01 export keeps each shoot's phase, flex and span together in vertex order. There are 12,245 nine-vertex grids and 175 detailed 259-vertex shoots. Each detailed shoot contains a stalk and five separate leaflet meshes. Treating each connected island as a separate hinge gave an unstable plane on a near-cylindrical stalk. The binding now uses a common plane per consecutive run, with the stem direction between the minimum and maximum weight centroids and a transverse direction from the area-weighted faces. Mixing runs within a blade triangle fails loading. Future exporters that reorder vertices or merge adjacent packed identifiers need explicit shoot IDs.

The [compute shader](../../shaders/deform.comp) rotates each shoot about its base using actual rest-space offsets. The 36,735 zero-weight root points have zero hinge displacement. Detailed shoots start at weight 2/255, so their minimum-weight ring supplies a pivot. A smooth gust field moves both wood and leaves, with zero displacement and zero slope at ground level. Normals follow the same hinge rotation and the inverse transpose of the gust shear. At time zero the shader returns the bind geometry exactly. For continuous motion it saves the prior live position before overwriting it. Seeking evaluates the requested previous time directly. A pause refreshes the previous position to the current one.

This is a controlled small breeze for one full-detail tree. Wind strength, base attachment and frequency response have no field calibration. A single root plane and height drive the tree. Branch joints, collision and canopy contact remain outside this test. The original asset review still applies.

## Repeatable checks

From the project root with the [native toolchain](room/README.md), run the CPU suite and the separate GPU test with ray queries and synchronization validation enabled.

~~~powershell
cargo test --release --locked --offline
cargo test --release --locked --offline wind_gpu -- --ignored --nocapture
~~~

The [GPU test](../../src/accel/deform/tests.rs) reads the actual vertex buffers. It checks exact rest and rewind, current and prior positions across motion, pause and seek, unchanged material channels, unit normals, root displacement against an independent evaluation, and identical live geometry for a rebuild and a refit at 1.46 s.

The sweep samples `t = 4i/119` seconds for `i = 0…119`. For every leaf triangle it checks that the deformed face normal has positive dot product with the rest face normal. Edge strain is the absolute change in length divided by the rest length. Every triangle contributes three edges, so shared interior edges appear twice. Area change is measured on the total geometric leaf area per pose, before alpha coverage. This diagnostic includes GPU readbacks and CPU inspection. It does not measure interactive frame time.

## Measurements · 19 December 2026

NVIDIA GeForce RTX 5080, driver 616.64, synchronization validation enabled. At 0.72 s the measured peak displacement was 0.106879 m. The largest extra displacement from the common branch field was 0.034850 m at a full-weight tip and 0.000249 m on the seven-point attachment rings of the 175 detailed shoots.

| GPU readback over 120 poses | Measured |
|---|---:|
| Reversed or collapsed leaf faces in 19,399,200 checks | 0 |
| Mean absolute edge strain | 0.6815% |
| Peak absolute edge strain | 6.9913% |
| Largest absolute length change of any edge | 9.292 mm |
| Largest absolute change in total leaf area | 1.0527% |
| Furthest leaf vertex displacement from rest | 0.137792 m |

The [matched shutter images](motion/frozen.md) exercise actual traversal with a moving emitter and rigid occlusion. For deforming geometry, compare fresh renders of the elder at 1.43 s in a working directory. Keep the camera, source, exposure, samples and random seed locked.

~~~powershell
$tree = 'fixtures/elder/V01.treegen'
$pose = @('--wind', '1.43', '--width', '384', '--height', '384', '--samples', '128', '--depth', '12', '--batch', '4', '--seed', '1', '--exposure', '0.75', '--validate')
& $exe $tree --output "$work\refit" @pose
& $exe $tree --output "$work\build" @pose --rebuild
@'
import sys
from pathlib import Path
import numpy as np
from tools.check_room import load_pfm, l2
root = Path(sys.argv[1])
a, b = [load_pfm(root / name) for name in ("refit.pfm", "build.pfm")]
delta = np.abs(a - b)
print(l2(a, b), delta.max(), np.count_nonzero(delta.max(axis=2)))
'@ | python - $work
~~~

Four BLASes cover the bark, leaves, studio and emitter. Two deform. The four occupied 14,118,528 bytes in total, the TLAS 2,944 bytes and retained scratch 980,480 bytes. The pose update and rebuild yielded a relative L2 of **0.001726%** across the linear RGB frame. Six of 147,456 pixels differed, with a maximum absolute channel difference of 0.001447 at (91, 139) measured from the top left. Only one displayed pixel differed after encoding, by one blue code value. I could see no break in the tree outline or gap under its foot in the pair.

The rebuild traced nine additional path rays and eight additional shadow rays. The precise cause of the few differing paths remains unresolved. This comparison covers one frozen pose on one driver. It cannot rule out traversal differences at other viewpoints, nor measure flicker or history lag.
