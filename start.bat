@echo off
title PhantomScript Launcher

echo ==============================================
echo        PhantomScript Teleprompter
echo ==============================================
echo.

:: 1. Check if Python is installed
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python was not found on your system!
    echo.
    echo PhantomScript requires Python to run.
    echo 1. Download Python from: https://www.python.org/downloads/
    echo 2. Run the installer.
    echo 3. IMPORTANT: On the very first screen of the installer,
    echo    make sure to check the box "Add Python.exe to PATH".
    echo.
    echo After installing Python, restart this file: start.bat
    echo.
    pause
    exit /b
)

:: 2. Check if virtual environment exists and is valid
if exist ".venv\" (
    .venv\Scripts\python.exe -c "pass" >nul 2>&1
    if errorlevel 1 (
        echo [INFO] Virtual environment is broken ^(likely copied from another PC^). Recreating...
        rmdir /s /q .venv
    )
)

if not exist ".venv\" (
    echo [1/2] First time setup... Creating virtual environment...
    python -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Failed to create virtual environment.
        pause
        exit /b
    )
    
    echo [2/2] Installing dependencies ^(this will take about a minute^)...
    call .venv\Scripts\activate.bat
    python -m pip install --upgrade pip >nul 2>&1
    python -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [ERROR] Failed to install dependencies. Check your internet connection.
        pause
        exit /b
    )
    echo Setup completed successfully!
    echo.
) else (
    rem If environment already exists, just activate it
    call .venv\Scripts\activate.bat
)

:: 3. Launch the application
echo Launching application...
cscript //nologo Launch.vbs
exit
