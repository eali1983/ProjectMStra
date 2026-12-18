Set-Location "C:\Users\stiev\Desktop\Anaconda\corebank"
Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }
Start-Process "http://127.0.0.1:8000/"
python -m uvicorn mock_api.app:app --host 127.0.0.1 --port 8000 --reload