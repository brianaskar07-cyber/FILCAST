"""FILCAST Desktop 4, a dual-theme real-time filtration instrumentation console."""
from __future__ import annotations

import json
import math
import os
import socket
import sqlite3
import sys
import threading
import traceback
from dataclasses import replace
from datetime import datetime
from http.server import ThreadingHTTPServer
from pathlib import Path

import numpy as np
import pandas as pd
from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QComboBox,
    QDoubleSpinBox, QFileDialog, QFormLayout, QFrame, QGridLayout,
    QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit, QMainWindow,
    QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy,
    QSpinBox, QStackedWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from device_io import (
    AutoSerialManager, SerialReceiver, available_serial_ports, enumerate_serial_ports,
)
from filcast_core import (
    EDIT, FEATURES, LABELS, RAW, SOURCES, Config, Store, derive, digest,
    model_rows, predict, simulate_cartridge, train, utc,
)
from receiver import make_handler
from ui_kit import (
    AmbientCanvas, BrandMark, Card, FeatureBarChart, HydraulicStrip,
    InstrumentStyle, SemiGauge, ThemeSwitch, TrendChart, UnderlineTabBar,
    build_palette, build_stylesheet, current_theme, fmt_id_number,
    set_active_theme, theme_tokens,
)

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("FILCAST_DATA_DIR", str(ROOT / "data")))
DB = DATA / "filcast_v2.sqlite3"

MONTHS_ID = (
    "", "Jan", "Feb", "Mar", "Apr", "Mei", "Jun",
    "Jul", "Agu", "Sep", "Okt", "Nov", "Des",
)

UMKM_PRESETS = {
    "Standar penelitian (Q >= 80%, ΔP <= 200%)": (80, 200),
    "Laundry / debit proses ketat (Q >= 85%, ΔP <= 180%)": (85, 180),
    "Cuci kendaraan / beban partikel tinggi (Q >= 75%, ΔP <= 230%)": (75, 230),
}


def label(text="", name=None, wrap=False):
    widget = QLabel(text)
    if name:
        widget.setObjectName(name)
    if wrap:
        widget.setWordWrap(True)
    return widget


def button(text, callback, kind="primary"):
    widget = QPushButton(text)
    widget.clicked.connect(callback)
    if kind != "primary":
        widget.setObjectName(kind)
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    return widget


def card(title=None, padding=18, spacing=12):
    widget = Card(title, padding=padding, spacing=spacing)
    return widget, widget.body


def fmt(value, unit="", decimals=2):
    try:
        return f"{fmt_id_number(value, decimals)}{unit}" if math.isfinite(float(value)) else "-"
    except (ValueError, TypeError):
        return "-"


def fmt_wib_short(value):
    if value is None or pd.isna(value) or str(value).strip() == "":
        return "-"
    try:
        ts = pd.Timestamp(value).tz_convert("Asia/Jakarta")
        return f"{ts.day:02d} {MONTHS_ID[ts.month]} {ts.year}, {ts.strftime('%H:%M')} WIB"
    except Exception:
        return str(value)


def fmt_wib_hms(value):
    if value is None or pd.isna(value) or str(value).strip() == "":
        return "-"
    try:
        ts = pd.Timestamp(value).tz_convert("Asia/Jakarta")
        return ts.strftime("%H:%M:%S")
    except Exception:
        return str(value)


def fmt_day_short(day_str):
    try:
        ts = pd.Timestamp(day_str)
        return f"{ts.day:02d} {MONTHS_ID[ts.month]}"
    except Exception:
        return str(day_str)


def spin(low, high, value, step=1):
    widget = QSpinBox()
    widget.setRange(low, high)
    widget.setValue(value)
    widget.setSingleStep(step)
    return widget


def dspin(low, high, value, step=0.1, decimals=3):
    widget = QDoubleSpinBox()
    widget.setRange(low, high)
    widget.setDecimals(decimals)
    widget.setValue(value)
    widget.setSingleStep(step)
    return widget


def make_table(edit=False):
    widget = QTableWidget()
    widget.setAlternatingRowColors(edit)
    widget.verticalHeader().setVisible(False)
    widget.verticalHeader().setDefaultSectionSize(28 if edit else 30)
    widget.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
    widget.horizontalHeader().setStretchLastSection(True)
    widget.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    widget.setShowGrid(edit)
    if edit:
        widget.setObjectName("gridTable")
    else:
        widget.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    return widget


def populate(widget, frame, headers=None, *, raw_numbers=False, bool_map=None, max_col_width=320, decimals=4):
    """Fill QTableWidget cleanly. Use raw_numbers=True for editable tables so floats round-trip safely."""
    widget.setUpdatesEnabled(False)
    widget.clear()
    widget.setRowCount(len(frame))
    widget.setColumnCount(len(frame.columns))
    widget.setHorizontalHeaderLabels(headers or [str(column) for column in frame.columns])
    for row_index, row in enumerate(frame.itertuples(index=False, name=None)):
        for column_index, value in enumerate(row):
            col_name = frame.columns[column_index]
            is_bool = isinstance(value, (bool, np.bool_))
            if pd.isna(value):
                text = "" if raw_numbers else "-"
            elif is_bool:
                if raw_numbers:
                    text = "true" if value else "false"
                elif bool_map and col_name in bool_map:
                    text = bool_map[col_name][0] if value else bool_map[col_name][1]
                else:
                    text = "Ya" if value else "Tidak"
            elif isinstance(value, (float, np.floating)):
                text = f"{float(value):.6g}" if raw_numbers else fmt_id_number(value, decimals)
            else:
                text = str(value)
            item = QTableWidgetItem(text)
            if isinstance(value, (int, float, np.integer, np.floating)) and not is_bool:
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            widget.setItem(row_index, column_index, item)
    widget.resizeColumnsToContents()
    for col in range(widget.columnCount() - 1):
        w = widget.columnWidth(col)
        widget.setColumnWidth(col, min(max_col_width, max(w + 18, 60)))
    widget.setUpdatesEnabled(True)


class HttpEvents(QObject):
    record = Signal(str, object, dict)


