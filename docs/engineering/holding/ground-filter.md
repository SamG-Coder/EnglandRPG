# Sampling soil and turf at walking height

The [terrain](ground.md) repeats each 2,048² material over 6.144 m. At 3 mm per texel, even a narrow strip of distant hillside can move hundreds of source texels under a single camera pixel. The test below measures how much the sampled material changes after a small shift.

## Layout

The [loader helper](../../../src/scene/ground_mips.rs) keeps the two original V01 records intact. It appends nine pairs to a separate table, from 256² down to 1². At each size the soil record precedes the turf record. Each has two size words followed by three RGBA8 planes for albedo, tangent normals and ORM. The combined word address of the first pair is rounded up to a multiple of 16. The rest are contiguous. The tail costs 524,322 words (2,097,288 bytes) plus up to 15 words of initial padding. The 128 Miword limit covers source, table prefix, padding and tail together.

Each 256² texel starts with an 8 × 8 block of the source. Each coarser level combines sums before quantization. RGB is averaged in linear light and re-encoded as sRGB. The normal is the normalized sum of signed tangent components, with +Z for exact cancellation. Normal alpha and the four ORM channels use arithmetic means. Both source records must be complete, 2,048² and opaque.

## Reproduce the source test

Run the [NumPy diagnostic](../../../tools/check_ground_filter.py) with a village export and its sibling `.bin` and `.maps` files.

```powershell
python -B tools/check_ground_filter.py out/holding_world/village25.json
```

The optional `--tail FILE` checks every word of a little-endian Rust dump starting at the first filtered size word and ending at the 1² turf ORM word. Exclude the original data, table prefix and alignment padding. The same 524,322-word Rust payload matched the independently calculated reference for village24, village25 and village26. The probe also checks each pair against the integer offset formula used in the [ground shader](../../../shaders/ground.glsl). The Rust unit tests also cover truncated pairs, nonopaque albedo, channel arithmetic, corner order, limits and prefix preservation.

## Village25 probe

The CPU projects the nearest terrain at pixel centres in five 1600 × 900 view regions. It differentiates the perspective-correct UV interpolation on the hit triangle. The two singular values of that derivative give the long and short spans in texels per pixel. The Jacobian trial selects the short span. The cheaper scalar estimate divides forward depth by the product of 0.003 m and focal length in pixels. Both trials interpolate adjacent levels at `clamp(log2(span), 3, 11)`, fading from the original samples with `smoothstep(5, 12, span)`.

The second reading shifts UV by one quarter of the horizontal pixel derivative. The face, derivative, soil and grass blend, and broad tint stay fixed. Each method column gives the RMS change in linear luminance as a percentage of the local tinted material mean, then the median change in tangent normal direction in degrees. Depth and spans are medians.

| Region | Pixels | Depth m | Short / long | Scalar span | Original % / ° | Jacobian % / ° | Scalar % / ° |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Distant ridge | 15,300 | 587.7 | 172.7 / 2354.4 | 177.9 | 23.60 / 13.27 | 1.17 / 0.06 | 1.11 / 0.06 |
| Manor grass | 35,728 | 51.7 | 15.2 / 467.2 | 15.7 | 25.51 / 16.46 | 5.37 / 0.63 | 4.48 / 0.57 |
| Eastern slope | 8,190 | 545.6 | 123.3 / 2759.6 | 136.6 | 23.57 / 13.44 | 1.49 / 0.07 | 1.34 / 0.06 |
| E1 approach | 11,371 | 9.9 | 2.8 / 23.4 | 3.2 | 9.48 / 5.41 | 9.48 / 5.41 | 9.48 / 5.41 |
| Yard gate | 68,250 | 4.9 | 1.7 / 5.5 | 1.7 | 4.62 / 2.67 | 4.62 / 2.67 | 4.62 / 2.67 |

Both filters leave these two nearby regions unchanged and substantially reduce sensitivity on the farther slopes. A larger span can also erase detail. The scalar estimate tends to select larger spans in these samples. The Jacobian accounts for local UV warping, but both filters still use square mip texels. Neither fully integrates the long axis of a grazing footprint.

A second CPU calculation reconstructs the shader’s float32 projection using world-space triangle edges. On village26 the maximum relative difference from the independent, double-precision UV derivative was 4.32 × 10⁻⁷ over 138,839 hits. Both calculations made the same choice at the five-texel threshold for every hit. The diagnostic rejects a maximum relative error above 10⁻⁵.

This isolates source sampling. It omits foreground occlusion, vegetation, illumination, roughness response, secondary rays and temporal reconstruction. The figures cannot establish frame cost, retention of visible detail or stability during a walk. Check those with matched native captures.

## Live renderer check

The packer consumes its temporary sward marker while assigning materials. The native loader detects the paired maps from the validated static Ground parts and their actual UV records. This avoids a silent fallback to unfiltered samples after export. The ground lookup uses the projected short axis at **display** resolution to retain near detail with DLSS 4.5 Quality. It applies to direct camera hits. Secondary rays and the offline numerical reference continue to use the original maps.

Set `ENGLANDRPG_SITE` to the prepared village JSON and run `cargo test --release --locked check_village_daylight -- --ignored --nocapture` with the NVIDIA runtime and Vulkan validation installed. The test verifies the GPU table address and reads back the hit tags, normals, range and diffuse pigment of actual primary rays. Its control disables the extra table inside the test. No player setting changes the reconstruction mode.

For the village26 export on an RTX 5080, the padded upload cost 2,097,344 bytes. At 960 × 540 display resolution with a 640 × 360 ray grid, all 225,083 ground hits within 4 m at the yard retained exactly the same diffuse colour and guide normals. Facing the opposite ridge from (−58, 145, 6.17), a rotation of a quarter display pixel at image centre gave 12,658 common ground samples beyond 200 m. RMS luminance change fell from 27.101% to 1.686% of the original mean. These are **material readings before lighting, filtering of path noise and reconstruction**. Occluders and changes of visible terrain are included. The paired full renders also show the cultivation strips surviving on the distant slope.

The daylight test also reads the full sky hemisphere while the camera moves. The time-sliced sky after eight 60 Hz steps differed from a fresh full calculation at the same pose by 0.2987% relative radiance L2 over solid angle. Projected cloud shadows matched exactly.
