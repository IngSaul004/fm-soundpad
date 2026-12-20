"""Genera sonidos de ejemplo con matemáticas, para que la app funcione desde el primer minuto.

Cada sonido es una fórmula: un seno que baja de tono = "boom", un barrido = "láser"...
Es buena práctica para entender qué ES el audio digital: una lista de números entre -1 y 1.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from . import SAMPLE_RATE

SR = SAMPLE_RATE


def _t(seconds: float) -> np.ndarray:
    return np.arange(int(SR * seconds)) / SR


def _env(t: np.ndarray, attack=0.005, decay=3.0) -> np.ndarray:
    """Envolvente: sube rápido y se apaga en exponencial (evita 'clicks' al inicio)."""
    return np.minimum(1, t / attack) * np.exp(-decay * t)


def boom():
    t = _t(1.2)
    freq = 40 + 120 * np.exp(-8 * t)  # el tono cae rápido: golpe grave
    phase = 2 * np.pi * np.cumsum(freq) / SR
    return np.sin(phase) * _env(t, decay=3.5)


def ding():
    t = _t(1.5)
    tone = sum(np.sin(2 * np.pi * f * t) / (i + 1) for i, f in enumerate([1318.5, 2637, 3955]))
    return 0.6 * tone * _env(t, decay=3.0)


def laser():
    t = _t(0.45)
    freq = 2200 * np.exp(-7 * t) + 180
    phase = 2 * np.pi * np.cumsum(freq) / SR
    return 0.5 * np.sign(np.sin(phase)) * _env(t, decay=5)


def bocina():
    t = _t(1.3)
    saw = sum(((f * t) % 1.0) * 2 - 1 for f in [349.2, 440, 523.3])  # acorde con diente de sierra
    gate = np.minimum(1, t / 0.02) * np.clip((1.3 - t) / 0.1, 0, 1)
    return 0.25 * saw * gate


def tada():
    out = np.zeros(int(SR * 1.6))
    for start, f in [(0.0, 523.3), (0.12, 659.3), (0.24, 784.0), (0.36, 1046.5)]:
        t = _t(1.6 - start)
        note = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t)
        i = int(start * SR)
        out[i : i + len(t)] += 0.3 * note * _env(t, decay=2.5)
    return out


def redoble():
    rng = np.random.default_rng(7)
    out = np.zeros(int(SR * 1.8))
    hit_len = int(SR * 0.08)
    for k, start in enumerate(np.arange(0, 1.3, 0.045)):
        hit = rng.standard_normal(hit_len) * np.exp(-60 * _t(0.08))
        i = int(start * SR)
        out[i : i + hit_len] += 0.25 * hit * (0.4 + 0.6 * k / 29)
    crash = rng.standard_normal(int(SR * 0.5)) * np.exp(-6 * _t(0.5))
    i = int(1.3 * SR)
    out[i : i + len(crash)] += 0.5 * crash
    return out


SOUNDS = {"boom": boom, "ding": ding, "laser": laser, "bocina": bocina, "tada": tada, "redoble": redoble}


def write_demo_sounds(folder: Path) -> dict[str, str]:
    """Escribe los .wav en `folder` y devuelve {nombre: ruta}."""
    from pedalboard.io import AudioFile

    folder.mkdir(parents=True, exist_ok=True)
    paths = {}
    for name, fn in SOUNDS.items():
        path = folder / f"{name}.wav"
        if not path.exists():
            audio = np.clip(fn(), -1, 1).astype(np.float32)
            with AudioFile(str(path), "w", SR, num_channels=1) as f:
                f.write(audio[np.newaxis, :])
        paths[name] = str(path)
    return paths


def default_keys(paths: dict[str, str]) -> dict:
    """Asignación inicial de ejemplo. Las notas exactas dependen de la octava del FM-1:
    si no coinciden, reasígnalas desde la app (es un clic)."""
    keys = {}
    for note, name in zip([48, 50, 52, 53, 55, 57], SOUNDS):
        keys[str(note)] = {"action": "sound", "file": paths[name], "name": name.capitalize(), "mode": "oneshot", "gain": 1.0}
    for note, preset in zip([60, 62, 64, 65, 67], ["normal", "ardilla", "demonio", "robot", "radio"]):
        keys[str(note)] = {"action": "voice", "preset": preset}
    keys["69"] = {"action": "mute"}
    keys["71"] = {"action": "stop_all"}
    return keys
