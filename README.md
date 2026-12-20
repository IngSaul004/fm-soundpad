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

## Instalación

1. Ve a **[Releases](https://github.com/IngSaul004/fm-soundpad/releases/latest)** y descarga **`FM-Soundpad-Setup.exe`**.
2. Ábrelo y sigue los pasos. No pide permisos de administrador.
   > Windows puede mostrar «Windows protegió su PC» porque la app no tiene firma digital (cuesta dinero). Pulsa **Más información → Ejecutar de todas formas**.
3. Al abrir la app por primera vez te ofrecerá **descargar e instalar VB-CABLE** (el cable de audio virtual hacia OBS). Acepta, pulsa «Install Driver» y **reinicia la PC**.

**Actualizaciones:** la app revisa GitHub al abrir y cada 3 horas. Si hay versión nueva, la descarga sola en segundo plano y la instala cuando sales (o al pulsar «Reiniciar y actualizar»). Nunca se reinicia sola a media transmisión.

¿Sin instalar? Descarga `FM-Soundpad-Portable.zip`, descomprímelo y abre `FM Soundpad.exe`.

## Configurar OBS (una sola vez)

1. En OBS: **Fuentes → ＋ → Captura de entrada de audio** → dispositivo **«CABLE Output»**.
2. **Silencia tu micrófono original** en el mezclador de OBS (si no, se oiría tu voz dos veces: normal y con efecto).
3. Para escucharte tú mismo usa el botón **🎧 Escucharme** de la app (pantalla Voz) y elige tus audífonos en Ajustes. Usa audífonos: con bocinas se forma un acople.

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
- **Aprieto una tecla negra y suena la blanca de al lado** (firmware Felucca): el modo de escala está en SNAP. En el FM-1 ve a la página **SCL** y pon **QNT** en **OFF** (teclado cromático normal).
- ¿El problema es del teclado o de la app? Abre Ajustes → **Monitor MIDI** y toca la tecla: si la nota que aparece ya está mal, es el teclado; si es correcta pero suena otra cosa, es la app.

---

## Estado del proyecto

- [x] Soundpad con las teclas del FM-1 (con «MIDI learn»)
- [x] Efectos de voz en tiempo real hacia OBS
- [x] Bandeja del sistema / segundo plano
- [x] Instalador `.exe` (sin Python) publicado automáticamente por GitHub Actions
- [x] Actualización automática desde GitHub Releases
- [x] Instala VB-CABLE desde la app
- [x] Iniciar con Windows
- [ ] Perillas del FM-1: con el firmware de fábrica **no envían MIDI** a la PC. Se necesita firmware propio.
- [ ] Cargar firmware al FM-1 desde la app (el actualizador oficial `fm1_open` es código abierto)
- [ ] Investigar si el FM-1 puede procesar la voz él mismo (audio USB de ida y vuelta)

## Para desarrolladores

**Cómo se publica una versión:** todo cambio que entra a `main` dispara `.github/workflows/build.yml`, que en una PC Windows de GitHub corre las pruebas, compila con PyInstaller, ejecuta `--selftest` sobre el `.exe` ya compilado, arma el instalador con Inno Setup y publica `v0.1.N` en Releases. Las apps instaladas la detectan solas.

Correr desde el código (Python 3.12): `instalar.bat` y luego `iniciar.bat`.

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
