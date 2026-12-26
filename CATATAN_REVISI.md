# Catatan Revisi FILCAST Desktop

Semua angka berasal dari simulasi, bukan pengukuran depot.

| No. | Masalah pada versi awal | Perbaikan | Berkas |
|---|---|---|---|
| 1 | Random Forest kalah dari tren linear (MAE 40 L banding 20 L) dan hanya dilatih dengan 5 cartridge | 24 cartridge contoh dengan hambatan, kapasitas, kekeruhan, dan percepatan penyumbatan yang berbeda; validasi silang per cartridge; peringatan bila model kalah dari tren linear | `filcast_core.py`, `desktop.py` |
| 2 | Batas ΔP 150% selalu tercapai saat debit masih sekitar 90%, sehingga batas debit 80% tidak pernah berperan | Profil baru 80%/200%, 85%/180%, 75%/230% | `filcast_core.py`, `desktop.py` |
| 3 | Satu lonjakan tekanan langsung menghasilkan "Perlu diganti" secara permanen | Median bergerak 5 menit dan konfirmasi 3 sampel berturut-turut | `filcast_core.py` |
| 4 | Satu pembacaan rusak memblokir prediksi sampai cartridge diganti | Toleransi 5% untuk sampel rusak dan volume tak terukur | `filcast_core.py` |
| 5 | Baseline 5 sampel hanya mencakup 5 detik pada sensor 1 detik | Tambahan syarat minimum 4 menit pompa aktif | `filcast_core.py` |
| 6 | `dRh/dV` dihitung dari dua sampel sehingga didominasi derau | Kemiringan regresi pada riwayat terbaru | `filcast_core.py` |
| 7 | Firmware memakai satu ID sesi tetap, input pompa yang lepas terbaca ON, dan paket hilang saat Wi-Fi putus | Sesi otomatis, `INPUT_PULLDOWN`, antrean 64 paket, rata-rata ADC, interval 10 detik | `esp32_filcast_field.ino` |
| 8 | Perintah tes di README gagal; SciPy yang dipakai memerlukan Python 3.12; `cloudpickle` tidak terpakai | Dokumentasi dan `requirements.txt` diperbaiki | `README.md`, `MANUAL_BOOK.md` |

Tambahan: `tools/evaluasi_model.py`, `docs/hasil_evaluasi.csv`, dan 5 tes baru. Tiga tes lama kini memakai konfigurasi tanpa perataan agar angkanya tetap dapat dihitung manual.

## Yang perlu dilakukan tim

- Database lama di `data/` tetap menyimpan contoh dan batas lama. Cadangkan lalu pindahkan `data/filcast_v2.sqlite3` untuk memuat contoh baru, atau terapkan profil baru di Pengaturan.
- Firmware baru diuji logikanya dengan tiruan di komputer, belum dikompilasi atau dijalankan pada ESP32.
- Perbarui tangkapan layar di `docs/screenshots/`.
