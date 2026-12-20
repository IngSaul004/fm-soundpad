"""Uso:
    python -m fmsoundpad            abre la app
    python -m fmsoundpad monitor    muestra en vivo todo lo que manda el FM-1 (diagnóstico)
    python -m fmsoundpad devices    lista puertos MIDI y dispositivos de audio
    python -m fmsoundpad --minimized   abre directo en la bandeja (lo usa "Iniciar con Windows")
    python -m fmsoundpad --selftest    verifica que todo cargue (lo usa GitHub al compilar)
"""

from __future__ import annotations

import argparse
import sys


def cmd_monitor() -> int:
    import mido

    names = mido.get_input_names()
    if not names:
        print("No hay dispositivos MIDI. ¿Está conectado el FM-1 por USB?")
        return 1
    match = next((n for n in names if "fm" in n.lower()), names[0])
    print(f"Escuchando '{match}'. Toca teclas, gira perillas. Ctrl+C para salir.\n")
    with mido.open_input(match) as port:
        try:
            for msg in port:
                print(msg)
        except KeyboardInterrupt:
            pass
    return 0


def cmd_devices() -> int:
    from .engine import list_midi_inputs

    print("== Puertos MIDI ==")
    try:
        for n in list_midi_inputs():
            print("  ", n)
    except Exception as e:
        print("   (error)", e)
    print("\n== Audio ==")
    try:
        import sounddevice as sd
        print(sd.query_devices())
    except Exception as e:
        print("   (error)", e)
    return 0


def main() -> int:
    p = argparse.ArgumentParser(prog="fmsoundpad")
    p.add_argument("command", nargs="?", default="gui", choices=["gui", "monitor", "devices"])
    p.add_argument("--minimized", action="store_true")
    p.add_argument("--selftest", nargs="?", const="", metavar="REPORTE")
    args = p.parse_args()
    if args.selftest is not None:
        from .app import selftest
        return selftest(args.selftest or None)
    if args.command == "monitor":
        return cmd_monitor()
    if args.command == "devices":
        return cmd_devices()
    from .app import run_gui
    return run_gui(minimized=args.minimized)


if __name__ == "__main__":
    sys.exit(main())
