"""Identidade visual do PgnCraft: paleta, estilo (QSS) e ícones."""
import os
import sys

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPixmap

from pgncraft import config

# ------------------------------------------------------------------- paleta
BG = "#121212"          # fundo da janela
SIDEBAR = "#0a0a0a"     # barra lateral
PANEL = "#1b1b1b"       # cartões e painéis
PANEL_2 = "#262626"     # campos, botões
BORDER = "#333333"
ACCENT = "#e6e6e6"      # destaque neutro (o vermelho fica só no ícone)
ACCENT_HI = "#ffffff"
TEXT = "#f1f1f1"
MUTED = "#9a9a9a"
ERROR = "#ff7b86"

if getattr(sys, "frozen", False):
    _BASE = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
else:
    _BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def asset(*parts: str) -> str:
    return os.path.join(_BASE, "assets", *parts)


def app_icon() -> QIcon:
    return QIcon(asset("icon.ico")) if os.path.exists(asset("icon.ico")) else QIcon()


def badge_pixmap(categoria: str, size: int = 20) -> QPixmap:
    """Círculo colorido com o selo da categoria (!!, !, ★, ✓, ?, ??)."""
    info = config.CATEGORIES[categoria]
    dpr = 2
    pm = QPixmap(size * dpr, size * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor(0, 0, 0, 90), 1))
    p.setBrush(QColor(info["cor"]))
    p.drawEllipse(QRectF(0.5, 0.5, size - 1, size - 1))
    selo = info["selo"]
    f = QFont("Segoe UI")
    f.setBold(True)
    f.setPixelSize(int(size * (0.62 if len(selo) == 1 else 0.46)))
    p.setFont(f)
    p.setPen(QColor("#1a1a1a") if categoria in ("erro", "bom") else QColor("#ffffff"))
    p.drawText(QRectF(0, 0, size, size), Qt.AlignCenter, selo)
    p.end()
    return pm


def badge_icon(categoria: str, size: int = 20) -> QIcon:
    return QIcon(badge_pixmap(categoria, size))


