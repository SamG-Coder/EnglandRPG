# Water under the west bank

**E** [Wharram X, pp. 8–15](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_X_Water_Resources.pdf#page=20) and [pp. 226–228](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_X_Water_Resources.pdf#page=238) discuss a multi-phase dam and pond system. The earlier [route interpretation](routes.md) fixes the current test bed. **R** This study assumes the larger southern reach. The exact operating level and dating of the changes remain open questions. **C** Visibility into the shallows, wind, vegetation, water colour and the extent of wading are art and movement choices.

## Surface and finish

The BlenderCLI packer fits the water across the graded bed. On the test reach it produced 1,009,980 triangles. All edges must terminate under dry ground. A low swell tapers off at the shore. Three periodic fields of slopes share a 2.14 m base chart. Blender builds each from a separate band of Fourier modes with a directional bias. The shader rotates, bends, scales and translates the three charts independently and transforms their gradients back into the same surface frame. The separation of geometric waves from small normal detail follows [GPU Gems, chapter 1](https://developer.nvidia.com/gpugems/gpugems/part-i-natural-effects/chapter-1-effective-water-simulation-physical-models). The shader takes gradients at the hit in a world-space frame. Reflected scenery and colour from the bed depend on the actual rays.

The interface uses a visible-light index of 1.333, a single-value approximation for water. Compare [Hale and Querry’s optical data](https://refractiveindex.info/?book=liquids&page=water&shelf=3d). The artistic RGB attenuation coefficients of 0.96, 0.71 and 1.19 per metre model suspended material. They are unmeasured here. There is no multiple scattering in the liquid. Wind moves the fine slopes, while the underlying displaced surface is fixed. The collision grid stops a walker where the still-water depth would exceed about 265 mm.

## In motion

The live view follows both primary directions. Over the first 115 mm of water depth, a smooth coverage term transfers some of the Fresnel reflection weight to the refracted bed. Wave slopes also reduce towards shore. The Natural profile interpolates the soil and water controls over the same footprint. Colour grading stays separate from light transport.

A river that goes out of sight is one sheet with the material role `water`. Its waves come from one large map in three moving copies, with a fourth of small ripples close by. Within some 13 metres it is an interface like the pond, with its bed below it. Farther out more and more specks of 45 millimetres are drawn as a closed surface that keeps the smaller waves in its roughness, and beyond 45 metres all of them are. Over the shallows both distances are longer. `sheetFromAfar` in [visibility.glsl](../../../shaders/visibility.glsl) decides this for every pass from the place on the water and the eye alone. The pond and the waters of the way and of York do not have the role and look as before. The programs hold this part only where a place has such a sheet, so it costs nothing elsewhere.

A site with `"open": true` lets whoever walks about there alone wade and swim in its `waters`, without the people and things of the living village.

The exporter measures the water column at each surface vertex. It packs the interval from 100 mm above the still interface to 300 mm below it in the spare specular field of mapped water. This preserves the zero crossing on a slope. Old exports read as deep water and need rebuilding to show this transition.

The moving preview integrates sunlight through a level exit interface with occlusion tests on both sides. It keeps that contribution and reflected sky out of the noisy history. This approximation omits sharp moving caustics and can underestimate local wave focusing. The offline integrator keeps the stochastic dielectric and its original Fresnel weights.

Run `tools/blender/holding_pond_edge_check.py --scene out/holding/village.json --match` with BlenderCLI to compare stored water depths to the terrain and verify the contacts of the sward and submerged gravel.

In the village08 comparison the camera looked from (−64.8, −300.8, −13.92) towards (−58, −297.7, −16.25) at 73°. Compare the recorded frame 34 in `ripple08`, `ripplew08` and `ripplet08`. The last two remove the staircase on the far bank. The last has smaller wide-filter weights, with some faint green spots and excessive softness remaining. At 1152 × 648 on the RTX 5080, the last run took a median 6.30 ms GPU at this view and 5.63 ms looking south over frames 6–42. These are offscreen observations for that export only. Check the walking view and pond surroundings again with additional planting.
