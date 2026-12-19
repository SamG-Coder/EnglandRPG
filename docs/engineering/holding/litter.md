# Tree collars and cast leaves

The placement study covers the West Row, the descent to St Martin’s, the pond and the northern pasture. Under the close trees, loose leaves collect against the ground and around a few fragments of bark. Individual shoots and the grass texture continue through gaps in the scatter. The sky, trees and nearby walls determine the actual light and shadows.

## Evidence and interpretation

**E · Local evidence.** The [planting study](../../history/place.md#plant-communities-and-season) separates the chalk turf, disturbed yards and spring margins described in W2. Willow pollen leaves the species open. Earlier rods of hazel and willow attest to use and leave their source uncertain. Local evidence does not establish the positions or the date of leaf fall of any of these particular trees.

**R · Reconstruction.** Each existing TreeGen recipe supplies the parent species and scale. Modern descriptions guide the outlines of the original mesh leaves. No reference photographs form part of these meshes.

| Parent | Modelled leaf |
|---|---|
| [English oak](https://www.woodlandtrust.org.uk/trees-woods-and-wildlife/british-trees/a-z-of-british-trees/english-oak) | A short stalk with rounded alternating lobes across a blade around 10 cm long. |
| [Field elm](https://www.woodlandtrust.org.uk/trees-woods-and-wildlife/british-trees/a-z-of-british-trees/field-elm) and [hazel](https://www.woodlandtrust.org.uk/trees-woods-and-wildlife/british-trees/a-z-of-british-trees/hazel) | Offset bases on tapering elm leaves. The hazel is rounder, with a pointed tip. Each shows worn teeth along the edges. |
| [Hawthorn](https://naturescalendar.woodlandtrust.org.uk/what-we-record-and-why/species-we-record/shrubs/hawthorn/) and [blackthorn](https://www.woodlandtrust.org.uk/trees-woods-and-wildlife/british-trees/a-z-of-british-trees/blackthorn) | Smaller lobed blades below hawthorn, narrowing toothed ovals below blackthorn. |
| [Elder](https://www.woodlandtrust.org.uk/trees-woods-and-wildlife/british-trees/a-z-of-british-trees/elder) and [rowan](https://www.woodlandtrust.org.uk/trees-woods-and-wildlife/british-trees/a-z-of-british-trees/rowan) | Loose leaflets from the compound leaves. The rowan leaflets are narrower. |
| [Grey willow](https://www.woodlandtrust.org.uk/trees-woods-and-wildlife/british-trees/a-z-of-british-trees/grey-willow) and [white willow](https://www.woodlandtrust.org.uk/trees-woods-and-wildlife/british-trees/a-z-of-british-trees/white-willow) | The grey willow has a shorter oval blade. The white willow carries slim leaves with some silvery colour. |

**C · Choices for early September.** The scatter is sparse, with bruised green, amber and older brown leaves in loose groups. A weak prevailing drift, slope and the smaller shelter of the bole affect each group. Loose bark exposes a paler inner skin. A minority of the snapped twigs retain a fork. All pieces on the ground are static and permeable. The staining at a collar describes humus and fibre wear only. Its extent, the amount of damage and all exact plant positions are authored.

## Ground contact

[The exporter](../../../tools/blender/holding.py) chooses plants after the structures and working spaces are known. With the trees and litter layers active it runs the following steps from [holding_litter.py](../../../tools/blender/holding_litter.py) **before** copying the surface to the outer hills and making the terrain mesh.

~~~python
holding_litter.seat(ground, plants, destination)
holding_litter.tone(ground, plants)
walls.extend(holding_litter.make(ground, plants))
~~~

- The original estimate samples twelve points at the recipe radius. A flared trunk is wider, and some hazel and blackthorn stems begin several radii from the stool. On the initial test of 89 trees, 29 had at least one basal point above grade. Twenty-six separate stems lacked ground contact. The worst missed by about 42 cm.
- Lowering the worst hazel in place would have buried much of the uphill crown. Its new position at (−57.32, −174.79) is about 6.85 m east of the initial trial, on a gentler part of the same descent. Two other trees turned in place. Five shifted by less than 1.6 m, including the two West Row hazels. All retain their sizes. The [perimeter locations](../../../tools/blender/holding_stems.py) remain conditional on the active scene.
- The seating pass reads just the bark positions from each full TreeGen file, rotates and scales all basal points and queries their actual terrain triangles. It lowers the root Z only as needed to give the highest exposed point about 6 mm of cover. The recipe, branch shape, footprint and trunk collision box are unchanged by that pass.
- Only selected trunks influence the sward and soil colour. Surface edits retain all vertex positions, cover queries, door and track elevations. Disabling the litter layer omits the seating refinement, tone and loose pieces. Disabling the trees omits all three as well.
- Barycentric face samples check for terrain cutting through a low leaf. Each leaf rests on a measured point. The remaining vertices clear the quarter points of the neighbouring edges and both possible diagonals. Longitudinal bark, end grain and signed leaf charts use existing mapped families 2, 3 and 20.

## Checks and cameras

Use [BlenderCLI](../../../tools/blender/holding_litter_check.py). The directory supplies the actual TreeGen meshes. The optional scene supplies the structural collision rectangles. The check removes the last group of tree boxes before repeating the planting pass. A controlled trial uses the same obstacle list for selection and changes the grade at the oven and barn.

~~~powershell
& 'D:/BlenderCLR/install/blender.exe' tools/blender/holding_litter_check.py out/holding --base
& 'D:/BlenderCLR/install/blender.exe' tools/blender/holding_litter_check.py out/holding --scene out/holding/village.json
& 'D:/BlenderCLR/install/blender.exe' tools/blender/holding_litter_check.py out/holding --scene out/holding/village.json --controlled
~~~

The common oven and controlled trials passed with 89 trees. Of these, 34 needed vertical adjustment. The largest drops were respectively 85.7 and 77.8 mm. All 1,436 basal sections met the ground. The smallest cover over a rim vertex was 5.99 mm. The lowest vertex on an upper branch cleared the terrain by 6.56 mm and the lowest foliage by 24.14 mm. These figures describe the rest pose.

- The nearest trunk rectangle cleared 195 fixture segments by at least 2.27 m. The minimum plan distance from the same segments to a tree vertex below 1.92 m above local ground was 1.148 m. The full Rust footing trial on the first live litter export passed all 19 return paths over 2,329.82 m plus the trough delivery. That trial preceded the final leaf, twig and soil changes. The placements and obstacles were the same.
- The full scatter has 2,055 leaves and leaflets, 207 bark scales and 216 twigs. It uses 189,560 triangles in two meshes with 3,081 supported sections. On the 160,472 leaf triangles the check samples 15 points each. The deepest of the 2,407,080 samples was 9.25 microns below grade and the highest support point 4.41 microns above grade at native vertex precision. The isolated West Row has 15 trees and 59,756 added triangles.
- A separate CPU sightline check included the terrain and all 17 trees between northings −314 and −165, treating leaf cards as opaque. The following lines were clear of this geometry. Buildings, walls, other plants and the final camera lens still affect what the player sees.

| Target XYZ | Standing XY positions at 1.60 m above grade |
|---|---|
| Tower roof (−58.970, −220.654, −.422) | (−67, −172), (−73, −184), (−79.3, −222), (−80.2, −235) |
| South approach (−55.275, −229.779, −11.48) | (−79.2, −246), (−76, −256) |
| Head of pond (−58, −297, −16.22) | (−70.5, −266), (−62, −275), (−66.5, −285) |
| Open pool (−58, −312, −16.22) | (−65.5, −302) |

| Close view | Eye XYZ | Aim XYZ |
|---|---|---|
| Gate elder | −1.91, 14.57, .337 | −1.87, 15.52, −.317 |
| West Row hazel | −20.75, 16.22, 1.365 | −20.31, 17.46, .780 |
| Oak above the church road | −81.54, −239.84, −7.010 | −82.54, −239.35, −7.875 |
| Willow at the pond | −57.41, −287.90, −14.726 | −57.45, −288.78, −15.448 |
