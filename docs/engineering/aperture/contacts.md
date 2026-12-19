# Assembly and shutter clearance

**Rejected for production.** The [lighting study](README.md) uses intersecting members and embedded dressing. It is useful for opaque light transport at the sampled positions. It has no approved collision surface or complete carpentry.

## Results on the delivered base

| Test | Observation |
|---|---|
| Reopen the compressed Blender file and run `validate` | Passed with 19 meshes, 336,732 vertices and 341,712 faces before export triangulation. |
| BlenderCLI `shape audit` with `full` enabled | **Failed** with 14 grouped meshes reporting internal overlap and 27 of 171 inter-object pairs reporting contact. All 19 meshes and all pairs checked. No overlaps declared accepted. |
| [Separate section check](../../../tools/blender/aperture_checks.py) | 647 contiguous sections. No intersecting pair of disjoint-index triangles within a single section was detected. The check uses the generator’s contiguous vertex ordering and excludes face pairs sharing a vertex. It does not test every kind of fold. |
| Physical sweep | The rigid leaf cleared the other 18 meshes at 110 orientations, one per whole degree from 0° to 109° from closed, using a 0.35 mm minimum test distance. This includes the 21° to 109° runtime range and an extra 21° towards the closed position. Discrete poses leave inter-sample behaviour unproven. |
| Binary | All 667,788 triangles had positive computed area. The smallest area was about 2.66 × 10⁻⁹ m². The two lamp triangles form a separate mesh. |

## The 27 flagged pairs

The values below are intersecting triangle-pair counts in the BlenderCLI audit. They depend on tessellation and do not measure penetration depth. Each pair appears once. An explanation records the modeling operation responsible. It does not waive the audit result.

| Group | Counterpart and count | Interpretation and remaining work |
|---|---|---|
| Envelope | Walls 278, Floor 630, Plinth 7,639, Roof 454, Frame 1,292, Opening 938, Canopy 839 | The two light stops and a backing behind the chalk run into the sides, ground and eaves. These optical surfaces would be removed when the house has a complete exterior and closed reveals. Preserve the seal test before adopting a replacement. |
| Walls | Floor 1,386, Plinth 486, Roof 4,033, Frame 3,226, Opening 1,836, Canopy 862 | The daub terminates inside wood, stone, eaves and ground. A real build needs bounded panels, an exposed edge and appropriate gaps or packing. |
| Floor | Margins 6,680, Plinth 2,408, Upright 146, Working board 388 | Straw and chips are set into the tread, and the underpinning and feet extend below it. Position the plank feet individually at measured bearings before adding collision. |
| Margins | Plinth 8, Upright 17, Working board 8 | Small chips and straw cross other solids at the boundaries. This is incidental dressing overlap. Remove or move those pieces for a finished asset. |
| Frame | Plinth 2,607, Roof 1,002, Opening 321 | The sleeper, upper ends of studs and opening members overlap at bearings. The study lacks cut seats or fitted joints. |
| Roof | Upright 226, Opening 330, Canopy 8,132 | The prop catches the nearer purlin. The jambs run into the wall plate. Laths and rafters enter the coating. Review cuts at the first two contacts and define the thickness of the roof covering. |
| Opening | Pintles 72 | Two fixed iron supports enter the jamb. Their bores and timber seats still need explicit cut geometry. |

The full audit found no inter-object intersection involving the moving leaf, emitter, individual knife, red ware, bowl, fruit group or linen at the starting pose. The shutter sweep separately checks the rotating part. Thin contact tolerances, physical stability under load and caulking remain outside the test.

## Internal group contacts

Each mesh may contain several independently shaped sections. For example, the shutter combines three boards, crossing battens, wrought fittings, bored eyes, iron nail parts and a pull. The checker makes an edge between two sections when their triangles overlap. The cluster count is the number of connected sets in that graph. Four unsupported jamb pegs initially formed four extra sets. Extending their concealed ends into the jamb brought the opening down to one set.

| Assembly | Sections | Clusters | Intersecting face pairs reported by the full audit |
|---|---:|---:|---:|
| Walls | 7 | 3 | 1,008 |
| Plinth | 60 | 1 | 10,294 |
| Margins | 253 | 219 | 747 |
| Canopy | 140 | 1 | 2,303 |
| Roof | 67 | 1 | 12,828 |
| Upright | 4 | 1 | 426 |
| Opening | 15 | 1 | 3,906 |
| Frame | 5 | 1 | 486 |
| Pintles | 8 | 2 | 400 |
| Shutter | 46 | 1 | 5,405 |
| Working board | 15 | 1 | 3,001 |
| Comparator | 2 | 1 | 266 |
| Crop | 16 | 8 | 572 |
| Personal knife | 2 | 1 | 31 |

The two pintles are independent. Each apple is joined only to its own stem. The mesh for the red vessel still comprises its body and overlapping handle. The five other meshes, Envelope, Floor, Bowl, Linen and Emitter, have no reported internal crossing. The shadow stops, boards and joins require separate treatment if this experiment is ever used for production design.
