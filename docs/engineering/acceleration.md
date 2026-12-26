# Phase 2B · Moving geometry in ray queries

The [motion tests](motion/design.md) use the same indexed triangles for camera, shadow and secondary paths. A rotating shutter can leave the frame and still change the light. A moving leaf must change the bounds traversed by a ray as well as the shading at a hit. This record covers geometry and its previous position. Assess changes in image noise, exposure and temporal reconstruction separately.

## Stable hit identity

Each [scene part](../../src/motion.rs) is a contiguous range of global triangles. [World](../../src/accel.rs) builds one bottom-level acceleration structure (BLAS) for each range and one top-level structure (TLAS) in part order. Fixed outdoor meshes are the exception. Soil, litter, verges and grazing lie in the same places, and a ray had to enter the structure of each in turn. Those that follow each other in the scene share one BLAS, with a geometry for each part. The first of them places it and the others keep an empty slot. The sum of instance ID and geometry index is the part in both cases, and it indexes the pair of object transforms. The 24-bit custom index stores the first global **triangle**, checked before packing. A shared BLAS sets all its bits, and the shader then reads the number kept with the transform. The [ray query](../../shaders/trace.comp) adds that base to the local primitive index for both alpha candidates and committed hits. Bark and the studio use opaque geometry. Leaf cutouts take the same coverage test on each ray type. A primitive of [round hair](hair.md#round-threads) stands for six triangles, and a hit on it takes the number of the first.

| Change since the last rendered frame | GPU work before tracing |
|---|---|
| Camera or light power alone | Keep all structures |
| Emitter translation or rigid hinge | Write the host-coherent instance list and update the TLAS |
| Wind | Deform live vertices, update the bark and leaf BLASes, then update the TLAS |
| Current wind time unchanged, previous time changed | Write the pose once more for the next frame's motion, without a refit |
| No pose change | Skip the update |

The emitter transform moves the visible source and its sampling centre together. Instance transforms are proper rigid maps. The tree uses local metres, Z up. In the studio its instance transforms are identity. In the [combined test](../../src/combined.rs) bark and leaves share a fixed translation and rotation. Wind and previous positions remain in tree-local space, then use those instance transforms for world-space shading and reprojection. Moving and fixed geometry cannot share a deformed vertex. For reprojection the previous position is evaluated at the same barycentric coordinates on the same triangle. Previous vertex data is defined only for referenced deforming vertices. Other parts use the previous object matrix.

## Vulkan lifetime and ordering

The [Vulkan build and update rules](https://docs.vulkan.org/spec/latest/chapters/accelstructures.html) permit vertex and instance motion under compatible build descriptions. Keep the input addresses, index data, primitive counts, formats, geometry flags and build flags stable. Fixed BLASes and the TLAS prefer fast tracing. Deforming BLASes prefer a fast build, because they are refitted on every moving frame and the driver refits such a structure in much less time. Round hair asks for little memory as well. The points of hair, skin and clothes lie in two buffers that take turns, so this one address changes from refit to refit, as the rules allow. Deforming BLASes and the TLAS also allow update. Refit uses the same source and destination handle. `--rebuild` uses a fresh `BUILD` operation on each changed structure with the same inputs. A new index topology requires uploading a new world and invalidating history.

1. Stage immutable geometry and the bending data once. Make transfer writes visible to the deformation shader, shading and AS build inputs. Write the initial positions of both frames from the uploaded mesh.
2. On a moving frame, wait for the preceding submission's fence before reusing the buffers. Submit coherent host writes to instances before their GPU reads. Order compute writes to positions and normals before build input reads and later shading.
3. Give every deforming part a device-aligned scratch range of its own for its refit. A part that is built again gets room for that in the same frame, and the room goes when nothing has been built for a while. After an AS read/write barrier the TLAS can read the new bottom levels and reuse the scratch arena of the refits. Order AS writes before compute ray queries. See the [Vulkan synchronization examples](https://docs.vulkan.org/guide/latest/synchronization_examples.html).
4. Upload geometry and maps first, in steps over one tray. Then build the structures in batches that wait together for their true sizes and are copied to places of just that size ([What fills the card](residency.md#what-fills-the-card)). Each batch shares a scratch arena, which goes after the build. The report's `initial_scratch_bytes` counts the largest of these and `scratch_bytes` counts the retained arena. Both omit base-address alignment slack.
5. A structure of its true size can be refitted but not built again. When a part comes into view or a wound changes its faces, `World::update` therefore gives it a full one, built in the same frame. The size it could have is asked for at the end of an update once it has rested for 60 of them, and read at the start of the next one, after the fence. No update waits for the card on its own account.

### Where the instance list lies

The list of instances and the table of object transforms are written by the processor and read by the card in every frame. They belong in the card's own memory. Up to 26 December 2026 only tables of at most 16 MiB went there, a measure for cards with a mapped window of 256 MiB. In a village that was enough. York has 700,000 copies, and its two tables of 45 and 100 MiB lay in main memory, so each frame fetched them over the bus. `Gpu::wide_open` now asks whether the window covers the whole card, and if so tables of any size go there. Without such a window the old limit holds.

Milliseconds on the card at 2560 x 1440 with DLSS 5 in Stonegate and by the market cross, split with `--passes`, one run each:

| | Grass sway | Scene structure | Whole picture |
| --- | --- | --- | --- |
| 363,000 copies, main memory | 0.8 and 0.8 | 1.6 and 1.7 | 20.2 and 27.5 |
| 363,000 copies, on the card | 0.0 and 0.0 | 0.3 and 0.3 | 18.1 and 25.1 |
| 698,000 copies, main memory | 5.0 and 4.1 | 3.9 and 3.1 | 32.6 and 31.8 |
| 698,000 copies, on the card | 0.2 and 0.2 | 0.6 and 0.7 | 19.5 and 25.4 |

The third row in Stonegate was disturbed by something else on the machine, for its other steps took longer too.

This relies on the [serial queue](../../src/gpu.rs). Overlapping submissions would require separate in-flight resources or an explicit wait before overwriting each shared resource.

## Elder wind

The [retained V01 revision 2](elder/README.md) supplies 72,699 bark and 161,660 leaf triangles. Its first translation study was static. The current implementation uses TreeGen's [wind attribute](https://github.com/SamG-Coder/ProcThreeTree/blob/5df8658d11978d37c63622b7d07b191880ef7ec1/src/leaf-wind.js) and [oscillator conventions](https://github.com/SamG-Coder/ProcThreeTree/blob/5df8658d11978d37c63622b7d07b191880ef7ec1/src/wind.js) from the [pinned export](../../tools/elder.mjs). The four normalised bytes encode weight, phase, flexibility and span. The source asset and [licence](../../fixtures/elder/TreeGen-LICENSE.txt) remain unchanged.

[Binding](../../src/accel/deform.rs) prepares the indexed mesh at load. It assigns 201,771 drivers, 32 bytes each, to 46,241 referenced bark vertices and 155,530 leaf vertices. It skips 750 unreferenced wood points. The V01 export keeps each shoot's phase, flex and span together in vertex order. There are 12,245 nine-vertex grids and 175 detailed 259-vertex shoots. Each detailed shoot contains a stalk and five separate leaflet meshes. Treating each connected island as a separate hinge gave an unstable plane on a near-cylindrical stalk. The binding now uses a common plane per consecutive run, with the hinge transverse to the stem and the area-weighted face normal. The drivers of a run share one entry in a table of hinges. Mixing runs within a blade triangle fails loading. Future exporters that reorder vertices or merge adjacent packed identifiers need explicit shoot IDs.

### Where the leaf attaches

The first working version fixed all 36,735 zero-weight vertices to the local wood displacement. The largest absolute change in leaf edge length was 9.292 mm. Two choices caused strain. The branch shear acted on every leaf vertex. The hinge also held both curled corners of each basal row stationary while the rest of that leaf rotated.

The [TreeGen grid construction](https://github.com/SamG-Coder/ProcThreeTree/blob/5df8658d11978d37c63622b7d07b191880ef7ec1/src/grow.js#L1346-L1395) and [detailed canopy construction](https://github.com/SamG-Coder/ProcThreeTree/blob/5df8658d11978d37c63622b7d07b191880ef7ec1/src/canopy.js#L37-L84) locate the physical attachment at the centre of the basal row. Find this point by UV in regular grids, letting the corners follow the blade. Detailed shoots start at weight 2/255. Their first ring has six positions and a seventh vertex that duplicates the first across the texture seam. Count the first position once. The original average missed the ring centre by 0.145–0.304 mm.

The [compute shader](../../shaders/deform.comp) evaluates a smooth gust field `B(p) = p + d f(p)`, with zero displacement and zero slope at ground level. Wood normals follow the inverse transpose of its deformation gradient. For each leaf, move its attachment by `B` and rotate the blade around that attachment. Keep the original flutter phase, frequency, amplitude and ramp. Carry the result and its normal in the [polar rotation](https://nhigham.com/2020/07/28/what-is-the-polar-decomposition/) of the branch deformation at the attachment. This is the closest rotation to the local deformation gradient.

For `g = ∇f`, the gradient `I + d gᵀ` acts in the plane of `d` and `g`. Its polar rotation has axis `w = g × d` and angle `atan2(|w|, 2 + d·g)`. With `k = 2 + d·g` and `r = √(k² + |w|²)` the rotated vector is `v + (w × v)/r + w × (w × v)/(r(r+k))`. The expression remains well defined at zero shear. The vertex buffer format, driver size and number of dispatches are unchanged.

At time zero the shader returns the bind geometry exactly. Positions of the current frame and of the last one lie in two runs of one buffer, and the frames take turns with them. During continuous motion the last pose therefore stays where it was written. Seeking evaluates the requested previous time directly. A pause writes the same pose once more, into the other run. The men's bodies and clothes follow the same rule in buffers of their own ([bodies.rs](../../src/accel/bodies.rs)). A pass that moves millions of vertices spends its time on memory, so it reads nothing it could keep apart. Neither pass reads the vertex it replaces, and both write whole blocks: the trees place, roughness, normal and specular weight in 32 bytes, the men place and normal in 16. Writing only some words of such a block without reading it first took longer than reading it.

### How the trunk carries the crown

Applying the full gust as shear also stretched the wood. The current model assigns 80% of the crown-centre wind displacement to coherent trunk bending and 20% to the spatially varying local field. The wave frequencies, direction, onset and overall amplitude stay fixed. Broad crowns reduce the trunk share to at most height divided by radius to bound compression. These proportions and the compliant length are modelling choices.

The [Euler–Bernoulli section assumptions](https://eng.libretexts.org/Bookshelves/Mechanical_Engineering/Structural_Mechanics_%28Wierzbicki%29/01%3A_The_Concept_of_Strain/1.05%3A_Euler-Bernoulli_Hypothesis) motivate rotating each cross section to stay normal to the bent centreline. For tree height `H`, let `L = H/6` and `u = clamp(z/L, 0, 1)`. Set `S = 3u² − 2u³`. The centreline tangent has windward and vertical components `(qS, 1 − (qS)²/2)`, where `q` is the shared lateral displacement divided by `H − L/2`. Its length differs from unity only at fourth order in `q`. Integrating the two components gives the bent centreline. The tangent and its derivative are continuous at the ground and at the end of the bending region.

Apply the local gust first, then carry the result on the bent section. The wood normal accounts for both the shear and the axial compression across a bend. Leaf origins follow the same two motions. Each petiole inherits both rotations without inheriting the local stretch. The two shared wave values for the current and previous times travel in the same 32-byte push constant block as the other pose controls.

The shortest wood edge measures 4.22 µm. Rounding two nearby positions independently at crown height can change their apparent separation substantially. At binding, connected points within `64 × f32::EPSILON × H` (35.9 µm here, capped at 100 µm) can share a motion origin. Each still has a separate vertex ID, index, rest offset and material data. Exact source positions link coincident seams. Limit the offset from a shared origin to twice the threshold. This changes the motion origin of 251 referenced points in V01.

An early test caught five ground points sharing an origin with a neighbour above the soil. A point at height zero picked up a vertical displacement of `2.27 × 10⁻¹³` m. The binding now leaves every point on the support plane at its own origin. The exact equality check remains in place.

This is a controlled small breeze for one full-detail tree. [Wind-tunnel experiments on ficus](https://yakari.polytechnique.fr/Django-pub/documents/tadrist2015rp-1pp.pdf) distinguish bending from torsional flutter. This fixture uses prescribed bending, with no independently modelled torsion or field calibration for elder. Branch joints, blade flex within a shoot, collision and canopy contact remain outside this test. The original asset review still applies.

### When the wind clock wraps

The viewer advances a wind clock in seconds and wraps it after 86,400 s of playback. It used to cut directly from a gust to the rest pose. Both ends of the clock now share a 0.28 s smoothstep ramp on the stem, branch sway and leaf flutter. The end poses use the original positions and normals. The lighting history sees the shorter elapsed interval around the wrap. A seek to an unrelated pose still uses its actual previous geometry.

The [independent CPU model](../../tools/check_tree_reveal.py) gives a maximum 0.7244 mm vertex step from the single-precision time 86,399.984375 s to zero in V01. Positions at 0.28, 3.6, 4.69, 5.69, 6.1 and 17.69 s were identical to the earlier model. This checks the formula using a seek, without waiting a day. The separate vertex-buffer test below requires a maximum step under 2 mm at that transition, a valid previous position on each side and exact rest bytes at both endpoints.

## Repeatable checks

From the project root with the [native toolchain](room/README.md), run the CPU suite and the separate GPU test with ray queries and synchronization validation enabled.

~~~powershell
cargo test --release --locked --offline
cargo test --release --locked --offline wind_gpu -- --ignored --nocapture
~~~

The [GPU test](../../src/accel/deform/tests.rs) reads the actual vertex buffers. It checks exact rest and rewind, current and prior positions across motion, pause and seek, unchanged material channels, unit normals, root displacement against an independent evaluation, and identical live geometry for a rebuild and a refit at 1.46 s.

The sweep samples `t = 4i/119` seconds for `i = 0…119`. For every bark and leaf triangle it checks that the deformed face normal has positive dot product with the rest face normal. Edge strain is the absolute change in length divided by the rest length. Every triangle contributes three edges, so shared interior edges appear twice. Area change is measured on the total geometric area per pose, before alpha coverage.

The independent CPU reference uses double-precision centred differences of the displacement and four iterations of `R ← (R + R⁻ᵀ)/2` for the local polar rotation. Four-point Gauss–Legendre quadrature integrates the stem tangent independently of the shader's polynomial integrals. The test checks each GPU leaf position to 10 µm per axis and each normal component to 0.0001. It applies the same limits to the wood at 0.72 s. The old shear-only wood control uses double precision for displacement, then rounds to the same single-precision metre coordinates before measurement. This diagnostic includes GPU readbacks and CPU inspection. It does not measure interactive frame time.

## Measurements · 19 December 2026

NVIDIA GeForce RTX 5080, driver 616.64, synchronization validation enabled. The final test checked **28,123,080 triangle poses** with zero reversals or collapses. On every frame 637 ground points retained their exact rest position and 7,212 pairs of coincident wood vertices remained coincident. The largest step of any point between consecutive sweep samples was 0.024014 m.

| GPU leaf readback, 120 poses | Pinned row (`8293772`) | Petiole (`6ce6720`) | Petiole and bent stem |
|---|---:|---:|---:|
| Mean absolute edge strain | 0.6815% | 0.000987% | 0.000983% |
| Peak absolute edge strain | 6.9913% | 0.384072% | 0.373924% |
| Largest absolute edge length change | 9.292 mm | 0.000483 mm | 0.000483 mm |
| Largest absolute change in total leaf area | 1.0527% | 0.0000013% | 0.0000109% |
| Furthest leaf vertex displacement from rest | 0.137792 m | 0.135059 m | 0.140671 m |

| Wood, 120 poses | Shear control (CPU) | Bent stem (GPU) |
|---|---:|---:|
| Mean absolute edge strain | 0.343166% | 0.077272% |
| Peak absolute edge strain | 4.524673% | 1.714292% |
| Largest absolute edge length change | 7.788867 mm | 1.541242 mm |
| Largest absolute change in total bark area | 0.5299390% | 0.0998368% |
| Furthest wood vertex displacement from rest | 0.121648 m | 0.122818 m |

Very short edges amplify relative error from single-precision metre coordinates. The peak absolute leaf length error after correction is below half a micrometre. At 0.72 s the final peak displacement of any point was 0.116112 m. The largest extra displacement from the branch field was 0.033784 m at a full-weight tip and 0.000219 m on the attachment rings. The corresponding first trial measured 0.106879 m, 0.034850 m and 0.000249 m.

## Refit and rebuild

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

Four BLASes cover the bark, leaves, studio and emitter. Two deform. The four occupied 14,118,528 bytes in total, the TLAS 2,944 bytes and retained scratch 980,480 bytes. With petiole rotation and stem bending the pose update and rebuild yielded a relative L2 of **0.000898%** across the linear RGB frame. Four of 147,456 pixels differed, with a maximum absolute channel difference of 0.000533 at (184, 121) measured from the top left. Three displayed pixels differed after encoding, by at most three code values per channel. I could see no break in the tree outline or gap under its foot in the pair.

The rebuild traced three fewer path rays and three fewer shadow rays. The earlier pinned-row control measured 0.001726% relative L2 with six differing pixels. Petiole rotation alone measured 0.001546% with four differing pixels. Each comparison covers one frozen pose on one driver.

The [subsequent diagnosis and 120-pose replay](refit/README.md) traced the four remaining differences to ties in nearest float32 hit distances. Both candidates were present in both acceleration structures. The independent double-precision measurements and deterministic tie experiment are recorded there.
