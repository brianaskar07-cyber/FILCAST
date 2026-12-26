"""Dual-theme v6 atelier UI kit: atmospheric canvas, tick-ring HUD gauges, smoked glass, and spline charts."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PySide6.QtCore import QEasingCurve, QPointF, QRectF, QSize, Qt, QVariantAnimation, Signal
from PySide6.QtGui import (
    QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath, QPalette,
    QPen, QPixmap, QRadialGradient,
)
from PySide6.QtWidgets import (
    QButtonGroup, QFrame, QHBoxLayout, QLabel, QProxyStyle, QPushButton,
    QSizePolicy, QStyle, QVBoxLayout, QWidget,
)

ASSETS = (Path(__file__).resolve().parent / "assets").as_posix()

THEMES = {
    "dark": {
        "name": "dark",
        "ground": "#0c0f22",
        "surface": "#171a34",
        "surface_alt": "#1b1f3d",
        "surface_table": "#151831",
        "surface_well": "#111428",
        "surface_subtle": "#23284a",
        "surface_hover": "#2d335c",
        "glass": (20, 22, 44, 178),
        "glass_css": "rgba(18, 21, 42, 0.68)",
        "glass_alt_css": "rgba(22, 25, 48, 0.62)",
        "glass_well_css": "rgba(255, 255, 255, 0.055)",
        "glass_border_css": "rgba(255, 255, 255, 0.085)",
        "border": "#2a315a",
        "border_strong": "#3e4778",
        "rail": "#0d1024",
        "rail_hover": "#1b2040",
        "rail_active": "#262c54",
        "rail_marker": "#f9743c",
        "rail_text": "#edf2fb",
        "rail_muted": "#9eabc9",
        "rail_border": "#252b52",
        "ink": "#edf2fb",
        "ink_strong": "#ffffff",
        "table_ink": "#dbe2f5",
        "table_alt": "#141730",
        "muted": "#9eabc9",
        "signal": "#f9743c",
        "signal_fg": "#120e1a",
        "signal_hover": "#ff8754",
        "signal_pressed": "#df602a",
        "signal_tint": "#2c2238",
        "signal_accent": "#5ec8e5",
        "series_primary": "#5ec8e5",
        "series_secondary": "#ff8c2e",
        "series_ref": "#9eabc9",
        "normal": "#4ade80",
        "normal_text": "#7ceaa4",
        "normal_tint": "#162d36",
        "normal_border": "#2a5d54",
        "warning": "#f59e0b",
        "warning_text": "#fbbf24",
        "warning_tint": "#2e212e",
        "warning_border": "#6f4a34",
        "danger": "#f43f5e",
        "danger_text": "#fb7185",
        "danger_tint": "#341a2b",
        "danger_border": "#7a354d",
        "gauge_track": "#1a1e3b",
        "grid_line": "#252b4f",
        "schematic_bg": "#141730",
        "schematic_well": "#0e1124",
        "schematic_pipe": "#313b66",
        "schematic_pipe_on": "#4c82ad",
        "tooltip_bg": "#0b0d1f",
        "chev_down": f"{ASSETS}/chev_down_dark.png",
        "chev_down_dis": f"{ASSETS}/chev_down_dark_disabled.png",
        "chev_up_sm": f"{ASSETS}/chev_up_sm_dark.png",
        "chev_up_sm_dis": f"{ASSETS}/chev_up_sm_dark_disabled.png",
        "chev_down_sm": f"{ASSETS}/chev_down_sm_dark.png",
        "chev_down_sm_dis": f"{ASSETS}/chev_down_sm_dark_disabled.png",
    },
    "light": {
        "name": "light",
        "ground": "#eef2f6",
        "surface": "#ffffff",
        "surface_alt": "#ffffff",
        "surface_table": "#ffffff",
        "surface_well": "#f4f7f9",
        "surface_subtle": "#e7eef2",
        "surface_hover": "#dce6ec",
        "glass": (255, 255, 255, 208),
        "glass_css": "rgba(255, 255, 255, 0.80)",
        "glass_alt_css": "rgba(255, 255, 255, 0.74)",
        "glass_well_css": "rgba(255, 255, 255, 0.86)",
        "glass_border_css": "rgba(19, 34, 41, 0.09)",
        "border": "#dbe3e9",
        "border_strong": "#bac7d1",
        "rail": "#ffffff",
        "rail_hover": "#edf2f5",
        "rail_active": "#0b6f68",
        "rail_marker": "#0b6f68",
        "rail_text": "#132229",
        "rail_muted": "#4c5e66",
        "rail_border": "#d2dce3",
        "ink": "#132229",
        "ink_strong": "#0d181e",
        "table_ink": "#1a2a31",
        "table_alt": "#f8fafb",
        "muted": "#4c5e66",
        "signal": "#0b6f68",
        "signal_fg": "#ffffff",
        "signal_hover": "#085c56",
        "signal_pressed": "#064944",
        "signal_tint": "#e4f2f0",
        "signal_accent": "#0b6f68",
        "series_primary": "#0b6f68",
        "series_secondary": "#c2640c",
        "series_ref": "#5a6c75",
        "normal": "#0b6f68",
        "normal_text": "#0b6f68",
        "normal_tint": "#e6f4f2",
        "normal_border": "#b4d7d2",
        "warning": "#b45309",
        "warning_text": "#92400e",
        "warning_tint": "#fef6eb",
        "warning_border": "#ebd0ad",
        "danger": "#be123c",
        "danger_text": "#be123c",
        "danger_tint": "#fef0f2",
        "danger_border": "#e8bcc4",
        "gauge_track": "#e2e8ed",
        "grid_line": "#e8edf2",
        "schematic_bg": "#15232b",
        "schematic_well": "#0e1920",
        "schematic_pipe": "#384b54",
        "schematic_pipe_on": "#4fa69e",
        "tooltip_bg": "#ffffff",
        "chev_down": f"{ASSETS}/chev_down.png",
        "chev_down_dis": f"{ASSETS}/chev_down_disabled.png",
        "chev_up_sm": f"{ASSETS}/chev_up_sm.png",
        "chev_up_sm_dis": f"{ASSETS}/chev_up_sm_disabled.png",
        "chev_down_sm": f"{ASSETS}/chev_down_sm.png",
        "chev_down_sm_dis": f"{ASSETS}/chev_down_sm_disabled.png",
    },
}

_ACTIVE_THEME = "dark"


def set_active_theme(name):
    global _ACTIVE_THEME
    _ACTIVE_THEME = name if name in THEMES else "dark"


def current_theme():
    return _ACTIVE_THEME


def theme_tokens(name=None):
    return THEMES.get(name or _ACTIVE_THEME, THEMES["dark"])


def build_stylesheet(theme_name=None):
    t = theme_tokens(theme_name)
    is_dark = t["name"] == "dark"
    dis_txt = "#6b7699" if is_dark else "#8a989e"
    dis_bg = "#1b1f3b" if is_dark else "#e4eaee"
    dis_sec_bg = "#161933" if is_dark else "#eff3f6"
    sel_bg = "rgba(94, 200, 229, 0.24)" if is_dark else "#d6ece9"
    scroll_h = "rgba(158, 171, 201, 0.34)" if is_dark else "#b8c5cf"
    scroll_hh = "rgba(158, 171, 201, 0.62)" if is_dark else "#8ea0ad"
    focus_ring = t["signal_accent"]
    notch_bg = "transparent" if is_dark else "rgba(255, 255, 255, 0.86)"
    notch_bd = "0" if is_dark else "1px solid rgba(19, 34, 41, 0.09)"
    nav_text = "#a1aecf" if is_dark else "#4c5e66"
    nav_hover = "#ffffff" if is_dark else "#0d181e"
    cardless_dec_normal = "rgba(22, 45, 54, 0.58)" if is_dark else "rgba(230, 244, 242, 0.84)"
    cardless_dec_warn = "rgba(44, 29, 38, 0.64)" if is_dark else "rgba(254, 246, 235, 0.86)"
    cardless_dec_err = "rgba(50, 23, 38, 0.66)" if is_dark else "rgba(254, 240, 242, 0.86)"
    table_hdr_bg = "rgba(14, 17, 36, 0.70)" if is_dark else "rgba(244, 247, 249, 0.88)"
    table_row_alt = "rgba(255, 255, 255, 0.02)" if is_dark else "rgba(19, 34, 41, 0.02)"
    switch_track = "rgba(255, 255, 255, 0.05)" if is_dark else "rgba(255, 255, 255, 0.86)"
    switch_bd = "rgba(255, 255, 255, 0.10)" if is_dark else "rgba(19, 34, 41, 0.10)"
    switch_active_bg = "rgba(255, 255, 255, 0.15)" if is_dark else "#0b6f68"
    switch_active_fg = "#ffffff" if is_dark else "#ffffff"
    user_mode_bg = "rgba(94, 200, 229, 0.16)" if is_dark else "#e1f2f0"
    user_mode_fg = "#9be8ff" if is_dark else "#0b6f68"
    user_mode_bd = "rgba(94, 200, 229, 0.34)" if is_dark else "#b3d7d2"
    sim_mode_bg = "rgba(245, 158, 11, 0.12)" if is_dark else "rgba(254, 246, 235, 0.86)"
    sim_mode_bd = "rgba(245, 158, 11, 0.28)" if is_dark else "#ebd0ad"
    sec_btn_bg = "rgba(255, 255, 255, 0.055)" if is_dark else "rgba(255, 255, 255, 0.84)"
    sec_btn_hover = "rgba(255, 255, 255, 0.10)" if is_dark else "#ffffff"
    sec_btn_bd = "rgba(255, 255, 255, 0.11)" if is_dark else "rgba(19, 34, 41, 0.12)"
    danger_hover_bg = "rgba(244, 63, 94, 0.15)" if is_dark else "rgba(190, 18, 60, 0.08)"
    danger_hover_bd = "rgba(244, 63, 94, 0.38)" if is_dark else "rgba(190, 18, 60, 0.28)"
    input_bg = "rgba(255, 255, 255, 0.055)" if is_dark else "rgba(255, 255, 255, 0.88)"
    input_bd = "rgba(255, 255, 255, 0.10)" if is_dark else "rgba(19, 34, 41, 0.11)"
    input_hover_bd = "rgba(255, 255, 255, 0.22)" if is_dark else "rgba(19, 34, 41, 0.24)"
    return f"""
