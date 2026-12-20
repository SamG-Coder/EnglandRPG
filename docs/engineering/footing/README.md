# Walking through the shutter study

This [manual camera](../../../src/footing.rs) is available in the [original room](../aperture/README.md) and the [mapped version](../grain/README.md). The positions, dimensions and speeds are choices for inspection. They carry no claim about historical stature, gait or reach. The scene remains a lighting test.

## Inspect the light

Launch [Walk.cmd](../../../Walk.cmd). Watch the prop cross the opening, then take over with **WASD**. Left-click once to capture the mouse and hide the cursor. Release the button and move the mouse to look around. **Esc** frees the cursor, and pressing it again quits. **Tab** toggles mouse look. Switching windows releases the pointer and clears held movement. You can also look with the arrow keys.

Walk at 1.85 m/s or hold either **Shift** key to run at 4 m/s. Diagonal travel has the same speed. Walk along the front of the board and approach the wall on its right. Turning back from there makes it easier to see when the shutter casts its shadow across the blade.

**C** switches between walking and free inspection. **Q/E** enters flight and changes height. Switching back to walking retains the horizontal position if there is space. Inside a wall, on the trestle or outside the floor it returns to the starting point. **P** follows the authored camera. **R** restores the initial view. The scripted route and all headless reference captures bypass the walking controller.

## Geometry and limits

- The controller reads the exported triangle positions and verifies the diagonal of each grid cell in the [floor](../../../tools/blender/aperture_shell.py). Eye height is 1.60 m above the mean of nine triangle-height samples across a 16 cm square. This softens the response to individual chalk chips. Looking up or down leaves travel horizontal.
- A 220 mm radius represents the clearance around the camera. Every disconnected static piece with triangles reaching below 1.85 m contributes a projected rectangle. Floor, small embedded debris and the light have no obstacle rectangles. Sweep the disk over the entire requested displacement. Check both the rectangle sides and rounded corners, retain a 0.5 mm contact margin and project the remaining displacement onto the tangent. Stop after at most six contacts.
- The shutter uses **one conservative rectangle over the whole swing**. It includes the boards, straps, eyes and handle. Extract 33 rigid poses with the [same transform as the renderer](../../../src/motion.rs). Expand the sampled bounds by half the largest adjacent chord times the tangent of one quarter of the angular step, plus 0.1 mm. This covers the bowed arc between poses. It prevents walking into the opening even while the leaf is elsewhere. Switch to free inspection for tight views.
- This approximation can stop movement early at uneven walls, braces and overhangs. It has no articulated body, crouching, stair traversal, physics response or interaction with the shutter. It cannot validate the [construction joints](../aperture/contacts.md).

## Checks

Run `cargo test --release --offline --locked footing::` in the project root. The tests use the frozen aperture fixture. They cover a handoff at 121 camera positions, enclosure of the shutter vertices at those poses, flight recovery, slow lateral motion against a wall, rounded corner contact, and a walk around the upright. Single 10 m requests and repeated shorter advances stop at the same four Y coordinates within 0.01 mm in this test.

| Approach from Y −2.32 m towards the opening | X in metres | Approximate stop Y in metres |
|---|---:|---:|
| Upright | −0.48 | −1.696 |
| Board | −0.95 | −1.178 |
| Shutter sweep | 0.34 | −1.305 |
| Wall foot | 1.31 | −0.372 |

Additional CPU measurements on 19 December 2026 used the same code in a separate release test harness. With both exports the eight legs in `route_around_post_at_floor_height` covered 10.628 m in 514 moving samples at 1.25 m/s and 60 Hz. Eye height ranged from 1.580 to 1.610 m. The largest change per moving sample was 2.10 mm. The support average deviated from the triangle directly under the centre by at most 4.68 mm on that walk.

