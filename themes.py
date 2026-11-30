from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPalette, QPen, QPixmap, QPolygonF

THEME_CLASSIC = "classic"
THEME_MODERN = "modern"


@dataclass(frozen=True)
class ThemeSpec:
    id: str
    name: str
    description: str
    stylesheet: str


DARK_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #0b1120;
    color: #e2e8f0;
    font-family: "Segoe UI", sans-serif;
    font-size: 13px;
}
QMenuBar {
    background-color: #0b1120;
    color: #cbd5e1;
    border-bottom: 1px solid #1e293b;
    padding: 2px 6px;
}
QMenuBar::item {
    background: transparent;
    padding: 4px 10px;
    border-radius: 4px;
}
QMenuBar::item:selected {
    background-color: #1e293b;
    color: #f8fafc;
}
QMenu {
    background-color: #111827;
    color: #e2e8f0;
    border: 1px solid #334155;
    padding: 4px;
}
QMenu::item {
    padding: 6px 26px 6px 24px;
    border-radius: 4px;
}
QMenu::item:selected {
    background-color: #1e293b;
    color: #38bdf8;
}
QMenu::item:disabled {
    color: #475569;
}
QMenu::separator {
    height: 1px;
    background: #1e293b;
    margin: 4px 8px;
}
QFrame#Card {
    background-color: #111827;
    border: 1px solid #1e293b;
    border-radius: 10px;
}
QLabel#TitleLabel {
    font-size: 17px;
    font-weight: 600;
    color: #f8fafc;
}
QLabel#SectionLabel {
    font-size: 12px;
    font-weight: 600;
    color: #94a3b8;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}
