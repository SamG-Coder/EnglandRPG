# Sampling thatch and other opaque materials

At the lane, a single 1600 × 900 output pixel on the H01 house pitch typically spans 7.6 × 17.5 source texels. The 768 × 1024 laid-straw tile covers 1.226 × 1.785 m. A cut end is denser still, with 768² texels over 292 mm. Both records have fully opaque albedo. A small camera displacement can select another stem, colour and surface direction even on the same triangle.

## Storage and validation

On the hardware terrain path the first 96 MiB of soil and turf have already moved to image arrays. The material table keeps logical word addresses and counts only *resident* words against the 512 MiB storage buffer budget. Without this adjustment a full Village export retained just two filtered materials. The same pack now holds 59 chains in 82,088,800 bytes of additional tables. On devices with no terrain images and too little space for the optional software mip table the unmodified ground remains available.

The validation run used DLSS Quality at 960 × 540, with 640 × 360 primary rays. Across 18,604 common thatch samples a quarter-pixel rotation changed unlit luminance by 46.505% RMS before filtering and 12.569% after. The filtered mean was 0.9998 times the original. The measurements concern the primary material before lighting and reconstruction.

## Source and lookup

[The loader](../../../src/scene/surface_table.rs) selects opaque Blender records after the [soil and turf pair](ground-filter.md) and before the TreeGen records. [The reduction](../../../src/scene/surface_mips.rs) preserves the original buffer and appends each chain at a 16-word boundary in the combined GPU buffer. Each level begins with its width and height. Opaque materials with no metal or transmission use two RGBA8 planes. The first stores colour and linear roughness, the second the complete normal record. Bit 31 of a level offset marks this layout. Leaf atlases and materials with metal or transmission retain all three planes. Width and height halve independently, rounding down to at least one texel. The table stores all level addresses as integers.

The filter averages RGB in linear light, re-encodes sRGB, normalizes summed signed tangent normals and uses +Z for exact cancellation. Roughness uses the root mean square. The remaining auxiliary channels use arithmetic means. Every level derives from unquantized sums. Fractional edge overlaps retain the whole chart through odd reductions such as plaster's 13 to 6. This keeps the final mean independent of the chosen starting level.

Village28 has 42 such chains with 382 levels and 20,120,174 payload words. The table, padding and payload add 80,548,028 bytes in the captured scene. Every generated payload matched the NumPy reference byte for byte in the isolated CPU check. Rust tests also exercise truncated input, nonopaque records, bounds, an existing table prefix, colour and roughness, odd dimensions and both single-axis orientations.

## Projected footprint

[The material shader](../../../shaders/material.glsl) uses this lookup for eligible opaque primary hits when the table is active. Indirect samples, coverage, thin sheets and the separate paired ground filter retain their own paths.

[The projection](../../../shaders/ground.glsl) measures pixel size at the reconstructed display width. It scales the two projected UV columns by the actual source dimensions. The reciprocal singular values give the short and long pixel spans in source texels. The short eigenvector of the projected chart points along the long sampling axis. The projected area supplies the product of the singular values, avoiding subtraction of nearly equal eigenvalues at grazing angles.

For short and long widths `s` and `l`, let `w = max(1, s)` and `r = min(6, l / w)`. A fully resolved footprint uses the original bilinear lookup. Up to ratio 1.5, an unresolved footprint uses a single trilinear sample at `log2(w)`. Beyond that ratio, the pair separates smoothly along the long axis.

- Each centre moves `0.225 × w × r × smoothstep(1.5, 2.25, r)` source texels in opposite directions. Convert the offset to UV with the two source dimensions.
- Both use a width of `w × (1 + smoothstep(3, 5, r) / 3)`. The bounded spread and modest widening at grazing incidence limit flicker from two widely separated fine samples.
- Average the two coatings with equal weights. Both share a table lookup and mip addresses. At the final 1 × 1 level a single fetch suffices.

The spacing and cap are sampling choices. Two taps approximate an elongated footprint and cost additional texture reads. They cannot integrate a silhouette, resolve missing visibility samples or remove the temporal effects of lighting and wind.

## Reproduce the CPU checks

Run [the NumPy probe](../../../tools/check_roof_filter.py) beside the export's `.bin`, `.maps` and `.surfaces.json` files.

```powershell
python -B tools/check_roof_filter.py out/holding_world/village28.json --reference
```

Use `--view pitch` to select one view. The optional `--tail MATERIAL FILE` validates a raw little-endian chain from its first size word to its last ORM word. Exclude padding and the table. For a quarter-size starting record add `--first-level 2`. The runtime uses level 1.

The probe verifies material hashes, opaque chart selection and rotated and mirrored synthetic charts. It rasterizes each selected building group independently. Across 106,858 village28 hits the float32 projected width and symmetric offsets agree with an independent double-precision SVD of the perspective-correct screen derivatives. Maximum relative width error was 0.0000104. Maximum offset error divided by the larger of one texel or the reference offset length was 0.000093.

The first three measurement columns below give RMS linear luma change as a percentage of the initial mean under a quarter-pixel horizontal displacement, followed by median mapped normal change in degrees. The optional area test compares against a 32 × 32 grid of bilinear source samples over the tangent-plane pixel at 512 fixed locations per view. The final two columns report RMS luma error relative to the reference mean.

