"""Motor: une MIDI + micrófono + efectos + soundpad + salida al cable virtual.

    FM-1 --MIDI--> Dispatcher --> Mixer (sonidos) ---\\
                              \\-> VoiceProcessor      +--> CABLE Input --> OBS
    Micrófono ---------------------^ (efectos) -------/

El motor NO sabe nada de la interfaz gráfica. Así la puedes cambiar (o usarlo
desde la terminal) sin tocar esta parte. A esto se le llama "separar responsabilidades".
"""

from __future__ import annotations

import threading

import numpy as np

from . import SAMPLE_RATE
from .dispatcher import Dispatcher
from .mixer import Mixer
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


# ---------------------------------------------------------------------- motor
class Engine:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.mixer = Mixer(channels=2)
        self.voice = VoiceProcessor(cfg["voice_presets"])
        self.sounds = SoundBank()
        self.dispatcher = Dispatcher(cfg, self.mixer, self.voice, self.sounds)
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

    def idle_tick(self) -> None:
        """Con el audio detenido nadie aplica los comandos; lo hace la interfaz con esto."""
        self.voice.apply_pending()
        self.mixer.discard_pending()

    def stop_audio(self) -> None:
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
                wanted = self.cfg["midi_port"].lower()
                match = next((n for n in names if wanted in n.lower()), None)
                if match:
                    try:
                        self.midi_error = ""
                        self._midi = _mido().open_input(match, callback=self._on_midi)
                        self._midi_name = match
                    except Exception as e:
                        # Típico en Windows: otra app (un DAW) ya tiene abierto el puerto.
                        self.midi_error = f"No pude abrir '{match}' (¿lo usa otro programa?): {e}"
            return self._midi is not None

    def _on_midi(self, msg) -> None:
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
