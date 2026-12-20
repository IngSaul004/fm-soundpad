"""Punto de entrada para PyInstaller (no puede usar `python -m fmsoundpad` directamente)."""

import sys

from fmsoundpad.__main__ import main

if __name__ == "__main__":
    sys.exit(main())
