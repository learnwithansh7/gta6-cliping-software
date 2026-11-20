@echo off
setlocal enabledelayedexpansion

echo ============================================================
echo               GTA CLIPPER - AI Short Video Generator
echo ============================================================
echo.

:: 1. Check FFmpeg
where ffmpeg >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] FFmpeg is NOT installed or not on your system PATH!
    echo.
    echo Please install FFmpeg on Windows using:
    echo     winget install Gyan.FFmpeg
    echo.
    echo After installing, restart this terminal and run run.bat again.
    pause
    exit /b 1
)

echo [OK] FFmpeg found!

:: 2. Check Python Virtual Environment
if not exist "%~dp0backend\venv\Scripts\python.exe" (
    echo [ERROR] Python virtual environment not found in backend\venv!
    echo Please create it first:
    echo     python -m venv backend\venv
    echo     .\backend\venv\Scripts\pip install -r backend\requirements.txt
    pause
    exit /b 1
)

:: 3. Set Working Directory
cd /d "%~dp0"

echo [INFO] Starting GTA Clipper Web Application on http://localhost:8000...
echo [INFO] Press Ctrl+C in this window to stop the server.
echo.

:: Open default browser after a 2-second delay in background
start "" /b cmd /c "timeout /t 2 /nobreak >nul & start http://localhost:8000"

:: Start Uvicorn Server serving both FastAPI backend and React frontend (0.0.0.0 allows tunnels & all hosts)
"%~dp0backend\venv\Scripts\python.exe" -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload-dir "%~dp0backend\app"

pause
