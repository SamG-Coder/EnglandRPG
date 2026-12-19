# Aperture · surface detail revision

**Phase 2B material test. Rejected for production.** The [original fixture](../aperture/README.md) stays intact. This optional revision puts more detail into the surfaces that a person can approach. Both columns below use the same camera, shutter angle, light, geometry, samples and exposure. Open the images at full size to inspect the wood around the bent nails and the cloth over the near edge.

The [projected material test](response.md) checks how much light the same surface can return as the eye moves. The [fruit placement](seating.md) and [near-post](post.md) tests use separate exports. The comparisons and hashes on this page retain the original positions.

| Control | Revised surfaces |
|---|---|
| ![Original broad shutter bands beneath the turned nail ends](control-nail.png) | ![Wood fibres turn at knots and short dark runs appear under the clenched nails](grain-nail.png) |
| ![Undetailed white cloth and broad patches of wood colour](control-cloth.png) | ![Uneven slubs follow the cloth around the edge of the work surface](grain-cloth.png) |
| ![Original shutter weather face](../aperture/aperture-rear.png) | ![Three different cut sections on the outside of the shutter](grain-rear.png) |
| ![Original work surface below the jug](../aperture/aperture-board.png) | ![The work surface has finer grain, a rubbed edge, small cuts and a broken water mark](grain-board.png) |

All images here are Cycles OptiX references. The first two rows use 720² at 1,280 samples per pixel. The last two rows use 448² at 2,048 samples per pixel. All four pairs use seed 37, Standard sRGB and 0 EV. The saved linear images precede the display transform.

## Walk and oblique review

| 21° from closed | 65° | 109° |
|---|---|---|
| ![View through the narrow slit with the post on the right](grain-0000.png) | ![The foreground prop passes left across the gap](grain-0500.png) | ![Light on the far face of the leaf and right side of the board](grain-1000.png) |

These three frames match the original path at phases 0, 0.5 and 1. Each is 512², 4,096 samples per pixel at +0.65 EV. The study still has exactly two emitting triangles. There is no light or ambient occlusion in the maps. The panel and some white cloth exceed the display range. Use the linear PFMs for estimator checks.

| Cruck and tie | Skim and jamb | Raking light |
|---|---|---|
| ![Raking light along a tie above the near cruck](grain-cruck.png) | ![Small changes in relief beside the stud and at the damaged edge](grain-daub.png) | ![The knife and glazed vessel against the low view of the board](grain-rake.png) |

The low and shadowed views use 512² at 1,280 samples per pixel and +1.55 EV. No rectangular pattern persists across the top at this viewing distance. The tie still looks too evenly dressed. The exposed plaster reads best under grazing light. Some close marks soften when the camera sees a long section at a shallow angle. These stills do not grade temporal stability.

## What changed and why

The first variant produced a [regular cross-grain pattern](rejected-grid.png) that was especially visible in backlight. The later cuts have sparse, tapered ray flecks, uneven pressure at the ends of strokes, varying ring spacing and quiet passages. A subsequent close inspection found a straight diagonal through the central shutter plank. A rotated field crossed the edge of its lookup table. Wrapping each axis independently removed the discontinuity. The final gallery uses the corrected revision.

As a check on the first defect, I measured adjacent texel differences in the linear roughness multiplier on the upper sides of all three work planks. The windows are rows 128 through 1919 and columns 270 through 459 within each 512-wide chart. The root mean square difference **along** the fibres dropped from 0.01645 to 0.00299. The difference **across** them changed from 0.01832 to 0.01436. This diagnostic measures one form of directional variation.

## Historical and material basis

