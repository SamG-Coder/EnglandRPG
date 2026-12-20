# Surface measurements

The village combines its modelled geometry and material charts with small-scale surface variation from [Poly Haven](https://polyhaven.com). The source textures are [CC0](https://polyhaven.com/license). These are visual analogues for physical surfaces. They establish no historical provenance for the village.

| Original texture | Contributors | Source width | Derived field |
|---|---|---:|---|
| [rough_wood](https://polyhaven.com/a/rough_wood) | Rob Tuytel | 500 mm | `split.npz` |
| [white_oak_veneer](https://polyhaven.com/a/white_oak_veneer) | Jenelle van Heerden | 500 mm | `ray.npz` |
| [sandstone_cracks](https://polyhaven.com/a/sandstone_cracks) | Rob Tuytel | 2000 mm | `crust.npz` |
| [worn_rock_natural_01](https://polyhaven.com/a/worn_rock_natural_01) | Rob Tuytel and Dimitrios Savva | 2000 mm | `stone.npz` |
| [white_plaster_rough_02](https://polyhaven.com/a/white_plaster_rough_02) | Rob Tuytel | 1000 mm | `wash.npz` |
| [brown_mud_dry](https://polyhaven.com/a/brown_mud_dry) | Rob Tuytel | 1300 mm | `clod.npz` |
| [dirt_floor](https://polyhaven.com/a/dirt_floor) | eye-candy.xyz | 2070 mm | `path.npz` |
| [sparse_grass](https://polyhaven.com/a/sparse_grass) | Amal Kumar | 2000 mm | `grass.npz` |
| [withered_grass](https://polyhaven.com/a/withered_grass) | Charlotte Baglioni | 2000 mm | `hay.npz` |
| [rust_coarse_01](https://polyhaven.com/a/rust_coarse_01) | Dimitrios Savva and Rico Cilliers | 2200 mm | `oxide.npz` |

Each archive contains three signed fields in the same coordinates. The first tracks local changes in log luminance, the second integrates the tangent slopes into height, and the third records variation in roughness. The [BlenderCLI exporter](../../tools/blender/holding_detail.py) bends them through the same chart, sets slope amplitude in physical units, and combines them with the existing material recipes. The exported village still uses its ordinary albedo, normal and surface channels.

The checked-in archives support offline builds. To reproduce them independently, install NumPy and Pillow and run `python tools/materials/bake.py out/material-cache --download` from the project root. The [source register](../../tools/materials/sources.json) pins each file by SHA-256. The download cache is disposable.
