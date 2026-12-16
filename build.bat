@echo off
rem Build Xiaohei Desktop Pet into a folder exe (faster startup, recommended)
rem Output: dist\XiaoheiPet\XiaoheiPet.exe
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

"%PYEX%" -m PyInstaller --noconsole --onedir --name XiaoheiPet --icon "assets/xiaohei.ico" --add-data "assets;assets" --clean pet.py
if errorlevel 1 (
    echo.
    echo [ERROR] Build failed. Check the messages above.
    pause
    exit /b 1
)

echo.
echo Build done! Output: dist\XiaoheiPet\XiaoheiPet.exe
echo Zip the entire dist\XiaoheiPet\ folder to share with other Windows PCs.
pause
endlocal
