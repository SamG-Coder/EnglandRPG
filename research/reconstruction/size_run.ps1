# Run one job at a time through the lease-aware capture wrapper.
[CmdletBinding()]
param(
    [ValidateSet('Reference','Controls','Candidate','Final')][string]$Pass='Final',
    [int[]]$Height=@(720,769,900,1080,1440,2160),
    [ValidatePattern('^[a-zA-Z0-9_]+$')][string]$Variant,
    [ValidatePattern('^[a-zA-Z0-9_]+$')][string]$Prefix='scale'
)
$ErrorActionPreference='Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
$wrapper = Join-Path $PSScriptRoot 'capture.ps1'
function Invoke-SizeReplay([string]$Test,[string]$Series,[hashtable]$Params) {
    if (Test-Path -LiteralPath (Join-Path $root "out/reconstruction/$Series-$Test/provenance.json")) {
        Write-Output "Existing $Series-$Test"
        return
    }
    Write-Output "$Series-$Test"
    & $wrapper $Test -Series $Series @Params
}
foreach ($n in $Height) {
    $test="size$n"
    if ($Pass -eq 'Reference') {
        if ($n -eq 4320) {
            foreach ($i in 0..7) {
                Invoke-SizeReplay "${test}ref$i" 'native' @{StudioMode=1;Variant='original'}
            }
            continue
        }
        foreach ($i in 0,1,2,3) {
            Invoke-SizeReplay "${test}ref$i" 'native' @{Control=$true}
        }
    } elseif ($Pass -eq 'Controls') {
        Invoke-SizeReplay $test "${Prefix}1" @{StudioMode=1;Variant='original'}
        Invoke-SizeReplay $test "${Prefix}0" @{StudioMode=3;Variant='original'}
    } elseif ($Pass -eq 'Candidate') {
        if (-not $Variant) {throw 'Specify Variant for the preview binary'}
        Invoke-SizeReplay $test $Variant @{StudioMode=3;Variant=$Variant}
    } else {
        Invoke-SizeReplay $test "${Prefix}3" @{StudioMode=3;Edge=$true}
        Invoke-SizeReplay $test "${Prefix}1" @{StudioMode=1;Edge=$true}
    }
}
