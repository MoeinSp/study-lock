@echo off
setlocal
cd /d "%~dp0"

echo === [1/3] Install Python deps ===
python -m pip install -r requirements.txt -q
if errorlevel 1 goto :fail

echo === [2/3] Build portable app (PyInstaller) ===
python -m PyInstaller build.spec --noconfirm
if errorlevel 1 goto :fail

if exist "installer\assets\studylock.ico" (
  copy /Y "installer\assets\studylock.ico" "dist\StudyLock\studylock.ico" >nul
)

echo === [3/3] Build Windows installer (Inno Setup) ===
set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=C:\Program Files\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" (
  echo Inno Setup not found. Install with: winget install JRSoftware.InnoSetup
  goto :fail
)
"%ISCC%" "installer\study-lock.iss"
if errorlevel 1 goto :fail

echo.
echo DONE
echo   Portable:  dist\StudyLock\StudyLock.exe
echo   Installer: dist\StudyLock-Setup-1.0.0.exe
echo.
exit /b 0

:fail
echo BUILD FAILED
exit /b 1
