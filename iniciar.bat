@echo off
REM pythonw (con "w") abre la app SIN ventana negra de consola.
cd /d "%~dp0"
start "" .venv\Scripts\pythonw.exe -m fmsoundpad