QLabel#VideoTitleLabel {
    font-size: 15px;
    font-weight: 600;
    color: #f8fafc;
}
QLabel#MetaLabel {
    color: #94a3b8;
    font-size: 12px;
}
QLabel#BadgeQuality {
    background-color: rgba(34, 197, 94, 0.16);
    color: #4ade80;
    border: 1px solid rgba(34, 197, 94, 0.4);
    border-radius: 6px;
    padding: 4px 10px;
    font-weight: 600;
    font-size: 12px;
}
QLabel#BadgeSource {
    background-color: rgba(56, 189, 248, 0.14);
    color: #7dd3fc;
    border: 1px solid rgba(56, 189, 248, 0.35);
    border-radius: 6px;
    padding: 4px 9px;
    font-weight: 500;
    font-size: 12px;
}
QLabel#ThumbLabel {
    background-color: #0f172a;
    border: 1px solid #1e293b;
    border-radius: 8px;
    color: #475569;
    font-size: 12px;
}
QLineEdit {
    background-color: #0f172a;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 7px 10px;
    color: #f8fafc;
    font-size: 13px;
}
QLineEdit:focus {
    border-color: #38bdf8;
}
QComboBox {
    background-color: #0f172a;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 6px 10px;
    color: #f8fafc;
    min-height: 20px;
}
QComboBox:focus {
    border-color: #38bdf8;
}
QComboBox::drop-down {
    border: none;
    width: 24px;
}
QComboBox QAbstractItemView {
    background-color: #0f172a;
    color: #f8fafc;
    border: 1px solid #334155;
    selection-background-color: #0284c7;
}
QCheckBox {
    spacing: 8px;
    color: #e2e8f0;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid #475569;
    background-color: #0f172a;
}
QCheckBox::indicator:checked {
    background-color: #0284c7;
    border-color: #38bdf8;
}
QPushButton {
    background-color: #1e293b;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 7px 14px;
    color: #f1f5f9;
    font-weight: 500;
}
QPushButton:hover {
    background-color: #273549;
    border-color: #475569;
}
QPushButton:pressed {
    background-color: #0f172a;
}
QPushButton:disabled {
    color: #64748b;
    background-color: #111827;
    border-color: #1e293b;
}
QPushButton#PrimaryButton {
    background-color: #0284c7;
    border: 1px solid #0ea5e9;
    color: #ffffff;
    font-weight: 600;
    padding: 9px 20px;
}
QPushButton#PrimaryButton:hover {
    background-color: #0ea5e9;
}
QPushButton#PrimaryButton:disabled {
    background-color: #1e293b;
    border-color: #334155;
    color: #64748b;
}
QPushButton#DangerButton {
    background-color: #7f1d1d;
    border: 1px solid #ef4444;
    color: #fecaca;
    font-weight: 600;
    padding: 9px 16px;
}
QPushButton#DangerButton:hover {
    background-color: #991b1b;
}
QProgressBar {
    background-color: #0f172a;
    border: 1px solid #1e293b;
    border-radius: 5px;
    height: 12px;
    text-align: center;
    color: #e2e8f0;
    font-size: 11px;
}
QProgressBar::chunk {
    background-color: #38bdf8;
    border-radius: 4px;
}
QListWidget {
    background-color: #0f172a;
    border: 1px solid #1e293b;
    border-radius: 8px;
    padding: 4px;
    outline: none;
}
QListWidget::item {
    padding: 8px 10px;
    border-radius: 6px;
    color: #e2e8f0;
}
QListWidget::item:hover {
    background-color: #1e293b;
}
QListWidget::item:selected {
    background-color: rgba(2, 132, 199, 0.35);
    color: #ffffff;
}
"""


CLASSIC_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #f0f0f0;
    color: #111111;
    font-family: "Segoe UI", "Tahoma", sans-serif;
    font-size: 12px;
}
QMenuBar {
    background-color: #f5f5f5;
    color: #111111;
    border-bottom: 1px solid #c6c6c6;
    padding: 1px 2px;
}
QMenuBar::item {
    background: transparent;
    padding: 4px 9px;
    border: 1px solid transparent;
}
QMenuBar::item:selected {
    background-color: #cce8ff;
    border: 1px solid #99d1ff;
    color: #000000;
}
QMenu {
    background-color: #f7f7f7;
    color: #111111;
    border: 1px solid #999999;
    padding: 2px;
}
QMenu::item {
    padding: 5px 28px 5px 24px;
    border: 1px solid transparent;
}
QMenu::item:selected {
    background-color: #cce8ff;
    border: 1px solid #99d1ff;
    color: #000000;
}
QMenu::item:disabled {
    color: #8c8c8c;
}
QMenu::separator {
    height: 1px;
    background: #d4d4d4;
    margin: 3px 6px;
}
QFrame#ClassicHeaderBar {
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #f6f6f6, stop:1 #e5e5e5);
    border: 1px solid #bdbdbd;
}
QFrame#ClassicToolbar {
    background-color: #e9e9e9;
    border: 1px solid #c5c5c5;
}
QFrame#ClassicViewport {
    background-color: #0d1013;
    border-top: 1px solid #7a7a7a;
    border-left: 1px solid #7a7a7a;
    border-bottom: 1px solid #ffffff;
    border-right: 1px solid #ffffff;
}
QFrame#ClassicDivider {
    background-color: #b8b8b8;
    max-width: 1px;
    min-width: 1px;
}
QGroupBox {
    background-color: #f0f0f0;
    border: 1px solid #bcbcbc;
    margin-top: 9px;
    padding-top: 6px;
    font-weight: 600;
    color: #222222;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 8px;
    padding: 0 4px;
    background-color: #f0f0f0;
}
QLabel#TitleLabel {
    font-size: 13px;
    font-weight: 600;
    color: #111111;
    background: transparent;
}
QLabel#VideoTitleLabel {
    font-size: 13px;
    font-weight: 700;
    color: #111111;
    background: transparent;
}
QLabel#MetaLabel {
    color: #3a3a3a;
    font-size: 11px;
    background: transparent;
}
QLabel#ThumbLabel {
    background-color: #0d1013;
    color: #8a939e;
    font-size: 11px;
    border: none;
}
QLabel#ClassicLcd {
    background-color: #14171a;
    color: #35d46b;
    border-top: 1px solid #666666;
    border-left: 1px solid #666666;
    border-bottom: 1px solid #ffffff;
    border-right: 1px solid #ffffff;
    padding: 3px 8px;
    font-family: "Consolas", monospace;
    font-size: 11px;
    font-weight: 700;
}
QLabel#BadgeQuality {
    background-color: #eaf5ec;
    color: #1c6b32;
    border: 1px solid #8ec29b;
    padding: 2px 7px;
    font-weight: 600;
    font-size: 11px;
}
QLabel#BadgeSource {
    background-color: #ffffff;
    color: #004e98;
    border-top: 1px solid #7a7a7a;
    border-left: 1px solid #7a7a7a;
    border-bottom: 1px solid #d4d4d4;
    border-right: 1px solid #d4d4d4;
    padding: 3px 8px;
    font-family: "Consolas", monospace;
    font-size: 11px;
    font-weight: 600;
}
QLineEdit {
    background-color: #ffffff;
    border-top: 1px solid #7a7a7a;
    border-left: 1px solid #7a7a7a;
    border-bottom: 1px solid #c6c6c6;
    border-right: 1px solid #c6c6c6;
    border-radius: 0px;
    padding: 4px 6px;
    color: #111111;
    font-family: "Consolas", monospace;
    font-size: 12px;
}
QLineEdit:focus {
    border: 1px solid #0078d7;
}
QLineEdit:disabled {
    background-color: #e8e8e8;
    color: #777777;
}
QComboBox {
    background-color: #ffffff;
    border-top: 1px solid #7a7a7a;
    border-left: 1px solid #7a7a7a;
    border-bottom: 1px solid #c6c6c6;
    border-right: 1px solid #c6c6c6;
    border-radius: 0px;
    padding: 3px 8px;
    color: #111111;
    min-height: 18px;
}
QComboBox:focus {
    border: 1px solid #0078d7;
}
QComboBox:disabled {
    background-color: #e8e8e8;
    color: #777777;
}
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 20px;
    border-left: 1px solid #bdbdbd;
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #f8f8f8, stop:1 #dedede);
}
QComboBox QAbstractItemView {
    background-color: #ffffff;
    color: #111111;
    border: 1px solid #8a8a8a;
    selection-background-color: #0078d7;
    selection-color: #ffffff;
}
QPushButton {
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #f9f9f9, stop:1 #dfdfdf);
    border: 1px solid #adadad;
    border-radius: 2px;
    padding: 4px 10px;
    color: #111111;
    font-weight: 400;
}
QPushButton:hover {
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #f2f9ff, stop:1 #d9ecff);
    border-color: #0078d7;
}
QPushButton:pressed {
    background-color: #cce4f7;
    border-color: #005499;
}
QPushButton:disabled {
    background-color: #e7e7e7;
    border-color: #c8c8c8;
    color: #8c8c8c;
}
QPushButton#PrimaryButton {
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #f3f9ff, stop:1 #cfe6fc);
    border: 1px solid #0078d7;
    color: #003a6c;
    font-weight: 600;
    padding: 5px 14px;
}
QPushButton#PrimaryButton:hover {
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #e3f2ff, stop:1 #b8dcff);
    border-color: #005a9e;
}
QPushButton#PrimaryButton:pressed {
    background-color: #a9d3fa;
}
QPushButton#PrimaryButton:disabled {
    background-color: #e7e7e7;
    border-color: #c8c8c8;
    color: #8c8c8c;
}
QPushButton#DangerButton {
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #fff5f5, stop:1 #f8d4d4);
    border: 1px solid #c94a4a;
    color: #7a1212;
    font-weight: 600;
    padding: 5px 12px;
}
QPushButton#DangerButton:hover {
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #ffe8e8, stop:1 #f4bdbd);
    border-color: #a32626;
}
QPushButton#ClassicToolButton {
    padding: 3px 8px;
    min-height: 22px;
    font-size: 11px;
}
QCheckBox {
    spacing: 5px;
    background: transparent;
    color: #111111;
}
QCheckBox:disabled {
    color: #8c8c8c;
}
QProgressBar {
    background-color: #ffffff;
    border-top: 1px solid #7a7a7a;
    border-left: 1px solid #7a7a7a;
    border-bottom: 1px solid #d4d4d4;
    border-right: 1px solid #d4d4d4;
    height: 13px;
    text-align: center;
    color: #111111;
    font-size: 10px;
}
QProgressBar::chunk {
    background-color: #06b025;
}
QListWidget {
    background-color: #ffffff;
    border-top: 1px solid #7a7a7a;
    border-left: 1px solid #7a7a7a;
    border-bottom: 1px solid #d4d4d4;
    border-right: 1px solid #d4d4d4;
    border-radius: 0px;
    padding: 2px;
    outline: none;
    color: #111111;
    font-family: "Consolas", monospace;
    font-size: 11px;
}
QListWidget::item {
    padding: 5px 6px;
    border-bottom: 1px solid #ececec;
}
QListWidget::item:hover {
    background-color: #e8f3ff;
}
QListWidget::item:selected {
    background-color: #0078d7;
    color: #ffffff;
}
QStatusBar {
    background-color: #f0f0f0;
    color: #222222;
    border-top: 1px solid #c0c0c0;
}
QStatusBar::item {
    border: 1px solid #cfcfcf;
    border-radius: 0px;
}
QLabel#StatusCell {
    padding: 1px 8px;
    color: #222222;
    font-size: 11px;
    background: transparent;
}
QLabel#StatusTimeCell {
    padding: 1px 8px;
    color: #111111;
    font-family: "Consolas", monospace;
    font-size: 11px;
    font-weight: 600;
    background: transparent;
}
"""


