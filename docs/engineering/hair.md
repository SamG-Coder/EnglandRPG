# Hair

Each fitted man carries about 270,000 separate hairs as geometry, most of them fine down on the body. Every strand is a three-sided tube that any ray can hit, so hair shades itself and the skin below it. A strand is 0.02 to 0.17 mm wide. At conversation distance one pixel covers 0.6 mm and holds several strands. That shapes how hair is lit and filtered.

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

## Several strands in one pixel

Every frame a jittered ray meets another strand with its own shade, depth and shadow, and the picture of a lock is the mean over those frames. The general temporal and spatial filters handle that well as long as each strand finds its own history. With the two faults below fixed, hair needs no filter of its own.

A separate hair filter was built and dropped. It averaged shade and light together and shared them between neighbouring strands. Held still it flickered about a fifth less, but it kept little more than half of the fine detail, and locks smeared into wool as soon as the camera moved.

## Two faults that looked like hair noise

* The slow fade of the showroom lamps counted as a light being switched. It cleared the history of every surface on every frame, and hair showed it most. Village light never fades that way, which is why hair was clean there.
* Scalp hair and eyeballs of a man who stands still kept the place they had before the pose was applied as their previous position. They reported 10 to 12 pixels of motion that never happened, so their history came from the wrong place. Every part now starts in its pose.

## Groom

The strands come from the [HumanGenProc exporter](https://github.com/SamG-Coder/HumanGenProc) with `--natural-groom`. Its notes describe how hairlines thin out, how locks form and how pigment varies. Without the flag the exporter writes the earlier banks and the engine draws those too.
