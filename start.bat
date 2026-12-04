@echo off
cd /d "%~dp0"
title PhantomScript Launcher

echo ==============================================
echo        PhantomScript Teleprompter
echo ==============================================
echo.

:: 1. Fast path: if valid .venv already exists, launch immediately
if exist ".venv\Scripts\pythonw.exe" (
    ".venv\Scripts\python.exe" -c "pass" >nul 2>&1
    if not errorlevel 1 (
        echo Launching application...
        cscript //nologo Launch.vbs
        exit /b 0
    )
    echo [INFO] Virtual environment is broken ^(likely copied from another PC^). Recreating...
    rmdir /s /q ".venv"
) else if exist ".venv\" (
    echo [INFO] Virtual environment is incomplete. Recreating...
    rmdir /s /q ".venv"
)

:: 2. Check if system Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python was not found on your system!
    echo.
    echo PhantomScript requires Python 3.10+ to run.
    echo 1. Download Python from: https://www.python.org/downloads/
    echo 2. Run the installer.
    echo 3. IMPORTANT: On the very first screen of the installer,
    echo    make sure to check the box "Add Python.exe to PATH".
    echo.
    echo After installing Python, restart this file: start.bat
    echo.
    pause
    exit /b 1
)

:: 3. First-time environment creation
echo [1/2] First time setup... Creating virtual environment...
python -m venv .venv
if errorlevel 1 (
    echo [ERROR] Failed to create virtual environment.
    pause
    exit /b 1
)

echo [2/2] Installing dependencies ^(this will take about a minute^)...
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul 2>&1
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Failed to install dependencies. Check your internet connection.
    pause
    exit /b 1
)
echo Setup completed successfully!
echo.

echo Launching application...
cscript //nologo Launch.vbs
exit /b 0
