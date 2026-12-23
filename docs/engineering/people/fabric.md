# Linen, wool and leather on the fitted residents

22 December 2026 · [Running the review](../../running.md) · [Household cloth](../holding/materials.md) · [Sources](../../history/sources.md)

Both men wear linen, fulled wool and calfskin. This page records how each material is laid out, drawn and lit, and what was measured. **E** marks an observation in a source, **R** a reconstruction from it and **C** a choice made for this scene. The cut, the colours and the two characters are the approved ones and did not change.

## Threads at real size

| Piece | Evidence and choice | Drawn as |
|---|---|---|
| Shirt | **E** [York 1445](../holding/materials.md#cloth) is a flax tabby of 20 × 12 threads to the centimetre. **R** The same weave with a closer weft for a shirt. | 154 × 122 threads in a 76.6 mm repeat, 20.1 × 15.9 to the centimetre |
| Cote | **E** Textile 14588 from the Bedern site in York (Archaeology of York 17/15) is a 2/1 twill of 15 × 10. **C** Fulled until the weave nearly disappears. | 135 × 90 yarns in 89.6 mm |
| Hose | **E** York 1421 is a wool 2/2 twill of 11 × 8 to 10. **C** Less fulling, so the diagonal still shows. | 96 × 88 yarns in 89.6 mm |
| Boots and girdle | **E** The Bruges turnshoe BR87-WU-4 shows hair pores and soft wrinkles. **C** Calf with broken furrows of 0.4 to 2.4 mm, pores about 0.3 mm apart, and scratches of 4 and 13 mm. | 102.4 mm repeat |

The earlier shirt stretched its map across the cloth by up to 1.87 times and sheared it by up to 40 degrees. That is what turned threads into streaks. Each cut panel is now laid flat before it is given map coordinates, so distances on the cloth and in the map agree.

| Over the middle 90 % of the area | Before, across | After, across | After, along | Largest shear, before and after |
|---|---:|---:|---:|---:|
| Shirt | up to 1.87 | 0.91 to 1.08 | 0.93 to 1.06 | 40° and 7° |
| Cote | 0.65 to 1.55 | 0.90 to 1.10 | 0.93 to 1.07 | 45° and 7° |
| Hose | 0.62 to 1.50 | 0.94 to 1.07 | 0.94 to 1.07 | 26° and 3° |
| Girdle | up to 1.74 | 0.96 to 1.05 | 1.00 to 1.01 | 55° and 8° |

One means exactly the intended thread. The shirt is measured against its own finer repeat. Warp runs down each body panel and along each sleeve. The grain breaks only under a seam. The shirt and the cote are drafted flat in [cut.py](../../../tools/people/wardrobe/cut.py), and [chart.py](../../../tools/people/wardrobe/chart.py) flattens the other pieces.

## The swatches

[textile.py](../../../tools/people/wardrobe/textile.py) builds the linen from rounded yarns that pass over and under each other, pressed flat by washing, with slubs, uneven spinning, stray fibres and a few open gaps. The wool is drawn from thousands of separate fibres laid over the weave, the last of them in any direction, and gathered into tufts and clumps of up to 5 mm. [leather.py](../../../tools/people/wardrobe/leather.py) builds the hide from three sizes of bent, broken furrows, hair pores, uneven oil and pale scratches that crowd in some places and miss others. Relief, colour and roughness come from the same height field, so a hollow is dark, rough and sloped in the same place.

Every swatch is 1024 pixels square and keeps the mean colour of the approved one to within 0.4 %. Colour that varies over a whole garment does not belong in a repeat. It comes from the wear marks and from the shader.

## Wear

[wear.py](../../../tools/people/wardrobe/wear.py) marks each piece by position on the body, scaled to the wearer's height: sweat under the arms and at the neck with a salt edge, hand grime at the cuffs and lap, sun on the shoulders, rubbed elbows, cuffs, seat and belt line, and scuffs on the toe and heel. Hems, knees and shins carry dust. Mud has dried in a ragged line along the soles and in a band at the hem of the cote and above the boots, with small spots higher up. Paler and darker marks are balanced. The loose fibres of wool take light on its way in and out, and a deep blue loses more than a grey. The cloth under them is therefore 14 % lighter on the cote and 4 % lighter on the hose than in the approved fittings. On screen, in sun, shade and lamp light, the chest, skirt and hose of both men then lie within 5 % of their approved brightness. The sleeves come out 3 to 5 % darker, in small patches up to 8 %, with the same hue. The boots are 9 to 16 % lighter, which is the dust on them.

Stitches vary in length, place, tension and shade as if set by hand, and both ends sink into the cloth. The cloth beside a stitch follows it by up to 0.15 mm, and so do a few points of the boot legs, by up to 0.6 mm, where they lie on a hose seam. Nothing else in the cut or the folds moves.

Soil has no channel of its own. A clean cloth has a surface reflection of 0.028 and a clean hide 0.039. The fitting writes that number times the share of the surface still free of dust and mud. The shader reads the share back and lays a grey-brown soil, darker where it is thick, below the raised threads or grain. The points of a garment are about 3 mm apart, too far for the edge of a splash. Close to the camera the soil therefore breaks into crumbs of 1 to 5 mm that leave the same mean share. A hide carries its soil on top. Cloth takes two fifths of it in between its fibres, where the dye still absorbs the light, so mud looks soaked in and not sprinkled on. A renderer without this code just sees a duller surface.

## Response to light

[fabric.glsl](../../../shaders/fabric.glsl) adds these to the shared material law.

**Loose fibres.** A thin layer of depth `τ` stands over the cloth. For cosines `μo` and `μi` it lets `T = exp(−τ/μo − τ/μi)` through to the cloth and back, and scatters

`f cos = (a + 0.045) · p · μi / (μo + μi) · (1 − T)`

once, with a Henyey–Greenstein phase `p` of `g = 0.25`. This is the exact single scattering of the layer. It brightens wool toward its edges and against the light without adding energy. The colour `a` of one fibre is paler than the cloth, because the cloth has absorbed its own light many times. For cloth reflectance `R` the usual two-stream estimate gives `a = 1 − ((1 − R)/(1 + 2R))²`. The depth is 0.075 for unworn wool, falling to nothing where it is rubbed smooth, and 0.014 for linen.

**Separate yarns.** Hand-spun yarns never take dye alike. Each warp and weft gets its own shade along the whole garment, in bands of one, two, four and more yarns. Most lie close to the mean and a few thick or dark ones stand out. In linen the groups of two to eight yarns carry most of what is seen from two metres. In wool fulling has blended them. A band fades out before a pixel spans it, so the pattern cannot beat against the pixels, and it does not repeat with the swatch.

**Creases in linen.** Flax has no spring and keeps every small crease from wear and washing. The garment mesh, with about 3 mm between its points, holds the folds and the pressed creases of 16 to 62 mm, see `sewn.py`. Where the camera sees linen directly, the shader adds the finer ones: thin, long ridges between smooth hollows, 23 mm apart, many in some patches and few in others. For a smooth noise `v` the height is `√(v² + w²)`, where `w` rounds the ridge over 2 mm. The shader used to add a size of 52 mm as well. On the newer cut, whose mesh has these creases itself, they lay twice on the cloth, and the back of a shirt in the sun looked like crumpled paper. A fitting from before that cut is now a little smoother. Flat facets were tried first and looked like panes of glass. Shorter ridges curled like worms. The creases are fixed to the cut cloth, so they move with it. They fade out before one pixel comes near their size.

**Relief.** The other mapped materials of the Village also brighten where their relief leans toward the eye. On cloth and hide only the lean toward the light counts, as on a real thread. The mean over a full circle of light directions stays one.

**Leather.** Each grain reflects for itself, and the reflection grows toward grazing view. Cloth keeps a broad reflection that follows its fall.

**Water.** Light inside a wet mat of fibres is thrown back by the film from within. A share `b` sent back turns a reflectance `R` into `R(1 − b)/(1 − bR)`, which darkens and deepens every colour. `b` is 0.50 for linen, 0.40 for wool and 0.34 for leather. The film is smoother than the dry surface but reflects only 2 to 3 %, so the grey sky does not wash the colour out. On a hide it also fills more than half of the grain. Linen soaks first and the soaking edge is uneven. The rain map of the scene counts a man's head and shoulders as a roof over the rest of him. In truth that water runs down inside the cloth, so the shader also asks above his head whether he stands in the rain.

[fabric_light.glsl](../../../shaders/fabric_light.glsl) lets the sun through a shirt where it hangs clear of the body. One layer passes about a quarter of the light and warms it. Where the sun meets the far side of the shirt first, only the tenth that slips between its yarns keeps a direction. The rest is scattered and left out. Skin or wool in the way stops the path. Whoever looks into a collar, a cuff or a cut sees the cloth from behind. What it throws back and what it lets through then add up, so it glows with the daylight on its other side.

`cargo test textile_test` integrates the law over every direction and requires that no cloth returns more than it receives. With `--ignored` it also lights a flat piece of each material in the renderer and compares it with that independent integral.

## Relief and the noise filter

The live picture shares light between neighbouring pixels and frames. It divides out the colour of each pixel first and puts it back afterwards, so a pattern in the dye stays sharp. The tilt of a thread was not divided out, and the first pass of the filter always blurs direct light on anything that moves its own shape. So the relief of the cloth on a person was averaged away, while a wall kept its own.

[fabric_guide.glsl](../../../shaders/fabric_guide.glsl) treats the tilt like the dye. Direct light is divided by `½(c + √(c² + 0.1))` with `c = n · l`, which softens near grazing light as the matte law itself does. The rest is divided by `1 + 0.4 n · up` outdoors. Both use the full normal `n` of the pixel, and the same numbers are multiplied back at full detail. On an even patch they cancel. For random tilts of 6 to 18 degrees this keeps the relief to within 20 % and the mean brightness to within 8 % of the unfiltered law, and to within 3 % where the light falls steeper than 45 degrees.

The shine of a hide needs more than that. Take the calf of the boots under a 45 degree sun. At 0.2 mm a pixel its grain leans 5.7 degrees. The matte light varies by 7 % from grain to grain, but the reflected sun by 40 to 50 % around a highlight. Both come from the same rays, so the ratio between them follows from the normal, the roughness and the reflectance that the filter already holds. The predicted reflection is taken out of the glossy record before filtering and added back per pixel, times the filtered direct light. It is set 15 % low, and never more than was measured is taken out, so the light on an even patch stays the same. A lamp indoors is treated as a wider lobe and set 25 % low, because each light sample there comes from another part of the lamp. Inside a house the engine records a flatter normal for all rough surfaces to calm its noise, so less relief survives there.

The ignored test `grain_survives_the_filter_gpu` lights a grained piece of calf and compares the live picture with a long unfiltered one. The filter keeps 86 % of the relief. The two patterns agree to 0.98 and the light to 1.7 %.

## Distance

Smaller map levels average the threads into a flat normal. For clothing maps the lost slope now goes into the roughness. With a mean unit normal of length `n`, the squared width of the lobe grows by `2(1 − n)/n`. Every other map in the Village keeps its former bytes.

Two men who wear the same linen or the same hide share one copy of its map.

Flicker is what changes from one frame to the next after the movement itself is taken out. The table gives its median in steps of 255, over about a thousand small patches of cloth in frames of 2560 × 1440 with DLSS Quality. The spectra of the same frames show no regular pattern that was not there before.

| | Linen, before | Linen, after | Wool, before | Wool, after |
|---|---:|---:|---:|---:|
| Walking man | 1.57 | 1.01 | 0.76 | 0.68 |
| Camera drifting by less than a pixel a frame | 0.53 | 0.41 | 0.42 | 0.36 |

Part of the fall comes from the weaker contrast of a finer thread. As a share of that contrast the flicker is about what it was, between 0.1 and 0.3. On wet boots the drifting camera shows more change than before, 0.47 instead of 0.29, with more to see there. Its share is 0.20 instead of 0.18, and the small glints stay in place from frame to frame.

## Cost

Milliseconds for one rendered frame on an RTX 5080 at 2560 × 1440 with DLSS Quality. The first number is the earlier program with the approved fittings, the second this work with new ones. Each is the lower quartile of the frames in which no other program slowed the card.

| View | Village, first man | Village, second man | Showroom, first man | Showroom, second man |
|---|---:|---:|---:|---:|
| Chest, close | 14.75 → 15.69 | 14.63 → 15.60 | 8.58 → 9.51 | 8.66 → 9.46 |
| Sleeve, close | 16.86 → 17.38 | 17.09 → 17.71 | | |
| Boots, close | 14.63 → 15.07 | 14.86 → 15.41 | 9.29 → 9.83 | 9.46 → 10.02 |
| Whole man | 16.41 → 16.72 | 16.36 → 16.89 | 8.67 → 9.04 | 8.90 → 9.27 |
| Chest in rain | 15.67 → 17.16 | 15.58 → 17.02 | | |
| Boots in rain | 15.95 → 17.13 | 16.13 → 17.54 | | |
| Whole man in rain | 17.85 → 18.24 | 17.70 → 18.33 | | |
| Walking | 21.89 → 23.20 | 22.74 → 22.86 | | |

The mean is 0.8 ms or 5 % in the Village and 0.6 ms or 6 to 7 % in the showroom, almost all of it in the path tracing pass. The showroom values repeat to about 0.1 ms. The Village values are less certain. The medians of the same frames differ by 0.6 ms for the first man and by 1.2 ms for the second, and the whole man in the sun rests on 6 and 10 undisturbed frames.

After this table one more change made the shader smaller and left one lookup in the rain map where there were four. It brought no measurable gain. In the showroom with the first man, the only clean run, the three views still cost 0.93, 0.55 and 0.34 ms. The Village was not measured again. Most of the cost lies in the shading and little in the finer maps: with his approved fitting the second man's chest already took 9.33 ms in the showroom, in a single run.

The buffers on the card grow by 22 MiB for the first man and by 33 MiB for the second, in the Village from 6748 to 6770 MiB and from 6809 to 6842 MiB. A program from before this work refuses the new fittings, because their maps exceed its budget. The new program still opens the earlier ones.

## What is still missing

- The outline of a sleeve is the clean edge of its mesh. The loose fibres of wool brighten it, but no single fibre stands out against the sky. They were left out, because strands thinner than a pixel are hard to keep still and would add much geometry.
- The small creases of linen exist only in the light. They cast no shadow on each other and do not show in the outline.
- Wet linen darkens but does not cling to the skin or let it show through, and nothing drips.
- Soil is written when a man is fitted. A walk through the mud does not add to it.
- In the armpit the cloth stretches when the arm swings, and the threads stretch with it. That follows from the motion of the garment and not from its map.
