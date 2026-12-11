param(
    [switch]$Rebuild
)

$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$AppUrl = "http://localhost:8000"
$HealthUrl = "$AppUrl/api/health"

function Test-DockerReady {
    try {
        docker info *> $null
        return ($LASTEXITCODE -eq 0)
    } catch {
        return $false
    }
}

# 1. Start Docker Desktop if the Docker daemon isn't running yet
if (-not (Test-DockerReady)) {
    $dockerDesktopPaths = @(
        "$env:ProgramFiles\Docker\Docker\Docker Desktop.exe",
        "$env:LOCALAPPDATA\Docker\Docker Desktop.exe"
    )
    $dockerExe = $dockerDesktopPaths | Where-Object { Test-Path $_ } | Select-Object -First 1
    if ($dockerExe) {
        Start-Process -FilePath $dockerExe
    }

    $deadline = (Get-Date).AddSeconds(90)
    while (-not (Test-DockerReady)) {
        if ((Get-Date) -gt $deadline) {
            throw "Docker Desktop did not become ready within 90 seconds."
        }
        Start-Sleep -Seconds 2
    }
}

# 2. Build (uses cache when unchanged) and start the container
Push-Location $RepoRoot
try {
    docker compose up -d --build
} finally {
    Pop-Location
}

# 3. Wait for the FastAPI health endpoint
$healthDeadline = (Get-Date).AddSeconds(60)
$healthy = $false
while ((Get-Date) -lt $healthDeadline) {
    try {
        $resp = Invoke-WebRequest -Uri $HealthUrl -UseBasicParsing -TimeoutSec 2
        if ($resp.StatusCode -eq 200) {
            $healthy = $true
            break
        }
    } catch {
        Start-Sleep -Milliseconds 750
    }
}

if (-not $healthy) {
    throw "AI Job Scanner did not respond at $HealthUrl within 60 seconds."
}

# 4. Launch specifically in Google Chrome (standalone app window)
$chromePaths = @(
    "$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
    "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe",
    "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe"
)
$chromeExe = $chromePaths | Where-Object { Test-Path $_ } | Select-Object -First 1

if ($chromeExe) {
    Start-Process -FilePath $chromeExe -ArgumentList "--app=$AppUrl"
} else {
    Start-Process -FilePath $AppUrl
}
