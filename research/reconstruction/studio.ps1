[CmdletBinding()]
param([switch] $Smoke, [switch] $Ortho, [switch] $FourK, [switch] $Fullscreen, [switch] $Original)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).ProviderPath
$work = Join-Path $root 'out/reconstruction'
$exe = Join-Path $work 'ReconstructionStudioEdge.exe'
$label = 'edge'
if ($Original) {
    if ($FourK -or $Fullscreen) { throw 'The original viewer sizes its film to the window.' }
    $exe = Join-Path $work 'ReconstructionStudioMotion.exe'
    $label = 'motion'
}
if (-not (Test-Path -LiteralPath $exe)) { throw "Missing $exe. See research/reconstruction/README.md." }
$info = [Diagnostics.ProcessStartInfo]::new($exe)
$info.WorkingDirectory = $root
$info.UseShellExecute = $false
$info.CreateNoWindow = $true
foreach ($key in 'LAB_OUTPUT','LAB_FULLSCREEN','LAB_START_ORTHO','LAB_SHADER','LAB_TRACE') {
    $info.EnvironmentVariables.Remove($key)
}
if ($Ortho) { $info.EnvironmentVariables['LAB_START_ORTHO'] = '1' }
if ($FourK) {
    $info.EnvironmentVariables['LAB_OUTPUT'] = '3840x2160'
    $label = 'edge4k'
}
if ($Fullscreen -and -not $Smoke) { $info.EnvironmentVariables['LAB_FULLSCREEN'] = '1' }
$info.Arguments = 'out/studio/room.json --view --experiment --animate --width 1600 --height 900 --depth 10 --nee 2 --bounce-nee 1 --filmic --exposure 2.3 --dlss quality'
$info.EnvironmentVariables['ENGLANDRPG_DLSS_DIR'] = Join-Path $root 'out/dlss'
if ($Smoke) {
    if ($FourK) {
        $info.Arguments = $info.Arguments.Replace('--width 1600 --height 900','--width 2560 --height 1440')
    }
    $info.Arguments += ' --smoke-frames 18 --validate'
    $info.WindowStyle = 'Hidden'
}
$info.RedirectStandardOutput = $true
$info.RedirectStandardError = $true
$kind = if ($Smoke) { 'smoke' } else { 'live' }
$log = Join-Path $work "$label-$kind.log"
$lease = $null
$proc = $null
try {
    while (-not $lease) {
        if (Get-Process -Name EnglandRPG,ReconstructionStudio* -ErrorAction SilentlyContinue) {
            throw 'EnglandRPG or a Studio is already open.'
        }
        try {
            $lease = [IO.File]::Open((Join-Path $root 'out/renderer-gpu.lock'),
                [IO.FileMode]::OpenOrCreate,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
        } catch [IO.IOException] {
            if (($_.Exception.HResult -band 65535) -notin 32,33) { throw }
            Start-Sleep -Milliseconds 400
        }
    }
    if (Get-Process -Name EnglandRPG,ReconstructionStudio* -ErrorAction SilentlyContinue) { throw 'Viewer active.' }
    $proc = [Diagnostics.Process]::Start($info)
    $stderr = $proc.StandardError.ReadToEndAsync()
    "PID $($proc.Id)" | Set-Content -Encoding utf8 -LiteralPath $log
    while ($null -ne ($line = $proc.StandardOutput.ReadLine())) {
        $line | Add-Content -Encoding utf8 -LiteralPath $log
        Write-Output $line
    }
    $proc.WaitForExit()
} finally {
    try { if ($proc) { $proc.WaitForExit() } }
    finally { if ($lease) { $lease.Dispose() } }
}
$stderr.Result | Set-Content -Encoding utf8 -LiteralPath (Join-Path $work "$label-$kind.stderr.log")
$stderr.Result
if ($proc.ExitCode -ne 0) { throw "Studio exited with code $($proc.ExitCode)" }
