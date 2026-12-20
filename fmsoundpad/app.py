"""Punto de arranque de la interfaz gráfica."""

from __future__ import annotations

import sys
import traceback

SINGLE_INSTANCE_KEY = "fm-soundpad-single-instance"


def _already_running() -> bool:
    """Si la app ya está abierta (p. ej. arrancó con Windows), le pedimos que se muestre
    y salimos. Dos copias pelearían por el FM-1 y por el micrófono."""
    from PySide6.QtNetwork import QLocalSocket

    sock = QLocalSocket()
    sock.connectToServer(SINGLE_INSTANCE_KEY)
    if sock.waitForConnected(300):
        sock.write(b"show")
        sock.flush()
        sock.waitForBytesWritten(300)
        sock.disconnectFromServer()
        return True
    return False


def _listen_for_second_instance(win) -> None:
    from PySide6.QtNetwork import QLocalServer

    QLocalServer.removeServer(SINGLE_INSTANCE_KEY)  # limpia restos si la app se cerró mal
    server = QLocalServer(win)
    server.listen(SINGLE_INSTANCE_KEY)

    def on_conn():
        conn = server.nextPendingConnection()
        conn.waitForReadyRead(300)
        win.show_normal()
        conn.deleteLater()

    server.newConnection.connect(on_conn)


def run_gui(minimized: bool = False) -> int:
    from PySide6.QtWidgets import QApplication, QMessageBox

    from . import config as cfgmod
    from . import system
    from .demo_sounds import default_keys, write_demo_sounds
    from .engine import Engine
    from .ui.main_window import MainWindow
    from .ui.style import QSS

    system.setup_logging()
    app = QApplication(sys.argv)
    app.setApplicationName("FM Soundpad")
    if _already_running():
        return 0
    # Sin esto, al ocultar la ventana en la bandeja Qt pensaría que "ya no hay
    # ventanas" y cerraría la app. Queremos que siga viva en segundo plano.
    app.setQuitOnLastWindowClosed(False)
    app.setStyleSheet(QSS)

    def excepthook(kind, value, tb):
        # Un error inesperado no debe cerrar la app en silencio: lo guardamos y avisamos.
        text = "".join(traceback.format_exception(kind, value, tb))
        print(text)
        QMessageBox.critical(None, "FM Soundpad — error",
                             f"{value}\n\nDetalles en:\n{system.log_path()}")

    sys.excepthook = excepthook

    first_run = not cfgmod.config_path().exists()
    cfg = cfgmod.load()
    if first_run:
        try:
            cfg["keys"] = default_keys(write_demo_sounds(cfgmod.config_dir() / "sounds"))
        except Exception as e:
            print(f"No pude crear los sonidos de ejemplo: {e}")
        cfgmod.save(cfg)

    engine = Engine(cfg)
    engine.preload_sounds()
    win = MainWindow(cfg, engine)
    _listen_for_second_instance(win)
    win.start_audio()
    if (minimized or cfg.get("start_minimized")) and not first_run:
        win.tray.showMessage("FM Soundpad", "Funcionando en segundo plano.", win.windowIcon(), 2500)
    else:
        win.show()
        if first_run:
            win.maybe_onboard()
    return app.exec()


def selftest(report_path: str | None = None) -> int:
    """Prueba que TODAS las piezas carguen dentro del .exe empaquetado.

    PyInstaller a veces olvida incluir un archivo (una DLL, un módulo que se carga
    "por nombre"). Los programas compilados fallan así, en silencio, en la PC del
    usuario. Con esto GitHub lo detecta ANTES de publicar.
    """
    import os

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    lines, ok = [], True

    def check(name, fn):
        nonlocal ok
        try:
            lines.append(f"OK   {name}: {fn()}")
        except Exception as e:
            ok = False
            lines.append(f"FAIL {name}: {e!r}")

    import numpy as np

    def fx():
        from .config import DEFAULT_PRESETS
        from .voice import VoiceProcessor
        v = VoiceProcessor(DEFAULT_PRESETS)
        for name in DEFAULT_PRESETS:
            v.set_preset(name)
            v.process(np.zeros(512, np.float32))
        return f"{len(DEFAULT_PRESETS)} presets"

    def audio():
        import sounddevice as sd
        return f"PortAudio {sd.get_portaudio_version()[1]}"

    def midi():
        import mido
        mido.set_backend("mido.backends.rtmidi", load=True)
        return f"{len(mido.get_input_names())} puertos"

    def sounds():
        import tempfile
        from pathlib import Path
        from .demo_sounds import write_demo_sounds
        from .sounds import load_sound
        paths = write_demo_sounds(Path(tempfile.mkdtemp()))
        return f"{len(paths)} sonidos, {load_sound(next(iter(paths.values()))).shape}"

    def gui():
        from PySide6.QtWidgets import QApplication
        from . import config as cfgmod
        from .engine import Engine
        from .ui.main_window import MainWindow
        app = QApplication.instance() or QApplication([])
        cfg = cfgmod.load()
        w = MainWindow(cfg, Engine(cfg))
        w.updates_timer.stop()
        return f"ventana {w.width()}x{w.height()}"

    for name, fn in [("efectos", fx), ("audio", audio), ("midi", midi), ("sonidos", sounds), ("interfaz", gui)]:
        check(name, fn)
    text = "\n".join(lines) + f"\nRESULTADO: {'OK' if ok else 'FALLO'}\n"
    if report_path:
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(text)
    else:
        print(text)
    return 0 if ok else 1
