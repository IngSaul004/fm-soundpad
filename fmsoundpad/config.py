"""Configuración: qué hace cada tecla, qué presets de voz hay y qué dispositivos usar.

Se guarda como JSON en %APPDATA%\\fm-soundpad\\config.json (Windows). Ahí vive
aparte del código, así que actualizar la app no borra tus asignaciones.
"""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def note_label(note: int) -> str:
    """60 -> 'C4'. Ojo: algunas marcas llaman 'C3' a la nota 60; usamos C4 = 60."""
    return f"{NOTE_NAMES[note % 12]}{note // 12 - 1}"


DEFAULT_PRESETS: dict[str, list[dict]] = {
    "normal": [],
    "ardilla": [{"type": "PitchShift", "semitones": 7}],
    "demonio": [
        {"type": "PitchShift", "semitones": -6},
        {"type": "Distortion", "drive_db": 6},
        {"type": "Reverb", "room_size": 0.5, "wet_level": 0.2},
    ],
    "robot": [
        {"type": "RingMod", "frequency_hz": 55, "mix": 0.85},
        {"type": "Chorus", "rate_hz": 0.8, "depth": 0.3, "mix": 0.4},
    ],
    "radio": [
        {"type": "HighpassFilter", "cutoff_frequency_hz": 400},
        {"type": "LowpassFilter", "cutoff_frequency_hz": 3200},
        {"type": "Distortion", "drive_db": 10},
        {"type": "Gain", "gain_db": -6},
    ],
    "eco": [{"type": "Delay", "delay_seconds": 0.28, "feedback": 0.35, "mix": 0.3}],
    "cueva": [{"type": "Reverb", "room_size": 0.95, "wet_level": 0.45, "damping": 0.3}],
}

# Ícono (emoji) para mostrar cada preset en la interfaz.
PRESET_ICONS = {
    "normal": "🎙️", "ardilla": "🐿️", "demonio": "😈", "robot": "🤖",
    "radio": "📻", "eco": "🏔️", "cueva": "🦇",
}

DEFAULT_CONFIG: dict = {
    "midi_port": "",  # vacío = detectar solo (FM-1, Felucca, M-VAVE...)
    "audio": {
        "host_api": "MME",  # MME = el más compatible. Luego prueba "Windows WASAPI" (menos latencia)
        "input": "",  # vacío = micrófono predeterminado de Windows
        "output": "CABLE Input",  # VB-CABLE: OBS lo escucha como "CABLE Output"
        "blocksize": 512,
    },
    # Escucharte en vivo (voz con efectos + sonidos) en audífonos.
    "monitor": {"enabled": False, "device": "", "volume": 0.8},
    "soundpad_volume": 0.8,
    "voice_volume": 1.0,
    "start_minimized": False,
    "voice_presets": DEFAULT_PRESETS,
    # Llave = número de nota MIDI (como texto, porque JSON solo acepta texto en llaves).
    "keys": {},
}


def config_dir() -> Path:
    base = os.environ.get("APPDATA") or (Path.home() / ".config")
    return Path(base) / "fm-soundpad"


def config_path() -> Path:
    return config_dir() / "config.json"


def _merge(defaults: dict, user: dict) -> dict:
    """Mezcla recursiva: lo que falte en el archivo del usuario se toma de defaults.

    Así, si una versión nueva agrega una opción, tu config vieja sigue funcionando.
    """
    result = copy.deepcopy(defaults)
    for k, v in user.items():
        if isinstance(v, dict) and isinstance(result.get(k), dict) and k not in ("keys", "voice_presets"):
            result[k] = _merge(result[k], v)
        else:
            result[k] = v
    return result


def load(path: Path | None = None) -> dict:
    path = path or config_path()
    if path.exists():
        with open(path, encoding="utf-8") as f:
            return _merge(DEFAULT_CONFIG, json.load(f))
    return copy.deepcopy(DEFAULT_CONFIG)


def save(cfg: dict, path: Path | None = None) -> None:
    path = path or config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    # Escribir a un temporal y luego renombrar: si la PC se apaga a medio guardar,
    # no te quedas con un config.json corrupto.
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)
