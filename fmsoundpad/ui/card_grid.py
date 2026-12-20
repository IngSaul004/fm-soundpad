"""Cuadrícula de tarjetas que se adapta al ancho de la ventana.

Reemplaza a un FlowLayout hecho a mano que tenía un bug: si las tarjetas se
creaban mientras su pestaña estaba oculta, Qt las medía como 0x0 (un widget
oculto "no ocupa espacio") y todas quedaban encimadas en el mismo lugar.

Aquí usamos QGridLayout, el layout ESTÁNDAR de Qt, que sí se recalcula solo
cuando las tarjetas aparecen. Nosotros solo decidimos cuántas columnas caben.
Lección: antes de escribir un componente a mano, busca si ya existe uno probado.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QWidget


class CardGrid(QWidget):
    def __init__(self, card_width: int, spacing: int = 14, parent=None):
        super().__init__(parent)
        self.card_width = card_width
        self.spacing = spacing
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(spacing)
        self.grid.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self._cards: list[QWidget] = []
        self._cols = 0

    def set_cards(self, cards: list[QWidget]) -> None:
        for old in self._cards:
            self.grid.removeWidget(old)
            old.setParent(None)  # se va de inmediato (no espera a deleteLater)
            old.deleteLater()
        self._cards = list(cards)
        self._cols = 0  # forzar acomodo
        self._arrange()

    def cards(self) -> list[QWidget]:
        return list(self._cards)

    def columns_for(self, width: int) -> int:
        return max(1, (width + self.spacing) // (self.card_width + self.spacing))

    def _arrange(self) -> None:
        cols = self.columns_for(self.width())
        if cols == self._cols:
            return
        self._cols = cols
        for card in self._cards:
            self.grid.removeWidget(card)
        for i, card in enumerate(self._cards):
            self.grid.addWidget(card, i // cols, i % cols)
            card.show()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._arrange()
