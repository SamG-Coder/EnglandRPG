# Prepare the game locally. BlenderCLI runs each Python entry point directly.
[CmdletBinding()]
param(
    [string] $Blender = 'D:\BlenderCLR\install\blender.exe',
    [string] $TreeGen = 'D:\TreeGen',
    [string] $DlssSdk = $env:DLSS_SDK,
    [string] $DlssRuntime,
    [ValidateSet('All','Village','Studio','Studies','Engine')]
    [string] $BuildSet = 'All',
    [switch] $Offline,
    [switch] $Review
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).ProviderPath
$originalSdk = $env:DLSS_SDK
$originalThreads = $env:OPENBLAS_NUM_THREADS

function Get-OutputFolder([string] $parent, [string] $name) {
    $path = Join-Path $parent $name
    if (-not (Test-Path -LiteralPath $path)) {
        New-Item -ItemType Directory -Path $path | Out-Null
    }
    $item = Get-Item -LiteralPath $path
    if (-not $item.PSIsContainer -or $item.LinkType -or $item.FullName -ne $path) {
        throw "Expected a local build folder at $path"
    }
    $item.FullName
}

function Confirm-GameClosed([string] $destination) {
    $current = Get-Process -Name EnglandRPG -ErrorAction SilentlyContinue
    foreach ($game in $current) {
        if (-not $game.Path -or $game.Path -eq $destination) {
            throw 'This copy of EnglandRPG is running. Close it before replacing its files or use -Review.'
        }
    }
}

function Install-SceneOutput([string] $folder, [string] $name, [string] $destination, [string] $asName = $name) {
    $source = Get-Item -LiteralPath (Join-Path $folder $name)
    $target = Join-Path $destination $asName
    if ($asName -ne [IO.Path]::GetFileName($asName) -or $source.PSIsContainer -or
        $source.LinkType -or $source.DirectoryName -ne $folder -or
        $source.Length -eq 0 -or $source.Name -ne $name -or
        ((Test-Path -LiteralPath $target) -and (Get-Item -LiteralPath $target).LinkType)) {
        throw "Unexpected game output $name"
    }
    # The validated staging set and game live on the same volume. Avoid a
    # second, permanent copy of the large geometry and surface buffers.
    Move-Item -LiteralPath $source.FullName -Destination $target -Force
}

