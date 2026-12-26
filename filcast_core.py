"""FILCAST V2: chronological cartridge logs, conservative volume integration,
adaptive features, grouped validation, and concurrent SQLite persistence."""
from __future__ import annotations
from contextlib import contextmanager
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import hmac
import json
import secrets
import sqlite3
import numpy as np
import pandas as pd

TZ = "Asia/Jakarta"
SOURCES = ("SIMULASI", "PENGGUNA")
RAW = ["cartridge_id","session_id","timestamp","pump_on","p1_kpa","p2_kpa","q_lpm"]
REG = ["cartridge_id","source","registered_at","closed_at"]
EDIT = RAW[1:]
# dp_s, q_s, rh_s: median bergerak pada jendela menit aktif (lihat Config.smooth_min).
FEATURES = ["dp_s","q_s","rh_s","dp_rel","q_rel","rh_rel","volume_l","drh_dv"]
LABELS = ["ΔP (kPa)","Debit (L/min)","Rₕ (kPa·min/L)","ΔP / ΔP₀","Q / Q₀","Rₕ / Rₕ₀","Volume (L)","dRₕ/dV"]
MAX_ROWS_PER_CYCLE = 3000
DEVICE_TRANSPORTS = ("HTTP", "SERIAL")
DEVICE_COLUMNS = [
    "device_id", "name", "mcu_type", "transport", "address", "baud_rate",
    "sample_interval_ms", "enabled", "last_seen_at", "last_error", "registered_at",
]
CALIBRATION_COLUMNS = [
    "p1_scale", "p1_offset", "p2_scale", "p2_offset", "q_scale", "q_offset",
]

@dataclass(frozen=True)
class Config:
    baseline_n: int = 5
    q_min_rel: float = .80
    dp_max_rel: float = 2.00
    gap_s: int = 120
    test_pct: int = 30
    source: str = "SIMULASI"
    seed: int = 42
    baseline_min: float = 4.0   # lama minimum fase baseline (menit pompa aktif)
    smooth_min: float = 5.0     # jendela median bergerak (menit pompa aktif); 0 = tanpa perataan
    confirm_n: int = 3          # sampel valid berturut-turut sebelum endpoint dinyatakan tercapai
    fault_pct: float = 5.0      # toleransi sampel rusak dan volume hilang (%)

    def validate(self):
        if not (0 <= self.baseline_min <= 240 and 0 <= self.smooth_min <= 240
                and 1 <= self.confirm_n <= 50 and 0 <= self.fault_pct <= 20):
            raise ValueError("Konfigurasi kualitas data di luar batas.")
        if not (3 <= self.baseline_n <= 50 and .5 <= self.q_min_rel <= .95
                and 1.1 <= self.dp_max_rel <= 3 and 10 <= self.gap_s <= 3600
                and 20 <= self.test_pct <= 50 and self.source in SOURCES):
            raise ValueError("Konfigurasi di luar batas.")
        return self

def utc(value=None):
    """Canonical UTC ISO; naive timestamps are Asia/Jakarta local time."""
    t = pd.Timestamp.now(tz="UTC") if value is None else pd.Timestamp(value)
    if pd.isna(t):
        raise ValueError("Timestamp wajib valid.")
    if t.tzinfo is None:
        t = t.tz_localize(TZ)
    return t.tz_convert("UTC").isoformat(timespec="microseconds").replace("+00:00","Z")

def local_time(value):
    return pd.Timestamp(value).tz_convert(TZ).strftime("%Y-%m-%d %H:%M:%S WIB")

def pump_bool(v):
    if isinstance(v,(bool,np.bool_)): return bool(v)
    if isinstance(v,(int,float,np.integer,np.floating)) and v in (0,1): return bool(v)
    s=str(v).strip().lower()
    if s in ("1","true","on","ya"): return True
    if s in ("0","false","off","tidak"): return False
    raise ValueError("pump_on harus true/false, ON/OFF, atau 1/0.")

def valid_id(value, label):
    if value is None or pd.isna(value): raise ValueError(f"{label} wajib diisi.")
    value=str(value).strip()
    if not value or len(value)>64 or any(ord(c)<32 for c in value):
        raise ValueError(f"{label} harus 1–64 karakter tanpa karakter kontrol.")
    return value

def canonical_record(record, allow_now=False):
    if not isinstance(record,dict): raise ValueError("Rekaman harus berupa objek.")
    missing=set(RAW)-set(record)
    if allow_now: missing.discard("timestamp")
    if missing: raise ValueError("Kolom wajib: "+", ".join(sorted(missing)))
    try:
        t=utc(record.get("timestamp")) if allow_now else utc(record["timestamp"]) if record["timestamp"] is not None else None
        if t is None: raise ValueError("Timestamp wajib diisi.")
        vals=[float(record[x]) for x in ("p1_kpa","p2_kpa","q_lpm")]
        if not np.isfinite(vals).all(): raise ValueError("Nilai sensor harus berhingga.")
        if vals[2]<0: raise ValueError("Debit tidak boleh negatif.")
        if any(abs(v)>1e8 for v in vals): raise ValueError("Nilai sensor terlalu besar; verifikasi satuan.")
        return dict(zip(RAW,[valid_id(record["cartridge_id"],"ID cartridge"),
                  valid_id(record["session_id"],"ID sesi"),t,pump_bool(record["pump_on"]),*vals]))
    except (TypeError, OverflowError) as e:
        raise ValueError("Nilai sensor/tanggal tidak lengkap atau tidak valid.") from e

