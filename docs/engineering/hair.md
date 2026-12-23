# Hair

Each fitted man carries about 270,000 separate hairs as geometry, most of them fine down on the body. Every strand is fitted as a three-sided tube, and cards that know round threads draw it as one. Any ray can hit it, so hair shades itself and the skin below it. A strand is 0.02 to 0.17 mm wide. At conversation distance one pixel covers 0.6 mm and holds several strands. That shapes how hair is lit and filtered.

## Light in one strand

[`fibre.glsl`](../../shaders/fibre.glsl) answers for the whole visible width of a strand instead of the facet a ray happened to meet. That facet is one of three flat sides of the tube and says nothing about the hair.

| Part | Source |
| --- | --- |
| White reflection, tilted towards the root by the scales | [Marschner et al. 2003](https://doi.org/10.1145/882262.882345) |
| Coloured return from the far wall, light passing straight through | The same model, with the closed fits of [Karis 2016](https://blog.selfshadow.com/publications/s2016-shading-course/) |
| Broad share in all directions, some of it through the strand | A matte round shaft averaged over its width |

The narrow forward lobe only connects to lamps, fires and the sun. One path a pixel cannot follow it through a lock, so scattered paths carry that energy in the broad share. A shadow ray towards a light behind the strand starts beyond its far wall. Every other strand still blocks it.

Four tuned numbers sit at the top of the file. `FIBRE_BODY` and `FIBRE_GLOW` hold the original fittings near the brightness they had before this model. `FIBRE_SHEEN` keeps the white reflection below that of clean hair. At full strength it turned the brown hair of both men grey under an open sky. `FIBRE_THROUGH` is the part of the broad share that leaves by the far side.

The energy check in `src/fibre_test.rs` runs with the ordinary tests. The ignored test `strand_light_gpu` compares rendered film with an independent integral, for the connection to a lamp and for paths that reach it by themselves.

## Round threads

A tube says the same thing many times over. The three corners of a ring share their colour and roughness, and six faces lead from one ring to the next. Hair is about four fifths of all triangles in a man, and it was most of what he took on the card.

With [linear swept spheres](https://docs.vulkan.org/refpages/latest/refpages/source/VK_NV_ray_tracing_linear_swept_spheres.html) the card gets a strand as a chain of round pieces instead ([hair.rs](../../src/accel/hair.rs)).

| | Tube | Thread |
| --- | --- | --- |
| One ring | 408 bytes for three corners | 52 bytes for the middle at rest, now and one frame ago, the radius, the joints that move it, colour and roughness |
| From ring to ring | 144 bytes for six faces, listed twice | 4 bytes |
| The same in the ray structure, measured on the body of the first man | 374 bytes | 66 bytes |

With three men in the Village, each loaded with all his clothes, 7,140 MiB of the card are in use instead of 9,240. The third man alone takes 701 MiB instead of 1,586. The corners of the whole scene also fit in one buffer again, so 1.4 GiB of them no longer wait in main memory as a second copy.

**Width.** Seen from the side a tube is as wide as 1.654 times the distance of its corners from the axis, if one takes the mean over all sides. The thread has just that width. Density, shade and brightness of a lock stay as they were fitted. In nineteen patches of hair, beard, brow and skin of three men, 0.5 to 8 m away and in sun and shade, threads were 0.3 % darker to 2.2 % brighter than tubes, and their fine detail differed by at most 3 %.

**Hits.** The rest of the renderer goes on thinking in triangles. A hit on a piece takes the number of the first of the six faces that the piece stands for. It keeps how far along the piece it lies and on which side of the axis. Whoever asks for the corners of that face gets a face on a tube around the same axis, and its lengthwise edge lies where the ray went in ([hair.glsl](../../shaders/hair.glsl)). Light, wet blood and wounds therefore treat both forms alike.

**Under clothes.** Every garment lists the strands that lie below it from root to tip, except near its edges ([coverage.py](../../tools/people/wardrobe/coverage.py)). While he wears it they have no structure and nothing moves them. When he takes it off they come back after six frames, one group in each. By then the skin has settled in the picture. Hair that came at once would stand out on it as broken specks for two frames. A garment that has been cut open hides nothing.

**Order.** The hair of everybody lies at the end of the scene ([scene/hair.rs](../../src/scene/hair.rs)), so the buffers of all other surfaces can end before it. A wound that moves a hair always moves whole rings.

The choice is made while a scene loads. Other cards keep the tubes, and `--hair triangles` keeps them for a comparison. A scene without hair runs the shaders it had before.

## Several strands in one pixel

Every frame a jittered ray meets another strand with its own shade, depth and shadow, and the picture of a lock is the mean over those frames. The general temporal and spatial filters handle that well as long as each strand finds its own history. With the two faults below fixed, hair needs no filter of its own.

A separate hair filter was built and dropped. It averaged shade and light together and shared them between neighbouring strands. Held still it flickered about a fifth less, but it kept little more than half of the fine detail, and locks smeared into wool as soon as the camera moved.

## Two faults that looked like hair noise

* The slow fade of the showroom lamps counted as a light being switched. It cleared the history of every surface on every frame, and hair showed it most. Village light never fades that way, which is why hair was clean there.
* Scalp hair and eyeballs of a man who stands still kept the place they had before the pose was applied as their previous position. They reported 10 to 12 pixels of motion that never happened, so their history came from the wrong place. Every part now starts in its pose.

## Groom

The strands come from the [HumanGenProc exporter](https://github.com/SamG-Coder/HumanGenProc) with `--natural-groom`. Its notes describe how hairlines thin out, how locks form and how pigment varies. Without the flag the exporter writes the earlier banks and the engine draws those too.

## Cost

**Threads against tubes.** Measured on 23 December 2026 with an RTX 5080 at 1920 × 1080 and DLSS Quality, with the machine to itself. Three men stood in the Village at noon. Both forms ran twice in turn, and each view counts 86 frames of a run. The table gives whole frames in milliseconds, the median and in brackets the 95th percentile, as the mean of both runs. No median differed by more than 0.15 ms from one run to the other.

| View | Tubes | Threads |
| --- | --- | --- |
| Face of the first man, 0.4 m | 15.6 (16.3) | 13.7 (14.2) |
| His head from the side | 16.4 (16.9) | 14.3 (14.7) |
| His nape | 15.3 (15.7) | 13.1 (13.5) |
| Head of the second man from the side | 16.3 (16.9) | 14.2 (14.6) |
| 2 m | 16.5 (17.2) | 14.3 (14.9) |
| 8 m | 16.0 (16.5) | 14.0 (14.5) |
| Whole figure | 15.2 (15.6) | 13.1 (13.6) |
| Chest without the shirt | 15.4 (15.9) | 13.2 (13.7) |
| Through the player's own eyes | 14.2 (14.7) | 12.1 (12.6) |

Moving the men and closing their structures takes 4.3 ms of that instead of 6.1.

**The light model and the groom.** Measured on 22 December 2026, when all hair was still drawn as tubes, with an RTX 5080 at 2560 × 1440 and DLSS Quality, rendered frames only. Each man stood in the Village while the camera held five views for 60 frames each. The table gives milliseconds of path tracing in the fastest tenth of the frames, because other programs shared the card and can only add time. The earlier build measured twice agreed within 1 % in four views. The fifth, the back of the head, was disturbed the second time.

| View | First man, before | After | Second man, before | After |
| --- | --- | --- | --- | --- |
| Face | 13.7 | 13.9 | 14.6 | 14.4 |
| Three-quarter | 15.0 | 15.3 | 16.2 | 15.7 |
| Back of the head | 6.9 | 7.4 | 9.1 | 8.4 |
| Beard | 14.0 | 14.3 | 14.1 | 14.1 |
| Whole figure | 13.1 | 13.1 | 13.2 | 13.2 |

The light model alone adds 0.3 to 0.4 ms on average where a head fills the picture and 0.1 ms for the whole figure. The new groom of the second man saves more than that. Filters and output take the same time as before.

With the whole Village loaded, memory on the card went from 7378 to 7407 MiB for the first man and from 7440 to 7669 MiB for the second, whose curls have more separate strands.
