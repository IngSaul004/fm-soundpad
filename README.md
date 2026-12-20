# 🎹 FM Soundpad

Convierte tu **M-VAVE FM-1** en un **soundpad** y **controlador de efectos de voz** para tus streams en OBS.

- Toca una tecla del FM-1 → suena un efecto (aplausos, bocina, lo que quieras).
- Toca otra → tu voz cambia a robot, ardilla, demonio, radio, eco o cueva.
- Cierra o minimiza la ventana: la app **sigue funcionando** en la bandeja (junto al reloj).

```
FM-1 ──MIDI──▶ FM Soundpad ──▶ CABLE Input ══▶ OBS ("CABLE Output")
Micrófono ───▶   (efectos)
```

---

## Instalación (Windows, una sola vez)

1. **Python 3.12** → https://www.python.org/downloads/release/python-3128/
   Marca ✅ *"Add python.exe to PATH"*. **No uses 3.13**: la librería MIDI aún no tiene instalador para esa versión.
2. **VB-CABLE** (cable de audio virtual, gratis) → https://vb-audio.com/Cable/
   Instálalo como administrador y **reinicia la PC**.
3. Descarga este repositorio (botón verde **Code → Download ZIP**, o `git clone`).
4. Doble clic en **`instalar.bat`**.
5. Doble clic en **`iniciar.bat`**. ¡Listo!

## Configurar OBS (una sola vez)

1. En OBS: **Fuentes → ＋ → Captura de entrada de audio** → dispositivo **«CABLE Output»**.
2. **Silencia tu micrófono original** en el mezclador de OBS (si no, se oiría tu voz dos veces: normal y con efecto).
3. Para escucharte tú mismo: en *Propiedades de audio avanzadas* pon «CABLE Output» en **Monitorear y emitir**.

## Configurar el FM-1

- Conéctalo por **USB-C** y enciéndelo.
- **Baja la perilla de volumen del FM-1** (o conecta audífonos a él): las teclas también hacen sonar su sintetizador interno.
- Si un DAW (FL Studio, Ableton…) está abierto usando el FM-1, ciérralo: en Windows un puerto MIDI normalmente solo lo puede usar **un programa a la vez**.

## Uso

| Pantalla | Qué haces ahí |
|---|---|
| 🔊 **Soundpad** | «＋ Nuevo pad» → toca una tecla del FM-1 → elige un archivo de audio. Clic = probar. Clic derecho = editar/borrar. |
| 🎙️ **Voz** | Clic en un efecto para activarlo. «Asignar tecla» para controlarlo desde el FM-1. Teclas de control: silenciar, subir/bajar tono, detener sonidos. |
| ⚙️ **Ajustes** | Micrófono, salida (elige **CABLE Input**), volúmenes, iniciar minimizada. |

Modos de cada pad: **Una vez** (suena completo) · **Encender/apagar** (música de fondo) · **Mantener** (mientras tengas presionada la tecla).

Tu configuración se guarda en `%APPDATA%\fm-soundpad\config.json`.

## Si algo falla

- Corre **`diagnostico.bat`**: muestra tus dispositivos y **todo** lo que manda el FM-1.
- «Audio detenido»: en Ajustes prueba otro micrófono o cambia «Sistema de audio».
- Se oyen cortes: sube el «Tamaño de bloque» a 1024.

---

## Estado del proyecto

- [x] Soundpad con las teclas del FM-1 (con «MIDI learn»)
- [x] Efectos de voz en tiempo real hacia OBS
- [x] Bandeja del sistema / segundo plano
- [ ] Ejecutable `.exe` (sin instalar Python)
- [ ] Perillas del FM-1: con el firmware de fábrica **no envían MIDI** a la PC. Se necesita firmware propio.
- [ ] Cargar firmware al FM-1 desde la app (el actualizador oficial `fm1_open` es código abierto)
- [ ] Investigar si el FM-1 puede procesar la voz él mismo (audio USB de ida y vuelta)

## Para desarrolladores

```
fmsoundpad/
  engine.py      micrófono + efectos + soundpad → salida (sin interfaz)
  mixer.py       mezcla de sonidos (seguro entre hilos con una cola)
  voice.py       presets de efectos (pedalboard + RingMod propio)
  dispatcher.py  tecla MIDI → acción
  config.py      lectura/guardado del JSON
  ui/            interfaz PySide6 (estilo en ui/style.py)
tests/           pruebas sin hardware:  .venv\Scripts\python -m pytest
```

Los presets de voz se definen en `config.json` (`voice_presets`) con efectos de [pedalboard](https://spotify.github.io/pedalboard/). Puedes crear los tuyos sin tocar código.