The original yielded 136 rectangles and the mapped version 181 because separate texture seams can split connected components. All 366,823 eligible static triangles in each export had their three corners inside a common obstacle rectangle. Sampling every unique shutter vertex at 241 poses gave 9,764,356 and 10,083,440 enclosed positions respectively. A further 10,000 requested steps per fixture, from 0.1 mm to 10 m, included 6,495 first contacts in each. An independent double-precision nearest-distance calculation split each segment at rectangle-side crossings up to the first contact. The minimum clearance was 220.495 mm. These CPU checks do not measure rendering speed or certify a player rig.

## Steering while following a moving shadow

Use the player controls to repeat the same turn at high and low frame rates. The easiest check starts six seconds into the guided walk. Press **D** and **Left arrow** together for two seconds. The eye should round the end of the shutter's safety region. On the previous steering code, a 30 Hz draw interval ended back beside the post.

**What changed on 20 December.** A held turn used to rotate the view first, then walk the entire stride along the new heading. The eye now follows the changing heading in steps of up to 1/240 s. Each sweep takes its direction at the middle of the interval. The current controls request at most 7.71 mm per step when walking and 16.67 mm when running. Carrying the trough in the village limits speed to 1.25 m/s and keeps the player on the ground. The camera, light, shutter and wind share the elapsed interval up to 125 ms. Longer interruptions still cap the advance. A resize holds the clock. Scripted film captures use their own fixed times.

At the curved end of the shutter a second bug could discard the rest of a stride. Starting from (0.69377774, −1.2313138) m and stepping by (−0.042338498, 0.045975015) m touched the corner after about 0.14 mm. Rounding the position moved the next tangent imperceptibly inward. The next five sweeps repeated that contact, exhausting the solver and losing 6.04 mm of sliding. Projecting directly onto the tangent and ignoring roundoff at grazing incidence preserves the remainder. The 0.5 mm clearance margin and final check against the 220 mm radius still apply.

### CPU checks

Run `cargo test viewer::input::tests -- --nocapture` to check [capture and movement](../../../src/viewer/input/tests.rs). On Windows a separate probe calls the real cursor APIs on a hidden, inactive window. The report distinguishes requests accepted by the window system from fallback checks on local input state. The probe never sends desktop input. To verify cursor visibility and physical mouse delivery, use the visible viewer.

One test holds **Shift + W + D + Right arrow** for a quarter second and feeds local mouse events at half the keyboard turn rate. It checks both directions of mouse motion while looking slightly upward. At 8, 16, 20, 32, 44, 60, 144 and 240 Hz each horizontal position must stay within 0.1 mm of the calculated 4 m/s arc. A separate run toward a wall checks the 125 ms frame limit, clearance and floor support. The tap tests check that a released Shift cannot accelerate a held walk.

The [controller test](../../../src/viewer/input/tests.rs) checks the analytic path of a one-second right turn and a two-second move around the shutter at 8, 15, 20, 30, 44, 60, 144 and 240 Hz. A separate [contact regression](../../../src/footing.rs) checks the lost slide and a return toward the same corner.

An earlier local CPU harness started at 60 equally spaced poses on the guided walk through the revised mapped room, before the walk and run speeds changed. At each pose the camera spent two seconds going forward on a left turn, forward on a right turn, left on a right turn and right on a left turn in separate runs. Each combination ran through four sequences of variable frame times, with the final interval shortened to land at exactly two seconds. Each row covers 960 endpoints. The reference used the revised controller at 480 Hz. Reproduce the two regressions with `cargo test --release held_turn` and `cargo test --release rounded_shutter`.

| Frame interval | Previous p95 endpoint difference | Revised p95 | Revised maximum |
|---|---:|---:|---:|
| 7–17 ms | 66.75 mm | 1.17 mm | 7.31 mm |
| 16–35 ms | 137.93 mm | 1.27 mm | 8.21 mm |
| 22–50 ms | 180.71 mm | 1.28 mm | 8.57 mm |
| 35–117 ms | 894.51 mm | 1.44 mm | 9.08 mm |

These are distances between camera positions in three dimensions. The last row includes the cost of the old 50 ms clock limit. This comparison measures timestep sensitivity within the same simplified model of the room. It does not establish GPU speed, mouse delivery, a physical body or a historically appropriate gait.
