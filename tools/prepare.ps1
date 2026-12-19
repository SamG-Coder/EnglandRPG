# Local Windows review build. Writes only to ignored outputs and Cargo's target.
[CmdletBinding()]
param(
    [string] $Blender = 'D:\BlenderCLR\install\blender.exe',
    [switch] $Offline
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).ProviderPath
Push-Location -LiteralPath $root
try {
    $options = @('build','--release','--locked')
    if ($Offline) { $options += '--offline' }
    cargo @options
    if ($LASTEXITCODE) { throw 'Cargo build failed' }
    $build = if ($env:CARGO_TARGET_DIR) { $env:CARGO_TARGET_DIR } else { 'target' }
    $studies = Join-Path $root 'out\studies'
    New-Item -ItemType Directory -Path $studies -Force | Out-Null
    & $Blender tools/blender/jug.py $studies --tag J01 --turn -27
    if ($LASTEXITCODE) { throw 'Jug export failed' }
    $grain = Join-Path $root 'out\grain'
    & $Blender tools/blender/grain.py $grain
    if ($LASTEXITCODE) { throw 'Opening material export failed' }
    & $Blender tools/blender/grain_check.py $grain
    if ($LASTEXITCODE) { throw 'Packed opening material verification failed' }
    $seated = Join-Path $root 'out\seated'
    & $Blender tools/blender/grain.py $seated --seat-fruit --cpu
    if ($LASTEXITCODE) { throw 'Seated fruit export failed' }
    & $Blender tools/blender/grain_check.py $seated --seat-fruit
    if ($LASTEXITCODE) { throw 'Seated fruit verification failed' }
    $exe = Join-Path $root 'out\EnglandRPG.exe'
    Copy-Item -LiteralPath (Join-Path $build 'release\englandrpg.exe') -Destination $exe
    Write-Output "Prepared $exe"
    Write-Output 'Run Walk.cmd for the moving room or Inspect.cmd to choose a study.'
} finally {
    Pop-Location
}
