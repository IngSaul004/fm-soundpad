@echo off
REM Crea un entorno virtual (.venv) e instala todo. Solo se corre una vez.
REM Un "entorno virtual" es una carpeta con su propio Python y librerias:
REM asi este proyecto no choca con otros programas de tu PC.
cd /d "%~dp0"
py -3.12 --version >nul 2>&1
if errorlevel 1 (
    echo.
    echo [X] No encontre Python 3.12.
    echo     Instalalo desde https://www.python.org/downloads/release/python-3128/
    echo     y marca "Add python.exe to PATH" en el instalador.
    pause
    exit /b 1
)
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -r requirements.txt
if errorlevel 1 (
    echo [X] Fallo la instalacion. Copia el error y pasamelo.
    pause
    exit /b 1
)
echo.
echo [OK] Listo. Ahora abre iniciar.bat
pause
