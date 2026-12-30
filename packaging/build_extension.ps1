# =========================================================================
# Copyright (C) 2026 Ezequiel M. Rezende
# License: GPL-3.0-or-later (same as IngeTrazo)
# =========================================================================
# Build the distributable ZIP of "Project to Face" for the IngeTrazo
# extension catalog (https://github.com/ingelibre/ingetrazo-extensions).
#
# This is a thin wrapper: the archive itself is written by
# packaging/build_extension.py, which fixes timestamps, entry order and the
# create-system — so the SHA-256 changes ONLY when the content changes.
# Keeping ONE builder is what makes that fingerprint reproducible: a second
# implementation (PowerShell's own compressor) would produce the same files
# in a different archive, and therefore a different SHA-256.
#
# Usage:
#     powershell -ExecutionPolicy Bypass -File packaging\build_extension.ps1
#
# Output:
#     dist/igz_project_to_face-<version>.zip
#     dist/igz_project_to_face-<version>.zip.sha256
# =========================================================================
[CmdletBinding()]
param(
    [string]$Python
)

$ErrorActionPreference = 'Stop'

$scriptDir = $PSScriptRoot
if (-not $scriptDir) { $scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path }
$builder = Join-Path $scriptDir 'build_extension.py'

function Resolve-Python {
    param([string]$Preferred)
    $candidates = @()
    if ($Preferred) { $candidates += $Preferred }
    $candidates += 'python', 'py', 'python3'
    foreach ($name in $candidates) {
        $cmd = Get-Command $name -ErrorAction SilentlyContinue
        if ($cmd) { return $cmd.Source }
    }
    return $null
}

$exe = Resolve-Python -Preferred $Python
if (-not $exe) {
    Write-Error ("Python was not found. Install Python 3.11+ or run the builder " +
                 "with the interpreter IngeTrazo ships: `"$builder`".")
    exit 1
}

& $exe $builder
exit $LASTEXITCODE