THEMES: dict[str, ThemeSpec] = {
    THEME_CLASSIC: ThemeSpec(
        id=THEME_CLASSIC,
        name="Clássico (VLC / MPC)",
        description="Interface clássica inspirada em utilitários e players tradicionais de desktop",
        stylesheet=CLASSIC_STYLESHEET,
    ),
    THEME_MODERN: ThemeSpec(
        id=THEME_MODERN,
        name="Moderno (Escuro)",
        description="Visual moderno em modo escuro com cards arredondados",
        stylesheet=DARK_STYLESHEET,
    ),
}


def get_theme(theme_id: str) -> ThemeSpec:
    return THEMES.get(theme_id, THEMES[THEME_CLASSIC])


def build_qt_palette(theme_id: str) -> QPalette:
    pal = QPalette()
    if theme_id == THEME_CLASSIC:
        pal.setColor(QPalette.ColorRole.Window, QColor("#f0f0f0"))
        pal.setColor(QPalette.ColorRole.WindowText, QColor("#111111"))
        pal.setColor(QPalette.ColorRole.Base, QColor("#ffffff"))
        pal.setColor(QPalette.ColorRole.AlternateBase, QColor("#f5f5f5"))
        pal.setColor(QPalette.ColorRole.Text, QColor("#111111"))
        pal.setColor(QPalette.ColorRole.Button, QColor("#e1e1e1"))
        pal.setColor(QPalette.ColorRole.ButtonText, QColor("#111111"))
        pal.setColor(QPalette.ColorRole.Highlight, QColor("#0078d7"))
        pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
        pal.setColor(QPalette.ColorRole.ToolTipBase, QColor("#ffffe1"))
        pal.setColor(QPalette.ColorRole.ToolTipText, QColor("#111111"))
    else:
        pal.setColor(QPalette.ColorRole.Window, QColor("#0b1120"))
        pal.setColor(QPalette.ColorRole.WindowText, QColor("#e2e8f0"))
        pal.setColor(QPalette.ColorRole.Base, QColor("#0f172a"))
        pal.setColor(QPalette.ColorRole.AlternateBase, QColor("#111827"))
        pal.setColor(QPalette.ColorRole.Text, QColor("#f8fafc"))
        pal.setColor(QPalette.ColorRole.Button, QColor("#1e293b"))
        pal.setColor(QPalette.ColorRole.ButtonText, QColor("#f1f5f9"))
        pal.setColor(QPalette.ColorRole.Highlight, QColor("#0284c7"))
        pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
        pal.setColor(QPalette.ColorRole.ToolTipBase, QColor("#111827"))
        pal.setColor(QPalette.ColorRole.ToolTipText, QColor("#f8fafc"))
    return pal