class Main(QMainWindow):
    def __init__(self):
        super().__init__()
        self.store = Store(DB)
        self.cfg = self.store.get_config()
        set_active_theme(self.store.get_theme())
        self.server = None
        self.http_events = HttpEvents()
        self.http_events.record.connect(self.on_http_record)
        self.serial = SerialReceiver(self.store)
        self.serial.events.state.connect(self.on_serial_state)
        self.serial.events.record.connect(self.on_serial_record)
        self.serial.events.error.connect(self.on_serial_error)
        self.auto_serial = AutoSerialManager(self.store)
        self.auto_serial.events.state.connect(self.on_auto_serial_state)
        self.auto_serial.events.record.connect(self.on_auto_serial_record)
        self.auto_serial.events.error.connect(self.on_auto_serial_error)
        self.auto_serial.events.ports_changed.connect(self.on_ports_changed)
        self.cache = self.device_cache = self.fit_key = self.result = self.editor_id = None
        self.revision = None
        self.nav_collapsed = False
        self.live_packet_count = 0
        self.last_packet_ts = None
        self.last_packet_transport = None
        self.pending_follow_cid = None
        self.mismatch_target_source = None
        self.mismatch_target_cid = None

        self._notify_timer = QTimer(self)
        self._notify_timer.setSingleShot(True)
        self._notify_timer.timeout.connect(lambda: self.info.setStyleSheet(""))

        self._live_refresh_timer = QTimer(self)
        self._live_refresh_timer.setSingleShot(True)
        self._live_refresh_timer.timeout.connect(self._flush_live_refresh)

        self.setWindowTitle("FILCAST Desktop | Instrumentasi filtrasi")
        self.resize(1440, 900)
        self.setMinimumSize(1080, 720)
        self.build_shell()
        self.make_monitor()
        self.make_devices()
        self.make_acquisition()
        self.make_data()
        self.make_model()
        self.make_methods()
        self.make_settings()
        self.select_page(0)
        self.apply_theme(current_theme(), save=False)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(5000)
        QTimer.singleShot(0, lambda: self.refresh(force=True))
        if self.store.get_auto_usb():
            QTimer.singleShot(250, self._start_auto_usb_initial)

    def build_shell(self):
        self.canvas = AmbientCanvas()
        self.setCentralWidget(self.canvas)
        shell = QVBoxLayout(self.canvas)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)

        topbar = QFrame()
        topbar.setObjectName("topbar")
        top = QHBoxLayout(topbar)
        top.setContentsMargins(32, 10, 32, 4)
        top.setSpacing(12)

        self.brand_notch = QFrame()
        self.brand_notch.setObjectName("brandNotch")
        brand_row = QHBoxLayout(self.brand_notch)
        brand_row.setContentsMargins(10, 5, 12, 5)
        brand_row.setSpacing(10)
        self.brand_mark = BrandMark(26)
        brand_text = QVBoxLayout()
        brand_text.setSpacing(0)
        self.brand = label("FILCAST", "brand")
        self.brand_sub = label("Instrumentasi filtrasi", "brandSub")
        brand_text.addWidget(self.brand)
        brand_text.addWidget(self.brand_sub)
        brand_row.addWidget(self.brand_mark)
        brand_row.addLayout(brand_text)
        top.addWidget(self.brand_notch, 0, Qt.AlignmentFlag.AlignVCenter)

        top.addStretch(1)
        self.tab_bar = UnderlineTabBar()
        top.addWidget(self.tab_bar, 0, Qt.AlignmentFlag.AlignVCenter)
        top.addStretch(1)

        right_bar = QHBoxLayout()
        right_bar.setSpacing(8)
        self.live_pill = label("Receiver offline", "livePill")
        self.live_pill.setProperty("active", "false")
        self.live_pill.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        right_bar.addWidget(self.live_pill, 0, Qt.AlignmentFlag.AlignVCenter)

        self.mode = label("Memuat", "mode")
        self.mode.setProperty("kind", "sim")
        self.mode.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        right_bar.addWidget(self.mode, 0, Qt.AlignmentFlag.AlignVCenter)

        self.theme_switch = ThemeSwitch()
        self.theme_switch.themeSelected.connect(lambda name: self.apply_theme(name, save=True))
        right_bar.addWidget(self.theme_switch, 0, Qt.AlignmentFlag.AlignVCenter)
        top.addLayout(right_bar)
        shell.addWidget(topbar)

        top_line_wrap = QWidget()
        tl_layout = QVBoxLayout(top_line_wrap)
        tl_layout.setContentsMargins(32, 0, 32, 0)
        tl_layout.setSpacing(0)
        top_line = QFrame()
        top_line.setObjectName("hairline")
        tl_layout.addWidget(top_line)
        shell.addWidget(top_line_wrap)

        head_wrap = QWidget()
        hw_layout = QVBoxLayout(head_wrap)
        hw_layout.setContentsMargins(32, 8, 32, 2)
        hw_layout.setSpacing(1)
        self.page_title = label("", "pageTitle")
        self.page_sub = label("", "pageSub")
        hw_layout.addWidget(self.page_title)
        hw_layout.addWidget(self.page_sub)
        shell.addWidget(head_wrap)

        self.stack = QStackedWidget()
        shell.addWidget(self.stack, 1)

        footer = QFrame()
        footer.setObjectName("footer")
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(32, 6, 32, 6)
        self.info = label(f"Database: {DB}", "muted")
        self.connection_info = label("Receiver tidak aktif", "muted")
        footer_layout.addWidget(self.info, 1)
        footer_layout.addWidget(self.connection_info)
        shell.addWidget(footer)

        self.nav_buttons = []
        self.page_meta = []

    def page(self, title, subtitle, group, icon_name, tab_label=None):
        index = self.stack.count()
        nav = self.tab_bar.add_tab(tab_label or title, lambda page_index=index: self.select_page(page_index))
        nav.setToolTip(f"{title}: {subtitle}")
        self.nav_buttons.append(nav)

        scroll = QScrollArea()
        scroll.setObjectName("page")
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.viewport().setAutoFillBackground(False)
        body = QWidget()
        body.setObjectName("pageBody")
        body.setAutoFillBackground(False)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(32, 6, 32, 10)
        layout.setSpacing(10)
        scroll.setWidget(body)
        self.stack.addWidget(scroll)
        self.page_meta.append((title, subtitle))
        return layout

    def select_page(self, index):
        if 0 <= index < self.stack.count():
            self.stack.setCurrentIndex(index)
            title, subtitle = self.page_meta[index]
            self.page_title.setText(title)
            self.page_sub.setText(subtitle)
            centered = Qt.AlignmentFlag.AlignCenter if index == 6 else Qt.AlignmentFlag.AlignLeft
            self.page_title.setAlignment(centered)
            self.page_sub.setAlignment(centered)
            self.tab_bar.set_active_index(index, animate=True)

    def toggle_theme(self):
        next_theme = "light" if current_theme() == "dark" else "dark"
        self.apply_theme(next_theme, save=True)

    def apply_theme(self, theme_name, *, save=True):
        set_active_theme(theme_name)
        if save:
            self.store.save_theme(theme_name)
        app = QApplication.instance()
        if app is not None:
            app.setPalette(build_palette(theme_name))
            app.setStyleSheet(build_stylesheet(theme_name))
        self._sync_rail_buttons()
        self.canvas.invalidate_cache()
        self.brand_mark.update()
        self.tab_bar.update()
        for widget in (self.mode, self.live_pill, self.decision, self.decision_bar, self.status_value):
            widget.style().unpolish(widget)
            widget.style().polish(widget)
        if hasattr(self, "protocol_text"):
            t = theme_tokens()
            is_dark = t["name"] == "dark"
            bd = "rgba(255, 255, 255, 0.10)" if is_dark else "rgba(19, 34, 41, 0.11)"
            self.protocol_text.setStyleSheet(
                f"font-family:'Consolas'; font-size:12px; background:{t['glass_well_css']}; border:1px solid {bd}; color:{t['ink_strong']}; padding:9px 12px; border-radius:11px;"
            )
        if hasattr(self, "feat"):
            self.render_monitor()
        if hasattr(self, "result") and self.result is not None:
            self.render_model()
        self.update()

    def _sync_mode_pill(self):
        if not hasattr(self, "cfg") or not hasattr(self, "mode"):
            return
        is_sim = self.cfg.source == "SIMULASI"
        compact = self.nav_collapsed or self.width() < 1240
        if compact:
            self.mode.setText("SIMULASI" if is_sim else "PENGGUNA")
        else:
            self.mode.setText("SIMULASI · sintetis" if is_sim else "DATA PENGGUNA")
        self.mode.setProperty("kind", "sim" if is_sim else "user")
        self.mode.style().unpolish(self.mode)
        self.mode.style().polish(self.mode)

    def _sync_rail_buttons(self):
        compact = self.nav_collapsed or self.width() < 1240
        if hasattr(self, "brand_sub"):
            self.brand_sub.setVisible(not compact)
        if hasattr(self, "theme_switch"):
            self.theme_switch.sync()
            self.theme_switch.set_collapsed(compact)
        self._sync_mode_pill()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._sync_rail_buttons()
        if hasattr(self, "stack"):
            self.tab_bar.set_active_index(self.stack.currentIndex(), animate=False)

    def toggle_navigation(self):
        self.nav_collapsed = not self.nav_collapsed
        self._sync_rail_buttons()

    def run(self, callback):
        try:
            callback()
        except Exception as exc:
            self.notify("Gagal: " + str(exc), True)
            QMessageBox.warning(self, "FILCAST", str(exc))
            traceback.print_exc()

    def notify(self, message, error=False):
        t = theme_tokens()
        self.info.setText(message)
        self.info.setStyleSheet(f"color:{t['danger_text']}; font-weight:600;" if error else "")
        self._notify_timer.start(5000)

    def make_score_chip(self, title):
        frame = QFrame()
        frame.setObjectName("metric")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(16, 10, 16, 10)
        layout.setSpacing(2)
        layout.addWidget(label(title, "metricLabel"))
        value = label("-", "scoreValue")
        layout.addWidget(value)
        return frame, value

    def make_monitor(self):
        layout = self.page(
            "Pemantauan",
            "Telemetri real-time P1, P2, debit Q, gauge batas hidraulik, dan prediksi RUV",
            "Operasi",
            "monitor",
        )
        controls = QHBoxLayout()
        controls.setSpacing(10)
        controls.addWidget(label("Cartridge", "sectionTitle"))
        self.monitor_combo = QComboBox()
        self.monitor_combo.setMinimumWidth(176)
        controls.addWidget(self.monitor_combo)
        self.auto_follow = QCheckBox("Ikuti sensor masuk")
        self.auto_follow.setChecked(True)
        controls.addWidget(self.auto_follow)
        self.monitor_note = label("Memuat rekaman...", "muted", wrap=True)
        controls.addWidget(self.monitor_note, 1)
        controls.addWidget(button("Muat ulang", lambda: self.refresh(force=True), "secondary"))
        layout.addLayout(controls)
        self.monitor_combo.currentTextChanged.connect(self.render_monitor)

        # Source mismatch banner when live sensor writes to PENGGUNA while viewing SIMULASI (or vice versa)
        self.mismatch_banner = QFrame()
        self.mismatch_banner.setObjectName("mismatchBanner")
        mb_layout = QHBoxLayout(self.mismatch_banner)
        mb_layout.setContentsMargins(14, 7, 14, 7)
        mb_layout.setSpacing(10)
        self.mismatch_text = label("", "muted", wrap=True)
        mb_layout.addWidget(self.mismatch_text, 1)
        self.mismatch_btn = button("Beralih sumber dan pantau", self.switch_to_live_source)
        mb_layout.addWidget(self.mismatch_btn)
        self.mismatch_banner.setVisible(False)
        layout.addWidget(self.mismatch_banner)

        # Band 1: Focal operational decision card + Hydraulic schematic strip
        row1 = QHBoxLayout()
        row1.setSpacing(14)
        self.decision = QFrame()
        self.decision.setObjectName("decision")
        self.decision.setProperty("state", "normal")
        self.decision.setMaximumHeight(126)
        dec_outer = QHBoxLayout(self.decision)
        dec_outer.setContentsMargins(14, 9, 16, 9)
        dec_outer.setSpacing(10)
        self.decision_bar = QFrame()
        self.decision_bar.setObjectName("decisionBar")
        self.decision_bar.setProperty("state", "normal")
        self.decision_bar.setFixedWidth(4)
        dec_outer.addWidget(self.decision_bar)
        dec_layout = QVBoxLayout()
        dec_layout.setContentsMargins(0, 0, 0, 0)
        dec_layout.setSpacing(2)
        dec_layout.addWidget(label("Keputusan operasional", "metricLabel"))
        self.status_value = label("Menunggu data", "decisionValue")
        self.status_value.setProperty("state", "normal")
        dec_layout.addWidget(self.status_value)
        self.ruv_value = label("Estimasi RUV: -", "decisionSub")
        dec_layout.addWidget(self.ruv_value)
        self.vol_summary = label("Volume terproses: -", "metricHint", wrap=True)
        dec_layout.addWidget(self.vol_summary)
        self.safety_note = label("Menunggu analisis", "muted", wrap=True)
        dec_layout.addWidget(self.safety_note)
        dec_layout.addStretch()
        dec_outer.addLayout(dec_layout, 1)
        row1.addWidget(self.decision, 10)

        self.hydraulic = HydraulicStrip()
        self.hydraulic.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        row1.addWidget(self.hydraulic, 20)
        layout.addLayout(row1)

        # Band 2: 3 cardless floating dotted tick-ring HUD gauges
        gauge_row = QHBoxLayout()
        gauge_row.setSpacing(14)
        self.gauge_flow = SemiGauge("Debit filtrasi (Q)", " L/min", lower_is_alert=True)
        self.gauge_dp = SemiGauge("Tekanan diferensial (ΔP)", " kPa", lower_is_alert=False)
        self.gauge_load = SemiGauge("Beban ke setpoint", "%", lower_is_alert=False)
        gauge_row.addWidget(self.gauge_flow, 1)
        gauge_row.addWidget(self.gauge_dp, 1)
        gauge_row.addWidget(self.gauge_load, 1)
        layout.addLayout(gauge_row)

        # Band 3: 3 synchronized hydraulic time-series splines across widescreen
        row3 = QHBoxLayout()
        row3.setSpacing(14)
        self.ruv = TrendChart("Prediksi RUV vs tren linear", "L", area_fill=True)
        self.ruv.setMinimumHeight(148)
        self.pressure = TrendChart("Beda tekanan (ΔP)", "kPa", area_fill=True)
        self.pressure.setMinimumHeight(148)
        self.flow = TrendChart("Debit aliran (Q)", "L/min", area_fill=True)
        self.flow.setMinimumHeight(148)
        row3.addWidget(self.ruv, 11)
        row3.addWidget(self.pressure, 10)
        row3.addWidget(self.flow, 9)
        layout.addLayout(row3, 5)

        # Band 4: Daily volume bars + Live gridless packet log table side-by-side
        bot_row = QHBoxLayout()
        bot_row.setSpacing(14)
        self.daily = TrendChart("Volume per hari", "L", chart_type="bar")
        self.daily.setMinimumHeight(134)

        packet_card, pkt_layout = card("Log rekaman terbaru", padding=10, spacing=4)
        if packet_card.title_label is not None:
            packet_card.title_label.setObjectName("cardTitleCompact")
        pkt_layout.setContentsMargins(12, 8, 12, 10)
        self.packet_table = make_table()
        self.packet_table.setObjectName("packetLog")
        self.packet_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Ignored)
        self.packet_table.setMinimumHeight(104)
        self.packet_table.verticalHeader().setDefaultSectionSize(24)
        self.packet_table.verticalHeader().setMinimumSectionSize(22)
        self.packet_table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.packet_table.horizontalHeader().setFixedHeight(25)
        self.packet_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        pkt_layout.addWidget(self.packet_table, 1)

        bot_row.addWidget(self.daily, 9)
        bot_row.addWidget(packet_card, 14)
        layout.addLayout(bot_row, 4)

    def make_devices(self):
        layout = self.page(
            "Perangkat",
            "Registrasi mikrokontroler, token individual, port serial, dan kalibrasi linear sensor",
            "Operasi",
            "device",
        )
        top = QHBoxLayout()
        top.setSpacing(14)

        registration, reg_layout = card("Daftarkan perangkat", padding=14, spacing=8)
        form = QFormLayout()
        form.setVerticalSpacing(7)
        self.new_device_id = QLineEdit()
        self.new_device_id.setPlaceholderText("contoh: FILCAST-001")
        self.new_device_name = QLineEdit()
        self.new_device_name.setPlaceholderText("contoh: Unit filtrasi utama")
        self.new_mcu = QComboBox()
        self.new_mcu.addItems(["ESP32", "STM32", "Arduino", "Lainnya"])
        self.new_transport = QComboBox()
        self.new_transport.addItem("Wi-Fi HTTP", "HTTP")
        self.new_transport.addItem("USB serial", "SERIAL")
        self.new_address = QComboBox()
        self.new_address.setEditable(True)
        self.new_baud = spin(1200, 2_000_000, 115200, 1200)
        self.new_interval = spin(100, 3_600_000, 1000, 100)
        for name, widget in (
            ("ID perangkat", self.new_device_id),
            ("Nama", self.new_device_name),
            ("Mikrokontroler", self.new_mcu),
            ("Transport", self.new_transport),
            ("Alamat / port", self.new_address),
            ("Baud rate", self.new_baud),
            ("Interval (ms)", self.new_interval),
        ):
            form.addRow(name, widget)
        reg_layout.addLayout(form)
        reg_layout.addStretch()
        reg_btn_row = QHBoxLayout()
        reg_btn_row.addStretch()
        reg_btn_row.addWidget(button("Daftarkan perangkat", lambda: self.run(self.register_device)))
        reg_layout.addLayout(reg_btn_row)
        top.addWidget(registration, 1)

        manage, manage_layout = card("Perangkat terpilih", padding=14, spacing=8)
        self.device_combo = QComboBox()
        self.device_combo.currentTextChanged.connect(self.load_device)
        manage_layout.addWidget(self.device_combo)
        self.device_enabled = QCheckBox("Perangkat aktif")
        self.device_enabled.toggled.connect(lambda checked: self.run(lambda: self.toggle_device(checked)))
        manage_layout.addWidget(self.device_enabled)
        self.device_status = label("Pilih perangkat", "muted", wrap=True)
        self.device_status.setMinimumHeight(34)
        self.device_status.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        manage_layout.addWidget(self.device_status)
        manage_layout.addWidget(label("Token perangkat", "metricLabel"))
        self.device_token = QLineEdit()
        self.device_token.setReadOnly(True)
        self.device_token.setEchoMode(QLineEdit.EchoMode.Password)
        self.device_token.setPlaceholderText("Muncul setelah perangkat dipilih")
        manage_layout.addWidget(self.device_token)
        token_actions = QHBoxLayout()
        self.show_device_token = QCheckBox("Tampilkan")
        self.show_device_token.toggled.connect(
            lambda checked: self.device_token.setEchoMode(
                QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password
            )
        )
        token_actions.addWidget(self.show_device_token)
        token_actions.addStretch()
        token_actions.addWidget(button("Salin token", self.copy_device_token, "secondary"))
        manage_layout.addLayout(token_actions)
        manage_layout.addStretch()
        del_row = QHBoxLayout()
        del_row.addStretch()
        del_row.addWidget(button("Hapus perangkat", lambda: self.run(self.delete_device), "danger"))
        manage_layout.addLayout(del_row)
        top.addWidget(manage, 1)

        calibration, cal_layout = card("Kalibrasi linear sensor", padding=14, spacing=8)
        cal_layout.addWidget(label("Nilai kanonik = raw x skala + offset (P1/P2 kPa, Q L/min).", "muted", wrap=True))
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)
        grid.addWidget(label("Sensor", "metricLabel"), 0, 0)
        grid.addWidget(label("Skala", "metricLabel"), 0, 1)
        grid.addWidget(label("Offset", "metricLabel"), 0, 2)
        self.calibration = {}
        for row_index, (name, prefix) in enumerate(
            (("P1 (kPa)", "p1"), ("P2 (kPa)", "p2"), ("Debit (L/min)", "q")), 1
        ):
            grid.addWidget(label(name), row_index, 0)
            scale = dspin(-1_000_000, 1_000_000, 1, 0.001, 6)
            offset = dspin(-1_000_000, 1_000_000, 0, 0.001, 6)
            self.calibration[prefix + "_scale"] = scale
            self.calibration[prefix + "_offset"] = offset
            grid.addWidget(scale, row_index, 1)
            grid.addWidget(offset, row_index, 2)
        cal_layout.addLayout(grid)
        cal_layout.addStretch()
        cal_btn_row = QHBoxLayout()
        cal_btn_row.addStretch()
        cal_btn_row.addWidget(button("Simpan kalibrasi", lambda: self.run(self.save_calibration), "secondary"))
        cal_layout.addLayout(cal_btn_row)
        top.addWidget(calibration, 1)

        layout.addLayout(top)
        self.new_transport.currentIndexChanged.connect(self.transport_changed)
        self.transport_changed()

        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(14)

        table_card, table_layout = card("Daftar perangkat terdaftar", padding=14, spacing=8)
        self.device_table = make_table()
        self.device_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Ignored)
        self.device_table.setMinimumHeight(96)
        table_layout.addWidget(self.device_table, 1)
        self.device_empty = label("Belum ada perangkat terdaftar. Daftarkan ESP32, STM32, atau Arduino di atas untuk akuisisi real-time.", "muted", wrap=True)
        table_layout.addWidget(self.device_empty)
        bottom_row.addWidget(table_card, 13)

        protocol, proto_layout = card("Kontrak data perangkat", padding=14, spacing=8)
        proto_head = QHBoxLayout()
        proto_head.setSpacing(10)
        proto_head.addWidget(label("HTTP memakai header X-FILCAST-Device-ID dan Bearer token. USB serial mengirim satu baris JSON/CSV.", "muted", wrap=True), 1)
        proto_head.addWidget(button("Salin contoh JSON", lambda: self.copy_text(self.protocol_text.toPlainText()), "secondary"))
        proto_layout.addLayout(proto_head)
        self.protocol_text = QPlainTextEdit()
        self.protocol_text.setReadOnly(True)
        self.protocol_text.setMinimumHeight(94)
        self.protocol_text.setPlainText(
            '{\n'
            '  "cartridge_id": "UMKM-001", "session_id": "SESI-2026-01", "timestamp": "opsional, ISO 8601",\n'
            '  "pump_on": true, "p1_raw": 0.0, "p2_raw": 0.0, "q_raw": 0.0\n'
            '}'
        )
        proto_layout.addWidget(self.protocol_text, 1)
        bottom_row.addWidget(protocol, 10)

        layout.addLayout(bottom_row, 1)

    def make_acquisition(self):
        layout = self.page(
            "Akuisisi",
            "Registrasi cartridge, input manual, receiver HTTP real-time, dan sambungan USB serial",
            "Operasi",
            "acquisition",
        )
        top_row = QHBoxLayout()
        top_row.setSpacing(14)

        cartridge, cart_layout = card("Registrasi dan siklus cartridge", padding=14, spacing=8)
        form = QFormLayout()
        form.setVerticalSpacing(7)
        self.new_id = QLineEdit()
        self.new_id.setPlaceholderText("contoh: UMKM-001")
        self.new_source = QComboBox()
        self.new_source.addItems(SOURCES)
        form.addRow("ID cartridge", self.new_id)
        form.addRow("Sumber", self.new_source)
        cart_layout.addLayout(form)
        reg_row = QHBoxLayout()
        reg_row.addStretch()
        reg_row.addWidget(button("Daftarkan cartridge", lambda: self.run(self.register), "secondary"))
        cart_layout.addLayout(reg_row)
        sep = QFrame()
        sep.setObjectName("hairline")
        cart_layout.addWidget(sep)
        cart_layout.addWidget(label("Kelola cartridge terpilih", "metricLabel"))
        self.registry_combo = QComboBox()
        cart_layout.addWidget(self.registry_combo)
        actions = QHBoxLayout()
        actions.addWidget(button("Tutup siklus", lambda: self.run(self.close_cycle), "secondary"))
        actions.addWidget(button("Buka kembali", lambda: self.run(self.reopen_cycle), "secondary"))
        actions.addStretch()
        cart_layout.addLayout(actions)
        cart_layout.addStretch()
        top_row.addWidget(cartridge, 9)

        http, http_layout = card("Receiver HTTP (ESP32 Wi-Fi)", padding=14, spacing=8)
        self.rx_state = label("Receiver HTTP berhenti", "muted", wrap=True)
        http_layout.addWidget(self.rx_state)
        hform = QFormLayout()
        hform.setVerticalSpacing(7)
        self.rx_host = QComboBox()
        self.rx_host.addItem("Lokal saja (127.0.0.1)", "127.0.0.1")
        self.rx_host.addItem("LAN tepercaya (0.0.0.0)", "0.0.0.0")
        self.port = spin(1024, 65535, 8766)
        hform.addRow("Antarmuka", self.rx_host)
        hform.addRow("Port", self.port)
        http_layout.addLayout(hform)
        http_layout.addStretch()
        http_actions = QHBoxLayout()
        self.rx_start = button("Mulai HTTP", lambda: self.run(self.start_rx))
        self.rx_stop = button("Hentikan", self.stop_rx, "secondary")
        self.rx_stop.setEnabled(False)
        http_actions.addWidget(self.rx_start)
        http_actions.addWidget(self.rx_stop)
        http_actions.addStretch()
        http_actions.addWidget(button("Kirim uji demo", lambda: self.run(self.demo_http), "secondary"))
        http_layout.addLayout(http_actions)
        top_row.addWidget(http, 9)

        serial_box, serial_layout = card("Receiver USB serial (otomatis dan manual)", padding=14, spacing=6)
        self.auto_usb_chk = QCheckBox("Deteksi dan baca USB mikrokontroler otomatis")
        self.auto_usb_chk.setChecked(self.store.get_auto_usb())
        self.auto_usb_chk.toggled.connect(lambda checked: self.run(lambda: self.toggle_auto_usb(checked)))
        serial_layout.addWidget(self.auto_usb_chk)
        self.serial_state = label("Memindai port USB...", "muted", wrap=True)
        serial_layout.addWidget(self.serial_state)
        self.serial_last_line = label("Belum ada data serial diterima.", "metricHint", wrap=True)
        serial_layout.addWidget(self.serial_last_line)
        sform = QFormLayout()
        sform.setVerticalSpacing(6)
        self.usb_target_combo = QComboBox()
        self.usb_target_combo.currentIndexChanged.connect(self.sync_auto_usb_config)
        self.usb_baud_combo = QComboBox()
        for baud in (115200, 9600, 57600, 230400):
            self.usb_baud_combo.addItem(f"{baud:,} baud", baud)
        self.usb_baud_combo.currentIndexChanged.connect(self.sync_auto_usb_config)
        self.serial_device_combo = QComboBox()
        sform.addRow("Target fallback", self.usb_target_combo)
        sform.addRow("Baud default USB", self.usb_baud_combo)
        sform.addRow("Manual terdaftar", self.serial_device_combo)
        serial_layout.addLayout(sform)
        serial_layout.addStretch()
        serial_actions = QHBoxLayout()
        self.serial_start = button("Hubungkan manual", lambda: self.run(self.start_serial), "secondary")
        self.serial_stop = button("Putuskan", self.stop_serial, "secondary")
        self.serial_stop.setEnabled(False)
        serial_actions.addWidget(self.serial_start)
        serial_actions.addWidget(self.serial_stop)
        serial_actions.addStretch()
        serial_actions.addWidget(button("Pindai port", lambda: self.run(self.scan_usb_now), "secondary"))
        serial_layout.addLayout(serial_actions)
        top_row.addWidget(serial_box, 12)

        layout.addLayout(top_row)

        bot_row = QHBoxLayout()
        bot_row.setSpacing(14)

        manual, manual_layout = card("Rekaman manual", padding=14, spacing=8)
        mgrid = QGridLayout()
        mgrid.setHorizontalSpacing(12)
        mgrid.setVerticalSpacing(8)
        self.record_combo = QComboBox()
        self.session = QLineEdit()
        self.session.setPlaceholderText("contoh: SESI-2026-01")
        self.pump = QCheckBox("Pompa aktif")
        self.p1 = dspin(-10000, 10000, 0)
        self.p2 = dspin(-10000, 10000, 0)
        self.q = dspin(0, 10000, 0)
        mfields = (
            ("Cartridge", self.record_combo),
            ("ID sesi", self.session),
            ("Status pompa", self.pump),
            ("P1 (kPa)", self.p1),
            ("P2 (kPa)", self.p2),
            ("Debit (L/min)", self.q),
        )
        for idx, (fname, fwidget) in enumerate(mfields):
            box = QVBoxLayout()
            box.setSpacing(3)
            box.addWidget(label(fname, "metricLabel"))
            box.addWidget(fwidget)
            mgrid.addLayout(box, idx // 3, idx % 3)
        manual_layout.addLayout(mgrid)
        manual_layout.addStretch()
        save_row = QHBoxLayout()
        save_row.addStretch()
        save_row.addWidget(button("Simpan rekaman sekarang", lambda: self.run(self.manual)))
        manual_layout.addLayout(save_row)
        bot_row.addWidget(manual, 10)

        reg_table_card, reg_table_layout = card("Registry cartridge", padding=14, spacing=8)
        self.registry_table = make_table()
        self.registry_table.setMinimumHeight(140)
        reg_table_layout.addWidget(self.registry_table, 1)
        bot_row.addWidget(reg_table_card, 13)

        layout.addLayout(bot_row, 1)

    def make_data(self):
        layout = self.page(
            "Dataset",
            "Edit rekaman per cartridge, impor/ekspor CSV, serta kelola data simulasi terpisah",
            "Data dan model",
            "dataset",
        )
        selection = QHBoxLayout()
        selection.setSpacing(12)
        selection.addWidget(label("Cartridge", "sectionTitle"))
        self.editor_combo = QComboBox()
        self.editor_combo.setMinimumWidth(240)
        selection.addWidget(self.editor_combo)
        selection.addWidget(button("Muat editor", lambda: self.run(self.load_editor), "secondary"))
        self.editor_note = label("Belum ada cartridge dimuat. Format angka editor memakai titik desimal kanonik.", "muted")
        selection.addWidget(self.editor_note, 1)
        layout.addLayout(selection)

        self.editor_stack = QStackedWidget()
        empty_well = QFrame()
        empty_well.setObjectName("emptyWell")
        ew_layout = QVBoxLayout(empty_well)
        ew_layout.setContentsMargins(32, 32, 32, 32)
        ew_layout.setSpacing(8)
        ew_layout.addStretch()
        ew_title = label("Editor dataset siap dimuat", "heading")
        ew_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ew_sub = label("Pilih cartridge pada dropdown di atas lalu klik Muat editor untuk meninjau atau mengubah rekaman.\nPerubahan hanya ditulis ke database setelah menekan Simpan perubahan.", "muted", wrap=True)
        ew_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ew_layout.addWidget(ew_title)
        ew_layout.addWidget(ew_sub)
        ew_layout.addStretch()
        self.editor_stack.addWidget(empty_well)

        self.editor = make_table(True)
        self.editor.setMinimumHeight(250)
        self.editor_stack.addWidget(self.editor)
        layout.addWidget(self.editor_stack, 1)

        editor_actions = QHBoxLayout()
        editor_actions.setSpacing(10)
        editor_actions.addWidget(button("Tambah baris", lambda: self.run(self.add_row), "secondary"))
        editor_actions.addWidget(button("Hapus baris terpilih", lambda: self.run(self.del_row), "danger"))
        editor_actions.addStretch()
        editor_actions.addWidget(button("Simpan perubahan", lambda: self.run(self.save_editor)))
        layout.addLayout(editor_actions)

        tools_card, tools_layout = card("Impor, ekspor, dan simulator")
        tools_row = QHBoxLayout()
        tools_row.setSpacing(10)
        for text, callback, kind in (
            ("Impor CSV", self.import_csv, "secondary"),
            ("Ekspor rekaman", self.export_csv, "secondary"),
            ("Ekspor registry", self.export_registry, "secondary"),
            ("Buat simulasi", self.new_sim, "secondary"),
        ):
            tools_row.addWidget(button(text, lambda checked=False, fn=callback: self.run(fn), kind))
        tools_row.addStretch()
        tools_row.addWidget(button("Hapus semua simulasi", lambda: self.run(self.delete_sim), "danger"))
        tools_layout.addLayout(tools_row)
        layout.addWidget(tools_card)

    def make_model(self):
        layout = self.page(
            "Model dan validasi",
            "Kelayakan siklus tertutup, evaluasi train/test terpisah menurut ID cartridge, dan kontribusi fitur",
            "Data dan model",
            "model",
            tab_label="Model",
        )
        head_row = QHBoxLayout()
        head_text = QVBoxLayout()
        head_text.setSpacing(2)
        self.model_message = label("Model sedang dihitung", "heading", wrap=True)
        self.scores = label("Menunggu data", "muted", wrap=True)
        head_text.addWidget(self.model_message)
        head_text.addWidget(self.scores)
        head_row.addLayout(head_text, 1)
        head_row.addWidget(button("Ekspor hasil validasi", lambda: self.run(self.export_test), "secondary"))
        layout.addLayout(head_row)

        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(14)
        self.model_kpis = {}
        for key, title in (
            ("MAE (L)", "MAE (uji)"),
            ("RMSE (L)", "RMSE (uji)"),
            ("R²", "Koefisien R²"),
            ("n", "Sampel uji"),
        ):
            chip, val = self.make_score_chip(title)
            kpi_row.addWidget(chip, 1)
            self.model_kpis[key] = val
        layout.addLayout(kpi_row)

        sum_card, sum_layout = card("Kelayakan cartridge untuk pelatihan", padding=14, spacing=6)
        self.summary = make_table()
        self.summary.setMinimumHeight(144)
        self.summary.setMaximumHeight(164)
        sum_layout.addWidget(self.summary)
        layout.addWidget(sum_card)

        lower = QHBoxLayout()
        lower.setSpacing(14)
        self.validation = TrendChart("Validasi cartridge uji", "L", area_fill=True)
        self.validation.setMinimumHeight(185)
        self.importance_chart = FeatureBarChart("Kontribusi fitur Random Forest")
        self.importance_chart.setMinimumHeight(185)
        lower.addWidget(self.validation, 2)
        lower.addWidget(self.importance_chart, 1)
        layout.addLayout(lower, 1)

    def make_methods(self):
        layout = self.page(
            "Metode",
            "Rumus operasional, aturan kualitas data, kontrak receiver, dan batasan penelitian",
            "Data dan model",
            "methods",
        )
        grid = QGridLayout()
        grid.setSpacing(12)

        def add_formula(parent_layout, text):
            well = QFrame()
            well.setObjectName("methodFormula")
            wl = QVBoxLayout(well)
            wl.setContentsMargins(12, 7, 12, 7)
            wl.addWidget(label(text, "formulaText"))
            parent_layout.addWidget(well)

        c1, l1 = card("Rumus hidraulik", padding=14, spacing=6)
        add_formula(l1, "ΔP = P1 - P2   (kPa)")
        add_formula(l1, "Rₕ = ΔP / Q   (kPa·min/L, untuk Q > 0 dan ΔP > 0)")
        add_formula(l1, "ΔV = [(Qₜ₋₁ + Qₜ) / 2] x (dt / 60)")
        l1.addWidget(label("Integrasi volume hanya berjalan pada interval ON ke ON dalam sesi yang sama dengan jeda di bawah batas maksimum. Volume tidak dihitung saat pompa OFF atau antarhari.", "muted", wrap=True))
        grid.addWidget(c1, 0, 0)

        c2, l2 = card("Baseline adaptif dan endpoint", padding=14, spacing=6)
        l2.addWidget(label("• Baseline (Q₀, ΔP₀, Rₕ₀) adalah median fase awal setiap cartridge, minimal N sampel valid dan minimal T menit pompa aktif.", "muted", wrap=True))
        l2.addWidget(label("• Endpoint tercapai saat Q/Q₀ <= batas debit atau ΔP/ΔP₀ >= batas tekanan pada beberapa sampel berturut-turut (nilai median bergerak).", "muted", wrap=True))
        l2.addWidget(label("• RUV aktual = max(0, volume endpoint - volume kumulatif). Cartridge yang ditutup sebelum endpoint dianggap tersensor.", "muted", wrap=True))
        l2.addStretch()
        grid.addWidget(c2, 0, 1)

        c3, l3 = card("Model Random Forest", padding=14, spacing=6)
        l3.addWidget(label("• 150 pohon keputusan, min_samples_leaf = 10, delapan fitur (ΔP, Q, Rₕ, tiga rasio baseline, V kumulatif, kemiringan Rₕ).", "muted", wrap=True))
        l3.addWidget(label("• Pembagian latih/uji dan validasi silang dilakukan berdasarkan ID cartridge. Model operasional dilatih ulang pada semua cartridge layak (minimal tiga).", "muted", wrap=True))
        l3.addWidget(label("• Data SIMULASI dan PENGGUNA selalu dipisahkan. Metrik simulasi bukan bukti akurasi lapangan.", "muted", wrap=True))
        grid.addWidget(c3, 1, 0)

        c4, l4 = card("Protokol akuisisi perangkat", padding=14, spacing=6)
        l4.addWidget(label("• HTTP POST /api/v1/records menerima nilai kanonik (p1_kpa, p2_kpa, q_lpm) atau raw (p1_raw, p2_raw, q_raw) yang dikonversi otomatis melalui kalibrasi perangkat.", "muted", wrap=True))
        l4.addWidget(label("• Paket HTTP dan USB serial memicu pembaruan tampilan secara langsung (real-time push) dengan pemeriksaan kualitas sensor.", "muted", wrap=True))
        l4.addWidget(label("• HTTP LAN belum memakai TLS; aktifkan hanya pada jaringan lokal pribadi yang tepercaya.", "muted", wrap=True))
        grid.addWidget(c4, 1, 1)

        layout.addLayout(grid)

        caveat, cav_layout = card("Batasan penelitian dan keselamatan operasional", padding=14, spacing=6)
        cav_layout.addWidget(label("FILCAST Desktop tidak mengendalikan pompa secara otomatis, tidak menjamin kualitas air minum, dan belum merupakan instrumen lapangan terkalibrasi. Firmware ESP32 final tetap perlu disesuaikan dengan spesifikasi sensor, rangkaian pengkondisi sinyal, serta prosedur kalibrasi fisik sebelum validasi lapangan.", "muted", wrap=True))
        layout.addWidget(caveat)
        layout.addStretch()

    def make_settings(self):
        layout = self.page(
            "Pengaturan",
            "Setpoint analisis adaptif, profil UMKM, sumber data aktif, backup, dan pemulihan database",
            "Sistem",
            "settings",
        )
        outer = QHBoxLayout()
        outer.addStretch(1)

        stage = QWidget()
        stage.setMinimumWidth(620)
        stage.setMaximumWidth(820)
        stage_layout = QVBoxLayout(stage)
        stage_layout.setContentsMargins(0, 4, 0, 6)
        stage_layout.setSpacing(14)

        # Cardless atmospheric configuration section (Borea AI-inspired open stage)
        cfg_head = QVBoxLayout()
        cfg_head.setSpacing(3)
        cfg_head.addWidget(label("Konfigurasi analisis dan setpoint adaptif", "heading"))
        cfg_head.addWidget(label("Pilih profil ambang UMKM atau atur sendiri batas dan parameter analisisnya.", "muted", wrap=True))
        stage_layout.addLayout(cfg_head)

        preset_row = QHBoxLayout()
        preset_row.setSpacing(12)
        preset_row.addWidget(label("Profil setpoint cepat", "metricLabel"))
        self.preset_combo = QComboBox()
        self.preset_combo.addItem("Pilih profil UMKM (opsional)...")
        self.preset_combo.addItems(list(UMKM_PRESETS.keys()))
        self.preset_combo.currentTextChanged.connect(self.apply_preset_choice)
        preset_row.addWidget(self.preset_combo, 1)
        stage_layout.addLayout(preset_row)

        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(11)
        self.src = QComboBox()
        self.src.addItems(SOURCES)
        self.src.setCurrentText(self.cfg.source)
        self.baseline = spin(3, 50, self.cfg.baseline_n)
        self.qsp = spin(50, 95, round(self.cfg.q_min_rel * 100), 5)
        self.psp = spin(110, 300, round(self.cfg.dp_max_rel * 100), 10)
        self.gap = spin(10, 3600, self.cfg.gap_s, 10)
        self.test = spin(20, 50, self.cfg.test_pct, 5)
        self.base_min = dspin(0, 240, self.cfg.baseline_min, 1, 1)
        self.smooth = dspin(0, 240, self.cfg.smooth_min, 1, 1)
        self.confirm = spin(1, 50, self.cfg.confirm_n)
        fields = (
            ("Sumber data", self.src),
            ("Baseline (sampel)", self.baseline),
            ("Debit minimum (%)", self.qsp),
            ("ΔP maksimum (%)", self.psp),
            ("Jeda maksimum (s)", self.gap),
            ("Data uji (%)", self.test),
            ("Baseline minimum (menit)", self.base_min),
            ("Perataan sinyal (menit)", self.smooth),
            ("Konfirmasi setpoint (sampel)", self.confirm),
        )
        for index, (name, widget) in enumerate(fields):
            field = QVBoxLayout()
            field.setSpacing(6)
            field.addWidget(label(name, "metricLabel"))
            field.addWidget(widget)
            grid.addLayout(field, index // 3, index % 3)
        stage_layout.addLayout(grid)

        apply_row = QHBoxLayout()
        apply_row.addWidget(label("Perubahan setpoint menghitung ulang label endpoint dan melatih ulang model Random Forest.", "muted", wrap=True), 1)
        apply_row.addWidget(button("Terapkan konfigurasi", lambda: self.run(self.apply_config)))
        stage_layout.addLayout(apply_row)

        sep = QFrame()
        sep.setObjectName("hairline")
        stage_layout.addWidget(sep)

        db_section = QVBoxLayout()
        db_section.setSpacing(10)
        db_section.addWidget(label("Database lokal", "heading"))
        self.storage_path = label(str(DB), "monoNote", wrap=True)
        self.storage_path.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        db_section.addWidget(self.storage_path)
        db_section.addWidget(label("Backup menyimpan seluruh rekaman, cartridge, perangkat, koefisien kalibrasi, token, tema, dan konfigurasi.", "muted", wrap=True))
        storage_actions = QHBoxLayout()
        storage_actions.setSpacing(12)
        storage_actions.addWidget(button("Backup database", lambda: self.run(self.backup), "secondary"))
        storage_actions.addWidget(button("Pulihkan database", lambda: self.run(self.restore_db), "danger"))
        storage_actions.addStretch()
        db_section.addLayout(storage_actions)
        stage_layout.addLayout(db_section)

        outer.addWidget(stage, 3)
        outer.addStretch(1)
        layout.addLayout(outer)
        layout.addStretch()

    def apply_preset_choice(self, text):
        if text in UMKM_PRESETS:
            q_pct, dp_pct = UMKM_PRESETS[text]
            self.qsp.setValue(q_pct)
            self.psp.setValue(dp_pct)
            self.notify(f"Setpoint diisi: debit min {q_pct}%, ΔP maks {dp_pct}%. Klik Terapkan konfigurasi untuk menyimpan")

    def on_http_record(self, status, device_id, rec):
        self._handle_incoming_packet("HTTP", status, device_id, rec)

    def _handle_incoming_packet(self, transport, status, device_id, rec):
        if status == "created":
            self.live_packet_count += 1
        self.last_packet_ts = rec.get("timestamp")
        self.last_packet_transport = f"{transport} ({device_id})" if device_id else transport
        cid = rec.get("cartridge_id")
        if cid:
            self.pending_follow_cid = cid
        self.cache = None
        self.device_cache = None
        # Debounce burst updates cleanly at 150ms so 1Hz+ streams stay responsive
        if not self._live_refresh_timer.isActive():
            self._live_refresh_timer.start(150)

    def _flush_live_refresh(self):
        self.refresh(force=False)
        cid = self.pending_follow_cid
        self.pending_follow_cid = None
        if not cid or not hasattr(self, "reg"):
            return
        row = self.reg[self.reg.cartridge_id.eq(cid)]
        if row.empty:
            return
        src = str(row.iloc[0].source)
        if src != self.cfg.source:
            self.mismatch_target_source = src
            self.mismatch_target_cid = cid
            self.mismatch_text.setText(
                f"Paket sensor baru diterima untuk {cid} ({src}), sedangkan dashboard sedang menampilkan {self.cfg.source}."
            )
            self.mismatch_banner.setVisible(True)
        else:
            self.mismatch_banner.setVisible(False)
            if self.auto_follow.isChecked() and self.monitor_combo.currentText() != cid:
                idx = self.monitor_combo.findText(cid)
                if idx >= 0:
                    self.monitor_combo.setCurrentIndex(idx)

    def switch_to_live_source(self):
        if self.mismatch_target_source not in SOURCES:
            return
        self.src.setCurrentText(self.mismatch_target_source)
        self.apply_config()
        if self.mismatch_target_cid:
            idx = self.monitor_combo.findText(self.mismatch_target_cid)
            if idx >= 0:
                self.monitor_combo.setCurrentIndex(idx)
        self.mismatch_banner.setVisible(False)

    def refresh(self, force=False):
        try:
            raw, registry = self.store.snapshot()
            key = (digest(raw), digest(registry), self.cfg)
            if key != self.cache or force:
                self.raw, self.reg = raw, registry
                filtered_registry = registry[registry.source.eq(self.cfg.source)]
                filtered_raw = raw[raw.cartridge_id.isin(filtered_registry.cartridge_id)]
                features, summary = derive(filtered_raw, filtered_registry, self.cfg)
                rows = model_rows(features, summary, self.cfg.source)
                fit_key = (digest(rows), self.cfg)
                if fit_key != self.fit_key:
                    self.result = train(rows, self.cfg)
                    self.fit_key = fit_key
                self.feat = predict(features, self.result, self.cfg.source)
                self.summary_df = summary
                self.cache = key
                self.update_combo(self.monitor_combo, list(filtered_registry.cartridge_id), "SIM-AKTIF")
                self.update_combo(self.registry_combo, list(registry.cartridge_id))
                open_cids = list(registry.loc[registry.closed_at.isna(), "cartridge_id"])
                self.update_combo(self.record_combo, open_cids)
                self.update_combo(self.usb_target_combo, ["Otomatis (USB-LIVE PENGGUNA)"] + open_cids)
                self.update_combo(self.editor_combo, list(registry.cartridge_id))
                display = registry.copy()
                display["Status"] = np.where(display.closed_at.isna(), "Aktif", "Ditutup")
                display["Terdaftar"] = display.registered_at.apply(fmt_wib_short)
                display["Ditutup"] = display.closed_at.apply(fmt_wib_short)
                display = display[["cartridge_id", "source", "Status", "Terdaftar", "Ditutup"]]
                display.columns = ["ID cartridge", "Sumber", "Status", "Terdaftar", "Ditutup"]
                populate(self.registry_table, display)
                self.render_model()
            self.refresh_devices(force)
            self._sync_mode_pill()
            self.render_monitor()
            if not self._notify_timer.isActive():
                self.info.setStyleSheet("")
                self.info.setText(
                    f"{fmt_id_number(len(self.raw), 0)} rekaman · {len(self.reg)} cartridge · SQLite lokal · {datetime.now().strftime('%H:%M:%S')}"
                )
        except Exception as exc:
            t = theme_tokens()
            self.info.setText("Pembaruan data gagal: " + str(exc))
            self.info.setStyleSheet(f"color:{t['danger_text']}; font-weight:600;")
            for chart in (self.pressure, self.flow, self.ruv, self.daily, self.validation):
                chart.set_state("Data gagal dimuat. Periksa database dan coba lagi.")
            traceback.print_exc()

    def update_combo(self, combo, items, preferred=None):
        items = [str(item) for item in items]
        old = combo.currentText()
        combo.blockSignals(True)
        combo.clear()
        combo.addItems(items)
        if old in items:
            combo.setCurrentText(old)
        elif preferred in items:
            combo.setCurrentText(preferred)
        combo.blockSignals(False)

    def refresh_devices(self, force=False):
        devices = self.store.list_devices()
        key = digest(devices.fillna(""))
        if key == self.device_cache and not force:
            return
        self.devices, self.device_cache = devices, key
        ids = list(devices.device_id) if not devices.empty else []
        self.update_combo(self.device_combo, ids)
        serial_ids = list(devices.loc[devices.transport.eq("SERIAL") & devices.enabled, "device_id"]) if not devices.empty else []
        self.update_combo(self.serial_device_combo, serial_ids)
        columns = ["device_id", "name", "mcu_type", "transport", "address", "sample_interval_ms", "enabled", "last_seen_at", "last_error"]
        display = devices[columns].copy() if not devices.empty else pd.DataFrame(columns=columns)
        if not display.empty:
            display["last_seen_at"] = display.last_seen_at.apply(fmt_wib_short)
            display["last_error"] = display.last_error.fillna("-").replace("", "-")
        display.columns = ["ID", "Nama", "MCU", "Transport", "Alamat", "Interval (ms)", "Aktif", "Terakhir terlihat", "Error terakhir"]
        populate(self.device_table, display, bool_map={"Aktif": ("Aktif", "Nonaktif")})
        self.device_empty.setVisible(devices.empty)
        self.device_table.setVisible(not devices.empty)
        self.load_device()

    def render_monitor(self, *args):
        if not hasattr(self, "feat"):
            return
        t = theme_tokens()
        cartridge_id = self.monitor_combo.currentText()
        data = self.feat[self.feat.cartridge_id.eq(cartridge_id)] if not self.feat.empty else self.feat
        if data.empty:
            self.vol_summary.setText("Volume terproses: - · Belum ada rekaman untuk sumber ini")
            self.set_decision("Belum ada data", "normal", "Estimasi RUV: -", "Daftarkan cartridge atau mulai receiver sensor untuk mulai memantau.")
            self.hydraulic.set_state(
                p1=None, p2=None, dp=None, q=None, pump_on=None,
                status="Menunggu data", tone="normal", load=None, cartridge=cartridge_id,
            )
            self.gauge_flow.set_reading(None, 0, 7, subtitle="Menunggu data")
            self.gauge_dp.set_reading(None, 0, 60, subtitle="Menunggu data")
            self.gauge_load.set_reading(None, 0, 100, subtitle="Target < 80%", decimals=0)
            self.monitor_note.setText("Cartridge ini belum memiliki rekaman.")
            for chart in (self.pressure, self.flow, self.ruv, self.daily):
                chart.set_state("Belum ada rekaman untuk cartridge ini")
            populate(self.packet_table, pd.DataFrame(columns=["Waktu", "Pompa", "ΔP", "Q", "Status"]))
            return

        last = data.iloc[-1]
        active = data[data.pump_on]
        current = active.iloc[-1] if len(active) else last
        if last.reached:
            status, tone = "Perlu diganti", "error"
        elif last.history_fault:
            status, tone = "Fault data", "error"
        elif not current.ready:
            status, tone = "Membangun baseline", "normal"
        elif current.q_rel <= (1 + self.cfg.q_min_rel) / 2 or current.dp_rel >= (1 + self.cfg.dp_max_rel) / 2:
            status, tone = "Mendekati batas", "warning"
        else:
            status, tone = "Normal", "normal"

        load = None
        if current.ready and math.isfinite(float(current.q_rel)) and math.isfinite(float(current.dp_rel)):
            q_prog = (1.0 - float(current.q_rel)) / max(1e-6, 1.0 - self.cfg.q_min_rel)
            dp_prog = (float(current.dp_rel) - 1.0) / max(1e-6, self.cfg.dp_max_rel - 1.0)
            load = max(0.0, min(1.0, max(q_prog, dp_prog)))

        # Safety & prediction validity layer (FilterForecast pembahasan sections 8 & 10)
        bounds = (self.result or {}).get("bounds") or {}
        if self.result is None or self.result.get("model") is None:
            ruv_text = "Estimasi RUV: belum tersedia"
            safety = "Butuh >= 3 siklus tertutup layak pada sumber aktif untuk melatih RF."
        elif last.history_fault:
            ruv_text = "Estimasi RUV: diblokir"
            safety = f"Data belum andal: sampel rusak {fmt(last.bad_share * 100, '%', 1)}, volume tak terukur {fmt(last.missing_share * 100, '%', 1)}. Periksa sensor."
        elif not current.ready:
            ruv_text = "Estimasi RUV: menunggu baseline"
            safety = f"Mengumpulkan {self.cfg.baseline_n} sampel aktif valid awal."
        elif last.reached:
            ruv_text = "Estimasi RUV (RF): 0,00 L"
            safety = "Setpoint hidraulik tercapai; jadwalkan penggantian cartridge."
        elif len(active) and math.isfinite(float(current.rf_ruv)):
            ruv_text = f"Estimasi RUV (RF): {fmt(current.rf_ruv, ' L')}"
            out_of_range = []
            for feat_col, label_short in (("dp_kpa", "ΔP"), ("q_lpm", "Q"), ("volume_l", "V")):
                if feat_col in bounds:
                    lo, hi = bounds[feat_col]
                    val = float(current[feat_col])
                    if val < lo * 0.9 or val > hi * 1.1:
                        out_of_range.append(label_short)
            if out_of_range:
                safety = f"Peringatan: {', '.join(out_of_range)} di luar rentang data latih."
            else:
                safety = f"Dalam rentang latih · Q₀ {fmt(current.q0, ' L/min')} · ΔP₀ {fmt(current.dp0, ' kPa')}"
        else:
            ruv_text = "Estimasi RUV: -"
            safety = "Belum ada sampel pompa ON yang valid."

        self.set_decision(status, tone, ruv_text, safety)
        if safety.startswith("Dalam rentang latih"):
            self.vol_summary.setText(
                f"Terproses {fmt(last.volume_l, ' L')} · {data.day.nunique()} hari · {len(data)} rekaman"
            )
        else:
            base_str = f"Q₀ {fmt(current.q0, ' L/min')} · ΔP₀ {fmt(current.dp0, ' kPa')}" if current.ready else "Menunggu baseline"
            self.vol_summary.setText(
                f"Terproses {fmt(last.volume_l, ' L')} · {data.day.nunique()} hari · {len(data)} rekaman · {base_str}"
            )

        # Update 3 semi-circular round-cap gauges
        if len(active):
            q_val = float(current.q_lpm)
            q_base = float(current.q0) if current.ready and math.isfinite(float(current.q0)) else max(q_val, 5.2)
            q_lim = q_base * self.cfg.q_min_rel if current.ready else None
            q_max = max(6.5, q_base * 1.25, q_val * 1.15)
            q_sub = f"Min {fmt(q_lim, ' L/min')}" if q_lim else f"Target >= {round(self.cfg.q_min_rel * 100)}% Q₀"
            self.gauge_flow.set_reading(q_val, 0.0, q_max, threshold=q_lim, subtitle=q_sub, decimals=2)

            dp_val = float(current.dp_kpa)
            dp_base = float(current.dp0) if current.ready and math.isfinite(float(current.dp0)) else max(dp_val, 25.0)
            dp_lim = dp_base * self.cfg.dp_max_rel if current.ready else None
            dp_max = max(50.0, (dp_lim or dp_base * 1.5) * 1.25, dp_val * 1.15)
            dp_sub = f"Maks {fmt(dp_lim, ' kPa', 1)}" if dp_lim else f"Target <= {round(self.cfg.dp_max_rel * 100)}% ΔP₀"
            self.gauge_dp.set_reading(dp_val, 0.0, dp_max, threshold=dp_lim, subtitle=dp_sub, decimals=2)
        else:
            self.gauge_flow.set_reading(None, 0, 7, subtitle="Pompa OFF")
            self.gauge_dp.set_reading(None, 0, 60, subtitle="Pompa OFF")

        load_pct = load * 100.0 if load is not None else None
        self.gauge_load.set_reading(
            load_pct, 0.0, 100.0, threshold=80.0,
            subtitle="Target < 80%", decimals=0,
        )

        self.hydraulic.set_state(
            p1=current.p1_kpa if len(active) else None,
            p2=current.p2_kpa if len(active) else None,
            dp=current.dp_kpa if len(active) else None,
            q=current.q_lpm if len(active) else None,
            pump_on=bool(last.pump_on),
            status=status,
            tone=tone,
            load=load,
            cartridge=cartridge_id,
        )
        pump_state = "ON" if last.pump_on else "OFF"
        live_sfx = f" · Paket sesi: {self.live_packet_count}" if self.live_packet_count else ""
        self.monitor_note.setText(
            f"Terakhir {fmt_wib_short(last.timestamp)} · Pompa {pump_state} · Kualitas {last.quality}{live_sfx}"
        )

        volume = data.volume_l
        dp_active = data.dp_kpa.where(data.pump_on)
        q_active = data.q_lpm.where(data.pump_on)
        dp_ref = (
            (f"Batas ΔP {fmt(current.dp0 * self.cfg.dp_max_rel, ' kPa', 1)}",
             float(current.dp0 * self.cfg.dp_max_rel), t["warning_text"])
            if current.ready and math.isfinite(float(current.dp0)) else None
        )
        q_ref = (
            (f"Batas Q {fmt(current.q0 * self.cfg.q_min_rel, ' L/min', 2)}",
             float(current.q0 * self.cfg.q_min_rel), t["warning_text"])
            if current.ready and math.isfinite(float(current.q0)) else None
        )
        self.pressure.set_series(
            volume, [("ΔP", dp_active, t["series_primary"])], ref_line=dp_ref, note="Hanya saat pompa ON"
        )
        self.flow.set_series(
            volume, [("Debit Q", q_active, t["series_secondary"])], ref_line=q_ref, note="Hanya saat pompa ON"
        )
        ruv_series = [
            ("Random Forest", data.rf_ruv, t["series_primary"]),
            ("Tren linear", data.trend_ruv, t["warning_text"]),
        ]
        if data.actual_ruv.notna().any():
            ruv_series.append(("Aktual retrospektif", data.actual_ruv, t["series_ref"]))
        self.ruv.set_series(volume, ruv_series)

        daily = data.groupby("day").volume_inc_l.sum()
        self.daily.set_series(
            np.arange(1, len(daily) + 1),
            [("Volume", daily.values, t["series_secondary"])],
            xlabel="Tanggal (WIB)",
            x_labels=[fmt_day_short(d) for d in daily.index],
            note=f"Total {fmt(daily.sum(), ' L', 1)}",
        )

        # Latest real packet log table for selected cartridge
        recent = data.tail(10).iloc[::-1].copy()
        pkt_df = pd.DataFrame({
            "Waktu": recent["timestamp"].apply(fmt_wib_hms),
            "Pompa": np.where(recent["pump_on"], "ON", "OFF"),
            "ΔP": recent["dp_kpa"].round(2),
            "Q": recent["q_lpm"].round(2),
            "Status": recent["quality"],
        })
        populate(self.packet_table, pkt_df, decimals=2)
        for row_idx in range(self.packet_table.rowCount()):
            pump_item = self.packet_table.item(row_idx, 1)
            if pump_item is not None:
                pump_item.setForeground(QColor(t["series_primary"] if pump_item.text() == "ON" else t["muted"]))
            status_item = self.packet_table.item(row_idx, 4)
            if status_item is not None:
                val = status_item.text().strip()
                if val == "OK":
                    status_item.setForeground(QColor(t["normal_text"]))
                elif val == "OFF":
                    status_item.setForeground(QColor(t["muted"]))
                else:
                    status_item.setForeground(QColor(t["danger_text"]))

    def set_decision(self, text, tone, ruv_text, safety_text=""):
        self.decision.setProperty("state", tone)
        self.decision_bar.setProperty("state", tone)
        self.status_value.setProperty("state", tone)
        self.status_value.setText(text)
        self.ruv_value.setText(ruv_text)
        self.safety_note.setText(safety_text)
        for widget in (self.decision, self.decision_bar, self.status_value):
            widget.style().unpolish(widget)
            widget.style().polish(widget)

    def render_model(self):
        t = theme_tokens()
        result = self.result
        self.model_message.setText(result["message"])
        scores = result["scores"]
        for key, lbl in self.model_kpis.items():
            if not scores or key not in scores:
                lbl.setText("-")
            elif key == "n":
                lbl.setText(fmt_id_number(scores[key], 0))
            elif key == "R²":
                lbl.setText(fmt(scores[key], "", 3))
            else:
                lbl.setText(fmt(scores[key], " L", 2))

        meta_line1 = "Latih: " + (", ".join(result["train_ids"]) or "-") + "   |   Uji: " + (", ".join(result["test_ids"]) or "-")
        if result["comparison"]:
            comp = " · ".join(f"{key} MAE {fmt(value['MAE (L)'], ' L')}" for key, value in result["comparison"].items())
            self.scores.setText(meta_line1 + "\nPembanding: " + comp)
        else:
            self.scores.setText(meta_line1)
        if result.get("cv"):
            cv, versus = result["cv"], result["cv_comparison"]
            text = f"\nValidasi silang per cartridge: MAE {fmt(cv['MAE (L)'], ' L')} · R² {fmt(cv['R²'], '', 2)}"
            if versus:
                rf_mae, tr_mae = versus["Random Forest"]["MAE (L)"], versus["Tren linear"]["MAE (L)"]
                text += f" · tren linear {fmt(tr_mae, ' L')}"
                if rf_mae >= tr_mae:
                    text += "\nPerhatian: Random Forest belum lebih baik daripada tren linear pada data ini. Tambah siklus latih."
            self.scores.setText(self.scores.text() + text)

        summary = self.summary_df[["cartridge_id", "closed", "volume_l", "limit_l", "eligible", "reason"]].copy()
        summary.columns = ["Cartridge", "Siklus", "Volume (L)", "Batas (L)", "Kelayakan", "Alasan"]
        populate(
            self.summary,
            summary,
            bool_map={"Siklus": ("Ditutup", "Aktif"), "Kelayakan": ("Layak", "Belum")},
        )
        for row_idx in range(self.summary.rowCount()):
            el_item = self.summary.item(row_idx, 4)
            if el_item is not None:
                el_item.setForeground(QColor(t["normal_text"] if el_item.text() == "Layak" else t["warning_text"]))
        prediction = result["prediction"]
        if len(prediction):
            self.validation.set_series(
                np.arange(len(prediction)),
                [
                    ("Random Forest", prediction.rf_ruv, t["series_primary"]),
                    ("Tren linear", prediction.trend_ruv, t["warning_text"]),
                    ("Aktual", prediction.actual_ruv, t["series_ref"]),
                ],
                xlabel="Urutan sampel uji",
            )
        else:
            self.validation.set_state("Belum ada cartridge uji yang layak")

        model = result["model"]
        if model is not None:
            pairs = sorted(zip(LABELS, model.feature_importances_), key=lambda item: item[1], reverse=True)
            self.importance_chart.set_items(pairs)
        else:
            self.importance_chart.set_items([])

    def apply_config(self):
        self.cfg = replace(
            self.cfg, baseline_n=self.baseline.value(), q_min_rel=self.qsp.value() / 100,
            dp_max_rel=self.psp.value() / 100, gap_s=self.gap.value(), test_pct=self.test.value(),
            source=self.src.currentText(), baseline_min=self.base_min.value(),
            smooth_min=self.smooth.value(), confirm_n=self.confirm.value(),
        )
        self.store.save_config(self.cfg)
        self.cache = None
        self.mismatch_banner.setVisible(False)
        self.refresh(True)
        self.notify("Konfigurasi analisis diterapkan")

    def transport_changed(self):
        if self.new_transport.currentData() == "SERIAL":
            self.refresh_ports()
            self.new_address.setEnabled(True)
            self.new_baud.setEnabled(True)
        else:
            self.new_address.clear()
            self.new_address.addItem("LAN / Wi-Fi")
            self.new_baud.setEnabled(False)

    def refresh_ports(self):
        ports = enumerate_serial_ports()
        ordered = sorted(ports, key=lambda p: (not p["is_usb_mcu"], p["device"]))
        if hasattr(self, "new_address"):
            self.new_address.clear()
            for p in ordered:
                tag = f"USB {p['mcu_type']}" if p["is_usb_mcu"] else "non-USB"
                self.new_address.addItem(f"{p['device']} | {p['description']} [{tag}]", p["device"])
            if not ordered and self.new_address.lineEdit() is not None:
                self.new_address.lineEdit().setPlaceholderText("contoh: COM3")
        usb_cnt = sum(1 for p in ports if p["is_usb_mcu"])
        self.notify(f"{usb_cnt} port USB mikrokontroler ditemukan ({len(ports)} total port serial)")

    def register_device(self):
        transport = self.new_transport.currentData()
        address = self.new_address.currentData() if transport == "SERIAL" else self.new_address.currentText()
        address = address or self.new_address.currentText()
        self.store.register_device(
            self.new_device_id.text(), self.new_device_name.text(), self.new_mcu.currentText(),
            transport, address, self.new_baud.value(), self.new_interval.value(),
        )
        self.new_device_id.clear()
        self.new_device_name.clear()
        self.device_cache = None
        self.refresh_devices(True)
        self.notify("Perangkat terdaftar. Salin token sebelum mengatur firmware")

    def load_device(self, *args):
        if not hasattr(self, "devices") or self.devices.empty:
            self.device_status.setText("Belum ada perangkat terdaftar.")
            self.device_token.clear()
            self.device_enabled.blockSignals(True)
            self.device_enabled.setChecked(False)
            self.device_enabled.setEnabled(False)
            self.device_enabled.blockSignals(False)
            return
        self.device_enabled.setEnabled(True)
        device_id = self.device_combo.currentText()
        rows = self.devices[self.devices.device_id.eq(device_id)]
        if rows.empty:
            return
        row = rows.iloc[0]
        self.device_enabled.blockSignals(True)
        self.device_enabled.setChecked(bool(row.enabled))
        self.device_enabled.blockSignals(False)
        seen = fmt_wib_short(row.last_seen_at) if pd.notna(row.last_seen_at) else "belum menerima data"
        error = str(row.last_error) if pd.notna(row.last_error) and row.last_error else "normal"
        self.device_status.setText(f"{row.transport} · {row.address} · Terakhir: {seen} · Error: {error}")
        self.device_token.setText(self.store.device_token(device_id))
        for key, widget in self.calibration.items():
            widget.blockSignals(True)
            widget.setValue(float(row[key]))
            widget.blockSignals(False)

    def toggle_device(self, enabled):
        device_id = self.device_combo.currentText()
        if device_id:
            self.store.set_device_enabled(device_id, enabled)
            self.device_cache = None
            self.refresh_devices(True)
            if self.auto_serial.running:
                self.auto_serial.scan_once()

    def save_calibration(self):
        device_id = self.device_combo.currentText()
        if not device_id:
            raise ValueError("Pilih perangkat terlebih dahulu.")
        self.store.save_calibration(device_id, {key: widget.value() for key, widget in self.calibration.items()})
        self.device_cache = None
        self.refresh_devices(True)
        self.notify("Kalibrasi perangkat disimpan")

    def delete_device(self):
        device_id = self.device_combo.currentText()
        if not device_id:
            raise ValueError("Pilih perangkat terlebih dahulu.")
        if self.serial.running and self.serial.device_id == device_id:
            raise ValueError("Putuskan receiver serial sebelum menghapus perangkat.")
        if QMessageBox.question(
            self, "Hapus perangkat", f"Hapus registrasi {device_id}? Rekaman sensor tetap tersimpan."
        ) == QMessageBox.StandardButton.Yes:
            self.store.delete_device(device_id)
            self.device_cache = None
            self.refresh_devices(True)

    def copy_device_token(self):
        if not self.device_token.text():
            QMessageBox.warning(self, "FILCAST", "Pilih perangkat terlebih dahulu.")
            return
        self.copy_text(self.device_token.text())
        self.notify("Token perangkat disalin")

    def copy_text(self, text):
        QApplication.clipboard().setText(text)
        self.notify("Teks disalin ke papan klip")

    def register(self):
        self.store.register(self.new_id.text(), self.new_source.currentText())
        self.new_id.clear()
        self.cache = None
        self.refresh(True)
        self.notify("Cartridge terdaftar")

    def close_cycle(self):
        cartridge_id = self.registry_combo.currentText()
        if cartridge_id and QMessageBox.question(
            self, "Tutup siklus", f"Tutup {cartridge_id}? Lakukan hanya saat cartridge benar-benar diganti."
        ) == QMessageBox.StandardButton.Yes:
            self.store.close(cartridge_id)
            self.cache = None
            self.refresh(True)

    def reopen_cycle(self):
        cartridge_id = self.registry_combo.currentText()
        if cartridge_id and QMessageBox.question(
            self, "Buka kembali", f"Buka kembali {cartridge_id}?"
        ) == QMessageBox.StandardButton.Yes:
            self.store.reopen(cartridge_id)
            self.cache = None
            self.refresh(True)

    def manual(self):
        if not self.session.text().strip():
            raise ValueError("ID sesi wajib diisi.")
        self.store.append({
            "cartridge_id": self.record_combo.currentText(),
            "session_id": self.session.text(),
            "pump_on": self.pump.isChecked(),
            "p1_kpa": self.p1.value(),
            "p2_kpa": self.p2.value(),
            "q_lpm": self.q.value(),
        }, allow_now=True)
        self.cache = None
        self.refresh(True)
        self.notify("Rekaman manual tersimpan")

    def start_rx(self):
        if self.server:
            raise ValueError("Receiver HTTP sudah berjalan.")
        host = self.rx_host.currentData()
        if host == "0.0.0.0" and QMessageBox.question(
            self, "Jaringan LAN", "HTTP belum terenkripsi. Aktifkan hanya pada jaringan pribadi tepercaya?"
        ) != QMessageBox.StandardButton.Yes:
            return
        handler = make_handler(
            self.store,
            on_record=lambda status, dev_id, rec: self.http_events.record.emit(status, dev_id, rec),
        )
        self.server = ThreadingHTTPServer((host, self.port.value()), handler)
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        if host == "0.0.0.0":
            try:
                ips = [ip for ip in socket.gethostbyname_ex(socket.gethostname())[2] if not ip.startswith("127.")]
                if not ips:
                    ips = ["127.0.0.1"]
            except OSError:
                ips = ["IP_LAPTOP"]
        else:
            ips = [host]
        self.rx_state.setText("Aktif: " + ", ".join(f"http://{ip}:{self.server.server_port}/api/v1/records" for ip in ips))
        self.rx_start.setEnabled(False)
        self.rx_stop.setEnabled(True)
        self.rx_host.setEnabled(False)
        self.port.setEnabled(False)
        self.update_connection_info()

    def stop_rx(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.server = None
        if hasattr(self, "rx_state"):
            self.rx_state.setText("Receiver HTTP berhenti")
            self.rx_start.setEnabled(True)
            self.rx_stop.setEnabled(False)
            self.rx_host.setEnabled(True)
            self.port.setEnabled(True)
        self.update_connection_info()

    def demo_http(self):
        if not self.server:
            raise ValueError("Mulai receiver HTTP terlebih dahulu.")
        from urllib.request import Request, urlopen
        cartridge_id, device_id = "SIM-HTTP-DEMO", "FILCAST-DEMO-HTTP"
        registry = self.store.snapshot()[1]
        if cartridge_id not in registry.cartridge_id.values:
            self.store.register(cartridge_id, "SIMULASI")
        else:
            row = registry.loc[registry.cartridge_id.eq(cartridge_id)].iloc[0]
            if row.source != "SIMULASI":
                raise ValueError("ID demo telah dipakai oleh data pengguna.")
            if pd.notna(row.closed_at):
                raise ValueError("SIM-HTTP-DEMO sudah ditutup. Buka kembali pada registry sebelum uji demo.")
        devices = self.store.list_devices()
        if device_id not in devices.device_id.values:
            self.store.register_device(device_id, "Perangkat demo HTTP", "ESP32", "HTTP", "LAN", 115200, 2000)
        else:
            self.store.set_device_enabled(device_id, True)
        record = {
            "cartridge_id": cartridge_id, "session_id": "HTTP-DEMO", "timestamp": utc(),
            "pump_on": True, "p1_kpa": 37, "p2_kpa": 12, "q_lpm": 5.2,
        }
        request = Request(
            f"http://127.0.0.1:{self.server.server_port}/api/v1/records",
            data=json.dumps(record).encode(),
            headers={
                "Authorization": "Bearer " + self.store.device_token(device_id),
                "X-FILCAST-Device-ID": device_id,
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urlopen(request, timeout=5) as response:
            status = response.status
        self.cache = self.device_cache = None
        self.refresh(True)
        QMessageBox.information(self, "Uji HTTP", f"HTTP {status}: satu rekaman simulasi tersimpan.")

    def start_serial(self):
        device_id = self.serial_device_combo.currentText()
        if not device_id:
            raise ValueError("Daftarkan dan aktifkan perangkat USB serial terlebih dahulu.")
        row = self.devices[self.devices.device_id.eq(device_id)].iloc[0]
        if self.auto_serial.running:
            self.auto_usb_chk.blockSignals(True)
            self.auto_usb_chk.setChecked(False)
            self.auto_usb_chk.blockSignals(False)
            self.store.save_auto_usb(False)
            self.auto_serial.stop()
        self.serial.start(device_id, row.address, int(row.baud_rate))
        self.serial_start.setEnabled(False)
        self.serial_stop.setEnabled(True)
        self.update_connection_info()

    def stop_serial(self):
        self.serial.stop()
        if hasattr(self, "serial_start"):
            self.serial_start.setEnabled(True)
            self.serial_stop.setEnabled(False)
        self.update_connection_info()

    def _start_auto_usb_initial(self):
        self.sync_auto_usb_config()
        if self.auto_usb_chk.isChecked():
            self.auto_serial.start()
            self.update_connection_info()

    def toggle_auto_usb(self, enabled):
        self.store.save_auto_usb(enabled)
        if enabled:
            if self.serial.running:
                self.stop_serial()
            self.sync_auto_usb_config()
            self.auto_serial.start()
        else:
            self.auto_serial.stop()
        self.update_connection_info()

    def sync_auto_usb_config(self, *args):
        if not hasattr(self, "usb_target_combo"):
            return
        target = self.usb_target_combo.currentText()
        fallback = None if not target or target.startswith("Otomatis") else target
        baud = self.usb_baud_combo.currentData() or 115200
        self.auto_serial.configure(default_baud=baud, fallback_cartridge=fallback)

    def scan_usb_now(self):
        self.refresh_ports()
        self.sync_auto_usb_config()
        self.auto_serial.scan_once()
        self.update_connection_info()

    def on_auto_serial_state(self, message):
        if hasattr(self, "serial_state"):
            self.serial_state.setText(message)
        self.update_connection_info()

    def on_auto_serial_record(self, status, device_id, rec, raw_line):
        if hasattr(self, "serial_last_line"):
            preview = raw_line if len(raw_line) <= 95 else raw_line[:92] + "..."
            self.serial_last_line.setText(f"Terakhir ({device_id}): {preview}")
        self._handle_incoming_packet("USB", status, device_id, rec)

    def on_auto_serial_error(self, port_name, message):
        if hasattr(self, "serial_last_line"):
            self.serial_last_line.setText(f"Peringatan {port_name}: {message}")
        self.notify(f"USB {port_name}: {message}", True)
        self.device_cache = None

    def on_ports_changed(self, ports):
        self.update_connection_info()

    def on_serial_state(self, message):
        self.serial_state.setText(message)
        self.update_connection_info()

    def on_serial_record(self, status, timestamp):
        self.serial_state.setText(f"Rekaman {status}: {fmt_wib_short(timestamp)}")
        self._handle_incoming_packet("USB", status, self.serial.device_id, {"timestamp": timestamp})

    def on_serial_error(self, message):
        self.serial_state.setText("Error serial: " + message)
        self.notify("Error serial: " + message, True)
        self.device_cache = None

    def update_connection_info(self):
        active = []
        if self.server:
            active.append(f"HTTP :{self.server.server_port}")
        if self.serial.running:
            active.append(f"USB ({self.serial.device_id})")
        auto_ports = self.auto_serial.active_ports
        if auto_ports:
            active.append("USB " + ", ".join(sorted(auto_ports.keys())))
        is_live = bool(active)
        if is_live:
            footer_txt = " · ".join(active)
            pill_txt = "Live · " + " · ".join(active)
        elif self.auto_serial.running:
            footer_txt = "Auto-USB siap (menunggu perangkat)"
            pill_txt = "Menunggu USB"
        else:
            footer_txt = "Receiver tidak aktif"
            pill_txt = "Receiver offline"
        self.connection_info.setText(footer_txt)
        self.live_pill.setText(pill_txt)
        self.live_pill.setProperty("active", "true" if is_live else "false")
        self.live_pill.style().unpolish(self.live_pill)
        self.live_pill.style().polish(self.live_pill)

    def load_editor(self):
        cartridge_id = self.editor_combo.currentText()
        if not cartridge_id:
            raise ValueError("Pilih cartridge.")
        self.editor_id = cartridge_id
        raw, self.revision = self.store.editor_snapshot(cartridge_id)
        populate(
            self.editor,
            raw[EDIT],
            ["ID sesi", "Timestamp (UTC ISO)", "Pompa aktif", "P1 (kPa)", "P2 (kPa)", "Debit (L/min)"],
            raw_numbers=True,
        )
        self.editor_stack.setCurrentIndex(1)
        self.editor_note.setText(f"{cartridge_id}: {len(raw)} baris. Pakai titik desimal dan simpan untuk menerapkan.")

    def add_row(self):
        if not self.editor_id:
            raise ValueError("Muat editor terlebih dahulu.")
        row = self.editor.rowCount()
        self.editor.insertRow(row)
        for column, value in enumerate(["", utc(), "false", "0", "0", "0"]):
            self.editor.setItem(row, column, QTableWidgetItem(value))

    def del_row(self):
        rows = sorted({item.row() for item in self.editor.selectedIndexes()}, reverse=True)
        if not rows:
            raise ValueError("Pilih minimal satu baris.")
        if QMessageBox.question(self, "Hapus baris", f"Hapus {len(rows)} baris terpilih?") != QMessageBox.StandardButton.Yes:
            return
        for row in rows:
            self.editor.removeRow(row)

    def save_editor(self):
        if not self.editor_id:
            raise ValueError("Muat editor terlebih dahulu.")
        rows = []
        for row_index in range(self.editor.rowCount()):
            row = {
                key: self.editor.item(row_index, column).text().strip() if self.editor.item(row_index, column) else ""
                for column, key in enumerate(EDIT)
            }
            row["cartridge_id"] = self.editor_id
            rows.append(row)
        self.store.replace_records(self.editor_id, pd.DataFrame(rows, columns=RAW), self.revision)
        self.load_editor()
        self.cache = None
        self.refresh(True)
        self.notify("Perubahan dataset tersimpan")

    def import_csv(self):
        path, _ = QFileDialog.getOpenFileName(self, "Impor CSV", "", "CSV (*.csv)")
        if path:
            count = self.store.import_csv(pd.read_csv(path, dtype={"cartridge_id": str, "session_id": str}), self.cfg.source)
            self.cache = None
            self.refresh(True)
            QMessageBox.information(self, "Impor", f"{count} rekaman tersimpan.")

    def write_csv(self, frame, name):
        path, _ = QFileDialog.getSaveFileName(self, "Ekspor CSV", name, "CSV (*.csv)")
        if path:
            frame.to_csv(path, index=False, encoding="utf-8-sig")
            self.notify("CSV diekspor ke " + path)

    def export_csv(self):
        self.write_csv(self.raw.merge(self.reg[["cartridge_id", "source"]], on="cartridge_id"), "FILCAST_records.csv")

    def export_registry(self):
        self.write_csv(self.reg, "FILCAST_cartridges.csv")

    def export_test(self):
        self.write_csv(self.result["prediction"], "FILCAST_validasi.csv")

    def new_sim(self):
        cartridge_id, accepted = QInputDialog.getText(
            self, "Simulasi baru", "ID cartridge sintetis", text="SIM-" + datetime.now().strftime("%m%d-%H%M%S")
        )
        if not accepted:
            return
        concentration, accepted = QInputDialog.getDouble(self, "Simulator", "Konsentrasi partikel (mg/L)", 300, 0, 5000, 1)
        if not accepted:
            return
        days, accepted = QInputDialog.getInt(self, "Simulator", "Jumlah hari operasi (35 menit per hari)", 8, 1, 30)
        if not accepted:
            return
        closed = QMessageBox.question(self, "Simulasi", "Tutup siklus setelah simulasi selesai?") == QMessageBox.StandardButton.Yes
        self.store.add_sim(cartridge_id, simulate_cartridge(cartridge_id, concentration=concentration, days=days), closed)
        self.cache = None
        self.refresh(True)

    def delete_sim(self):
        if QMessageBox.question(
            self, "Hapus simulasi", "Hapus semua cartridge dan rekaman SIMULASI? Data PENGGUNA tidak terpengaruh."
        ) == QMessageBox.StandardButton.Yes:
            self.store.delete_sim()
            self.cache = None
            self.refresh(True)

    def backup(self):
        path, _ = QFileDialog.getSaveFileName(self, "Backup database", "FILCAST_backup.sqlite3", "SQLite (*.sqlite3)")
        if path:
            if Path(path).resolve() == DB.resolve():
                raise ValueError("Pilih lokasi backup yang berbeda.")
            with self.store.connection() as source, sqlite3.connect(path) as destination:
                source.backup(destination)
            self.notify("Backup database selesai")

    def restore_db(self):
        path, _ = QFileDialog.getOpenFileName(self, "Pulihkan database", "", "SQLite (*.sqlite3)")
        if not path:
            return
        if Path(path).resolve() == DB.resolve():
            raise ValueError("Database tersebut sedang aktif.")
        with sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True) as source:
            if source.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("Database rusak.")
            for table_name in ("state", "cartridges", "records"):
                source.execute("SELECT * FROM " + table_name + " LIMIT 1")
            if QMessageBox.question(
                self, "Pulihkan database", "Data aktif akan diganti setelah backup otomatis dibuat. Lanjut?"
            ) != QMessageBox.StandardButton.Yes:
                return
            self.stop_rx()
            self.stop_serial()
            backup_path = DATA / ("before_restore_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".sqlite3")
            with sqlite3.connect(DB) as old, sqlite3.connect(backup_path) as destination:
                old.backup(destination)
            with sqlite3.connect(DB) as destination:
                source.backup(destination)
        self.store = Store(DB)
        self.serial.store = self.store
        self.cfg = self.store.get_config()
        self.apply_theme(self.store.get_theme(), save=False)
        self.src.setCurrentText(self.cfg.source)
        self.baseline.setValue(self.cfg.baseline_n)
        self.qsp.setValue(round(self.cfg.q_min_rel * 100))
        self.psp.setValue(round(self.cfg.dp_max_rel * 100))
        self.gap.setValue(self.cfg.gap_s)
        self.test.setValue(self.cfg.test_pct)
        self.base_min.setValue(self.cfg.baseline_min)
        self.smooth.setValue(self.cfg.smooth_min)
        self.confirm.setValue(self.cfg.confirm_n)
        self.editor_id = None
        self.editor.clear()
        self.editor_stack.setCurrentIndex(0)
        self.cache = self.device_cache = None
        self.refresh(True)
        self.notify("Database dipulihkan. Backup lama tersimpan di " + str(backup_path))

    def closeEvent(self, event):
        self.timer.stop()
        self._notify_timer.stop()
        self._live_refresh_timer.stop()
        self.stop_rx()
        self.stop_serial()
        self.auto_serial.stop()
        event.accept()


def _force_show_windows(window):
    """Override STARTF_USESHOWWINDOW=SW_HIDE passed by FILCAST.exe launcher so GUI appears visibly."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        user32 = ctypes.windll.user32
        hwnd = int(window.winId())
        user32.ShowWindow(hwnd, 5)
        user32.ShowWindow(hwnd, 1)
        user32.SetForegroundWindow(hwnd)
    except Exception:
        pass


def main():
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("FILCAST.Desktop.Instrumentasi.4")
        except Exception:
            pass
    app = QApplication(sys.argv)
    app.setApplicationName("FILCAST Desktop")
    app.setApplicationVersion("4.0")
    app.setOrganizationName("FILCAST")
    icon_file = Path(__file__).resolve().parent / "assets" / "filcast.ico"
    if not icon_file.exists():
        icon_file = Path(__file__).resolve().parent / "assets" / "filcast_256.png"
    app_icon = QIcon(str(icon_file)) if icon_file.exists() else QIcon()
    if not app_icon.isNull():
        app.setWindowIcon(app_icon)
    app.setStyle(InstrumentStyle("Fusion"))
    app.setPalette(build_palette("dark"))
    app.setStyleSheet(build_stylesheet("dark"))
    window = Main()
    if not app_icon.isNull():
        window.setWindowIcon(app_icon)
    window.show()
    _force_show_windows(window)
    window.raise_()
    window.activateWindow()
    QTimer.singleShot(50, lambda: (_force_show_windows(window), window.raise_(), window.activateWindow()))
    return app.exec()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        traceback.print_exc()
        raise
