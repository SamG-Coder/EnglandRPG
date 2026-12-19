# Aperture · Phase 2B lighting test

**Rejected for production.** This is one cropped interior for testing moving visibility, indirect light and small highlights. The camera crosses a narrow upright while an iron-hung shutter turns. Look for the edge appearing beside the pot, the reflection widening across its shoulder, and the short glint on the knife. The lamp stays on throughout.

| 0 · 21° from closed | 0.5 · 65° | 1 · 109° |
|---|---|---|
| ![The lamp grazes the pottery and the blade through a narrow slit](aperture-0000.png) | ![The post crosses the bright opening and the direct light widens across the table](aperture-0500.png) | ![The open shutter catches direct light. The pot reflects the brighter opening](aperture-1000.png) |

These are **Blender Cycles references**, each 512 × 512, 4,096 samples per pixel, RTX 5080 OptiX, seed 37. The PNGs use Standard sRGB at +0.65 EV. The linear PFMs precede display exposure. The exposed white field is a rectangular emitter. The study has no landscape beyond it. The fixed frames alone cannot establish motion quality or the target game’s visual standard.

[Editable source](../../../fixtures/aperture/aperture.blend) · [Track and parts](../../../fixtures/aperture/aperture.json) · [Generator](../../../tools/blender/aperture.py) · [Contact review](contacts.md) · [Measurements](measurements.json)

## What changed under inspection

- The first canopy had a transverse member extending through the eaves and little ground response. The revised pair of curved frames supports the ridge and lengthwise roof timbers. A prop and a separate brace meet the nearer purlin. Strands of the covering reach down past wrapped battens. Pressed earth at the approach has a lower tread and a few embedded straw ends and chips near the feet.
- In the second view a vertical strip appeared to float against the bright sill. Moving the mullion towards the room and shaping its ends made the seat readable. The rear view exposed nearly planed boards without fasteners. The revised leaf has shallow checks, rain marks towards the foot, through fixings and bent ends on its far face.
- Four visible pegs sat just clear of the jambs. The connectivity test now finds all 15 pieces of the opening joined. Both low points selected by the knife placement code lie on the haft. The minimum mesh separations from the board are 0.067 mm at the haft and 2.210 mm at the blade. Resistance to rolling remains unproved. A separate downward contact test places the turned vessel, the bowl and each fruit. See the [upper fruit correction](../grain/seating.md) for a limitation of this test.
- A narrow bright mark above the lintel survived the first review. Overlapping coplanar surfaces there were replaced with a panel whose centre face is absent. Temporarily sealing only the opening still left **4, 3 and 1 nonzero pixels** in early 224², 32-sample tests. The outer stops now extend above the entire roof. Repeating at 224² with 96 samples gave **zero nonzero pixels in all three poses**, including indirect light. The diagnostic plug is created after export, with the emitter live. These sampled views do not rule out every stray path.
- **Holds.** The near grain and trodden earth blur under close inspection. The chalk still reads as courses of similar stock. Bright areas lose detail in the fixed-exposure previews. The knife reveals a difference between specular normal conventions. The jug remains a section study with an intersecting handle. The full mesh audit rejects 27 assembled pairs. Collision, tested joints, LOD, material measurements and historical review of a complete household remain open.

## Walk, shutter and illumination

One metre per unit, Z up. The pinhole eye travels 1.617 m from `(-1.240, -2.520, 1.600)` to `(0.365, -2.320, 1.600)`. The target interpolates from `(-0.335, -0.220, 1.228)` to `(-0.186, -0.303, 1.218)`. Horizontal field of view is fixed at 69°. The 76 × 87 mm hewn prop lies between the eye and the opening. The leaf, ledges, straps, pull, clenches and two bored eyes share a single moving mesh. The pins belong to the jamb.

The binary has 336,732 vertices and 667,788 triangles in 19 parts. Of these, 80,856 triangles move around the upright axis through `(0.242, -0.198, 0)`. Vertices are already at the starting angle. At phase `t`, turn this part by `88° × t` about the pivot. The camera is independent of that transform. The emitter is the only other moving mesh.

The two triangles named `Emitter` span 1.876 × 2.068 m. The normal faces the room along −Y. The centre starts at `(-0.431, 0.540, 1.937)` and translates by `t × (0.315, 0, -0.084)`. Linear RGB radiance starts at `(32, 36, 42)` and scales by `1 + 0.075t`. The world is black. Warm reflected colour comes from the surfaces. There are no auxiliary lights, ambient term, emissive impostors or baked illumination.

The optional `portal` field describes the shared rectangular hole in stops at Y = 0.024 and 0.138 m. Its centre is `(-0.2, 0.081, 1.5055)`, half extents are 0.438 and 0.3845 m in the emitter U,V directions, and depth is 0.114 m. It is a sampling hint. Real geometry still determines visibility. Re-exporting with the hint preserved the binary byte for byte and every earlier header field. The initial native measurements below predate this hint.

## Directional checks

Each 448² inspection has 2,048 samples per pixel. The generator records each camera in `DETAILS`. The first four PNGs lift the exposure to +2.25 EV to inspect shadows. The last two use 0 EV to inspect direct reflections. These exposure changes are confined to the inspection gallery.

