@echo off
setlocal EnableDelayedExpansion

echo ============================================================
echo  PunkyCam Build
echo ============================================================
echo.

:: Ensure venv is present
if not exist venv\Scripts\activate.bat (
    echo ERROR: Virtual environment not found.
    echo Please run setup.bat first.
    pause
    exit /b 1
)

call venv\Scripts\activate.bat

:: Ensure pyinstaller is available
pyinstaller --version >nul 2>&1
if errorlevel 1 (
    echo Installing PyInstaller...
    pip install pyinstaller
)

:: Clean previous build
echo Cleaning previous build artifacts...
if exist dist\punkycam.exe del /f dist\punkycam.exe
if exist build rmdir /s /q build

echo.
echo Building punkycam.exe ...
echo (This may take a minute or two)
echo.

pyinstaller punkycam.spec --noconfirm

if errorlevel 1 (
    echo.
    echo ERROR: Build failed. Check output above.
    pause
    exit /b 1
)

echo.
echo ============================================================
echo  Build successful!
echo  Output: dist\punkycam.exe
echo ============================================================
echo.
echo You can distribute dist\punkycam.exe as a standalone binary.
echo Users will still need the OBS Virtual Camera driver installed.
echo.
pause
