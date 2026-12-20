"""Mezclador del soundpad.

IDEA CLAVE (hilos):
    - El hilo MIDI recibe "tocaste la tecla 60" y quiere reproducir un sonido.
    - El hilo de AUDIO tiene que entregar un bloque de audio cada ~10 ms, sin falta.

Si los dos tocaran la misma lista de sonidos al mismo tiempo, podríamos romperla.
Solución: el hilo MIDI solo DEJA COMANDOS en una cola (deque) y el hilo de audio
es el ÚNICO dueño de la lista de voces activas. `deque.append` y `deque.popleft`
son seguros entre hilos en Python, así que no necesitamos candados (locks), que
podrían hacer esperar al hilo de audio y provocar "clicks".
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

import numpy as np


@dataclass
class Voice:
    """Un sonido que está sonando ahora mismo."""

    sound_id: str
    data: np.ndarray  # forma (frames, canales), float32
    gain: float
    pos: int = 0


class Mixer:
    def __init__(self, channels: int = 2, max_voices: int = 16):
        self.channels = channels
        self.max_voices = max_voices
        self._commands: deque = deque()
        self._voices: list[Voice] = []  # SOLO la toca el hilo de audio

    # ---- Métodos que llama el hilo MIDI (solo encolan) ----------------------
    def play(self, sound_id: str, data: np.ndarray, gain: float = 1.0) -> None:
        self._commands.append(("play", sound_id, data, gain))

    def toggle(self, sound_id: str, data: np.ndarray, gain: float = 1.0) -> None:
        """Si ya suena, lo detiene; si no, lo reproduce (ideal para música de fondo)."""
        self._commands.append(("toggle", sound_id, data, gain))

    def stop(self, sound_id: str) -> None:
        self._commands.append(("stop", sound_id, None, 0.0))

    def stop_all(self) -> None:
        self._commands.append(("stop_all", None, None, 0.0))

    # ---- Métodos del hilo de audio ------------------------------------------
    def _apply_commands(self) -> None:
        while self._commands:
            cmd, sound_id, data, gain = self._commands.popleft()
            if cmd == "play":
                self._add(Voice(sound_id, data, gain))
            elif cmd == "toggle":
                if any(v.sound_id == sound_id for v in self._voices):
                    self._voices = [v for v in self._voices if v.sound_id != sound_id]
                else:
                    self._add(Voice(sound_id, data, gain))
            elif cmd == "stop":
                self._voices = [v for v in self._voices if v.sound_id != sound_id]
            elif cmd == "stop_all":
                self._voices = []

    def _add(self, voice: Voice) -> None:
        if len(self._voices) >= self.max_voices:
            self._voices.pop(0)  # si hay demasiados, quitamos el más viejo
        self._voices.append(voice)

    def discard_pending(self) -> None:
        """Con el audio detenido, tirar los comandos (si no, sonarían todos juntos al iniciar)."""
        self._commands.clear()

    @property
    def active_count(self) -> int:
        return len(self._voices)

    def render(self, out: np.ndarray, master_gain: float = 1.0) -> None:
        """SUMA los sonidos activos dentro de `out` (frames, canales).

        Suma en vez de sobrescribir para que el motor pueda poner primero la voz
        del micrófono en `out` y luego encimar el soundpad.
        """
        self._apply_commands()
        frames = out.shape[0]
        still_playing = []
        for v in self._voices:
            n = min(frames, len(v.data) - v.pos)
            if n > 0:
                out[:n] += v.data[v.pos : v.pos + n] * (v.gain * master_gain)
                v.pos += n
            if v.pos < len(v.data):
                still_playing.append(v)
        self._voices = still_playing
