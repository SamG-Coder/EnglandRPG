# Walking beneath a broken sky

The outdoor study uses the village's existing sun direction and colour. Upper air, moving low cloud, a thin high veil and projected sunlight share a world coordinate system. Look up at the gate, turn around at the church, and check the water and far bank from the pond. Repeat with wind stopped, then walk. An occluded sun can still light a wall behind the viewer.

## Reading the landscape

**Evidence.** Compare the [English Heritage view across the water](https://www.english-heritage.org.uk/visit/places/wharram-percy-deserted-medieval-village/), the [pond walk](https://www.walkingenglishman.com/woldsd.htm) and [Nickscape's hillside photograph](https://www.nickscape.co.uk/shop/p/wharram-percy-medieval-village-yorkshire). A low cloud can have a nearly level shaded base and a bright broken upper surface. In the long view, the bright field and dark valley can share a skyline. These are modern photographs made in different weather, with different exposures. Their trees, land use and surviving masonry do not date a medieval landscape. No photograph supplies any game pixels.

**C · weather for the test.** Choose a bright interval, moving from west to east, with sunlight reaching the starting lane. The date of the story cannot identify an individual sky. Heights, turbidity, wind, and the lighting balance are artistic choices. No historical reading establishes them.

## What moves

- [Upper air](../../../shaders/air.comp) integrates 32 steps to 60 km through a curved atmosphere. The Rayleigh and aerosol terms use exponential scale heights of 8 and 1.2 km. The sky depends on elevation and angle to the sun. A broad added scattering term approximates indirect skylight. [Bruneton's reference Earth](https://ebruneton.github.io/precomputed_atmospheric_scattering/atmosphere/demo/demo.cc.html) informed the dimensions and angular radius. [Hillaire's atmospheric study](https://doi.org/10.1111/cgf.14050) is background for separating the directional radiance and path effects.
- The [noise field](../../../shaders/cloud_noise.comp) is a 128³ periodic texture generated once on the GPU. Its four channels describe billow structure, erosion and weather. They contain no light. [Nubis](https://www.guerrilla-games.com/read/nubis-cubed) provided a useful comparison for using density at several scales.
- [Low cloud](../../../shaders/cloud_layer.glsl) occupies the slab from 940 to 1,620 m above the scene datum. Its base moves east at 8.5 m/s and north at 2.8 m/s. Each [view march](../../../shaders/clouds.comp) integrates attenuation, an approximate sky return and six expanding samples towards the sun inside occupied regions. Near the horizon, take more steps and reduce unresolved erosion. A fractional final step avoids horizontal lines where the number of samples changes. A second wind advects thinner cloud at 6.4 km.
- [The sky table](../../../src/renderer/sky.rs) holds all upper directions, including those behind the player. A cut, wind discontinuity, solar motion or long step traces the full 2,048 × 640 table. During a continuous walk, update one direction per two-by-two group in a four-step sequence. If neither the eye nor the weather changes, turning alone can use the same table. The input comes from the current 3D density field. There is no reuse of screen colour.
- The [shadow pass](../../../shaders/cloud_shadow.comp) integrates 34 low cloud samples along the solar axis plus the thin high layer. It covers 8,192 m at 16 m per sample. It refreshes in full on wind or sun changes. A receiving surface projects to the datum along that axis. The same transmittance applies to a visible disc, its reflection and a direct light sample. Nearby occluders still require actual ray queries.
- [Sun sampling](../../../shaders/daylight.glsl) is uniform over a circular cap with angular radius 0.004675 radians. Its solid angle is about 0.00006866 sr. The former rectangle defines orientation, colour and projected power at the origin. Mask out its two triangles in the outdoor acceleration structure. Direct samples and continuing paths use the same directional probability density in multiple importance sampling. Preserve the original rectangular source and finite distance for the controlled room.
- Distant opaque surfaces gain a single view-path haze contribution beyond 18 m. The treatment of extinction on reflected paths, shadowing of haze and the coupling of fine cloud scattering into the air are incomplete. The clear-sky irradiance, high layer, diffuse cloud return and coefficients are approximations. This is a daylight study. It has no night, precipitation, simulated weather front or independent converged atmosphere reference.

## Checks

With a prepared village, the matching NGX runtime and Vulkan validation installed, run from the checkout.

~~~powershell
$env:ENGLANDRPG_SITE = 'out/holding/village.json'
cargo test --locked --release check_village_daylight -- --ignored --nocapture
~~~

The [readback test](../../../src/renderer/sky/tests.rs) checks all air, cloud and shadow cells, clear and obscured directions, solar elevation change, large movement, a stopped clock and rewind. After eight steps at 60 Hz it compares interleaved radiance against a full update at the same instant and position, weighted by solid angle. Projected cloud shade must agree exactly. The 1.5% relative L2 ceiling is a regression bound for that particular walking step. It does not assess physical accuracy, image quality on every route, or performance.

The first comparison at the gate showed soft, isolated masses with bands in the lower edges. A constant midpoint offset for an integer step count made this visible as a line across the sky. Continuous spacing removed that jump. The following trial added finer curls and a high layer, initially with overly straight streaks. The current trial bends that layer with a second, coarser flow and reduces its contrast. Compare at the gate, looking above the roof, looking south from the church and at the water before accepting a change.