| Village28 view | Raw % / ° | Isotropic % / ° | Pair % / ° | Area error isotropic % | Area error pair % |
| --- | ---: | ---: | ---: | ---: | ---: |
| Barn hip | 24.82 / 21.79 | 9.14 / 4.23 | 6.87 / 3.09 | 6.70 | 5.72 |
| House pitch | 33.73 / 26.08 | 12.06 / 3.64 | 7.37 / 2.56 | 7.73 | 4.94 |
| Gate pitch | 29.74 / 23.12 | 14.57 / 6.29 | 8.43 / 3.74 | 9.74 | 4.84 |
| Barn cut edge | 52.45 / 39.07 | 5.73 / 1.69 | 4.32 / 1.51 | 5.79 | 5.26 |
| Near house pitch | 22.65 / 17.07 | 11.40 / 5.13 | 7.00 / 3.40 | 6.88 | 3.45 |
| House eave | 46.27 / 35.68 | 7.53 / 4.03 | 6.90 / 3.55 | 7.52 | 7.20 |
| Church slates | 13.37 / 12.26 | 2.91 / 1.77 | 2.22 / 1.42 | 2.46 | 1.76 |
| Gable plaster | 7.41 / 4.64 | 1.78 / 0.87 | 1.78 / 0.87 | 1.84 | 1.84 |

The optical tests freeze the triangle, frame and material mixture. A separate retrace measures changes of coverage, depth and UV prediction. For the house pitch 7.4% of matching material hits changed depth by more than 1.5 pixel widths and 19.5% missed the planar UV prediction by over one texel. Curvature, overlaps and chart boundaries can all contribute. Scene occluders outside the chosen groups, transport, reconstruction and display are absent from these CPU tests.

## Native capture check

The optional Pillow comparison reads two native 192-frame-per-view daylight recordings. It checks output and render sizes, scene, sampling settings, per-frame axes, light and simulation steps. The chosen barn and lane views hold the camera still while the wind advances.

```powershell
python -B tools/check_roof_filter.py out/holding_world/village28.json --view pitch --captures out/holding/look/playBase1 out/holding/look/playMip1
```

These two captures compare original bilinear sampling against **isotropic** mips at 1067 × 600 internal resolution, DLSS 4.5 Quality and 1600 × 900 output. The late statistic uses frames 79, 95, 119, 143, 159, 175 and 191 after each cut. It measures RMS variation about each pixel's temporal mean in 0–255 PNG luma. The separate spatial statistic measures contrast of that mean image.

| Region | Late RMS original | Late RMS isotropic | Spatial SD original | Spatial SD isotropic |
| --- | ---: | ---: | ---: | ---: |
| Barn hip | 1.311 | 0.717 | 24.157 | 22.943 |
| Barn cut edge | 2.109 | 1.276 | 21.250 | 17.918 |
| Lane hip | 2.038 | 1.169 | 29.028 | 27.430 |
| Lane pitch | 1.384 | 1.162 | 19.874 | 18.308 |
| Lane cut tips | 2.150 | 2.198 | 15.645 | 12.764 |
| Sky control | 1.860 | 1.852 | 21.215 | 21.213 |

The broad slopes and close eave settle more quickly with isotropic mips. The close edge also loses contrast, and the small lane tip region remains unstable. This fixed-view comparison includes reconstruction and environmental motion. Walking stability and the additional cost of the anisotropic pair require separate native comparisons.

## Native two-tap trial

```powershell
python -B tools/check_roof_filter.py out/holding_world/village30.json --view pitch --captures out/holding/look/roomIso2 out/holding/look/roomAniso1
```

These 1,536-frame village30 records match on camera, light and simulation steps throughout. All 44 material inventory entries match village28 and the CPU probe gives the same results. Here both runs already have mip chains. The first statistic is the RMS difference between the first two PNGs after the cut. The late statistic uses the same seven frames as above.

| Region | First pair isotropic | First pair anisotropic | Late RMS isotropic | Late RMS anisotropic | Spatial SD isotropic | Spatial SD anisotropic |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Barn hip | 5.890 | 5.409 | 0.717 | 0.664 | 22.943 | 22.798 |
| Barn cut edge | 7.800 | 7.575 | 1.276 | 1.335 | 17.918 | 17.923 |
| Lane hip | 7.039 | 6.550 | 1.173 | 1.086 | 27.437 | 27.258 |
| Lane pitch | 7.652 | 7.204 | 1.184 | 1.239 | 18.321 | 18.191 |
| Lane cut tips | 11.293 | 10.897 | 2.172 | 2.170 | 12.799 | 12.639 |
| Sky control | 0.420 | 0.417 | 1.852 | 1.857 | 21.213 | 21.211 |

The pair improves the first two frames in these roof regions. The later samples show modest gains at both hips, small regressions on the close cut and lane pitch, and nearly unchanged contrast. Texture integration alone accounts for only part of the reconstructed image's variation.

The initial pair trial increases median GPU frame time from 7.724 to 9.098 ms in the barn view, 7.473 to 9.022 ms in the lane and 7.035 to 8.311 ms at E1. Across the eight views the median increases from 9.536 to 9.905 ms. These are the `gpu_total` entries after discarding the first 16 frames in each 192-frame view. They describe one recording per variant on this machine. Clock variation and other GPU stages contribute to the totals.

The subsequent opaque lookup optimization shares the integer chart dimensions between taps. For repeated UVs, `floor(fract(uv) × size − 0.5)` ranges from −1 to size − 1. Only the lower neighbour can wrap below zero and only the upper one can reach size. Two conditional selects replace signed remainders without changing tap order or interpolation weights. An exhaustive check compared 67,133,440 neighbour indices for every supported dimension from 1 to 8192. The original paired [terrain filter](ground-filter.md) still uses its own lookup.
