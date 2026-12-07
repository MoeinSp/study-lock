@echo off
cd /d "%~dp0"
where python >nul 2>nul && (
  python "%~dp0app\main.py"
  exit /b
)
where py >nul 2>nul && (
  py "%~dp0app\main.py"
  exit /b
)
echo Python peyda nashod.
pause
