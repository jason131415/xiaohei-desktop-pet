@echo off
rem Build Xiaohei Desktop Pet into a single standalone .exe file
rem Output: dist\XiaoheiPet.exe
setlocal
cd /d "%~dp0"
if exist "%~dp0.venv\Scripts\python.exe" (
    set "PYEX=%~dp0.venv\Scripts\python.exe"
) else (
    set "PYEX=python"
)

"%PYEX%" -m PyInstaller --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] PyInstaller is not installed. Please run:
    echo     "%PYEX%" -m pip install pyinstaller
    pause
    exit /b 1
)

"%PYEX%" -m PyInstaller --noconsole --onefile --name XiaoheiPet --icon "assets/xiaohei.ico" --add-data "assets;assets" --clean pet.py
if errorlevel 1 (
    echo.
    echo [ERROR] Build failed. Check the messages above.
    pause
    exit /b 1
)

echo.
echo Build done! Single-file exe output: dist\XiaoheiPet.exe
pause
endlocal
