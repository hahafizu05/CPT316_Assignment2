# CPT316 Assignment 2 — Build, Test & Run Helper for Java 17 Functional Edge Sensor (Tier 1)
param(
    [switch]$TestOnly,
    [string]$BindHost = "0.0.0.0",
    [int]$Port = 8081
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$SrcDir = Join-Path $ScriptDir "src\farm\edge"
$BinDir = Join-Path $ScriptDir "bin"

if (-not (Test-Path $BinDir)) {
    New-Item -ItemType Directory -Path $BinDir | Out-Null
}

Write-Host "[Java 17] Compiling Functional Edge Sensor & DoubleStream DSP sources..." -ForegroundColor Cyan
javac --release 17 -d $BinDir `
    (Join-Path $SrcDir "EdgeSignalFilterEngine.java") `
    (Join-Path $SrcDir "EdgeSensorServer.java") `
    (Join-Path $SrcDir "EdgeSensorTest.java")
if ($LASTEXITCODE -ne 0) { throw "javac compilation failed." }

if ($TestOnly) {
    Write-Host "[Java 17] Running automated Edge Sensor & DSP unit tests..." -ForegroundColor Cyan
    java -cp $BinDir farm.edge.EdgeSensorTest
    if ($LASTEXITCODE -ne 0) { throw "Java unit tests failed." }
    exit 0
}

# Automatically free Port 8081 if an older Java instance is running
Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
    ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }

java -cp $BinDir farm.edge.EdgeSensorServer --host $BindHost --port $Port
