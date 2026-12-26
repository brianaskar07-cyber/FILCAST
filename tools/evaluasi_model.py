"""Evaluasi FILCAST pada cartridge simulasi yang sepenuhnya terpisah dari data latih.

Jalankan dari folder utama:  python tools/evaluasi_model.py [--n 60] [--out hasil_evaluasi.csv]
Semua angka berasal dari simulasi dan bukan bukti akurasi lapangan.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
from filcast_core import FEATURES, REG, Config, derive, fit_forest, metrics, model_rows, random_cartridge

NO_BASE = ["dp_s", "q_s", "rh_s", "volume_l"]


def dataset(prefix, n, seed, cfg, law=None, **fixed):
    rng = np.random.default_rng(seed)
    raw, reg = [], []
    for i in range(n):
        cid = f"{prefix}-{i:03}"
        d = random_cartridge(cid, rng, days=12, **(law(rng) if law else {}), **fixed)
        raw.append(d)
        reg.append([cid, "SIMULASI", d.timestamp.min(), d.timestamp.max()])
    feat, summary = derive(pd.concat(raw, ignore_index=True), pd.DataFrame(reg, columns=REG), cfg)
    return model_rows(feat, summary, "SIMULASI"), summary


def scored(y, p, group, limit, boot=2000):
    err = pd.Series(np.abs(np.asarray(y) - np.asarray(p))).groupby(np.asarray(group)).agg(["sum", "count"]).to_numpy()
    ix = np.random.default_rng(1).integers(0, len(err), (boot, len(err)))
    b = err[ix, 0].sum(1) / err[ix, 1].sum(1)
    m = metrics(y, p)
    return dict(MAE=m["MAE (L)"], lo=np.percentile(b, 2.5), hi=np.percentile(b, 97.5),
                RMSE=m["RMSE (L)"], R2=m["R²"], MAE_persen_umur=100 * m["MAE (L)"] / limit)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--n", type=int, default=60)
    ap.add_argument("--out", default="hasil_evaluasi.csv")
    a = ap.parse_args()
    cfg = Config()
    train, info = dataset("LATIH", a.n, 101, cfg)
    models = {"RF tanpa baseline": (NO_BASE, fit_forest(train, cfg, NO_BASE)),
              "FILCAST": (FEATURES, fit_forest(train, cfg))}
    mean_life = info.limit_l.mean()
    tests = {
        "Uji utama": {},
        "Derau sensor 3x": dict(noise_p=.75, noise_q=.03),
        "Penyumbatan linear": dict(law=lambda r: dict(accel=0.)),
        "Percepatan tajam (di luar data latih)": dict(law=lambda r: dict(accel=float(r.uniform(2, 3)), accel_n=float(r.uniform(5, 7)))),
    }
    out = []
    for name, kw in tests.items():
        t, s = dataset("UJI", a.n, 202, cfg, **kw)
        t = t[np.isfinite(t.trend_ruv)].reset_index(drop=True)   # semua metode dinilai pada baris yang sama
        limit = s.limit_l.mean()
        pred = {"Umur rata-rata": np.maximum(0, mean_life - t.volume_l), "Tren linear": t.trend_ruv}
        pred.update({k: m.predict(t[f]).clip(min=0) for k, (f, m) in models.items()})
        for k, p in pred.items():
            out.append(dict(uji=name, metode=k, cartridge=int(t.cartridge_id.nunique()), sampel=len(t),
                            umur_rata2_L=limit, **scored(t.actual_ruv, p, t.cartridge_id, limit)))
        if name == "Uji utama":
            frac = t.volume_l / (t.volume_l + t.actual_ruv)
            for lab, lo, hi in (("awal", 0, 1 / 3), ("tengah", 1 / 3, 2 / 3), ("akhir", 2 / 3, 1.01)):
                k = (frac >= lo) & (frac < hi)
                out.append(dict(uji=f"Uji utama, sepertiga {lab}", metode="FILCAST", cartridge=int(t.cartridge_id[k].nunique()),
                                sampel=int(k.sum()), umur_rata2_L=limit,
                                **scored(t.actual_ruv[k], pred["FILCAST"][k], t.cartridge_id[k], limit)))
    res = pd.DataFrame(out)
    res.to_csv(a.out, index=False)
    print(res.round(2).to_string(index=False))
    return res


if __name__ == "__main__":
    main()