The [source register](../../history/sources.md) and [earlier reconstruction notes](../aperture/README.md#historical-confidence) govern the room. **E** records evidence in its stated context, **R** a reconstruction and **C** a choice for this optical test.

- **E · Timber.** [The University of the West of England’s framing notes](https://environment.uwe.ac.uk/conweb/house_ages/timber/section3.htm) discuss hewing, riving and sawing. C. A. Morris describes evidence for tools and splitting in [*Wood and Woodworking in Anglo-Scandinavian and Medieval York*](https://collections.yorkarchaeologicaltrust.co.uk/files/original/74502/GB2837-PUB-AY-17-13_Wood-and-Woodworking-in-Anglo-Scandinavian-and-Medieval-York_C-A-Morris_web.pdf#page=47). [Oak sections and anatomy](https://www.waldwissen.net/en/forestry/timber-and-markets/wood-processing/utilization-of-the-oak) distinguish the coarser earlywood, long radial rays and differing appearance of a tangential cut. [The Forest Products Laboratory’s material note](https://research.fs.usda.gov/treesearch/48449) explains dark iron staining in oak.
- **R · Timber.** Fibres follow each shaped length, including the curved roof timbers. The six main planks have individual pith positions, branch paths, splits, and separate end sections. Ring spacing changes from year to year, with added runs of narrower and wider growth. Angular normal changes come from the gradients of shallow surface relief in metres. The heavier tool impressions belong to the roof. The board is more rubbed near the working edge.
- **C · Timber.** Species assignment on individual pieces, growth history, colours and tool strokes are estimates. A short dark trail starts at each weather-side fastening. The broken wet mark and small discontinuous cuts near the knife suggest repeated handling. Neither an origin for this timber nor an excavated worktop is claimed.
- **E · Cloth and daub.** The [Wharram Percy textile report](https://historicengland.org.uk/research/results/reports/2296/WHARRAMPERCYYORKSHIRETHETEXTILES#page=1) records early burial cloth in undyed, plain-woven flax with uneven spinning. Its context differs from domestic table linen. [W1, pp. 334–335](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=350) discusses linen household cloth. [Mid Suffolk’s conservation guidance](https://www.midsuffolk.gov.uk/renders-and-plasters-on-historic-buildings) distinguishes clay daub and lime finishes and describes the use of straw and other inclusions.
- **R and C · Cloth and daub.** The weave direction follows the unbent cloth around the existing fold. The finish resolves irregular slubs and a turned edge, with fine thread crossings averaged below the available sample spacing. Selvedge, running stitch and marks from use are interpretations. Four front panels share one 4.4 × 2.4 m field of aggregate, rubbed skim and localised loss. The surface recipe, colour and repairs are conjectural. The cropped return walls reuse that field at lower density.

## Data and test boundaries

The generator reads the original Blender file, header and vertex stream. The [layout](../../../tools/blender/grain_layout.py) follows 64 timber pieces and the wall and linen charts. The [timber](../../../tools/blender/grain_surface.py) and [finish](../../../tools/blender/grain_finish.py) scripts generate the surface signals in metres. The [exporter](../../../tools/blender/grain_transfer.py) applies the existing cloth thickness in the optional copy so the return folds can take UVs. All original points keep their order. Additional records carry separate UVs around the perimeter seam and end faces. No light, camera, collision or animation track changes are needed.

| Check | Result |
|---|---|
| Geometry and animation | 336,732 original points plus 8,661 seam records. The same 667,788 triangles, corner positions, normals, specular weights, emitter, portal, part ordering and motion definitions. |
| Coverage | 414,712 mapped triangles. All other corner records remain byte equivalent. The eight affected groups are listed in the [readback report](materials.json). |
| Maps | Four atlases with three opaque RGBA8 planes each. Exact dimensions, offsets and SHA-256 digests in the report. All 12 packed planes matched the sidecar row for row. |
| Cost | 30,118,608 bytes of binary geometry and 142,098,464 bytes of uncompressed maps. The generated blend, binary, JSON and maps live in the ignored output directory. |

Texture coordinates use increasing V upwards. The first sidecar row corresponds to V = 0. The map index is a word offset to little-endian width and height, followed by the sRGB colour, +Y tangent normal and linear ORM planes. Each hit multiplies the linear pigment by the vertex tint, clamps the result to one and multiplies vertex roughness by ORM green. Vertex factors reserve room for both lighter and darker areas. The other ORM channels encode full visibility and zero metalness. Gloss mix weight remains the original value. Guard texels keep independent cuts apart. No timber repeats along its own length. Four families of structural cuts are reused with different longitudinal starting points.

Readback verifies the data supplied to both renderers. The [native shader](../../../shaders/trace.comp) derives tangent directions from each triangle and rejects bumped normals that turn too far towards the horizon. Blender constructs a tangent basis for the smooth UV surface. Near bevels and grazing reflections the two may shade identical map samples differently.

The [original 27 assembly contacts](../aperture/contacts.md) remain unresolved. The maps add no measured reflectance, detailed mortises or true fibre geometry. The four structural families can be recognised at close range. Aliasing at subpixel angles still needs motion tests, and the uncompressed maps are costly. Production use remains on hold.

## Reproduce

Use the requested local BlenderCLI executable from the project root. The [generator](../../../tools/blender/grain.py) writes the optional model to `out/grain/grain.blend`, `grain.json`, `grain.bin` and `grain.maps`. The [checker](../../../tools/blender/grain_check.py) reopens the packed source, validates map channels and corner attributes against the binary and writes `materials.json`. Both commands work without rendering.

~~~powershell
$b = 'D:\BlenderCLR\install\blender.exe'
& $b tools/blender/grain.py out/grain
& $b tools/blender/grain_check.py out/grain
~~~

The following commands reproduce the gallery. They use box width 1, 16 bounces, no clamping, no glossy blur, no adaptive sampling and no denoising. The diagnostics retain Cycles’ standard glossy normal correction. The original material remains available with `--control`. Omit `--packed` and add `--preview` when revising the authoring code without saving over a previous experiment.

~~~powershell
& $b tools/blender/grain.py out/grain --packed --size 512 --samples 4096
& $b tools/blender/grain.py out/grain --packed --samples 2048 --size 448 --exposure 0 --inspect rear board
& $b tools/blender/grain.py out/grain --packed --samples 1280 --size 720 --exposure 0 --inspect nail cloth
& $b tools/blender/grain.py out/grain --packed --samples 1280 --size 512 --exposure 1.55 --inspect cruck daub rake
& $b tools/blender/grain.py out/grain --control --samples 1280 --size 720 --exposure 0 --inspect nail cloth
~~~
