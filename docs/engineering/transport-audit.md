# Does a leaf have the same slope on both sides?

**Phase 2B · V01 · 19 December 2026.** The [flat sheet](optics/README.md#thin-tissue-and-overlap) passed its diffuse test. A [TreeGen blade](elder/README.md) adds a tangent-space normal map. The original [material evaluation](../../shaders/material.glsl) reoriented the base normal to face the ray. Its UV tangent stayed fixed and the handedness check restored the sign of the bitangent. The slope in those two axes stayed fixed when the sheet turned over. This gave one surface two different slopes.

For the paired version, record whether the interpolated normal was negated to face the oriented geometric normal. Negate the tangent-space X and Y components on that same branch for a mapped thin sheet. Keep the original base, view and geometric validity checks. The sign must follow the authored normal. On 25,848 of 161,660 V01 leaf triangles the mean vertex normal opposes the winding. No change to triangle order, alpha, UVs or either side's tissue weight is required.

## Two views of one point

The [CPU audit](../../tools/check_transport_audit.py) intersects all candidate leaves at the original camera samples of frame zero. It selects recorded primary leaf hits and checks the nearest alpha-passing range to 0.1 mm. It uses the packed normals and a separate bilinear lookup. Both [front](foliage/front.md) and [back](foliage/README.md) walks matched every recorded leaf range at 192 × 108, seed 1, zero wind. Original RTX 5080 guide digests begin `5a075cea60c6668d` and `d8013b00a15e490e` respectively. Driver 2584739840, Vulkan validation enabled.

| Original convention | Hits | Native normal vector error at p99 | Errors over .001 | Median paired angle | Peak paired angle | One side dark | Diffuse gap |
|---|---:|---:|---:|---:|---:|---:|---:|
| Front | 11,848 | .000083 | 0 | 3.83° | 22.24° | 268 | 6.84% |
| Back | 16,888 | .000095 | 3 | 3.75° | 24.73° | 242 | 6.55% |

Reverse the viewing ray at the same point. Compare one normal with the negative of its counterpart. Use a single direction towards the panel centre with no occlusion. On the light side divide the diffuse response by its reflection weight, on the far side by the transmission weight. Remove the shared tint, 1/π and diffuse mixing factor. This leaves two clamped incident cosines. Divide the sum of absolute differences by the sum of light-side cosines. In the paired CPU calculation the gap and the unilateral dark count both reach zero in both views. This control isolates the diffuse sheet law. It omits actual visibility, panel area, glossy light and bounces.

## What remains during movement

At each point swing the eye from −0.5° to +0.5° about world Z, with the lamp and point held fixed. Keep only rays with absolute geometric view cosine above .02 at the centre. The same side stays visible. Count changes in the normalised incident cosine. Also integrate the diffuse lobe under a uniform white hemisphere. For a tilted cosine lobe the projected area above its geometric horizon is `(1 + dot(n, ng)) / 2` of the full disk, with the same fraction for transmission. The table gives the lost area averaged over the original camera hits. Each row keeps the normal map. The first three variants per walk use the original view thresholds.

| Walk and model | Replaced or lifted | Mean area lost | Turn points | Changes > .10 | Changes > .30 | Peak change |
|---|---:|---:|---:|---:|---:|---:|
| Front, initial | 3,914 | 16.29% | 11,846 | 42 | 24 | .905 |
| Front, paired | 3,914 | 16.35% | 11,846 | 42 | 24 | .911 |
| Front, paired with area normals | 202 | 1.15% | 11,846 | 4 | 0 | .184 |
| Front, paired with view lift | 3,981 | 21.53% | 11,846 | 0 | 0 | .076 |
| Front, area normals with view lift | 253 | 1.18% | 11,846 | 0 | 0 | .025 |
| Back, initial | 5,653 | 18.10% | 16,881 | 74 | 70 | .967 |
| Back, paired | 5,653 | 18.19% | 16,881 | 74 | 69 | .967 |
| Back, paired with area normals | 159 | 1.19% | 16,881 | 6 | 2 | .555 |
| Back, paired with view lift | 5,734 | 23.21% | 16,881 | 0 | 0 | .019 |
| Back, area normals with view lift | 199 | 1.20% | 16,881 | 0 | 0 | .025 |

The original smooth crown normals can approach the geometric horizon. The hard fallback to a triangle normal can then change the diffuse response abruptly. The area-normal control sums triangle cross products at each shared leaf vertex and normalises before barycentric interpolation, preserving split indices. It leaves the source pack intact. Two large jumps remain in that control with the original view thresholds.

A second control lifts the mapped normal continuously. First construct the paired normal with only the geometric validity test on the map. Let `h` be the geometric view cosine, floored at 1e−8. Add `max(0, min(.01, .95 h) − dot(n, wo)) / h` times the oriented geometric normal, then normalise. This brings the unnormalised projection to the required clearance before normalisation. Count points that needed a lift in place of counting replacements. The lifted authored normals show fewer jumps and **more** geometric clipping. The area normals with lift retain both gains. These fixed-hit experiments measure one term of the transport equation. Use fresh matched references to assess full-frame changes.

## Native checks after correction

The paired build v55 and continuous build v56 each ran the full 120-frame front and back walks twice, with `--leaf-normals authored` and `--leaf-normals surface`. The latter derives area normals for leaves during import. All four variants per walk used level 5 opacity micromaps, one path and one connection per vertex, depth 12, and the same device and camera as above. Executable SHA-256 prefixes were `596e9de97c3556da` and `bdbaa9dc789709db` respectively.

| Build and imported normals | Front p99 | Peak | Over .001 | Back p99 | Peak | Over .001 |
|---|---:|---:|---:|---:|---:|---:|
| v55 authored | .000083 | .000481 | 0 | .000091 | .004309 | 1 |
| v55 surface | .000089 | .000485 | 0 | .000097 | .004225 | 1 |
| v56 authored | .000077 | .001613 | 2 | .000078 | .004309 | 3 |
| v56 surface | .000086 | .000482 | 0 | .000095 | .004236 | 1 |

Each column measures frame-zero Euclidean distance between the recorded and predicted normal, with 11,848 front and 16,888 back matches. All eight recordings matched their intended model at the stated tolerance. One backlit point still exceeds .001 with the lifted area model. Across **all** 120 frames of each walk, the four variants matched byte for byte on primary metadata including motion, primary range and every nonleaf normal. The front walk contained 1,419,995 primary leaf hits, the back walk 1,973,873. Lighting can change along every path touching a leaf, including paths originating on the ground.

## Reproduce

With the original material in `f7fa322`, run from the project root. The first two commands record the full walks and their references in fresh directories. Omit them to inspect existing analysis films. The last two are CPU only.

~~~powershell
python tools/check_foliage_front.py live --out out/audit/front --exe out/EnglandRPG.exe --references
python tools/check_foliage.py live --out out/audit/back --exe out/EnglandRPG.exe --references
python tools/check_transport_audit.py out/audit/front/live --expect initial
python tools/check_transport_audit.py out/audit/back/live --expect initial
~~~

The two route files above can be reused with a later build. The example runs the lifted model on the front route with each set of normals. For the back route use `out/audit/back/walk.json`, exposure −3.25 and fresh output names.

~~~powershell
out/EnglandRPG.exe fixtures/elder/V01.treegen --validate --route out/audit/front/route.json --width 192 --height 108 --depth 12 --exposure .75 --micromap 5 --temporal --record analysis --leaf-normals authored --sequence out/audit/front/lifted
out/EnglandRPG.exe fixtures/elder/V01.treegen --validate --route out/audit/front/route.json --width 192 --height 108 --depth 12 --exposure .75 --micromap 5 --temporal --record analysis --leaf-normals surface --sequence out/audit/front/surface
python tools/check_transport_audit.py out/audit/front/lifted --expect lifted
python tools/check_transport_audit.py out/audit/front/surface --expect surface-lifted --control out/audit/front/lifted
~~~

For v55 use `--expect paired` with authored normals or `--expect smooth` with area normals. The checker requires at least 99.9% of matched native guide normals to fall within .001 Euclidean distance of the selected CPU model. A few grazing samples can cross the hard view threshold. The original back view has three outliers, including one distance of .04853. Keep the individual peaks in the report.
