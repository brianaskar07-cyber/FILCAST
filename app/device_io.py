"""Automatic USB microcontroller discovery, multi-format parsing, and serial acquisition."""
from __future__ import annotations

import json
import re
import threading
import time
from datetime import datetime, timezone

from PySide6.QtCore import QObject, Signal

from filcast_core import Conflict

try:
    import serial
    from serial.tools import list_ports
except ImportError:
    serial = None
    list_ports = None

USB_MCU_VIDS = {
    0x303A: "ESP32 (USB-JTAG/CDC)",
    0x10C4: "ESP32 / CP210x",
    0x1A86: "MCU / CH340",
    0x0403: "MCU / FTDI",
    0x2341: "Arduino",
    0x2A03: "Arduino",
    0x0483: "STM32",
    0x2E8A: "RP2040 / Pico",
    0x16C0: "Teensy",
}

_KV_RE = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\s*[:=]\s*([-+]?\d+(?:\.\d+)?|true|false|on|off)", re.IGNORECASE)


def is_usb_mcu_port(port):
    """Return True for USB-attached microcontrollers/UART bridges, ignoring Bluetooth/virtual COMs."""
    hwid = str(getattr(port, "hwid", "") or "").upper()
    desc = str(getattr(port, "description", "") or "").upper()
    if "BTHENUM" in hwid or "BLUETOOTH" in desc or "BTHMODEM" in hwid:
        return False
    vid = getattr(port, "vid", None)
    pid = getattr(port, "pid", None)
    return vid is not None and pid is not None and "USB" in hwid


def infer_mcu_type(port):
    vid = getattr(port, "vid", None)
    if vid in USB_MCU_VIDS:
        return USB_MCU_VIDS[vid]
    desc = str(getattr(port, "description", "") or "").upper()
    for key, label in (("ESP32", "ESP32"), ("ARDUINO", "Arduino"), ("STM32", "STM32"), ("CP210", "ESP32 / CP210x"), ("CH340", "MCU / CH340"), ("FTDI", "MCU / FTDI")):
        if key in desc:
            return label
    return "USB MCU"


def enumerate_serial_ports():
    """Return rich port descriptors: device, description, is_usb_mcu, mcu_guess, hwid."""
    if list_ports is None:
        return []
    result = []
    for port in list_ports.comports():
        result.append({
            "device": port.device,
            "description": port.description or port.device,
            "is_usb_mcu": is_usb_mcu_port(port),
            "mcu_type": infer_mcu_type(port),
            "hwid": getattr(port, "hwid", "") or "",
        })
    return result


def available_serial_ports(usb_only=False):
    ports = enumerate_serial_ports()
    if usb_only:
        ports = [p for p in ports if p["is_usb_mcu"]]
    return [(p["device"], p["description"]) for p in ports]


def _normalize_payload(data):
    out = dict(data)
    # Support common shorthand keys from microcontroller sketches
    if "p1_kpa" not in out and "p1_raw" not in out:
        if "p1" in out:
            out["p1_kpa"] = out.pop("p1")
        elif "dp" in out or "dp_kpa" in out:
            dp_val = out.pop("dp", out.pop("dp_kpa", None))
            if dp_val is not None:
                out["p1_kpa"] = dp_val
                out.setdefault("p2_kpa", 0.0)
    if "p2_kpa" not in out and "p2_raw" not in out:
        if "p2" in out:
            out["p2_kpa"] = out.pop("p2")
    if "q_lpm" not in out and "q_raw" not in out:
        for alias in ("q", "flow", "debit", "flow_lpm"):
            if alias in out:
                out["q_lpm"] = out.pop(alias)
                break
    if "pump_on" not in out:
        for alias in ("pump", "pompa", "status"):
            if alias in out:
                out["pump_on"] = out.pop(alias)
                break
        else:
            # Infer pump state cleanly if omitted by simple sketches
            q_val = out.get("q_lpm", out.get("q_raw", 0))
            try:
                out["pump_on"] = float(q_val) > 0.01
            except (TypeError, ValueError):
                out["pump_on"] = True
    return out