def normalize_records(df):
    if df.empty:
        if not set(RAW).issubset(df.columns): raise ValueError("CSV harus memuat semua kolom: "+", ".join(RAW))
        return pd.DataFrame(columns=RAW)
    result=pd.DataFrame([canonical_record(r) for r in df.to_dict("records")], columns=RAW)
    if result.duplicated(["cartridge_id","timestamp"]).any():
        raise ValueError("Timestamp tidak boleh duplikat pada cartridge yang sama.")
    return result.sort_values(["cartridge_id","timestamp"]).reset_index(drop=True)

def digest(frame):
    return hashlib.sha256(frame.to_json(orient="records",double_precision=12).encode()).hexdigest()

def simulate_cartridge(cid, concentration=300., clean_q=5.2, clean_dp=25., h0=100.,
                       k=.014, capture=.85, minutes_per_day=35, days=6, sample_s=60,
                       seed=42, start_date="2026-11-01", active=False,
                       accel=.6, accel_n=2.2, noise_p=.25, noise_q=.01, feed_cv=.2):
    """Daily sessions; shared boundary preserves the simulated active trajectory.
    Pump is explicitly OFF between sessions; no mass accumulates overnight.

    Rh = R0 * (1 + x + accel * x**accel_n), x = k * massa tertahan (g).
    accel=0 menghasilkan hukum linear. noise_p: simpangan baku tiap sensor tekanan (kPa),
    noise_q: simpangan baku relatif debit, feed_cv: variasi harian konsentrasi partikel."""
    if not (0<clean_dp<h0 and clean_q>0 and concentration>=0 and k>=0 and 0<=capture<=1
            and minutes_per_day>0 and days>0 and sample_s>0
            and accel>=0 and accel_n>=1 and noise_p>=0 and noise_q>=0 and feed_cv>=0):
        raise ValueError("Parameter simulator tidak valid.")
    cid=valid_id(cid,"ID cartridge")
    rng=np.random.default_rng(seed)
    r0=clean_dp/clean_q; qfree=clean_q/np.sqrt(1-clean_dp/h0)
    a=h0/qfree**2
    steps=max(1,int(minutes_per_day*60//sample_s))
    mass=0.; records=[]
    start=pd.Timestamp(start_date).normalize()
    if start.tzinfo is None: start=start.tz_localize(TZ)
    start=start.tz_convert(TZ)
    for day in range(int(days)):
        session=f"{cid}-D{day+1:02}"
        t0=start+pd.Timedelta(days=day,hours=8)
        conc=concentration*rng.lognormal(-feed_cv**2/2,feed_cv)
        for i in range(steps+1):
            x=k*mass
            rh=r0*(1+x+accel*x**accel_n)
            q=2*h0/(rh+np.sqrt(rh**2+4*a*h0))
            dp=rh*q; p2=12+.25*q
            q_m=max(0.,q*(1+rng.normal(0,noise_q)))
            p1_m=p2+dp+rng.normal(0,noise_p); p2_m=p2+rng.normal(0,noise_p)
            ts=utc(t0+pd.Timedelta(seconds=i*sample_s))
            records.append([cid,session,ts,True,round(p1_m,5),round(p2_m,5),round(q_m,5)])
            if i<steps: mass+=capture*conc/1000*q*sample_s/60
        # Observe explicit pump stop one second after final active sample.
        ts=utc(t0+pd.Timedelta(seconds=steps*sample_s+1))
        records.append([cid,session,ts,False,12.,12.,0.])
    return normalize_records(pd.DataFrame(records,columns=RAW))

def random_cartridge(cid, rng, **override):
    """Kartrid sintetis acak: hambatan awal, kapasitas, percepatan, dan kekeruhan berbeda-beda."""
    args=dict(concentration=float(rng.uniform(150,500)),clean_q=float(rng.uniform(4.8,5.5)),
              clean_dp=float(rng.uniform(20,32)),k=.014*float(rng.lognormal(-.02,.2)),
              accel=float(rng.uniform(.2,1.2)),accel_n=float(rng.uniform(1.8,3.2)),
              days=8,minutes_per_day=35,seed=int(rng.integers(1<<31)))
    args.update(override)
    return simulate_cartridge(cid,**args)

def sample_data(n_hist=24, seed=2026):
    rng=np.random.default_rng(seed); records=[]; regs=[]
    for i in range(n_hist):
        cid=f"SIM-HIST-{i+1:02}"
        d=random_cartridge(cid,rng,start_date=str((pd.Timestamp("2026-07-01")+pd.Timedelta(days=i*4)).date()))
        regs.append([cid,"SIMULASI",d.timestamp.min(),d.timestamp.max()])
        records.append(d)
    d=simulate_cartridge("SIM-AKTIF",180,5.2,25,days=2,minutes_per_day=30,seed=81,start_date="2026-12-01")
    regs.append(["SIM-AKTIF","SIMULASI",d.timestamp.min(),None])
    records.append(d)
    return pd.concat(records,ignore_index=True),pd.DataFrame(regs,columns=REG)

class Conflict(ValueError): pass

class Store:
    """SQLite WAL. All changes atomic; optimistic revision prevents stale editor overwrite."""
    def __init__(self,path):
        self.path=Path(path); self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.connection() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
            CREATE TABLE IF NOT EXISTS state(key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS cartridges(
              cartridge_id TEXT PRIMARY KEY, source TEXT NOT NULL CHECK(source IN ('SIMULASI','PENGGUNA')),
              registered_at TEXT NOT NULL, closed_at TEXT);
            CREATE TABLE IF NOT EXISTS records(
              cartridge_id TEXT NOT NULL REFERENCES cartridges(cartridge_id) ON DELETE CASCADE,
              session_id TEXT NOT NULL, timestamp TEXT NOT NULL, pump_on INTEGER NOT NULL CHECK(pump_on IN(0,1)),
              p1_kpa REAL NOT NULL,p2_kpa REAL NOT NULL,q_lpm REAL NOT NULL CHECK(q_lpm>=0),
              PRIMARY KEY(cartridge_id,timestamp));
            CREATE INDEX IF NOT EXISTS records_ts ON records(timestamp);
            CREATE TABLE IF NOT EXISTS devices(
              device_id TEXT PRIMARY KEY,name TEXT NOT NULL,mcu_type TEXT NOT NULL,
              transport TEXT NOT NULL CHECK(transport IN ('HTTP','SERIAL')),
              address TEXT NOT NULL,baud_rate INTEGER NOT NULL,sample_interval_ms INTEGER NOT NULL,
              api_token TEXT NOT NULL,enabled INTEGER NOT NULL CHECK(enabled IN(0,1)),
              last_seen_at TEXT,last_error TEXT,registered_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS sensor_calibration(
              device_id TEXT PRIMARY KEY REFERENCES devices(device_id) ON DELETE CASCADE,
              p1_scale REAL NOT NULL,p1_offset REAL NOT NULL,
              p2_scale REAL NOT NULL,p2_offset REAL NOT NULL,
              q_scale REAL NOT NULL,q_offset REAL NOT NULL,updated_at TEXT NOT NULL);
            """)
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM state WHERE key='initialized'").fetchone() is None:
                raw,reg=sample_data()
                for row in reg.itertuples(index=False,name=None): db.execute("INSERT INTO cartridges VALUES (?,?,?,?)",row)
                self._insert_rows(db,raw)
                db.executemany("INSERT INTO state VALUES (?,?)",[("initialized","1"),("config",json.dumps(asdict(Config()))),("api_token",secrets.token_urlsafe(28))])
            db.commit()

    @contextmanager
    def connection(self):
        db=sqlite3.connect(self.path,timeout=15)
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA busy_timeout=15000")
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback(); raise
        finally: db.close()

    def _insert_rows(self,db,raw):
        if not raw.empty:
            db.executemany("INSERT INTO records VALUES (?,?,?,?,?,?,?)",[
                (r.cartridge_id,r.session_id,r.timestamp,int(r.pump_on),r.p1_kpa,r.p2_kpa,r.q_lpm)
                for r in raw.itertuples(index=False)])
    def snapshot(self,source=None):
        with self.connection() as db:
            db.execute("BEGIN")
            cond=" WHERE source=?" if source else ""
            params=(source,) if source else ()
            reg=pd.read_sql_query("SELECT * FROM cartridges"+cond+" ORDER BY cartridge_id",db,params=params)
            raw=pd.read_sql_query("SELECT r.* FROM records r JOIN cartridges c USING(cartridge_id)"+
                (" WHERE c.source=?" if source else "")+" ORDER BY r.cartridge_id,r.timestamp",db,params=params)
        raw["pump_on"]=raw.pump_on.astype(bool)
        return raw[RAW],reg[REG]
    def get_config(self):
        with self.connection() as db: return Config(**json.loads(db.execute("SELECT value FROM state WHERE key='config'").fetchone()[0])).validate()
    def save_config(self,cfg):
        with self.connection() as db: db.execute("UPDATE state SET value=? WHERE key='config'",(json.dumps(asdict(cfg.validate())),))
    def get_theme(self):
        with self.connection() as db:
            row=db.execute("SELECT value FROM state WHERE key='theme'").fetchone()
        return row[0] if row and row[0] in ("dark","light") else "dark"
    def save_theme(self,theme):
        if theme not in ("dark","light"): raise ValueError("Tema harus dark atau light.")
        with self.connection() as db: db.execute("INSERT OR REPLACE INTO state VALUES ('theme',?)",(theme,))
    def get_auto_usb(self):
        with self.connection() as db:
            row=db.execute("SELECT value FROM state WHERE key='auto_usb'").fetchone()
        return True if row is None else row[0]=="1"
    def save_auto_usb(self,enabled):
        with self.connection() as db: db.execute("INSERT OR REPLACE INTO state VALUES ('auto_usb',?)",("1" if enabled else "0",))
    def token(self):
        with self.connection() as db: return db.execute("SELECT value FROM state WHERE key='api_token'").fetchone()[0]
    def register_device(self,device_id,name,mcu_type,transport,address="LAN",baud_rate=115200,sample_interval_ms=1000):
        device_id=valid_id(device_id,"ID perangkat")
        name=valid_id(name,"Nama perangkat")
        mcu_type=valid_id(mcu_type,"Tipe mikrokontroler")
        transport=str(transport).strip().upper()
        address=valid_id(address,"Alamat / port")
        if transport not in DEVICE_TRANSPORTS: raise ValueError("Transport perangkat tidak valid.")
        baud_rate=int(baud_rate);sample_interval_ms=int(sample_interval_ms)
        if not (1200<=baud_rate<=2_000_000): raise ValueError("Baud rate harus 1.200 sampai 2.000.000.")
        if not (100<=sample_interval_ms<=3_600_000): raise ValueError("Interval sampel harus 100 ms sampai 1 jam.")
        token=secrets.token_urlsafe(28)
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                db.execute("INSERT INTO devices VALUES (?,?,?,?,?,?,?,?,?,NULL,NULL,?)",
                           (device_id,name,mcu_type,transport,address,baud_rate,sample_interval_ms,token,1,utc()))
                db.execute("INSERT INTO sensor_calibration VALUES (?,?,?,?,?,?,?,?)",
                           (device_id,1.,0.,1.,0.,1.,0.,utc()))
            except sqlite3.IntegrityError as exc: raise Conflict("ID perangkat telah digunakan.") from exc
        return token
    def list_devices(self):
        with self.connection() as db:
            devices=pd.read_sql_query("""
              SELECT d.device_id,d.name,d.mcu_type,d.transport,d.address,d.baud_rate,
                     d.sample_interval_ms,d.enabled,d.last_seen_at,d.last_error,d.registered_at,
                     c.p1_scale,c.p1_offset,c.p2_scale,c.p2_offset,c.q_scale,c.q_offset
              FROM devices d JOIN sensor_calibration c USING(device_id)
              ORDER BY d.name,d.device_id""",db)
        if not devices.empty: devices["enabled"]=devices.enabled.astype(bool)
        return devices
    def device_token(self,device_id):
        with self.connection() as db:
            row=db.execute("SELECT api_token FROM devices WHERE device_id=?",(device_id,)).fetchone()
        if not row: raise ValueError("Perangkat tidak ditemukan.")
        return row[0]
    def authenticate_device(self,device_id,token):
        with self.connection() as db:
            row=db.execute("SELECT api_token,enabled FROM devices WHERE device_id=?",(device_id,)).fetchone()
        return bool(row and row[1] and hmac.compare_digest(str(token),row[0]))
    def set_device_enabled(self,device_id,enabled):
        with self.connection() as db:
            cur=db.execute("UPDATE devices SET enabled=?,last_error=NULL WHERE device_id=?",(int(bool(enabled)),device_id))
            if not cur.rowcount: raise ValueError("Perangkat tidak ditemukan.")
    def delete_device(self,device_id):
        with self.connection() as db:
            cur=db.execute("DELETE FROM devices WHERE device_id=?",(device_id,))
            if not cur.rowcount: raise ValueError("Perangkat tidak ditemukan.")
    def save_calibration(self,device_id,values):
        try: vals=[float(values[k]) for k in CALIBRATION_COLUMNS]
        except (KeyError,TypeError,ValueError) as exc: raise ValueError("Semua koefisien kalibrasi wajib berupa angka.") from exc
        if not np.isfinite(vals).all(): raise ValueError("Koefisien kalibrasi harus berhingga.")
        if vals[0]==0 or vals[2]==0 or vals[4]==0: raise ValueError("Skala sensor tidak boleh nol.")
        with self.connection() as db:
            cur=db.execute("""UPDATE sensor_calibration SET p1_scale=?,p1_offset=?,p2_scale=?,p2_offset=?,
                           q_scale=?,q_offset=?,updated_at=? WHERE device_id=?""",(*vals,utc(),device_id))
            if not cur.rowcount: raise ValueError("Perangkat tidak ditemukan.")
    def mark_device_error(self,device_id,message):
        with self.connection() as db:
            db.execute("UPDATE devices SET last_error=? WHERE device_id=?",(str(message)[:500],device_id))
    def prepare_device_record(self,device_id,record,allow_now=True):
        if not isinstance(record,dict): raise ValueError("Rekaman perangkat harus berupa objek JSON.")
        with self.connection() as db:
            row=db.execute("""SELECT d.enabled,c.p1_scale,c.p1_offset,c.p2_scale,c.p2_offset,c.q_scale,c.q_offset
                              FROM devices d JOIN sensor_calibration c USING(device_id)
                              WHERE d.device_id=?""",(device_id,)).fetchone()
        if not row: raise ValueError("Perangkat belum terdaftar.")
        if not row[0]: raise Conflict("Perangkat dinonaktifkan.")
        data=dict(record);data.pop("device_id",None)
        raw_keys=("p1_raw","p2_raw","q_raw")
        if any(k in data for k in raw_keys):
            if not all(k in data for k in raw_keys): raise ValueError("Payload raw wajib memuat p1_raw, p2_raw, dan q_raw.")
            try:
                raw=[float(data.pop(k)) for k in raw_keys]
            except (TypeError,ValueError) as exc: raise ValueError("Nilai raw sensor tidak valid.") from exc
            data["p1_kpa"]=raw[0]*row[1]+row[2]
            data["p2_kpa"]=raw[1]*row[3]+row[4]
            data["q_lpm"]=raw[2]*row[5]+row[6]
        return canonical_record(data,allow_now=allow_now)
    def append_device_record(self,device_id,record,allow_now=True):
        prepared=self.prepare_device_record(device_id,record,allow_now=allow_now)
        status,rec=self.append(prepared)
        with self.connection() as db:
            db.execute("UPDATE devices SET last_seen_at=?,last_error=NULL WHERE device_id=?",(utc(),device_id))
        return status,rec
    def register(self,cid,source,when=None):
        cid=valid_id(cid,"ID cartridge")
        if source not in SOURCES: raise ValueError("Sumber data tidak valid.")
        with self.connection() as db:
            try: db.execute("INSERT INTO cartridges VALUES (?,?,?,NULL)",(cid,source,utc(when)))
            except sqlite3.IntegrityError as exc: raise Conflict("ID cartridge telah digunakan.") from exc
    def close(self,cid):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT closed_at FROM cartridges WHERE cartridge_id=?",(cid,)).fetchone()
            if not row: raise ValueError("Cartridge tidak ditemukan.")
            if row[0]: raise Conflict("Cartridge sudah ditutup.")
            last=db.execute("SELECT max(timestamp) FROM records WHERE cartridge_id=?",(cid,)).fetchone()[0]
            db.execute("UPDATE cartridges SET closed_at=? WHERE cartridge_id=?",(max(utc(),last or ""),cid))
    def reopen(self,cid):
        with self.connection() as db:
            cur=db.execute("UPDATE cartridges SET closed_at=NULL WHERE cartridge_id=?",(cid,))
            if not cur.rowcount: raise ValueError("Cartridge tidak ditemukan.")
    def append(self,record,allow_closed=False,allow_now=False):
        r=canonical_record(record,allow_now=allow_now)
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            reg=db.execute("SELECT closed_at FROM cartridges WHERE cartridge_id=?",(r["cartridge_id"],)).fetchone()
            if not reg: raise ValueError("Daftarkan cartridge terlebih dahulu di dashboard.")
            old=db.execute("SELECT * FROM records WHERE cartridge_id=? AND timestamp=?",(r["cartridge_id"],r["timestamp"])).fetchone()
            vals=tuple(int(r[k]) if k=="pump_on" else r[k] for k in RAW)
            if old:
                if tuple(old)==vals: return "duplicate",r
                raise Conflict("Timestamp sudah ada dengan nilai berbeda.")
            if reg[0] and not allow_closed: raise Conflict("Cartridge telah ditutup; gunakan ID cartridge aktif.")
            if reg[0] and r["timestamp"]>reg[0]: raise Conflict("Waktu rekaman melebihi waktu cartridge ditutup.")
            db.execute("INSERT INTO records VALUES (?,?,?,?,?,?,?)",vals)
        return "created",r
    def editor_snapshot(self,cid):
        with self.connection() as db:
            raw=pd.read_sql_query("SELECT * FROM records WHERE cartridge_id=? ORDER BY timestamp",db,params=(cid,))
        raw["pump_on"]=raw.pump_on.astype(bool)
        return raw[RAW],digest(raw[RAW])
    def replace_records(self,cid,new,expected):
        new=normalize_records(new)
        if not new.empty and not new.cartridge_id.eq(cid).all(): raise ValueError("ID cartridge tidak boleh berubah.")
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT closed_at FROM cartridges WHERE cartridge_id=?",(cid,)).fetchone()
            if not row: raise ValueError("Cartridge tidak ditemukan.")
            old=pd.read_sql_query("SELECT * FROM records WHERE cartridge_id=? ORDER BY timestamp",db,params=(cid,))
            old["pump_on"]=old.pump_on.astype(bool)
            if digest(old[RAW]) != expected:
                raise Conflict("Ada rekaman baru dari receiver. Muat ulang editor sebelum mengubah data.")
            if row[0] and not new.empty and new.timestamp.max()>row[0]: raise ValueError("Waktu rekaman melebihi tanggal penutupan.")
            db.execute("DELETE FROM records WHERE cartridge_id=?",(cid,))
            self._insert_rows(db,new)
    def import_csv(self,raw,source_default="PENGGUNA"):
        if not set(RAW).issubset(raw.columns): raise ValueError("CSV harus memuat: "+", ".join(RAW))
        if raw.empty: raise ValueError("CSV tidak berisi rekaman.")
        df=normalize_records(raw)
        srcs={}
        if "source" in raw:
            for cid,g in raw.groupby("cartridge_id",dropna=False):
                values={str(x).strip().upper() for x in g.source}
                if len(values)!=1 or not values.issubset(SOURCES): raise ValueError("Satu cartridge harus memiliki satu sumber valid.")
                srcs[valid_id(cid,"ID cartridge")]=values.pop()
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            for cid,g in df.groupby("cartridge_id"):
                old=db.execute("SELECT source,closed_at FROM cartridges WHERE cartridge_id=?",(cid,)).fetchone()
                src=srcs.get(cid,old[0] if old else source_default)
                if src not in SOURCES: raise ValueError("Sumber tidak valid.")
                if not old: db.execute("INSERT INTO cartridges VALUES (?,?,?,NULL)",(cid,src,g.timestamp.min()))
                elif old[0]!=src: raise Conflict("Sumber berbeda untuk ID "+cid)
                if old and old[1] and g.timestamp.max()>old[1]: raise Conflict("Rekaman melampaui penutupan "+cid)
            try: self._insert_rows(db,df)
            except sqlite3.IntegrityError as e: raise Conflict("Timestamp duplikat terhadap database; impor dibatalkan seluruhnya.") from e
        return len(df)
    def add_sim(self,cid,raw,closed):
        raw=normalize_records(raw)
        if raw.empty or not raw.cartridge_id.eq(cid).all(): raise ValueError("Simulasi cartridge tidak sesuai.")
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            try: db.execute("INSERT INTO cartridges VALUES (?,?,?,?)",(cid,"SIMULASI",raw.timestamp.min(),raw.timestamp.max() if closed else None))
            except sqlite3.IntegrityError as e: raise Conflict("ID sudah ada.") from e
            self._insert_rows(db,raw)
    def delete_sim(self):
        with self.connection() as db: db.execute("DELETE FROM cartridges WHERE source='SIMULASI'")

def derive_one(raw,cfg):
    """Conservative integration; feature availability is causal at each timestamp."""
    g=raw.sort_values("timestamp").reset_index(drop=True).copy()
    n=len(g)
    if not n: return g
    t=pd.to_datetime(g.timestamp,utc=True,format="mixed")
    g["local_ts"]=t.dt.tz_convert(TZ)
    g["day"]=g.local_ts.dt.strftime("%Y-%m-%d")
    g["elapsed_s"]=(t-t.iloc[0]).dt.total_seconds()
    dt=t.diff().dt.total_seconds().fillna(0)
    same=g.session_id.eq(g.session_id.shift())
    on=g.pump_on.astype(bool)
    prev_on=on.shift(fill_value=False)
    q=g.q_lpm.astype(float); prev_q=q.shift()
    g["gap"]=same & (dt>cfg.gap_s) & (on|prev_on)
    good_interval=same & (dt>0) & (dt<=cfg.gap_s) & on & prev_on
    # Q=0 is a potentially valid flow amount. Hydraulic features with zero Q are invalid.
    g["volume_inc_l"]=((q+prev_q)/2*dt/60).where(good_interval,0.).fillna(0)
    g["active_min_inc"]=(dt/60).where(good_interval,0.)
    g["volume_l"]=g.volume_inc_l.cumsum()
    g["active_min"]=g.active_min_inc.cumsum()
    g["dp_kpa"]=g.p1_kpa-g.p2_kpa
    g["valid"]=on & (q>0) & (g.dp_kpa>0)
    g["quality"]=np.select([~on & (q>.05),~on,on & (q<=0),on & (g.dp_kpa<=0),g.gap],
                           ["OFF_DEBIT_POSITIF","OFF","ON_DEBIT_NOL","DP_NONPOSITIF","GAP"],default="OK")
    # Gangguan sesaat tidak memblokir prediksi selamanya. Prediksi diblokir bila sampel ON terakhir
    # rusak, porsi sampel rusak melewati toleransi, atau perkiraan volume yang tidak terukur selama
    # jeda melewati toleransi terhadap volume total.
    bad=(on & ~g.valid)|(g.quality=="OFF_DEBIT_POSITIF")
    tol=cfg.fault_pct/100
    q_gap=np.fmax(q.where(on),prev_q.where(prev_on)).fillna(0)
    g["missing_l"]=(q_gap*dt/60).where(g.gap,0.).cumsum()
    g["bad_share"]=bad.cumsum()/on.cumsum().clip(lower=1)
    g["missing_share"]=(g.missing_l/(g.volume_l+g.missing_l).replace(0,np.nan)).fillna(0.)
    g["history_fault"]=bad|(g.bad_share>tol)|(g.missing_share>tol)
    g["rh"]=(g.dp_kpa/q.replace(0,np.nan)).where(g.valid)
    for c in ["dp_s","q_s","rh_s","q0","dp0","rh0","dp_rel","q_rel","rh_rel","drh_dv","actual_ruv","trend_ruv"]: g[c]=np.nan
    g["ready"]=False; g["reached"]=False
    ix=np.flatnonzero(g.valid)
    if not len(ix): return g
    act=g.active_min.to_numpy()[ix]; vol=g.volume_l.to_numpy()[ix]
    sm=pd.DataFrame({"q_s":q.to_numpy()[ix],"dp_s":g.dp_kpa.to_numpy()[ix]})
    if cfg.smooth_min>0:
        sm.index=pd.to_timedelta(act,unit="min")
        sm=sm.rolling(pd.Timedelta(minutes=cfg.smooth_min)).median()
    qs=sm.q_s.to_numpy(); ps=sm.dp_s.to_numpy(); rs=ps/qs
    g.loc[ix,"q_s"]=qs; g.loc[ix,"dp_s"]=ps; g.loc[ix,"rh_s"]=rs
    # Baseline selesai setelah jumlah sampel DAN lama operasi minimum terpenuhi.
    done=np.flatnonzero((np.arange(len(ix))>=cfg.baseline_n-1)&(act-act[0]>=cfg.baseline_min-1e-9))
    if not len(done): return g
    e=int(done[0]); rdy=ix[e:]
    med=g.loc[ix[:e+1],["q_lpm","dp_kpa","rh"]].median()
    q0,dp0,rh0=(float(med[c]) for c in ("q_lpm","dp_kpa","rh"))
    g.loc[rdy,"ready"]=True
    for col,val in (("q0",q0),("dp0",dp0),("rh0",rh0)): g.loc[rdy,col]=val
    rel={"q_rel":qs/q0,"dp_rel":ps/dp0,"rh_rel":rs/rh0}
    for col,val in rel.items(): g.loc[rdy,col]=val[e:]
    # Kemiringan kuadrat terkecil pada riwayat terbaru: 20 menit aktif atau 30% riwayat, mana yang lebih panjang.
    lo=np.searchsorted(act,np.minimum(act-20.,act[0]+.7*(act-act[0])),side="left")
    def slope(y):
        x=vol-vol[0]; z=y-y[0]
        c=lambda u: np.r_[0.,np.cumsum(u)]
        hi=np.arange(len(x))+1; m=hi-lo
        sx,sy,sxx,sxy=(c(u)[hi]-c(u)[lo] for u in (x,z,x*x,x*z))
        den=m*sxx-sx*sx
        with np.errstate(divide="ignore",invalid="ignore"):
            return np.where((m>=3)&(den>1e-9*np.maximum(1.,m*sxx)),(m*sxy-sx*sy)/den,np.nan)
    g.loc[rdy,"drh_dv"]=slope(rel["rh_rel"])[e:]
    trend=np.full(len(ix),np.nan)
    for col,bound,sign in (("q_rel",cfg.q_min_rel,-1),("dp_rel",cfg.dp_max_rel,1)):
        sl=slope(rel[col])
        with np.errstate(divide="ignore",invalid="ignore"):
            rem=np.where(sl*sign>1e-9,(bound-rel[col])/sl,np.nan)
        trend=np.fmin(trend,np.maximum(rem,0.))
    g.loc[rdy,"trend_ruv"]=trend[e:]
    # Endpoint: confirm_n sampel valid berturut-turut melewati batas; volume batas = sampel pertama rangkaian.
    over=((rel["q_rel"]<=cfg.q_min_rel)|(rel["dp_rel"]>=cfg.dp_max_rel))&(np.arange(len(ix))>=e)
    run=pd.Series(over.astype(int)).rolling(cfg.confirm_n).sum().to_numpy()>=cfg.confirm_n
    if run.any():
        k=int(np.flatnonzero(run)[0]); limit=float(vol[k-cfg.confirm_n+1])
        g.loc[ix[k]:,"reached"]=True
        g.loc[rdy,"actual_ruv"]=np.maximum(0.,limit-vol[e:])
        g["limit_l"]=limit
        g.loc[g.reached&g.ready,"trend_ruv"]=0.
    else: g["limit_l"]=np.nan
    return g

def derive(raw,registry,cfg):
    cfg.validate()
    frames=[]; rows=[]
    for r in registry.itertuples(index=False):
        data=raw[raw.cartridge_id==r.cartridge_id]
        closed=pd.notna(r.closed_at)
        if data.empty:
            rows.append(dict(cartridge_id=r.cartridge_id,source=r.source,closed=closed,rows=0,volume_l=0.,limit_l=np.nan,
                             gap_count=0,invalid_on=0,eligible=False,reason="Belum ada rekaman",endpoint_ts=None))
            continue
        g=derive_one(data,cfg); g["source"]=r.source
        hits=np.flatnonzero(g.reached); first=int(hits[0]) if len(hits) else None
        pre=g.iloc[:first+1] if first is not None else g
        # Exclude cartridges whose bad samples or unmeasured volume before endpoint exceed the tolerance.
        gaps=int(pre.gap.sum()); invalid=int((pre.pump_on & ~pre.valid).sum()+(pre.quality=="OFF_DEBIT_POSITIF").sum())
        usable=int((pre.ready & ~pre.reached).sum())
        clean=float(pre.bad_share.iloc[-1])<=cfg.fault_pct/100 and float(pre.missing_share.iloc[-1])<=cfg.fault_pct/100
        reason="Layak label" if closed and first is not None and clean and usable>=3 else (
            "Cartridge masih aktif" if not closed else "Belum mencapai setpoint (tersensor)" if first is None else
            "Gap atau kualitas data tidak valid" if not clean else "Sampel sebelum endpoint kurang")
        eligible=closed and first is not None and clean and usable>=3
        rows.append(dict(cartridge_id=r.cartridge_id,source=r.source,closed=closed,rows=len(g),volume_l=float(g.volume_l.iloc[-1]),
                         limit_l=float(g.limit_l.iloc[first]) if first is not None else np.nan,gap_count=gaps,invalid_on=invalid,
                         eligible=eligible,reason=reason,endpoint_ts=g.timestamp.iloc[first] if first is not None else None))
        frames.append(g)
    return (pd.concat(frames,ignore_index=True) if frames else pd.DataFrame(),
            pd.DataFrame(rows,columns=["cartridge_id","source","closed","rows","volume_l","limit_l","gap_count","invalid_on","eligible","reason","endpoint_ts"]))

ROW_COLUMNS=["cartridge_id",*FEATURES,"dp_kpa","q_lpm","actual_ruv","trend_ruv","timestamp"]

def model_rows(feat,summary,source):
    if feat.empty: return pd.DataFrame(columns=ROW_COLUMNS)
    ids=summary[(summary.source==source)&summary.eligible].cartridge_id.tolist()
    return feat.loc[feat.cartridge_id.isin(ids)&feat.ready&~feat.reached&~feat.history_fault,ROW_COLUMNS].reset_index(drop=True)

def metrics(y,p):
    from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
    return {"MAE (L)":float(mean_absolute_error(y,p)),"RMSE (L)":float(np.sqrt(mean_squared_error(y,p))),
            "R²":float(r2_score(y,p)) if len(y)>1 and np.ptp(y)>1e-10 else np.nan,"n":len(y)}

def fit_forest(a,cfg,features=None):
    """Setiap cartridge berbobot sama. drh_dv yang kosong ditangani langsung oleh pohon."""
    from sklearn.ensemble import RandomForestRegressor
    weights=1/a.groupby("cartridge_id").cartridge_id.transform("size")
    model=RandomForestRegressor(n_estimators=150,min_samples_leaf=10,max_features=.5,random_state=cfg.seed,n_jobs=-1)
    return model.fit(a[features or FEATURES],a.actual_ruv,sample_weight=weights/weights.mean())

def compare(b):
    """Random Forest dan tren linear pada baris yang sama."""
    common=b[np.isfinite(b.trend_ruv)]
    if not len(common): return None
    return {"Random Forest":metrics(common.actual_ruv,common.rf_ruv),"Tren linear":metrics(common.actual_ruv,common.trend_ruv)}

def cross_validate(rows,cfg,features=None,folds=5):
    """Prediksi di luar lipatan; satu cartridge tidak pernah berada di data latih dan uji sekaligus."""
    from sklearn.model_selection import GroupKFold
    out=rows.copy(); out["rf_ruv"]=np.nan
    n=min(folds,rows.cartridge_id.nunique())
    for tr,te in GroupKFold(n).split(rows,groups=rows.cartridge_id):
        m=fit_forest(rows.iloc[tr],cfg,features)
        out.iloc[te,out.columns.get_loc("rf_ruv")]=m.predict(rows.iloc[te][features or FEATURES]).clip(min=0)
    return out

def train(rows,cfg):
    result=dict(model=None,train_ids=[],test_ids=[],prediction=pd.DataFrame(),scores=None,comparison=None,cv=None,cv_comparison=None,bounds={},
                message="Butuh minimal 3 cartridge yang ditutup, mencapai setpoint, lolos kualitas data, dan memiliki ≥3 sampel sebelum endpoint.")
    ids=sorted(rows.cartridge_id.unique().tolist()) if not rows.empty else []
    if len(ids)<3: return result
    parts=[]
    for _,g in rows.groupby("cartridge_id",sort=True):
        if len(g)>MAX_ROWS_PER_CYCLE: g=g.iloc[np.linspace(0,len(g)-1,MAX_ROWS_PER_CYCLE,dtype=int)]
        parts.append(g)
    rows=pd.concat(parts,ignore_index=True)
    rng=np.random.default_rng(cfg.seed); rng.shuffle(ids)
    nt=min(len(ids)-2,max(1,int(np.ceil(len(ids)*cfg.test_pct/100))))
    test_ids=ids[:nt]; train_ids=ids[nt:]
    a=rows[rows.cartridge_id.isin(train_ids)]; b=rows[rows.cartridge_id.isin(test_ids)].copy()
    b["rf_ruv"]=fit_forest(a,cfg).predict(b[FEATURES]).clip(min=0)
    oof=cross_validate(rows,cfg)
    # Metrik berasal dari model yang tidak melihat cartridge uji; model operasional dilatih ulang pada semua cartridge layak.
    model=fit_forest(rows,cfg)
    bounds={col:(float(rows[col].min()),float(rows[col].max())) for col in ("dp_kpa","q_lpm","volume_l")}
    result.update(model=model,train_ids=train_ids,test_ids=test_ids,prediction=b,scores=metrics(b.actual_ruv,b.rf_ruv),bounds=bounds,
                  comparison=compare(b),cv=metrics(oof.actual_ruv,oof.rf_ruv),cv_comparison=compare(oof),
                  message="Metrik dihitung pada cartridge yang tidak ikut dilatih. Model operasional dilatih ulang pada semua cartridge layak.")
    return result

def predict(feat,result,source):
    f=feat.copy()
    if f.empty: return f
    f["rf_ruv"]=np.nan
    mask=f.ready&~f.reached&~f.history_fault&f.source.eq(source)
    if result["model"] is not None and mask.any():
        f.loc[mask,"rf_ruv"]=result["model"].predict(f.loc[mask,FEATURES]).clip(min=0)
    f.loc[f.ready&f.reached,"rf_ruv"]=0.
    return f
