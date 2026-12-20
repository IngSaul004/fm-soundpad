"""Ventana principal: barra lateral + 3 páginas (Soundpad, Voz, Ajustes) + bandeja del sistema."""

from __future__ import annotations

import os
import subprocess
import sys

from PySide6.QtCore import QEvent, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel,
    QMainWindow, QMenu, QMessageBox, QProgressBar, QPushButton, QScrollArea, QSlider,
    QStackedWidget, QSystemTrayIcon, QVBoxLayout, QWidget,
)

from .. import __version__, system
from .. import config as cfgmod
from ..config import PRESET_ICONS, note_label
from ..dispatcher import describe
from . import style
from .flow_layout import FlowLayout
from .worker import Worker
from .widgets import (
    AddCard, LearnDialog, LevelMeter, PadCard, PadEditDialog, PresetCard, flash,
)

CONTROLS = [
    ({"action": "mute"}, "🔇", "Silenciar micrófono"),
    ({"action": "voice_off"}, "✨", "Efectos on / off"),
    ({"action": "pitch", "step": 1}, "⬆️", "Subir tono (+1)"),
    ({"action": "pitch", "step": -1}, "⬇️", "Bajar tono (−1)"),
    ({"action": "stop_all"}, "⏹️", "Detener todos los sonidos"),
]


def make_icon() -> QIcon:
    """Ícono de la app (fmsoundpad/assets/icon.png). Si faltara, lo dibujamos con código."""
    from pathlib import Path

    png = Path(__file__).resolve().parent.parent / "assets" / "icon.png"
    if png.exists():
        return QIcon(str(png))
    pm = QPixmap(64, 64)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor(style.ACCENT))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(4, 4, 56, 56, 14, 14)
    p.setPen(QColor("white"))
    p.setFont(QFont("Segoe UI", 20, QFont.Bold))
    p.drawText(pm.rect(), Qt.AlignCenter, "FM")
    p.end()
    return QIcon(pm)


def page_header(title: str, subtitle: str) -> QWidget:
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 8)
    lay.setSpacing(2)
    t = QLabel(title)
    t.setObjectName("pageTitle")
    s = QLabel(subtitle)
    s.setObjectName("pageSub")
    s.setWordWrap(True)
    lay.addWidget(t)
    lay.addWidget(s)
    return w


def scroll(inner: QWidget) -> QScrollArea:
    sa = QScrollArea()
    sa.setWidgetResizable(True)
    sa.setWidget(inner)
    return sa


def find_key(keys: dict, match: dict) -> int | None:
    """Busca qué tecla tiene asignada exactamente esta acción."""
    for k, b in keys.items():
        if all(b.get(field) == value for field, value in match.items()):
            return int(k)
    return None


# ======================================================================= Soundpad
class SoundpadPage(QWidget):
    def __init__(self, win: "MainWindow"):
        super().__init__()
        self.win = win
        self.cards: dict[int, PadCard] = {}
        lay = QVBoxLayout(self)
        lay.setContentsMargins(32, 28, 32, 20)
        head = QHBoxLayout()
        head.addWidget(page_header(
            "Soundpad", "Toca una tecla del FM-1 para lanzar su sonido. Clic en una tarjeta para probarla."
        ), 1)
        stop = QPushButton("⏹  Detener todo")
        stop.clicked.connect(lambda: win.engine.mixer.stop_all())
        head.addWidget(stop, 0, Qt.AlignTop)
        lay.addLayout(head)

        inner = QWidget()
        self.flow = FlowLayout(inner)
        lay.addWidget(scroll(inner), 1)
        self.refresh()

    def refresh(self):
        self.flow.clear()
        self.cards = {}
        keys = self.win.cfg["keys"]
        pads = sorted((int(k), b) for k, b in keys.items() if b.get("action") == "sound")
        for note, b in pads:
            card = PadCard(note, b)
            card.clicked.connect(lambda n=note: self.win.preview(n))
            card.rightClicked.connect(lambda pos, n=note: self._menu(n, pos))
            self.flow.addWidget(card)
            self.cards[note] = card
        add = AddCard()
        add.clicked.connect(self._new_pad)
        self.flow.addWidget(add)

    def _new_pad(self):
        d = LearnDialog(self.win.engine, "Nuevo pad", self)
        if not d.exec() or d.note is None:
            return
        self._edit(d.note, None)

    def _edit(self, note: int, binding: dict | None):
        d = PadEditDialog(self.win.engine, note, binding, self)
        if d.exec():
            if binding and d.note != note:
                self.win.cfg["keys"].pop(str(note), None)
            if self.win.confirm_overwrite(d.note, ignore=note if binding else None):
                self.win.cfg["keys"][str(d.note)] = d.result_binding
                self.win.save_and_refresh()

    def _menu(self, note: int, pos):
        m = QMenu(self)
        m.addAction("▶  Probar", lambda: self.win.preview(note))
        m.addAction("✏️  Editar", lambda: self._edit(note, self.win.cfg["keys"][str(note)]))
        m.addSeparator()
        m.addAction("🗑️  Borrar", lambda: self._delete(note))
        m.exec(pos)

    def _delete(self, note: int):
        self.win.cfg["keys"].pop(str(note), None)
        self.win.save_and_refresh()

    def on_key(self, note: int):
        if note in self.cards:
            flash(self.cards[note])


