"""Piezas reutilizables de la interfaz: tarjetas, medidor de nivel y diálogos."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QSlider, QSpinBox, QVBoxLayout, QWidget,
)

from ..config import note_label
from . import style


def repolish(w: QWidget) -> None:
    """Qt no recalcula el estilo cuando cambias una 'property'; hay que pedírselo."""
    w.style().unpolish(w)
    w.style().polish(w)


def flash(w: QWidget, ms: int = 220) -> None:
    """Ilumina un widget un instante (cuando tocas su tecla en el FM-1)."""
    w.setProperty("flash", True)
    repolish(w)

    def off():
        w.setProperty("flash", False)
        repolish(w)

    QTimer.singleShot(ms, off)


class LevelMeter(QWidget):
    """Barra de nivel con caída suave (como los medidores de OBS)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._value = 0.0
        self.setMinimumHeight(10)
        self.setMaximumHeight(10)

    def set_level(self, v: float) -> None:
        # Sube rápido, baja despacio: así el ojo alcanza a leerlo.
        v = max(0.0, min(1.0, v))
        self._value = v if v > self._value else self._value * 0.85
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect())
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(style.BORDER))
        p.drawRoundedRect(r, 5, 5)
        if self._value > 0.002:
            w = r.width() * min(1.0, self._value ** 0.5)  # raíz = más parecido al oído
            color = style.OK if self._value < 0.5 else style.WARN if self._value < 0.9 else style.ERR
            p.setBrush(QColor(color))
            p.drawRoundedRect(QRectF(0, 0, w, r.height()), 5, 5)


class ClickableCard(QFrame):
    clicked = Signal()
    rightClicked = Signal(object)  # posición global

    def __init__(self, obj_name: str = "card", parent=None):
        super().__init__(parent)
        self.setObjectName(obj_name)
        self.setCursor(Qt.PointingHandCursor)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()
        elif e.button() == Qt.RightButton:
            self.rightClicked.emit(e.globalPosition().toPoint())
        super().mouseReleaseEvent(e)


class PadCard(ClickableCard):
    """Tarjeta de un pad del soundpad: tecla, nombre y modo."""

    MODE_LABELS = {"oneshot": "Una vez", "toggle": "Encender/apagar", "hold": "Mantener"}

    def __init__(self, note: int, binding: dict, parent=None):
        super().__init__("card", parent)
        self.note = note
        self.setFixedSize(190, 120)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        top = QHBoxLayout()
        badge = QLabel(f"🎹 {note_label(note)}")
        badge.setObjectName("keyBadge")
        top.addWidget(badge)
        top.addStretch()
        edit = QLabel("⋯")
        edit.setObjectName("muted")
        edit.setToolTip("Clic derecho para editar")
        top.addWidget(edit)
        lay.addLayout(top)
        lay.addStretch()
        name = QLabel(_pad_name(binding))
        name.setObjectName("padName")
        name.setWordWrap(True)
        lay.addWidget(name)
        chip = QLabel(self.MODE_LABELS.get(binding.get("mode", "oneshot"), "Una vez"))
        chip.setObjectName("chip")
        chip.setMaximumWidth(chip.sizeHint().width() + 4)
        lay.addWidget(chip)
        self.setToolTip("Clic: probar sonido · Clic derecho: editar / borrar")


def _pad_name(b: dict) -> str:
    return b.get("name") or Path(b.get("file", "?")).stem


class AddCard(ClickableCard):
    def __init__(self, text: str = "＋  Nuevo pad", parent=None):
        super().__init__("addCard", parent)
        self.setFixedSize(190, 120)
        lay = QVBoxLayout(self)
        lbl = QLabel(text)
        lbl.setAlignment(Qt.AlignCenter)
        lbl.setObjectName("muted")
        lbl.setStyleSheet("font-size: 15px;")
        lay.addWidget(lbl)


class PresetCard(ClickableCard):
    assignClicked = Signal()

    def __init__(self, name: str, icon: str, key: int | None, parent=None):
        super().__init__("card", parent)
        self.preset = name
        self.setFixedSize(170, 150)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 14, 14, 12)
        ic = QLabel(icon)
        ic.setObjectName("bigIcon")
        lay.addWidget(ic)
        lbl = QLabel(name.capitalize())
        lbl.setObjectName("padName")
        lay.addWidget(lbl)
        lay.addStretch()
        btn = QPushButton(f"🎹 {note_label(key)}" if key is not None else "Asignar tecla")
        btn.setObjectName("small")
        btn.setCursor(Qt.PointingHandCursor)
        btn.clicked.connect(self.assignClicked.emit)
        lay.addWidget(btn)

    def set_active(self, active: bool) -> None:
        if self.property("active") != active:
            self.setProperty("active", active)
            repolish(self)


