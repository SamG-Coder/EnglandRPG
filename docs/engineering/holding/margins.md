# Pond and spring margins

The [waterside generator](../../../tools/blender/holding_margins.py) adds seven groups of rooted vegetation to the [route terrain](routes.md). From the western path, short grass gives way to brown mud and then a break in the taller sedges. Looking upstream from the dam reveals longer patches following the shallows. Late flowers occur locally among seed-bearing stems.

## Which plants belong here

**Evidence.** The [Wharram water volume, pp. 190–191](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_X_Water_Resources.pdf#page=202) records rushes, sedges, brooklime and other plants of marginal mud and damp ground. Some material comes from the earlier Site 71 depression. The [same study on pp. 175–176](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_X_Water_Resources.pdf#page=187) describes modern flushed ground, including water mint in a shallow channel. [Page 195](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_X_Water_Resources.pdf#page=207) compares the assemblages and discusses disturbance. Neither the earlier deposits nor the modern comparison establishes the precise plants, heights or numbers in September 1368.

**Reconstruction.** Use these habitats as a guide to where water, trampling and exposure leave space for plants. Keep the broad pool open. Use small colonies with mixed ages and broken tips. An accessible bank expresses a proposed pattern of movement. It leaves the question of rights open.

| Form | Source for present-day habit | Treatment in the model |
|---|---|---|
| Sedge | The [RHS guide to Carex](https://www.rhs.org.uk/plants/carex) illustrates arching leaves and the characteristic angled flowering stems. | Three-ranked, folded fans bend outwards. The taller culms carry side spikes and a darker terminal ear. The species remains open. |
| Rush | [The Wildlife Trusts on soft rush](https://www.wildlifetrusts.org/wildlife-explorer/grasses-sedges-and-rushes/soft-rush) describes the tufted growth and loose brown heads. | Use this as a growth-form analogue for Juncus. Taper the culms, bend individual stems and put spent sprays to one side. |
| Brooklime | [The Wildlife Trusts on brooklime](https://www.wildlifetrusts.org/wildlife-explorer/wildflowers/brooklime) describes the fleshy growth and small blue flowers. | Keep low, spreading stems close to shallow water. Round the paired leaves and use discrete blue petals on a minority of stems. |
| Water mint | [The Wildlife Trusts on water mint](https://www.wildlifetrusts.org/wildlife-explorer/wildflowers/water-mint) places the plant in damp ground. | Test a few upright groups with square stems, opposite leaves, uneven edges and muted pink heads. This is the least secure planting here. |

**Creative choices.** The exact patches, root counts, grazing, litter, flower fractions, colours and signs of cutting are authored. The added bank grass serves as a transition to the wider pasture. The stems do not animate or react to feet.

## Placement and verification

Call `holding_margins.make(ground)` with the routed ground. The result is an empty collision list. The water surface belongs to the scene. Placement queries mesh elevations relative to the pond level, shelter patches, bank gradients and distance from the landing. Subsidiary crowns spread along the local contour. Every basal stem samples its own support height. A blade approaching a steep bank shortens its reach. Aerial seed heads and leaves join real stalks. The native packer receives point-domain material charts with distances in metres.

| Group | Triangles | Sections |
|---|---:|---:|
| Sedge fans | 373,320 | 15,555 |
| Sedge fruit and culms | 80,696 | 1,310 |
| Rush tufts | 219,392 | 6,856 |
| Rush fruit and side branches | 60,016 | 1,452 |
| Bank turf | 160,768 | 10,048 |
| Brooklime | 186,412 | 2,215 |
| Water mint | 131,088 | 1,474 |
| **Total** | **1,211,692** | **38,910** |

Run the isolated contact and clearance test with the project BlenderCLI.

~~~powershell
& 'D:/BlenderCLR/install/blender.exe' tools/blender/holding_margins.py
~~~

The tested route produced 1,037 sedge crowns, 546 rush tufts, 1,256 turf tufts, 175 brooklime and 94 mint plants. The check verifies every triangle and chart, basal contact or a chain of intersecting supported sections, and at least one above-ground vertex per section. The closest plant vertex lay 1.110 m from a path centreline. Nine rays from three standing viewpoints to the water were clear of these plants. The checks exclude the other scene layers. The first viewpoint looks across the open pool and the last one looks towards the nearest taller growth.

The additional field refinement exposes different root pockets. With this terrain the seven directly placed groups comprise 1,217,056 triangles in 39,120 supported sections, at least 0.892 m from the tested path centrelines. These leaves share their [September surface treatment](banks.md#leaf-and-blade-detail) with the instanced bank plants.

| Eye XYZ in local metres | Aim XYZ |
|---|---|
| −65.50, −302.00, −13.75 | −46.00, −303.00, −16.24 |
| −67.00, −296.00, −13.27 | −54.00, −311.00, −16.24 |
| −64.80, −300.80, −13.92 | −58.00, −297.70, −16.24 |