Push-Location -LiteralPath $root
try {
    $out = Get-OutputFolder $root 'out'
    if ($Review) { $out = Get-OutputFolder $out 'review' }
    $exe = Join-Path $out 'EnglandRPG.exe'
    Confirm-GameClosed $exe
    if (-not $DlssSdk) {
        throw 'DLSS 4.5 Quality is required for play. Supply -DlssSdk or set DLSS_SDK to the NVIDIA NGX SDK root.'
    }
    $env:DLSS_SDK = (Resolve-Path -LiteralPath $DlssSdk).ProviderPath
    if (-not $DlssRuntime) {
        $DlssRuntime = Join-Path $out 'dlss/nvngx_dlss.dll'
        if (-not (Test-Path -LiteralPath $DlssRuntime -PathType Leaf)) {
            $DlssRuntime = Join-Path $env:DLSS_SDK 'lib/Windows_x86_64/rel/nvngx_dlss.dll'
        }
    }
    if ($DlssRuntime) {
        $runtime = Get-Item -LiteralPath $DlssRuntime
        if ($runtime.PSIsContainer -or $runtime.Name -ne 'nvngx_dlss.dll') {
            throw 'Pass the path to the NVIDIA Super Resolution runtime nvngx_dlss.dll.'
        }
        $sig = Get-AuthenticodeSignature -LiteralPath $runtime.FullName
        if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch '(^|, )O=NVIDIA Corporation(,|$)') {
            throw 'Expected a valid NVIDIA Corporation Authenticode signature on nvngx_dlss.dll.'
        }
        if ([version]$runtime.VersionInfo.FileVersionRaw -lt [version]'310.5.0.0') {
            throw 'DLSS 4.5 needs an NGX runtime with Model M. The tested release is 310.9.1.'
        }
        $runtimeHash = (Get-FileHash -LiteralPath $runtime.FullName).Hash
    }
    $options = @('build','--release','--locked')
    if ($Offline) { $options += '--offline' }
    cargo @options
    if ($LASTEXITCODE) { throw 'Cargo build failed' }
    $build = if ($env:CARGO_TARGET_DIR) { $env:CARGO_TARGET_DIR } else { 'target' }
    $env:OPENBLAS_NUM_THREADS = '1'
    if ($BuildSet -in 'All','Studies') {
        $studies = Get-OutputFolder $out 'studies'
        & $Blender tools/blender/jug.py $studies --tag J01 --turn -27
        if ($LASTEXITCODE) { throw 'Jug export failed' }
        $grain = Get-OutputFolder $out 'grain'
        & $Blender tools/blender/grain.py $grain
        if ($LASTEXITCODE) { throw 'Opening material export failed' }
        & $Blender tools/blender/grain_check.py $grain
        if ($LASTEXITCODE) { throw 'Packed opening material verification failed' }
        $seated = Get-OutputFolder $out 'seated'
        & $Blender tools/blender/grain.py $seated --seat-fruit --cpu
        if ($LASTEXITCODE) { throw 'Seated fruit export failed' }
        & $Blender tools/blender/grain_check.py $seated --seat-fruit
        if ($LASTEXITCODE) { throw 'Seated fruit verification failed' }
    }
    if ($BuildSet -in 'All','Studio') {
        $stage = Get-OutputFolder $out 'preparing-studio'
        & $Blender tools/studio/room.py $stage
        if ($LASTEXITCODE) { throw 'Lighting studio export failed' }
        & $Blender tools/studio/verify_room.py (Join-Path $stage 'room.json') --full
        if ($LASTEXITCODE) { throw 'Studio camera, light or shutter check failed' }
        Confirm-GameClosed $exe
        $studio = Get-OutputFolder $out 'studio'
        foreach ($ext in 'blend','bin','maps','json') {
            Install-SceneOutput $stage ("room.$ext") $studio
        }
    }
    if ($BuildSet -in 'All','Village') {
        $staging = Get-OutputFolder $out 'preparing'
        $treeStage = Get-OutputFolder $staging 'trees'
        node tools/holding_trees.mjs $TreeGen $staging
        if ($LASTEXITCODE) { throw 'TreeGen export failed' }
        & $Blender tools/blender/holding.py $staging --tag village
        if ($LASTEXITCODE) { throw 'Village export failed' }
        & $Blender tools/check_holding.py (Join-Path $staging 'village.json') --report (Join-Path $staging 'village.audit.json')
        if ($LASTEXITCODE) { throw 'Village mesh or chart verification failed' }
        $audit = Get-Content -LiteralPath (Join-Path $staging 'village.audit.json') -Raw | ConvertFrom-Json
        if ($audit.failures.Count -ne 0 -or $audit.groups -lt 1 -or $audit.trees -lt 1) {
            throw 'Missing or invalid assets in the village audit'
        }
        & $Blender tools/blender/holding_flora_check.py --scene (Join-Path $staging 'village.json')
        if ($LASTEXITCODE) { throw 'Grassland placement or ground contact failed' }
        & $Blender tools/blender/holding_dale_check.py --scene (Join-Path $staging 'village.json') --match
        if ($LASTEXITCODE) { throw 'Dale tree placement or ground contact failed' }
        $forest = Get-OutputFolder $staging 'plantings'
        & $Blender tools/holding_forest.py $staging --output $forest
        if ($LASTEXITCODE) { throw 'Woodland export failed' }
        & $Blender tools/check_holding_forest.py $staging --scene (Join-Path $staging 'village.json') --draws $forest
        if ($LASTEXITCODE) { throw 'Tree placement or terrain verification failed' }
        Confirm-GameClosed $exe
        $holding = Get-OutputFolder $out 'holding'
        $trees = Get-OutputFolder $holding 'trees'
        $species = Get-Content -LiteralPath (Join-Path $treeStage 'species.json') -Raw | ConvertFrom-Json
        $flora = Get-Content -LiteralPath (Join-Path $treeStage 'flora.json') -Raw | ConvertFrom-Json
        foreach ($plant in ($species.plants + $flora.plants)) {
            if ($plant.id -notmatch '^[a-z0-9-]+$') { throw 'Invalid plant name' }
            Install-SceneOutput $treeStage ($plant.id+'.treegen') $trees
        }
        foreach ($name in 'TreeGen-LICENSE.txt','species.json','flora.json') {
            Install-SceneOutput $treeStage $name $trees
        }
        Install-SceneOutput $forest 'forest15000.json' $holding 'village.plants.json'
        foreach ($ext in 'bin','maps','land','surfaces.json','audit.json','json') {
            Install-SceneOutput $staging ("village.$ext") $holding
        }
    }
    if ($DlssRuntime) {
        $dll = Join-Path (Get-OutputFolder $out 'dlss') 'nvngx_dlss.dll'
        if ($dll -ne $runtime.FullName) {
            if ((Test-Path -LiteralPath $dll) -and (Get-Item -LiteralPath $dll).LinkType) {
                throw "Unexpected link at $dll"
            }
            Copy-Item -LiteralPath $runtime.FullName -Destination $dll
        }
        if ((Get-FileHash -LiteralPath $dll).Hash -ne $runtimeHash) { throw 'NGX copy mismatch' }
        Write-Output "Super Resolution runtime SHA-256 $runtimeHash"
    }
    if ((Test-Path -LiteralPath $exe) -and (Get-Item -LiteralPath $exe).LinkType) {
        throw "Unexpected link at $exe"
    }
    Copy-Item -LiteralPath (Join-Path $build 'release\englandrpg.exe') -Destination $exe
    Write-Output "Prepared $exe"
    if (Test-Path -LiteralPath (Join-Path $out 'studio\room.json')) {
        Write-Output 'Run Studio.cmd from the project folder to experiment with motion and lighting.'
    }
    if (Test-Path -LiteralPath (Join-Path $out 'holding\village.json')) {
        Write-Output 'Run the executable to walk the village. Esc opens the menu and display settings.'
    }
} finally {
    $env:DLSS_SDK = $originalSdk
    $env:OPENBLAS_NUM_THREADS = $originalThreads
    Pop-Location
}
