# Wharram Percy ground study

Open [index.html](index.html) in a current browser with JavaScript and DecompressionStream. Keep the folder together with its sibling [plates](../plates/README.md). No external service is needed for the study. A loopback preview from the repository root also works with `python -m http.server 8730 --bind 127.0.0.1 --directory docs/history` and [the atlas route](http://127.0.0.1:8730/atlas/).

Choose a site on the map or from the list. The first paragraph reports evidence, the indented note gives a design direction. The 12 markers are approximate reading aids located by eye in relation to the relief and W1 fig. 9, W7 and P1. All have uncertainty of at least several metres. No building footprints have been georeferenced. Hide sites to trace the lanes. Select a section, then drag in the profile or use the slider and its arrow, Home and End keys. The dot on the map follows the vertical cursor. Point at unlabelled ground for grid coordinates and height.

## What the numbers mean

| Original study line | Horizontal length | Start → finish, m ODN | Net level change | Minimum | Samples |
|---|---:|---:|---:|---:|---:|
| Pond bank to West Row | 348.26 m | 136.85 → 153.20 | +16.35 m | 136.85 m | 355 |
| West to east | 435.00 m | 161.59 → 137.74 | −23.85 m | 127.32 m | 436 |

These are derived numbers for repeatability. The walking line is a design proposal. In its first 100 m the ground rises past the churchyard, flattens, then rises again. Test carrying effort on each part separately. A net climb alone hides the landings and dips. The other section is a cut across the land, unsuitable as a route.

**The lowest point on the cross section is in the railway cut.** At N464437.5 the hollow around E486064.5 bottoms at 128.60 m (349 m along the line). The railway cut at E486115.5 reaches 127.32 m (400 m along). That is 1.28 m lower, with a rise in between. Inferring medieval drainage from section minima could put a channel inside a later cutting. Confirm the historic thalweg using W2, excavation and neighbouring sections. The measured difference is specific to these two cells, with no claim that the first was a medieval stream bed.

- [L2](../sources.md#landscape-and-plants) supplies the modern surface. [Source tile](https://environment.data.gov.uk/tiles/collections/survey/lidar_composite_dtm/2022/1/SE8560) SE86se, 2022 1 m composite digital terrain model. The survey index identifies P_10746, flown 9 December 2018. The crop covers 700 × 800 m. West edge E485500, east edge E486200, north edge N464700, south edge N463900 in British National Grid (EPSG:27700). Each pixel represents an area of one square metre. The CSV reports cell centres. ODN means Ordnance Datum Newlyn.
- Import checks the source TIFF's SHA-256, geokeys, pixel spacing, dimensions and origin. Height extremes in the crop are 125.88 and 184.78 m. Heights rounded to centimetres are row-differenced modulo 65536, stored as little-endian unsigned 16-bit differences, zlib-compressed and Base64-encoded for an offline page. The first value in each row is absolute. The second checksum covers the reconstructed centimetres in row order.
- Calculate plan length in grid metres between each pair of nominated cell centres. Sample equal steps of at most 1 m including each join once. Use the nearest cell, rounding index ties towards the larger index. This may repeat cells. Do not differentiate adjacent samples for physics. Display rounds to decimetres. The profile stretches the vertical axis. The map uses a twofold slope boost with grid north-west illumination for clarity. Tint shows relative elevation, no vegetation classification.
- L2 reports vertical survey accuracy of ±15 cm RMSE. Quantisation, ground filtering, grass, water surfaces, earthworks, excavation, drainage and subsequent land use affect interpretation. The DTM cannot recover submerged bed heights or the 1368 ground. The index describes the contributing survey, with no guarantee of the same measurement history for each cell.

## Reproduction

From the project root with Python 3.11+ and Node 22+ run `python tools/terrain.py --check` and `node tools/check_atlas.cjs`. The latter compares all 791 samples calculated by the interactive code with [profiles.csv](profiles.csv), including orientation and formatting checks. To regenerate, supply the original zip with `python tools/terrain.py --import-tile PATH/SE86se.zip` using NumPy and Pillow. A revised source must be reviewed before replacing the pinned hash.

## Before game use

Keep the unmodified terrain layer. Register the multi-period survey against independent control points, record residuals and interpret feature dates first. Store the railway removal, pond alternatives, agricultural cuts, churchyard, tracks and occupancy as separate edits with provenance. Recalculate drainage, the sections, gradients and eye-height views after each scenario. Compare [P1–P4](../plates/README.md), [W1, W2, W6 and W7](../sources.md#wharram-percy). No game terrain has been certified from this study.

Modern elevation data © Environment Agency copyright and/or database right 2022. All rights reserved. Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). This interpretation is independent.
