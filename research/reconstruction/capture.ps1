# Headless replay only. Run from this checkout with PowerShell 7.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidatePattern('^(quick|room|panels|embers|thorn|glass|glassRef|check|checkRef|oak|timing|focus|response|pulse|spark|motion|swing|swingRef|size4320quick|size[0-9]{3,4}(ref[0-7])?|profile[0-9]{3,4}|cam(Move|Test|Tune|Clock)[0-9]{3,4}(ref[0-9]{1,2})?)$')][string] $Case,
    [ValidatePattern('^[a-zA-Z0-9_-]+$')][string] $Series = 'trial',
    [switch] $Control,
    [ValidateSet(1,2,3)][int] $StudioMode,
    [ValidatePattern('^[a-zA-Z0-9_]+$')][string] $Variant,
    [ValidatePattern('^[a-zA-Z0-9_]+$')][string] $TraceModule,
    [ValidatePattern('^[a-zA-Z0-9_]+$')][string] $Wavelet,
    [ValidatePattern('^[a-zA-Z0-9_]+$')][string] $Reproject,
    [switch] $CameraTrial,
    [switch] $Camera,
    [switch] $Raw,
    [switch] $Edge,
    [switch] $Metrics,
    [switch] $Validate
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
$work = Join-Path $root 'out/reconstruction'
$plan = Get-Content -LiteralPath (Join-Path $work "$Case.job.json") -Raw | ConvertFrom-Json
$folder = Join-Path $work "$Series-$Case"
if (Test-Path -LiteralPath $folder) { throw "Use a fresh series label for $Case" }
$exe = Join-Path $work 'compare.exe'
if ($Case -eq 'focus') { $exe = Join-Path $work 'patches.exe' }
if ($Case -eq 'response') { $exe = Join-Path $work 'response.exe' }
if ($StudioMode) {
    if ($Control) { throw 'Select only one executable' }
    $exe = Join-Path $work 'ReconstructionStudioMotion.exe'
    if ($Edge) { $exe = Join-Path $work 'ReconstructionStudioEdge.exe' }
    if ($Camera) { $exe = Join-Path $work 'ReconstructionStudioCamera.exe' }
    if ($Variant) {
        $exe = Join-Path $work 'EdgePreview.exe'
        if ($Case -like 'size4320*') { $exe = Join-Path $work 'EdgePreview8K.exe' }
        if ($Case -like 'profile*' -or $TraceModule -or $Raw) { $exe = Join-Path $work 'ProfileEdges.exe' }
        if ($CameraTrial) { $exe = Join-Path $work 'CameraTrial.exe' }
        $module = Join-Path $work "variants/$Variant.spv"
        $shader = (Get-FileHash -LiteralPath $module).Hash
    }
}
if (($Wavelet -or $Reproject) -and -not $CameraTrial) { throw 'Specify CameraTrial for filter overrides' }
if ($CameraTrial -and -not $Variant) { throw 'Specify Variant for CameraTrial' }
if ($Camera -and ($Variant -or $Edge)) { throw 'Camera selects a separate embedded build' }
if (($Edge -or $Camera -or $Variant -or $Metrics) -and -not $StudioMode) { throw 'Specify StudioMode' }
if ($Variant -and $Edge) { throw 'Choose one program' }
if (($Raw -or $TraceModule) -and -not $Variant) { throw 'The profiling build requires a Variant' }
if ($Control) {
    $exe = Join-Path $work 'v486.exe'
    if ((Get-FileHash -LiteralPath $exe).Hash -ne '0BF4FDA02972243A89A2958266161AB0B341BF2514B8212365603A97ECFACBAB') {
        throw 'Changed v486 control'
    }
}
$info = [Diagnostics.ProcessStartInfo]::new($exe)
$info.WorkingDirectory = $root
$info.UseShellExecute = $false
$info.CreateNoWindow = $true
$info.WindowStyle = 'Hidden'
$info.Environment['ENGLANDRPG_DLSS_DIR'] = Join-Path $root 'out/dlss'
if ($StudioMode) { $info.Environment['LAB_REPLAY'] = [string]$StudioMode }
if ($Variant) { $info.Environment['LAB_SHADER'] = $Variant }
foreach ($key in 'LAB_WAVELET','LAB_REPROJECT','LAB_TRACE','LAB_METRICS') { $null = $info.Environment.Remove($key) }
if ($Wavelet) {
    $waveletHash = (Get-FileHash -LiteralPath (Join-Path $work "variants/$Wavelet.spv")).Hash
    $info.Environment['LAB_WAVELET'] = $Wavelet
}
if ($Reproject) {
    $reprojectHash = (Get-FileHash -LiteralPath (Join-Path $work "variants/$Reproject.spv")).Hash
    $info.Environment['LAB_REPROJECT'] = $Reproject
}
$null = $info.Environment.Remove('LAB_RAW')
if ($TraceModule) {
    $traceHash = (Get-FileHash -LiteralPath (Join-Path $work "variants/$TraceModule.spv")).Hash
    $info.Environment['LAB_TRACE'] = $TraceModule
}
if ($Raw) { $info.Environment['LAB_RAW'] = '1' }
if ($Metrics) { $info.Environment['LAB_METRICS'] = '1' }
$info.RedirectStandardOutput = $true
$info.RedirectStandardError = $true
foreach ($item in $plan.args) { $info.ArgumentList.Add([string]$item) }
if ($Validate) { $info.ArgumentList.Add('--validate') }
$info.ArgumentList.Add('--sequence')
$info.ArgumentList.Add($folder)
$lease = $null
$proc = $null
try {
    while ($null -eq $lease) {
        if (Get-Process -Name EnglandRPG,ReconstructionStudio* -ErrorAction SilentlyContinue) { throw 'Viewer active. Capture deferred.' }
        try {
            $lease = [IO.File]::Open((Join-Path $root 'out/renderer-gpu.lock'),
                [IO.FileMode]::OpenOrCreate,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
        } catch [IO.IOException] {
            if (($_.Exception.HResult -band 65535) -notin 32,33) { throw }
            Start-Sleep -Milliseconds 450
        }
    }
    if (Get-Process -Name EnglandRPG,ReconstructionStudio* -ErrorAction SilentlyContinue) {
        throw 'EnglandRPG is open. Capture deferred.'
    }
    $proc = [Diagnostics.Process]::Start($info)
    $stdout = $proc.StandardOutput.ReadToEndAsync()
    $stderr = $proc.StandardError.ReadToEndAsync()
    $proc.WaitForExit()
} finally {
    try { if ($proc) { $proc.WaitForExit() } }
    finally { if ($lease) { $lease.Dispose() } }
}
$stdout.Result | Set-Content -LiteralPath "$folder.stdout.log"
$stderr.Result | Set-Content -LiteralPath "$folder.stderr.log"
$stdout.Result
if ($stderr.Result) { $stderr.Result.Substring(0,[Math]::Min(1200,$stderr.Result.Length)) }
if ($proc.ExitCode -ne 0) { throw "Capture failed ($($proc.ExitCode))" }
@{binary=(Get-FileHash $exe).Hash; runtime=(Get-FileHash (Join-Path $root 'out/dlss/nvngx_dlss.dll')).Hash;
  args=$plan.args; validation=[bool]$Validate; shader=$shader; variant=$Variant; metrics=[bool]$Metrics;
  camera=[bool]$Camera; wavelet=$Wavelet; waveletHash=$waveletHash; reproject=$Reproject; reprojectHash=$reprojectHash;
  raw=[bool]$Raw; trace=$TraceModule; traceHash=$traceHash} | ConvertTo-Json | Set-Content -LiteralPath "$folder/provenance.json"
