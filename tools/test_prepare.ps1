# Run directly with Windows PowerShell or pwsh. No game files or SDK needed.
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'prepare_files.ps1')

function Assert-Text($Path, $Expected) {
    if ([IO.File]::ReadAllText($Path) -cne $Expected) { throw "Unexpected contents of $Path" }
}

function Assert-Rejected([scriptblock] $Action, [string] $Pattern) {
    try { & $Action } catch {
        if ($_ -notmatch $Pattern) { throw }
        return
    }
    throw "Expected failure matching $Pattern"
}

$root = Join-Path ([IO.Path]::GetTempPath()) ('EnglandRPG-' + [guid]::NewGuid())
$stage = [IO.Directory]::CreateDirectory((Join-Path $root 'staging')).FullName
$live = [IO.Directory]::CreateDirectory((Join-Path $root 'game')).FullName
try {
    $mesh = New-BuildOutput $stage 'scene.bin' $live
    $plants = New-BuildOutput $stage 'forest.json' $live 'scene.plants.json'
    $engine = New-BuildOutput $stage 'engine.exe' $live -Copy
    $maps = New-BuildOutput $stage 'scene.maps' $live
    $plan = @($mesh, $plants, $engine, $maps)
    foreach ($item in $plan) { [IO.File]::WriteAllText($item.Source, 'new') }
    foreach ($item in $mesh, $maps, $engine) { [IO.File]::WriteAllText($item.Target, 'old') }

    $aliasPath = Join-Path $stage 'deps.exe'
    [void](New-Item -ItemType HardLink -Path $aliasPath -Target $engine.Source)
    $linked = New-BuildOutput $stage 'deps.exe' $live
    Assert-Rejected { Install-BuildOutputs @($linked) } 'Unexpected'
    $other = Join-Path $stage 'old-maps'
    [void](New-Item -ItemType HardLink -Path $other -Target $maps.Target)
    Assert-Rejected { Install-BuildOutputs $plan } 'Unexpected'
    Remove-Item -LiteralPath $other

    Assert-Rejected { New-BuildOutput $stage 'a' $live '..\b' } 'Invalid output'
    Assert-Rejected { New-BuildOutput $stage '..\a' $live 'b' } 'Invalid output'
    Assert-Rejected { Install-BuildOutputs @($mesh, $mesh) } 'Repeated'
    $invalid = New-BuildOutput $stage 'other' $live 'SCENE.BIN'
    [IO.File]::WriteAllText($invalid.Source, 'other')
    Assert-Rejected { Install-BuildOutputs @($mesh, $invalid) } 'Repeated'
    [IO.File]::WriteAllText($maps.Source, '')
    Assert-Rejected { Install-BuildOutputs $plan } 'Unexpected'
    [IO.File]::WriteAllText($maps.Source, 'new')
    Assert-Text $mesh.Target 'old'

    # An error after two moves must restore the old file, remove the new
    # destination and leave all inputs available for the next build.
    $engine.ExpectedHash = 'invalid'
    Assert-Rejected { Install-BuildOutputs $plan } 'Copy mismatch'
    $engine.ExpectedHash = (Get-FileHash -LiteralPath $engine.Source).Hash
    if (Test-Path -LiteralPath $plants.Target) { throw 'Unexpected partial installation' }
    Assert-Text $mesh.Target 'old'
    Assert-Text $plants.Source 'new'
    Assert-Text $engine.Target 'old'

    # Simulate a file opened after preflight. File.Replace must fail on Windows.
    $handle = [IO.File]::Open($maps.Target, 'Open', 'Read', 'Read')
    try {
        Assert-Rejected { Install-BuildOutputs $plan } 'Replace'
    } finally { $handle.Dispose() }
    foreach ($item in $plan) { Assert-Text $item.Source 'new' }
    foreach ($item in $mesh, $maps, $engine) { Assert-Text $item.Target 'old' }
    if (Test-Path -LiteralPath $plants.Target) { throw 'Failed to remove new destination' }
    if ([IO.Directory]::GetFiles($live).Length -ne 3) { throw 'Temporary file left after rollback' }

    Install-BuildOutputs $plan
    foreach ($item in $plan) { Assert-Text $item.Target 'new' }
    Assert-Text $engine.Source 'new'
    Assert-Text $aliasPath 'new'
    if ([IO.Directory]::GetFiles($live).Length -ne 4 -or
        [IO.Directory]::GetFiles($stage).Length -ne 3) { throw 'Unexpected files after install' }
    Write-Output 'Build preflight, rollback and retry passed'
} finally {
    foreach ($dir in $stage, $live) {
        foreach ($file in [IO.Directory]::GetFiles($dir)) { Remove-Item -LiteralPath $file }
        [IO.Directory]::Delete($dir)
    }
    [IO.Directory]::Delete($root)
}
