#Requires -Version 7
<#
.SYNOPSIS
Fit a C++ Nobody head to an EnglandRPG resident and replay his walk in Vulkan.
.DESCRIPTION
Uses the headless replay of the live renderer. Each view starts with a camera cut
and keeps only the final accumulated PNG. Pass -Walk to record the whole
walk at 60 fps via ffmpeg. No window or input capture is used.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)] [string] $File,
    [Parameter(Mandatory)] [string] $Destination,
    [string] $Village = (Join-Path $PSScriptRoot '../out/holding/village.json'),
    [string] $Resident = (Join-Path $PSScriptRoot '../out/people/second/resident.json'),
    [string] $Engine = (Join-Path $PSScriptRoot '../target/release/englandrpg.exe'),
    [ValidateRange(1, 512)] [int] $Frames = 120,
    [ValidateRange(512, 3840)] [int] $Width = 2560,
    [ValidateRange(512, 2160)] [int] $Height = 1440,
    [ValidateSet('village','body','portrait','profile','back','stride')]
    [string[]] $Views = @('village','body','portrait','profile','stride'),
    [switch] $Validate,
    [switch] $Walk
)
$ErrorActionPreference = 'Stop'
$enginePath = (Resolve-Path -LiteralPath $Engine).Path
$character = (Resolve-Path -LiteralPath $File).Path
$site = (Resolve-Path -LiteralPath $Village).Path
$outfit = (Resolve-Path -LiteralPath $Resident).Path
$actor = Get-Content -LiteralPath $outfit -Raw | ConvertFrom-Json
if ($Walk) {
    $encoder = (Get-Command ffmpeg -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
    if ($Width % 2 -or $Height % 2) { throw 'Video dimensions must be even.' }
    $Views = @()
}
if (-not $actor.motion -or $actor.motion.steps.Count -lt 2) {
    throw "Expected a fitted resident with a walk in $outfit."
}
$plantings = [IO.Path]::ChangeExtension($site, 'plants.json')
if (-not (Test-Path -LiteralPath $plantings -PathType Leaf)) {
    throw "Missing prepared planting file $plantings"
}
if (-not $env:ENGLANDRPG_DLSS_DIR) {
    $env:ENGLANDRPG_DLSS_DIR = Join-Path (Split-Path (Split-Path $site)) 'dlss'
}
if (Test-Path -LiteralPath $Destination) {
    throw "Choose a new capture directory. $Destination already exists."
}
# Record which native mesh and shader build went into these frames.
$inputs = @($enginePath, $character, $outfit)
$skin = [IO.Path]::ChangeExtension($character, 'skin')
if (Test-Path -LiteralPath $skin -PathType Leaf) { $inputs += $skin }
$identity = Get-FileHash -LiteralPath $inputs -Algorithm SHA256
$output = (New-Item -ItemType Directory -Path $Destination).FullName
$route = Join-Path $output 'route.json'
$marks = [Collections.Generic.List[int]]::new()
$poses = [Collections.Generic.List[object]]::new()
if ($Walk) {
    $poses.AddRange([object[]]@(& (Join-Path $PSScriptRoot 'nobody-walk.ps1') -Actor $actor -Width $Width -Height $Height))
}
# Match the resident's own placement, stance, stature and foot contacts.
$facing = $actor.yaw * 180.0 / [Math]::PI
$c, $s = [Math]::Cos($actor.yaw), [Math]::Sin($actor.yaw)
$head = 1.612 + $actor.motion.stature
foreach ($name in $Views) {
    # Angle relative to him, range, camera height, aim height, vertical extent.
    $angle, $range, $elevation, $target, $extent = switch ($name) {
        'village'  {  5, 5.1, 1.52, 0.95, 3.25 }
        'body'     { -4, 3.7, 1.17, 0.87, 2.04 }
        'portrait' { 15, 0.90, ($head + 0.02), ($head - 0.01), 0.385 }
        'profile'  { -46, 1.12, ($head + 0.05), ($head - 0.07), 0.48 }
        'back'     { 175, 3.7, 1.22, 0.87, 2.04 }
        'stride'   { 40, 3.9, 1.23, 0.86, 2.18 }
    }
    $time = 0.315
    $feet = $actor.motion.stance
    if ($name -eq 'stride') {
        # The engine interpolates between the midpoints of successive
        # pairs of planted feet. At a landing it reaches that pair exactly.
        $step = [int][Math]::Floor($actor.motion.steps.Count * 0.5)
        $feet = $actor.motion.steps[($step - 1)..$step]
        $time = $feet[1].time
    }
    # Like people/stride.rs, earlier walks begin in the fitted stance.
    $dx, $dy, $dz = 0.0, 0.0, 0.0
    if ($feet) {
        $dx, $dy, $dz = 0..2 | ForEach-Object { ($feet[0].translation[$_] + $feet[1].translation[$_]) * 0.5 }
    }
    $x = $actor.origin[0] + $c*$dx - $s*$dy
    $y = $actor.origin[1] + $s*$dx + $c*$dy
    $z = $actor.origin[2] + $dz
    $yaw = ($facing + $angle) * [Math]::PI / 180.0
    $eye = @(($x + $range * [Math]::Sin($yaw)), ($y - $range * [Math]::Cos($yaw)), ($z + $elevation))
    $aim = @($x, $y, ($z + $target))
    $hfov = 360.0 / [Math]::PI * [Math]::Atan(0.5 * $extent * $Width / $Height / $range)
    for ($i = 0; $i -lt $Frames; $i++) {
        $poses.Add(@{eye=$eye; aim=$aim; fov=$hfov; cut=($i -eq 0); time=@{wind=$time}})
    }
    $marks.Add($poses.Count - 1)
}
ConvertTo-Json -InputObject $poses -Depth 6 -Compress | Set-Content -LiteralPath $route -Encoding utf8NoBOM
$options = @(
    $site, '--plantings', $plantings, '--leaf-normals', 'surface', '--micromap', 'auto',
    '--resident', $outfit, '--nobody', $character, '--depth', '8',
    '--route', $route, '--sequence', (Join-Path $output 'frames'),
    '--record', 'movie', '--temporal', '--warmup', '12', '--width', $Width, '--height', $Height,
    '--nee', '2', '--bounce-nee', '1', '--coverage', '4', '--filmic', '--exposure', '0.95',
    '--dlss', 'quality', '--dlss-model', 'm', '--ray-reconstruction', 'off', '--dlss-nr', 'off'
)
if (-not $Walk) { $options += @('--keyframes', ($marks -join ',')) }
if ($Validate) { $options += '--validate' }
# The engine links the Windows GUI subsystem. A pipeline keeps PowerShell
# attached until its headless replay has finished writing the report.
& $enginePath @options | Out-Host
if ($LASTEXITCODE) { throw "EnglandRPG exited with code $LASTEXITCODE" }
$report = Get-Content -LiteralPath (Join-Path $output 'frames/report.json') -Raw | ConvertFrom-Json -AsHashtable
$parts = @($report.parts | Where-Object { $_ -like 'Nobody | *' })
if (-not $parts.Count) { throw 'The scene contains no Nobody geometry.' }
$layers = @($report.parts | Where-Object { $_ -like 'Resident | *' })
if (-not $layers.Count) { throw 'The scene contains no resident geometry.' }
$captures = [ordered]@{}
if ($Walk) {
    $source = Join-Path $output 'frames/preview.rgba'
    $name = Join-Path $output 'walk.mp4'
    $bytes = [long]$Width * $Height * 4 * $poses.Count
    if ((Get-Item -LiteralPath $source).Length -ne $bytes) { throw 'Incomplete walk replay' }
    $encode = @('-nostdin','-v','error','-n','-f','rawvideo','-pix_fmt','rgba','-framerate','60',
        '-video_size', "${Width}x${Height}", '-i', $source, '-an',
        '-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
        '-c:v','libx264','-preset','fast','-crf','15','-colorspace','bt709','-color_primaries','bt709',
        '-color_trc','bt709','-movflags','+faststart',$name)
    & $encoder @encode
    if ($LASTEXITCODE) { throw "ffmpeg failed with exit code $LASTEXITCODE" }
    $captures.walk = @{frames=$poses.Count; fps=60; sha256=(Get-FileHash -LiteralPath $name).Hash}
    Write-Output $name
}
for ($i = 0; $i -lt $Views.Count; $i++) {
    $original = Join-Path $output ('frames/{0:d5}.png' -f $marks[$i])
    $name = Join-Path $output ($Views[$i] + '.png')
    Copy-Item -LiteralPath $original -Destination $name
    $captures[$Views[$i]] = @{frame=$marks[$i]; sha256=(Get-FileHash -LiteralPath $name).Hash}
    Write-Output $name
}
$manifest = [ordered]@{
    source = $identity
    scene = $site
    resident = $outfit
    outfit = @($actor.items | ForEach-Object { $_.asset })
    position = $actor.origin
    yawDegrees = $facing
    device = $report.device
    output = @($report.width,$report.height)
    render = $report.render_size
    reconstruction = $report.reconstruction
    temporalFramesPerShot = if ($Walk) { $null } else { $Frames }
    parts = $parts
    residentParts = $layers
    shots = $captures
}
ConvertTo-Json -InputObject $manifest -Depth 6 | Set-Content -LiteralPath (Join-Path $output 'capture.json') -Encoding utf8NoBOM
