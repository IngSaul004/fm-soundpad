"""Pruebas de la interfaz sin pantalla (Qt "offscreen").

Reproduce el bug de las tarjetas encimadas: reconstruir los pads mientras la
pestaña está oculta y luego volver a ella.
"""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")


@pytest.fixture
def window(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    from fmsoundpad import config as cfgmod
    from fmsoundpad.demo_sounds import default_keys, write_demo_sounds
    from fmsoundpad.engine import Engine
    from fmsoundpad.ui.main_window import MainWindow

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    cfg = cfgmod.load()
    cfg["keys"] = default_keys(write_demo_sounds(tmp_path / "sounds"))
    w = MainWindow(cfg, Engine(cfg))
    w.updates_timer.stop()
    w.fast.stop()
    w.slow.stop()
    w.resize(1080, 700)
    w.show()
    app.processEvents()
    yield w, app
    w._quitting = True
    w.tray.hide()
    w.close()


def overlapping(cards):
    rects = [c.geometry() for c in cards]
    return [(i, j) for i in range(len(rects)) for j in range(i + 1, len(rects)) if rects[i].intersects(rects[j])]


def settle(app, n=5):
    for _ in range(n):
        app.processEvents()


def test_pads_dont_overlap_after_refresh_on_hidden_tab(window):
    w, app = window
    w.go(2)  # pestaña Ajustes: Soundpad queda oculta
    settle(app)
    w.save_and_refresh()  # reconstruye las tarjetas con la pestaña oculta (el bug)
    settle(app)
    w.go(0)
    settle(app)
    cards = w.pages[0].grid.cards()
    assert len(cards) == 7  # 6 pads + "Nuevo pad"
    assert all(c.isVisible() and c.width() > 0 for c in cards)
    assert overlapping(cards) == []


def test_presets_dont_overlap_and_reflow_on_resize(window):
    w, app = window
    w.go(0)
    settle(app)
    w.save_and_refresh()
    w.go(1)
    settle(app)
    cards = w.pages[1].presets_grid.cards()
    assert overlapping(cards) == []
    w.resize(860, 600)  # ventana angosta: menos columnas, sin encimarse
    settle(app)
    assert overlapping(cards) == []
    assert len({c.y() for c in cards}) >= 2  # se acomodaron en más filas
