# Receta de PyInstaller: cómo convertir el proyecto en "FM Soundpad.exe".
# Se ejecuta en GitHub Actions:  pyinstaller packaging/fmsoundpad.spec
#
# Elegimos modo "carpeta" (onedir) y NO "un solo .exe" (onefile) porque:
#   - onefile se descomprime en una carpeta temporal CADA vez que lo abres (arranque lento)
#   - los antivirus desconfían mucho más de los onefile
# El instalador (Inno Setup) se encarga de que para ti sea "un solo archivo" igual.

import os

from PyInstaller.utils.hooks import collect_all, collect_submodules

HERE = SPECPATH  # carpeta de este .spec (variable que pone PyInstaller)
ROOT = os.path.dirname(HERE)

datas, binaries, hiddenimports = [], [], []

# pedalboard trae librerías nativas (C++); collect_all se asegura de incluirlas todas.
for pkg in ("pedalboard",):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

# mido carga su backend "por nombre" (texto), así que PyInstaller no lo ve solo.
hiddenimports += collect_submodules("mido.backends") + ["rtmidi"]

datas += [(os.path.join(ROOT, "fmsoundpad", "assets"), "fmsoundpad/assets")]

a = Analysis(
    [os.path.join(HERE, "launcher.py")],
    pathex=[ROOT],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["tkinter", "matplotlib", "PySide6.QtWebEngineCore", "PySide6.Qt3DCore"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="FM Soundpad",
    icon=os.path.join(HERE, "icon.ico"),
    console=False,  # app con ventana: sin consola negra
    upx=False,      # UPX comprime pero dispara falsos positivos de antivirus
)
coll = COLLECT(exe, a.binaries, a.datas, name="FM Soundpad", upx=False)
