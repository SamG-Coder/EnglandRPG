# V01 · Black Elder

**Both revisions rejected for production.** Native Vulkan captures of one TreeGen Studio specimen. The second revision is the retained transport fixture. [TreeGen Studio](https://github.com/SamG-Coder/ProcThreeTree) · [original settings](recipe1.json) · [revised settings](../../../fixtures/elder/recipe.json) · [full TGE1](../../../fixtures/elder/V01.treegen) · [licence](../../../fixtures/elder/TreeGen-LICENSE.txt)

| First revision | Second revision |
|---|---|
| ![Dense crown and thick stem](pair1.png) | ![More light reaches divisions in the crown](pair2.png) |
| ![Large sprays in direct light](leaf.png) | ![Fold and curl on smaller leaves](leaf2.png) |
| ![Heavy cut-off foot](root.png) | ![Thinner stem, sharp points at the floor](root2.png) |

Both full views use the same camera, 800 × 800, 512 paths per pixel, depth 12, +0.75 EV, no spatial filter. Ground, backdrop and emitter scale with height, changing by about 1.2%. Leaf and foot pairs have an identical camera within each row and +1 EV. Their sample counts are 256 and 512 respectively. Use the large views to judge the silhouette. The close views reveal shortcomings in construction.

## Individual review

**History and site.** [The site's vegetation study](../../history/place.md#plant-communities-and-season) permits testing a sheltered disturbed edge. No tree at a precise spot in 1368 is attested. Compare [the Woodland Trust's photographs of elder](https://www.woodlandtrust.org.uk/trees-woods-and-wildlife/british-trees/a-z-of-british-trees/elder/) for the short stem, furrowed grey-brown bark, compound leaves with toothed leaflets and fruit timing. Use the dedicated leaves description for the leaflet count. The summary on the same page is inconsistent. This is catalogue 1744, *Sambucus nigra*, seed 1368. Its original flower treatment would be misleading for September. I suppressed flowering in both trials. Ripening dark sprays and shoot-age variation still need a separate botanical study.

**Form, scale and construction.** Revision 1 is 4.761 m tall with 89,701 triangles. Visually the trunk dominated the lower third and dense, overlapping foliage made it difficult to follow individual stems. Revision 2 uses TreeGen's closeup detail, a smaller stem and blade size, added fold, twist, curl, cup, modest trunk irregularity and a small autumn parameter. Now 4.706 m high, 4.189 × 4.628 m horizontal envelope, 234,359 source triangles and 12,420 reported leaves. The root is at ground level and the near fork is legible. Angular ends stop abruptly at z=0. The outline near the ground still reads as a cut edge.

![Revised plant from a second direction at 1.6 m eye height](canopy.png)

**Surface and light.** I inspected the whole forms, root, close foliage, and the second direction. Furrows and colour changes are visible. Against the light the small teeth and stalks resolve, but repeated flat sprays share a conspicuous bright response, and some twig tips are difficult to trace into leaf bases. Narrow the material range against calibrated backlit leaves. Test each leaflet with its own curvature, supporting stalk and underside, root contact in soil, autumn fruit, occlusion from the other side and wind. This studio has a single soft source. Sun, overcast, wet stems, motion and in-world views remain untested. No approved plant exists for a continuity comparison. The recipe must not populate a hedge.

## Translation and controls

[The exporter](../../../tools/elder.mjs) calls the user's pinned enginePack directly. [The Rust reader](../../../src/tree.rs) accepts the specific TGE1 full, single-level, two-material profile. Position and normal become (x,−z,y) in metres with original winding. All indices are local-checked before rebasing. The raw wind bytes remain in the source. No deformation is applied. This version accepts only equal-size unflipped RGBA8 colour, normal and ORM planes up to 1024² per material. Partial opacity, unknown parts, different dimensions, extra levels and unexpected extents fail closed.

At a hit, decode the four sRGB colour samples before bilinear interpolation, multiply by linear vertex tint, cap reflectance at one, use linear normal data and the green roughness channel. The tangent basis comes from the geometric and UV derivatives on the triangle. Bark repeats. Leaves clamp. No baked AO term. Matte thin-sheet transmission fraction 0.26, white lobe weights 0.036 for foliage and 0.021 for bark are trial values. They do not establish botanical scattering. Both primary and shadow rays use the same alpha test at 0.43. Mip coverage, explicit tangent seams, alpha antialiasing in motion and multiple scattering inside the leaf are unresolved.

[GPU coverage control](../../../tools/check_elder.py) on RTX 5080, depth one, 96² and 64 spp. A separate synthetic sheet above the sweep is either visible or outside all camera rays. The latter tests its shadow independently. At alpha 109/255 the entire linear image exactly matched zero alpha. At 110/255 it matched 255/255. For the shadow view, mean linear RGB fell from 0.25935 to 0.03361. These are cutout controls only. There is no independent offline reference for the tree yet.

[Measured trial](timing.json) on RTX 5080, Vulkan validation enabled. One fixed tree, native 1920 × 1080, 60 warmups then 600 headless dispatches of 1 spp, maximum 12 vertices, seed 1. GPU trace p50 4.115 ms and p95 4.766 ms. GPU resolve p95 0.032 ms. Host submit and wait p95 5.013 ms. Peak allocated buffers during capture 219.1 MB. The fixture includes 102 rig triangles. No frame presentation, moving foliage, streaming or game simulation is included. Running the same driver after this shader change gave diffuse-room trace p95 of 0.758, 0.758 and 0.758 ms with validation off. The final jug linear frame matched the pre-foliage capture exactly.

## Reproduce

Use [the native build](../room/README.md), Node and the pinned TreeGen checkout with its dependencies already present. Use separate working directories for rejected variants. The retained file can be opened without Node or TreeGen installed.

~~~powershell
node tools/elder.mjs D:\TreeGen "$work\elder1" 1
node tools/elder.mjs D:\TreeGen "$work\elder2" 2
$tree = 'fixtures/elder/V01.treegen'
& $exe $tree --view --filter --exposure 0.75
& $exe $tree --output "$work\full" --width 800 --samples 512 --batch 4 --exposure 0.75 --camera 0,-10.95,2.62 0,0,2.33 29.5 --validate
& $exe $tree --output "$work\leaf" --width 512 --samples 512 --batch 4 --exposure 1 --camera -0.71,-2.19,4.54 -0.54,-1.57,4.1 34 --validate
& $exe $tree --output "$work\root" --width 512 --samples 512 --batch 4 --exposure 1 --camera -0.82,-1.44,0.54 0,0,0.39 42 --validate
& $exe $tree --output "$work\canopy" --width 512 --samples 512 --batch 4 --exposure 0.75 --camera -2.5,-3.7,1.6 -1.35,0,1.71 49 --validate
& $exe $tree --output "$work\timing" --width 1920 --height 1080 --warmup 60 --samples 600 --batch 1 --exposure 0.75 --camera 0,-10.812,2.59 0,0,2.31 50 --validate
python tools/check_elder.py $exe
~~~

For negative vector arguments, use quoted strings in PowerShell if it parses them as expressions. The retained sample has 46,991 bark vertices and 155,530 leaf vertices. Native tests verify the fixture counts, an invalid index and a truncated or malformed header and payload.
