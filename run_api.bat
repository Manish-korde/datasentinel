@echo off
cd /d "%~dp0"

if not exist "venv\Scripts\uvicorn.exe" (
    echo [ERROR] Virtual environment uvicorn not found at venv\Scripts\uvicorn.exe
    echo Create the venv and install dependencies from requirements.txt first.
    pause
    exit /b 1
)

echo Starting DataSentinel API...
echo Swagger Docs: http://127.0.0.1:8000/docs
echo Press Ctrl+C to stop.
echo.

"venv\Scripts\uvicorn.exe" backend.app.main:app --reload --host 127.0.0.1 --port 8000

echo.
pause
