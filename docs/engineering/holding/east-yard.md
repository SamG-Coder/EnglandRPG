# The first East Row working yard

The gate leaves room to take a load past the southwest gable. Someone on foot can also enter by the through passage, turn towards the tools or keep going downhill through a gap in the woven panels. The yard below the house has two independent studies. The boundary is useful with or without the dry flax work.

## Evidence and choices

**E** [W1, pp. 33–38 and figs. 14–16](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=49) and [W7](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_fold-out2x1a.pdf) give the relative positions of road, slope and occupied plots. Fewer earthworks identify outbuildings here than elsewhere in the village. [W1, pp. 315–317](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=331) discusses several boundary forms and a gate turning on a socket stone at Site 12. That gate was on West Row. The book describes chalk walls, banks and ditches, some perhaps hedged. It also considers how wear and repeated clearing reduced the levels of working yards.

**R** On the [E1 trial terrain](green.md), the northeast edge of the yard drops sharply. A short chalk return follows this break and tapers to low courses towards the lane. Lighter rails protect the opposite drop where there must also be room to pass. The woven rods bend alternately around actual stakes. The gate turns on a rounded heel in a hollow stone with a separate upper tie. Its bottom rail follows the fall across the opening. The wing stands open in this version. A sampled swing of over 90 degrees leaves at least 60 mm of clearance beneath the frame. This is a mechanical clearance check, with no gameplay hinge implied.

**C** The E1 positions, occupations and material choices are hypotheses. The interleaving of chalk, rails and woven work, replacement rods under the service bay eaves and the position of the gate belong to this test. A separate direct opening faces the passage. The break below the house leads towards the croft. Neither arrangement assigns a legal right over the land or identifies an excavated household.

## Optional flax work

**E** [W1, pp. 316–317 and 325–326](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=332) records the evidence for flax and hemp and the processing of fibres at Wharram. The late summer sequence discussed in [W1, pp. 355–356](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=371) uses a much later account from 1615. It gives a useful possible order of work, with seed removed before retting and stalks dried before breaking. It cannot identify the tools at E1.

**R** [Morris, Archaeology of York 17/13, pp. 2327–2328, figs. 1144–1145 and catalogue nos. 6642–44](https://collections.yorkarchaeologicaltrust.co.uk/files/original/74502/GB2837-PUB-AY-17-13_Wood-and-Woodworking-in-Anglo-Scandinavian-and-Medieval-York_C-A-Morris_web.pdf#page=270) describes two probable roundwood pounders, a flat oak scutching blade and how one might work the fibre against a board. The York examples are Anglo-Scandinavian. The study discusses medieval parallels elsewhere in Britain. [Llewellyn, chapter IX](https://www.dbnl.org/tekst/llew001infl01_01/llew001infl01_01_0011.php) records the English term for a wooden swingle by about 1325. The tool at E1 has a flattened oak face with one shoulder worn back. The pounder has a round head about 57 mm across. Its grip and the swingle handle are estimates. The two tools rest on an abraded stone beside the board.

**C** This September scene tries a small batch of previously retted, dry stems. Three tied bundles lean together, a hank hangs across the upper edge of the board and short pieces of woody core remain on the stone and underfoot. The location of the retting water is left open. The board’s foot, handle lengths, prepared fibre, amount of waste and activity at E1 are interpretations. A hinged brake remains outside this study. [Flax Fibre Extraction Techniques in the Late Middle Ages](https://exarc.net/sites/default/files/2026-02/Flax%20Fibre%20Extraction%20Techniques%20in%20the%20Late%20Middle%20Ages%20_%20The%20EXARC%20Journal.pdf#page=6) considers earlier possible examples elsewhere and identifies a 1465 Austrian fresco as its earliest depiction. The hand tools have stronger local and regional comparisons.

## Construction and verification

Use `holding_east_yard.make(ground)` on the activated `E1` terrain. Add `holding_east_flax.make(ground)` independently for the processing study. Each returns its own world XY collision rectangles. Both build at the tilted plan angle of the house, with vertical posts. They use existing metre-scale material charts. The rounded work stone uses sixteen narrow slices of its actual outline to preserve standing space. Loose fragments, peg ends, fibres and low spalls do not receive individual obstacles.

| Assembly | Triangles | Supported sections |
|---|---:|---:|
| Gate, socket, tie and packing | 78,976 | 88 |
| Chalk edge and spalls | 52,176 | 566 |
| Woven panels and rails | 201,168 | 719 |
| Repair rods and supports | 13,860 | 70 |
| Dry flax, tools, board and shives | 167,888 | 1,015 |
| **Combined** | **514,068** | **2,458** |

BlenderCLI verifies surface labels, UV area, normals, contact with the terrain or other supported pieces, swing clearance and 221 exterior collision rectangles. The full test adds the actual E1 shell and furnishings. Across seven routes, 2,805 unobstructed ray segments sample the walk from ankle level to 1.87 m. The nearest collider to each sampled centreline lies 78.4 cm from the gable route, 39.5 cm from the through passage, 140.7 cm from the yard crossing, 129.3 cm from the croft exit, 35.8 cm from the working position, 99 cm from the path below the board and 70.4 cm from the far gable route.

~~~powershell
& 'D:/BlenderCLR/install/blender.exe' tools/blender/holding_east_yard_check.py --house --full-terrain
& 'D:/BlenderCLR/install/blender.exe' tools/blender/holding_east_yard_check.py --without-flax
~~~

Useful camera pairs in world XYZ for the separate native lighting review follow.

| View | Eye | Aim |
|---|---|---|
| Lane and open gate | 34.060, −25.057, −7.120 | 39.165, −24.766, −8.417 |
| Chalk on the falling edge | 48.977, −11.278, −8.577 | 47.837, −15.473, −9.163 |
| Croft approach | 55.987, −29.919, −9.323 | 48.558, −25.378, −8.628 |
| Dry fibre and board | 51.842, −25.246, −8.539 | 51.759, −23.347, −9.216 |
| Work stone close up | 52.297, −24.628, −8.921 | 51.715, −23.855, −9.355 |
