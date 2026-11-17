# start.ps1 - Autumn Microservices One-Command Start
param (
    [switch]$NoWait
)

$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
Set-Location $RootDir

Write-Host "=== Autumn: Initializing Environment ===" -ForegroundColor Cyan

# 1. Ensure .venv exists
$VenvPython = Join-Path $RootDir ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    Write-Host "Creating virtual environment in .venv..." -ForegroundColor Yellow
    python -m venv .venv
}

# 2. Install requirements
Write-Host "Checking / installing dependencies..." -ForegroundColor Yellow
& $VenvPython -m pip install --quiet --upgrade pip
& $VenvPython -m pip install --quiet -r requirements.txt

# 3. Apply SQLite migrations
Write-Host "Applying database migrations..." -ForegroundColor Yellow
& $VenvPython -m shared.db

# 4. Define services and ports
$Services = @(
    @{ Name = "gateway";      Module = "services.gateway.main:app";      Port = 8000 },
    @{ Name = "orchestrator"; Module = "services.orchestrator.main:app"; Port = 8101 },
    @{ Name = "ingestion";    Module = "services.ingestion.main:app";    Port = 8102 },
    @{ Name = "svc_blog";     Module = "services.svc_blog.main:app";     Port = 8103 },
    @{ Name = "svc_carousel"; Module = "services.svc_carousel.main:app"; Port = 8104 },
    @{ Name = "svc_video";    Module = "services.svc_video.main:app";    Port = 8105 },
    @{ Name = "scheduler";    Module = "services.scheduler.main:app";    Port = 8106 },
    @{ Name = "publisher";    Module = "services.publisher.main:app";    Port = 8107 },
    @{ Name = "svc_images";   Module = "services.svc_images.main:app";   Port = 8108 }
)

# 5. Stop any existing Autumn uvicorn processes saved in .pids
$PidFile = Join-Path $RootDir ".pids"
if (Test-Path $PidFile) {
    Get-Content $PidFile | ForEach-Object {
        $p = Get-Process -Id $_ -ErrorAction SilentlyContinue
        if ($p) { Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue }
    }
    Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
}

# 6. Start each service
$LogsDir = Join-Path $RootDir "logs"
if (-not (Test-Path $LogsDir)) { New-Item -ItemType Directory -Path $LogsDir | Out-Null }

$Pids = @()
Write-Host "Starting 9 microservices..." -ForegroundColor Cyan

foreach ($svc in $Services) {
    $outLog = Join-Path $LogsDir "$($svc.Name).log"
    $errLog = Join-Path $LogsDir "$($svc.Name)_err.log"
    $proc = Start-Process -FilePath $VenvPython -ArgumentList @("-m", "uvicorn", $svc.Module, "--port", "$($svc.Port)", "--host", "127.0.0.1") -WorkingDirectory $RootDir -RedirectStandardOutput $outLog -RedirectStandardError $errLog -PassThru
    $Pids += $proc.Id
    Write-Host " -> Started $($svc.Name) on port $($svc.Port) (PID: $($proc.Id))" -ForegroundColor Green
}

$Pids | Set-Content $PidFile

Write-Host "All 9 services started! Gateway available at: http://127.0.0.1:8000" -ForegroundColor Green
Write-Host "Run .\stop.ps1 to stop all services." -ForegroundColor DarkGray

if (-not $NoWait) {
    try {
        while ($true) {
            Start-Sleep -Seconds 1
        }
    }
    finally {
        Write-Host "`nStopping all Autumn services..." -ForegroundColor Yellow
        foreach ($pid_val in $Pids) {
            Stop-Process -Id $pid_val -Force -ErrorAction SilentlyContinue
        }
        if (Test-Path $PidFile) { Remove-Item $PidFile -Force -ErrorAction SilentlyContinue }
        Write-Host "All services stopped." -ForegroundColor Cyan
    }
}
