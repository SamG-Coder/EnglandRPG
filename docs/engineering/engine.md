# Native engine design

**Decision E01.** One native Rust application, one custom Vulkan backend and a headless runner sharing the same integrator. Start on Windows x64 with a portability boundary around window, presentation, clocks, files and audio. Rust owns simulation and resource lifetimes. GLSL compiled to SPIR-V runs traversal and shading. Use thin bindings and mathematics libraries. BlenderCLI and TreeGen Studio are offline authoring systems. No browser, scene engine or third-party game runtime in the frame loop.

This is a design contract. Bring a module into existence when the experiment in the [roadmap](../production/plan.md) needs it. An absence from the implementation record means it is pending.

## Ownership and timing

| Owner | Data passed across boundary | Invariant under load |
|---|---|---|
| Platform | Timestamped raw actions, DPI, focus, resize and device events | Bind action names to remappable devices. Release held state on focus loss. Coalesce motion apart from discrete edges. No simulation time from monitor refresh. |
| World | Stable authored IDs, dynamic spawn IDs, generation-checked runtime slots, component arrays and small relationship tables | Reserve dense columns for transforms, velocity and pose. Sparse tables for ownership, promises, testimony, illness and work. No Vulkan types or render callbacks in simulation. Reject stale handles after cell eviction. |
| Tick coordinator | Ordered actions, immutable inputs, transactional changes, reproducible event log | Proposed 60 Hz fixed interaction step, separate calendar rate, cap catch-up and expose debt. Sort parallel changes by tick, issuing ID and sequence. Read interpolated presentation poses only after commit. |
| Jobs | Small bounded CPU task graph, separate I/O queues, pinned GPU submit owner | Load, decompress, animate and prepare independent cells in parallel where measured. Cancellation tokens carry generation. Never wait for disk inside a simulation lock. Join before publishing a complete cell. |
| Presentation extraction | Current and previous transforms, mesh and material handles, emissive state, medium volumes, camera, animation and cut flags | Immutable snapshot, tagged with the two origins and resource generation. Stable IDs survive rebasing. Rendering may drop a snapshot without dropping an obligation. |
| Audio | Listener, event ID, material, source motion, room transitions and timed starts | Mixer thread consumes bounded commands with no file access. Drop a distant secondary rustle before losing speech. Prevent replay of one-shots after reloading. |

Use a right-handed metre frame. Source survey uses east, north, elevation. Canonical asset and first GPU frame use X east, Y north, Z up. Define optical forward and image top for every camera. Blender can share axes. Rotate TreeGen from (x,y,z) to (x,−z,y) once for positions, normals, bind data and wind. Retain f64 geographic reference and integer cell keys. A working proposal uses 64 m cells plus local offsets, testing 32 and 128 m at the church approach. Push camera-relative f32 transforms to GPU. Interpolate in one origin and tag discontinuities. Test a millimetre-scale seam across both positive and negative cell boundaries.

Keep parent links for actual attachments, including a hand and vessel. Place structures, parcels and rights in independent graphs. Check cycles at edit time. Reparent with a retained world transform, collision authority and explicit release velocity. Non-uniform shear needs a proper inverse transpose and support in collision. Reject unsupported transforms during cooking.

## Frame and memory

Begin serially for correctness. Enumerate capabilities, timestamp periods, queue bits, heaps, surface formats, scratch alignment and adapter identity. Build bottom-level structures (BLAS) from stable indexed local meshes and a top-level structure (TLAS) from instances. Use identical primitive order for material lookup and traversal. Resource ownership must outlive submitted work. Destroy dependencies before owners on resize, failure and exit.

