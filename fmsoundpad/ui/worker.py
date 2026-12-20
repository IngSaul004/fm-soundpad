"""Ejecuta una función lenta (descargas) en otro hilo sin congelar la ventana.

REGLA de Qt: solo el hilo principal puede tocar widgets. El trabajador nunca toca
la interfaz: emite SEÑALES (progreso, terminado, error) y Qt las entrega en el
hilo principal, donde sí podemos actualizar barras y botones.
"""

from __future__ import annotations

import traceback

from PySide6.QtCore import QThread, Signal


class Worker(QThread):
    progress = Signal(int, int)  # bytes hechos, total
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, fn, *args, with_progress: bool = False, parent=None):
        super().__init__(parent)
        self.fn = fn
        self.args = args
        self.with_progress = with_progress

    def run(self):
        try:
            if self.with_progress:
                result = self.fn(*self.args, progress=self.progress.emit)
            else:
                result = self.fn(*self.args)
            self.done.emit(result)
        except Exception as e:
            traceback.print_exc()
            self.failed.emit(str(e))
