# Walking through the shutter study

This [manual camera](../../../src/footing.rs) is available in the [original room](../aperture/README.md) and the [mapped version](../grain/README.md). The positions, dimensions and speeds are choices for inspection. They carry no claim about historical stature, gait or reach. The scene remains a lighting test.

## Inspect the light

Launch [Walk.cmd](../../../Walk.cmd). Watch the prop cross the opening, then take over with **WASD**. Try walking forwards while looking up at the tie. Look around with a left drag, the arrows or **Tab** for mouse look. Hold **Shift** to slow down. Walk along the front of the board, then approach the wall on its right. Turning back from there makes it easier to see when the shutter casts its shadow across the blade.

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
