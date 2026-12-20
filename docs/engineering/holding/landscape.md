# The eastern bank

From just south of the West Row gate, look past the tiled oven towards the high strips. The walk from the lower grass to the headland passes from greener hollows, through short turf and broken chalk, to stubble. A narrow worn line divides briefly on the way up.

## Evidence and interpretation

**Evidence.** The [measured plan, W7 fig. 8](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_fold-out2x1a.pdf) locates the valley floor, stream and later railway. The [water study, W2 pp. 13–15](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_X_Water_Resources.pdf#page=25) discusses the small channel and the way the cutting and spoil changed this part of the valley. [W1 fig. 106](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=309) guides the changing orientations of the furlongs. [W1 pp. 318–320](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=334) distinguishes grazing on steep ground from the use of fallow and stubble.

**Reconstruction.** The [interpreted survey](../../../tools/blender/holding_railway.py) supplies elevation, slope and local concavity. Wet grass follows a low corridor in the surviving relief. The ground pass does not establish an exact historical bank line or add a water channel. Exposure and local curvature interrupt the turf on steep shoulders. The high fields use the [same bowed ridges and turning ground](fields.md) as the standing sheaves. The occupied plots, lanes, churchyard and pond keep their own surface work.

**Creative choices.** The climb, short contour treads, individual patches of chalk and the colours of the September regrowth are illustrative. They do not locate a documented medieval road, property line or specific crop in 1368. Later structures and plantation blocks on the measured plan are excluded.

## Ground map

The default Village [export](../../../tools/blender/holding.py) includes `landscape` with `fields`. The [authoring code](../../../tools/blender/holding_landscape.py) writes one 2048² RGBA8 `.land` file alongside the ground pair. Its rectangle is 340 × 405 metres, starting at local coordinates (−20, −385). The first texel is at the southwest. Increasing X runs within a row. Increasing Y advances to the next row. The outside rim is neutral. Exported scene JSON stores `origin`, `extent` and `side` in `landscape`. A scene without that entry requires no extra file.

The [renderer](../../../src/renderer/terrain.rs) uploads a linear UNORM image and builds filtered levels on graphics queues. The projected ray footprint controls the sampling width on the surface. Secondary rays read the same ground at the base level. Linear RGB scales reflectance with 96 as unity. Alpha removes the matching fraction of grass coverage and its tint before resolving soil and turf. Rain, roughness, contact shading, indirect light and the material guide all use that surface. The map contains no cast shadows or baked illumination.

Run `tools/check_holding.py` on the prepared scene to check map length, dimensions and neutral borders. With `ENGLANDRPG_SITE` set to the path to `village.json`, the ignored `check_village_daylight` test compares the primary material with the layer on and off. The initial RTX 5080 run changed 25,765 far samples by over 0.003 linear luminance, preserved all 35,196 ground samples within 30 m of the camera and kept every tested hit depth identical. This test uses a 960 × 540 output. The [roof test](roof-filter.md) measures a separate change to the filtering of repeated maps.
