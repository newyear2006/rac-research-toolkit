#Requires -Version 7.4
[CmdletBinding()]
param([string]$Destination)
$ErrorActionPreference = 'Stop'
$arch = [System.Runtime.InteropServices.RuntimeInformation]::ProcessArchitecture.ToString().ToLowerInvariant()
if ($arch -notin @('x64','arm64')) { throw "Unsupported architecture: $arch" }
$rid = if ($IsWindows) { "win-$arch" } elseif ($IsLinux) { "linux-$arch" } else { throw 'Preview supports Windows and Linux only' }
if (-not $Destination) { $Destination = Join-Path $HOME ".rac-research-toolkit/provider/10.0.16-$rid" }
$Destination = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Destination)
if (Test-Path -LiteralPath $Destination) { throw "Destination exists: $Destination. Use a new directory or reuse the existing provider." }
$stage = "$Destination.staging-$([guid]::NewGuid().ToString('N'))"
try {
    & dotnet publish (Join-Path $PSScriptRoot 'Provider.csproj') -c Release -r $rid --self-contained false -o $stage
    if ($LASTEXITCODE -ne 0) { throw 'Provider build failed' }
    $native = if ($IsWindows) { 'e_sqlite3.dll' } else { 'libe_sqlite3.so' }
    foreach ($name in @('SQLitePCLRaw.core.dll','SQLitePCLRaw.provider.e_sqlite3.dll','Microsoft.Data.Sqlite.dll',$native)) {
        if (-not (Test-Path -LiteralPath (Join-Path $stage $name) -PathType Leaf)) { throw "Missing provider file: $name" }
    }
    $null = New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Destination)
    Move-Item -LiteralPath $stage -Destination $Destination
    Write-Host "SQLite provider installed: $Destination"
} finally { if (Test-Path -LiteralPath $stage) { Remove-Item -LiteralPath $stage -Recurse -Force } }
