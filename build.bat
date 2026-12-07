@echo off
cd /d "%~dp0"
pip install -r requirements.txt
pyinstaller build.spec --noconfirm
echo.
echo Done: dist\StudyLock\StudyLock.exe
pause
