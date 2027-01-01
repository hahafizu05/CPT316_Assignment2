# CPT316 Assignment 2 — One-Command Launcher for All 3 Platforms
# Starts:
#   1. Tier 1: Java 17 Functional Edge Sensor & DSP Filter (Port 8081)
#   2. Tier 3: Python 3 FastAPI OOP Core Backend           (Port 8000)
#   3. Tier 2: Node-RED Event-Driven Gateway & Dashboard   (Port 1880)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $RepoRoot

Write-Host "=====================================================================" -ForegroundColor Cyan
Write-Host " CPT316 Smart Farming — Starting All 3 Platforms (Java + JS + Python)" -ForegroundColor Cyan
Write-Host "=====================================================================" -ForegroundColor Cyan

# 1. Free ports 8081, 8000, and 1880 so fresh code & flows always load cleanly
foreach ($port in @(8081, 8000, 1880)) {
    Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue |
        ForEach-Object {
            if ($_.OwningProcess -gt 4) {
                Write-Host "Stopping previous process on port $port (PID $($_.OwningProcess))..." -ForegroundColor Yellow
                Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue
            }
        }
}
Start-Sleep -Milliseconds 600

# 2. Launch Tier 1: Java 17 Functional Edge Sensor (Port 8081) in its own window
Write-Host "[1/3] Launching Java 17 Functional Edge Sensor (Port 8081)..." -ForegroundColor Green
Start-Process powershell -WorkingDirectory $RepoRoot -ArgumentList @(
    "-NoExit",
    "-ExecutionPolicy", "Bypass",
    "-Command", "`$Host.UI.RawUI.WindowTitle = 'Tier 1: Java 17 Edge Sensor (:8081)'; & '.\java_edge\run_java.ps1'"
)

# 3. Launch Tier 3: Python 3 FastAPI OOP Engine (Port 8000) in its own window
Write-Host "[2/3] Launching Python 3 OOP Core Backend (Port 8000)..." -ForegroundColor Green
Start-Process powershell -WorkingDirectory $RepoRoot -ArgumentList @(
    "-NoExit",
    "-ExecutionPolicy", "Bypass",
    "-Command", "`$Host.UI.RawUI.WindowTitle = 'Tier 3: Python OOP Backend (:8000)'; & 'C:\Users\HP\AppData\Local\Python\bin\python.exe' -m backend.main --host 0.0.0.0 --port 8000"
)

# 4. Launch Tier 2: Node-RED & Live Dashboard (Port 1880) in its own window
$NodeRedCmd = Join-Path $RepoRoot "node_modules\.bin\node-red.cmd"
if (-not (Test-Path $NodeRedCmd)) {
    $GlobalNr = Get-Command "node-red" -ErrorAction SilentlyContinue
    if ($GlobalNr) {
        $NodeRedCmd = $GlobalNr.Source
    } else {
        Write-Error "node-red binary not found. Run: npm install --no-save node-red"
    }
}

Write-Host "[3/3] Launching Node-RED Gateway & Dashboard (Port 1880)..." -ForegroundColor Green
Start-Process powershell -WorkingDirectory $RepoRoot -ArgumentList @(
    "-NoExit",
    "-ExecutionPolicy", "Bypass",
    "-Command", "`$Host.UI.RawUI.WindowTitle = 'Tier 2: Node-RED & Dashboard (:1880)'; & '$NodeRedCmd' -u . nodered/flows_dashboard.json"
)

Write-Host ""
Write-Host "Waiting a few seconds for all 3 servers to come online..." -ForegroundColor Cyan
Start-Sleep -Seconds 4

Write-Host "All 3 servers launched! Open in your browser:" -ForegroundColor Green
Write-Host "  Live Dashboard : http://127.0.0.1:1880/dashboard/farm" -ForegroundColor White
Write-Host "  Node-RED Editor: http://127.0.0.1:1880" -ForegroundColor White
Write-Host "  Java 17 Health : http://127.0.0.1:8081/api/v1/edge/health" -ForegroundColor White
Write-Host "  Python Docs    : http://127.0.0.1:8000/docs" -ForegroundColor White
