# Roofs at walking distance

Follow a line from the lower edge of the straw towards the ridge. Along a short stretch the blunt ends and tips should part in different directions. Higher up the slope the outer coat rises and dips in small handfuls. A newly worked patch retains a different colour and profile from the weathered straw around it. On the church the longest dressed stone tails belong near the eaves and the shorter ones near the ridge. Walking along either side should reveal the depth of those edges as the light changes.

## What the evidence supports

**E** [Dyer in Wharram XIII, pp. 314–315](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=330) describes farm buildings with different uses and roofing materials including stone slates. [Page 321](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=337) discusses straw, threshing and a substantial example of a thatched barn. [Page 330](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=346) discusses framed houses, shutters and stone footings. [Stocker with Everson, pp. 252–254](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=268) considers a continuous pitch over the north aisle of St Martin’s. The surviving evidence leaves the roof covering in September 1368 uncertain.

**R** The treatment of long straw draws on [Historic England’s conservation guidance](https://historicengland.org.uk/advice/technical-advice/buildings/thatching-advice) and the [thatcher’s explanation of preparing long straw](https://historicengland.org.uk/education/training-skills/training/webinars/recordings/webinar-on-conservation-of-traditional-thatch). Threshed straw can leave both ear and butt ends exposed. Handfuls of it can be laid over older work and repaired locally. The church tests split stone. [Historic England’s stone slate guidance, pp. 8 and 18](https://historicengland.org.uk/images-books/publications/stone-slate-roofing-technical-advice-note/stoneslate/#page=18) describes sorting by size and reducing course gauges up the slope. These craft comparisons guide the construction experiment. They cannot establish local medieval dimensions or prove which material covered this church.

**C** The pattern of wear, the number and placement of exposed ends, the particular repairs, mineral stains and fallen chips are original staging. The low earth at wall feet represents deposits against an uneven foundation. Each entrance has an interruption to preserve the swept ground beneath the doorway. No seasonal maintenance schedule, ownership or date of repair follows from these choices.

## Construction

[The shared outer coat](../../../tools/blender/holding_build_coat.py) follows the full-depth shells of the four West Row buildings, the hipped East Row house and the North Manor barn. The builder smooths short folds in the outer layer relative to the roof pitch. It keeps the undercoat and the cuts around smoke openings. Raised tufts follow the outer surface, avoiding those openings. At the eave, small bunches and individual stems emerge through the cut face. The stems change direction around the hip and part at the tips. The low ends are trimmed for clearance.

[The laid straw tile](../../../tools/blender/holding_straw.py) uses 768 × 1024 texels over 1.226 × 1.785 m. Culms bend, narrow and split. Groups 6–19 mm across retain a common direction as individual culms become too small to resolve. A height field supplies tangent normals. The pigment blends neighbouring fibres near the top of each group. The folded edge carries the grain and colour of the slope around the lip. The [transverse cut](../../../tools/blender/holding_craft_maps.py) uses 768 × 768 texels over 0.292 × 0.292 m for the rims and hollow centres of broken stems. These dimensions are modelling choices. Neither tile stores lighting.

The structural charts use physical metres. Where a narrow face stretches the grain by more than 6.5 times in one principal direction relative to the other, the [native exporter](../../../tools/blender/holding_charts.py) projects that face onto its broadest coordinate plane. The split preserves positions, normals and triangles. The [slate tile](../../../tools/blender/holding_build_maps.py) uses 384 × 384 texels over 0.575 × 0.575 m for short fractures along mineral layers.

[Stone slates](../../../tools/blender/holding_church_slate.py) have independently split outlines and four layers around the edge. The sizes are sorted into groups as they rise from the eaves. The upper end of each exposed plate seats into a continuous bed. The hidden depth is simplified. Individual concealed laps, pegs and bedding details remain unresolved. The tops of the masonry over the nave arcades end below the upper surface of the bed.

[Material at the wall foot](../../../tools/blender/holding_build_apron.py) follows the actual triangulated height at each clump centre. It covers roughly the inner 14 cm next to the exposed face. The contrasting earth and mineral chips are separate, low closed meshes. Their heights vary along the walls and the established walk barriers remain unchanged.

## Repeating the checks

Run the following in the repository root. These checks use BlenderCLI without a render or a scene export. The [straw check](../../../tools/blender/holding_straw_check.py) also runs with Python and NumPy alone. It measures pigment variation along and across the stems at the source size and one eighth of that size. It checks wrap continuity, nominal scale, roughness and the packed normals. [Projected filtering tests](roof-filter.md) use a separate scene export.

```powershell
$blender = 'D:\BlenderCLR\install\blender.exe'
& $blender tools/blender/holding_straw_check.py
& $blender tools/blender/holding_build_hip_check.py
& $blender tools/blender/holding_build_check.py
& $blender tools/blender/holding_roof_check.py
& $blender tools/blender/holding_east_check.py
& $blender tools/blender/holding_church_check.py
& $blender tools/blender/holding_manor_check.py
```

The [roof check](../../../tools/blender/holding_roof_check.py) can be restricted to `--part west` or `--part church`. The west pass checks each of the four buildings independently for closed geometry, positive volumes, contacts and native UV seams. The two church trials check the visible order of the gauges. The geometry of each individual plate must overlap a bedding surface at 0.32 mm tolerance per BVH. Across the two lines of arcades the first hit of each downward ray must be a slate or its bed. This catches exposed wall heads that a simple upward test for rain cover would miss.

| Church | Seated plates | Rays over arcades | Minimum absolute slate UV determinant |
|---|---:|---:|---:|
| Apse | 5,949 of 5,949 | 3,740 | 1.82 × 10⁻⁵ |
| Rebuilt | 6,812 of 6,812 | 3,740 | 1.92 × 10⁻⁵ |

The checks establish geometric contact and sampled clearance. They leave structural strength, water tightness and historical authenticity open. The native scene exporter is responsible for sidecar addresses. A further visual comparison requires the same route, frame, sky, solar position, camera exposure and reconstruction mode.
