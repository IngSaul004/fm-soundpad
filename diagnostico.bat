@echo off
REM Muestra en vivo lo que manda el FM-1 (teclas, perillas...). Ctrl+C para salir.
cd /d "%~dp0"
.venv\Scripts\python -m fmsoundpad devices
echo.
.venv\Scripts\python -m fmsoundpad monitor
pause
