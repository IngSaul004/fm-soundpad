"""Todo lo que toca a Windows: VB-CABLE, actualizaciones, arrancar con Windows.

Estas funciones NO dependen de la interfaz. La interfaz las llama en un hilo
aparte (las descargas tardan) y solo muestra el progreso.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable

from . import __version__

REPO = "IngSaul004/fm-soundpad"
APP_NAME = "FMSoundpad"

# Descargas OFICIALES de VB-Audio (no redistribuimos su driver: lo baja el usuario).
VBCABLE_URLS = [
    "https://download.vb-audio.com/Download_CABLE/VBCABLE_Driver_Pack45.zip",
    "https://download.vb-audio.com/Download_CABLE/VBCABLE_Driver_Pack43.zip",
]

Progress = Callable[[int, int], None]  # (bytes descargados, total)


def is_frozen() -> bool:
    """True si corremos como .exe empaquetado (PyInstaller) y no como script."""
    return getattr(sys, "frozen", False)


def work_dir() -> Path:
    d = Path(tempfile.gettempdir()) / "fm-soundpad"
    d.mkdir(parents=True, exist_ok=True)
    return d


def download(url: str, dest: Path, progress: Progress | None = None) -> Path:
    req = urllib.request.Request(url, headers={"User-Agent": f"FM-Soundpad/{__version__}"})
    with urllib.request.urlopen(req, timeout=30) as r, open(dest, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while chunk := r.read(64 * 1024):
            f.write(chunk)
            done += len(chunk)
            if progress:
                progress(done, total)
    return dest


# ------------------------------------------------------------------ VB-CABLE
def vbcable_installed() -> bool:
    try:
        import sounddevice as sd
        return any("CABLE Input" in d["name"] for d in sd.query_devices())
    except Exception:
        return False


def download_vbcable(progress: Progress | None = None) -> Path:
    """Baja y descomprime VB-CABLE. Devuelve la ruta del instalador."""
    last_error = None
    for url in VBCABLE_URLS:
        try:
            zip_path = download(url, work_dir() / "vbcable.zip", progress)
            folder = work_dir() / "vbcable"
            with zipfile.ZipFile(zip_path) as z:
                z.extractall(folder)
            exe = "VBCABLE_Setup_x64.exe" if sys.maxsize > 2**32 else "VBCABLE_Setup.exe"
            found = next(folder.rglob(exe), None)
            if found:
                return found
            last_error = FileNotFoundError(f"No encontré {exe} dentro del zip")
        except Exception as e:  # probamos la siguiente URL
            last_error = e
    raise RuntimeError(f"No pude descargar VB-CABLE: {last_error}")


def run_as_admin(exe: Path) -> bool:
    """Abre un programa pidiendo permisos de administrador (la ventanita de UAC).

    Los drivers de audio SIEMPRE necesitan administrador. Usamos ShellExecute con
    el verbo "runas", que es exactamente lo que hace el clic derecho →
    "Ejecutar como administrador".
    """
    if sys.platform != "win32":
        return False
    import ctypes

    rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", str(exe), None, str(exe.parent), 1)
    return rc > 32  # según la documentación de Windows, > 32 = éxito


# ------------------------------------------------------------- actualizaciones
def _version_tuple(v: str) -> tuple:
    parts = []
    for p in v.lstrip("vV").split("."):
        num = "".join(ch for ch in p if ch.isdigit())
        parts.append(int(num or 0))
    return tuple(parts)


def is_newer(remote: str, local: str = __version__) -> bool:
    """'v0.10.0' > '0.9.0'. Ojo: comparar como TEXTO diría lo contrario ("1" < "9")."""
    return _version_tuple(remote) > _version_tuple(local)


def check_update() -> dict | None:
    """Pregunta a GitHub por la última versión publicada. None = estás al día."""
    url = f"https://api.github.com/repos/{REPO}/releases/latest"
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=10) as r:
        data = json.load(r)
    tag = data.get("tag_name", "")
    if not is_newer(tag):
        return None
    setup = next((a for a in data.get("assets", []) if a["name"].lower().endswith("setup.exe")), None)
    return {
        "version": tag,
        "notes": data.get("body", ""),
        "page": data.get("html_url"),
        "installer_url": setup["browser_download_url"] if setup else None,
    }


def download_installer(url: str, version: str, progress: Progress | None = None) -> Path:
    """Baja el instalador nuevo a una carpeta temporal. NO lo ejecuta.

    Separar "descargar" de "instalar" permite bajar la actualización mientras
    transmites y aplicarla después, en un momento que no te interrumpa.
    """
    dest = work_dir() / f"FM-Soundpad-Setup-{version}.exe"
    if not dest.exists():
        tmp = dest.with_suffix(".part")
        download(url, tmp, progress)
        tmp.replace(dest)  # solo queda con nombre final si se bajó COMPLETO
    return dest


def run_installer(exe: Path, reopen: bool = True) -> None:
    """/SILENT: instala sin preguntar. Con reopen, el instalador reabre la app al terminar."""
    args = [str(exe), "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART"]
    if reopen:
        args.append("/REOPEN")  # parámetro propio, lo lee installer.iss
    subprocess.Popen(args)


# ------------------------------------------------------- arrancar con Windows
_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def autostart_command() -> str:
    if is_frozen():
        return f'"{sys.executable}" --minimized'
    pyw = Path(sys.executable).with_name("pythonw.exe")
    return f'"{pyw}" -m fmsoundpad --minimized'


def get_autostart() -> bool:
    if sys.platform != "win32":
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as k:
            winreg.QueryValueEx(k, APP_NAME)
            return True
    except OSError:
        return False


def set_autostart(enabled: bool) -> None:
    """Agrega/quita la app de HKCU\\...\\Run. Es por usuario: no necesita administrador."""
    if sys.platform != "win32":
        return
    import winreg

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if enabled:
            winreg.SetValueEx(k, APP_NAME, 0, winreg.REG_SZ, autostart_command())
        else:
            try:
                winreg.DeleteValue(k, APP_NAME)
            except OSError:
                pass


def open_url(url: str) -> None:
    import webbrowser
    webbrowser.open(url)


def log_path() -> Path:
    from .config import config_dir
    return config_dir() / "fm-soundpad.log"


def setup_logging() -> None:
    """Una app con ventana (sin consola) no tiene dónde imprimir: mandamos todo a un archivo.

    Si algo falla en tu PC, ese archivo es lo que me pasas para diagnosticar.
    """
    path = log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.stat().st_size > 1_000_000:
        path.unlink()  # que no crezca para siempre
    f = open(path, "a", encoding="utf-8", buffering=1)
    if sys.stdout is None or is_frozen():
        sys.stdout = f
    if sys.stderr is None or is_frozen():
        sys.stderr = f
    print(f"\n===== FM Soundpad {__version__} =====")


def env_info() -> str:
    return f"FM Soundpad {__version__} · Python {sys.version.split()[0]} · {sys.platform} · exe={is_frozen()}"

