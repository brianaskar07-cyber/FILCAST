import json
import tempfile
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from device_io import AutoSerialManager, infer_mcu_type, is_usb_mcu_port, parse_serial_line
from filcast_core import Conflict, Store
from receiver import make_handler


class DeviceTests(unittest.TestCase):
    def test_registration_calibration_and_disable(self):
        with tempfile.TemporaryDirectory() as temp:
            store = Store(Path(temp) / "test.db")
            store.register("C-01", "PENGGUNA")
            token = store.register_device("DEV-01", "Unit utama", "ESP32", "HTTP", "LAN", 115200, 1000)
            self.assertTrue(store.authenticate_device("DEV-01", token))
            store.save_calibration("DEV-01", {
                "p1_scale": 2, "p1_offset": 1,
                "p2_scale": 3, "p2_offset": -1,
                "q_scale": .5, "q_offset": 0,
            })
            status, record = store.append_device_record("DEV-01", {
                "cartridge_id": "C-01", "session_id": "S-01", "pump_on": True,
                "p1_raw": 10, "p2_raw": 4, "q_raw": 8,
            })
            self.assertEqual(status, "created")
            self.assertEqual((record["p1_kpa"], record["p2_kpa"], record["q_lpm"]), (21, 11, 4))
            self.assertTrue(store.list_devices().last_seen_at.notna().all())
            store.set_device_enabled("DEV-01", False)
            self.assertFalse(store.authenticate_device("DEV-01", token))
            with self.assertRaises(Conflict):
                store.append_device_record("DEV-01", dict(record, timestamp=None), allow_now=True)

    def test_http_device_token_and_raw_payload(self):
        with tempfile.TemporaryDirectory() as temp:
            store = Store(Path(temp) / "test.db")
            store.register("C-02", "PENGGUNA")
            token = store.register_device("DEV-02", "Unit HTTP", "ESP32", "HTTP", "LAN", 115200, 1000)
            server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(store))
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            body = {
                "cartridge_id": "C-02", "session_id": "S-02", "pump_on": True,
                "p1_raw": 37, "p2_raw": 12, "q_raw": 5.2,
            }

            def post(auth):
                request = Request(
                    f"http://127.0.0.1:{server.server_port}/api/v1/records",
                    data=json.dumps(body).encode(), method="POST",
                    headers={"Authorization": "Bearer " + auth, "X-FILCAST-Device-ID": "DEV-02", "Content-Type": "application/json"},
                )
                try:
                    with urlopen(request, timeout=5) as response:
                        return response.status
                except HTTPError as error:
                    return error.code

            try:
                self.assertEqual(post("wrong"), 401)
                self.assertEqual(post(token), 201)
                records, _ = store.snapshot()
                self.assertEqual(len(records[records.cartridge_id == "C-02"]), 1)
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=5)

    def test_usb_mcu_detection_and_multi_format_parser(self):
        bt_port = SimpleNamespace(device="COM3", description="Standard Serial over Bluetooth link", hwid="BTHENUM\\{00001101}", vid=None, pid=None)
        esp_port = SimpleNamespace(device="COM9", description="Silicon Labs CP210x USB to UART Bridge", hwid="USB\\VID_10C4&PID_EA60\\0001", vid=0x10C4, pid=0xEA60)
        ard_port = SimpleNamespace(device="COM10", description="Arduino Uno", hwid="USB\\VID_2341&PID_0043\\854", vid=0x2341, pid=0x0043)
        self.assertFalse(is_usb_mcu_port(bt_port))
        self.assertTrue(is_usb_mcu_port(esp_port))
        self.assertEqual(infer_mcu_type(esp_port), "ESP32 / CP210x")
        self.assertEqual(infer_mcu_type(ard_port), "Arduino")

        # Boot log lines are skipped cleanly
        self.assertIsNone(parse_serial_line("rst:0x1 (POWERON_RESET),boot:0x13"))
        # Shorthand JSON, key-value, and CSV telemetry parse reliably
        j = parse_serial_line('{"p1":37.2,"p2":12.1,"q":5.1,"pump":true}')
        self.assertEqual((j["p1_kpa"], j["p2_kpa"], j["q_lpm"], j["pump_on"]), (37.2, 12.1, 5.1, True))
        kv = parse_serial_line("P1=38.0, P2=12.0, Q=4.9, PUMP=1")
        self.assertEqual((kv["p1_kpa"], kv["p2_kpa"], kv["q_lpm"], kv["pump_on"]), (38.0, 12.0, 4.9, True))
        csv = parse_serial_line("39.5, 12.5, 4.8, 1")
        self.assertEqual((csv["p1_kpa"], csv["p2_kpa"], csv["q_lpm"], csv["pump_on"]), (39.5, 12.5, 4.8, "1"))

    def test_auto_serial_manager_plug_and_play_and_bluetooth_filtering(self):
        class FakeSerial:
            def __init__(self, lines):
                self._lines = [l.encode("utf-8") for l in lines]
                self.closed = False
                self.baudrate = 115200

            def readline(self):
                if self._lines:
                    return self._lines.pop(0)
                time.sleep(0.05)
                return b""

            def close(self):
                self.closed = True

        with tempfile.TemporaryDirectory() as temp:
            store = Store(Path(temp) / "test.db")
            ports = [
                {"device": "COM3", "description": "Bluetooth", "is_usb_mcu": False, "mcu_type": "USB MCU", "hwid": "BTHENUM\\0001"},
                {"device": "COM9", "description": "CP2102 ESP32", "is_usb_mcu": True, "mcu_type": "ESP32 / CP210x", "hwid": "USB\\VID_10C4&PID_EA60"},
            ]
            opened = []

            def fake_factory(port_name, baud, timeout=0.6):
                opened.append((port_name, baud))
                return FakeSerial([
                    "ESP-ROM:esp32s3-20210327\n",
                    '{"p1": 37.5, "p2": 12.0, "q": 5.2, "pump": true}\n',
                    "38.0,12.0,5.1,1\n",
                ])

            mgr = AutoSerialManager(store, port_scanner=lambda: list(ports), serial_factory=fake_factory)
            mgr.scan_once()
            deadline = time.time() + 3.0
            while time.time() < deadline:
                recs, _ = store.snapshot("PENGGUNA")
                if len(recs) >= 2:
                    break
                time.sleep(0.05)

            # Only COM9 (USB MCU) was opened; COM3 (Bluetooth) was ignored
            self.assertEqual(opened, [("COM9", 115200)])
            recs, reg = store.snapshot("PENGGUNA")
            self.assertEqual(len(recs), 2)
            self.assertIn("USB-LIVE", reg.cartridge_id.values)
            devs = store.list_devices()
            self.assertIn("USB-COM9", devs.device_id.values)

            # Unplugging COM9 automatically closes its worker
            ports.pop(1)
            mgr.scan_once()
            self.assertEqual(mgr.active_ports, {})
            mgr.stop()


if __name__ == "__main__":
    unittest.main()

