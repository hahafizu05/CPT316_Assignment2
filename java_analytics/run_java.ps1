# CPT316 Assignment 2 — Build, Test & Run Helper for Java 17 Functional Analytics Service
param(
    [switch]$TestOnly,
    [string]$BindHost = "0.0.0.0",
    [int]$Port = 8081
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$SrcDir = Join-Path $ScriptDir "src\farm\analytics"
$BinDir = Join-Path $ScriptDir "bin"

if (-not (Test-Path $BinDir)) {
    New-Item -ItemType Directory -Path $BinDir | Out-Null
}

Write-Host "[Java 17] Compiling Functional Stream Analytics sources..." -ForegroundColor Cyan
javac --release 17 -d $BinDir `
    (Join-Path $SrcDir "FarmAnalyticsEngine.java") `
    (Join-Path $SrcDir "FarmAnalyticsServer.java") `
    (Join-Path $SrcDir "FarmAnalyticsTest.java")
if ($LASTEXITCODE -ne 0) { throw "javac compilation failed." }

if ($TestOnly) {
    Write-Host "[Java 17] Running automated Functional Stream & HTTP tests..." -ForegroundColor Cyan
    java -cp $BinDir farm.analytics.FarmAnalyticsTest
    if ($LASTEXITCODE -ne 0) { throw "Java unit tests failed." }
    exit 0
}

# Stop any stale listener on $Port so restarts never hit BindException
Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
    ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }

java -cp $BinDir farm.analytics.FarmAnalyticsServer --host $BindHost --port $Port
