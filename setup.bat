@echo off
setlocal EnableDelayedExpansion

echo ============================================================
echo  PunkyCam Setup
echo ============================================================
echo.

:: Check Python version
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found in PATH.
    echo Please install Python 3.11+ from https://python.org
    pause
    exit /b 1
)

for /f "tokens=2 delims= " %%v in ('python --version 2^>^&1') do set PYVER=%%v
echo Found Python %PYVER%

:: Create venv
echo.
echo [1/5] Creating virtual environment...
if exist venv (
    echo   venv already exists, skipping creation.
) else (
    python -m venv venv
    if errorlevel 1 (
        echo ERROR: Failed to create virtual environment.
        pause
        exit /b 1
    )
    echo   Done.
)

:: Activate venv
call venv\Scripts\activate.bat

:: Upgrade pip
echo.
echo [2/5] Upgrading pip...
python -m pip install --upgrade pip --quiet

:: Install requirements
echo.
echo [3/5] Installing dependencies...
pip install -r requirements.txt
if errorlevel 1 (
    echo ERROR: Failed to install some dependencies.
    echo Check the output above for details.
    pause
    exit /b 1
)

:: Try to install dxcam (optional, may fail on some systems)
echo.
echo [4/5] Attempting to install dxcam (optional, Windows 10/11 only)...
pip install dxcam >nul 2>&1
if errorlevel 1 (
    echo   dxcam installation failed - mss will be used as fallback.
    echo   This is OK; mss is fully functional.
) else (
    echo   dxcam installed successfully.
)

echo.
echo [5/5] Setup complete!
echo.
echo ============================================================
echo  IMPORTANT: Virtual Camera Driver Required
echo ============================================================
echo.
echo  PunkyCam needs a virtual webcam driver to expose the
echo  screen capture as a camera device.
echo.
echo  OPTION A (Recommended): OBS Studio
echo  -----------------------------------------------
echo  1. Download OBS Studio from: https://obsproject.com
echo  2. Install it (full install, not portable)
echo  3. Open OBS Studio once
echo  4. From the Tools menu, click "Start Virtual Camera"
echo  5. You can then close OBS - the virtual cam driver stays
echo     installed and pyvirtualcam can use it independently.
echo.
echo  OPTION B: OBS-VirtualCam standalone plugin
echo  -----------------------------------------------
echo  Download from: https://github.com/Fenrirthviti/obs-virtual-cam
echo  (follow its installation instructions)
echo.
echo  After installing the driver, run PunkyCam:
echo    venv\Scripts\python.exe main.py
echo.
echo  Or build the .exe:
echo    build.bat
echo.
pause