def parse_serial_line(raw_line):
    """Parse JSON, key=value, or numeric CSV telemetry line; return None for non-telemetry boot/log lines."""
    text = str(raw_line).strip()
    if not text:
        return None
    if text.startswith("{"):
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Format JSON serial tidak valid: {exc}") from exc
        if not isinstance(data, dict):
            raise ValueError("Payload serial JSON harus berupa objek.")
        return _normalize_payload(data)

    # Check key=value telemetry format (e.g. P1=37.2,P2=12.0,Q=5.1,PUMP=1)
    pairs = _KV_RE.findall(text)
    if len(pairs) >= 3:
        kv = {}
        for k, v in pairs:
            kl = k.lower()
            vl = v.lower()
            if vl in ("true", "on"):
                kv[kl] = True
            elif vl in ("false", "off"):
                kv[kl] = False
            else:
                try:
                    kv[kl] = float(v)
                except ValueError:
                    kv[kl] = v
        normalized = _normalize_payload(kv)
        has_hydraulics = ("q_lpm" in normalized or "q_raw" in normalized) and (
            ("p1_kpa" in normalized and "p2_kpa" in normalized) or ("p1_raw" in normalized and "p2_raw" in normalized)
        )
        if has_hydraulics:
            return normalized

    # Check pure numeric CSV format: p1,p2,q[,pump_on]
    parts = [p.strip() for p in text.split(",")]
    if len(parts) in (3, 4):
        try:
            p1, p2, q = float(parts[0]), float(parts[1]), float(parts[2])
            pump = parts[3] if len(parts) == 4 else (q > 0.01)
            return _normalize_payload({"p1_kpa": p1, "p2_kpa": p2, "q_lpm": q, "pump_on": pump})
        except ValueError:
            pass

    # Ignore normal microcontroller boot/log text lines safely
    return None


class SerialEvents(QObject):
    state = Signal(str)
    record = Signal(str, str)
    error = Signal(str)


class AutoSerialEvents(QObject):
    state = Signal(str)
    ports_changed = Signal(list)
    record = Signal(str, str, dict, str)
    error = Signal(str, str)


class SerialReceiver:
    """Single-port manual serial receiver (kept compatible with existing controls)."""

    def __init__(self, store):
        self.store = store
        self.events = SerialEvents()
        self._stop = threading.Event()
        self._thread = None
        self._port = None
        self.device_id = None

    @property
    def running(self):
        return bool(self._thread and self._thread.is_alive())

    def start(self, device_id, port, baud_rate):
        if serial is None:
            raise RuntimeError("Dukungan USB serial belum terpasang pada runtime.")
        if self.running:
            raise RuntimeError("Receiver serial sudah berjalan.")
        self.device_id = device_id
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._run, args=(device_id, port, int(baud_rate)), daemon=True
        )
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._port is not None:
            try:
                self._port.close()
            except Exception:
                pass
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2)
        self._thread = None
        self._port = None
        self.events.state.emit("Receiver serial berhenti")

    def _run(self, device_id, port, baud_rate):
        try:
            self._port = serial.Serial(port=port, baudrate=baud_rate, timeout=1)
            self.events.state.emit(f"Terhubung ke {port} pada {baud_rate:,} baud")
            while not self._stop.is_set():
                raw = self._port.readline()
                if not raw:
                    continue
                try:
                    line = raw.decode("utf-8", errors="strict").strip()
                    payload = parse_serial_line(line)
                    if payload is None:
                        continue
                    status, record = self.store.append_device_record(device_id, payload, allow_now=True)
                    self.events.record.emit(status, record["timestamp"])
                except Exception as exc:
                    self.store.mark_device_error(device_id, exc)
                    self.events.error.emit(str(exc))
        except Exception as exc:
            self.store.mark_device_error(device_id, exc)
            self.events.error.emit(str(exc))
        finally:
            if self._port is not None:
                try:
                    self._port.close()
                except Exception:
                    pass
            self._port = None
            self.events.state.emit("Receiver serial berhenti")


