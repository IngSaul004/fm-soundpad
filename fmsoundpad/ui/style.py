"""Estilo visual (QSS = el "CSS" de Qt). Cambia los colores aquí y se aplica a toda la app."""

BG = "#0f1117"        # fondo general
PANEL = "#171a23"     # barra lateral / tarjetas
CARD = "#1e2230"
CARD_HOVER = "#262b3d"
BORDER = "#2a2f42"
TEXT = "#e8eaf2"
MUTED = "#8b91a7"
ACCENT = "#7c5cff"    # morado
ACCENT_2 = "#22d3ee"  # cian
OK = "#22c55e"
WARN = "#f59e0b"
ERR = "#ef4444"

QSS = f"""
* {{
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 14px;
    color: {TEXT};
}}
QMainWindow, QWidget#root {{ background: {BG}; }}
QWidget#sidebar {{ background: {PANEL}; border-right: 1px solid {BORDER}; }}
QLabel#brand {{ font-size: 20px; font-weight: 700; padding: 4px 0 18px 4px; }}
QLabel#brandSub {{ color: {MUTED}; font-size: 12px; }}
QLabel#pageTitle {{ font-size: 26px; font-weight: 700; }}
QLabel#pageSub {{ color: {MUTED}; font-size: 13px; }}
QLabel#section {{ color: {MUTED}; font-size: 12px; font-weight: 600;
                  letter-spacing: 1px; padding-top: 10px; }}
QLabel#muted {{ color: {MUTED}; }}
QLabel#hint {{ color: {MUTED}; font-size: 12px; }}

QPushButton#nav {{
    text-align: left; padding: 10px 14px; border: none; border-radius: 10px;
    background: transparent; font-size: 15px; color: {MUTED};
}}
QPushButton#nav:hover {{ background: {CARD}; color: {TEXT}; }}
QPushButton#nav:checked {{ background: {ACCENT}; color: white; font-weight: 600; }}

QPushButton {{
    background: {CARD}; border: 1px solid {BORDER}; border-radius: 10px;
    padding: 8px 16px;
}}
QPushButton:hover {{ background: {CARD_HOVER}; }}
QPushButton:pressed {{ background: {BORDER}; }}
QPushButton:checked {{ background: #241f40; border: 1px solid {ACCENT}; color: white; }}
QPushButton#primary {{ background: {ACCENT}; border: none; color: white; font-weight: 600; }}
QPushButton#primary:hover {{ background: #8f74ff; }}
QPushButton#danger {{ background: transparent; border: 1px solid {ERR}; color: {ERR}; }}
QPushButton#danger:hover {{ background: {ERR}; color: white; }}
QPushButton#danger:checked {{ background: {ERR}; color: white; }}
QPushButton#small {{ padding: 4px 10px; font-size: 12px; border-radius: 8px; }}

QFrame#card {{
    background: {CARD}; border: 1px solid {BORDER}; border-radius: 16px;
}}
QFrame#card:hover {{ background: {CARD_HOVER}; border-color: #3a4160; }}
QFrame#card[active="true"] {{ border: 2px solid {ACCENT}; background: #241f40; }}
QFrame#card[flash="true"] {{ border: 2px solid {ACCENT_2}; background: #13313a; }}
QFrame#addCard {{
    background: transparent; border: 2px dashed {BORDER}; border-radius: 16px;
}}
QFrame#addCard:hover {{ border-color: {ACCENT}; }}
QFrame#panel {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 16px; }}
QFrame#infoBanner {{ background: #1f1a3d; border: 1px solid {ACCENT}; border-radius: 12px; }}
QProgressBar {{ background: {BORDER}; border: none; border-radius: 5px; height: 10px;
               text-align: center; font-size: 10px; max-height: 10px; }}
QProgressBar::chunk {{ background: {ACCENT_2}; border-radius: 5px; }}
QFrame#banner {{ background: #3b1d1d; border: 1px solid {ERR}; border-radius: 12px; }}

QLabel#keyBadge {{
    background: {BG}; color: {ACCENT_2}; border-radius: 8px;
    padding: 2px 8px; font-weight: 700; font-size: 12px;
}}
QLabel#chip {{
    background: {BORDER}; color: {MUTED}; border-radius: 8px;
    padding: 2px 8px; font-size: 11px;
}}
QLabel#padName {{ font-size: 15px; font-weight: 600; }}
QLabel#bigIcon {{ font-size: 34px; }}

QComboBox, QLineEdit, QSpinBox {{
    background: {CARD}; border: 1px solid {BORDER}; border-radius: 10px;
    padding: 7px 10px; min-height: 20px;
}}
QComboBox:hover, QLineEdit:hover {{ border-color: #3a4160; }}
QComboBox QAbstractItemView {{
    background: {CARD}; border: 1px solid {BORDER}; selection-background-color: {ACCENT};
}}
QComboBox::drop-down {{ border: none; width: 24px; }}

QSlider::groove:horizontal {{ height: 6px; background: {BORDER}; border-radius: 3px; }}
QSlider::sub-page:horizontal {{ background: {ACCENT}; border-radius: 3px; }}
QSlider::handle:horizontal {{
    background: white; width: 16px; height: 16px; margin: -5px 0; border-radius: 8px;
}}

QCheckBox::indicator {{ width: 18px; height: 18px; border-radius: 5px;
                        border: 1px solid {BORDER}; background: {CARD}; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; }}

QScrollArea {{ border: none; background: transparent; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}

QMenu {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 10px; padding: 6px; }}
QMenu::item {{ padding: 7px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: {ACCENT}; }}
QDialog {{ background: {PANEL}; }}
QToolTip {{ background: {CARD}; color: {TEXT}; border: 1px solid {BORDER}; padding: 6px; }}
"""
