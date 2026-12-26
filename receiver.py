"""Local/LAN HTTP acquisition service for FILCAST Desktop."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import hmac
import os
import sqlite3
from filcast_core import Store, Conflict, utc

DATA_DIR=Path(os.environ.get("FILCAST_DATA_DIR",str(Path(__file__).resolve().parent.parent/"data")))
MAX_BODY=16_384

def make_handler(store, on_record=None):
    token=store.token()
    class Handler(BaseHTTPRequestHandler):
        server_version="FILCASTReceiver/4.0"
        def setup(self):
            super().setup()
            self.connection.settimeout(15)
        def respond(self,status,obj):
            payload=json.dumps(obj,ensure_ascii=False,allow_nan=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type","application/json; charset=utf-8")
            self.send_header("Content-Length",str(len(payload)))
            self.send_header("Cache-Control","no-store")
            self.end_headers()
            self.wfile.write(payload)
        def do_GET(self):
            if self.path=="/health":
                self.respond(200,{"status":"ok","service":"FILCAST receiver","utc":utc()})
            else: self.respond(404,{"error":"Endpoint tidak ditemukan."})
        def do_POST(self):
            if self.path!="/api/v1/records":
                self.respond(404,{"error":"Endpoint tidak ditemukan."}); return
            auth=self.headers.get("Authorization","")
            bearer=auth[7:] if auth.startswith("Bearer ") else ""
            try: size=int(self.headers.get("Content-Length","0"))
            except ValueError: size=0
            if not 0<size<=MAX_BODY:
                self.respond(413,{"error":"Body kosong atau melebihi 16 KiB."}); return
            try:
                raw=self.rfile.read(size).decode("utf-8")
                data=json.loads(raw)
                if not isinstance(data,dict): raise ValueError("Body JSON harus berupa objek.")
                device_id=self.headers.get("X-FILCAST-Device-ID") or data.get("device_id")
                if device_id:
                    if not store.authenticate_device(device_id,bearer):
                        self.respond(401,{"error":"ID perangkat, token, atau status perangkat tidak valid."}); return
                    status,rec=store.append_device_record(device_id,data,allow_now=True)
                else:
                    try: valid=hmac.compare_digest(auth.encode(),("Bearer "+token).encode())
                    except Exception: valid=False
                    if not valid:
                        self.respond(401,{"error":"Token tidak valid."}); return
                    status,rec=store.append(data,allow_now=True)
                if on_record is not None:
                    try: on_record(status,device_id,rec)
                    except Exception: pass
                self.respond(201 if status=="created" else 200,
                             {"status":status,"device_id":device_id,"cartridge_id":rec["cartridge_id"],"timestamp":rec["timestamp"]})
            except Conflict as e:
                if 'device_id' in locals() and device_id: store.mark_device_error(device_id,e)
                self.respond(409,{"error":str(e)})
            except (ValueError,TypeError,UnicodeError,OverflowError) as e:
                if 'device_id' in locals() and device_id: store.mark_device_error(device_id,e)
                self.respond(400,{"error":str(e)})
            except sqlite3.OperationalError:
                self.respond(503,{"error":"Database sibuk. Ulangi dengan timestamp yang sama."})
        def log_message(self,fmt,*args): print(f"[{self.log_date_time_string()}] {self.client_address[0]} {fmt%args}",flush=True)
    return Handler

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--host",default="127.0.0.1",help="127.0.0.1 lokal; 0.0.0.0 untuk LAN tepercaya")
    p.add_argument("--port",type=int,default=8766)
    args=p.parse_args()
    if args.host not in ("127.0.0.1","0.0.0.0","localhost"):
        p.error("Gunakan 127.0.0.1 atau 0.0.0.0.")
    store=Store(DATA_DIR/"filcast_v2.sqlite3")
    server=ThreadingHTTPServer((args.host,args.port),make_handler(store))
    server.daemon_threads=True
    print(f"FILCAST receiver: http://{args.host}:{args.port}/api/v1/records")
    print("Token tersedia di tab Akuisisi. Tekan Ctrl+C untuk berhenti.")
    if args.host=="0.0.0.0":
        print("PERINGATAN: HTTP LAN tanpa TLS. Jaringan sendiri/tepercaya saja; jangan port-forward ke internet.")
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()

if __name__=="__main__": main()
