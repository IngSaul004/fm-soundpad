"""fm-soundpad: convierte el M-VAVE FM-1 en soundpad y controlador de voz para streams."""

__version__ = "0.1.0"  # GitHub Actions lo reemplaza al publicar

# Frecuencia de muestreo de todo el proyecto. 48 kHz es el estándar de OBS y de
# casi todas las tarjetas de sonido en Windows; si todo usa la misma, no hay que
# convertir audio "al vuelo" (eso cuesta CPU y puede meter ruido).
SAMPLE_RATE = 48000
