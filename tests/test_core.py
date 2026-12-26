import tempfile,unittest
from pathlib import Path
import numpy as np
import pandas as pd
from filcast_core import *

def record(cid="A",sid="S1",timestamp="2026-12-21T08:00:00+07:00",pump=True,p1=35,p2=10,q=5):
    return dict(zip(RAW,[cid,sid,timestamp,pump,p1,p2,q]))

def raw_df(rows): return normalize_records(pd.DataFrame(rows,columns=RAW))

# Tanpa perataan dan konfirmasi, agar angka dapat dihitung manual.
PLAIN=Config(baseline_n=3,dp_max_rel=1.5,baseline_min=0,smooth_min=0,confirm_n=1)

class CoreTests(unittest.TestCase):
    def test_time_validation(self):
        self.assertEqual(utc("2026-12-21 08:00:00"),"2026-12-21T01:00:00.000000Z")
        self.assertEqual(utc("2026-12-21T01:00:00Z"),utc("2026-12-21 08:00"))
        for r in [record(q=-1),record(q=float("nan")),record(pump="unknown"),record(sid="")]:
            with self.assertRaises(ValueError): canonical_record(r)
        with self.assertRaises(ValueError): normalize_records(pd.DataFrame([record(),record()]))

    def test_no_overnight_or_off_volume(self):
        rows=[
          record(timestamp="2026-12-21 08:00:00"),
          record(timestamp="2026-12-21 08:01:00"),
          record(timestamp="2026-12-21 08:02:00"),
          record(timestamp="2026-12-21 08:02:01",pump=False,p1=10,p2=10,q=0),
          record(sid="S2",timestamp="2026-12-22 08:00:00"),
          record(sid="S2",timestamp="2026-12-22 08:01:00"),
          record(sid="S2",timestamp="2026-12-22 08:02:00",pump=False,p1=10,p2=10,q=0)]
        f=derive_one(raw_df(rows),PLAIN)
        np.testing.assert_allclose(f.volume_l,[0,5,10,10,10,15,15])
        self.assertFalse(f.gap.any())
        self.assertFalse(f.ready.iloc[3])
        self.assertAlmostEqual(f.q0.iloc[4],5)
        self.assertEqual(f.drh_dv.iloc[4],0)

    def test_gap_does_not_integrate_and_blocks_prediction(self):
        f=derive_one(raw_df([record(timestamp="2026-12-21 08:00:00"),
                             record(timestamp="2026-12-21 08:10:00")]),Config(gap_s=120))
        self.assertTrue(f.gap.iloc[-1])
        self.assertTrue(f.history_fault.iloc[-1])
        self.assertEqual(f.volume_l.iloc[-1],0)

    def test_endpoint_and_causality(self):
        q=[5,5,5,4.5,3.5,3.0]; p=[30,30,30,36,42,45]
        d=raw_df([record(timestamp=f"2026-12-21 08:0{i}:00",p1=p[i],q=q[i]) for i in range(6)])
        cfg=PLAIN
        f=derive_one(d,cfg)
        np.testing.assert_allclose(f.volume_l,[0,5,10,14.75,18.75,22.0])
        self.assertFalse(f.ready.iloc[0])
        self.assertTrue(f.reached.iloc[4]); self.assertEqual(f.actual_ruv.iloc[-1],0)
        prefix=derive_one(d.iloc[:4],cfg)
        np.testing.assert_allclose(f.iloc[:4][FEATURES],prefix[FEATURES],equal_nan=True)
        self.assertTrue(prefix.actual_ruv.isna().all())

    def test_training_only_closed_clean_and_same_source(self):
        d,reg=sample_data(); cfg=Config()
        f,s=derive(d,reg,cfg)
        result=train(model_rows(f,s,cfg.source),cfg)
        self.assertIsNotNone(result["model"])
        self.assertEqual(len(s[s.eligible]),24)
        self.assertNotIn("SIM-AKTIF",result["train_ids"]+result["test_ids"])
        self.assertFalse(set(result["train_ids"])&set(result["test_ids"]))
        self.assertIsNone(train(model_rows(f,s,"PENGGUNA"),Config(source="PENGGUNA"))["model"])
        pred=predict(f,result,cfg.source)
        self.assertTrue(pred.loc[pred.ready & pred.reached,"rf_ruv"].eq(0).all())
        self.assertTrue(pred.loc[~pred.ready,"rf_ruv"].isna().all())
        # Editing current unlabelled cartridge cannot alter cached training rows.
        reg2=reg.copy()
        raw2=pd.concat([d,pd.DataFrame([record(cid="SIM-AKTIF",sid="NEW",timestamp="2026-12-10 08:00")])],ignore_index=True)
        f2,s2=derive(normalize_records(raw2),reg2,cfg)
        pd.testing.assert_frame_equal(model_rows(f,s,cfg.source),model_rows(f2,s2,cfg.source))

    def test_storage_duplicate_and_optimistic_editor(self):
        with tempfile.TemporaryDirectory() as temp:
            store=Store(Path(temp)/"test.db")
            store.register("A","PENGGUNA")
            self.assertEqual(store.append(record())[0],"created")
            self.assertEqual(store.append(record())[0],"duplicate")
            with self.assertRaises(Conflict): store.append(record(q=4))
            prior,rev=store.editor_snapshot("A")
            store.append(record(timestamp="2026-12-21 08:01:00"))
            with self.assertRaises(Conflict): store.replace_records("A",prior,rev)
            current,rev=store.editor_snapshot("A")
            current.loc[0,"q_lpm"]=4.9
            store.replace_records("A",current,rev)
            self.assertAlmostEqual(store.editor_snapshot("A")[0].q_lpm.iloc[0],4.9)
            store.close("A")
            with self.assertRaises(Conflict): store.append(record(timestamp="2026-12-21 08:02:00"))
            store.reopen("A");store.append(record(timestamp="2026-12-21 08:02:00"))
            store.delete_sim()
            actual,reg=Store(Path(temp)/"test.db").snapshot()
            self.assertEqual(len(actual),3)
            self.assertEqual(reg.source.tolist(),["PENGGUNA"])
    def test_import_transaction(self):
        with tempfile.TemporaryDirectory() as temp:
            s=Store(Path(temp)/"test.db")
            csv=pd.DataFrame([record(cid="B"),record(cid="B",timestamp="2026-12-21 08:01:00")])
            self.assertEqual(s.import_csv(csv),2)
            with self.assertRaises(Conflict): s.import_csv(pd.concat([pd.DataFrame([record(cid="NEW")]),csv]))
            _,reg=s.snapshot()
            self.assertNotIn("NEW",reg.cartridge_id)
            self.assertEqual(s.editor_snapshot("B")[0].shape[0],2)
    def test_single_spike_does_not_end_cycle(self):
        d=simulate_cartridge("A",180,days=2,minutes_per_day=30,seed=81)
        d.loc[12,"p1_kpa"]+=40
        f=derive_one(d,Config())
        self.assertFalse(f.reached.iloc[:30].any())

    def test_isolated_fault_recovers(self):
        d=simulate_cartridge("A",100,days=2,minutes_per_day=30,seed=81)
        d.loc[25,"q_lpm"]=0
        f=derive_one(d,Config())
        self.assertTrue(f.history_fault.iloc[25])
        self.assertFalse(f.history_fault.iloc[-1])

    def test_unmeasured_volume_blocks(self):
        d=simulate_cartridge("A",100,days=1,minutes_per_day=60,seed=81)
        f=derive_one(d.drop(index=range(20,40)),Config())
        self.assertTrue(f.history_fault.iloc[-1])

    def test_baseline_needs_minimum_duration(self):
        d=simulate_cartridge("A",20,days=1,minutes_per_day=10,sample_s=1,seed=81)
        f=derive_one(d,Config())
        self.assertAlmostEqual(f.active_min[f.ready].iloc[0],4.,places=2)

    def test_metrics_use_unseen_cartridges(self):
        d,reg=sample_data(6); cfg=Config(); f,s=derive(d,reg,cfg)
        r=train(model_rows(f,s,cfg.source),cfg)
        self.assertFalse(set(r["train_ids"])&set(r["prediction"].cartridge_id))
        self.assertEqual(r["cv"]["n"],len(model_rows(f,s,cfg.source)))

    def test_censored_even_if_replaced(self):
        d=raw_df([record(timestamp=f"2026-12-21 08:0{i}:00") for i in range(6)])
        reg=pd.DataFrame([["A","PENGGUNA",d.timestamp.min(),d.timestamp.max()]],columns=REG)
        f,s=derive(d,reg,PLAIN)
        self.assertFalse(s.eligible.iloc[0])
        self.assertTrue(f.actual_ruv.isna().all())

if __name__=="__main__":unittest.main()
