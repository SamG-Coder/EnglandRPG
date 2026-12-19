# J01 · Hard Orange jug

**Revision 2 · Rejected — requires revision** for the water-carry role. [Historical basis and scale](../../history/jug.md) · [Editable single solid](../../../fixtures/jug/J01.blend) · [Measured sections and linear comparisons](measurements.json). All conclusions in this review pertain to one reconstruction.

| Native Vulkan · 2,048 spp | Blender Cycles OptiX · 2,048 spp |
|---|---|
| ![Jug turned 27 degrees towards the viewer](j-native.png) | ![Cycles comparison](J01.png) |
| ![Handle in native transport](j-grip.png) | ![Handle in Cycles](grip.png) |

| Profile | Reverse, narrow raking light |
|---|---|
| ![Shoulder and restricted neck](j-side.png) | ![Raking light](j-back.png) |
| ![Thin pulled side and dark interior](j-lip.png) | ![Scalloped bearing face](j-heel.png) |

## Individual review

- **Evidence, profile and scale.** [W2, fig. 39 no. 26](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_X_Water_Resources.pdf#page=90) anchors the shoulder, narrow neck and ribbed handle. Compare the upper turn, end pads and section, allowing for the view from slightly above. Our drawn-out lip, lower body, foot, exact colour and 400 mm overall height are reconstructions. The model is 344 × 340 mm at its broadest horizontal extents. The unrotated centre plane crosses the outer wall 335.6 mm apart at 195 mm above ground. At 310 mm, its neck wall is 7.8 mm thick on the handle side. The grip intercept is 29.2 mm at 300 mm. A slice along x is oblique where the clay slopes.
- **Form and construction.** An irregular turning profile returns along the inside, ending in a closed floor. The maker would pull and flute a rod, then thumb both ends into the wall. The first [failed attempt](jg1.png) had regular banding and spurious dry clay across the grip. Boolean transfer had been used before checking attributes. Inspection also found overfull edges. I reworked pad depth, constrained triangulation at the joint, merged vertices within 40 microns there, locally relaxed the join and applied the clay and glaze after union. Full BlenderCLI audit of the reopened revision finds one mesh, 471,938 points, 537,385 faces and no reported intersections. Checked manifold, contiguous edges, positive volume and Euler characteristic zero. The terminal is still too regular and the upper transition too abrupt compared with the pressed lobes in W2.
- **Load.** [The measured section](measurements.json) gives clear space along x of 12.6, 40.9 and 72.5 mm at 260, 280 and 300 mm elevation. Estimated cavity to lowest lip is 17.37 L, about 4.17 L at a level 100 mm above ground. This is a numerical estimate from the proposed inner rings using integrated frusta, before joining the handle. The evaluated solid occupies 3.068 L, with uniform-density centroid about 5.6 mm towards the handle and 162 mm above ground. Its mass is unmeasured. Keep this large form as a possible storage vessel pending a replica test. Find a smaller documented carrier for comparison. The route cannot assume a full one-handed carry.
- **Finish, light and close inspection.** The colour field runs in rest-space millimetres. The 1.7, 6, 17 and 70 mm fields modulate grit, oxidation and glaze. A constrained point-domain base colour, specular weight and roughness travel to both renderers. No projected lighting. The narrow light picks out ribs and breaks on the cordons, but fired inclusions appear overly even on the underside. At the mouth the glaze line fades smoothly without a convincing material edge. Glaze runs need real meniscus relief, subtler staining, a better grazing response and comparison with a colour target. Wear, chips, image UVs, grip test, wet response and a proven dry clay density remain open.
- **Transport and cost.** I inspected all six native views plus both Cycles pairs. Raw scene-linear relative L2 is **2.81%** over the 800² view and **5.63%** at the 512² grip (native 1,024, Cycles 256 spp). These include sampling noise. Most visible variance is in broad white reflections. White GGX and diffuse mixture is a restricted test. Separate dielectric coating, measured roughness and high-incidence tests are outstanding. The full studio is 943,980 triangles. Point indexing avoids duplicating the smooth jug at every corner. Traced headless on RTX 5080 with validation, 156.3 MB peak allocated buffers during main capture. No production budget, LOD, collision, in-world lighting, hand contact or approved peer for style comparison yet.

## Reproduce in an empty review directory

The metre-space material uses procedural 3D fields and real surface relief. Custom Python in BlenderCLI expresses the eccentric profile, pressed curved pads and discontinuous glaze edge. A standard primitive or regular lathe would lose the profile variations. The saved source is editable at mesh level. The [generator](../../../tools/blender/jug.py) retains the two original construction operations. The render rig is separate from that source.

~~~powershell
$work = Join-Path $env:LOCALAPPDATA 'EnglandRPG\jug'
$b = 'D:\BlenderCLR\install\blender.exe'
& $b tools/blender/jug.py $work --tag J01 --turn -27 --samples 2048 --size 800
& $b open "$work\J01.blend" validate shape audit '{"full":true}'
& $b tools/blender/jug.py $work --tag grip --view grip --size 512 --samples 256
& $b tools/blender/jug.py $work --tag side
& $b tools/blender/jug.py $work --tag back --turn 156 --view rake
& $b tools/blender/jug.py $work --tag lip --view mouth
& $b tools/blender/jug.py $work --tag heel --view base
& $exe "$work\J01.json" --output "$work\j-native" --width 800 --samples 2048 --batch 4 --depth 16 --validate
foreach ($name in 'grip','side','back','lip','heel') {
  & $exe "$work\$name.json" --output "$work\j-$name" --width 512 --samples 1024 --batch 4 --depth 16 --validate
}
python tools/check_jug.py $work
~~~

See [native build](../room/README.md) for `$exe`. Blender 5.4.0 Alpha, OptiX, seed 37, native seed 1. A thumbnail cache write failed in the sandbox. The saved source reopened successfully. These checks detect regressions and cannot approve an asset.
