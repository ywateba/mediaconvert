# Start MediaConvert Web Interface

Write-Host "`n[1/2] Starting Backend API..." -ForegroundColor Cyan
$env:PYTHONPATH = "src"
# Start the API in a new background process
$apiProcess = Start-Process python -ArgumentList "src/mediaconvert/web_api.py" -PassThru -NoNewWindow

Write-Host "[2/2] Starting Frontend Dashboard..." -ForegroundColor Cyan
Set-Location web-ui
# Run the vite dev server
npm run dev

# Cleanup on exit
Stop-Process -Id $apiProcess.Id -ErrorAction SilentlyContinue
