# Prepare all files on the destination volume. Non-exported inputs such as
# the executable and signed runtime must also stay in their source folders.
function New-BuildOutput {
    param(
        [string] $Folder, [string] $Name, [string] $Destination,
        [string] $AsName = $Name, [switch] $Copy, [string] $ExpectedHash
    )
    foreach ($leaf in $Name, $AsName) {
        if (-not $leaf -or $leaf -in '.', '..' -or $leaf -ne [IO.Path]::GetFileName($leaf) -or
            $leaf.IndexOfAny([IO.Path]::GetInvalidFileNameChars()) -ge 0) {
            throw "Invalid output filename $leaf"
        }
    }
    $Folder = (Get-Item -LiteralPath $Folder -ErrorAction Stop).FullName
    $Destination = (Get-Item -LiteralPath $Destination -ErrorAction Stop).FullName
    [pscustomobject]@{
        Source = Join-Path $Folder $Name
        Target = Join-Path $Destination $AsName
        Copy = $Copy.IsPresent
        ExpectedHash = $ExpectedHash
    }
}

function Remove-BuildTemporary([string] $Path) {
    try { Remove-Item -LiteralPath $Path -Force -ErrorAction Stop }
    catch { Write-Warning "Could not remove temporary build file $Path. $_" }
}

function Install-BuildOutputs([object[]] $Files) {
    # Reject ambiguous plans and partial exports before touching any live file.
    $paths = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    foreach ($file in $Files) {
        foreach ($path in $file.Source, $file.Target) {
            $full = [IO.Path]::GetFullPath($path)
            if (-not $paths.Add($full)) { throw "Repeated build path $path" }
            if ($path -eq $file.Target -and -not (Test-Path -LiteralPath $path)) { continue }
            $item = Get-Item -LiteralPath $path -Force -ErrorAction Stop
            # Cargo commonly hardlinks the release binary to its copy in deps.
            # Only read it. Never move a link or replace one in the game.
            $readOnlyLink = $file.Copy -and $path -eq $file.Source -and $item.LinkType -eq 'HardLink'
            if ($item.PSIsContainer -or ($item.LinkType -and -not $readOnlyLink) -or
                $item.FullName -ne $full -or
                ($path -eq $file.Source -and $item.Length -eq 0)) {
                throw "Unexpected build file $path"
            }
        }
    }

    $installed = [Collections.Generic.List[object]]::new()
    $copies = [Collections.Generic.List[string]]::new()
    try {
        foreach ($file in $Files) {
            $dir = [IO.Path]::GetDirectoryName($file.Target)
            $source = $file.Source
            if ($file.Copy) {
                $source = Join-Path $dir ([IO.Path]::GetRandomFileName())
                [IO.File]::Copy($file.Source, $source)
                $copies.Add($source)
            }
            if ($file.ExpectedHash -and (Get-FileHash -LiteralPath $source).Hash -ne $file.ExpectedHash) {
                throw "Copy mismatch for $($file.Source)"
            }
            # File.Replace keeps the old data on the same volume without
            # copying the multi-gigabyte Village buffers a second time.
            $backup = $null
            if ([IO.File]::Exists($file.Target)) {
                $backup = Join-Path $dir ([IO.Path]::GetRandomFileName())
                [IO.File]::Replace($source, $file.Target, $backup)
            } else {
                [IO.File]::Move($source, $file.Target)
            }
            $installed.Add([pscustomobject]@{Source=$source; Target=$file.Target; Backup=$backup})
        }
    } catch {
        # Undo in reverse order. Also restore the staged data for inspection.
        # Leave any unrestored backup on disk and report its exact location.
        for ($i = $installed.Count - 1; $i -ge 0; $i--) {
            $entry = $installed[$i]
            try {
                if ($entry.Backup) {
                    [IO.File]::Replace($entry.Backup, $entry.Target, $entry.Source)
                } else {
                    [IO.File]::Move($entry.Target, $entry.Source)
                }
            } catch {
                Write-Warning "Could not restore $($entry.Target) from $($entry.Backup). $_"
            }
        }
        throw
    } finally {
        foreach ($copy in $copies) {
            if ([IO.File]::Exists($copy)) {
                Remove-BuildTemporary $copy
            }
        }
    }
    foreach ($entry in $installed) {
        if ($entry.Backup) { Remove-BuildTemporary $entry.Backup }
    }
}
