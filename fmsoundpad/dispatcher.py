"""Traduce "tocaste la nota X" en una acción (sonido, preset de voz, silenciar...).

Recibe eventos simples (tipo, nota, velocidad) en vez de objetos de mido.
Ventaja: lo podemos probar sin tener el teclado conectado (ver tests/).

Tipos de acción que puede tener una tecla en config["keys"]:
    {"action": "sound", "file": "sounds/boom.wav", "mode": "oneshot", "gain": 1.0}
        mode: "oneshot" = suena completo | "toggle" = 2º toque lo detiene
              "hold"    = suena mientras mantienes la tecla
    {"action": "voice", "preset": "robot"}   cambia el efecto de voz
    {"action": "voice_off"}                  activa/desactiva los efectos (voz limpia)
    {"action": "mute"}                       silencia/activa el micrófono
    {"action": "pitch", "step": 1}           sube/baja el tono del preset actual
    {"action": "stop_all"}                   detiene todos los sonidos
"""

from __future__ import annotations

from typing import Callable

ACTION_LABELS = {
    "sound": "Sonido",
    "voice": "Efecto de voz",
    "voice_off": "Voz limpia on/off",
    "mute": "Silenciar micrófono",
    "pitch": "Cambiar tono",
    "stop_all": "Detener sonidos",
}


class Dispatcher:
    def __init__(self, cfg: dict, mixer, voice, sounds):
        self.cfg = cfg
        self.mixer = mixer
        self.voice = voice
        self.sounds = sounds
        # Si alguien (la interfaz) está "aprendiendo" una tecla, la siguiente
        # nota que llegue se le entrega a esta función en vez de ejecutarse.
        self.learn_callback: Callable[[int], None] | None = None
        # La interfaz se suscribe aquí para enterarse de cada tecla tocada.
        self.on_event: Callable[[int, dict | None], None] | None = None

    def handle(self, kind: str, note: int, velocity: int = 127) -> None:
        # Un "note_on" con velocidad 0 es, por convención MIDI, un "note_off".
        if kind == "note_on" and velocity == 0:
            kind = "note_off"

        if kind == "note_on" and self.learn_callback is not None:
            callback, self.learn_callback = self.learn_callback, None
            callback(note)
            return

        binding = self.cfg["keys"].get(str(note))
        if kind == "note_on":
            if self.on_event:
                self.on_event(note, binding)
            if binding:
                self._run(binding, note, velocity)
        elif kind == "note_off" and binding and binding.get("action") == "sound":
            if binding.get("mode") == "hold":
                self.mixer.stop(f"key{note}")

    def _run(self, b: dict, note: int, velocity: int) -> None:
        action = b.get("action")
        if action == "sound":
            try:
                data = self.sounds.get(b["file"])
            except Exception as e:
                print(f"  [!] Tecla {note}: no pude cargar {b.get('file')}: {e}")
                return
            gain = float(b.get("gain", 1.0))
            if b.get("velocity", False):
                gain *= velocity / 127
            sid = f"key{note}"
            if b.get("mode") == "toggle":
                self.mixer.toggle(sid, data, gain)
            else:
                self.mixer.play(sid, data, gain)
        elif action == "voice":
            self.voice.set_preset(b["preset"])
        elif action == "voice_off":
            self.voice.toggle_enabled()
        elif action == "mute":
            self.voice.toggle_mute()
        elif action == "pitch":
            self.voice.pitch_step(float(b.get("step", 1)))
        elif action == "stop_all":
            self.mixer.stop_all()
        else:
            print(f"  [!] Acción desconocida en tecla {note}: {action}")


def describe(binding: dict) -> str:
    """Texto corto para mostrar en la interfaz."""
    a = binding.get("action")
    if a == "sound":
        return binding.get("name") or binding.get("file", "").replace("\\", "/").split("/")[-1]
    if a == "voice":
        return f"Voz: {binding.get('preset')}"
    if a == "pitch":
        step = float(binding.get("step", 1))
        return f"Tono {'+' if step > 0 else ''}{step:g}"
    return ACTION_LABELS.get(a, a or "?")