# =========================================================================== Voz
class VoicePage(QWidget):
    def __init__(self, win: "MainWindow"):
        super().__init__()
        self.win = win
        self.preset_cards: dict[str, PresetCard] = {}
        outer = QVBoxLayout(self)
        outer.setContentsMargins(32, 28, 32, 20)
        outer.addWidget(page_header(
            "Voz", "Tu micrófono pasa por aquí antes de llegar a OBS. Elige un efecto o asígnalo a una tecla."
        ))

        content = QWidget()
        lay = QVBoxLayout(content)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)

        # --- panel de control rápido
        panel = QFrame()
        panel.setObjectName("panel")
        outer_pl = QVBoxLayout(panel)
        outer_pl.setContentsMargins(18, 14, 18, 14)
        outer_pl.setSpacing(12)
        # Fila 1: nivel del micrófono + tono
        pl = QHBoxLayout()
        pl.setSpacing(12)
        meter_box = QVBoxLayout()
        lbl = QLabel("Micrófono")
        lbl.setObjectName("muted")
        meter_box.addWidget(lbl)
        self.meter = LevelMeter()
        meter_box.addWidget(self.meter)
        pl.addLayout(meter_box, 1)
        self.pitch_lbl = QLabel("Tono: —")
        self.pitch_lbl.setMinimumWidth(80)
        pl.addWidget(self.pitch_lbl)
        down = QPushButton("−")
        down.setToolTip("Bajar tono")
        down.clicked.connect(lambda: self._pitch(-1))
        up = QPushButton("+")
        up.setToolTip("Subir tono")
        up.clicked.connect(lambda: self._pitch(1))
        pl.addWidget(down)
        pl.addWidget(up)
        outer_pl.addLayout(pl)
        # Fila 2: interruptores
        tl = QHBoxLayout()
        tl.setSpacing(10)
        self.fx_btn = QPushButton("✨ Efectos activos")
        self.fx_btn.setCheckable(True)
        self.fx_btn.clicked.connect(self._toggle_fx)
        tl.addWidget(self.fx_btn)
        self.listen_btn = QPushButton("🎧 Escucharme")
        self.listen_btn.setCheckable(True)
        self.listen_btn.setToolTip("Oír tu voz con efectos y los sonidos en tus audífonos")
        self.listen_btn.clicked.connect(lambda on: self.win.set_monitor(on))
        tl.addWidget(self.listen_btn)
        tl.addStretch()
        self.mute_btn = QPushButton("🔇 Silenciar")
        self.mute_btn.setObjectName("danger")
        self.mute_btn.setCheckable(True)
        self.mute_btn.clicked.connect(self._toggle_mute)
        tl.addWidget(self.mute_btn)
        outer_pl.addLayout(tl)
        lay.addWidget(panel)

        sec = QLabel("EFECTOS")
        sec.setObjectName("section")
        lay.addWidget(sec)
        presets_box = QWidget()
        self.presets_flow = FlowLayout(presets_box)
        lay.addWidget(presets_box)

        sec2 = QLabel("TECLAS DE CONTROL")
        sec2.setObjectName("section")
        lay.addWidget(sec2)
        self.controls_box = QVBoxLayout()
        self.controls_box.setSpacing(8)
        lay.addLayout(self.controls_box)
        lay.addStretch()
        outer.addWidget(scroll(content), 1)
        self.refresh()

    def refresh(self):
        keys = self.win.cfg["keys"]
        self.presets_flow.clear()
        self.preset_cards = {}
        for name in self.win.engine.voice.preset_names:
            key = find_key(keys, {"action": "voice", "preset": name})
            card = PresetCard(name, PRESET_ICONS.get(name, "🎛️"), key)
            card.clicked.connect(lambda n=name: self.win.engine.voice.set_preset(n))
            card.assignClicked.connect(
                lambda n=name: self.win.assign_key({"action": "voice", "preset": n}, f"Efecto «{n}»")
            )
            self.presets_flow.addWidget(card)
            self.preset_cards[name] = card

        while self.controls_box.count():
            item = self.controls_box.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for match, icon, label in CONTROLS:
            row = QFrame()
            row.setObjectName("panel")
            rl = QHBoxLayout(row)
            rl.setContentsMargins(16, 8, 12, 8)
            rl.addWidget(QLabel(f"{icon}  {label}"), 1)
            key = find_key(keys, match)
            btn = QPushButton(f"🎹 {note_label(key)}" if key is not None else "Asignar tecla")
            btn.setObjectName("small")
            btn.clicked.connect(lambda _=False, m=match, l=label: self.win.assign_key(dict(m), l))
            rl.addWidget(btn)
            if key is not None:
                rm = QPushButton("Quitar")
                rm.setObjectName("small")
                rm.clicked.connect(lambda _=False, k=key: self.win.remove_key(k))
                rl.addWidget(rm)
            self.controls_box.addWidget(row)

    def _pitch(self, step):
        self.win.engine.voice.pitch_step(step)

    def _toggle_fx(self):
        self.win.engine.voice.toggle_enabled()

    def _toggle_mute(self):
        self.win.engine.voice.toggle_mute()

    def tick(self):
        v = self.win.engine.voice
        self.meter.set_level(self.win.engine.mic_level)
        for name, card in self.preset_cards.items():
            card.set_active(name == v.current and v.enabled)
        p = v.current_pitch()
        self.pitch_lbl.setText(f"Tono: {p:+g}" if p is not None else "Tono: —")
        self.fx_btn.setChecked(v.enabled)
        self.fx_btn.setText("✨ Efectos activos" if v.enabled else "✨ Voz limpia")
        listening = self.win.cfg["monitor"]["enabled"]
        self.listen_btn.setChecked(listening)
        self.listen_btn.setText("🎧 Escuchándome" if listening else "🎧 Escucharme")
        self.mute_btn.setChecked(v.muted)
        self.mute_btn.setText("🔇 Silenciado" if v.muted else "🔇 Silenciar")