| Through the roof timbers · 0.71 | The sloping approach · 1 |
|---|---|
| ![From below, the lashes meet the battens and the foreground prop meets the purlin](aperture-roof.png) | ![The table and prop shade the floor. Raking light catches the compacted tread](aperture-ground.png) |
| Under the board · 0.92 | Inside face and pin bearings · 0.56 |
| ![The feet meet the earth. A thin strip of light reaches below the board](aperture-under.png) | ![The inside ledges carry two iron bands over the bored hinge eyes](aperture-face.png) |
| Weather side · 0.96 | Blade, bowl and partial glaze · 0.79 |
| ![The backs of the three boards, the turned nails and the handle in silhouette](aperture-rear.png) | ![Raking light strikes the iron edge and rises in the glaze](aperture-board.png) |

## Historical confidence

[The September 1368 brief](../../history/place.md) supplies context. **E** marks evidence within the scope of the named source, **R** a reconstruction and **C** a creative choice. The enclosure, about 4.1 × 4.4 m inside the cropped sides, serves this optical experiment only. The house study H01 and the rejected J01 water jug retain their own records.

| Element | Evidence and limits | Choice for this study |
|---|---|---|
| Enclosure | **E** C. Dyer and contributors discuss chalk underpinning, reused sandstone, cruck frames, small shuttered windows and exceptional glazing at Wharram Percy in [W1, pp. 329–330](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=346). | **R** Pale plaster, chalk and darker packing sit below an unglazed, shuttered light. **C** The repair, mullion, shutter width, pintle shape and degree of smoke staining are conjectural. |
| Structure | **E** [Historic England’s cruck diagram](https://historicengland.org.uk/images-books/publications/timber-conservation/timber-marketing-spreads/#page=6) explains the roles of paired blades, collar, ridge and purlins. The [museum reconstruction at Hangleton](https://www.wealddown.co.uk/buildings/medieval-building-hangleton/) combines two Sussex cottages and explicitly qualifies the roof. The [shutter survey](https://www.buildingconservation.com/articles/shutters/shutters.htm) cautions that early examples rarely survive. | **R** Follow the loads through curved blades, transverse ties and common rafters. **C** Temporary prop, joints, lashings, thatch, roof pitch and strap design remain test choices. No measured local frame has been matched. |
| Vessel | **E** [W2, pp. 79–80, fig. 40 no. 31](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_X_Water_Resources.pdf#page=92) records plaster reconstruction. B23 includes red-bodied jugs with brown or green glaze, occasionally coloured with copper. Context 125-30/11 belongs to Phase 4.3. [W2, p. 105](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_X_Water_Resources.pdf#page=117) discusses mixed material from this revetment. | **R** Reading the figure’s bar gave approximately 351 mm high by 167 mm body diameter. The mesh is 352 mm high and 169.5 mm across Y. **C** Green flux, exposed red foot, rod section, attachment, wear and use here. A precise 1368 date and ownership remain unproven. |
| Worktop | **E** [W1, pp. 334–335](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=350) discusses trestles, meal cloth, linen and individual knives. [W2, pp. 132–133, fig. 57 nos. 8–10](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_X_Water_Resources.pdf#page=145) includes broken whittle-tang knives. [W1, p. 316](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=332) discusses apples and pears in England, with cherry stones among the local evidence. | **R** A board on trestles, near 0.815 m high, receives the narrow light. **C** The folded cloth, polished edge, haft, turned bowl, fruit type, count and pose test different reflectances. The still life has no claimed archaeological association. |

## How much of the difference is noise?

The initial native run used 18 path vertices, unfiltered output, 4,096 samples per pixel and seed 1. Cycles used 16 bounces, box filtering at width 1, no adaptive sampling, no denoising, no clamp and no glossy blur. The relative L2 here divides the norm of the scene-linear RGB difference by the norm of Cycles on the same pixels. “Shaded” keeps pixels whose **largest Cycles channel is below one**. It can include bright edges. A white panel can dominate whole-frame scores.

| Phase | Source-bright coverage | Median linear luminance | Native vs Cycles, full | Shaded |
|---|---:|---:|---:|---:|
| 0 | 0.560% | 0.00226 | 0.243% | 8.000% |
| 0.5 | 2.186% | 0.00647 | 0.197% | 4.533% |
| 1 | 4.244% | 0.00961 | 0.167% | 3.542% |

Source-bright coverage counts pixels above half the current emitter value in **all** channels. It approximates visible source coverage. It can include strong reflections. Luminance uses RGB weights 0.2126, 0.7152 and 0.0722. At the PNG exposure, 0.67%, 2.70% and 6.36% of pixels respectively exceed the display range in at least one channel.

At phase zero we repeated both estimators at 16,384 samples per pixel with independent seeds, native 90001 and Cycles 41093. Full relative L2 fell to **0.127%** and shaded to **4.601%**. One pixel changed shaded membership. The breakdown below freezes the original 260,424-pixel shaded mask. Coordinates start at the upper left. The regions were selected after reviewing the initial error.

| Region on that fixed mask | Pixels | 4,096 | 16,384 | 16,384 with Cycles glossy correction disabled |
|---|---:|---:|---:|---:|
| All shaded | 260,424 | 8.000% | 4.593% | 3.683% |
| Knife, X 220–266 and Y 351–361 | 507 | 13.599% | 10.922% | 3.433% |
| Opening, X 201–339 and Y 142–276 | 17,057 | 7.446% | 3.172% | 3.117% |
| Rest | 242,860 | 7.434% | 3.794% | 3.769% |

The opening and surrounding room improved substantially with four times the sampling. The knife retained a structured deficit. In the glint, smooth shading normals can aim a reflection below the geometric surface. Cycles can raise that glossy normal near the horizon. On the original renderer, the green channel at (242, 355) was 0.56477 against 0.74741 in Cycles. A fresh run, changing only the shared material’s `use_bump_map_correction` to false, gave 0.58065 at the same Cycles seed. Both comparisons are retained. This isolates a consequential convention for this blade. It does not establish agreement on arbitrary materials or eliminate sampling error.

### Native glossy normal revision

The [shader](../../../shaders/trace.comp) now forms a second normal for the glossy lobe. The projection of the eye vector into the geometric and shading normal plane has tangent component b and height a. Require a reflected height of at least h = min(0.01, 0.9a). If the original reflected direction falls short, its replacement in this plane has components (√(b² + a² − h²), h). The sign selects the crossing towards the geometric normal. The orthogonal component reverses sign. Bisect with the projected eye vector, using a rationalised tangent sum when b is negative. Sample the visible GGX normal, evaluate its density and follow its reflected motion with that same correction. Diffuse shading retains its original normal. Reject a glossy sample falling below its own hemisphere, including on a transmissive leaf.

Repeating the above protocol with **the same seeds, masks, triangle stream and uniform sampling** gave these [measurements](normal-revision.json). Reproduce with the commands below and a new capture directory.

| Fixed region | Original at 16,384 | Revised at 4,096 | Revised at 16,384 |
|---|---:|---:|---:|
| All shaded | 4.593% | 7.390% | 3.680% |
| Knife | 10.922% | 6.843% | 3.435% |
| Opening | 3.172% | 7.357% | 3.134% |
| Rest | 3.794% | 7.437% | 3.765% |

At (242, 355) green is now 0.72648. Comparing the revised blade against the **disabled** correction raises the error to 11.299%. This reversal supports the diagnosis. The ten existing [optical tests](../optics/README.md), including the independent glass repeat, all passed again. A lifted glossy normal is a view-dependent modelling convention. Curved silhouettes and normal maps still warrant checks for energy loss and discontinuities.

## Reproduce

Run BlenderCLI at the project root. The generator uses custom sections to follow bent timbers, turning profiles and material growth. BlenderCLI `shape folds` deforms the cloth, `shape sweep` checks the assembled moving leaf, and the common exporter writes point-domain albedo, gloss weight, roughness and normals. There is no external texture dependency. Use a separate review directory to preserve the shipped fixture.

~~~powershell
$b = 'D:\BlenderCLR\install\blender.exe'
$r = 'out/aperture'
& $b tools/blender/aperture.py $r --check --size 512 --samples 4096 --blackout
& $b open "$r/aperture.blend" validate shape audit '{"full":true}'
& $b tools/blender/aperture.py $r --preview --inspect roof ground under face --size 448 --samples 2048 --exposure 2.25
& $b tools/blender/aperture.py $r --preview --inspect rear board --size 448 --samples 2048 --exposure 0
& $b tools/blender/aperture.py $r --preview --tag apertureB --phases 0 --size 512 --samples 16384 --seed 41093
& $b tools/blender/aperture.py $r --preview --tag apertureC --phases 0 --size 512 --samples 16384 --seed 41093 --no-bump-correction
~~~

The original Vulkan baselines are `out/motion/apertureA-{0,5,10}.pfm` and `out/motion/apertureB-0.pfm` with their corresponding JSON metadata. The [measurement script](../../../tools/blender/aperture_metrics.py) uses regular Python with NumPy. It checks image dimensions, native sample settings, motion and seed, and writes the input digests alongside the comparisons. The initial runs used uniform emitter sampling, displayed exposure +0.65 EV, batch 8 and validation. The following commands use the [native executable](../room/README.md) to create a fresh comparison. Keep subsequent sampling experiments separate.

~~~powershell
$scene = 'fixtures/aperture/aperture.json'
$n = 'out/aperture/native'
New-Item -ItemType Directory -Force -Path $n | Out-Null
$common = @('--width', '512', '--batch', '8', '--depth', '18', '--exposure', '0.65', '--uniform', '--nee', '1', '--validate')
foreach ($p in 0, 5, 10) {
  & $exe $scene --output "$n/apertureA-$p" --phase ($p / 10) --samples 4096 --seed 1 @common
}
& $exe $scene --output "$n/apertureB-0" --phase 0 --samples 16384 --seed 90001 @common
python tools/blender/aperture_metrics.py $r $n "$r/measurements.json"
~~~
