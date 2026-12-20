"""Monitoreo: escuchar tu propia voz (con efectos) y los sonidos en tus audífonos.

PROBLEMA: el micrófono/CABLE y los audífonos son dispositivos distintos, cada uno
con su propio reloj. Uno puede ir a 48 000.3 muestras por segundo y el otro a
47 999.8. Parece nada, pero en una hora son varios segundos de diferencia.

SOLUCIÓN: un BÚFER CIRCULAR entre los dos:
    - El hilo de audio principal ESCRIBE cada bloque que manda a OBS.
    - El hilo de los audífonos LEE de ahí.
    - Si se vacía (los audífonos van más rápido) -> rellenamos con silencio.
    - Si se llena de más (van más lento) -> saltamos hacia adelante, para que el
      retraso nunca crezca. Prefiero un micro-salto a escucharme cada vez más tarde.
Hay un solo escritor y un solo lector, así que no hace falta candado.
"""

from __future__ import annotations

import numpy as np

from . import SAMPLE_RATE


class RingBuffer:
    def __init__(self, capacity: int, channels: int = 2, max_latency: int = 2048):
        self.buf = np.zeros((capacity, channels), np.float32)
        self.capacity = capacity
        self.max_latency = max_latency  # muestras pendientes máximas antes de saltar
        self.write_pos = 0  # total escrito (crece siempre)
        self.read_pos = 0   # total leído

    @property
    def available(self) -> int:
        return self.write_pos - self.read_pos

    def write(self, block: np.ndarray) -> None:
        n = len(block)
        start = self.write_pos % self.capacity
        first = min(n, self.capacity - start)  # puede dar la vuelta al final
        self.buf[start : start + first] = block[:first]
        self.buf[: n - first] = block[first:]
        self.write_pos += n

    def read(self, out: np.ndarray) -> int:
        """Llena `out`. Devuelve cuántas muestras reales había (el resto es silencio)."""
        if self.available > self.max_latency:
            self.read_pos = self.write_pos - self.max_latency // 2  # recortar retraso
        n = min(len(out), self.available)
        start = self.read_pos % self.capacity
        first = min(n, self.capacity - start)
        out[:first] = self.buf[start : start + first]
        out[first:n] = self.buf[: n - first]
        out[n:] = 0
        self.read_pos += n
        return n


class Monitor:
    """Segunda salida de audio (audífonos) alimentada desde el motor principal."""

    def __init__(self, blocksize: int = 512):
        self.ring = RingBuffer(SAMPLE_RATE, 2, max_latency=blocksize * 4)
        self.volume = 0.8
        self.enabled = False
        self._stream = None
        self.blocksize = blocksize

    @property
    def running(self) -> bool:
        return self._stream is not None

    def push(self, block: np.ndarray) -> None:
        """Lo llama el hilo de audio principal con lo mismo que va a OBS."""
        if self._stream is not None and self.enabled:
            self.ring.write(block)

    def start(self, device) -> None:
        import sounddevice as sd

        self.stop()
        self.ring = RingBuffer(SAMPLE_RATE, 2, max_latency=self.blocksize * 4)
        self._stream = sd.OutputStream(
            device=device, samplerate=SAMPLE_RATE, blocksize=self.blocksize,
            channels=2, dtype="float32", latency="low", callback=self._callback,
        )
        self._stream.start()

    def stop(self) -> None:
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None

    def _callback(self, outdata, frames, time_info, status) -> None:
        if not self.enabled:
            outdata[:] = 0
            return
        self.ring.read(outdata)
        outdata *= self.volume
