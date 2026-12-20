# EnglandRPG in pictures

[Overview](../../README.md) · [Build and controls](../running.md) · [Camera settings](#camera-settings)

These nine frames come from the same native renderer used for the [village](../engineering/holding/README.md) and the [lighting studio](../engineering/studio.md). Select any image to see it at its original output resolution. The scenes are work in progress.

## West Row

[![Looking through the open gate towards the thatched houses on West Row](west-row.webp)](west-row.webp)

The open yard gate marks the start of the walk. Inside, daylight reaches past the hearth to the foot of the wall. At the board, the window is reflected in the glaze of the [jug](../history/jug.md).

| The hearth | At the board |
|:---:|:---:|
| [![Sunlight crossing the floor beside the open hearth](hearth.webp)](hearth.webp) | [![A glazed jug, a bowl of apples and a knife on the board below a window](board.webp)](board.webp) |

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

All views used the temporal movie recorder with DLSS 4.5 Quality and the filmic curve on a GeForce RTX 5080. Each camera starts with a cut, then holds still for the number of frames shown. These stills show the image after the camera settles. For moving views and rapid lighting changes see [recorded walks](../engineering/holding/walk-review.md) and [studio tests](../engineering/studio.md).

The cover is 3200 × 1504, the studio is 2560 × 1152 and the other frames are 2560 × 1600. The renderer wrote PNGs. The WebP files retain the dimensions and framing. No image synthesis or retouching was used.

| View | Field of view | Exposure | Frames |
|---|---:|---:|---:|
| [west-row](west-row.webp) | 75° | 0.95 | 120 |
| [church-road](church-road.webp) | 49° | 0.95 | 144 |
| [hearth](hearth.webp) | 78° | 2.24 | 150 |
| [board](board.webp) | 65° | 2.24 | 150 |
| [st-martins](st-martins.webp) | 67° | 0.95 | 144 |
| [nave](nave.webp) | 79° | 2.24 | 150 |
| [pond](pond.webp) | 81° | 0.95 | 144 |
| [barn](barn.webp) | 77° | 2.24 | 150 |
| [lighting-studio](lighting-studio.webp) | 78° | 2.52 | 136 |

The [camera file](cameras.json) includes eye and target coordinates in metres, horizontal field of view and animation times. To revisit one composition, [prepare](../running.md#first-build) the corresponding scene, then run this PowerShell example from the repository root. It creates a new output directory for each run. Set `$view` to any name in the table. Changes to the build, frame sequence and driver can change individual pixels.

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
    '--nee', 2, '--bounce-nee', 1, '--coverage', 4, '--filmic', '--dlss', 'quality'
)
& .\out\EnglandRPG.exe @scene @options
~~~
