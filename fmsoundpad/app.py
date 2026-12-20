"""Punto de arranque de la interfaz gráfica."""

from __future__ import annotations

import sys


def run_gui() -> int:
    from PySide6.QtWidgets import QApplication

    from . import config as cfgmod
    from .demo_sounds import default_keys, write_demo_sounds
    from .engine import Engine
    from .ui.main_window import MainWindow
    from .ui.style import QSS

    app = QApplication(sys.argv)
    app.setApplicationName("FM Soundpad")
    # Sin esto, al ocultar la ventana en la bandeja Qt pensaría que "ya no hay
    # ventanas" y cerraría la app. Queremos que siga viva en segundo plano.
    app.setQuitOnLastWindowClosed(False)
    app.setStyleSheet(QSS)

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
    win.start_audio()
    if cfg.get("start_minimized") and not first_run:
        win.tray.showMessage("FM Soundpad", "Funcionando en segundo plano.", win.windowIcon(), 2500)
    else:
        win.show()
    return app.exec()