# ======================================================================= Ajustes
class SettingsPage(QWidget):
    def __init__(self, win: "MainWindow"):
        super().__init__()
        self.win = win
        outer = QVBoxLayout(self)
        outer.setContentsMargins(32, 28, 32, 20)
        outer.addWidget(page_header("Ajustes", "Dispositivos de audio y conexión con el FM-1."))
        content = QWidget()
        lay = QVBoxLayout(content)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)

        self.api = QComboBox()
        self.inp = QComboBox()
        self.out = QComboBox()
        self.block = QComboBox()
        for b in (256, 512, 1024):
            self.block.addItem(f"{b} muestras (~{b / 48:.0f} ms)", b)
        self.midi = QComboBox()
        self.midi.setEditable(True)  # puedes elegir de la lista o escribir parte del nombre
        self.api.currentTextChanged.connect(self._fill_devices)

        def field(label, widget, hint=None):
            lay.addWidget(_lbl(label, "section"))
            lay.addWidget(widget)
            if hint:
                lay.addWidget(_lbl(hint, "hint"))

        field("TECLADO MIDI", self.midi,
              "«Automático» encuentra el FM-1 con cualquier firmware (fábrica, Felucca…).")
        self.midi_hint = lay.itemAt(lay.count() - 1).widget()
        mon = QFrame()
        mon.setObjectName("panel")
        ml = QVBoxLayout(mon)
        ml.setContentsMargins(14, 10, 14, 10)
        ml.addWidget(_lbl("Monitor MIDI — toca teclas o gira perillas para ver qué manda tu teclado", "hint"))
        self.monitor = QLabel("(esperando mensajes…)")
        self.monitor.setStyleSheet("font-family: Consolas, monospace; font-size: 12px;")
        self.monitor.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.monitor.setMinimumHeight(60)
        ml.addWidget(self.monitor)
        lay.addWidget(mon)
        field("SISTEMA DE AUDIO", self.api,
              "MME funciona en todas las PC. 'Windows WASAPI' tiene menos retraso (pruébalo cuando todo funcione).")
        field("MICRÓFONO", self.inp)
        field("SALIDA HACIA OBS", self.out,
              "Elige «CABLE Input» (VB-CABLE). En OBS agrega una «Captura de entrada de audio» con «CABLE Output».")
        self.mon_dev = QComboBox()
        field("AUDÍFONOS (PARA ESCUCHARTE)", self.mon_dev,
              "Dónde oyes tu voz con efectos al activar «🎧 Escucharme». Usa audífonos: con bocinas se hace acople (pitido).")
        field("TAMAÑO DE BLOQUE", self.block,
              "Más chico = menos retraso, pero más carga. Si oyes cortes, súbelo.")

        lay.addWidget(_lbl("VOLÚMENES", "section"))
        self.vol_voice = self._slider(lay, "Voz", self.win.cfg["voice_volume"])
        self.vol_pad = self._slider(lay, "Soundpad", self.win.cfg["soundpad_volume"])
        self.vol_mon = self._slider(lay, "Audífonos", self.win.cfg["monitor"]["volume"])

        lay.addWidget(_lbl("APLICACIÓN", "section"))
        self.start_min = QCheckBox("Iniciar minimizada en la bandeja")
        self.start_min.setChecked(self.win.cfg.get("start_minimized", False))
        lay.addWidget(self.start_min)
        self.autostart = QCheckBox("Iniciar con Windows (en segundo plano)")
        self.autostart.setChecked(system.get_autostart())
        self.autostart.toggled.connect(self._set_autostart)
        lay.addWidget(self.autostart)

        # --- componentes: lo que la app puede descargar/instalar por ti
        lay.addWidget(_lbl("COMPONENTES", "section"))
        comp = QFrame()
        comp.setObjectName("panel")
        cl = QVBoxLayout(comp)
        cl.setContentsMargins(16, 12, 16, 12)
        r1 = QHBoxLayout()
        self.cable_lbl = QLabel()
        r1.addWidget(self.cable_lbl, 1)
        self.cable_btn = QPushButton("Descargar e instalar")
        self.cable_btn.setObjectName("primary")
        self.cable_btn.clicked.connect(lambda: self.win.install_vbcable(self.cable_btn, self.cable_bar))
        r1.addWidget(self.cable_btn)
        cl.addLayout(r1)
        self.cable_bar = QProgressBar()
        self.cable_bar.hide()
        cl.addWidget(self.cable_bar)
        r2 = QHBoxLayout()
        r2.addWidget(QLabel(f"FM Soundpad v{__version__}"), 1)
        self.update_btn = QPushButton("Buscar actualizaciones")
        self.update_btn.clicked.connect(lambda: self.win.check_updates(manual=True))
        r2.addWidget(self.update_btn)
        log_btn = QPushButton("Ver registro")
        log_btn.setToolTip("Si algo falla, este archivo ayuda a encontrar el problema")
        log_btn.clicked.connect(lambda: _open_path(system.log_path()))
        r2.addWidget(log_btn)
        cl.addLayout(r2)
        lay.addWidget(comp)
        self.refresh_components()

        row = QHBoxLayout()
        apply = QPushButton("Guardar y reiniciar audio")
        apply.setObjectName("primary")
        apply.clicked.connect(self.apply)
        row.addWidget(apply)
        folder = QPushButton("Abrir carpeta de configuración")
        folder.clicked.connect(self._open_folder)
        row.addWidget(folder)
        row.addStretch()
        lay.addSpacing(10)
        lay.addLayout(row)
        self.status = _lbl("", "hint")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        lay.addStretch()
        outer.addWidget(scroll(content), 1)
        self.load()

    def _slider(self, lay, label, value):
        row = QHBoxLayout()
        row.addWidget(QLabel(label))
        s = QSlider(Qt.Horizontal)
        s.setRange(0, 150)
        s.setValue(int(value * 100))
        pct = QLabel(f"{s.value()}%")
        pct.setMinimumWidth(44)
        s.valueChanged.connect(lambda v: pct.setText(f"{v}%"))
        # Los volúmenes se aplican en vivo, sin reiniciar el audio.
        if label == "Audífonos":
            s.valueChanged.connect(lambda v: self.win.engine.set_monitor_volume(v / 100))
        else:
            key = "voice_volume" if label == "Voz" else "soundpad_volume"
            s.valueChanged.connect(lambda v, k=key: self.win.cfg.__setitem__(k, v / 100))
        s.sliderReleased.connect(lambda: cfgmod.save(self.win.cfg))
        row.addWidget(s, 1)
        row.addWidget(pct)
        lay.addLayout(row)
        return s

    def load(self):
        a = self.win.cfg["audio"]
        self.block.setCurrentIndex(max(0, self.block.findData(a.get("blocksize", 512))))
        from .. import engine as eng
        try:
            apis = eng.list_host_apis()
        except Exception as e:
            apis = []
            self.status.setText(f"No se detectan dispositivos de audio: {e}")
        self.api.blockSignals(True)
        self.api.clear()
        self.api.addItems(apis)
        self.api.setCurrentText(a["host_api"])
        self.api.blockSignals(False)
        self._fill_devices()
        self.midi.clear()
        self.midi.addItem("Automático", "")
        try:
            for port in eng.list_midi_inputs():
                self.midi.addItem(port, port)
        except Exception as e:
            self.midi_hint.setText(f"No pude listar los puertos MIDI: {e}")
        current = self.win.cfg.get("midi_port", "")
        idx = self.midi.findData(current) if current else 0
        if idx >= 0:
            self.midi.setCurrentIndex(idx)
        else:
            self.midi.setEditText(current)

    def _fill_devices(self):
        from .. import engine as eng
        a = self.win.cfg["audio"]
        api = self.api.currentText()
        mon = self.win.cfg["monitor"].get("device", "")
        for combo, kind, current in ((self.inp, "input", a["input"]), (self.out, "output", a["output"]),
                                     (self.mon_dev, "output", mon)):
            combo.clear()
            combo.addItem("Predeterminado de Windows", "")
            try:
                for name in eng.list_audio_devices(kind, api):
                    combo.addItem(name, name)
            except Exception:
                pass
            idx = next((i for i in range(combo.count()) if current and current.lower() in combo.itemText(i).lower()), 0)
            combo.setCurrentIndex(idx)

    def apply(self):
        c = self.win.cfg
        text = self.midi.currentText().strip()
        c["midi_port"] = "" if text == "Automático" else (self.midi.currentData() or text)
        self.win.engine.reconnect_midi()  # aplica el cambio de puerto de inmediato
        c["audio"].update(
            host_api=self.api.currentText() or c["audio"]["host_api"],
            input=self.inp.currentData() or "",
            output=self.out.currentData() or "",
            blocksize=self.block.currentData(),
        )
        c["monitor"]["device"] = self.mon_dev.currentData() or ""
        c["start_minimized"] = self.start_min.isChecked()
        cfgmod.save(c)
        ok = self.win.start_audio()
        self.status.setText("✅ Audio funcionando." if ok else f"❌ {self.win.engine.audio_error}")

    def _open_folder(self):
        os.makedirs(cfgmod.config_dir(), exist_ok=True)
        _open_path(cfgmod.config_dir())

    def _set_autostart(self, on: bool):
        try:
            system.set_autostart(on)
        except Exception as e:
            self.status.setText(f"No pude cambiar el inicio con Windows: {e}")

    def tick_monitor(self):
        log = self.win.engine.midi_log
        if log:
            self.monitor.setText("\n".join(list(log)[-6:]))

    def refresh_components(self):
        ok = system.vbcable_installed()
        self.cable_lbl.setText(
            "VB-CABLE (cable de audio hacia OBS): " + ("✅ instalado" if ok else "❌ no instalado")
        )
        self.cable_btn.setVisible(not ok)