The [Vulkan acceleration structure specification](https://docs.vulkan.org/spec/latest/chapters/accelstructures.html) provides no ordering among builds in a single build call. Use separate commands and [explicit memory dependencies](https://docs.vulkan.org/guide/latest/synchronization_examples.html).

| Producer → consumer | Dependency |
|---|---|
| Transfer or compute skinning → BLAS input and shading | Transfer or shader write to AS build shader read and compute shader read. Include the position and index ranges. |
| BLAS build → TLAS build | AS write to AS read. Reused scratch also needs ordered reads and writes. Query minimum device-address alignment, align the actual address and bound the remaining range. |
| TLAS build → query shader | AS write at build stage to AS read at compute. Update descriptors only once previous readers retire. |
| Transport → history, filtering, display, capture | Shader storage writes to the next shader or transfer reads. Order running means across frames. For host readback wait completion, invalidate non-coherent ranges and account for atom size. |
| Display → acquired surface → present | Scope the acquire wait to first access. Track layout and ownership. A present semaphore belongs to a safe reuse cycle. Defer resize on zero extent. |

Scale to suballocated device-local geometry and texture pages, a bounded staging ring, separate scratch arena, transient frame storage and persistent histories. Group by memory type and alignment. Retire via timeline values covering **every** using queue. Track per-resource committed and resident bytes, allocator waste, peak in-flight scratch, device heap usage and budget where available. Estimate host cache and process working set independently. Reserve headroom for the OS. Degrade streaming priority before memory pressure makes swapping visible. Never mislabel buffer sums as measured VRAM.

### World visibility and deformation

1. Start with conventional instancing. Separate rigid transforms, reusable meshes, deforming meshes and static chunks. Compare BLAS splitting by empty space and overlap. Pool and compact static BLAS after a measured break-even. Use the [vendor guidance](https://developer.nvidia.com/blog/best-practices-for-using-nvidia-rtx-ray-tracing-updated/) as test hypotheses. Log construction, refit, traversal and memory together.
2. Change a door transform in the TLAS. For bones and foliage emit positions plus previous positions before traversal. Refit only when topology and build rules permit. Measure stretch and traversal time against a rebuild. Rotate buffers and amortise rebuild spikes. A wind phase shared by every tree is visible repetition. Group only compatible deformation states and test phase staggering against both cost and silhouette.
3. Use GPU-generated work lists and indirect dispatch for active instances where the device supports it. Simulate ground contacts around the player even behind the camera. Keep an out-of-view emitter, hill, treeline or building in the ray scene if it can block sunlight, appear in a mirror or contribute indirect flux. Raster occlusion alone never removes one.
4. Prioritise residency by arrival time, interaction, shadow extent, reflection footprint, projected solid angle and indirect contribution. Represent the whole relevant horizon with conservative far geometry. Replace a parent proxy atomically after all covering children are ready. Keep doors and openings at a compatible state across detail levels. Evaluate diffuse and specular path footprints separately. Duplicate overlapping geometry can double extinction.
5. Prototype compressed source blocks, cell-local quantisation with a shared seam grid, BC colour, normal and data texture mips and ray-cone mip selection before virtual geometry. Decompress valid build input before BLAS construction. Measure metres of error and reject quantisation erasing a silhouette or moving a latch. Demand feedback requests finer mips asynchronously with coarse fallback. If stalls persist compare clustered hierarchical geometry against cell HLODs on bytes, BLAS churn, crack rate and off-axis lighting error. Never stream only what a depth buffer saw.
6. Predict next cells from time-to-arrival and observed p95 disk → decode → upload → build time. Bound the queue, prefetch a turn behind the rider, cancel stale requests and retain a coarse parent on failure. Keep save state independent of residency. Teleport is a loading transition with declared history invalidation.

## Physical and persistent world

Use a kinematic capsule with swept tests and measured step, head clearance and slope limits. Use a static triangle acceleration structure for ground and simple tested convex shapes for doors, vessels and limbs. A broad phase selects candidate contacts, followed by continuous tests for quick tools and constrained hinges. Fix contact order and tolerances. Keep simulation collision and rendering linked by asset and version. Debug by overlaying contact normals, sweep volumes, hinge axes and held-object clearance. Render geometry remains the occluder.

Animation uses a reference skeleton, local transforms, rest poses, clip curves, event contacts and labelled sockets. Evaluate locomotion from ground velocity and gait phase. Blend a reach, solve hands to real grips, align feet to the traversed slope and shift pelvis under load. At hand-off switch authority once. Compare the hand path, fluid surface and pace under empty and partial loads. A moving doorway must clear toes, shoulder, cloth and cargo. Instrument contact drift over a full stride. Budget distant pose rates by projected **and** lighting change.

Bake walkable patches and portal links from reviewed collision. Separate human, animal and vehicle clearance, weight, turn radius, footing, door rights and temporary closures. A* over portal costs selects the corridor. Recheck steering against current occupancy. Near actors reserve the same bench, gate and work space they use. Distant travel commits route, destination, time and exceptions. Promoting a traveller reconstructs the correct position on that route without manufacturing another arrival.

Checkpoint a versioned manifest, stable entity states and relationship graph, mutable cell deltas, calendar, deterministic random streams, in-flight reservations, inventory, witness beliefs, weather and ordered events. Exclude GPU handles, wall-clock times and runtime slots. Write a bounded temporary generation, validate length, checksum and references, flush then publish atomically and keep a previous generation. Test truncation, torn writes, unsupported versions, migration, missing assets, cross-cell handoff and repeated load. Replay the same input with a different load order and compare canonical state. Freeze corrupt cells for recovery without overwriting the last good save.

## Editor and diagnosis

Use command-line inspection and hand-authored scene records first. The atlas is the initial terrain inspection tool. Add recorded operations with undo and source IDs for terrain cuts, planting exclusions, sockets, material parameters and light paths. One picked surface should trace through instance → source mesh → material → revision → reference → review. A viewing tool cannot grant approval. Inspect a render graph dump, barrier validation, random seed, ray path contributions, heat maps for stack depth, alpha candidates and disocclusion. Capture raw data, crop, build revision and performance as one replayable package. A render integration test must fail explicitly if hardware or a required validation layer is missing.