QWidget {{
    font-family: 'Segoe UI';
    font-size: 13px;
    color: {t['ink']};
}}
QMainWindow {{
    background: {t['ground']};
}}
QScrollArea#page, QScrollArea#page QWidget#qt_scrollarea_viewport, QWidget#pageBody {{
    background: transparent;
    border: 0;
}}
QDialog, QMessageBox, QInputDialog {{
    background: {t['surface']};
    color: {t['ink']};
}}
QFrame#topbar {{
    background: transparent;
    border: 0;
}}
QFrame#brandNotch {{
    background: {notch_bg};
    border: {notch_bd};
    border-radius: 16px;
}}
QLabel#brand {{
    color: {t['ink_strong']};
    font-family: 'Bahnschrift';
    font-size: 18px;
    font-weight: 700;
    letter-spacing: 0.8px;
}}
QLabel#brandSub {{
    color: {t['muted']};
    font-size: 10.5px;
}}
QPushButton#navTab {{
    background: transparent;
    color: {nav_text};
    border: 0;
    padding: 8px 6px 12px 6px;
    font-size: 13px;
    font-weight: 500;
    min-height: 22px;
}}
QPushButton#navTab:hover {{
    color: {nav_hover};
}}
QPushButton#navTab:checked {{
    color: {t['ink_strong']};
    font-weight: 600;
}}
QFrame#themeSwitch {{
    background: {switch_track};
    border: 1px solid {switch_bd};
    border-radius: 999px;
}}
QPushButton#switchOpt {{
    background: transparent;
    color: {t['muted']};
    border: 0;
    border-radius: 999px;
    padding: 4px 10px;
    font-size: 11.5px;
    font-weight: 600;
    min-height: 18px;
}}
QPushButton#switchOpt:hover {{
    color: {t['ink_strong']};
}}
QPushButton#switchOpt:checked {{
    background: {switch_active_bg};
    color: {switch_active_fg};
}}
QFrame#footer {{
    background: transparent;
    border-top: 1px solid {t['glass_border_css']};
}}
QLabel#pageTitle {{
    font-size: 22px;
    font-weight: 600;
    color: {t['ink_strong']};
}}
QLabel#pageSub, QLabel#muted {{
    color: {t['muted']};
    font-size: 12px;
}}
QLabel#monoNote {{
    color: {t['ink']};
    font-family: 'Consolas';
    font-size: 12px;
    background: {t['glass_well_css']};
    border: 1px solid {t['glass_border_css']};
    border-radius: 10px;
    padding: 10px 14px;
}}
QLabel#mode {{
    border-radius: 999px;
    padding: 4px 12px;
    font-size: 11.5px;
    font-weight: 600;
}}
QLabel#mode[kind="sim"] {{
    background: {sim_mode_bg};
    color: {t['warning_text']};
    border: 1px solid {sim_mode_bd};
}}
QLabel#mode[kind="user"] {{
    background: {user_mode_bg};
    color: {user_mode_fg};
    border: 1px solid {user_mode_bd};
}}
QLabel#livePill {{
    border-radius: 999px;
    padding: 4px 11px;
    font-size: 11.5px;
    font-weight: 500;
    background: transparent;
    color: {t['muted']};
    border: 1px solid transparent;
}}
QLabel#livePill[active="true"] {{
    background: {t['normal_tint']};
    color: {t['normal_text']};
    border: 1px solid {t['normal_border']};
    font-weight: 600;
}}
QFrame#mismatchBanner {{
    background: {cardless_dec_warn};
    border: 1px solid {t['warning_border']};
    border-radius: 14px;
}}
QLabel#sectionTitle {{
    font-size: 13.5px;
    font-weight: 600;
    color: {t['ink_strong']};
}}
QLabel#cardTitle {{
    font-size: 14px;
    font-weight: 600;
    color: {t['ink_strong']};
}}
QLabel#cardTitleCompact {{
    font-size: 12px;
    font-weight: 600;
    color: {t['ink_strong']};
}}
QLabel#heading {{
    font-size: 16.5px;
    font-weight: 600;
    color: {t['ink_strong']};
}}
QLabel#metricLabel {{
    color: {t['muted']};
    font-size: 11.5px;
    font-weight: 600;
}}
QLabel#metricValue {{
    color: {t['ink_strong']};
    font-family: 'Bahnschrift';
    font-size: 26px;
    font-weight: 600;
}}
QLabel#scoreValue {{
    color: {t['ink_strong']};
    font-family: 'Bahnschrift';
    font-size: 24px;
    font-weight: 600;
}}
QLabel#metricHint {{
    color: {t['muted']};
    font-size: 12px;
}}
QFrame#metric {{
    background: {t['glass_alt_css']};
    border: 1px solid {t['glass_border_css']};
    border-radius: 15px;
}}
QFrame#card {{
    background: {t['glass_css']};
    border: 1px solid {t['glass_border_css']};
    border-radius: 16px;
}}
QFrame#decision {{
    background: {cardless_dec_normal};
    border: 1px solid {t['normal_border']};
    border-radius: 16px;
}}
QFrame#decision[state="warning"] {{
    background: {cardless_dec_warn};
    border: 1px solid {t['warning_border']};
}}
QFrame#decision[state="error"] {{
    background: {cardless_dec_err};
    border: 1px solid {t['danger_border']};
}}
QFrame#decisionBar {{
    background: {t['normal']};
    border: 0;
    border-radius: 2px;
}}
QFrame#decisionBar[state="warning"] {{
    background: {t['warning']};
}}
QFrame#decisionBar[state="error"] {{
    background: {t['danger']};
}}
QLabel#decisionValue {{
    font-family: 'Bahnschrift';
    font-size: 26px;
    font-weight: 600;
    color: {t['normal_text']};
}}
QLabel#decisionValue[state="warning"] {{
    color: {t['warning_text']};
}}
QLabel#decisionValue[state="error"] {{
    color: {t['danger_text']};
}}
QLabel#decisionSub {{
    color: {t['ink_strong']};
    font-family: 'Bahnschrift';
    font-size: 15px;
    font-weight: 500;
}}
QFrame#hairline {{
    background: {t['glass_border_css']};
    border: 0;
    min-height: 1px;
    max-height: 1px;
}}
QFrame#emptyWell {{
    background: {t['glass_alt_css']};
    border: 1px dashed {t['border_strong']};
    border-radius: 16px;
}}
QFrame#methodFormula {{
    background: {t['glass_well_css']};
    border: 1px solid {t['glass_border_css']};
    border-radius: 10px;
}}
QLabel#formulaText {{
    color: {t['ink_strong']};
    font-family: 'Bahnschrift';
    font-size: 13.5px;
    font-weight: 500;
}}
QPushButton {{
    background: {t['signal']};
    color: {t['signal_fg']};
    border: 0;
    border-radius: 17px;
    padding: 7px 18px;
    min-height: 20px;
    font-weight: 600;
    font-size: 12.5px;
}}
QPushButton:hover {{
    background: {t['signal_hover']};
}}
QPushButton:pressed {{
    background: {t['signal_pressed']};
}}
QPushButton:focus {{
    border: 2px solid {focus_ring};
    padding: 5px 16px;
}}
QPushButton:disabled {{
    background: {dis_bg};
    color: {dis_txt};
    border: 0;
}}
QPushButton#secondary {{
    background: {sec_btn_bg};
    color: {t['ink']};
    border: 1px solid {sec_btn_bd};
    font-weight: 500;
}}
QPushButton#secondary:hover {{
    background: {sec_btn_hover};
    border-color: {t['border_strong']};
}}
QPushButton#secondary:pressed {{
    background: {t['surface_alt']};
}}
QPushButton#secondary:disabled {{
    background: {dis_sec_bg};
    color: {dis_txt};
    border-color: {t['border']};
}}
QPushButton#danger {{
    background: transparent;
    color: {t['danger_text']};
    border: 1px solid transparent;
    font-weight: 500;
}}
QPushButton#danger:hover {{
    background: {danger_hover_bg};
    border-color: {danger_hover_bd};
}}
QPushButton#danger:disabled {{
    background: transparent;
    color: {dis_txt};
    border: 0;
}}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QPlainTextEdit {{
    background: {input_bg};
    color: {t['ink_strong']};
    border: 1px solid {input_bd};
    border-radius: 10px;
    padding: 5px 11px;
    min-height: 19px;
    selection-background-color: {sel_bg};
    selection-color: {t['ink_strong']};
}}
QLineEdit:hover, QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover {{
    border-color: {input_hover_bd};
}}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QPlainTextEdit:focus {{
    border: 1.5px solid {t['signal_accent']};
    padding: 4px 10px;
}}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled {{
    background: {dis_sec_bg};
    color: {dis_txt};
    border-color: {t['glass_border_css']};
}}
QComboBox {{
    padding-right: 28px;
}}
QComboBox::drop-down {{
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 26px;
    border: 0;
    background: transparent;
}}
QComboBox::down-arrow {{
    image: url("{t['chev_down']}");
    width: 12px;
    height: 12px;
}}
QComboBox::down-arrow:disabled {{
    image: url("{t['chev_down_dis']}");
}}
QComboBox QAbstractItemView {{
    background: {t['surface_alt']};
    color: {t['ink_strong']};
    border: 1px solid {t['border_strong']};
    border-radius: 10px;
    selection-background-color: {t['signal_tint']};
    selection-color: {t['ink_strong']};
    padding: 4px;
    outline: 0;
}}
QSpinBox, QDoubleSpinBox {{
    padding-right: 22px;
}}
QSpinBox::up-button, QDoubleSpinBox::up-button {{
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 20px;
    border: 0;
    border-top-right-radius: 10px;
    background: transparent;
    margin: 2px 2px 0 0;
}}
QSpinBox::down-button, QDoubleSpinBox::down-button {{
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    width: 20px;
    border: 0;
    border-bottom-right-radius: 10px;
    background: transparent;
    margin: 0 2px 2px 0;
}}
QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {{
    background: {sec_btn_bg};
}}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{
    image: url("{t['chev_up_sm']}");
    width: 10px;
    height: 8px;
}}
QSpinBox::up-arrow:disabled, QDoubleSpinBox::up-arrow:disabled {{
    image: url("{t['chev_up_sm_dis']}");
}}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{
    image: url("{t['chev_down_sm']}");
    width: 10px;
    height: 8px;
}}
QSpinBox::down-arrow:disabled, QDoubleSpinBox::down-arrow:disabled {{
    image: url("{t['chev_down_sm_dis']}");
}}
QCheckBox {{
    spacing: 8px;
    min-height: 24px;
    color: {t['ink']};
}}
QCheckBox::indicator {{
    width: 16px;
    height: 16px;
}}
QTableWidget {{
    background: {t['glass_css']};
    alternate-background-color: {table_row_alt};
    color: {t['table_ink']};
    border: 1px solid {t['glass_border_css']};
    border-radius: 14px;
    gridline-color: transparent;
    selection-background-color: {sel_bg};
    selection-color: {t['ink_strong']};
    outline: 0;
}}
QTableWidget::item {{
    padding: 6px 10px;
    border-bottom: 1px solid {t['grid_line']};
}}
QTableWidget#gridTable {{
    gridline-color: {t['grid_line']};
}}
QTableWidget:focus {{
    border: 2px solid {t['signal_accent']};
}}
QHeaderView::section {{
    background: {table_hdr_bg};
    color: {t['muted']};
    font-weight: 600;
    font-size: 11.5px;
    padding: 9px 10px;
    border: 0;
    border-bottom: 1px solid {t['glass_border_css']};
}}
QTableWidget#packetLog {{
    border-radius: 10px;
}}
QTableWidget#packetLog::item {{
    padding: 2px 8px;
}}
QTableWidget#packetLog QHeaderView::section {{
    padding: 2px 8px;
    font-size: 11px;
}}
QScrollArea {{
    border: 0;
    background: transparent;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 9px;
    margin: 3px 1px;
}}
QScrollBar::handle:vertical {{
    background: {scroll_h};
    border-radius: 4px;
    min-height: 32px;
}}
QScrollBar::handle:vertical:hover {{
    background: {scroll_hh};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: none;
    height: 0;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 9px;
    margin: 1px 3px;
}}
QScrollBar::handle:horizontal {{
    background: {scroll_h};
    border-radius: 4px;
    min-width: 32px;
}}
QScrollBar::handle:horizontal:hover {{
    background: {scroll_hh};
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
    background: none;
    width: 0;
}}
QToolTip {{
    background: {t['tooltip_bg']};
    color: {t['ink_strong']};
    border: 1px solid {t['border_strong']};
    border-radius: 8px;
    padding: 6px 10px;
    font-size: 12px;
}}
"""


def build_palette(theme_name=None):
    t = theme_tokens(theme_name)
    pal = QPalette()
    pal.setColor(QPalette.ColorRole.Window, QColor(t["ground"]))
    pal.setColor(QPalette.ColorRole.WindowText, QColor(t["ink"]))
    pal.setColor(QPalette.ColorRole.Base, QColor(t["surface_well"]))
    pal.setColor(QPalette.ColorRole.AlternateBase, QColor(t["table_alt"]))
    pal.setColor(QPalette.ColorRole.Text, QColor(t["ink_strong"]))
    pal.setColor(QPalette.ColorRole.Button, QColor(t["surface_subtle"]))
    pal.setColor(QPalette.ColorRole.ButtonText, QColor(t["ink"]))
    pal.setColor(QPalette.ColorRole.BrightText, QColor("#FFFFFF"))
    pal.setColor(QPalette.ColorRole.ToolTipBase, QColor(t["tooltip_bg"]))
    pal.setColor(QPalette.ColorRole.ToolTipText, QColor(t["ink_strong"]))
    pal.setColor(QPalette.ColorRole.Highlight, QColor(t["signal"]))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor(t["signal_fg"]))
    pal.setColor(QPalette.ColorRole.PlaceholderText, QColor(t["muted"]))
    pal.setColor(QPalette.ColorRole.Mid, QColor(t["border_strong"]))
    pal.setColor(QPalette.ColorRole.Dark, QColor(t["muted"]))
    pal.setColor(QPalette.ColorRole.Light, QColor(t["surface"]))
    dis = QColor("#6b7699" if t["name"] == "dark" else "#8a989e")
    pal.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, dis)
    pal.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, dis)
    pal.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText, dis)
    return pal


class InstrumentStyle(QProxyStyle):
    """Draw crisp rounded vector checkboxes in both themes."""

    def drawPrimitive(self, element, option, painter, widget=None):
        if element == QStyle.PrimitiveElement.PE_IndicatorCheckBox:
            t = theme_tokens()
            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            rect = QRectF(option.rect).adjusted(1, 1, -1, -1)
            checked = bool(option.state & QStyle.StateFlag.State_On)
            hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
            enabled = bool(option.state & QStyle.StateFlag.State_Enabled)
            if checked:
                fill = QColor(t["signal"] if enabled else t["border_strong"])
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(fill)
                painter.drawRoundedRect(rect, 4.5, 4.5)
                pen = QPen(QColor(t["signal_fg"]), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
                painter.setPen(pen)
                path = QPainterPath()
                path.moveTo(rect.left() + rect.width() * 0.24, rect.top() + rect.height() * 0.52)
                path.lineTo(rect.left() + rect.width() * 0.43, rect.top() + rect.height() * 0.72)
                path.lineTo(rect.left() + rect.width() * 0.77, rect.top() + rect.height() * 0.30)
                painter.drawPath(path)
            else:
                border = QColor(t["signal_accent"] if hovered and enabled else t["border_strong"])
                painter.setPen(QPen(border, 1.3))
                painter.setBrush(QColor(t["surface_well"] if enabled else t["surface_subtle"]))
                painter.drawRoundedRect(rect, 4.5, 4.5)
            painter.restore()
            return
        super().drawPrimitive(element, option, painter, widget)


def make_font(family, size_pt, weight=QFont.Weight.Normal):
    font = QFont(family)
    font.setPointSizeF(float(size_pt))
    font.setWeight(weight)
    return font


def fmt_id_number(value, decimals=2):
    text = f"{float(value):,.{decimals}f}"
    return text.replace(",", "|").replace(".", ",").replace("|", ".")


def smart_decimals(span, high):
    if max(abs(high), span) >= 100 or span >= 40:
        return 0
    if span >= 4:
        return 1
    if span >= 0.4:
        return 2
    return 3


def draw_icon_pixmap(name, color_hex, size=18):
    """Draw monochrome 1.6px-stroke instrument icons at 2x scale."""
    scale = 2
    pix = QPixmap(size * scale, size * scale)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(scale, scale)
    pen = QPen(QColor(color_hex), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)

    if name == "monitor":
        p.drawRoundedRect(QRectF(2.2, 3.0, 13.6, 12.0), 2.6, 2.6)
        path = QPainterPath()
        path.moveTo(4.6, 9.8)
        path.lineTo(6.9, 9.8)
        path.lineTo(8.3, 6.4)
        path.lineTo(10.0, 12.0)
        path.lineTo(11.3, 9.2)
        path.lineTo(13.4, 9.2)
        p.drawPath(path)
    elif name == "device":
        p.drawRoundedRect(QRectF(4.8, 4.8, 8.4, 8.4), 1.8, 1.8)
        p.drawRect(QRectF(7.2, 7.2, 3.6, 3.6))
        for offset in (6.8, 9.0, 11.2):
            p.drawLine(QPointF(offset, 2.4), QPointF(offset, 4.6))
            p.drawLine(QPointF(offset, 13.4), QPointF(offset, 15.6))
            p.drawLine(QPointF(2.4, offset), QPointF(4.6, offset))
            p.drawLine(QPointF(13.4, offset), QPointF(15.6, offset))
    elif name == "acquisition":
        p.drawLine(QPointF(2.6, 12.2), QPointF(11.2, 12.2))
        p.drawLine(QPointF(9.0, 10.0), QPointF(11.4, 12.2))
        p.drawLine(QPointF(9.0, 14.4), QPointF(11.4, 12.2))
        p.drawArc(QRectF(6.8, 2.6, 8.8, 8.8), 15 * 16, 100 * 16)
        p.drawArc(QRectF(9.2, 5.0, 4.6, 4.6), 15 * 16, 100 * 16)
        p.setBrush(QColor(color_hex))
        p.drawEllipse(QPointF(13.5, 12.2), 1.5, 1.5)
    elif name == "dataset":
        p.drawRoundedRect(QRectF(2.4, 2.8, 13.2, 12.4), 2.2, 2.2)
        p.drawLine(QPointF(2.4, 6.8), QPointF(15.6, 6.8))
        p.drawLine(QPointF(2.4, 10.8), QPointF(15.6, 10.8))
        p.drawLine(QPointF(7.4, 6.8), QPointF(7.4, 15.2))
    elif name == "model":
        p.drawLine(QPointF(2.8, 2.8), QPointF(2.8, 15.0))
        p.drawLine(QPointF(2.8, 15.0), QPointF(15.4, 15.0))
        path = QPainterPath()
        path.moveTo(5.0, 12.2)
        path.lineTo(8.2, 8.6)
        path.lineTo(11.2, 9.8)
        path.lineTo(14.8, 4.8)
        p.drawPath(path)
        p.setBrush(QColor(color_hex))
        for pt in ((5.0, 12.2), (8.2, 8.6), (11.2, 9.8), (14.8, 4.8)):
            p.drawEllipse(QPointF(*pt), 1.15, 1.15)
    elif name == "methods":
        p.drawRoundedRect(QRectF(3.0, 2.4, 12.0, 13.2), 2.0, 2.0)
        p.drawLine(QPointF(5.8, 6.2), QPointF(12.2, 6.2))
        p.drawLine(QPointF(5.8, 9.2), QPointF(12.2, 9.2))
        p.drawLine(QPointF(5.8, 12.2), QPointF(9.6, 12.2))
    elif name == "settings":
        for y, knob_x in ((4.8, 7.0), (9.0, 11.4), (13.2, 6.0)):
            p.drawLine(QPointF(2.6, y), QPointF(knob_x - 1.8, y))
            p.drawLine(QPointF(knob_x + 1.8, y), QPointF(15.4, y))
            p.drawEllipse(QPointF(knob_x, y), 1.65, 1.65)
    elif name == "sun":
        p.drawEllipse(QPointF(9.0, 9.0), 3.2, 3.2)
        for deg in range(0, 360, 45):
            rad = math.radians(deg)
            p.drawLine(
                QPointF(9.0 + 5.0 * math.cos(rad), 9.0 + 5.0 * math.sin(rad)),
                QPointF(9.0 + 6.5 * math.cos(rad), 9.0 + 6.5 * math.sin(rad)),
            )
    elif name == "moon":
        path = QPainterPath()
        path.moveTo(11.8, 3.6)
        path.arcTo(QRectF(3.4, 3.4, 11.2, 11.2), 62, 232)
        path.arcTo(QRectF(7.2, 3.6, 8.6, 8.6), 240, -172)
        p.drawPath(path)
    elif name == "chev_left":
        path = QPainterPath()
        path.moveTo(11.2, 4.2)
        path.lineTo(6.6, 9.0)
        path.lineTo(11.2, 13.8)
        p.drawPath(path)
    elif name == "chev_right":
        path = QPainterPath()
        path.moveTo(6.8, 4.2)
        path.lineTo(11.4, 9.0)
        path.lineTo(6.8, 13.8)
        p.drawPath(path)
    p.end()
    pix.setDevicePixelRatio(scale)
    return pix


class AmbientCanvas(QWidget):
    """Layered atmospheric gradient and subtle horizon wave silhouettes backdrop."""

    def __init__(self):
        super().__init__()
        self._bg_cache = None
        self._cache_key = None
        self.setAutoFillBackground(True)

    def invalidate_cache(self):
        self._cache_key = None
        self.update()

    def _render_backdrop(self, w, h, theme_name):
        dpr = max(1.0, float(self.devicePixelRatioF()))
        pix = QPixmap(int(round(w * dpr)), int(round(h * dpr)))
        pix.setDevicePixelRatio(dpr)
        p = QPainter(pix)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        if theme_name == "dark":
            sky = QLinearGradient(0, 0, 0, h)
            sky.setColorAt(0.0, QColor("#0b0d1f"))
            sky.setColorAt(0.45, QColor("#181533"))
            sky.setColorAt(0.76, QColor("#211938"))
            sky.setColorAt(1.0, QColor("#0c0f22"))
            p.fillRect(0, 0, w, h, sky)

            # Warm TRQ rim-light ambient glow behind hydraulic stage
            rim = QRadialGradient(QPointF(w * 0.62, h * 0.25), max(w, h) * 0.44)
            rim.setColorAt(0.0, QColor(255, 118, 28, 42))
            rim.setColorAt(0.55, QColor(180, 62, 34, 16))
            rim.setColorAt(1.0, QColor(0, 0, 0, 0))
            p.fillRect(0, 0, w, h, rim)

            cool = QRadialGradient(QPointF(w * 0.16, h * 0.14), max(w, h) * 0.42)
            cool.setColorAt(0.0, QColor(94, 200, 229, 22))
            cool.setColorAt(1.0, QColor(0, 0, 0, 0))
            p.fillRect(0, 0, w, h, cool)

            # Horizon silhouette fluid layers (Borea AI depth)
            p.setPen(Qt.PenStyle.NoPen)
            wave1 = QPainterPath()
            wave1.moveTo(0, h * 0.56)
            wave1.cubicTo(w * 0.26, h * 0.48, w * 0.62, h * 0.61, w, h * 0.50)
            wave1.lineTo(w, h)
            wave1.lineTo(0, h)
            wave1.closeSubpath()
            p.setBrush(QColor(74, 44, 84, 42))
            p.drawPath(wave1)

            wave2 = QPainterPath()
            wave2.moveTo(0, h * 0.72)
            wave2.cubicTo(w * 0.34, h * 0.64, w * 0.72, h * 0.78, w, h * 0.68)
            wave2.lineTo(w, h)
            wave2.lineTo(0, h)
            wave2.closeSubpath()
            p.setBrush(QColor(16, 15, 36, 118))
            p.drawPath(wave2)
        else:
            sky = QLinearGradient(0, 0, 0, h)
            sky.setColorAt(0.0, QColor("#e3ebf1"))
            sky.setColorAt(0.45, QColor("#eff4f7"))
            sky.setColorAt(1.0, QColor("#f7f9fb"))
            p.fillRect(0, 0, w, h, sky)

            # Subtle sea-glass & dusk-amber horizon glow (NavSav sky warmth)
            sea = QRadialGradient(QPointF(w * 0.58, h * 0.24), max(w, h) * 0.46)
            sea.setColorAt(0.0, QColor(11, 111, 104, 24))
            sea.setColorAt(0.65, QColor(78, 194, 182, 12))
            sea.setColorAt(1.0, QColor(0, 0, 0, 0))
            p.fillRect(0, 0, w, h, sea)

            dusk = QRadialGradient(QPointF(w * 0.14, h * 0.10), max(w, h) * 0.38)
            dusk.setColorAt(0.0, QColor(242, 181, 54, 24))
            dusk.setColorAt(1.0, QColor(0, 0, 0, 0))
            p.fillRect(0, 0, w, h, dusk)

            p.setPen(Qt.PenStyle.NoPen)
            wave1 = QPainterPath()
            wave1.moveTo(0, h * 0.58)
            wave1.cubicTo(w * 0.28, h * 0.50, w * 0.64, h * 0.62, w, h * 0.52)
            wave1.lineTo(w, h)
            wave1.lineTo(0, h)
            wave1.closeSubpath()
            p.setBrush(QColor(196, 214, 224, 92))
            p.drawPath(wave1)

            wave2 = QPainterPath()
            wave2.moveTo(0, h * 0.74)
            wave2.cubicTo(w * 0.35, h * 0.67, w * 0.74, h * 0.80, w, h * 0.71)
            wave2.lineTo(w, h)
            wave2.lineTo(0, h)
            wave2.closeSubpath()
            p.setBrush(QColor(225, 235, 241, 130))
            p.drawPath(wave2)

        p.end()
        return pix

    def paintEvent(self, event):
        w, h = max(1, self.width()), max(1, self.height())
        dpr = max(1.0, float(self.devicePixelRatioF()))
        key = (w, h, current_theme(), dpr)
        if self._bg_cache is None or self._cache_key != key:
            self._bg_cache = self._render_backdrop(w, h, current_theme())
            self._cache_key = key
        p = QPainter(self)
        p.drawPixmap(0, 0, self._bg_cache)


class BrandMark(QWidget):
    """Minimal geometric filter-cartridge mark."""

    def __init__(self, size=30):
        super().__init__()
        self.setFixedSize(size, size)

    def paintEvent(self, event):
        t = theme_tokens()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        grad = QLinearGradient(r.topLeft(), r.bottomRight())
        if t["name"] == "dark":
            grad.setColorAt(0.0, QColor("#0f78bd"))
            grad.setColorAt(1.0, QColor("#5ec8e5"))
        else:
            grad.setColorAt(0.0, QColor("#0b6f68"))
            grad.setColorAt(1.0, QColor("#3ea89e"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(grad)
        p.drawRoundedRect(r, 9, 9)
        p.setPen(QPen(QColor("#FFFFFF"), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        cy = r.center().y()
        p.drawLine(QPointF(r.left() + 4.5, cy), QPointF(r.left() + 8.5, cy))
        p.drawLine(QPointF(r.right() - 8.5, cy), QPointF(r.right() - 4.5, cy))
        p.setBrush(QColor("#101829" if t["name"] == "dark" else "#0c2228"))
        chamber = QRectF(r.center().x() - 5.2, r.top() + 5.8, 10.4, r.height() - 11.6)
        p.drawRoundedRect(chamber, 2.5, 2.5)
        p.setPen(QPen(QColor("#f9743c" if t["name"] == "dark" else "#f2b536"), 1.35, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for frac in (0.33, 0.50, 0.67):
            yy = chamber.top() + chamber.height() * frac
            p.drawLine(QPointF(chamber.left() + 2.4, yy), QPointF(chamber.right() - 2.4, yy))


class ThemeSwitch(QFrame):
    """Sleek segmented pill switch for Dark / Light theme."""

    themeSelected = Signal(str)

    def __init__(self):
        super().__init__()
        self.setObjectName("themeSwitch")
        self._collapsed = False
        layout = QHBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.setSpacing(3)
        self.btn_dark = QPushButton("Gelap")
        self.btn_light = QPushButton("Terang")
        for b, mode in ((self.btn_dark, "dark"), (self.btn_light, "light")):
            b.setObjectName("switchOpt")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, m=mode: self.themeSelected.emit(m))
            layout.addWidget(b, 1)
        self.sync()

    def set_collapsed(self, collapsed):
        self._collapsed = collapsed
        self.btn_dark.setText("" if collapsed else "Gelap")
        self.btn_light.setText("" if collapsed else "Terang")
        self.sync()

    def sync(self):
        t = theme_tokens()
        is_dark = current_theme() == "dark"
        self.btn_dark.blockSignals(True)
        self.btn_light.blockSignals(True)
        self.btn_dark.setChecked(is_dark)
        self.btn_light.setChecked(not is_dark)
        self.btn_dark.blockSignals(False)
        self.btn_light.blockSignals(False)
        self.btn_dark.setIcon(QIcon(draw_icon_pixmap("moon", "#FFFFFF" if is_dark else t["muted"], 14)))
        self.btn_light.setIcon(QIcon(draw_icon_pixmap("sun", t["signal_fg"] if not is_dark else t["muted"], 14)))
        self.btn_dark.setIconSize(QSize(14, 14))
        self.btn_light.setIconSize(QSize(14, 14))
        if self._collapsed:
            self.btn_dark.setVisible(not is_dark)
            self.btn_light.setVisible(is_dark)
        else:
            self.btn_dark.setVisible(True)
            self.btn_light.setVisible(True)


class UnderlineTabBar(QWidget):
    """Horizontal underline-only top navigation bar with smooth 220ms sliding active indicator."""

    def __init__(self):
        super().__init__()
        self._buttons = []
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._ind_x = 0.0
        self._ind_w = 0.0
        self._start_x = 0.0
        self._start_w = 0.0
        self._target_x = 0.0
        self._target_w = 0.0
        self._active_idx = 0
        self._row = QHBoxLayout(self)
        self._row.setContentsMargins(0, 0, 0, 0)
        self._row.setSpacing(18)

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(220)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_anim_step)

    def add_tab(self, title, on_click):
        btn = QPushButton(title)
        btn.setObjectName("navTab")
        btn.setCheckable(True)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        idx = len(self._buttons)
        btn.clicked.connect(lambda _=False, i=idx: on_click(i))
        self._group.addButton(btn)
        self._buttons.append(btn)
        self._row.addWidget(btn)
        return btn

    def set_active_index(self, index, animate=True):
        if not (0 <= index < len(self._buttons)):
            return
        self._active_idx = index
        self._buttons[index].setChecked(True)
        target_geom = self._buttons[index].geometry()
        tx = float(target_geom.left() + 4)
        tw = float(max(16, target_geom.width() - 8))
        if not animate or self._ind_w <= 1.0 or not self.isVisible():
            self._ind_x = self._target_x = tx
            self._ind_w = self._target_w = tw
            self.update()
            return
        self._anim.stop()
        self._start_x = self._ind_x
        self._start_w = self._ind_w
        self._target_x = tx
        self._target_w = tw
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.start()

    def _on_anim_step(self, frac):
        f = float(frac)
        self._ind_x = self._start_x + (self._target_x - self._start_x) * f
        self._ind_w = self._start_w + (self._target_w - self._start_w) * f
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if 0 <= self._active_idx < len(self._buttons):
            g = self._buttons[self._active_idx].geometry()
            if g.width() > 0:
                self._ind_x = float(g.left() + 4)
                self._ind_w = float(max(16, g.width() - 8))

    def paintEvent(self, event):
        t = theme_tokens()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        y = float(self.height() - 2)
        if 0 <= self._active_idx < len(self._buttons) and self._ind_w <= 1.0:
            g = self._buttons[self._active_idx].geometry()
            if g.width() > 0:
                self._ind_x = float(g.left() + 4)
                self._ind_w = float(max(16, g.width() - 8))
        if self._ind_w > 1.0:
            ind_rect = QRectF(self._ind_x, y - 1.5, self._ind_w, 3.0)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(t["signal"]))
            p.drawRoundedRect(ind_rect, 1.5, 1.5)


class Card(QFrame):
    """Airy smoked/frosted rounded card with specular hairline border."""

    def __init__(self, title=None, padding=15, spacing=8):
        super().__init__()
        self.setObjectName("card")
        self.title_label = None
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(padding, padding - 2, padding, padding)
        self.body.setSpacing(spacing)
        if title:
            lbl = QLabel(title)
            lbl.setObjectName("cardTitle")
            lbl.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
            self.title_label = lbl
            self.body.addWidget(lbl)


class SemiGauge(QWidget):
    """TRQ-inspired 210-degree cardless segmented dotted tick-ring HUD gauge with OutCubic easing."""

    def __init__(self, title, unit="", *, lower_is_alert=False):
        super().__init__()
        self.title = title
        self.unit = unit
        self.lower_is_alert = lower_is_alert
        self.subtitle = "Menunggu data"
        self.value = None
        self._anim_val = None
        self.vmin = 0.0
        self.vmax = 100.0
        self.threshold = None
        self.decimals = 2
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(240)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._step_anim)
        self.setMinimumHeight(136)
        self.setMaximumHeight(158)
        self.setMinimumWidth(220)

    def _step_anim(self, val):
        self._anim_val = float(val)
        self.update()

    def set_reading(self, value, vmin, vmax, *, threshold=None, subtitle="", decimals=2):
        new_val = float(value) if value is not None and math.isfinite(float(value)) else None
        self.vmin = float(vmin)
        self.vmax = max(self.vmin + 1e-6, float(vmax))
        self.threshold = float(threshold) if threshold is not None and math.isfinite(float(threshold)) else None
        self.subtitle = subtitle
        self.decimals = decimals

        old_val = self._anim_val if self._anim_val is not None else self.value
        self.value = new_val
        if new_val is None or old_val is None or not self.isVisible() or abs(new_val - old_val) < 1e-4:
            self._anim.stop()
            self._anim_val = new_val
            self.update()
        else:
            self._anim.stop()
            self._anim.setStartValue(float(old_val))
            self._anim.setEndValue(float(new_val))
            self._anim.start()

    def paintEvent(self, event):
        t = theme_tokens()
        is_dark = t["name"] == "dark"
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)

        # Subtle floating translucent halo plate (cardless airy look, very light hairline in daylight)
        plate_bg = QColor(18, 20, 40, 86) if is_dark else QColor(255, 255, 255, 138)
        plate_bd = QColor(255, 255, 255, 14) if is_dark else QColor(19, 34, 41, 20)
        p.setPen(QPen(plate_bd, 1))
        p.setBrush(plate_bg)
        p.drawRoundedRect(r, 18, 18)

        # Choose dynamic semantic readout color from real value vs threshold
        disp_val = self._anim_val if self._anim_val is not None else self.value
        frac = 0.0 if disp_val is None else max(0.0, min(1.0, (disp_val - self.vmin) / (self.vmax - self.vmin)))
        active_color = t["series_primary"]
        num_color = t["ink_strong"]
        if disp_val is not None and self.threshold is not None:
            th_frac = max(0.04, min(0.96, (self.threshold - self.vmin) / (self.vmax - self.vmin)))
            if self.lower_is_alert:
                if frac <= th_frac:
                    active_color = t["danger"]
                    num_color = t["danger_text"]
                elif frac <= th_frac + (1.0 - th_frac) * 0.25:
                    active_color = t["warning"]
                    num_color = t["warning_text"]
                else:
                    active_color = t["normal"]
                    num_color = t["ink_strong"]
            else:
                if frac >= th_frac:
                    active_color = t["danger"]
                    num_color = t["danger_text"]
                elif frac >= th_frac * 0.78:
                    active_color = t["series_secondary"]
                    num_color = t["warning_text"]
                else:
                    active_color = t["series_primary"]
                    num_color = t["ink_strong"]

        # Radial geometry
        max_rad_w = (r.width() - 80.0) / 2.0
        max_rad_h = (r.height() - 56.0) * 0.70
        radius = max(38.0, min(max_rad_w, max_rad_h))
        cx = r.center().x()
        cy = r.bottom() - 48.0
        start_deg = 195.0
        total_span = 210.0

        # Faint ambient backlight behind open center when value is elevated
        if disp_val is not None:
            halo = QRadialGradient(QPointF(cx, cy - radius * 0.22), radius * 0.92)
            hc = QColor(active_color)
            hc.setAlpha(30 if is_dark else 20)
            halo.setColorAt(0.0, hc)
            halo.setColorAt(1.0, QColor(0, 0, 0, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(halo)
            p.drawEllipse(QPointF(cx, cy - radius * 0.22), radius * 0.92, radius * 0.92)

        # Delicate continuous inner progress groove
        inner_r = radius - 11.0
        inner_rect = QRectF(cx - inner_r, cy - inner_r, inner_r * 2.0, inner_r * 2.0)
        track_c = QColor(255, 255, 255, 20) if is_dark else QColor(19, 34, 41, 20)
        p.setPen(QPen(track_c, 3.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(inner_rect, int(round(start_deg * 16)), int(round(-total_span * 16)))

        if disp_val is not None and frac > 0.005:
            ac = QColor(active_color)
            ac.setAlpha(150)
            p.setPen(QPen(ac, 3.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawArc(inner_rect, int(round(start_deg * 16)), int(round(-total_span * frac * 16)))

        # Outer 32-dot TRQ-style segmented radial tick ring
        dots = 32
        unlit_c = QColor(255, 255, 255, 38) if is_dark else QColor(19, 34, 41, 34)
        lit_c = QColor(active_color)
        for i in range(dots + 1):
            p_frac = i / dots
            ang = math.radians(start_deg - total_span * p_frac)
            dx = cx + radius * math.cos(ang)
            dy = cy - radius * math.sin(ang)
            is_lit = disp_val is not None and p_frac <= frac + 1e-4
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(lit_c if is_lit else unlit_c)
            dot_r = 2.9 if is_lit else 1.9
            p.drawEllipse(QPointF(dx, dy), dot_r, dot_r)

        # Crisp setpoint threshold radial tick mark across inner arc & dot ring
        if self.threshold is not None:
            th_frac = max(0.04, min(0.96, (self.threshold - self.vmin) / (self.vmax - self.vmin)))
            th_ang = math.radians(start_deg - total_span * th_frac)
            in_pt = QPointF(cx + (inner_r - 4.0) * math.cos(th_ang), cy - (inner_r - 4.0) * math.sin(th_ang))
            out_pt = QPointF(cx + (radius + 5.0) * math.cos(th_ang), cy - (radius + 5.0) * math.sin(th_ang))
            p.setPen(QPen(QColor(t["ink_strong"]), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(in_pt, out_pt)

        # Centered big telemetry numeral + unit
        val_txt = fmt_id_number(self.value, self.decimals) if self.value is not None else "-"
        val_y = cy - radius * 0.66
        p.setFont(make_font("Bahnschrift", 20.5, QFont.Weight.DemiBold))
        p.setPen(QColor(num_color))
        p.drawText(QRectF(cx - radius + 12, val_y, (radius - 12) * 2.0, 26), Qt.AlignmentFlag.AlignCenter, val_txt)

        unit_txt = self.unit.strip() if self.value is not None else "Menunggu"
        p.setFont(make_font("Segoe UI", 8.2, QFont.Weight.Medium))
        p.setPen(QColor(t["muted"]))
        p.drawText(QRectF(cx - radius + 12, val_y + 24, (radius - 12) * 2.0, 14), Qt.AlignmentFlag.AlignCenter, unit_txt)

        # Clean bottom caption & threshold hint tucked below arc feet (zero box clutter)
        p.setFont(make_font("Segoe UI", 9.2, QFont.Weight.DemiBold))
        p.setPen(QColor(t["ink_strong"]))
        p.drawText(QRectF(14, r.bottom() - 35, r.width() - 28, 16), Qt.AlignmentFlag.AlignCenter, self.title)
        p.setFont(make_font("Segoe UI", 8.0))
        p.setPen(QColor(t["muted"]))
        p.drawText(QRectF(14, r.bottom() - 19, r.width() - 28, 14), Qt.AlignmentFlag.AlignCenter, self.subtitle)


class HydraulicStrip(QWidget):
    """Domain filtration flow schematic with rim backlight and floating NavSav-style readout pill."""

    def __init__(self):
        super().__init__()
        self.state = {
            "p1": None, "p2": None, "dp": None, "q": None, "pump_on": None,
            "status": "Menunggu data", "tone": "normal", "load": None, "cartridge": "-",
        }
        self.setMinimumHeight(108)
        self.setMaximumHeight(128)

    def set_state(self, *, p1, p2, dp, q, pump_on, status, tone, load, cartridge):
        self.state = {
            "p1": p1, "p2": p2, "dp": dp, "q": q, "pump_on": pump_on,
            "status": status, "tone": tone, "load": load, "cartridge": cartridge or "-",
        }
        self.update()

    def _fmt(self, value, unit, decimals=2):
        try:
            v = float(value)
            return f"{fmt_id_number(v, decimals)}{unit}" if math.isfinite(v) else "-"
        except (TypeError, ValueError):
            return "-"

    def paintEvent(self, event):
        t = theme_tokens()
        is_dark = t["name"] == "dark"
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)

        bg = QColor(18, 20, 42, 182) if is_dark else QColor(t["schematic_bg"])
        bd = QColor(255, 255, 255, 28) if is_dark else QColor(20, 36, 44, 48)
        p.setPen(QPen(bd, 1))
        p.setBrush(bg)
        p.drawRoundedRect(r, 16, 16)

        st = self.state
        tone_color = {
            "normal": "#4EC2B6" if not is_dark else "#5EC8E5",
            "warning": "#F59E0B",
            "error": "#F43F5E",
        }.get(st["tone"], "#5EC8E5")

        # Subtle TRQ-style radial backlight behind Cartridge chamber
        w = r.width()
        pipe_y = r.top() + r.height() * 0.56
        glow = QRadialGradient(QPointF(r.center().x(), pipe_y), w * 0.32)
        gc = QColor(tone_color)
        gc.setAlpha(44 if is_dark else 36)
        glow.setColorAt(0.0, gc)
        glow.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(glow)
        p.drawRoundedRect(r, 16, 16)

        pump_x = r.left() + w * 0.105
        p1_x = r.left() + w * 0.285
        cart_w = max(144.0, min(228.0, w * 0.23))
        cart_h = 50.0
        cart_x = r.left() + w * 0.50 - cart_w / 2
        cart_y = pipe_y - cart_h / 2
        p2_x = r.left() + w * 0.715
        q_x = r.left() + w * 0.895

        p.setFont(make_font("Segoe UI", 9.2, QFont.Weight.DemiBold))
        p.setPen(QColor("#A9B6D3"))
        p.drawText(QRectF(r.left() + 20, r.top() + 13, 280, 18), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                   f"Skema hidraulik · {st['cartridge']}")

        # NavSav-inspired crisp floating metric pin right-aligned
        dp_label = "ΔP aktif" if st["pump_on"] else "ΔP terakhir ON"
        dp_text = f"{dp_label}: {self._fmt(st['dp'], ' kPa')}" if st["dp"] is not None else f"{dp_label}: -"
        p.setFont(make_font("Bahnschrift", 9.2, QFont.Weight.DemiBold))
        tw = p.fontMetrics().horizontalAdvance(dp_text) + 20
        pin = QRectF(r.right() - tw - 16, r.top() + 10, tw, 24)
        p.setPen(QPen(QColor(255, 255, 255, 36), 1))
        p.setBrush(QColor(255, 255, 255, 22))
        p.drawRoundedRect(pin, 12, 12)
        p.setPen(QColor("#FFFFFF"))
        p.drawText(pin, Qt.AlignmentFlag.AlignCenter, dp_text)

        pipe_color = QColor(t["schematic_pipe_on"] if st["pump_on"] else t["schematic_pipe"])
        p.setPen(QPen(pipe_color, 5.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(pump_x, pipe_y), QPointF(cart_x, pipe_y))
        p.drawLine(QPointF(cart_x + cart_w, pipe_y), QPointF(q_x, pipe_y))

        p.setPen(QPen(QColor("#C2D5F0" if st["pump_on"] else "#707E9F"), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        for ax in ((pump_x + p1_x) / 2, (p1_x + cart_x) / 2, (cart_x + cart_w + p2_x) / 2, (p2_x + q_x) / 2):
            path = QPainterPath()
            path.moveTo(ax - 3.5, pipe_y - 4.5)
            path.lineTo(ax + 1.5, pipe_y)
            path.lineTo(ax - 3.5, pipe_y + 4.5)
            p.drawPath(path)

        pump_color = QColor(tone_color if st["pump_on"] else "#707E9F")
        p.setPen(QPen(QColor("#E6EEF8" if st["pump_on"] else "#8D99B8"), 1.6))
        p.setBrush(QColor(t["schematic_well"]))
        p.drawEllipse(QPointF(pump_x, pipe_y), 14.5, 14.5)
        tri = QPainterPath()
        tri.moveTo(pump_x - 4.0, pipe_y - 5.4)
        tri.lineTo(pump_x + 6.0, pipe_y)
        tri.lineTo(pump_x - 4.0, pipe_y + 5.4)
        tri.closeSubpath()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(pump_color)
        p.drawPath(tri)

        for gx, label_txt, val in ((p1_x, "P1 (masuk)", st["p1"]), (p2_x, "P2 (keluar)", st["p2"])):
            p.setPen(QPen(QColor("#E8EEF8"), 1.8))
            p.setBrush(QColor(t["schematic_bg"]))
            p.drawEllipse(QPointF(gx, pipe_y), 9.0, 9.0)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#5EC8E5" if val is not None else "#707E9F"))
            p.drawEllipse(QPointF(gx, pipe_y), 3.8, 3.8)
            p.setFont(make_font("Segoe UI", 8.2))
            p.setPen(QColor("#A3B1CE"))
            p.drawText(QRectF(gx - 58, pipe_y - 31, 116, 16), Qt.AlignmentFlag.AlignCenter, label_txt)
            p.setFont(make_font("Bahnschrift", 10.8, QFont.Weight.DemiBold))
            p.setPen(QColor("#FFFFFF"))
            p.drawText(QRectF(gx - 64, pipe_y + 18, 128, 20), Qt.AlignmentFlag.AlignCenter, self._fmt(val, " kPa"))

        p.setPen(QPen(QColor("#E8EEF8"), 1.8))
        p.setBrush(QColor(t["schematic_well"]))
        p.drawEllipse(QPointF(q_x, pipe_y), 9.0, 9.0)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#4ADE80" if st["q"] is not None else "#707E9F"))
        p.drawEllipse(QPointF(q_x, pipe_y), 4.0, 4.0)
        p.setFont(make_font("Segoe UI", 8.2))
        p.setPen(QColor("#A3B1CE"))
        p.drawText(QRectF(q_x - 58, pipe_y - 31, 116, 16), Qt.AlignmentFlag.AlignCenter, "Debit Q")
        p.setFont(make_font("Bahnschrift", 10.8, QFont.Weight.DemiBold))
        p.setPen(QColor("#FFFFFF"))
        p.drawText(QRectF(q_x - 66, pipe_y + 18, 132, 20), Qt.AlignmentFlag.AlignCenter, self._fmt(st["q"], " L/min"))

        p.setFont(make_font("Segoe UI", 8.2))
        p.setPen(QColor("#A3B1CE"))
        p.drawText(QRectF(pump_x - 52, pipe_y - 31, 104, 16), Qt.AlignmentFlag.AlignCenter, "Pompa")
        p.setFont(make_font("Bahnschrift", 10.5, QFont.Weight.DemiBold))
        p.setPen(QColor("#5EC8E5" if st["pump_on"] else "#C4D0DF"))
        pump_txt = "ON" if st["pump_on"] is True else ("OFF" if st["pump_on"] is False else "-")
        p.drawText(QRectF(pump_x - 52, pipe_y + 18, 104, 20), Qt.AlignmentFlag.AlignCenter, pump_txt)

        cart_rect = QRectF(cart_x, cart_y, cart_w, cart_h)
        p.setPen(QPen(QColor(tone_color), 1.8))
        p.setBrush(QColor(t["schematic_well"]))
        p.drawRoundedRect(cart_rect, 11, 11)

        bar_rect = cart_rect.adjusted(11, 25, -11, -10)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#090C1C"))
        p.drawRoundedRect(bar_rect, 5, 5)
        load = st["load"]
        if load is not None and math.isfinite(load):
            clamped = max(0.0, min(1.0, float(load)))
            if clamped > 0.01:
                fill_rect = QRectF(bar_rect.left(), bar_rect.top(), max(10.0, bar_rect.width() * clamped), bar_rect.height())
                p.setBrush(QColor(tone_color))
                p.drawRoundedRect(fill_rect, 5, 5)
            pct_text = f"Beban {int(round(clamped * 100))}%"
        else:
            pct_text = "Baseline"

        p.setFont(make_font("Segoe UI", 8.5, QFont.Weight.DemiBold))
        p.setPen(QColor("#E3ECF4"))
        p.drawText(QRectF(cart_x + 11, cart_y + 5, cart_w * 0.56, 16), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, "Cartridge")
        p.setFont(make_font("Bahnschrift", 8.6))
        p.setPen(QColor(tone_color))
        p.drawText(QRectF(cart_x + cart_w * 0.45, cart_y + 5, cart_w * 0.55 - 11, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, pct_text)

        p.setFont(make_font("Segoe UI", 8.4))
        p.setPen(QColor("#A3B1CE"))
        p.drawText(QRectF(cart_x - 20, pipe_y + 28, cart_w + 40, 16), Qt.AlignmentFlag.AlignCenter, st["status"])


def _clamped_spline_path(pts):
    """Build smooth cubic Bezier curve without artificial overshoot outside local y bounds."""
    path = QPainterPath()
    if not pts:
        return path
    path.moveTo(pts[0])
    if len(pts) == 1:
        return path
    if len(pts) == 2:
        path.lineTo(pts[1])
        return path
    n = len(pts)
    tension = 0.22
    for i in range(n - 1):
        p0 = pts[i - 1] if i > 0 else pts[i]
        p1 = pts[i]
        p2 = pts[i + 1]
        p3 = pts[i + 2] if i + 2 < n else pts[i + 1]
        c1x = p1.x() + (p2.x() - p0.x()) * tension
        c1y = p1.y() + (p2.y() - p0.y()) * tension
        c2x = p2.x() - (p3.x() - p1.x()) * tension
        c2y = p2.y() - (p3.y() - p1.y()) * tension
        ymin, ymax = min(p1.y(), p2.y()), max(p1.y(), p2.y())
        c1y = max(ymin, min(ymax, c1y))
        c2y = max(ymin, min(ymax, c2y))
        c1x = max(p1.x(), min(p2.x(), c1x))
        c2x = max(p1.x(), min(p2.x(), c2x))
        path.cubicTo(QPointF(c1x, c1y), QPointF(c2x, c2y), p2)
    return path


class TrendChart(QWidget):
    """Smoked/frosted translucent spline & bar chart with clamped Bezier curves and hover tooltip."""

    def __init__(self, title, unit, chart_type="line", area_fill=False):
        super().__init__()
        self.title = title
        self.unit = unit
        self.chart_type = chart_type
        self.area_fill = area_fill
        self.series = []
        self.x_values = np.array([])
        self.x_labels = None
        self.xlabel = "Volume kumulatif (L)"
        self.ref_line = None
        self.note = ""
        self.state_message = "Memuat data"
        self._hover_pos = None
        self.setMouseTracking(True)
        self.setMinimumHeight(134)
        self.setMinimumWidth(240)

    def set_state(self, message):
        self.state_message = message
        self.series = []
        self.x_values = np.array([])
        self.x_labels = None
        self.ref_line = None
        self.note = ""
        self._hover_pos = None
        self.update()

    def set_series(self, x_values, series, xlabel="Volume kumulatif (L)", x_labels=None, ref_line=None, note=""):
        self.x_values = np.asarray(x_values, dtype=float)
        self.series = series
        self.xlabel = xlabel
        self.x_labels = x_labels
        self.ref_line = ref_line
        self.note = note
        self.state_message = "Belum ada data untuk tampilan ini"
        self.update()

    def mouseMoveEvent(self, event):
        self._hover_pos = event.position()
        self.update()

    def leaveEvent(self, event):
        self._hover_pos = None
        self.update()

    def paintEvent(self, event):
        t = theme_tokens()
        is_dark = t["name"] == "dark"
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        glass_bg = QColor(*t["glass"])
        rim_c = QColor(255, 255, 255, 24) if is_dark else QColor(19, 34, 41, 22)
        p.setPen(QPen(rim_c, 1))
        p.setBrush(glass_bg)
        p.drawRoundedRect(rect, 16, 16)

        p.setPen(QColor(t["ink_strong"]))
        p.setFont(make_font("Segoe UI", 10.0, QFont.Weight.DemiBold))
        p.drawText(QRectF(16, 10, self.width() - 32, 20), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self.title)

        if not self.series or not len(self.x_values):
            p.setPen(QColor(t["muted"]))
            p.setFont(make_font("Segoe UI", 9.2))
            p.drawText(rect.adjusted(28, 38, -28, -20), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, self.state_message)
            return

        data = [(name, np.asarray(values, dtype=float), color) for name, values, color in self.series]
        valid = [vals[np.isfinite(vals)] for _, vals, _ in data if np.isfinite(vals).any()]
        if not valid:
            p.setPen(QColor(t["muted"]))
            p.setFont(make_font("Segoe UI", 9.2))
            p.drawText(rect.adjusted(28, 38, -28, -20), Qt.AlignmentFlag.AlignCenter, "Data tidak memiliki nilai valid")
            return

        if self.chart_type == "bar":
            self._paint_bars(p, data[0], valid[0], t)
            return

        all_vals = np.concatenate(valid)
        low = float(np.min(all_vals))
        raw_high = float(np.max(all_vals))
        if self.ref_line is not None and math.isfinite(self.ref_line[1]):
            low = min(low, float(self.ref_line[1]))
            raw_high = max(raw_high, float(self.ref_line[1]))

        clipped_max = None
        if len(data) >= 2 and raw_high > 0:
            non_trend = [vals[np.isfinite(vals)] for name, vals, _ in data if "Tren" not in name and np.isfinite(vals).any()]
            if non_trend:
                core_high = float(max(v.max() for v in non_trend))
                if core_high > 0 and raw_high > core_high * 1.9:
                    clipped_max = raw_high
                    high = core_high * 1.25
                else:
                    high = raw_high
            else:
                high = raw_high
        else:
            high = raw_high

        span = max(high - low, 0.01)
        pad = span * 0.09
        low = max(0.0, low - pad) if low >= 0 else low - pad
        high += pad
        if self.ref_line is not None and math.isfinite(self.ref_line[1]) and high < self.ref_line[1]:
            high = self.ref_line[1] * 1.08
        dec = smart_decimals(high - low, high)

        xmin = float(np.min(self.x_values))
        xmax = max(float(np.max(self.x_values)), xmin + 1.0)
        area = QRectF(58, 50, max(20, self.width() - 78), max(20, self.height() - 82))

        p.setFont(make_font("Bahnschrift", 8.0))
        p.setPen(QColor(t["muted"]))
        p.drawText(QRectF(10, 31, 42, 15), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, self.unit)
        lx = 58.0
        p.setFont(make_font("Segoe UI", 8.2))
        for name, _, color in data:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(color))
            p.drawEllipse(QPointF(lx + 4, 38), 3.4, 3.4)
            p.setPen(QColor(t["muted"]))
            p.drawText(QPointF(lx + 12, 42), name)
            lx += p.fontMetrics().horizontalAdvance(name) + 24

        if clipped_max is not None:
            note_txt = f"Tren puncak ↑ {fmt_id_number(clipped_max, 0)} {self.unit}"
            p.setFont(make_font("Segoe UI", 7.8))
            avail_w = self.width() - lx - 20
            if avail_w < p.fontMetrics().horizontalAdvance(note_txt) + 8:
                note_txt = f"↑ {fmt_id_number(clipped_max, 0)} {self.unit}"
            if avail_w >= p.fontMetrics().horizontalAdvance(note_txt) + 6:
                p.setPen(QColor(t["warning_text"]))
                p.drawText(QRectF(lx + 6, 30, avail_w, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, note_txt)
        elif self.note:
            p.setFont(make_font("Segoe UI", 7.8))
            avail_w = self.width() - lx - 20
            if avail_w >= p.fontMetrics().horizontalAdvance(self.note) + 6:
                p.setPen(QColor(t["muted"]))
                p.drawText(QRectF(lx + 6, 30, avail_w, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, self.note)

        p.setFont(make_font("Bahnschrift", 8.2))
        grid_c = QColor(255, 255, 255, 16) if is_dark else QColor(19, 34, 41, 18)
        for i in range(5):
            yy = area.bottom() - area.height() * i / 4.0
            p.setPen(QPen(grid_c, 1, Qt.PenStyle.DashLine if i > 0 else Qt.PenStyle.SolidLine))
            p.drawLine(QPointF(area.left(), yy), QPointF(area.right(), yy))
            p.setPen(QColor(t["muted"]))
            val = low + (high - low) * i / 4.0
            p.drawText(QRectF(6, yy - 8, 54, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, fmt_id_number(val, dec))

        if self.ref_line is not None and math.isfinite(self.ref_line[1]):
            ref_label, ref_val, ref_color = self.ref_line
            if low <= ref_val <= high:
                ry = area.bottom() - (ref_val - low) / (high - low) * area.height()
                p.setPen(QPen(QColor(ref_color), 1.3, Qt.PenStyle.DashLine))
                p.drawLine(QPointF(area.left(), ry), QPointF(area.right(), ry))
                p.setFont(make_font("Segoe UI", 7.8, QFont.Weight.DemiBold))
                fm = p.fontMetrics()
                tw = fm.horizontalAdvance(ref_label) + 12
                th = 17.0
                by = ry - th - 3 if (ry - th - 3 >= area.top()) else ry + 4
                right_vals = [vals[np.isfinite(vals)][-1] for _, vals, _ in data if np.isfinite(vals).any()]
                near_right = any(abs(v - ref_val) <= (high - low) * 0.18 for v in right_vals)
                bx = area.left() + 6 if near_right else area.right() - tw - 4
                badge = QRectF(bx, by, tw, th)
                p.setPen(Qt.PenStyle.NoPen)
                bg_c = QColor(t["surface_alt"])
                bg_c.setAlpha(224)
                p.setBrush(bg_c)
                p.drawRoundedRect(badge, 5, 5)
                p.setPen(QColor(ref_color))
                p.drawText(badge, Qt.AlignmentFlag.AlignCenter, ref_label)

        p.setFont(make_font("Bahnschrift", 8.0))
        p.setPen(QColor(t["muted"]))
        ticks = np.unique(np.round(np.linspace(xmin, xmax, 5)))
        for val in ticks:
            xx = area.left() + area.width() * (val - xmin) / (xmax - xmin)
            p.drawText(QRectF(xx - 26, area.bottom() + 4, 52, 13), Qt.AlignmentFlag.AlignCenter, fmt_id_number(val, 0))
        p.setFont(make_font("Segoe UI", 8.0))
        p.drawText(QRectF(area.left(), area.bottom() + 17, area.width(), 14), Qt.AlignmentFlag.AlignCenter, self.xlabel)

        p.save()
        p.setClipRect(area.adjusted(-2, -2, 2, 2))
        for s_idx, (_, values, color) in enumerate(data):
            segments = []
            cur_pts = []
            last_pt = None
            for xv, yv in zip(self.x_values, values):
                if not np.isfinite(yv) or not np.isfinite(xv):
                    if cur_pts:
                        segments.append(cur_pts)
                        cur_pts = []
                    continue
                pt = QPointF(
                    area.left() + (xv - xmin) / (xmax - xmin) * area.width(),
                    area.bottom() - (yv - low) / (high - low) * area.height(),
                )
                cur_pts.append(pt)
                last_pt = pt
            if cur_pts:
                segments.append(cur_pts)

            if self.area_fill and s_idx == 0 and segments:
                base_c = QColor(color)
                grad = QLinearGradient(0, area.top(), 0, area.bottom())
                top_c = QColor(base_c)
                top_c.setAlpha(74 if is_dark else 44)
                bot_c = QColor(base_c)
                bot_c.setAlpha(4)
                grad.setColorAt(0.0, top_c)
                grad.setColorAt(1.0, bot_c)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(grad)
                for seg in segments:
                    if len(seg) < 2:
                        continue
                    spline = _clamped_spline_path(seg)
                    spline.lineTo(seg[-1].x(), area.bottom())
                    spline.lineTo(seg[0].x(), area.bottom())
                    spline.closeSubpath()
                    p.drawPath(spline)

            p.setPen(QPen(QColor(color), 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.setBrush(Qt.BrushStyle.NoBrush)
            for seg in segments:
                if seg:
                    p.drawPath(_clamped_spline_path(seg))
            if last_pt is not None and len(data) <= 2:
                p.setPen(QPen(QColor(t["ink_strong"]), 1.5))
                p.setBrush(QColor(color))
                p.drawEllipse(last_pt, 3.8, 3.8)
        p.restore()

        if self._hover_pos is not None and area.contains(self._hover_pos) and len(self.x_values):
            hx = self._hover_pos.x()
            target_x = xmin + (hx - area.left()) / area.width() * (xmax - xmin)
            idx = int(np.argmin(np.abs(self.x_values - target_x)))
            xv = float(self.x_values[idx])
            px = area.left() + (xv - xmin) / (xmax - xmin) * area.width()

            p.setPen(QPen(QColor(t["border_strong"]), 1.1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(px, area.top()), QPointF(px, area.bottom()))

            lines = [f"{fmt_id_number(xv, 1)} L"]
            for name, values, color in data:
                if idx < len(values) and math.isfinite(float(values[idx])):
                    yv = float(values[idx])
                    py = area.bottom() - (yv - low) / (high - low) * area.height()
                    if area.top() <= py <= area.bottom():
                        p.setPen(QPen(QColor(t["ink_strong"]), 1.6))
                        p.setBrush(QColor(color))
                        p.drawEllipse(QPointF(px, py), 4.2, 4.2)
                    lines.append(f"{name}: {fmt_id_number(yv, dec)} {self.unit}")

            p.setFont(make_font("Segoe UI", 8.0))
            fm = p.fontMetrics()
            tip_w = max(fm.horizontalAdvance(ln) for ln in lines) + 18
            tip_h = len(lines) * 16 + 10
            tx = px + 10 if (px + 10 + tip_w <= area.right()) else px - tip_w - 10
            ty = max(area.top() + 4, min(area.bottom() - tip_h - 4, self._hover_pos.y() - tip_h / 2))
            tip_rect = QRectF(tx, ty, tip_w, tip_h)
            p.setPen(QPen(QColor(t["border_strong"]), 1))
            p.setBrush(QColor(t["tooltip_bg"]))
            p.drawRoundedRect(tip_rect, 8, 8)
            for li, ln in enumerate(lines):
                p.setFont(make_font("Bahnschrift" if li == 0 else "Segoe UI", 8.0, QFont.Weight.DemiBold if li == 0 else QFont.Weight.Normal))
                p.setPen(QColor(t["ink_strong"] if li == 0 else t["ink"]))
                p.drawText(QRectF(tx + 9, ty + 5 + li * 16, tip_w - 18, 16), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, ln)

    def _paint_bars(self, p, series_item, valid_vals, t):
        is_dark = t["name"] == "dark"
        _, values, color = series_item
        n = len(values)
        high = max(float(np.max(valid_vals)) * 1.18, 1.0)
        dec = smart_decimals(high, high)
        area = QRectF(54, 48, max(20, self.width() - 72), max(20, self.height() - 80))

        p.setFont(make_font("Bahnschrift", 8.0))
        p.setPen(QColor(t["muted"]))
        p.drawText(QRectF(10, 29, 38, 15), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, self.unit)
        if self.note:
            p.setFont(make_font("Segoe UI", 8.0))
            p.drawText(QRectF(54, 29, area.width(), 15), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, self.note)

        grid_c = QColor(255, 255, 255, 16) if is_dark else QColor(19, 34, 41, 18)
        for i in range(4):
            yy = area.bottom() - area.height() * i / 3.0
            p.setPen(QPen(grid_c, 1, Qt.PenStyle.DashLine if i > 0 else Qt.PenStyle.SolidLine))
            p.drawLine(QPointF(area.left(), yy), QPointF(area.right(), yy))
            p.setPen(QColor(t["muted"]))
            p.setFont(make_font("Bahnschrift", 8.2))
            p.drawText(QRectF(4, yy - 8, 48, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, fmt_id_number(high * i / 3.0, dec))

        slot_w = area.width() / max(1, n)
        bar_w = min(46.0, max(12.0, slot_w * 0.52))
        track_c = QColor(255, 255, 255, 14) if is_dark else QColor(19, 34, 41, 14)
        for i, val in enumerate(values):
            if not np.isfinite(val):
                continue
            cx = area.left() + slot_w * (i + 0.5)
            track_rect = QRectF(cx - bar_w / 2, area.top(), bar_w, area.height())
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(track_c)
            p.drawRoundedRect(track_rect, 6, 6)

            h = max(4.0, (float(val) / high) * area.height())
            bar_rect = QRectF(cx - bar_w / 2, area.bottom() - h, bar_w, h)
            hovered = self._hover_pos is not None and abs(self._hover_pos.x() - cx) <= slot_w * 0.45 and area.top() <= self._hover_pos.y() <= area.bottom()
            p.setBrush(QColor(t["signal_accent"] if hovered else color))
            p.drawRoundedRect(bar_rect, 6, 6)
            if n <= 12 or hovered:
                p.setFont(make_font("Bahnschrift", 8.4, QFont.Weight.DemiBold))
                p.setPen(QColor(t["ink_strong"]))
                p.drawText(QRectF(cx - slot_w / 2, bar_rect.top() - 18, slot_w, 15), Qt.AlignmentFlag.AlignCenter, fmt_id_number(val, 1))
            lbl = self.x_labels[i] if self.x_labels and i < len(self.x_labels) else f"H{i + 1}"
            if n <= 10 or i in (0, n // 2, n - 1) or i % max(1, n // 6) == 0:
                p.setFont(make_font("Segoe UI", 7.8))
                p.setPen(QColor(t["ink"] if hovered else t["muted"]))
                p.drawText(QRectF(cx - slot_w / 2, area.bottom() + 4, slot_w, 14), Qt.AlignmentFlag.AlignCenter, lbl)

        p.setFont(make_font("Segoe UI", 8.0))
        p.setPen(QColor(t["muted"]))
        p.drawText(QRectF(area.left(), area.bottom() + 17, area.width(), 14), Qt.AlignmentFlag.AlignCenter, self.xlabel)


class FeatureBarChart(QWidget):
    """Horizontal pill-bar visualization on smoked/frosted surface."""

    def __init__(self, title="Kontribusi fitur"):
        super().__init__()
        self.title = title
        self.items = []
        self.setMinimumHeight(164)
        self.setMinimumWidth(240)

    def set_items(self, items):
        self.items = list(items)
        self.update()

    def paintEvent(self, event):
        t = theme_tokens()
        is_dark = t["name"] == "dark"
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        rim_c = QColor(255, 255, 255, 24) if is_dark else QColor(19, 34, 41, 22)
        p.setPen(QPen(rim_c, 1))
        p.setBrush(QColor(*t["glass"]))
        p.drawRoundedRect(rect, 16, 16)

        p.setPen(QColor(t["ink_strong"]))
        p.setFont(make_font("Segoe UI", 10.0, QFont.Weight.DemiBold))
        p.drawText(QRectF(16, 10, self.width() - 32, 20), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self.title)

        if not self.items:
            p.setPen(QColor(t["muted"]))
            p.setFont(make_font("Segoe UI", 9.2))
            p.drawText(rect.adjusted(24, 36, -24, -18), Qt.AlignmentFlag.AlignCenter, "Model belum terlatih")
            return

        vmax = max(float(v) for _, v in self.items) or 1.0
        top = 40.0
        avail_h = max(40.0, self.height() - top - 12.0)
        row_h = min(26.0, avail_h / max(1, len(self.items)))
        label_w = min(132.0, self.width() * 0.36)
        val_w = 50.0
        bar_left = 18.0 + label_w + 10.0
        bar_max_w = max(20.0, self.width() - bar_left - val_w - 18.0)
        track_c = QColor(255, 255, 255, 16) if is_dark else QColor(19, 34, 41, 14)

        for i, (name, value) in enumerate(self.items):
            y = top + i * row_h
            cy = y + row_h / 2
            p.setFont(make_font("Segoe UI", 8.6))
            p.setPen(QColor(t["ink"]))
            p.drawText(QRectF(18, y, label_w, row_h), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, name)
            track = QRectF(bar_left, cy - 4.5, bar_max_w, 9)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(track_c)
            p.drawRoundedRect(track, 4.5, 4.5)
            fill_w = max(4.0, (float(value) / vmax) * bar_max_w)
            fill = QRectF(bar_left, cy - 4.5, fill_w, 9)
            p.setBrush(QColor(t["series_primary"] if i == 0 else t["series_secondary"]))
            p.drawRoundedRect(fill, 4.5, 4.5)
            p.setFont(make_font("Bahnschrift", 8.6, QFont.Weight.Medium))
            p.setPen(QColor(t["ink_strong"]))
            p.drawText(QRectF(self.width() - val_w - 16, y, val_w, row_h),
                       Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, f"{fmt_id_number(value * 100, 1)}%")
