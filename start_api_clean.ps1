# Clean API Server Startup Script
Write-Host "=== CoolRoute API Clean Startup ===" -ForegroundColor Cyan

# Stop existing servers
Write-Host "`nStopping existing API servers..." -ForegroundColor Yellow
$processes = Get-NetTCPConnection -LocalPort 8000 -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique
if ($processes) {
    $processes | ForEach-Object { Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue }
    Start-Sleep -Seconds 3
    Write-Host "Stopped existing servers" -ForegroundColor Green
}

# Start server
Write-Host "`n Starting API with CORS enabled...`n" -ForegroundColor Green
python -m uvicorn api.main:app --reload --port 8000 --host 0.0.0.0
