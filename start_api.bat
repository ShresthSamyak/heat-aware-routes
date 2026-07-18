@echo off
echo ================================================
echo   CoolRoute API - Clean Start with CORS Fix
echo ================================================
echo.

echo [Step 1/3] Killing all Python processes...
taskkill /F /IM python.exe >nul 2>&1
timeout /t 3 /nobreak >nul
echo   Done!

echo.
echo [Step 2/3] Verifying port 8000 is free...
netstat -ano | findstr ":8000" >nul
if %ERRORLEVEL% EQU 0 (
    echo   WARNING: Port 8000 still in use! 
    echo   Please close programs using port 8000 manually.
    pause
    exit /b 1
) else (
    echo   Port 8000 is FREE!
)

echo.
echo [Step 3/3] Starting API with CORS enabled...
echo   URL: http://localhost:8000
echo   Docs: http://localhost:8000/docs
echo.
echo   Press Ctrl+C to stop the server
echo.

python -m uvicorn api.main:app --reload --port 8000 --host 0.0.0.0
