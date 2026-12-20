"""Carga de sonidos.

Todos los archivos se cargan COMPLETOS a memoria al iniciar. Leer un archivo del
disco dentro del hilo de audio sería lento e impredecible (clicks). Un sonido de
5 segundos en estéreo a 48 kHz pesa ~2 MB: memoria de sobra para decenas de sonidos.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from . import SAMPLE_RATE


def load_sound(path: str | Path, channels: int = 2) -> np.ndarray:
    """Devuelve el audio como float32 con forma (frames, channels) a SAMPLE_RATE."""
    from pedalboard.io import AudioFile  # import aquí: solo se necesita al cargar

    with AudioFile(str(path)).resampled_to(SAMPLE_RATE) as f:
        audio = f.read(f.frames)  # forma (canales, frames)

    audio = audio.T.astype(np.float32)  # -> (frames, canales)
    if audio.shape[1] == 1 and channels == 2:
        audio = np.repeat(audio, 2, axis=1)  # mono -> estéreo
    elif audio.shape[1] > channels:
        audio = audio[:, :channels]
    return np.ascontiguousarray(audio)


class SoundBank:
    """Diccionario ruta -> audio ya cargado. Cada archivo se carga una sola vez."""

    def __init__(self, base_dir: str | Path = "."):
        self.base_dir = Path(base_dir)
        self._cache: dict[str, np.ndarray] = {}

    def get(self, file: str) -> np.ndarray:
        if file not in self._cache:
            path = Path(file)
            if not path.is_absolute():
                path = self.base_dir / path
            self._cache[file] = load_sound(path)
        return self._cache[file]

    def preload(self, files: list[str]) -> list[str]:
        """Carga todo de una vez. Devuelve la lista de archivos que fallaron."""
        failed = []
        for file in files:
            try:
                self.get(file)
            except Exception as e:  # archivo faltante, formato raro, etc.
                print(f"  [!] No pude cargar '{file}': {e}")
                failed.append(file)
        return failed
