# Rain and shelter

[Running the Village](../../running.md#weather) · [Holding](README.md)

Weather is a visual reconstruction. The settings describe a range of plausible conditions for the landscape. The three-minute shower is a compressed test cycle, with no claim about the actual weather on a particular day in 1368.

## What changes in a path

The viewer, captures and recorded routes share [one weather sample](../../../src/weather.rs). Cloud cover changes the density of the advected cloud layer, the radiance of the hemisphere and transmission of the solar source. Outdoor distance controls the additional haze. The same sky lights the rear of the camera, the ground and reflected views. A camera turn cannot move the cloud shadow.

Two 384 × 384 [catchment grids](../../../shaders/rain_catch.comp) follow the camera in whole cells at pitches of 6.25 cm and 25 cm. Each column traces along the fall direction against the current acceleration structure. The first hit records height, throughfall, rebound strength and a ground flag. Height comparisons happen before interpolation. The fine grid covers nearby splashes and terrain hollows. The coarse grid supplies shelter farther away, fading to exposed beyond 46 m. The two grids use 4.5 MiB in the outdoor sky buffer.

Exposed materials change their diffuse and glossy response before direct lighting and continuation rays. Leaf cutouts can intercept drops and allow some moisture underneath. The rain and footstep passes share a local estimate of standing water. Opposing soil samples a quarter metre away measure the hollow and its lowest outlet. An open rut drains more readily than a closed depression. Wet grass darkens but retains most of its roughness, so a distant patch of blades does not reflect the sky as a continuous film. This response follows turf coverage at every distance. Standing water on bare soil retains a smoother reflection. The pond carries the same seeded impact times into a radial slope disturbance for reflection and transmission. Retention is a local approximation and does not simulate runoff or changing pond levels.

## What changes at the camera

The [shutter pass](../../../shaders/rain_fall.comp) projects the world-space segment travelled by each visible drop in 12.5 ms. A ray from the camera to the segment midpoint tests visibility against the actual geometry. Each covered pixel also checks the primary depth guide. A vertical surface stops a drop without launching a rebound behind the wall.

Streaks use an analytic extinction and scattered-light estimate in the display buffer after temporal reconstruction, in linear light before tone mapping and optional Neural Rendering. They stay out of the denoising history and raw transport buffers. Reflections show wet materials and impact waves. Individual airborne drops are camera effects and do not spawn secondary paths. When rain stops the shutter pass stops. Fair and overcast skip both precipitation passes.

## Reproduction

From the repository root after preparing the Village, run the following in PowerShell. Choose fresh output names for each recording.

```powershell
.\Rain.cmd
.\Village.cmd --weather shower
cargo test --release --locked renderer::leak_test -- --ignored --nocapture --test-threads=1
python tools/studio/light_motion.py out/rain-crossing.json --mode threshold
.\out\EnglandRPG.exe out/holding/village.json --plantings out/holding/village.plants.json --leaf-normals surface --micromap auto --route out/rain-crossing.json --sequence out/rain-crossing --width 2560 --height 1440 --depth 8 --nee 2 --bounce-nee 1 --coverage 4 --exposure .95 --filmic --seed 1 --warmup 6 --record timing --temporal --dlss quality --weather rain
```

The ignored GPU tests require a ray-query adapter, validation layers and DLSS Quality. The downpour test first requires moving rain over the roof. It then checks every displayed pixel for light in a sealed shell for 72 frames including a turn near the wall, ceiling and floor, with and without wind. It reads both grids back to check roof height below the world origin. The [menu review](../../../src/viewer/menu_review.rs) selects rain, after rain and fair during one session.

For visual context see [Garg and Nayar on rain streaks](https://cave.cs.columbia.edu/old/publications/pdfs/Garg_TOG06.pdf) and [Garg, Krishnan and Nayar on splashes](https://www.cs.columbia.edu/cg/pdfs/135-splash_egsr07.pdf). The engine uses procedural approximations independent of their image databases.
