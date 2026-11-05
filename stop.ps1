# stop.ps1 - Cleanly stop all running Autumn microservices
$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$PidFile = Join-Path $RootDir ".pids"

if (Test-Path $PidFile) {
    Get-Content $PidFile | ForEach-Object {
        $p = Get-Process -Id $_ -ErrorAction SilentlyContinue
        if ($p) {
            Write-Host "Stopping process PID: $_"
            Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue
        }
    }
    Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
    Write-Host "All Autumn processes terminated." -ForegroundColor Green
} else {
    Write-Host "No .pids file found." -ForegroundColor Yellow
}