def _open_path(path):
    path = str(path)
    if sys.platform == "win32":
        os.startfile(path)  # noqa: S606 (abre el Explorador / el archivo)
    else:
        subprocess.Popen(["xdg-open", path])


def _lbl(text, obj):
    l = QLabel(text)
    l.setObjectName(obj)
    l.setWordWrap(True)
    return l


# ================================================================ Ventana main
class MainWindow(QMainWindow):
    keyPressed = Signal(int)  # puente: hilo MIDI -> hilo de la interfaz

    def __init__(self, cfg: dict, engine):
        super().__init__()
        self.cfg = cfg
        self.engine = engine
        self._tray_hint_shown = False
        self._quitting = False
        self.setWindowTitle("FM Soundpad")
        self.setWindowIcon(make_icon())
        self.resize(1080, 700)
        self.setMinimumSize(860, 560)

        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        h = QHBoxLayout(root)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)

        # --- barra lateral
        side = QWidget()
        side.setObjectName("sidebar")
        side.setFixedWidth(220)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(16, 22, 16, 18)
        brand = QLabel("🎹 FM Soundpad")
        brand.setObjectName("brand")
        sl.addWidget(brand)
        self.stack = QStackedWidget()
        self.pages = [SoundpadPage(self), VoicePage(self), SettingsPage(self)]
        group = QButtonGroup(self)
        for i, (text, page) in enumerate(zip(["🔊  Soundpad", "🎙️  Voz", "⚙️  Ajustes"], self.pages)):
            b = QPushButton(text)
            b.setObjectName("nav")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, i=i: self.stack.setCurrentIndex(i))
            group.addButton(b)
            sl.addWidget(b)
            self.stack.addWidget(page)
            if i == 0:
                b.setChecked(True)
        self.nav_buttons = group.buttons()
        sl.addStretch()
        self.midi_status = QLabel()
        self.audio_status = QLabel()
        for l in (self.midi_status, self.audio_status):
            l.setObjectName("hint")
            sl.addWidget(l)
        out_lbl = QLabel("Salida a OBS")
        out_lbl.setObjectName("hint")
        sl.addSpacing(6)
        sl.addWidget(out_lbl)
        self.out_meter = LevelMeter()
        sl.addWidget(self.out_meter)
        h.addWidget(side)

        # --- contenido + banner de error
        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        self.banner = QFrame()
        self.banner.setObjectName("banner")
        bl = QHBoxLayout(self.banner)
        bl.setContentsMargins(14, 8, 10, 8)
        self.banner_lbl = QLabel()
        self.banner_lbl.setWordWrap(True)
        bl.addWidget(self.banner_lbl, 1)
        fix = QPushButton("Ir a Ajustes")
        fix.setObjectName("small")
        fix.clicked.connect(lambda: self.go(2))
        bl.addWidget(fix)
        self.banner.hide()
        # Aviso de actualización (separado del de errores)
        self.update_banner = QFrame()
        self.update_banner.setObjectName("infoBanner")
        ul = QHBoxLayout(self.update_banner)
        ul.setContentsMargins(14, 8, 10, 8)
        self.update_lbl = QLabel()
        ul.addWidget(self.update_lbl, 1)
        self.update_bar = QProgressBar()
        self.update_bar.setMaximumWidth(160)
        self.update_bar.hide()
        ul.addWidget(self.update_bar)
        self.update_go = QPushButton("Actualizar ahora")
        self.update_go.setObjectName("primary")
        self.update_go.clicked.connect(self._do_update)
        ul.addWidget(self.update_go)
        self.update_banner.hide()
        self._update_info = None
        self._pending_installer = None
        self._workers = []  # guardamos referencias: si no, Python borra el hilo a medias
        wrap = QWidget()
        wl = QVBoxLayout(wrap)
        wl.setContentsMargins(24, 14, 24, 0)
        wl.addWidget(self.banner)
        wl.addWidget(self.update_banner)
        right.addWidget(wrap)
        right.addWidget(self.stack, 1)
        h.addLayout(right, 1)

        # --- eventos del FM-1 llegan desde otro hilo -> señal Qt
        engine.dispatcher.on_event = lambda note, b: self.keyPressed.emit(note)
        self.keyPressed.connect(self.pages[0].on_key)

        self._build_tray()

        # --- timers: uno rápido para medidores, uno lento para reconectar el FM-1
        self.fast = QTimer(self, interval=50, timeout=self._fast_tick)
        self.fast.start()
        self.slow = QTimer(self, interval=2000, timeout=self._slow_tick)
        self.slow.start()
        self._slow_tick()
        # Busca actualizaciones al abrir y luego cada 3 horas (la app puede pasar días abierta).
        QTimer.singleShot(4000, self.check_updates)
        self.updates_timer = QTimer(self, interval=3 * 60 * 60 * 1000, timeout=self.check_updates)
        self.updates_timer.start()

    # ------------------------------------------------------------ bandeja
    def _build_tray(self):
        self.tray = QSystemTrayIcon(make_icon(), self)
        self.tray.setToolTip("FM Soundpad")
        menu = QMenu()
        menu.addAction("Abrir FM Soundpad", self.show_normal)
        self.tray_mute = QAction("Silenciar micrófono", menu, checkable=True)
        self.tray_mute.triggered.connect(lambda: self.engine.voice.toggle_mute())
        menu.addAction(self.tray_mute)
        self.tray_listen = QAction("Escucharme (audífonos)", menu, checkable=True)
        self.tray_listen.triggered.connect(self.set_monitor)
        menu.addAction(self.tray_listen)
        menu.addAction("Detener sonidos", lambda: self.engine.mixer.stop_all())
        menu.addSeparator()
        menu.addAction("Salir", self.quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(
            lambda r: self.show_normal() if r in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick) else None
        )
        self.tray.show()

    def show_normal(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _to_tray(self):
        self.hide()
        if not self._tray_hint_shown:
            self.tray.showMessage(
                "FM Soundpad sigue funcionando",
                "Tu FM-1 y los efectos de voz siguen activos. Abre la app desde el ícono junto al reloj.",
                make_icon(),
                4000,
            )
            self._tray_hint_shown = True

    def closeEvent(self, e):
        # Cerrar la ventana NO cierra la app: se va a la bandeja. "Salir" está en el menú.
        if self._quitting:
            e.accept()
            return
        e.ignore()
        self._to_tray()

    def changeEvent(self, e):
        if e.type() == QEvent.WindowStateChange and self.isMinimized():
            QTimer.singleShot(0, self._to_tray)
        super().changeEvent(e)

    def quit(self):
        self._quitting = True
        self.engine.shutdown()
        if self._pending_installer:  # actualización descargada: se instala al salir
            system.run_installer(self._pending_installer, reopen=False)
        self.tray.hide()
        from PySide6.QtWidgets import QApplication
        QApplication.quit()

    # ---------------------------------------------------------- acciones
    def go(self, index: int):
        self.stack.setCurrentIndex(index)
        self.nav_buttons[index].setChecked(True)

    def set_monitor(self, on: bool):
        if on and not self.cfg.get("monitor_warned"):
            QMessageBox.information(
                self, "Escucharte en vivo",
                "🎧 Usa AUDÍFONOS.\n\nCon bocinas, el micrófono vuelve a captar tu voz y se forma "
                "un acople (pitido fuerte). Elige tus audífonos en Ajustes → «Audífonos».",
            )
            self.cfg["monitor_warned"] = True
        self.engine.set_monitor(on)
        cfgmod.save(self.cfg)
        if on and not self.engine.audio_running:
            self._show_banner("El audio está detenido: revisa Ajustes para poder escucharte.")

    def start_audio(self) -> bool:
        try:
            self.engine.start_audio()
            return True
        except Exception as e:
            self.engine.audio_error = f"No pude iniciar el audio: {e}"
            return False

    def preview(self, note: int):
        if not self.engine.audio_running:
            self._show_banner("El audio está detenido. Revisa tus dispositivos en Ajustes.")
            return
        self.engine.dispatcher.handle("note_on", note, 127)

    def confirm_overwrite(self, note: int, ignore: int | None = None) -> bool:
        b = self.cfg["keys"].get(str(note))
        if b is None or note == ignore:
            return True
        r = QMessageBox.question(
            self, "Tecla ocupada",
            f"La tecla {note_label(note)} ya hace: «{describe(b)}».\n¿Reemplazarla?",
        )
        return r == QMessageBox.Yes

    def assign_key(self, binding: dict, label: str):
        d = LearnDialog(self.engine, f"Asignar: {label}", self)
        if not d.exec() or d.note is None:
            return
        if not self.confirm_overwrite(d.note):
            return
        # Cada acción de control vive en una sola tecla: quitamos la anterior.
        old = find_key(self.cfg["keys"], binding)
        if old is not None:
            self.cfg["keys"].pop(str(old), None)
        self.cfg["keys"][str(d.note)] = binding
        self.save_and_refresh()

    def remove_key(self, note: int):
        self.cfg["keys"].pop(str(note), None)
        self.save_and_refresh()

    def save_and_refresh(self):
        cfgmod.save(self.cfg)
        self.pages[0].refresh()
        self.pages[1].refresh()

    # ----------------------------------------------------- descargas
    def _start(self, worker: Worker):
        self._workers.append(worker)
        worker.finished.connect(lambda: self._workers.remove(worker))
        worker.start()

    def install_vbcable(self, button: QPushButton | None = None, bar: QProgressBar | None = None):
        if sys.platform != "win32":
            QMessageBox.information(self, "VB-CABLE", "VB-CABLE solo se instala en Windows.")
            return
        if button:
            button.setEnabled(False)
            button.setText("Descargando…")
        if bar:
            bar.setValue(0)
            bar.show()
        w = Worker(system.download_vbcable, with_progress=True)
        if bar:
            w.progress.connect(lambda d, t: (bar.setMaximum(t or 0), bar.setValue(d)))

        def ok(setup_path):
            if bar:
                bar.hide()
            if button:
                button.setEnabled(True)
                button.setText("Descargar e instalar")
            QMessageBox.information(
                self, "Instalar VB-CABLE",
                "Ahora Windows te pedirá permiso de administrador.\n\n"
                "1. Acepta.\n2. Pulsa «Install Driver».\n3. REINICIA la PC (obligatorio para drivers de audio).",
            )
            if not system.run_as_admin(setup_path):
                QMessageBox.warning(self, "VB-CABLE", "No se pudo abrir el instalador (¿cancelaste el permiso?).")

        def fail(msg):
            if bar:
                bar.hide()
            if button:
                button.setEnabled(True)
                button.setText("Reintentar")
            r = QMessageBox.question(
                self, "VB-CABLE", f"No pude descargarlo: {msg}\n\n¿Abrir la página oficial para bajarlo a mano?"
            )
            if r == QMessageBox.Yes:
                system.open_url("https://vb-audio.com/Cable/")

        w.done.connect(ok)
        w.failed.connect(fail)
        self._start(w)

    def check_updates(self, manual: bool = False):
        """Pregunta a GitHub; si hay versión nueva la DESCARGA en segundo plano."""
        btn = self.pages[2].update_btn
        btn.setEnabled(False)
        w = Worker(system.check_update)

        def ok(info):
            btn.setEnabled(True)
            if not info:
                if manual:
                    QMessageBox.information(self, "Actualizaciones", f"Ya tienes la última versión (v{__version__}).")
                return
            if self._update_info and self._update_info["version"] == info["version"]:
                return  # ya la estamos bajando o ya está lista
            self._update_info = info
            if info.get("installer_url") and system.is_frozen():
                self._download_update(info)
            else:  # modo desarrollo (python): solo avisamos
                self.update_lbl.setText(f"🎉  Nueva versión {info['version']} en GitHub")
                self.update_go.setText("Ver en GitHub")
                self.update_banner.show()

        def fail(msg):
            btn.setEnabled(True)
            if manual:
                QMessageBox.warning(self, "Actualizaciones", f"No pude revisar: {msg}")

        w.done.connect(ok)
        w.failed.connect(fail)
        self._start(w)

    def _download_update(self, info):
        self.update_lbl.setText(f"⬇️  Descargando la versión {info['version']}…")
        self.update_go.hide()
        self.update_bar.show()
        self.update_banner.show()
        w = Worker(system.download_installer, info["installer_url"], info["version"], with_progress=True)
        w.progress.connect(lambda d, t: (self.update_bar.setMaximum(t or 0), self.update_bar.setValue(d)))

        def ready(path):
            self._pending_installer = path
            self.update_bar.hide()
            self.update_lbl.setText(
                f"✅  Versión {info['version']} lista. Se instalará al salir, o ahora mismo:"
            )
            self.update_go.setText("Reiniciar y actualizar")
            self.update_go.show()
            self.tray.showMessage(
                "FM Soundpad", f"Actualización {info['version']} lista. Se aplicará al salir.", make_icon(), 4000
            )

        def fail(m):
            self._update_info = None  # para reintentar en la próxima revisión
            self.update_bar.hide()
            self.update_lbl.setText(f"No pude descargar la actualización: {m}")

        w.done.connect(ready)
        w.failed.connect(fail)
        self._start(w)

    def _do_update(self):
        if self._pending_installer:
            system.run_installer(self._pending_installer, reopen=True)
            self._pending_installer = None  # ya lo lanzamos: que quit() no lo repita
            self.quit()
        elif self._update_info:
            system.open_url(self._update_info["page"])

    def maybe_onboard(self):
        """Primer arranque: si falta VB-CABLE, lo ofrecemos de inmediato."""
        if sys.platform == "win32" and not system.vbcable_installed():
            r = QMessageBox.question(
                self, "Falta un componente",
                "Para que OBS escuche tu voz con efectos se necesita VB-CABLE "
                "(un cable de audio virtual, gratuito, de VB-Audio).\n\n¿Lo descargo e instalo ahora?",
            )
            if r == QMessageBox.Yes:
                self.go(2)
                page = self.pages[2]
                self.install_vbcable(page.cable_btn, page.cable_bar)

    def _show_banner(self, text: str):
        self.banner_lbl.setText("⚠️  " + text)
        self.banner.show()

    # ------------------------------------------------------------- timers
    def _fast_tick(self):
        if not self.engine.audio_running:
            self.engine.idle_tick()
        self.out_meter.set_level(self.engine.out_level)
        self.pages[1].tick()
        if self.stack.currentIndex() == 2:
            self.pages[2].tick_monitor()
        self.tray_mute.setChecked(self.engine.voice.muted)
        self.tray_listen.setChecked(self.cfg["monitor"]["enabled"])

    def _slow_tick(self):
        connected = self.engine.ensure_midi()
        self.midi_status.setText(
            f"<span style='color:{style.OK if connected else style.MUTED}'>●</span>  FM-1 "
            + ("conectado" if connected else "no detectado")
        )
        running = self.engine.audio_running
        self.audio_status.setText(
            f"<span style='color:{style.OK if running else style.ERR}'>●</span>  Audio "
            + ("activo" if running else "detenido")
        )
        error = self.engine.audio_error or self.engine.midi_error
        if error:
            self._show_banner(error)
        else:
            self.banner.hide()
        self.tray.setToolTip(
            f"FM Soundpad — FM-1 {'✓' if connected else '✗'} · Audio {'✓' if running else '✗'}"
        )
