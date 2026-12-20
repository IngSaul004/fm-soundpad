"""Motor: une MIDI + micrófono + efectos + soundpad + salida al cable virtual.

    FM-1 --MIDI--> Dispatcher --> Mixer (sonidos) ---\\
                              \\-> VoiceProcessor      +--> CABLE Input --> OBS
    Micrófono ---------------------^ (efectos) -------/

El motor NO sabe nada de la interfaz gráfica. Así la puedes cambiar (o usarlo
desde la terminal) sin tocar esta parte. A esto se le llama "separar responsabilidades".
"""

from __future__ import annotations

import threading
from collections import deque

import numpy as np

from . import SAMPLE_RATE
from .config import note_label
from .dispatcher import Dispatcher
from .mixer import Mixer
from .monitor import Monitor
from .sounds import SoundBank
from .voice import VoiceProcessor


def _sd():
    import sounddevice  # import perezoso: el resto funciona aunque falte PortAudio
    return sounddevice


def _mido():
    import mido
    return mido


# ---------------------------------------------------------------- dispositivos
def list_host_apis() -> list[str]:
    return [h["name"] for h in _sd().query_hostapis()]


def list_audio_devices(kind: str, host_api: str) -> list[str]:
    """kind = 'input' o 'output'. Solo los del host API elegido (MME, WASAPI...)."""
    sd = _sd()
    apis = sd.query_hostapis()
    names = []
    for d in sd.query_devices():
        if apis[d["hostapi"]]["name"] != host_api:
            continue
        if d[f"max_{kind}_channels"] > 0:
            names.append(d["name"])
    return names


def find_audio_device(name_part: str, kind: str, host_api: str) -> int | None:
    """Busca un dispositivo cuyo nombre CONTENGA `name_part`. None = predeterminado."""
    sd = _sd()
    apis = sd.query_hostapis()
    if not name_part:
        for h in apis:  # predeterminado de ese host API
            if h["name"] == host_api:
                idx = h[f"default_{kind}_device"]
                return idx if idx >= 0 else None
        return None
    for i, d in enumerate(sd.query_devices()):
        if (
            apis[d["hostapi"]]["name"] == host_api
            and d[f"max_{kind}_channels"] > 0
            and name_part.lower() in d["name"].lower()
        ):
            return i
    raise LookupError(f"No encontré el dispositivo de {kind} '{name_part}' en {host_api}")


def list_midi_inputs() -> list[str]:
    return _mido().get_input_names()


# Nombres con los que aparece el FM-1 según su firmware (fábrica, Felucca, etc.).
KNOWN_PORT_NAMES = ["fm-1", "fm1", "felucca", "m-vave", "mvave"]
# Puertos MIDI "virtuales" de Windows que nunca son un teclado.
IGNORED_PORTS = ["microsoft gs wavetable", "midi through", "loopmidi"]


def pick_midi_port(names: list[str], wanted: str = "") -> str | None:
    """Elige el puerto del teclado. Orden de preferencia:

    1. El que el usuario escribió en Ajustes (si existe).
    2. Uno con nombre conocido del FM-1 (cambia según el firmware instalado).
    3. Si solo hay UN teclado conectado, ese.
    Así funciona aunque cambies de firmware, sin tocar Ajustes.
    """
    lower = {n: n.lower() for n in names}
    if wanted:
        for n, l in lower.items():
            if wanted.lower() in l:
                return n
    for key in KNOWN_PORT_NAMES:
        for n, l in lower.items():
            if key in l:
                return n
    real = [n for n, l in lower.items() if not any(x in l for x in IGNORED_PORTS)]
    return real[0] if len(real) == 1 else None