# ------------------------------------------------------------------- diálogos
class LearnDialog(QDialog):
    """'Presiona una tecla en tu FM-1'. Es el famoso 'MIDI Learn'.

    El motor nos avisa de la tecla desde OTRO hilo; por eso llega como señal
    (`learned`), y Qt la entrega de forma segura en el hilo de la interfaz.
    """

    learned = Signal(int)

    def __init__(self, engine, title: str, parent=None):
        super().__init__(parent)
        self.engine = engine
        self.note: int | None = None
        self.setWindowTitle(title)
        self.setMinimumWidth(380)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 24, 24, 20)
        lay.setSpacing(12)
        big = QLabel("🎹")
        big.setAlignment(Qt.AlignCenter)
        big.setStyleSheet("font-size: 48px;")
        lay.addWidget(big)
        t = QLabel("Presiona una tecla en tu FM-1")
        t.setAlignment(Qt.AlignCenter)
        t.setObjectName("padName")
        lay.addWidget(t)
        connected = engine.midi_name is not None
        hint = QLabel(
            "Esperando…" if connected else "⚠️ El FM-1 no está conectado. Puedes escribir el número de nota abajo."
        )
        hint.setObjectName("hint")
        hint.setAlignment(Qt.AlignCenter)
        hint.setWordWrap(True)
        lay.addWidget(hint)

        manual = QHBoxLayout()
        manual.addWidget(QLabel("o número de nota:"))
        self.spin = QSpinBox()
        self.spin.setRange(0, 127)
        self.spin.setValue(60)
        self.spin.setButtonSymbols(QSpinBox.NoButtons)
        manual.addWidget(self.spin)
        use = QPushButton("Usar")
        use.clicked.connect(lambda: self._done(self.spin.value()))
        manual.addWidget(use)
        lay.addLayout(manual)

        cancel = QPushButton("Cancelar")
        cancel.clicked.connect(self.reject)
        lay.addWidget(cancel)

        self.learned.connect(self._done)
        engine.dispatcher.learn_callback = self.learned.emit

    def _done(self, note: int) -> None:
        self.note = note
        self.accept()

    def done(self, r):  # se llama al aceptar o cancelar: dejamos de "escuchar"
        self.engine.dispatcher.learn_callback = None
        super().done(r)


class PadEditDialog(QDialog):
    """Crear o editar un pad: archivo, nombre, modo y volumen."""

    def __init__(self, engine, note: int, binding: dict | None, parent=None):
        super().__init__(parent)
        self.engine = engine
        self.note = note
        b = dict(binding or {"action": "sound", "mode": "oneshot", "gain": 1.0})
        self.setWindowTitle("Editar pad" if binding else "Nuevo pad")
        self.setMinimumWidth(460)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 22, 24, 20)
        lay.setSpacing(10)

        keyrow = QHBoxLayout()
        self.key_lbl = QLabel()
        self.key_lbl.setObjectName("keyBadge")
        keyrow.addWidget(QLabel("Tecla:"))
        keyrow.addWidget(self.key_lbl)
        keyrow.addStretch()
        change = QPushButton("Cambiar tecla")
        change.setObjectName("small")
        change.clicked.connect(self._relearn)
        keyrow.addWidget(change)
        lay.addLayout(keyrow)
        self._update_key()

        lay.addWidget(_section("SONIDO"))
        filerow = QHBoxLayout()
        self.file = QLineEdit(b.get("file", ""))
        self.file.setPlaceholderText("Elige un archivo .wav, .mp3, .ogg o .flac")
        filerow.addWidget(self.file)
        browse = QPushButton("Buscar…")
        browse.clicked.connect(self._browse)
        filerow.addWidget(browse)
        lay.addLayout(filerow)

        self.name = QLineEdit(b.get("name", ""))
        self.name.setPlaceholderText("Nombre (opcional)")
        lay.addWidget(self.name)

        lay.addWidget(_section("CÓMO SUENA"))
        self.mode = QComboBox()
        for key, label in [
            ("oneshot", "Una vez — suena completo al tocar"),
            ("toggle", "Encender/apagar — ideal para música de fondo"),
            ("hold", "Mantener — suena mientras dejas presionada la tecla"),
        ]:
            self.mode.addItem(label, key)
        self.mode.setCurrentIndex(max(0, self.mode.findData(b.get("mode", "oneshot"))))
        lay.addWidget(self.mode)

        volrow = QHBoxLayout()
        volrow.addWidget(QLabel("Volumen"))
        self.gain = QSlider(Qt.Horizontal)
        self.gain.setRange(0, 150)
        self.gain.setValue(int(float(b.get("gain", 1.0)) * 100))
        self.gain_lbl = QLabel()
        self.gain.valueChanged.connect(lambda v: self.gain_lbl.setText(f"{v}%"))
        self.gain_lbl.setText(f"{self.gain.value()}%")
        volrow.addWidget(self.gain)
        volrow.addWidget(self.gain_lbl)
        lay.addLayout(volrow)

        self.error = QLabel("")
        self.error.setStyleSheet(f"color: {style.ERR};")
        lay.addWidget(self.error)

        btns = QHBoxLayout()
        btns.addStretch()
        cancel = QPushButton("Cancelar")
        cancel.clicked.connect(self.reject)
        ok = QPushButton("Guardar")
        ok.setObjectName("primary")
        ok.clicked.connect(self._save)
        btns.addWidget(cancel)
        btns.addWidget(ok)
        lay.addLayout(btns)

    def _update_key(self):
        self.key_lbl.setText(f"🎹 {note_label(self.note)}  (nota {self.note})")

    def _relearn(self):
        d = LearnDialog(self.engine, "Cambiar tecla", self)
        if d.exec() and d.note is not None:
            self.note = d.note
            self._update_key()

    def _browse(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Elegir sonido", str(Path.home()), "Audio (*.wav *.mp3 *.ogg *.flac *.aiff)"
        )
        if path:
            self.file.setText(path)
            if not self.name.text():
                self.name.setText(Path(path).stem)

    def _save(self):
        f = self.file.text().strip()
        if not f:
            self.error.setText("Elige un archivo de sonido.")
            return
        try:
            self.engine.sounds.get(f)  # lo cargamos ya: si falla, lo sabemos ahora
        except Exception as e:
            self.error.setText(f"No pude abrir ese archivo: {e}")
            return
        self.result_binding = {
            "action": "sound",
            "file": f,
            "name": self.name.text().strip() or Path(f).stem,
            "mode": self.mode.currentData(),
            "gain": round(self.gain.value() / 100, 2),
        }
        self.accept()


def _section(text: str) -> QLabel:
    lbl = QLabel(text)
    lbl.setObjectName("section")
    return lbl