QSS = f"""
QWidget {{
    background-color: {BG};
    color: {TEXT};
    font-family: "Segoe UI";
    font-size: 13px;
}}
QMainWindow, QStackedWidget {{ background-color: {BG}; }}
QToolTip {{ background-color: {PANEL_2}; color: {TEXT}; border: 1px solid {BORDER}; padding: 4px; }}

/* ---- barra lateral ---- */
QFrame#sidebar {{ background-color: {SIDEBAR}; border-right: 1px solid {BORDER}; }}
QFrame#sidebar QWidget {{ background-color: transparent; }}
QLabel#brandName {{ font-size: 22px; font-weight: 700; color: {TEXT}; letter-spacing: 0.5px; }}
QLabel#brandTag {{ color: {MUTED}; font-size: 11px; }}
QPushButton#navBtn {{
    background-color: transparent;
    border: none;
    border-left: 3px solid transparent;
    border-radius: 0px;
    text-align: left;
    padding: 12px 18px;
    font-size: 14px;
    color: {MUTED};
}}
QPushButton#navBtn:hover {{ background-color: {PANEL}; color: {TEXT}; }}
QPushButton#navBtn:checked {{
    background-color: {PANEL};
    border-left: 3px solid {ACCENT_HI};
    color: {TEXT};
    font-weight: 600;
}}
QPushButton#navBtn:disabled {{ color: #4d4d4d; }}
QLabel#sidebarFoot {{ color: #6a6a6a; font-size: 11px; }}

/* ---- botões ---- */
QPushButton {{
    background-color: {PANEL_2};
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 8px 16px;
}}
QPushButton:hover {{ background-color: #323232; border-color: #4a4a4a; }}
QPushButton:pressed {{ background-color: #141414; }}
QPushButton:disabled {{ color: #666666; background-color: {PANEL}; }}
QPushButton#primaryBtn {{
    background-color: {ACCENT};
    border: 1px solid {ACCENT};
    color: #111111;
    font-weight: 700;
    padding: 10px 22px;
}}
QPushButton#primaryBtn:hover {{ background-color: #ffffff; }}
QPushButton#primaryBtn:disabled {{ background-color: #3a3a3a; border-color: #3a3a3a; color: #888888; }}
QPushButton#dangerBtn:hover {{ background-color: #3a2222; border-color: #6a3a3a; }}
QPushButton#navArrow {{ font-size: 15px; padding: 6px 0px; min-width: 46px; }}

/* ---- campos ---- */
QLineEdit, QPlainTextEdit, QTextEdit, QComboBox {{
    background-color: {PANEL};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 8px 10px;
    color: {TEXT};
    selection-background-color: #4a4a4a;
}}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QComboBox:focus {{ border-color: {ACCENT_HI}; }}
QComboBox::drop-down {{ border: none; width: 24px; }}
QComboBox QAbstractItemView {{
    background-color: {PANEL}; border: 1px solid {BORDER};
    selection-background-color: #3d3d3d; outline: 0;
}}

/* ---- listas ---- */
QListWidget {{
    background-color: {PANEL};
    border: 1px solid {BORDER};
    border-radius: 10px;
    padding: 4px;
    outline: 0;
}}
QListWidget::item {{ padding: 5px 8px; border-radius: 6px; }}
QListWidget::item:hover {{ background-color: {PANEL_2}; }}
QListWidget::item:selected {{ background-color: #3d3d3d; color: #ffffff; }}
QListWidget#historyList::item {{ padding: 10px 12px; margin: 2px 0; border: 1px solid {BORDER}; }}
QListWidget#historyList::item:selected {{ border: 1px solid {ACCENT_HI}; }}

/* ---- barras de rolagem ---- */
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #444444; border-radius: 4px; min-height: 28px; }}
QScrollBar::handle:vertical:hover {{ background: #5e5e5e; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

/* ---- textos ---- */
QLabel#pageTitle {{ font-size: 28px; font-weight: 700; }}
QLabel#pageSub {{ color: {MUTED}; font-size: 14px; }}
QLabel#sectionTitle {{ color: {MUTED}; font-size: 12px; font-weight: 600; letter-spacing: 1px; }}
QLabel#errorLabel {{ color: {ERROR}; }}
QLabel#hint {{ color: {MUTED}; }}
QLabel#bigNumber {{ font-size: 34px; font-weight: 700; }}
QLabel#playerName {{ font-size: 15px; font-weight: 600; }}

/* ---- cartões ---- */
QFrame#card {{
    background-color: {PANEL};
    border: 1px solid {BORDER};
    border-radius: 12px;
}}
QFrame#card QLabel {{ background-color: transparent; }}
QFrame#infoBar {{
    background-color: {PANEL};
    border: 1px solid {BORDER};
    border-radius: 10px;
}}
QFrame#infoBar QLabel {{ background-color: transparent; }}
QFrame#cacheBar {{
    background-color: {PANEL_2};
    border: 1px solid {BORDER};
    border-radius: 8px;
}}
QFrame#cacheBar QLabel {{ background-color: transparent; }}
QPushButton#smallBtn {{ padding: 5px 12px; font-size: 12px; }}
QPushButton#smallBtn:checked {{
    background-color: {ACCENT};
    border-color: {ACCENT};
    color: #111111;
    font-weight: 700;
}}
QProgressDialog, QMessageBox {{ background-color: {PANEL}; }}
QProgressBar {{
    background-color: {PANEL_2}; border: 1px solid {BORDER};
    border-radius: 6px; text-align: center; height: 14px;
}}
QProgressBar::chunk {{ background-color: {ACCENT_HI}; border-radius: 5px; }}

/* ---- menus (Exportar, etc.) ---- */
QMenu {{
    background-color: {PANEL};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 6px;
}}
QMenu::item {{ padding: 6px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background-color: {PANEL_2}; }}
QMenu::separator {{ height: 1px; background: {BORDER}; margin: 4px 8px; }}
"""
