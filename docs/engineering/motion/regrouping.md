# Paths that change cores

The [transport record](../transport.md#start-with-a-transport-decision-we-can-disprove) asked for a comparison with a ray-tracing pipeline if neighbouring paths kept each other waiting. They do. One pixel's ray lands on grass and the next on skin, and a graphics core then runs both branches one after the other for all its paths.

The path tracer now compiles twice from [one source](../../../shaders/trace.comp). The compute form is the earlier one. The other is a ray generation shader. After each hit it asks the card to collect paths that stand on the same kind of surface, using `reorderThreadNV` from [VK_NV_ray_tracing_invocation_reorder](https://docs.vulkan.org/refpages/latest/refpages/source/VK_NV_ray_tracing_invocation_reorder.html). [Launch](../../../src/renderer/launch.rs) holds its pipeline. Every ray is still a query inside that one shader, so the card runs no hit or miss shaders and the visibility, coverage and light sampling code is shared.

The renderer picks this form when the driver says it really moves paths. Older cards accept the call and do nothing. They have not been measured here and keep the compute form. `--regroup off` selects the compute form on any card. Use it to compare the two in one executable, or if a driver fails to compile the new pipeline.

## What must stay true

- Each path keeps its pixel, its random numbers and its light samples. The order in which paths run cannot enter the result.
- **Write each word of a pixel's record once.** After a regroup a path can continue on another core. Two writes to the same words, one on each side of a regroup, have no defined order, and the picture changes from run to run. `reflection[]` used to be cleared, then filled in at the hit. It now collects in a variable and is stored once at the end. Follow the same rule for new per-pixel records in `trace.comp`.
- The surface classes in `regroup` follow the branches of the material code. A new material with a long branch of its own can take a free key. Three bits hold eight classes.
- A barrier that names the compute stage also has to cover the ray generation stage. `Queue::barrier` adds it.

## What was tried

The table holds the time of the path tracer alone in the scripted Village fight, traced at 1707 × 960 for a 2560 × 1440 picture on an RTX 5080 with driver 616.64. Every build draws the same 360 moments. Other programs shared the card at times, so each figure is the lower quartile of one run. Read them as a ranking.

| Form | Trace |
| --- | ---: |
| Compute | 12.4 ms |
| Ray generation, never regrouped | 8.5 ms |
| Regrouped after every hit by seven surface classes, the form in use | 7.5 to 7.8 ms |
| Only after the first two hits | 7.8 ms |
| Only after the first three hits | 8.0 ms |
| Only after the second hit | 8.0 ms |
| After every hit but the first | 7.8 ms |
| The same, and also after a miss | 8.0 ms |
| Every hit, 32 classes | 8.1 ms |
| Every hit, 256 classes, which also tell textures apart | 8.2 ms |
| Hits passed to the card as hit objects | 9.9 ms |

Most of the gain comes from the change of shader stage alone. A finer key costs more than it returns. Hit objects need a trace call in place of the ray query and lose the shared visibility code as well. One more variant, every hit and every miss from the first ray on, stopped with an access violation at the start. It was dropped without finding the cause.

## The same light

The two forms round some sums in a different order, so a moving picture is not identical to the last bit. Between the two, 40 to 55% of the pixels of a displayed picture differ by one or more of 255 steps. The average difference is 0.3 to 0.4 steps and the overall brightness agrees within 0.01 steps. The largest differences sit in trees, hedges and grass, where one path more or less through a gap changes a noisy pixel. They do not grow over the walk or the fight.

Long still exposures settle the question. Raw linear pictures of the Village and of the first man, from the front and close to the eyes, were accumulated to 1,024 samples per pixel without filter or upscaler. The mean light of the two forms agrees within 0.00002%. Single pixels differ by 0.0001 of the mean between the forms and by 0.0005 to 0.0009 between two seeds of the same form. Both cast the same number of rays within 0.00003%.