class _PortWorker:
    """Background reader thread for a single discovered or registered USB microcontroller port."""

    def __init__(self, manager, port_info, device_id, baud_rate, *, registered=False):
        self.manager = manager
        self.port_info = port_info
        self.port_name = port_info["device"]
        self.device_id = device_id
        self.baud_rate = int(baud_rate)
        self.registered = registered
        self.stop_event = threading.Event()
        self.serial_conn = None
        self.thread = threading.Thread(target=self._run, daemon=True)

    def start(self):
        self.thread.start()

    def stop(self):
        self.stop_event.set()
        if self.serial_conn is not None:
            try:
                self.serial_conn.close()
            except Exception:
                pass
        if self.thread.is_alive():
            self.thread.join(timeout=1.5)

    def is_alive(self):
        return self.thread.is_alive()

    def _run(self):
        decode_failures = 0
        try:
            self.serial_conn = self.manager.serial_factory(self.port_name, self.baud_rate, timeout=0.6)
            self.manager.on_worker_connected(self)
            while not self.stop_event.is_set():
                try:
                    raw = self.serial_conn.readline()
                except Exception as exc:
                    if not self.stop_event.is_set():
                        self.manager.on_worker_error(self, f"Koneksi {self.port_name} terputus: {exc}")
                    break
                if not raw:
                    continue
                try:
                    line = raw.decode("utf-8", errors="strict").strip()
                    decode_failures = 0
                except UnicodeDecodeError:
                    decode_failures += 1
                    if decode_failures >= 5 and not self.registered:
                        # Switch automatically between 115200 and 9600 if baud mismatches
                        alt_baud = 9600 if self.baud_rate == 115200 else 115200
                        try:
                            self.serial_conn.baudrate = alt_baud
                            self.baud_rate = alt_baud
                            decode_failures = 0
                            self.manager.on_worker_connected(self)
                        except Exception:
                            pass
                    continue
                try:
                    payload = parse_serial_line(line)
                    if payload is None:
                        continue
                    self.manager.ingest_payload(self, payload, line)
                except Exception as exc:
                    if self.registered:
                        self.manager.store.mark_device_error(self.device_id, exc)
                    self.manager.on_worker_error(self, str(exc))
        except Exception as exc:
            if not self.stop_event.is_set():
                self.manager.on_worker_error(self, str(exc))
        finally:
            if self.serial_conn is not None:
                try:
                    self.serial_conn.close()
                except Exception:
                    pass
                self.serial_conn = None
            self.manager.on_worker_closed(self)


