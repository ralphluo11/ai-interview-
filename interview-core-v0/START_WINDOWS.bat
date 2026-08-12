@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%CD%\src"

if exist ".venv\Scripts\python.exe" (
  set "PYTHON_CMD=.venv\Scripts\python.exe"
) else (
  set "PYTHON_CMD=python"
)

start "AI UX Interview Server" cmd /k "%PYTHON_CMD% -m ai_ux_core.web"
timeout /t 2 /nobreak >nul
start "" "http://127.0.0.1:8000/?debug=1"
endlocal
