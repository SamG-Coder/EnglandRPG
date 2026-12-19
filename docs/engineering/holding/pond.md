# Water under the west bank

**E** [Wharram X, pp. 8–15](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_X_Water_Resources.pdf#page=20) and [pp. 226–228](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_X_Water_Resources.pdf#page=238) discuss a multi-phase dam and pond system. The earlier [route interpretation](routes.md) fixes the current test bed. **R** This study assumes the larger southern reach. The exact operating level and dating of the changes remain open questions. **C** Visibility into the shallows, wind, vegetation, water colour and the extent of wading are art and movement choices.

## Surface and finish

The BlenderCLI packer fits the water across the graded bed. On the test reach it produced 1,009,980 triangles. All edges must terminate under dry ground. A low swell tapers off at the shore. Three separate fields of slopes at a 2.14 m repeat move over those faces. They use integer-frequency sums of 19 waves each, inspired by the separation of geometric waves from small normal detail in [GPU Gems, chapter 1](https://developer.nvidia.com/gpugems/gpugems/part-i-natural-effects/chapter-1-effective-water-simulation-physical-models). The shader takes gradients at the hit in a world-space frame. Reflected scenery and colour from the bed depend on the actual rays.

The interface uses a visible-light index of 1.333, a single-value approximation for water. Compare [Hale and Querry’s optical data](https://refractiveindex.info/?book=liquids&page=water&shelf=3d). The artistic RGB attenuation coefficients of 1.17, 0.71 and 1.03 per metre model suspended material. They are unmeasured here. There is no multiple scattering in the liquid. Wind moves the fine slopes, while the underlying displaced surface is fixed. The collision grid stops a walker where the still-water depth would exceed about 265 mm.

## In motion

In the live moving preview both first-surface directions get a ray weighted by Fresnel. Filtering them together avoids the unstable bands that resulted from separating out a deterministic reflected sky on this shallow pool. The raw integrator still samples the interface stochastically. The preview limits isolated bright returns and restricts wide taps to keep the small waves visible. This is a biased reconstruction.

In the village08 comparison the camera looked from (−64.8, −300.8, −13.92) towards (−58, −297.7, −16.25) at 73°. Compare the recorded frame 34 in `ripple08`, `ripplew08` and `ripplet08`. The last two remove the staircase on the far bank. The last has smaller wide-filter weights, with some faint green spots and excessive softness remaining. At 1152 × 648 on the RTX 5080, the last run took a median 6.30 ms GPU at this view and 5.63 ms looking south over frames 6–42. These are offscreen observations for that export only. Check the walking view and pond surroundings again with additional planting.