# ---------------------------------------------------------------------- motor
class Engine:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.mixer = Mixer(channels=2)
        self.voice = VoiceProcessor(cfg["voice_presets"])
        self.sounds = SoundBank()
        self.dispatcher = Dispatcher(cfg, self.mixer, self.voice, self.sounds)
        self.monitor = Monitor(int(cfg["audio"].get("blocksize", 512)))
        self.monitor.volume = float(cfg["monitor"].get("volume", 0.8))
        self._stream = None
        self._midi = None
        self._midi_name: str | None = None
        self._lock = threading.Lock()
        # Medidores (0..1) que la interfaz lee para dibujar las barras de nivel.
        self.mic_level = 0.0
        self.out_level = 0.0
        # Dos errores separados: si uno pisara al otro, verías el mensaje equivocado.
        self.audio_error = ""
        self.midi_error = ""
        # Últimos mensajes MIDI recibidos (para el monitor de Ajustes).
        self.midi_log: deque[str] = deque(maxlen=10)

    # ------------------------------------------------------------------ audio
    @property
    def audio_running(self) -> bool:
        return self._stream is not None

    def preload_sounds(self) -> None:
        files = [b["file"] for b in self.cfg["keys"].values() if b.get("action") == "sound"]
        self.sounds.preload(files)

    def start_audio(self) -> None:
        self.stop_audio()
        a = self.cfg["audio"]
        sd = _sd()
        dev_in = find_audio_device(a["input"], "input", a["host_api"])
        dev_out = find_audio_device(a["output"], "output", a["host_api"])
        self._stream = sd.Stream(
            device=(dev_in, dev_out),
            samplerate=SAMPLE_RATE,
            blocksize=int(a.get("blocksize", 512)),
            channels=(1, 2),
            dtype="float32",
            latency="low",
            callback=self._callback,
        )
        self._stream.start()
        self.audio_error = ""
        self._start_monitor()

    # --------------------------------------------------------------- monitoreo
    def _start_monitor(self) -> None:
        m = self.cfg["monitor"]
        self.monitor.volume = float(m.get("volume", 0.8))
        self.monitor.enabled = bool(m.get("enabled"))
        if not self.monitor.enabled or self._stream is None:
            self.monitor.stop()
            return
        try:
            self.monitor.blocksize = int(self.cfg["audio"].get("blocksize", 512))
            dev = find_audio_device(m.get("device", ""), "output", self.cfg["audio"]["host_api"])
            self.monitor.start(dev)
        except Exception as e:
            self.monitor.stop()
            self.audio_error = f"No pude abrir los audífonos para monitoreo: {e}"

    def set_monitor(self, enabled: bool) -> None:
        self.cfg["monitor"]["enabled"] = enabled
        self._start_monitor()

    def set_monitor_volume(self, volume: float) -> None:
        self.cfg["monitor"]["volume"] = volume
        self.monitor.volume = volume

    def idle_tick(self) -> None:
        """Con el audio detenido nadie aplica los comandos; lo hace la interfaz con esto."""
        self.voice.apply_pending()
        self.mixer.discard_pending()

    def stop_audio(self) -> None:
        self.monitor.stop()
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None
        self.mic_level = self.out_level = 0.0

    def _callback(self, indata, outdata, frames, time_info, status) -> None:
        """Se ejecuta cada ~10 ms en el hilo de audio. Regla de oro: NADA lento aquí
        (ni leer archivos, ni print, ni esperar candados)."""
        mic = indata[:, 0]
        self.mic_level = float(np.max(np.abs(mic))) if frames else 0.0
        processed = self.voice.process(mic) * float(self.cfg["voice_volume"])
        outdata[:, 0] = processed
        outdata[:, 1] = processed
        self.mixer.render(outdata, master_gain=float(self.cfg["soundpad_volume"]))
        np.clip(outdata, -1.0, 1.0, out=outdata)  # evita distorsión digital fea
        self.monitor.push(outdata)  # copia para tus audífonos (si el monitoreo está activo)
        self.out_level = float(np.max(np.abs(outdata))) if frames else 0.0

    # ------------------------------------------------------------------- MIDI
    @property
    def midi_name(self) -> str | None:
        return self._midi_name

    def ensure_midi(self) -> bool:
        """Conecta el FM-1 si apareció; desconecta si lo quitaste. Llamar cada ~2 s.

        Gracias a esto puedes desconectar y reconectar el teclado sin reiniciar la app.
        """
        with self._lock:
            try:
                names = list_midi_inputs()
            except Exception as e:
                self.midi_error = f"MIDI no disponible: {e}"
                return False
            if self._midi is not None and self._midi_name not in names:
                self._close_midi()
            if self._midi is None:
                match = pick_midi_port(names, self.cfg.get("midi_port", ""))
                if match:
                    try:
                        self.midi_error = ""
                        self._midi = _mido().open_input(match, callback=self._on_midi)
                        self._midi_name = match
                    except Exception as e:
                        # Típico en Windows: otra app (un DAW) ya tiene abierto el puerto.
                        self.midi_error = f"No pude abrir '{match}' (¿lo usa otro programa?): {e}"
            return self._midi is not None

    def reconnect_midi(self) -> None:
        """Cierra el puerto actual; ensure_midi() volverá a elegir con la config nueva."""
        with self._lock:
            self._close_midi()
        self.ensure_midi()

    def _on_midi(self, msg) -> None:
        # El reloj MIDI llega ~48 veces por segundo: lo omitimos del monitor.
        if msg.type in ("note_on", "note_off"):
            # Con el nombre de la nota se ve al instante si una tecla negra manda
            # la nota de una blanca (p. ej. el modo de escala de Felucca).
            self.midi_log.append(f"{msg.type:<8} nota {msg.note:>3} → {note_label(msg.note):<4} vel {msg.velocity}")
        elif msg.type not in ("clock", "active_sensing"):
            self.midi_log.append(str(msg))
        if msg.type in ("note_on", "note_off"):
            self.dispatcher.handle(msg.type, msg.note, msg.velocity)

    def _close_midi(self) -> None:
        if self._midi is not None:
            try:
                self._midi.close()
            except Exception:
                pass
        self._midi = None
        self._midi_name = None

    def shutdown(self) -> None:
        self.stop_audio()
        with self._lock:
            self._close_midi()
