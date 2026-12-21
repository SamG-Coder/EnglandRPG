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
    [switch] $Review,
    [string] $StreamlineSdk = $env:STREAMLINE_SDK
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).ProviderPath
$originalSdk = $env:DLSS_SDK
$originalStreamline = $env:STREAMLINE_SDK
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

. (Join-Path $PSScriptRoot 'prepare_files.ps1')
$files = [Collections.Generic.List[object]]::new()
$lock = $null

Push-Location -LiteralPath $root
try {
    $out = Get-OutputFolder $root 'out'
    if ($Review) { $out = Get-OutputFolder $out 'review' }
    # Two parallel builds must not write to the same staging directories.
    $lock = [IO.FileStream]::new((Join-Path $out '.prepare.lock'), [IO.FileMode]::CreateNew,
        [IO.FileAccess]::Write, [IO.FileShare]::None, 1, [IO.FileOptions]::DeleteOnClose)
    $exe = Join-Path $out 'EnglandRPG.exe'
    Confirm-GameClosed $exe
    # Keep Reflex and Frame Generation on ordinary rebuilds when the tested
    # SDK has been extracted locally. An explicit path or opt-out wins.
    if (-not $StreamlineSdk -and -not $PSBoundParameters.ContainsKey('StreamlineSdk')) {
        $localSdk = Join-Path $root 'out/sdk/streamline-2.14.16'
        if (Test-Path -LiteralPath (Join-Path $localSdk 'include/sl.h') -PathType Leaf) {
            $StreamlineSdk = $localSdk
        }
    }
    if ($StreamlineSdk) {
        $env:STREAMLINE_SDK = (Resolve-Path -LiteralPath $StreamlineSdk).ProviderPath
        Write-Output "Building Reflex and Frame Generation with $env:STREAMLINE_SDK"
        if (-not $DlssSdk) { $DlssSdk = Join-Path $env:STREAMLINE_SDK 'external/ngx-sdk' }
        $sdkBin = Join-Path $env:STREAMLINE_SDK 'bin/x64'
        $plugins = Get-OutputFolder $out 'streamline'
        foreach ($name in 'sl.interposer.dll','sl.common.dll','sl.pcl.dll','sl.reflex.dll',
                         'sl.dlss_g.dll','nvngx_dlssg.dll','NvLowLatencyVk.dll') {
            $source = Get-Item -LiteralPath (Join-Path $sdkBin $name)
            $hash = (Get-FileHash -LiteralPath $source.FullName).Hash
            $sig = Get-AuthenticodeSignature -LiteralPath $source.FullName
            if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch '(^|, )O=NVIDIA Corporation(,|$)') {
                throw "Expected a valid NVIDIA Corporation Authenticode signature on $name."
            }
            if ($name -like 'sl.*' -and [version]$source.VersionInfo.FileVersionRaw -lt [version]'2.14.16.0') {
                throw 'Use Streamline 2.14.16 or newer for the Vulkan presentation backend.'
            }
            $files.Add((New-BuildOutput $sdkBin $name $plugins -Copy -ExpectedHash $hash))
        }
    } else {
        $env:STREAMLINE_SDK = $null
    }
    if (-not $DlssSdk) {
        throw 'DLSS 4.5 Quality is required for play. Supply -DlssSdk or set DLSS_SDK to the NVIDIA NGX SDK root.'
    }
    $env:DLSS_SDK = (Resolve-Path -LiteralPath $DlssSdk).ProviderPath
    if (-not $DlssRuntime) {
        $DlssRuntime = Join-Path $out 'dlss/nvngx_dlss.dll'
        if (-not (Test-Path -LiteralPath $DlssRuntime -PathType Leaf)) {
            $DlssRuntime = if ($StreamlineSdk) {
                Join-Path $sdkBin 'nvngx_dlss.dll'
            } else {
                Join-Path $env:DLSS_SDK 'lib/Windows_x86_64/rel/nvngx_dlss.dll'
            }
        }
    }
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
    $options = @('build','--release','--locked')
    if ($Offline) { $options += '--offline' }
    cargo @options
    if ($LASTEXITCODE) { throw 'Cargo build failed' }
    $build = if ($env:CARGO_TARGET_DIR) { $env:CARGO_TARGET_DIR } else { 'target' }
    $env:OPENBLAS_NUM_THREADS = '1'
    if ($BuildSet -in 'All','Studies') {
        $stage = Get-OutputFolder $out 'preparing-studies'
        $studies = Get-OutputFolder $stage 'studies'
        & $Blender tools/blender/jug.py $studies --tag J01 --turn -27
        if ($LASTEXITCODE) { throw 'Jug export failed' }
        $grain = Get-OutputFolder $stage 'grain'
        & $Blender tools/blender/grain.py $grain
        if ($LASTEXITCODE) { throw 'Opening material export failed' }
        & $Blender tools/blender/grain_check.py $grain
        if ($LASTEXITCODE) { throw 'Packed opening material verification failed' }
        $seated = Get-OutputFolder $stage 'seated'
        & $Blender tools/blender/grain.py $seated --seat-fruit --cpu
        if ($LASTEXITCODE) { throw 'Seated fruit export failed' }
        & $Blender tools/blender/grain_check.py $seated --seat-fruit
        if ($LASTEXITCODE) { throw 'Seated fruit verification failed' }
        $jug = Get-OutputFolder $out 'studies'
        foreach ($ext in 'blend','bin','json') {
            $files.Add((New-BuildOutput $studies "J01.$ext" $jug))
        }
        foreach ($name in 'grain','seated') {
            $source = Join-Path $stage $name
            $destination = Get-OutputFolder $out $name
            foreach ($asset in 'grain.blend','grain.bin','grain.maps','materials.json','grain.json') {
                $files.Add((New-BuildOutput $source $asset $destination))
            }
        }
    }
    if ($BuildSet -in 'All','Studio') {
        $stage = Get-OutputFolder $out 'preparing-studio'
        & $Blender tools/studio/room.py $stage
        if ($LASTEXITCODE) { throw 'Lighting studio export failed' }
        & $Blender tools/studio/verify_room.py (Join-Path $stage 'room.json') --full
        if ($LASTEXITCODE) { throw 'Studio camera, light or shutter check failed' }
        $studio = Get-OutputFolder $out 'studio'
        foreach ($ext in 'blend','bin','maps','json') {
            $files.Add((New-BuildOutput $stage ("room.$ext") $studio))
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
        $holding = Get-OutputFolder $out 'holding'
        $trees = Get-OutputFolder $holding 'trees'
        $species = Get-Content -LiteralPath (Join-Path $treeStage 'species.json') -Raw | ConvertFrom-Json
        $flora = Get-Content -LiteralPath (Join-Path $treeStage 'flora.json') -Raw | ConvertFrom-Json
        foreach ($plant in ($species.plants + $flora.plants)) {
            if ($plant.id -notmatch '^[a-z0-9-]+$') { throw 'Invalid plant name' }
            $files.Add((New-BuildOutput $treeStage ($plant.id+'.treegen') $trees))
        }
        foreach ($name in 'TreeGen-LICENSE.txt','species.json','flora.json') {
            $files.Add((New-BuildOutput $treeStage $name $trees))
        }
        $files.Add((New-BuildOutput $forest 'forest15000.json' $holding 'village.plants.json'))
        foreach ($ext in 'bin','maps','land','surfaces.json','audit.json','json') {
            $files.Add((New-BuildOutput $staging ("village.$ext") $holding))
        }
    }
    $dllDir = Get-OutputFolder $out 'dlss'
    if ((Join-Path $dllDir 'nvngx_dlss.dll') -ne $runtime.FullName) {
        $files.Add((New-BuildOutput $runtime.DirectoryName $runtime.Name $dllDir -Copy -ExpectedHash $runtimeHash))
    } elseif ((Get-FileHash -LiteralPath $runtime.FullName).Hash -ne $runtimeHash) {
        throw 'NGX runtime changed during preparation'
    }
    $release = Join-Path $build 'release'
    if ($StreamlineSdk) {
        $guard = Get-OutputFolder $out 'fg-sync'
        foreach ($name in 'er_generation_sync.dll','er_generation_sync.json') {
            $files.Add((New-BuildOutput (Join-Path $release 'fg-sync') $name $guard -Copy))
        }
    }
    $files.Add((New-BuildOutput $release 'englandrpg.exe' $out 'EnglandRPG.exe' -Copy))
    Confirm-GameClosed $exe
    Install-BuildOutputs $files.ToArray()
    Write-Output "Super Resolution runtime SHA-256 $runtimeHash"
    Write-Output "Prepared $exe"
    if (Test-Path -LiteralPath (Join-Path $out 'studio\room.json')) {
        Write-Output 'Run Studio.cmd from the project folder to experiment with motion and lighting.'
    }
    if (Test-Path -LiteralPath (Join-Path $out 'holding\village.json')) {
        Write-Output 'Run the executable to walk the village. Esc opens the menu and display settings.'
    }
} finally {
    if ($lock) { $lock.Dispose() }
    $env:DLSS_SDK = $originalSdk
    $env:STREAMLINE_SDK = $originalStreamline
    $env:OPENBLAS_NUM_THREADS = $originalThreads
    Pop-Location
}