def _render_classic_glyph(name: str, color: QColor, size: int = 16) -> QPixmap:
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setBrush(color)
    p.setPen(Qt.PenStyle.NoPen)

    if name == "download":
        p.drawRect(QRectF(6.5, 2.0, 3.0, 6.2))
        p.drawPolygon(QPolygonF([QPointF(3.5, 7.6), QPointF(12.5, 7.6), QPointF(8.0, 12.2)]))
        p.drawRect(QRectF(2.5, 13.0, 11.0, 1.6))
    elif name == "cancel":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(color, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(3.5, 3.5), QPointF(12.5, 12.5))
        p.drawLine(QPointF(12.5, 3.5), QPointF(3.5, 12.5))
    elif name == "paste":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(color, 1.3))
        p.drawRect(QRectF(3.5, 3.5, 9.0, 10.5))
        p.setBrush(color)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRect(QRectF(5.6, 2.0, 4.8, 2.5))
        p.drawRect(QRectF(5.5, 6.8, 5.0, 1.2))
        p.drawRect(QRectF(5.5, 9.2, 5.0, 1.2))
    elif name == "inspect":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(color, 1.5))
        p.drawEllipse(QRectF(2.5, 2.5, 7.8, 7.8))
        p.setPen(QPen(color, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(9.3, 9.3), QPointF(13.5, 13.5))
    elif name == "folder":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(color, 1.4))
        p.drawPolygon(
            QPolygonF(
                [
                    QPointF(2.0, 4.0),
                    QPointF(6.2, 4.0),
                    QPointF(7.6, 5.5),
                    QPointF(14.0, 5.5),
                    QPointF(14.0, 12.5),
                    QPointF(2.0, 12.5),
                ]
            )
        )
    elif name == "play":
        p.drawPolygon(QPolygonF([QPointF(4.0, 2.5), QPointF(13.5, 8.0), QPointF(4.0, 13.5)]))
    elif name == "clear":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(color, 1.3))
        p.drawRect(QRectF(4.0, 4.5, 8.0, 9.2))
        p.drawLine(QPointF(2.8, 4.5), QPointF(13.2, 4.5))
        p.drawLine(QPointF(6.2, 2.6), QPointF(9.8, 2.6))

    p.end()
    return pm


def make_classic_icon(name: str) -> QIcon:
    icon = QIcon()
    icon.addPixmap(_render_classic_glyph(name, QColor("#1f2328")), QIcon.Mode.Normal)
    icon.addPixmap(_render_classic_glyph(name, QColor("#9a9a9a")), QIcon.Mode.Disabled)
    return icon
