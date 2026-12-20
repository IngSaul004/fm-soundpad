"""Procesador de voz en tiempo real.

Cada "preset" es una cadena de efectos (como pedales de guitarra en fila).
Los presets se describen en config.json, así puedes inventar los tuyos sin tocar
el código. Ejemplo:

    "ardilla": [{"type": "PitchShift", "semitones": 7}]

`type` es el nombre de un efecto de la librería pedalboard (PitchShift, Reverb,
Delay, Chorus, Distortion, HighpassFilter, LowpassFilter, Compressor, Bitcrush...)
y el resto son sus parámetros. Además agregamos uno propio: "RingMod" (voz de robot).

Igual que en el mezclador, el hilo MIDI no toca los efectos directamente:
deja comandos en una cola y el hilo de audio los aplica al inicio de cada bloque.
"""

from __future__ import annotations

from collections import deque

import numpy as np

from . import SAMPLE_RATE


class RingMod:
    """Modulador de anillo: multiplica la voz por un tono senoidal.

    Es el truco clásico de las voces de robot de las películas viejas.
    Lo hacemos a mano porque pedalboard no lo trae. Guardamos la FASE entre
    bloques: si cada bloque empezara la onda desde cero, oirías un "tic" cada 10 ms.
    """

    def __init__(self, frequency_hz: float = 60.0, mix: float = 1.0):
        self.frequency_hz = frequency_hz
        self.mix = mix
        self._phase = 0.0

    def process(self, x: np.ndarray) -> np.ndarray:
        n = x.shape[-1]
        step = 2 * np.pi * self.frequency_hz / SAMPLE_RATE
        phases = self._phase + step * np.arange(n, dtype=np.float32)
        self._phase = float((self._phase + step * n) % (2 * np.pi))
        modulated = x * np.sin(phases).astype(np.float32)
        return (1 - self.mix) * x + self.mix * modulated

    def reset(self) -> None:
        self._phase = 0.0


def build_chain(effects: list[dict]):
    """Convierte la lista del JSON en (ringmods_antes, Pedalboard).

    Para mantenerlo simple, los RingMod se aplican ANTES de la cadena de pedalboard.
    """
    import pedalboard

    ring_mods = []
    plugins = []
    for spec in effects:
        params = {k: v for k, v in spec.items() if k != "type"}
        kind = spec["type"]
        if kind == "RingMod":
            ring_mods.append(RingMod(**params))
            continue
        cls = getattr(pedalboard, kind, None)
        if cls is None:
            raise ValueError(f"Efecto desconocido: '{kind}'")
        plugins.append(cls(**params))
    return ring_mods, pedalboard.Pedalboard(plugins)


class VoiceProcessor:
    def __init__(self, presets: dict[str, list[dict]], initial: str = "normal"):
        # Construimos TODAS las cadenas al inicio (no dentro del hilo de audio).
        self._chains = {name: build_chain(fx) for name, fx in presets.items()}
        if initial not in self._chains:
            self._chains[initial] = build_chain([])
        self.current = initial
        self.enabled = True  # False = voz limpia (bypass)
        self.muted = False
        self.input_gain = 1.0
        self._commands: deque = deque()

    @property
    def preset_names(self) -> list[str]:
        return list(self._chains)

    # ---- Llamados desde el hilo MIDI ---------------------------------------
    def set_preset(self, name: str) -> None:
        if name not in self._chains:
            print(f"  [!] Preset de voz desconocido: '{name}'")
            return
        self._commands.append(("preset", name))

    def toggle_enabled(self) -> None:
        self._commands.append(("toggle_enabled", None))

    def toggle_mute(self) -> None:
        self._commands.append(("toggle_mute", None))

    def pitch_step(self, semitones: float) -> None:
        self._commands.append(("pitch_step", semitones))

    # ---- Hilo de audio ------------------------------------------------------
    def apply_pending(self) -> None:
        """Aplica los comandos sin procesar audio (útil cuando el audio está detenido)."""
        self._apply_commands()

    def _apply_commands(self) -> None:
        while self._commands:
            cmd, arg = self._commands.popleft()
            if cmd == "preset":
                self.current = arg
                self.enabled = True
                ring_mods, board = self._chains[arg]
                board.reset()  # borra colas de reverb/eco del uso anterior
                for rm in ring_mods:
                    rm.reset()
            elif cmd == "toggle_enabled":
                self.enabled = not self.enabled
            elif cmd == "toggle_mute":
                self.muted = not self.muted
            elif cmd == "pitch_step":
                _, board = self._chains[self.current]
                for plugin in board:
                    if type(plugin).__name__ == "PitchShift":
                        new = max(-12.0, min(12.0, plugin.semitones + arg))
                        plugin.semitones = new

    def current_pitch(self) -> float | None:
        _, board = self._chains[self.current]
        for plugin in board:
            if type(plugin).__name__ == "PitchShift":
                return plugin.semitones
        return None

    def process(self, mono: np.ndarray) -> np.ndarray:
        """Recibe un bloque mono (frames,) y devuelve el bloque procesado (frames,)."""
        self._apply_commands()
        if self.muted:
            return np.zeros_like(mono)
        x = mono * self.input_gain
        if not self.enabled:
            return x
        ring_mods, board = self._chains[self.current]
        x = x[np.newaxis, :]  # pedalboard quiere (canales, frames)
        for rm in ring_mods:
            x = rm.process(x)
        if len(board) > 0:
            # reset=False es CLAVE en tiempo real: conserva el estado del efecto
            # entre bloques (si no, el eco y la reverb se cortarían cada 10 ms).
            x = board(x, SAMPLE_RATE, buffer_size=x.shape[-1], reset=False)
        out = x[0]
        # Algunos efectos (PitchShift) pueden devolver un poco menos de audio en
        # los primeros bloques mientras "se llenan". Rellenamos con silencio.
        if out.shape[0] != mono.shape[0]:
            fixed = np.zeros_like(mono)
            n = min(out.shape[0], mono.shape[0])
            if n > 0:  # ojo: fixed[-0:] sería TODO el arreglo, no "nada"
                fixed[len(fixed) - n :] = out[len(out) - n :]
            out = fixed
        return out.astype(np.float32, copy=False)