class AutoSerialManager:
    """Plug-and-play supervisor that automatically discovers and reads any connected USB microcontroller."""

    def __init__(self, store, *, port_scanner=None, serial_factory=None, scan_interval_s=1.5):
        self.store = store
        self.events = AutoSerialEvents()
        self.port_scanner = port_scanner or enumerate_serial_ports
        self.serial_factory = serial_factory or (lambda port, baud, timeout=0.6: serial.Serial(port=port, baudrate=baud, timeout=timeout))
        self.scan_interval_s = scan_interval_s
        self.default_baud = 115200
        self.fallback_cartridge = None
        self.session_tag = "USB-" + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        self._lock = threading.Lock()
        self._workers = {}  # port_name -> _PortWorker
        self._failed_until = {}  # port_name -> monotonic timestamp backoff
        self._last_ports_snapshot = []
        self._stop = threading.Event()
        self._supervisor = None

    @property
    def running(self):
        return bool(self._supervisor and self._supervisor.is_alive())

    @property
    def active_ports(self):
        with self._lock:
            return {name: w.device_id for name, w in self._workers.items() if w.is_alive()}

    def configure(self, *, default_baud=None, fallback_cartridge=None):
        if default_baud is not None:
            self.default_baud = int(default_baud)
        self.fallback_cartridge = fallback_cartridge or None

    def start(self):
        if serial is None and self.serial_factory is None:
            raise RuntimeError("Dukungan USB serial belum terpasang pada runtime.")
        if self.running:
            return
        self._stop.clear()
        self._supervisor = threading.Thread(target=self._loop, daemon=True)
        self._supervisor.start()

    def stop(self):
        self._stop.set()
        if self._supervisor and self._supervisor.is_alive():
            self._supervisor.join(timeout=2)
        self._supervisor = None
        with self._lock:
            workers = list(self._workers.values())
            self._workers.clear()
        for w in workers:
            w.stop()
        self._emit_summary()

    def _loop(self):
        while not self._stop.is_set():
            try:
                self.scan_once()
            except Exception as exc:
                self.events.error.emit("USB", str(exc))
            self._stop.wait(self.scan_interval_s)

    def scan_once(self):
        """Scan host ports, prune disconnected workers, and auto-connect USB microcontrollers."""
        ports = self.port_scanner()
        by_name = {p["device"]: p for p in ports}

        # Load registered SERIAL devices from DB
        devices_df = self.store.list_devices()
        reg_by_addr = {}
        if not devices_df.empty:
            for row in devices_df[devices_df.transport.eq("SERIAL")].itertuples(index=False):
                reg_by_addr[str(row.address)] = row

        now = time.monotonic()
        with self._lock:
            # Stop workers whose port disappeared or whose registered device was disabled
            for port_name in list(self._workers.keys()):
                worker = self._workers[port_name]
                reg_row = reg_by_addr.get(port_name)
                disabled = reg_row is not None and not bool(reg_row.enabled)
                if port_name not in by_name or not worker.is_alive() or disabled:
                    worker.stop()
                    self._workers.pop(port_name, None)

            # Connect any newly available USB microcontroller (or enabled registered SERIAL device)
            for port_name, pinfo in by_name.items():
                if port_name in self._workers:
                    continue
                if self._failed_until.get(port_name, 0) > now:
                    continue
                reg_row = reg_by_addr.get(port_name)
                if reg_row is not None:
                    if not bool(reg_row.enabled):
                        continue
                    worker = _PortWorker(self, pinfo, str(reg_row.device_id), int(reg_row.baud_rate), registered=True)
                elif pinfo.get("is_usb_mcu"):
                    safe_id = "USB-" + re.sub(r"[^A-Za-z0-9_-]", "", port_name)
                    worker = _PortWorker(self, pinfo, safe_id, self.default_baud, registered=False)
                else:
                    continue
                self._workers[port_name] = worker
                worker.start()

            self._last_ports_snapshot = ports
        self._emit_summary()
        return ports

    def on_worker_connected(self, worker):
        self._emit_summary()

    def on_worker_closed(self, worker):
        self._emit_summary()

    def on_worker_error(self, worker, message):
        self._failed_until[worker.port_name] = time.monotonic() + 3.0
        self.events.error.emit(worker.port_name, message)
        self._emit_summary()

    def ingest_payload(self, worker, payload, raw_line):
        """Normalize device calibration, fallback cartridge/session, and write to Store."""
        data = dict(payload)
        target_dev_id = data.pop("device_id", None) or worker.device_id

        # Auto-register plug-and-play USB device on first valid packet so user can calibrate later
        devices_df = self.store.list_devices()
        exists = (not devices_df.empty) and (target_dev_id in devices_df.device_id.values)
        if not exists:
            try:
                self.store.register_device(
                    target_dev_id,
                    f"{worker.port_info.get('mcu_type', 'USB MCU')} ({worker.port_name})",
                    worker.port_info.get("mcu_type", "ESP32"),
                    "SERIAL",
                    worker.port_name,
                    worker.baud_rate,
                    1000,
                )
            except Conflict:
                pass
            worker.registered = True

        # Supply fallback cartridge & session if microcontroller sketch omits them
        if not data.get("cartridge_id"):
            cid = self.fallback_cartridge
            if not cid:
                _, reg = self.store.snapshot()
                open_user = reg[reg.source.eq("PENGGUNA") & reg.closed_at.isna()]
                if not open_user.empty:
                    cid = str(open_user.iloc[0].cartridge_id)
                else:
                    existing_ids = set(reg.cartridge_id.astype(str))
                    cid = "USB-LIVE"
                    suffix = 2
                    while cid in existing_ids:
                        cid = f"USB-LIVE-{suffix}"
                        suffix += 1
                    try:
                        self.store.register(cid, "PENGGUNA")
                    except Conflict:
                        pass
            data["cartridge_id"] = cid
        if not data.get("session_id"):
            data["session_id"] = self.session_tag

        status, rec = self.store.append_device_record(target_dev_id, data, allow_now=True)
        self.events.record.emit(status, target_dev_id, rec, raw_line)

    def _emit_summary(self):
        with self._lock:
            ports = list(self._last_ports_snapshot)
            active = {name: (w.device_id, w.baud_rate, w.port_info.get("mcu_type", "USB")) for name, w in self._workers.items() if w.is_alive()}

        enriched = []
        for p in ports:
            item = dict(p)
            item["connected"] = p["device"] in active
            if p["device"] in active:
                item["device_id"], item["baud_rate"], _ = active[p["device"]]
            enriched.append(item)
        self.events.ports_changed.emit(enriched)

        if active:
            desc = ", ".join(f"{p} ({info[0]} @ {info[1]})" for p, info in active.items())
            self.events.state.emit(f"Auto-USB terhubung: {desc}")
        else:
            ignored = sum(1 for p in ports if not p.get("is_usb_mcu"))
            usb_cnt = sum(1 for p in ports if p.get("is_usb_mcu"))
            if not self.running:
                self.events.state.emit("Auto-USB nonaktif")
            elif usb_cnt == 0 and ignored > 0:
                self.events.state.emit(f"Memindai USB mikrokontroler ({ignored} port Bluetooth/non-USB diabaikan)")
            elif usb_cnt == 0:
                self.events.state.emit("Menunggu mikrokontroler USB terpasang...")
            else:
                self.events.state.emit(f"{usb_cnt} port USB ditemukan, mencoba menghubungkan...")
