# The H01 cruck beside the chest

The two pegs are on the north face of the room opposite the door, at the exposed cruck blade about 8.60 m west of the local origin. The hood faces the wall, suspended by its upper opening. The belt hangs across the other peg with the plate and buckle below the heavier end. This keeps the floor and bread route clear.

## Evidence and interpretation

**E** [Dyer in W1, pp. 335–336](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=351) identifies metal fittings used with leather belts and textile girdles, including some tinned fittings, and discusses repair. Wool was usual for outer clothing. The six servants at Bishop Wilton in 1368–69 received cloth including one issue of red. Dyer also notes cheaper cloth and cautions about the means of ordinary households. The local material does not establish this wearer’s clothing or the arrangement of pegs.

**E** [The Material Culture of English Rural Households, pp. 190–192 and table 6.5](https://cardiffuniversitypress.org/books/12/files/de82eeb8-9980-41b5-888c-b566a943e306.pdf#page=207) finds hoods common among head coverings in the escheators’ lists and cloaks less frequently recorded. The categories include old hoods and some red examples of greater value. The worn hood of a servant at Morpeth comes from 1433, a later comparison. These inventories represent a selected set of households. They do not establish frequencies at Wharram Percy.

**E** [A summary of London hood 247](https://lib.utulsa.edu/speccoll/marccarlson/cloth/londhd1b.html), citing Crowfoot, Pritchard and Staniland, describes two triangular inserts in a late fourteenth-century tabby-woven example. [London Museum 88.461/2](https://www.londonmuseum.org.uk/collections/v/object-31244/belt/) records a fragmentary fourteenth-century leather belt with a buckle and plate, with a low catalogue quality rating. These are urban construction comparisons. The original patterns and dimensions of the household items remain uncertain.

**R** A short shoulder cape opens below a narrower hood. The angular side seams mark two gores. The face and lower openings remain open through the doubled mesh. A separate offcut crosses a worn area, with individual stitches passing through the cloth. Its weave follows the patch’s two cut axes across the fold. The weave uses the village’s faded wool twill. The belt has six through-holes, one elongated, a folded plate with a slot for the tongue, a single frame, axle and two rivets. Two wooden pins fix a short rail to the blade at a nominal height of 1.64 m.

**C** The rail, peg positions, folds, soft red, contrasting patch, exact cut, tin-coloured highlights on the metal surface and ownership are creative choices. The active palette uses timber, transverse grain, faded wool, wool, linen, hide and metal from the common material set. A reddish appearance does not identify a dye, garment price or legal status. The hooks and clothes are stationary. The reach study has no dressing animation or pickup interaction.

## Checks

Run the focused test from the repository root.

```powershell
& 'D:\BlenderCLR\install\blender.exe' tools/blender/holding_hooks_check.py
```

The test assembles the original H01 house, the furnishings and the bread equipment. It checks the continuous edge pairs and positive signed volume of every closed piece, the cut edges around each punched hole, the native chart seam handoff and face-constant material numbers. The hood and belt have no self-intersecting triangles. Contact checks linked all 219 pieces to the original cruck through the two pins and rail, using 0.24 mm overlap allowance per island. The room check excludes all other contacts with furnishings or the enclosure. These tests check geometry, leaving strength and garment fit open.

| Geometry and access | Result |
| --- | ---: |
| Mesh groups | 5 |
| Source vertices | 93,617 |
| Vertices after native chart splits | 95,104 |
| Triangles | 185,722 |
| Minimum absolute chart determinant | 8.52 × 10⁻⁹ m² |
| Clearance from the new box to the established walks | 2.453 m or more |
| Approach clearance to all interior collision boxes | 0.417 m sampled |
| Shoulder to first visible contact on left and right | 0.499 and 0.618 m |
| Bread lift, turn and walk samples | 1,956 |
| Minimum gap from hands and load, with 12 mm allowance | 1.001 m |

The shoulder height trial is 1.383 m with a 0.68 m test ray. Clear approaches lead from the [bread work](baking.md) route to two stances 0.701 m south of the rail origin. The wearer’s actual proportions remain open.

## Review views

Positions below are world metres with horizontal field of view.

| View | Eye | Aim | FOV |
| --- | --- | --- | ---: |
| From just inside the door | −7.693, 14.357, 1.618 | −8.590, 17.403, 1.332 | 75° |
| Both pegs | −8.438, 16.405, 1.511 | −8.641, 17.365, 1.322 | 73° |
| Repair | −8.721, 16.889, 1.213 | −8.839, 17.296, 1.131 | 53° |
| Hinge and tongue | −8.321, 17.073, 1.229 | −8.433, 17.364, 1.097 | 44° |
