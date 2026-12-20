# EnglandRPG in pictures

[Overview](../../README.md) · [Build and controls](../running.md) · [Graphics settings](../running.md#graphics) · [Camera settings](#camera-settings)

These eleven screenshots come directly from the [village](../engineering/holding/README.md) and the [lighting studio](../engineering/studio.md). Select an image to see it at its original output resolution. **Tested only on an NVIDIA GeForce RTX 5080** with **DLSS 4.5 Super Resolution in Quality mode**. The [graphics guide](../running.md#graphics) shows the settings in the game.

## West Row

[![Looking through the open gate towards the thatched houses on West Row](west-row.webp)](west-row.webp)

The open yard gate marks the start of the walk. Inside, daylight reaches past the hearth to the foot of the wall. At the board, the window is reflected in the glaze of the [jug](../history/jug.md).

| The hearth | At the board |
|:---:|:---:|
| [![Sunlight crossing the floor beside the open hearth](hearth.webp)](hearth.webp) | [![A glazed jug, a bowl of apples and a knife on the board below a window](board.webp)](board.webp) |

## Weather and the eastern fields

| A downpour at the gate | Looking east from the lane |
|:---:|:---:|
| [![Rain falling on the thatch and wet wheel ruts at the gate](west-row-rain.webp)](west-row-rain.webp) | [![A thatched house and tiled oven shelter below the harvested fields](east-bank.webp)](east-bank.webp) |

Compare the wet tracks with the dry lane in the opening view. In **Esc → Scene controls → Weather**, choose **Downpour** for the rain shown here. The [eastern bank study](../engineering/holding/landscape.md) explains how the terrain survey and the evidence for cultivation informed the view across the valley.

## Down to St Martin’s

[![The lane and church seen from the slope above the valley](church-road.webp)](church-road.webp)

Follow the wheel tracks past the gardens. The lane curves across the slope and the church comes into view. Compare the light on the south porch with the light that reaches the columns inside.

| Churchyard | In the nave |
|:---:|:---:|
| [![St Martin’s from the churchyard](st-martins.webp)](st-martins.webp) | [![Looking past a column towards the chancel screen](nave.webp)](nave.webp) |

## Water and timber

| At the pond | Barn roof |
|:---:|:---:|
| [![Reeds and moving water along the pond edge](pond.webp)](pond.webp) | [![Looking up into the timber roof of the North Manor barn](barn.webp)](barn.webp) |

At the pond, look down until the trees leave the frame. Their reflections remain on the water. Back uphill, look along the row of trusses towards the open end of the barn.

## Lighting studio

[![The lighting studio with the comparison shelf, glazed jug, cloth and fireplace](lighting-studio.webp)](lighting-studio.webp)

The four spheres have the same base colour and different roughness. Watch the highlights broaden from left to right. The warm key light, cool fill and fire have independent switches. [Try the experiments](../running.md#lighting-studio).

## Camera settings

The [capture build](https://github.com/SamG-Coder/EnglandRPG/tree/e05e0da80a478d9ac4eb2fa57a7dc12ee2ee9c6c) ran on Windows x64 with NVIDIA driver 616.64 and the signed [Super Resolution runtime](../running.md#nvidia-dlss) 310.9.1.0. The renderer requested **Quality** and **Preset M**, used the filmic curve and kept Ray Reconstruction and Neural Rendering off.

Each shot starts with a camera cut. The temporal recorder then holds the camera and scene time fixed, saving only the last frame. The only processing after capture was converting the PNGs to WebP at the original dimensions. For movement and rapid light changes, see the [recorded walks](../engineering/holding/walk-review.md) and [studio tests](../engineering/studio.md).

| View | Output | Horizontal field of view | Exposure | Frames |
|---|---:|---:|---:|---:|
| [west-row](west-row.webp) | 3200 × 1504 | 75° | 0.95 | 120 |
| [west-row-rain](west-row-rain.webp) | 2560 × 1440 | 70° | 0.95 | 144 |
| [east-bank](east-bank.webp) | 2560 × 1440 | 91° | 0.95 | 144 |
| [church-road](church-road.webp) | 2560 × 1600 | 49° | 0.95 | 144 |
| [hearth](hearth.webp) | 2560 × 1600 | 78° | 2.24 | 150 |
| [board](board.webp) | 2560 × 1600 | 65° | 2.24 | 150 |
| [st-martins](st-martins.webp) | 2560 × 1600 | 67° | 0.95 | 144 |
| [nave](nave.webp) | 2560 × 1600 | 79° | 2.24 | 150 |
| [pond](pond.webp) | 2560 × 1600 | 81° | 0.95 | 144 |
| [barn](barn.webp) | 2560 × 1600 | 77° | 2.24 | 150 |
| [lighting-studio](lighting-studio.webp) | 2560 × 1152 | 78° | 2.52 | 136 |

### Reproduce a shot

The [camera file](cameras.json) includes eye and target coordinates in metres, field of view, exposure, scene time and weather overrides. [Prepare](../running.md#first-build) the Village or Studio, then run this in PowerShell 7 from the repository root. Set `$view` to any name in the table. Use the camera file in this gallery with the capture build linked above. Engine changes and driver overrides can affect individual pixels.

~~~powershell
$view = 'west-row'
$shots = Get-Content -LiteralPath docs/images/cameras.json -Raw | ConvertFrom-Json
$shot = $shots.$view
if (-not $shot) { throw "Unknown gallery view $view" }
$dir = New-Item -ItemType Directory -Path ("out/gallery-" + [guid]::NewGuid())
$route = Join-Path $dir.FullName 'route.json'
$steps = for ($i = 0; $i -lt $shot.frames; $i++) {
    $pose = $shot.camera.PSObject.Copy()
    $pose.cut = ($i -eq 0)
    $pose
}
ConvertTo-Json -InputObject $steps -Depth 5 -Compress | Set-Content -LiteralPath $route -Encoding utf8NoBOM
$scene = if ($shot.studio) {
    'out/studio/room.json', '--depth', '10'
} else {
    'out/holding/village.json', '--plantings', 'out/holding/village.plants.json',
    '--leaf-normals', 'surface', '--micromap', 'auto', '--depth', '8'
}
$options = @(
    '--route', $route, '--sequence', (Join-Path $dir.FullName 'frames'),
    '--record', 'movie', '--temporal', '--warmup', 12, '--keyframes', ($shot.frames - 1),
    '--width', $shot.width, '--height', $shot.height, '--exposure', $shot.exposure,
    '--nee', 2, '--bounce-nee', 1, '--coverage', 4, '--filmic',
    '--dlss', 'quality', '--dlss-model', 'm', '--ray-reconstruction', 'off', '--dlss-nr', 'off'
)
& .\out\EnglandRPG.exe @scene @options
if ($LASTEXITCODE) { throw "Capture failed for $view" }
Get-ChildItem -LiteralPath (Join-Path $dir.FullName 'frames') -Filter '*.png' |
    Select-Object -ExpandProperty FullName
~~~
