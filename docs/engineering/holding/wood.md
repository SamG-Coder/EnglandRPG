# Hewn and carved wood

The [surface study](materials.md) keeps measured stock axes and material colour separate from illumination. Here **E** identifies evidence or a technical comparison, **R** a reconstruction and **C** a choice of finish.

## Evidence and limits

**E** [W1 p. 334](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=350) discusses finds of early wattle, the evidence for local species and possible purchases of timber. The account of household equipment on [p. 336](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=352) gives a reason to test inexpensive wooden vessels. Species, precise cutting pattern and source of an individual board remain open.

**E** A technical comparison in [The Structural Conservation of Panel Paintings, Part One](https://forestpathology.cfans.umn.edu/sites/forestpathology.cfans.umn.edu/files/2023-05/panelpaintings.pdf#page=52) describes the concentration of large pores in oak earlywood. The broad rays show as flecks on radial faces and lines in tangential section. [European alder](https://www.wood-database.com/european-alder/) has diffuse pores and finer, more even figure with occasional aggregate rays. [Historic England’s recording guide](https://historicengland.org.uk/images-books/publications/waterlogged-wood/waterlogged-wood/#page=22) distinguishes facets and striations visible on worked wood and discusses limits on interpreting tooling. These are comparisons for structure and appearance. They cannot establish a Wharram tool or timber source.

## Reconstruction

**R** [The original generator](../../../tools/blender/holding_wood.py) samples an eccentric longitudinal section through nested growth layers. One sequence of varied annual widths crosses both sides of the figure. A cut near the tangent opens into broad shapes. In a steeper radial cut the rings draw closer and more of the ray flecks show. A branch has its own small rings, an irregular margin and sometimes a drying check. The surrounding fibres deflect around it. Successive blades or axes leave shallow local variations which cross that curved grain. Darker pores, worn surfaces and shallow scores modulate colour, roughness and height together. The normal comes from the height derivative. Pores smaller than a texel are represented in aggregate.

**C** Family 1 takes the coarser, predominantly ring-porous treatment on frames and planks. Family 34 applies finer, more diffuse grain to hollowed and turned ware, the hand scoop, spoon and knife haft. This second treatment was chosen with the [kneading trough](baking.md) in mind. The pattern, degree of checking, surface wear, ray density, growth sequence and colour are authored. The wood maps are original fields without photography or stored light.

| Surface | Period across × along stock | Samples | Pitch across × along | Packed planes |
| --- | --- | --- | --- | --- |
| 1, timber | 497 × 1,540 mm | 1,280 × 2,048 | 0.388 × 0.752 mm | 30 MiB |
| 34, carved | 380 × 910 mm | 1,024 × 1,536 | 0.371 × 0.592 mm | 18 MiB |
| 3, existing end grain | 406 × 406 mm | 512 × 512 | 0.793 × 0.793 mm | 3 MiB |

The two longitudinal records total 50,331,648 payload bytes. The earlier longitudinal record occupied 6 MiB. The difference is 42 MiB plus one record header and alignment. Shared building and craft records begin on 64-byte boundaries. The 24 MiB increase in the building envelope applies only when timber is present. The distinct carved map is stored with the craft articles.

## Orientation and seams

- The V axis follows the material through a shaft, handle, plank or hewn member. U crosses the grain. On stock longer than 1.54 m a small runout moves repeated knot eyes off the same straight line. The upper bound on the shear is 0.022, about 1.26 degrees. It preserves area and length along V. A sufficiently long structural timber can still show a repeating pattern.
- Each of the three turned dishes retains its original stock frame in a Blender point attribute. On export, the broad face uses local Y and X, the upright wall Z and X, and the cut ends Y and Z. The whittled spoon follows its own sloping handle axis. The same calculation works for a turned bowl sharing a Blender object with grain, meal and cloth. Native seams add corner indices while preserving the original triangle positions, ordering and smooth normals.
- The carried trough uses its own long-axis chart and a separate transverse plane at each end. The cap charts of [structural beams](../../../tools/blender/holding_endgrain.py) remain independent. The maps approximate the transition at a cut face. An individual growth line need not continue exactly onto a separate end-grain map.

## Checks

```powershell
& 'D:\BlenderCLR\install\blender.exe' tools/blender/holding_wood_check.py
& 'D:\BlenderCLR\install\blender.exe' tools/blender/holding_east_inside_check.py
& 'D:\BlenderCLR\install\blender.exe' tools/blender/holding_baking_check.py
& 'D:\BlenderCLR\install\blender.exe' tools/blender/holding_neighbours_check.py
```

The wood test decodes the actual maps in memory and checks scale, alignment, wrap, roughness and normals. Mean luminance change per millimetre across the grain was 10.48 times the along-grain value on hewn stock and 7.50 times on the finer map. This measures directionality. It does not grade realism.

The test reconstructs a lengthwise tangent on each readable side face, excluding end cuts and steep faces where the blank axis runs into the surface. For each of the two boards, three dishes, knife haft, spoon and trough, all sampled side area lay within 26 degrees of the original blank. It separately checks adjacent families and original triangle positions. The complete E1 packing and passage check and both household checks also pass. Compare further changes on a moving camera as well as a still, especially at turned rims and the edges of the grips.
