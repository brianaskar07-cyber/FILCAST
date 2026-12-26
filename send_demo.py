"""Send labeled SIMULASI records through real HTTP receiver (no hardware)."""
import argparse, json, os, time
from datetime import datetime,timezone
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from filcast_core import Store,Conflict

p=argparse.ArgumentParser(description=__doc__)
p.add_argument("--url",default="http://127.0.0.1:8766")
p.add_argument("--count",type=int,default=20)
p.add_argument("--interval",type=float,default=2)
a=p.parse_args()
if a.count<3 or a.count>1000 or a.interval<.1: p.error("count 3–1000, interval ≥0.1 detik")
store=Store(Path(os.environ.get("FILCAST_DATA_DIR",str(Path(__file__).resolve().parent.parent/"data")))/"filcast_v2.sqlite3")
cid="SIM-HTTP-DEMO"
device_id="FILCAST-DEMO-HTTP"
try: store.register(cid,"SIMULASI")
except Conflict:
    _,reg=store.snapshot()
    row=reg[reg.cartridge_id==cid].iloc[0]
    if row.source!="SIMULASI" or row.closed_at is not None:
        raise SystemExit("SIM-HTTP-DEMO harus SIMULASI dan aktif. Buka kembali/ganti ID setelah cek.")
try: store.register_device(device_id,"Perangkat demo HTTP","ESP32","HTTP","LAN",115200,2000)
except Conflict: store.set_device_enabled(device_id,True)
sid="DEMO-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
for i in range(a.count+1):
    on=i<a.count
    body={"cartridge_id":cid,"session_id":sid,"pump_on":on,"p1_kpa":round(37+.055*i,4) if on else 12.,
          "p2_kpa":12.,"q_lpm":round(max(3.,5.2-.012*i),4) if on else 0.}
    req=Request(a.url.rstrip("/")+"/api/v1/records",data=json.dumps(body).encode(),
                headers={"Authorization":"Bearer "+store.device_token(device_id),"X-FILCAST-Device-ID":device_id,
                         "Content-Type":"application/json"},method="POST")
    try:
        with urlopen(req,timeout=5) as r: print(r.status,r.read().decode())
    except HTTPError as e: raise SystemExit(f"Receiver: {e.code} {e.read().decode()}")
    if on: time.sleep(a.interval)
