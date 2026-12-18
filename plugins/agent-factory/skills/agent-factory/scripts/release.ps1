<#
.SYNOPSIS
  Agent Factory Phase 4 — Deterministic Local Release Script (Rust PC Apps).

.DESCRIPTION
  Runs cargo fmt --check, cargo clippy -D warnings, cargo test --locked,
  cargo build --release --locked, writes SHA-256 checksums + release_manifest.json,
  appends a telemetry event, and creates a local Git commit & annotated tag.
#>

param(
    [Parameter(Mandatory = $true)]
    [string]$WorkspaceDir,

    [Parameter(Mandatory = $true)]
    [string]$RunId,

    [Parameter(Mandatory = $true)]
    [string]$Version,

    [switch]$SkipGitTag
)

$ErrorActionPreference = "Stop"

function Invoke-Checked {
    param([string]$Label, [scriptblock]$Command)
    Write-Host "`n==> $Label" -ForegroundColor Cyan
    & $Command
    if ($LASTEXITCODE -ne 0) {
        throw "Step failed ($Label) with exit code $LASTEXITCODE"
    }
}

Push-Location $WorkspaceDir
try {
    $runDir = Join-Path $WorkspaceDir ".agent-factory\runs\$RunId"
    New-Item -ItemType Directory -Force -Path $runDir | Out-Null
    $telemetryPath = Join-Path $runDir "telemetry.jsonl"
    $manifestPath = Join-Path $runDir "release_manifest.json"

    if (-not (Test-Path (Join-Path $WorkspaceDir "Cargo.toml"))) {
        throw "No Cargo.toml found in $WorkspaceDir"
    }

    if (-not (Test-Path (Join-Path $WorkspaceDir "Cargo.lock"))) {
        Invoke-Checked "Generate Cargo.lock" { cargo generate-lockfile }
    }

    Invoke-Checked "Format check" { cargo fmt --all -- --check }
    Invoke-Checked "Clippy lint check" { cargo clippy --workspace --all-targets -- -D warnings }
    Invoke-Checked "Workspace test suite (--locked)" { cargo test --workspace --locked }
    Invoke-Checked "Release build (--locked)" { cargo build --release --locked }

    $lockHash = (Get-FileHash -Algorithm SHA256 (Join-Path $WorkspaceDir "Cargo.lock")).Hash.ToLowerInvariant()
    $releaseDir = Join-Path $WorkspaceDir "target\release"
    $exeHashes = @()
    if (Test-Path $releaseDir) {
        Get-ChildItem -Path $releaseDir -File -Filter "*.exe" | ForEach-Object {
            $exeHashes += [ordered]@{
                file   = $_.Name
                sha256 = (Get-FileHash -Algorithm SHA256 $_.FullName).Hash.ToLowerInvariant()
            }
        }
    }

    $tagName = "v$Version"
    $gitCommit = $null
    $rollbackCmd = $null

    if (-not $SkipGitTag -and (Test-Path (Join-Path $WorkspaceDir ".git"))) {
        $prevHead = (git rev-parse --short HEAD 2>$null)
        Invoke-Checked "Git stage workspace" { git add -A }
        $status = git status --porcelain
        if ($status) {
            Invoke-Checked "Git commit release" { git commit -m "release($tagName): Agent Factory run $RunId" }
        }
        $gitCommit = (git rev-parse HEAD).Trim()
        Invoke-Checked "Create annotated Git tag $tagName" { git tag -a $tagName -m "Agent Factory release $tagName (run $RunId)" }
        if ($prevHead) {
            $rollbackCmd = "git tag -d $tagName; git reset --hard $prevHead"
        } else {
            $rollbackCmd = "git tag -d $tagName"
        }
    }

    $manifest = [ordered]@{
        run_id          = $RunId
        version         = $Version
        tag             = $tagName
        timestamp       = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
        cargo_lock_sha256 = $lockHash
        artifacts       = $exeHashes
        git_commit      = $gitCommit
        rollback_cmd    = $rollbackCmd
    }

    $manifest | ConvertTo-Json -Depth 5 | Set-Content -Path $manifestPath -Encoding UTF8

    $telemetryEvent = [ordered]@{
        timestamp      = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
        run_id         = $RunId
        phase          = "phase_4_release"
        agent_id       = "release_step"
        status         = "Passed"
        iteration      = 1
        max_iterations = 1
        next_node      = "done"
        gate_required  = $false
        artifacts      = @($manifestPath)
        summary        = "Release $tagName verified (fmt, clippy, locked test, release build)."
    }
    ($telemetryEvent | ConvertTo-Json -Compress) | Add-Content -Path $telemetryPath -Encoding UTF8

    Write-Host "`nRelease succeeded: $tagName" -ForegroundColor Green
    Write-Host "Manifest: $manifestPath"
    if ($rollbackCmd) {
        Write-Host "Rollback: $rollbackCmd"
    }
}
finally {
    Pop-Location
}
